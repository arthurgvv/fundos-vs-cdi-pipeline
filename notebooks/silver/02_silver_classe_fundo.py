# Databricks notebook source
# MAGIC %md
# MAGIC # Silver: Classe de fundo (cadastro)
# MAGIC `fundos_bronze.registro_classe` → `fundos_silver.classe_fundo`
# MAGIC
# MAGIC | Etapa | Regra |
# MAGIC |---|---|
# MAGIC | Tipagem | datas como `DATE`, IDs como `INT`, PL como `DECIMAL`; texto vazio vira `NULL` |
# MAGIC | Padronização | CNPJ só com dígitos (14), a mesma chave da `cota_diaria` |
# MAGIC | Deduplicação | 1 linha por CNPJ. Desempate: 1) não cancelada, 2) situação mais recente, 3) maior `id_registro_classe` |
# MAGIC | Escrita | recarga completa (`overwrite`) |
# MAGIC
# MAGIC **Não removemos classes canceladas**: uma classe pode ter cotas no período e ter sido cancelada depois.

# COMMAND ----------

# MAGIC %run ../00_setup/00_config

# COMMAND ----------

from pyspark.sql import functions as F  # funções do Spark

from fundos_utils import manter_primeira_por_chave  # deduplicação com teste unitário (src/)

SITUACOES_CONHECIDAS = ["Em Funcionamento Normal", "Fase Pré-Operacional", "Em Liquidação", "Cancelado"]  # valores vistos em 12/2026

# COMMAND ----------

# MAGIC %md ## 1. Tipagem e padronização

# COMMAND ----------

df_bronze = spark.table(TABELA_REGISTRO_CLASSE)  # lê a Bronze (tudo string)

df_tipado = df_bronze.selectExpr(  # expressões SQL: converte, limpa e renomeia para snake_case
    "regexp_replace(CNPJ_Classe, '[^0-9]', '') AS cnpj_classe",  # só dígitos (já vem assim, mas garantimos)
    "try_cast(ID_Registro_Classe AS INT) AS id_registro_classe",  # id interno da CVM para a classe
    "try_cast(ID_Registro_Fundo AS INT) AS id_registro_fundo",  # liga com registro_fundo.csv (gestor, administrador)
    "nullif(trim(Denominacao_Social), '') AS denominacao_social",  # nome da classe
    "nullif(trim(Tipo_Classe), '') AS tipo_classe",  # ex.: Classes de Cotas de Fundos FIF
    "nullif(trim(Classificacao), '') AS classificacao",  # ex.: Renda Fixa, Multimercado, Ações
    "nullif(trim(Classificacao_Anbima), '') AS classificacao_anbima",  # classificação de mercado
    "nullif(trim(Indicador_Desempenho), '') AS indicador_desempenho",  # benchmark declarado (ex.: CDI)
    "nullif(trim(Situacao), '') AS situacao",  # Em Funcionamento Normal, Cancelado...
    "try_to_date(Data_Inicio_Situacao, 'yyyy-MM-dd') AS dt_inicio_situacao",  # desde quando está nessa situação
    "try_to_date(Data_Inicio, 'yyyy-MM-dd') AS dt_inicio",  # início das atividades
    "nullif(trim(Forma_Condominio), '') AS forma_condominio",  # Aberto ou Fechado
    "nullif(trim(Exclusivo), '') AS exclusivo",  # S/N: fundo exclusivo de um cotista
    "nullif(trim(Publico_Alvo), '') AS publico_alvo",  # Geral, Qualificado, Profissional
    "try_cast(Patrimonio_Liquido AS DECIMAL(20,2)) AS patrimonio_liquido",  # PL informado no cadastro
    "try_to_date(Data_Patrimonio_Liquido, 'yyyy-MM-dd') AS dt_patrimonio_liquido",  # data desse PL
    "_source_file",  # linhagem
    "_ingestion_ts",  # linhagem
)

# COMMAND ----------

# MAGIC %md ## 2. Deduplicação: 1 linha por CNPJ

# COMMAND ----------

qtd_bronze = df_tipado.count()  # linhas antes da deduplicação

df_silver = manter_primeira_por_chave(  # 1 linha por CNPJ, pela regra de desempate D14
    df_tipado,
    ["cnpj_classe"],  # a chave
    [
        (df_tipado.situacao == "Cancelado").asc_nulls_last(),  # False (não cancelada) antes de True (cancelada); situação nula por último
        df_tipado.dt_inicio_situacao.desc_nulls_last(),  # situação mais recente primeiro
        df_tipado.id_registro_classe.desc_nulls_last(),  # registro mais novo primeiro
    ],
).withColumn("_silver_ts", F.current_timestamp())  # momento do processamento na Silver

