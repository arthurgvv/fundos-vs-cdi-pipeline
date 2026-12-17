# Databricks notebook source
# MAGIC %md
# MAGIC # Gold: Desempenho dos fundos vs CDI
# MAGIC `fundos_silver.cota_diaria` + `cdi_diario` + `classe_fundo` → `fundos_gold.fundo_desempenho`
# MAGIC
# MAGIC **Pergunta de negócio:** quais fundos batem o CDI?
# MAGIC
# MAGIC **Grão:** 1 linha por fundo (`cnpj_classe + id_subclasse`) para a janela inteira de dados.
# MAGIC As fórmulas e o porquê de cada escolha estão em `docs/diagramas/06_calculo_metricas.md`.
# MAGIC
# MAGIC | Métrica | Fórmula |
# MAGIC |---|---|
# MAGIC | `rentab_periodo` | cota_fim / cota_inicio − 1 |
# MAGIC | `cdi_periodo` | ∏(1 + taxa_dia) − 1 nos dias úteis de dt_inicio até a véspera de dt_fim |
# MAGIC | `pct_cdi` / `excesso_cdi` / `bate_cdi` | rentab ÷ cdi / rentab − cdi / rentab > cdi |
# MAGIC | `volatilidade_anual` | desvio padrão do retorno diário × √252 |
# MAGIC | `max_drawdown` | pior queda da cota desde um pico |
# MAGIC | `captacao_liquida` | Σ (captação − resgate) |
# MAGIC
# MAGIC **`elegivel`**: o fundo tem cota no período inteiro e nenhum retorno diário acima de ±50%. Só esses entram no ranking.
# MAGIC
# MAGIC **`fundo_varejo`**: não exclusivo e aberto ao público geral, ou seja, o que um investidor comum consegue comprar.
# MAGIC Quase metade dos elegíveis é de fundos exclusivos (1 cotista), que dominam o topo do ranking com retornos e riscos extremos.

# COMMAND ----------

# MAGIC %run ../00_setup/00_config

# COMMAND ----------

import math  # raiz quadrada de 252 para anualizar a volatilidade

from pyspark.sql import Window  # janelas: lag (cota anterior) e máximo acumulado (pico)
from pyspark.sql import functions as F  # funções do Spark

# COMMAND ----------

# MAGIC %md ## 1. Entradas e janela de análise

# COMMAND ----------

df_cota = spark.table(TABELA_SILVER_COTA)  # cotas diárias limpas
df_cdi = spark.table(TABELA_SILVER_CDI)  # CDI diário em fração
df_classe = spark.table(TABELA_SILVER_CLASSE)  # cadastro: nome, classificação, benchmark

janela_dados = df_cota.agg(  # primeiro e último dia com cota em toda a base
    F.min(df_cota.dt_comptc).alias("ini"),  # início da janela de análise
    F.max(df_cota.dt_comptc).alias("fim"),  # fim da janela de análise
).first()  # traz o resultado (uma linha) para o Python
DT_INI_JANELA = janela_dados.ini  # ex.: 2026-09-01
DT_FIM_JANELA = janela_dados.fim  # ex.: 2026-11-30
print(f"Janela de análise: {DT_INI_JANELA} a {DT_FIM_JANELA}")  # registra no log

# COMMAND ----------

# MAGIC %md ## 2. Métricas diárias por fundo: retorno e drawdown

# COMMAND ----------

janela_fundo = Window.partitionBy(df_cota.cnpj_classe, df_cota.id_subclasse).orderBy(df_cota.dt_comptc)  # cada fundo em ordem de data
janela_ate_hoje = janela_fundo.rowsBetween(Window.unboundedPreceding, Window.currentRow)  # do primeiro dia até o dia atual

df_diario = (
    df_cota.withColumn("cota", df_cota.vl_quota.cast("double"))  # double para estatística (desvio padrão, log)
    .withColumn("cota_anterior", F.lag(df_cota.vl_quota.cast("double")).over(janela_fundo))  # cota do dia anterior do mesmo fundo
    .withColumn("pico", F.max(df_cota.vl_quota.cast("double")).over(janela_ate_hoje))  # maior cota já vista até o dia
)

