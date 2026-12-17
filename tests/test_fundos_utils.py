"""Testes unitários de src/fundos_utils.py.

Cada teste monta um DataFrame pequeno, com resultado conhecido de cabeça, aplica 1 função e confere.
Rodam no Databricks pelo notebook tests/run_unit_tests.
"""
from datetime import date  # datas dos DataFrames de teste

import pytest  # approx para comparar números decimais

from fundos_utils import (  # funções testadas
    adicionar_metricas_diarias,
    calcular_cdi_periodo,
    comparar_com_cdi,
    manter_primeira_por_chave,
)

COLUNAS_COTA = "cnpj_classe string, id_subclasse string, dt_comptc date, vl_quota double, captc_dia double, resg_dia double"  # schema mínimo de cota


# ---------- Deduplicação (Silver) ----------

def test_dedup_mantem_a_carga_mais_recente(spark):
    df = spark.createDataFrame(  # mesma chave em duas cargas; a de ts=2 é a mais recente
        [("A", 1, "velho"), ("A", 2, "novo"), ("B", 1, "unico")], "chave string, ts int, valor string"
    )
    resultado = manter_primeira_por_chave(df, ["chave"], [df.ts.desc()])  # mais recente primeiro
    assert sorted((r.chave, r.valor) for r in resultado.collect()) == [("A", "novo"), ("B", "unico")]  # 1 por chave, a mais nova


def test_dedup_cadastro_prefere_nao_cancelada_mesmo_mais_antiga(spark):
    df = spark.createDataFrame(  # regra D14: não cancelada vence, mesmo com situação mais antiga
        [("X", "Cancelado", date(2025, 6, 1), 2), ("X", "Em Funcionamento Normal", date(2024, 1, 1), 1)],
        "cnpj string, situacao string, dt date, id int",
    )
    ordem = [(df.situacao == "Cancelado").asc_nulls_last(), df.dt.desc_nulls_last(), df.id.desc_nulls_last()]  # mesma ordem do notebook
    assert manter_primeira_por_chave(df, ["cnpj"], ordem).first().situacao == "Em Funcionamento Normal"  # a ativa ficou


def test_dedup_cadastro_situacao_nula_fica_por_ultimo(spark):
    df = spark.createDataFrame(  # situação desconhecida não pode vencer uma conhecida
        [("X", None, date(2026, 1, 1), 9), ("X", "Cancelado", date(2020, 1, 1), 1)], "cnpj string, situacao string, dt date, id int"
    )
    ordem = [(df.situacao == "Cancelado").asc_nulls_last(), df.dt.desc_nulls_last(), df.id.desc_nulls_last()]  # mesma ordem do notebook
    assert manter_primeira_por_chave(df, ["cnpj"], ordem).first().situacao == "Cancelado"  # nulo ficou por último


# ---------- Métricas diárias (Gold) ----------

def test_retorno_diario_e_nulo_no_primeiro_dia(spark):
    df = spark.createDataFrame(  # cota 100 → 110 → 99: +10% e depois −10%
        [("F", "", date(2026, 9, d), q, 0.0, 0.0) for d, q in [(1, 100.0), (2, 110.0), (3, 99.0)]], COLUNAS_COTA
    )
    linhas = adicionar_metricas_diarias(df).orderBy("dt_comptc").collect()  # em ordem de data
    assert linhas[0].retorno_dia is None  # primeiro dia não tem dia anterior
    assert linhas[1].retorno_dia == pytest.approx(0.10)  # 110 / 100 − 1
    assert linhas[2].retorno_dia == pytest.approx(-0.10)  # 99 / 110 − 1


def test_drawdown_mede_a_queda_desde_o_pico(spark):
    df = spark.createDataFrame(  # pico em 120, cai para 90 (−25%), depois novo pico 130
        [("F", "", date(2026, 9, d), q, 0.0, 0.0) for d, q in [(1, 100.0), (2, 120.0), (3, 90.0), (4, 130.0)]], COLUNAS_COTA
    )
    dd = [r.drawdown_dia for r in adicionar_metricas_diarias(df).orderBy("dt_comptc").collect()]  # drawdown de cada dia
    assert dd == pytest.approx([0.0, 0.0, -0.25, 0.0])  # 90 / 120 − 1 = −25%; nos picos é 0


def test_retorno_nao_mistura_fundos(spark):
    df = spark.createDataFrame(  # dois fundos no mesmo dia: o lag tem que ficar dentro de cada fundo
        [("F1", "", date(2026, 9, 1), 100.0, 0.0, 0.0), ("F2", "", date(2026, 9, 1), 5.0, 0.0, 0.0),
         ("F1", "", date(2026, 9, 2), 101.0, 0.0, 0.0), ("F2", "", date(2026, 9, 2), 5.5, 0.0, 0.0)], COLUNAS_COTA
    )
    linhas = adicionar_metricas_diarias(df).filter("dt_comptc = '2026-09-02'").orderBy("cnpj_classe").collect()  # segundo dia
    assert [r.retorno_dia for r in linhas] == pytest.approx([0.01, 0.10])  # F1 +1%, F2 +10%


