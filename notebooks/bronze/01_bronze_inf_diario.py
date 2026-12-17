# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: Informe Diário (CVM)
# MAGIC Lê **cada CSV** da pasta `inf_diario/` do Volume e grava em `fundos_bronze.inf_diario_fi`, **sem transformar** os dados.
# MAGIC - Todas as colunas como `STRING` (a tipagem fica na Silver)
# MAGIC - `_source_file` e `_ingestion_ts` para rastreabilidade
# MAGIC - **Idempotente**: cada arquivo substitui só as próprias linhas (`replaceWhere`). Rodar de novo não duplica,
# MAGIC   e um mês republicado pela CVM é atualizado sem afetar os outros.

# COMMAND ----------

# MAGIC %run ../00_setup/00_config

# COMMAND ----------

from pyspark.sql import functions as F  # funções do Spark (aqui só current_timestamp)

# COMMAND ----------

arquivos = listar_arquivos(PASTA_INF_DIARIO, ".csv")  # todos os CSVs que estão na landing
print(f"Arquivos encontrados: {arquivos}")  # registra no log

# COMMAND ----------

for nome_arquivo in arquivos:  # um arquivo (um mês) por vez
    caminho = f"{PASTA_INF_DIARIO}/{nome_arquivo}"  # caminho completo no Volume

    df_raw = (
        spark.read.format("csv")  # leitor de CSV
        .option("header", True)  # primeira linha = nomes das colunas
        .option("sep", ";")  # a CVM separa por ponto e vírgula
        .option("encoding", "ISO-8859-1")  # latin1: sem isso os acentos viram lixo
        .option("inferSchema", False)  # tudo string: a Bronze não interpreta tipos
        .load(caminho)  # lê o arquivo
    )

    colunas_faltando = set(COLUNAS_INF_DIARIO) - set(df_raw.columns)  # contrato de layout: colunas esperadas que não vieram
    if colunas_faltando:  # se a CVM mudou o layout...
        raise ValueError(f"{nome_arquivo}: layout mudou, faltam {colunas_faltando}")  # ...para antes de gravar dado errado

    mes_arquivo = nome_arquivo.replace("inf_diario_fi_", "").replace(".csv", "")  # AAAAMM tirado do nome do arquivo
    prefixo_mes = f"{mes_arquivo[:4]}-{mes_arquivo[4:]}"  # vira AAAA-MM, o começo de DT_COMPTC
    qtd_fora_do_mes = df_raw.filter(~df_raw.DT_COMPTC.startswith(prefixo_mes)).count()  # linhas de outro mês dentro do arquivo
    if qtd_fora_do_mes > 0:  # arquivo trocado ou conteúdo errado
        raise ValueError(f"{nome_arquivo}: {qtd_fora_do_mes} linhas com DT_COMPTC fora de {prefixo_mes}")  # para antes de gravar

    df_bronze = (
        df_raw.selectExpr("*", "_metadata.file_name AS _source_file")  # coluna oculta do Spark com o nome do arquivo de origem
        .withColumn("_ingestion_ts", F.current_timestamp())  # momento da carga
    )

    (
        df_bronze.write.format("delta")  # grava em Delta
        .mode("overwrite")  # sobrescreve...
        .option("replaceWhere", f"_source_file = '{nome_arquivo}'")  # ...apenas as linhas deste arquivo (os outros meses ficam intactos)
        .saveAsTable(TABELA_INF_DIARIO)  # tabela gerenciada no Unity Catalog (criada na primeira execução)
    )

    qtd_origem = df_raw.count()  # linhas no CSV
    df_tabela = spark.table(TABELA_INF_DIARIO)  # tabela Bronze já gravada
    qtd_tabela = df_tabela.filter(df_tabela._source_file == nome_arquivo).count()  # linhas deste arquivo na tabela
    if qtd_origem == 0 or qtd_origem != qtd_tabela:  # checagem de qualidade: nada vazio, nada perdido, nada duplicado
        raise ValueError(f"{nome_arquivo}: origem={qtd_origem} tabela={qtd_tabela}")  # falha o job
    print(f"OK {nome_arquivo}: {qtd_tabela} linhas")  # registra sucesso

# COMMAND ----------

spark.sql(f"COMMENT ON TABLE {TABELA_INF_DIARIO} IS 'Bronze: informe diário CVM (cópia fiel, tudo string). Fonte: dados.cvm.gov.br'")  # documentação no catálogo

# COMMAND ----------

# MAGIC %md ## Conferência: linhas por arquivo

# COMMAND ----------

df_tabela = spark.table(TABELA_INF_DIARIO)  # lê a tabela Bronze
display(df_tabela.groupBy(df_tabela._source_file).count().orderBy(df_tabela._source_file))  # uma linha por mês carregado