df_diario = (
    df_diario.withColumn("retorno_dia", df_diario.cota / df_diario.cota_anterior - 1)  # retorno do dia (nulo no primeiro dia)
    .withColumn("drawdown_dia", df_diario.cota / df_diario.pico - 1)  # quanto está abaixo do pico (0 = no topo)
    .withColumn("captacao_liquida_dia", df_diario.captc_dia - df_diario.resg_dia)  # entrada menos saída de dinheiro
)

# COMMAND ----------

# MAGIC %md ## 3. Agregação: uma linha por fundo

# COMMAND ----------

df_fundo = df_diario.groupBy(df_diario.cnpj_classe, df_diario.id_subclasse).agg(  # um grupo por fundo
    F.first(df_diario.tp_fundo_classe).alias("tp_fundo_classe"),  # tipo (igual em todas as linhas do fundo)
    F.min(df_diario.dt_comptc).alias("dt_inicio"),  # primeiro dia com cota
    F.max(df_diario.dt_comptc).alias("dt_fim"),  # último dia com cota
    F.count("*").alias("dias_com_cota"),  # quantos dias o fundo informou
    F.min_by(df_diario.cota, df_diario.dt_comptc).alias("cota_inicio"),  # cota do primeiro dia
    F.max_by(df_diario.cota, df_diario.dt_comptc).alias("cota_fim"),  # cota do último dia
    (F.stddev_samp(df_diario.retorno_dia) * math.sqrt(DIAS_UTEIS_ANO)).alias("volatilidade_anual"),  # risco anualizado
    F.min(df_diario.drawdown_dia).alias("max_drawdown"),  # pior queda desde um pico (número negativo ou 0)
    F.max(F.abs(df_diario.retorno_dia)).alias("maior_retorno_abs_dia"),  # maior oscilação de um dia (detecta erro de dado)
    F.sum(df_diario.captacao_liquida_dia).alias("captacao_liquida"),  # dinheiro líquido que entrou no período
    F.max_by(df_diario.vl_patrim_liq, df_diario.dt_comptc).alias("pl_final"),  # patrimônio no último dia
    F.max_by(df_diario.nr_cotst, df_diario.dt_comptc).alias("nr_cotst_final"),  # cotistas no último dia
)

# COMMAND ----------

# MAGIC %md ## 4. CDI acumulado no período de cada fundo
# MAGIC Produto de (1 + taxa) feito com `exp(soma(ln(1 + taxa)))`. Calculamos uma vez por período distinto (poucos), e não por fundo (milhares).

# COMMAND ----------

df_periodos = df_fundo.select(df_fundo.dt_inicio, df_fundo.dt_fim).distinct()  # combinações únicas de início e fim

df_cdi_periodo = (
    df_periodos.join(  # junta cada período com os dias de CDI dentro dele
        df_cdi,
        (df_cdi.data >= df_periodos.dt_inicio) & (df_cdi.data < df_periodos.dt_fim),  # do início até a véspera do fim
        "left",  # período de 1 dia não tem CDI: fica com nulo
    )
    .groupBy(df_periodos.dt_inicio, df_periodos.dt_fim)  # um grupo por período
    .agg(
        (F.exp(F.sum(F.log1p(df_cdi.taxa_dia.cast("double")))) - 1).alias("cdi_periodo"),  # ∏(1 + taxa) − 1
        F.count(df_cdi.data).alias("dias_cdi"),  # dias úteis de CDI no período
    )
)

# COMMAND ----------

# MAGIC %md ## 5. Comparação com o CDI, elegibilidade e cadastro

# COMMAND ----------

df_comp = df_fundo.join(df_cdi_periodo, on=["dt_inicio", "dt_fim"], how="left")  # cada fundo recebe o CDI do seu período

