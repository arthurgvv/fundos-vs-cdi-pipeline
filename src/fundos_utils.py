"""Funções reutilizáveis do pipeline, separadas dos notebooks para poderem ter testes unitários.

Usadas pela Silver (deduplicação) e pela Gold (métricas). Testes em tests/test_fundos_utils.py.
"""
from pyspark.sql import Window  # janelas: ranking por chave, lag e máximo acumulado
from pyspark.sql import functions as F  # funções do Spark


def manter_primeira_por_chave(df, colunas_chave, ordenacao):
    """Deixa 1 linha por chave: a primeira segundo `ordenacao` (lista de colunas com .asc()/.desc())."""
    janela = Window.partitionBy(*colunas_chave).orderBy(*ordenacao)  # um grupo por chave, na ordem de preferência
    df_numerado = df.withColumn("ordem_dedup", F.row_number().over(janela))  # 1 = linha preferida de cada chave
    return df_numerado.filter(df_numerado.ordem_dedup == 1).drop("ordem_dedup")  # fica só a preferida, sem a coluna auxiliar


def adicionar_metricas_diarias(df_cota):
    """Acrescenta cota (double), retorno_dia, drawdown_dia e captacao_liquida_dia a cada linha de cota."""
    janela_fundo = Window.partitionBy(df_cota.cnpj_classe, df_cota.id_subclasse).orderBy(df_cota.dt_comptc)  # cada fundo em ordem de data
    janela_ate_hoje = janela_fundo.rowsBetween(Window.unboundedPreceding, Window.currentRow)  # do primeiro dia até o atual

    df = (
        df_cota.withColumn("cota", df_cota.vl_quota.cast("double"))  # double para estatística
        .withColumn("cota_anterior", F.lag(df_cota.vl_quota.cast("double")).over(janela_fundo))  # cota do dia anterior
        .withColumn("pico", F.max(df_cota.vl_quota.cast("double")).over(janela_ate_hoje))  # maior cota até o dia
    )
    return (
        df.withColumn("retorno_dia", df.cota / df.cota_anterior - 1)  # retorno do dia (nulo no primeiro dia)
        .withColumn("drawdown_dia", df.cota / df.pico - 1)  # distância do pico (0 = no topo)
        .withColumn("captacao_liquida_dia", df.captc_dia - df.resg_dia)  # entrada menos saída de dinheiro
    )


def calcular_cdi_periodo(df_periodos, df_cdi):
    """Para cada (dt_inicio, dt_fim): CDI composto dos dias úteis de dt_inicio até a véspera de dt_fim, e quantos dias entraram."""
    return (
        df_periodos.join(  # cada período com os dias de CDI dentro dele
            df_cdi,
            (df_cdi.data >= df_periodos.dt_inicio) & (df_cdi.data < df_periodos.dt_fim),  # do início até a véspera do fim
            "left",  # período sem dias de CDI fica com nulo
        )
        .groupBy(df_periodos.dt_inicio, df_periodos.dt_fim)  # um grupo por período
        .agg(
            (F.exp(F.sum(F.log1p(df_cdi.taxa_dia.cast("double")))) - 1).alias("cdi_periodo"),  # ∏(1 + taxa) − 1
            F.count(df_cdi.data).alias("dias_cdi"),  # dias úteis de CDI no período
        )
    )


def comparar_com_cdi(df, dt_ini_janela, dt_fim_janela, limite_retorno_dia):
    """Recebe 1 linha por fundo (cota_inicio, cota_fim, cdi_periodo, datas, maior_retorno_abs_dia) e acrescenta a comparação e a elegibilidade."""
    df = (
        df.withColumn("rentab_periodo", df.cota_fim / df.cota_inicio - 1)  # rentabilidade do fundo no período
        .withColumn("periodo_completo", (df.dt_inicio == F.lit(dt_ini_janela)) & (df.dt_fim == F.lit(dt_fim_janela)))  # cobre a janela toda
        .withColumn("retorno_suspeito", F.coalesce(df.maior_retorno_abs_dia > limite_retorno_dia, F.lit(False)))  # algum dia acima do limite
    )
    return (
        df.withColumn("excesso_cdi", df.rentab_periodo - df.cdi_periodo)  # quanto rendeu acima (ou abaixo) do CDI
        .withColumn("pct_cdi", F.when(df.cdi_periodo > 0, df.rentab_periodo / df.cdi_periodo))  # % do CDI (nulo sem CDI)
        .withColumn("bate_cdi", df.rentab_periodo > df.cdi_periodo)  # bateu o CDI?
        .withColumn("elegivel", df.periodo_completo & ~df.retorno_suspeito)  # entra no ranking?
        .withColumn(  # motivo de não ser elegível
            "motivo_inelegivel",
            F.when(~df.periodo_completo, F.lit("período incompleto"))  # abriu ou fechou no meio da janela
            .when(df.retorno_suspeito, F.lit("retorno diário acima de ±50%")),  # erro de dado ou reset de cota
        )
    )
