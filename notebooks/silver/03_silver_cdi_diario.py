# Databricks notebook source
# MAGIC %md
# MAGIC # Silver: CDI diário
# MAGIC `fundos_bronze.cdi_diario` → `fundos_silver.cdi_diario`
# MAGIC
# MAGIC | Etapa | Regra |
# MAGIC |---|---|
# MAGIC | Tipagem | `data` dd/MM/aaaa → `DATE`; `valor` texto → `DECIMAL` |
# MAGIC | Unidade | a API manda **% ao dia** (0.051660). Guardamos as duas formas, com a unidade no nome: `taxa_dia_pct` (0.051660) e `taxa_dia` (0.00051660, fração, a que entra nas contas) |
# MAGIC | Deduplicação | 1 linha por dia. Se dois arquivos cobrirem o mesmo dia, fica a carga mais recente |
# MAGIC | Escrita | recarga completa (`overwrite`) |

# COMMAND ----------

# MAGIC %run ../00_setup/00_config

# COMMAND ----------

from pyspark.sql import Window  # janela para comparar cada data com a anterior
from pyspark.sql import functions as F  # funções do Spark

from fundos_utils import manter_primeira_por_chave  # deduplicação com teste unitário (src/)

# COMMAND ----------

df_bronze = spark.table(TABELA_CDI)  # lê a Bronze (tudo string)

df_tipado = df_bronze.selectExpr(  # expressões SQL: converte e renomeia
    "try_to_date(data, 'dd/MM/yyyy') AS data",  # 01/09/2026 → 2026-09-01
    "try_cast(valor AS DECIMAL(12,6)) AS taxa_dia_pct",  # % ao dia, como veio da API
    "CAST(try_cast(valor AS DECIMAL(12,6)) / 100 AS DECIMAL(14,10)) AS taxa_dia",  # fração ao dia: divide por 100
    "_source_file",  # linhagem
    "_ingestion_ts",  # linhagem
)

df_silver = manter_primeira_por_chave(  # 1 linha por dia
    df_tipado,
    ["data"],  # a chave
    [df_tipado._ingestion_ts.desc(), df_tipado._source_file.desc()],  # carga mais recente primeiro
).withColumn("_silver_ts", F.current_timestamp())  # momento do processamento na Silver

(
    df_silver.write.format("delta")  # grava em Delta
    .mode("overwrite")  # recarga completa
    .option("overwriteSchema", True)  # permite mudar colunas entre versões
    .saveAsTable(TABELA_SILVER_CDI)  # tabela gerenciada no Unity Catalog
)
spark.sql(f"COMMENT ON TABLE {TABELA_SILVER_CDI} IS 'Silver: CDI diário (BCB série 12), 1 linha por dia útil; taxa_dia em fração, taxa_dia_pct em %'")  # documentação no catálogo

# COMMAND ----------

# MAGIC %md ## Checagens de qualidade

# COMMAND ----------

df_check = spark.table(TABELA_SILVER_CDI)  # lê o que foi gravado
qtd_silver = df_check.count()  # dias na Silver

checar(qtd_silver > 0, f"cdi_diario tem linhas ({qtd_silver})")  # não pode estar vazia
checar(qtd_silver == df_check.select(df_check.data).distinct().count(), "1 linha por dia")  # sem duplicata
checar(df_check.filter(df_check.data.isNull() | df_check.taxa_dia.isNull()).count() == 0, "nenhuma data ou taxa nula")  # conversão funcionou
checar(  # faixa plausível: positiva e abaixo do limite configurado
    df_check.filter((df_check.taxa_dia <= 0) | (df_check.taxa_dia > TAXA_CDI_MAXIMA_DIA)).count() == 0,
    f"taxa_dia entre 0 e {TAXA_CDI_MAXIMA_DIA}",
)
checar(df_check.filter(F.dayofweek(df_check.data).isin(1, 7)).count() == 0, "nenhum CDI em sábado ou domingo")  # só dias úteis

janela_datas = Window.orderBy(df_check.data)  # todas as datas em ordem (tabela pequena: ~1 linha por dia útil)
df_intervalos = df_check.withColumn("dias_desde_anterior", F.datediff(df_check.data, F.lag(df_check.data).over(janela_datas)))  # distância até a data anterior
maior_intervalo = df_intervalos.agg(F.max(df_intervalos.dias_desde_anterior)).first()[0]  # maior buraco na série
checar(  # sexta → terça (feriado na segunda) = 4 dias; acima do limite = dias úteis faltando no arquivo
    maior_intervalo <= INTERVALO_MAXIMO_CDI_DIAS,
    f"série do CDI sem dias faltando (maior intervalo: {maior_intervalo} dias, máximo {INTERVALO_MAXIMO_CDI_DIAS})",
)

# COMMAND ----------

display(df_check.orderBy(df_check.data))  # conferência visual