df_comp = (
    df_comp.withColumn("rentab_periodo", df_comp.cota_fim / df_comp.cota_inicio - 1)  # rentabilidade do fundo no período
    .withColumn("periodo_completo", (df_comp.dt_inicio == F.lit(DT_INI_JANELA)) & (df_comp.dt_fim == F.lit(DT_FIM_JANELA)))  # cobre a janela toda
    .withColumn("retorno_suspeito", df_comp.maior_retorno_abs_dia > LIMITE_RETORNO_DIA_SUSPEITO)  # algum dia acima de ±50%
)

df_comp = (
    df_comp.withColumn("excesso_cdi", df_comp.rentab_periodo - df_comp.cdi_periodo)  # quanto rendeu acima (ou abaixo) do CDI
    .withColumn("pct_cdi", F.when(df_comp.cdi_periodo > 0, df_comp.rentab_periodo / df_comp.cdi_periodo))  # % do CDI (nulo se não há CDI)
    .withColumn("bate_cdi", df_comp.rentab_periodo > df_comp.cdi_periodo)  # a resposta: bateu o CDI?
    .withColumn("elegivel", df_comp.periodo_completo & ~F.coalesce(df_comp.retorno_suspeito, F.lit(False)))  # entra no ranking?
    .withColumn(  # motivo de não ser elegível, para transparência
        "motivo_inelegivel",
        F.when(~df_comp.periodo_completo, F.lit("período incompleto"))  # abriu ou fechou no meio da janela
        .when(df_comp.retorno_suspeito, F.lit("retorno diário acima de ±50%")),  # erro de dado ou reset de cota
    )
)

df_classe_sel = df_classe.select(  # atributos do cadastro que interessam ao dashboard
    df_classe.cnpj_classe,  # chave do join
    df_classe.denominacao_social,  # nome do fundo
    df_classe.classificacao,  # Renda Fixa, Multimercado, Ações...
    df_classe.classificacao_anbima,  # classificação de mercado
    df_classe.indicador_desempenho,  # benchmark declarado
    df_classe.publico_alvo,  # Geral, Qualificado, Profissional
    df_classe.exclusivo,  # fundo de um cotista só
    df_classe.situacao,  # situação atual no cadastro
)

df_gold = df_comp.join(df_classe_sel, on="cnpj_classe", how="left")  # left: fundo sem cadastro continua na tabela
df_gold = (
    df_gold.withColumn(  # o fundo promete CDI?
        "benchmark_cdi", F.coalesce(df_gold.indicador_desempenho == BENCHMARK_CDI, F.lit(False))  # sem cadastro = falso
    )
    .withColumn(  # qualquer investidor pode comprar? (não exclusivo e aberto ao público geral)
        "fundo_varejo",
        F.coalesce((df_gold.exclusivo == "N") & (df_gold.publico_alvo == PUBLICO_VAREJO), F.lit(False)),  # sem cadastro = falso
    )
    .withColumn("_gold_ts", F.current_timestamp())  # momento do processamento
)

df_gold = df_gold.select(  # ordem das colunas: identificação, período, resposta, métricas, contexto
    "cnpj_classe", "id_subclasse", "denominacao_social", "tp_fundo_classe", "classificacao", "classificacao_anbima",
    "indicador_desempenho", "benchmark_cdi", "fundo_varejo", "publico_alvo", "exclusivo", "situacao",
    "dt_inicio", "dt_fim", "dias_com_cota", "dias_cdi", "periodo_completo", "elegivel", "motivo_inelegivel",
    "cota_inicio", "cota_fim", "rentab_periodo", "cdi_periodo", "excesso_cdi", "pct_cdi", "bate_cdi",
    "volatilidade_anual", "max_drawdown", "maior_retorno_abs_dia", "retorno_suspeito",
    "captacao_liquida", "pl_final", "nr_cotst_final", "_gold_ts",
)

# COMMAND ----------

# MAGIC %md ## 6. Escrita

# COMMAND ----------

