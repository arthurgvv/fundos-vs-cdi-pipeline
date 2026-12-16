# Databricks notebook source
# MAGIC %md
# MAGIC # Silver: Cota diária
# MAGIC `fundos_bronze.inf_diario_fi` → `fundos_silver.cota_diaria`
# MAGIC
# MAGIC | Etapa | Regra |
# MAGIC |---|---|
# MAGIC | Tipagem | datas como `DATE`, valores como `DECIMAL`, cotistas como `INT` (`try_cast`: valor inválido vira `NULL` em vez de quebrar) |
# MAGIC | Padronização | CNPJ só com dígitos (14), igual ao cadastro; `id_subclasse` nulo vira `''` para a chave nunca ter nulo |
# MAGIC | Limpeza | remove cota nula, zerada ou negativa (não dá para calcular rentabilidade) |
# MAGIC | Deduplicação | 1 linha por `cnpj_classe + id_subclasse + dt_comptc`, a da carga mais recente |
# MAGIC | Escrita | recarga completa (`overwrite`): rodar 2 vezes dá o mesmo resultado |

# COMMAND ----------

# MAGIC %run ../00_setup/00_config

# COMMAND ----------

from pyspark.sql import Window  # janela para escolher 1 linha por chave
from pyspark.sql import functions as F  # funções do Spark (row_number, current_timestamp)

# COMMAND ----------

# MAGIC %md ## 1. Tipagem e padronização

# COMMAND ----------

df_bronze = spark.table(TABELA_INF_DIARIO)  # lê a Bronze (tudo string)

df_tipado = df_bronze.selectExpr(  # cada linha abaixo é uma expressão SQL: converte e renomeia
    "regexp_replace(CNPJ_FUNDO_CLASSE, '[^0-9]', '') AS cnpj_classe",  # tira pontos, barra e traço: 00.017.024/0001-53 → 00017024000153
    "coalesce(ID_SUBCLASSE, '') AS id_subclasse",  # classe sem subclasse fica '' (chave sem nulo)
    "TP_FUNDO_CLASSE AS tp_fundo_classe",  # tipo da classe, texto como veio
    "try_to_date(DT_COMPTC, 'yyyy-MM-dd') AS dt_comptc",  # data de competência
    "try_cast(VL_QUOTA AS DECIMAL(27,12)) AS vl_quota",  # cota com as 12 casas decimais da CVM
    "try_cast(VL_TOTAL AS DECIMAL(20,2)) AS vl_total",  # valor da carteira
    "try_cast(VL_PATRIM_LIQ AS DECIMAL(20,2)) AS vl_patrim_liq",  # patrimônio líquido (pode ser negativo)
    "try_cast(CAPTC_DIA AS DECIMAL(20,2)) AS captc_dia",  # captação do dia
    "try_cast(RESG_DIA AS DECIMAL(20,2)) AS resg_dia",  # resgate do dia
    "try_cast(NR_COTST AS INT) AS nr_cotst",  # número de cotistas
    "_source_file",  # linhagem: arquivo de origem
    "_ingestion_ts",  # linhagem: momento da carga na Bronze
)

# COMMAND ----------

# MAGIC %md ## 2. Limpeza: só cotas válidas

# COMMAND ----------

qtd_bronze = df_tipado.count()  # total antes da limpeza
qtd_cota_nula = df_tipado.filter(df_tipado.vl_quota.isNull()).count()  # cota ausente ou que não converteu
qtd_cota_zero_neg = df_tipado.filter(df_tipado.vl_quota <= 0).count()  # cota zerada ou negativa

df_valido = df_tipado.filter(df_tipado.vl_quota.isNotNull() & (df_tipado.vl_quota > 0))  # fica só cota positiva
qtd_valido = df_valido.count()  # total depois da limpeza

print(f"Bronze: {qtd_bronze} | removidas: cota nula={qtd_cota_nula}, cota <= 0={qtd_cota_zero_neg} | válidas: {qtd_valido}")  # resumo da limpeza
checar(qtd_valido == qtd_bronze - qtd_cota_nula - qtd_cota_zero_neg, "Bronze - removidas = válidas (nada sumiu sem explicação)")  # reconciliação da limpeza

# COMMAND ----------

# MAGIC %md ## 3. Deduplicação: 1 linha por classe + subclasse + dia

# COMMAND ----------

janela = Window.partitionBy(  # um grupo por chave de negócio
    df_valido.cnpj_classe, df_valido.id_subclasse, df_valido.dt_comptc
).orderBy(df_valido._ingestion_ts.desc(), df_valido._source_file.desc())  # carga mais recente primeiro (desempate pelo arquivo)

df_silver = (
    df_valido.withColumn("ordem", F.row_number().over(janela))  # numera as linhas de cada chave: 1, 2, 3...
    .filter(F.expr("ordem = 1"))  # fica só a primeira (a mais recente)
    .drop("ordem")  # a coluna auxiliar não vai para a tabela
    .withColumn("_silver_ts", F.current_timestamp())  # momento do processamento na Silver
)

# COMMAND ----------

# MAGIC %md ## 4. Escrita

# COMMAND ----------

(
    df_silver.write.format("delta")  # grava em Delta
    .mode("overwrite")  # recarga completa: substitui a tabela inteira
    .option("overwriteSchema", True)  # permite mudar colunas entre versões do código
    .saveAsTable(TABELA_SILVER_COTA)  # tabela gerenciada no Unity Catalog
)
spark.sql(f"COMMENT ON TABLE {TABELA_SILVER_COTA} IS 'Silver: cotas diárias tipadas, sem cota nula/zero/negativa, 1 linha por classe+subclasse+dia'")  # documentação no catálogo

# COMMAND ----------

# MAGIC %md ## 5. Checagens de qualidade

# COMMAND ----------

df_check = spark.table(TABELA_SILVER_COTA)  # lê o que foi gravado
qtd_silver = df_check.count()  # linhas na Silver
qtd_chaves = df_check.select(df_check.cnpj_classe, df_check.id_subclasse, df_check.dt_comptc).distinct().count()  # chaves distintas

checar(qtd_silver > 0, f"cota_diaria tem linhas ({qtd_silver})")  # tabela não pode estar vazia
checar(qtd_silver == qtd_chaves, "chave cnpj_classe + id_subclasse + dt_comptc é única")  # sem duplicata
checar(df_check.filter(df_check.dt_comptc.isNull()).count() == 0, "nenhuma data de competência nula")  # toda linha tem data
checar(df_check.filter(F.length(df_check.cnpj_classe) != 14).count() == 0, "todo CNPJ tem 14 dígitos")  # padronização funcionou
checar(df_check.filter(df_check.vl_quota <= 0).count() == 0, "toda cota é positiva")  # limpeza funcionou
print(f"Duplicatas removidas: {qtd_valido - qtd_silver}")  # válidas - Silver = linhas descartadas na deduplicação

# COMMAND ----------

display(  # resumo por mês para conferência visual
    df_check.groupBy(df_check._source_file)  # um grupo por arquivo de origem (mês)
    .agg(
        F.count("*").alias("linhas"),  # linhas na Silver
        F.countDistinct(df_check.cnpj_classe).alias("classes"),  # classes distintas
        F.min(df_check.dt_comptc).alias("dt_min"),  # primeiro dia
        F.max(df_check.dt_comptc).alias("dt_max"),  # último dia
    )
    .orderBy("_source_file")  # em ordem cronológica
)