# COMMAND ----------

# MAGIC %md ## 3. Escrita

# COMMAND ----------

(
    df_silver.write.format("delta")  # grava em Delta
    .mode("overwrite")  # recarga completa
    .option("overwriteSchema", True)  # permite mudar colunas entre versões
    .saveAsTable(TABELA_SILVER_CLASSE)  # tabela gerenciada no Unity Catalog
)
spark.sql(f"COMMENT ON TABLE {TABELA_SILVER_CLASSE} IS 'Silver: cadastro de classes CVM, 1 linha por CNPJ (só dígitos)'")  # documentação no catálogo

# COMMAND ----------

# MAGIC %md ## 4. Checagens de qualidade

# COMMAND ----------

df_check = spark.table(TABELA_SILVER_CLASSE)  # lê o que foi gravado
qtd_silver = df_check.count()  # linhas na Silver
qtd_cnpjs_bronze = df_tipado.select(df_tipado.cnpj_classe).distinct().count()  # CNPJs distintos na origem

print(f"Bronze: {qtd_bronze} linhas | Silver: {qtd_silver} | duplicatas removidas: {qtd_bronze - qtd_silver}")  # resumo

checar(qtd_silver > 0, f"classe_fundo tem linhas ({qtd_silver})")  # não pode estar vazia
checar(qtd_silver == df_check.select(df_check.cnpj_classe).distinct().count(), "cnpj_classe é único")  # 1 linha por CNPJ
checar(qtd_silver == qtd_cnpjs_bronze, "nenhum CNPJ da Bronze se perdeu na deduplicação")  # reconciliação
checar(df_check.filter(F.length(df_check.cnpj_classe) != 14).count() == 0, "todo CNPJ tem 14 dígitos")  # padronização
checar(df_check.filter(df_check.denominacao_social.isNull()).count() == 0, "toda classe tem nome")  # o dashboard mostra o nome

falhas_datas = df_bronze.selectExpr(  # datas e números que existiam na Bronze e viraram NULL na conversão
    "sum(CASE WHEN Data_Inicio_Situacao IS NOT NULL AND try_to_date(Data_Inicio_Situacao, 'yyyy-MM-dd') IS NULL THEN 1 ELSE 0 END)",
    "sum(CASE WHEN Data_Inicio IS NOT NULL AND try_to_date(Data_Inicio, 'yyyy-MM-dd') IS NULL THEN 1 ELSE 0 END)",
    "sum(CASE WHEN Patrimonio_Liquido IS NOT NULL AND try_cast(Patrimonio_Liquido AS DECIMAL(20,2)) IS NULL THEN 1 ELSE 0 END)",
).first()  # uma linha com as três contagens
avisar(sum(falhas_datas) == 0, f"conversões do cadastro sem falha (datas/PL: {list(falhas_datas)})")  # AVISO: campos secundários

situacoes_novas = [  # valores de situação que ainda não conhecemos (a regra de desempate depende de "Cancelado")
    linha.situacao
    for linha in df_check.select(df_check.situacao).distinct().collect()  # situações presentes hoje
    if linha.situacao not in SITUACOES_CONHECIDAS  # fora da lista conhecida
]
avisar(not situacoes_novas, f"todas as situações são conhecidas {situacoes_novas or ''}")  # AVISO: revisar a regra se aparecer valor novo

# COMMAND ----------

# MAGIC %md ## 5. Cobertura do join com as cotas
# MAGIC Quantas classes que têm cota no período acham cadastro? É a medida que justificou trocar o `cad_fi.csv` (D5).

# COMMAND ----------

df_cotas = spark.table(TABELA_SILVER_COTA)  # Silver de cotas (o notebook 01 precisa ter rodado antes)
df_classes_com_cota = df_cotas.select(df_cotas.cnpj_classe).distinct()  # classes que aparecem no informe
qtd_classes_com_cota = df_classes_com_cota.count()  # total de classes com cota
qtd_sem_cadastro = df_classes_com_cota.join(df_check, on="cnpj_classe", how="left_anti").count()  # com cota mas sem cadastro
cobertura = 1 - qtd_sem_cadastro / qtd_classes_com_cota  # fração com cadastro

print(f"Classes com cota: {qtd_classes_com_cota} | sem cadastro: {qtd_sem_cadastro} | cobertura: {cobertura:.1%}")  # resumo
checar(cobertura >= COBERTURA_MINIMA_CADASTRO, f"cobertura do cadastro >= {COBERTURA_MINIMA_CADASTRO:.0%}")  # se cair, a fonte mudou