(
    df_gold.write.format("delta")  # grava em Delta
    .mode("overwrite")  # recarga completa: idempotente
    .option("overwriteSchema", True)  # permite mudar colunas entre versões
    .saveAsTable(TABELA_GOLD_DESEMPENHO)  # tabela gerenciada no Unity Catalog
)
spark.sql(f"COMMENT ON TABLE {TABELA_GOLD_DESEMPENHO} IS 'Gold: desempenho de cada fundo vs CDI no período (1 linha por classe+subclasse). Ranking: filtrar elegivel = true'")  # documentação no catálogo

# COMMAND ----------

# MAGIC %md ## 7. Checagens de qualidade

# COMMAND ----------

df_check = spark.table(TABELA_GOLD_DESEMPENHO)  # lê o que foi gravado
df_eleg = df_check.filter(df_check.elegivel)  # só os fundos do ranking
qtd_gold = df_check.count()  # fundos na Gold
qtd_eleg = df_eleg.count()  # fundos elegíveis
qtd_fundos_silver = df_cota.select(df_cota.cnpj_classe, df_cota.id_subclasse).distinct().count()  # fundos na Silver

checar(qtd_gold == qtd_fundos_silver, f"todo fundo da Silver está na Gold ({qtd_gold})")  # reconciliação
checar(qtd_gold == df_check.select(df_check.cnpj_classe, df_check.id_subclasse).distinct().count(), "1 linha por fundo")  # grão
checar(qtd_eleg > 0, f"há fundos elegíveis ({qtd_eleg})")  # o ranking não pode ficar vazio
checar(df_eleg.select(df_eleg.cdi_periodo).distinct().count() == 1, "todos os elegíveis comparam com o MESMO CDI")  # mesma janela
checar(df_eleg.filter(df_eleg.pct_cdi.isNull() | df_eleg.volatilidade_anual.isNull()).count() == 0, "elegíveis têm pct_cdi e volatilidade")  # métricas completas
checar(df_check.filter((df_check.max_drawdown > 0) | (df_check.max_drawdown < -1)).count() == 0, "drawdown entre -100% e 0")  # faixa válida
checar(df_check.filter(df_check.elegivel & df_check.motivo_inelegivel.isNotNull()).count() == 0, "elegível não tem motivo de exclusão")  # coerência

cdi_janela = df_cdi.filter((df_cdi.data >= F.lit(DT_INI_JANELA)) & (df_cdi.data < F.lit(DT_FIM_JANELA)))  # CDI da janela, calculado à parte
cdi_esperado = cdi_janela.agg(F.exp(F.sum(F.log1p(cdi_janela.taxa_dia.cast("double")))) - 1).first()[0]  # acumulado independente
cdi_gold = df_eleg.select(df_eleg.cdi_periodo).first()[0]  # o que a Gold gravou
checar(abs(cdi_gold - cdi_esperado) < 1e-12, f"CDI da janela confere com o cálculo independente ({cdi_gold:.4%})")  # reconciliação do CDI

# COMMAND ----------

# MAGIC %md ## 8. A resposta: quantos fundos batem o CDI?

# COMMAND ----------

display(  # entre os elegíveis: por tipo de investidor e por promessa de benchmark
    df_eleg.groupBy(df_eleg.fundo_varejo, df_eleg.benchmark_cdi)  # varejo vs não; promete CDI vs não promete
    .agg(
        F.count("*").alias("fundos"),  # quantos fundos
        F.sum(df_eleg.bate_cdi.cast("int")).alias("batem_cdi"),  # quantos bateram
        F.round(F.avg(df_eleg.bate_cdi.cast("int")) * 100, 1).alias("pct_que_bate"),  # % que bateu
        F.round(F.expr("percentile(pct_cdi, 0.5)") * 100, 1).alias("mediana_pct_cdi"),  # fundo típico rende X% do CDI
    )
    .orderBy("fundo_varejo", "benchmark_cdi")  # ordem fixa para leitura
)
