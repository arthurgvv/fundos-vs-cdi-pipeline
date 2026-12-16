# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: CDI diário (BCB, série 12)
# MAGIC Lê **cada JSON** da pasta `cdi/` do Volume e grava em `fundos_bronze.cdi_diario`.
# MAGIC - O valor continua **texto e em % ao dia**, como veio da API. A conversão fica na Silver.
# MAGIC - Idempotente por arquivo (`replaceWhere`), no mesmo padrão do informe diário.
# MAGIC - Se dois arquivos cobrirem o mesmo dia, a Bronze guarda os dois (é histórico). A Silver fica com o mais recente.

# COMMAND ----------

# MAGIC %run ../00_setup/00_config

# COMMAND ----------

from pyspark.sql import functions as F  # funções do Spark (current_timestamp)

# COMMAND ----------

arquivos = listar_arquivos(PASTA_CDI, ".json")  # todos os JSONs que estão na landing
print(f"Arquivos encontrados: {arquivos}")  # registra no log

# COMMAND ----------

for nome_arquivo in arquivos:  # um arquivo por vez
    caminho = f"{PASTA_CDI}/{nome_arquivo}"  # caminho completo no Volume

    df_raw = (
        spark.read.format("json")  # leitor de JSON
        .option("multiLine", True)  # a API devolve UM array JSON, e não um objeto por linha
        .option("primitivesAsString", True)  # garante tudo string, mesmo se a API mudar para número
        .load(caminho)  # lê o arquivo
    )

    colunas_faltando = set(COLUNAS_CDI) - set(df_raw.columns)  # contrato de layout (também pega resposta vazia ou de erro)
    if colunas_faltando:  # se a resposta não tem data/valor...
        raise ValueError(f"{nome_arquivo}: resposta inesperada da API, faltam {colunas_faltando}")  # ...para o pipeline

    df_bronze = (
        df_raw.selectExpr("*", "_metadata.file_name AS _source_file")  # nome do arquivo de origem
        .withColumn("_ingestion_ts", F.current_timestamp())  # momento da carga
    )

    (
        df_bronze.write.format("delta")  # grava em Delta
        .mode("overwrite")  # sobrescreve...
        .option("replaceWhere", f"_source_file = '{nome_arquivo}'")  # ...só as linhas deste arquivo
        .saveAsTable(TABELA_CDI)  # tabela gerenciada no Unity Catalog
    )

    qtd_origem = df_raw.count()  # dias úteis no arquivo
    df_tabela = spark.table(TABELA_CDI)  # tabela Bronze já gravada
    qtd_tabela = df_tabela.filter(df_tabela._source_file == nome_arquivo).count()  # linhas deste arquivo na tabela
    if qtd_origem == 0 or qtd_origem != qtd_tabela:  # checagem: nada vazio, nada perdido, nada duplicado
        raise ValueError(f"{nome_arquivo}: origem={qtd_origem} tabela={qtd_tabela}")  # falha o job
    print(f"OK {nome_arquivo}: {qtd_tabela} dias")  # registra sucesso

# COMMAND ----------

spark.sql(f"COMMENT ON TABLE {TABELA_CDI} IS 'Bronze: CDI diário BCB SGS série 12, valor em % ao dia (texto)'")  # documentação no catálogo

# COMMAND ----------

df_tabela = spark.table(TABELA_CDI)  # lê a tabela Bronze
display(df_tabela.orderBy(df_tabela._source_file, df_tabela.data))  # confere visualmente