def test_captacao_liquida_dia(spark):
    df = spark.createDataFrame([("F", "", date(2026, 9, 1), 1.0, 500.0, 200.0)], COLUNAS_COTA)  # entrou 500, saiu 200
    assert adicionar_metricas_diarias(df).first().captacao_liquida_dia == pytest.approx(300.0)  # líquido = 300


# ---------- CDI acumulado (Gold) ----------

def test_cdi_e_composto_e_nao_somado(spark):
    periodos = spark.createDataFrame([(date(2026, 9, 1), date(2026, 9, 3))], "dt_inicio date, dt_fim date")  # entra 01/09 e 02/09
    cdi = spark.createDataFrame([(date(2026, 9, 1), 0.01), (date(2026, 9, 2), 0.01)], "data date, taxa_dia double")  # 1% ao dia
    r = calcular_cdi_periodo(periodos, cdi).first()  # um período só
    assert r.cdi_periodo == pytest.approx(0.0201)  # 1,01 × 1,01 − 1 = 2,01% (somar daria 2%)
    assert r.dias_cdi == 2  # dois dias úteis


def test_cdi_inclui_o_inicio_e_exclui_o_ultimo_dia(spark):
    periodos = spark.createDataFrame([(date(2026, 9, 2), date(2026, 9, 4))], "dt_inicio date, dt_fim date")  # 02/09 a 04/09
    cdi = spark.createDataFrame(  # só os dias 02 e 03 podem entrar
        [(date(2026, 9, d), t) for d, t in [(1, 0.5), (2, 0.01), (3, 0.02), (4, 0.5)]], "data date, taxa_dia double"
    )
    r = calcular_cdi_periodo(periodos, cdi).first()  # um período só
    assert r.dias_cdi == 2  # 02 e 03
    assert r.cdi_periodo == pytest.approx(1.01 * 1.02 - 1)  # sem o dia 01 (antes) e sem o dia 04 (último dia)


def test_cdi_de_periodo_sem_dias_uteis_e_nulo(spark):
    periodos = spark.createDataFrame([(date(2026, 9, 5), date(2026, 9, 5))], "dt_inicio date, dt_fim date")  # fundo com 1 dia só
    cdi = spark.createDataFrame([(date(2026, 9, 5), 0.01)], "data date, taxa_dia double")  # o próprio dia não entra
    r = calcular_cdi_periodo(periodos, cdi).first()  # um período só
    assert r.cdi_periodo is None and r.dias_cdi == 0  # sem CDI para comparar


# ---------- Comparação e elegibilidade (Gold) ----------

def _fundo(spark, dt_ini, dt_fim, cota_ini, cota_fim, cdi, maior_ret):
    """Monta 1 linha de fundo já agregada, no formato que comparar_com_cdi espera."""
    return spark.createDataFrame(  # uma linha com as colunas mínimas
        [(dt_ini, dt_fim, cota_ini, cota_fim, cdi, maior_ret)],
        "dt_inicio date, dt_fim date, cota_inicio double, cota_fim double, cdi_periodo double, maior_retorno_abs_dia double",
    )


INI, FIM = date(2026, 9, 1), date(2026, 11, 30)  # janela usada nos testes


def test_fundo_que_bate_o_cdi(spark):
    r = comparar_com_cdi(_fundo(spark, INI, FIM, 100.0, 105.0, 0.04, 0.01), INI, FIM, 0.5).first()  # rendeu 5% com CDI de 4%
    assert r.bate_cdi is True  # 5% > 4%
    assert r.pct_cdi == pytest.approx(1.25)  # 125% do CDI
    assert r.excesso_cdi == pytest.approx(0.01)  # 1 ponto percentual acima
    assert r.elegivel is True and r.motivo_inelegivel is None  # período completo e sem erro de dado


def test_fundo_que_nao_bate_o_cdi(spark):
    r = comparar_com_cdi(_fundo(spark, INI, FIM, 100.0, 103.0, 0.04, 0.01), INI, FIM, 0.5).first()  # rendeu 3% com CDI de 4%
    assert r.bate_cdi is False and r.pct_cdi == pytest.approx(0.75)  # 75% do CDI


def test_periodo_incompleto_nao_e_elegivel(spark):
    r = comparar_com_cdi(_fundo(spark, date(2026, 10, 1), FIM, 100.0, 105.0, 0.02, 0.01), INI, FIM, 0.5).first()  # começou em outubro
    assert r.elegivel is False and r.motivo_inelegivel == "período incompleto"  # fica fora do ranking, com motivo


def test_retorno_suspeito_nao_e_elegivel(spark):
    r = comparar_com_cdi(_fundo(spark, INI, FIM, 100.0, 900.0, 0.04, 7.0), INI, FIM, 0.5).first()  # dia com +700%
    assert r.elegivel is False and r.motivo_inelegivel == "retorno diário acima de ±50%"  # erro de dado sinalizado


def test_pct_cdi_nulo_sem_cdi(spark):
    r = comparar_com_cdi(_fundo(spark, FIM, FIM, 100.0, 100.0, None, None), INI, FIM, 0.5).first()  # fundo de 1 dia
    assert r.pct_cdi is None and r.retorno_suspeito is False  # sem divisão por nulo; sem retorno não é suspeito
