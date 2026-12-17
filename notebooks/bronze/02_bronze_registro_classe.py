# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: Cadastro de classes (CVM)
# MAGIC Lê `cadastro/registro_classe.csv` (de dentro do `registro_fundo_classe.zip` da CVM) e grava em `fundos_bronze.registro_classe`.
# MAGIC
# MAGIC **Por que não o `cad_fi.csv`?** Ele ainda está no layout anterior à CVM 175. No informe de nov/2026, só 5,7% das classes
# MAGIC acham par nele, contra 99,1% no `registro_classe.csv`. Detalhes em `docs/decisoes.md` (D5).
# MAGIC
# MAGIC O cadastro é um **retrato completo**, e não um incremental. Por isso cada carga **substitui a tabela inteira**
# MAGIC (`overwrite`), o que já a torna idempotente. Versões antigas continuam disponíveis pelo *time travel* do Delta.

# COMMAND ----------

# MAGIC %run ../00_setup/00_config

# COMMAND ----------

import os  # verifica se o arquivo existe no Volume

from pyspark.sql import functions as F  # funções do Spark (current_timestamp)

# COMMAND ----------

nome_arquivo = "registro_classe.csv"  # arquivo extraído do registro_fundo_classe.zip
caminho = f"{PASTA_CADASTRO}/{nome_arquivo}"  # caminho completo no Volume

if not os.path.exists(caminho):  # o arquivo precisa ter sido colocado na landing
    raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")  # falha clara para o job

df_raw = (
    spark.read.format("csv")  # leitor de CSV
    .option("header", True)  # primeira linha = nomes das colunas
    .option("sep", ";")  # separador da CVM
    .option("encoding", "ISO-8859-1")  # latin1
    .option("multiLine", True)  # protege contra quebras de linha dentro de campos entre aspas
    .option("inferSchema", False)  # tudo string
    .load(caminho)  # lê o arquivo
)

colunas_faltando = set(COLUNAS_REGISTRO_CLASSE) - set(df_raw.columns)  # contrato mínimo de layout
if colunas_faltando:  # se faltar coluna essencial...
    raise ValueError(f"{nome_arquivo}: layout mudou, faltam {colunas_faltando}")  # ...para o pipeline

qtd_origem = df_raw.count()  # linhas no CSV novo

if spark.catalog.tableExists(TABELA_REGISTRO_CLASSE):  # já existe um cadastro carregado?
    qtd_atual = spark.table(TABELA_REGISTRO_CLASSE).count()  # linhas do cadastro atual
    if qtd_origem < qtd_atual * FRACAO_MINIMA_CADASTRO_NOVO:  # o novo encolheu demais: arquivo truncado ou incompleto
        raise ValueError(  # para ANTES de sobrescrever, preservando o cadastro bom
            f"{nome_arquivo}: arquivo novo tem {qtd_origem} linhas, o atual tem {qtd_atual}. "
            f"Menos de {FRACAO_MINIMA_CADASTRO_NOVO:.0%}: possível arquivo truncado, cadastro atual mantido."
        )
    print(f"OK cadastro novo ({qtd_origem}) tem pelo menos {FRACAO_MINIMA_CADASTRO_NOVO:.0%} do atual ({qtd_atual})")  # registra

df_bronze = (
    df_raw.selectExpr("*", "_metadata.file_name AS _source_file")  # nome do arquivo de origem
    .withColumn("_ingestion_ts", F.current_timestamp())  # momento da carga
)

(
    df_bronze.write.format("delta")  # grava em Delta
    .mode("overwrite")  # substitui o retrato anterior pelo novo
    .option("overwriteSchema", True)  # aceita se a CVM acrescentar colunas no cadastro
    .saveAsTable(TABELA_REGISTRO_CLASSE)  # tabela gerenciada no Unity Catalog
)

# COMMAND ----------

qtd_tabela = spark.table(TABELA_REGISTRO_CLASSE).count()  # linhas na tabela
if qtd_origem == 0 or qtd_origem != qtd_tabela:  # checagem: nada vazio, nada perdido
    raise ValueError(f"{nome_arquivo}: origem={qtd_origem} tabela={qtd_tabela}")  # falha o job
print(f"OK {nome_arquivo}: {qtd_tabela} linhas")  # registra sucesso

spark.sql(f"COMMENT ON TABLE {TABELA_REGISTRO_CLASSE} IS 'Bronze: cadastro de classes CVM (registro_classe.csv, retrato completo)'")  # documentação no catálogo
