# Databricks notebook source
# MAGIC %md
# MAGIC # Configuração compartilhada
# MAGIC Nomes de catálogo, schemas, Volume e tabelas em **um único lugar**.
# MAGIC Os outros notebooks carregam este com `%run ../00_setup/00_config`.

# COMMAND ----------

import os  # lista e verifica arquivos no Volume
import sys  # caminho de importação do Python

sys.path.append(os.path.abspath("../../src"))  # pasta src/ do repositório (funções com testes unitários); os notebooks ficam em notebooks/<camada>/

# ---------- Unity Catalog ----------
CATALOGO = "workspace"  # catálogo padrão do workspace
SCHEMA_LANDING = "fundos_landing"  # schema que guarda o Volume de arquivos brutos
SCHEMA_BRONZE = "fundos_bronze"  # schema das tabelas Bronze
SCHEMA_SILVER = "fundos_silver"  # schema das tabelas Silver
SCHEMA_GOLD = "fundos_gold"  # schema das tabelas Gold
VOLUME_RAW = "raw"  # nome do Volume dos arquivos brutos

# ---------- Caminhos no Volume (landing) ----------
CAMINHO_RAW = f"/Volumes/{CATALOGO}/{SCHEMA_LANDING}/{VOLUME_RAW}"  # raiz do Volume
PASTA_INF_DIARIO = f"{CAMINHO_RAW}/inf_diario"  # inf_diario_fi_AAAAMM.csv (um por mês)
PASTA_CADASTRO = f"{CAMINHO_RAW}/cadastro"  # registro_classe.csv (retrato completo)
PASTA_CDI = f"{CAMINHO_RAW}/cdi"  # cdi_AAAAMMDD_AAAAMMDD.json (resposta crua da API)

# ---------- Tabelas Bronze ----------
TABELA_INF_DIARIO = f"{CATALOGO}.{SCHEMA_BRONZE}.inf_diario_fi"  # cotas diárias, cópia fiel da CVM
TABELA_REGISTRO_CLASSE = f"{CATALOGO}.{SCHEMA_BRONZE}.registro_classe"  # cadastro das classes
TABELA_CDI = f"{CATALOGO}.{SCHEMA_BRONZE}.cdi_diario"  # CDI diário do BCB

# ---------- Tabelas Silver ----------
TABELA_SILVER_COTA = f"{CATALOGO}.{SCHEMA_SILVER}.cota_diaria"  # 1 linha por classe + subclasse + dia, tipada
TABELA_SILVER_CLASSE = f"{CATALOGO}.{SCHEMA_SILVER}.classe_fundo"  # 1 linha por CNPJ de classe
TABELA_SILVER_CDI = f"{CATALOGO}.{SCHEMA_SILVER}.cdi_diario"  # 1 linha por dia útil, taxa em fração

# ---------- Tabelas Gold ----------
TABELA_GOLD_DESEMPENHO = f"{CATALOGO}.{SCHEMA_GOLD}.fundo_desempenho"  # 1 linha por fundo: métricas vs CDI

# ---------- Parâmetros das métricas ----------
DIAS_UTEIS_ANO = 252  # convenção brasileira para anualizar volatilidade
LIMITE_RETORNO_DIA_SUSPEITO = 0.5  # retorno diário acima de ±50% = erro de dado ou reset de cota
BENCHMARK_CDI = "DI de um dia"  # valor de indicador_desempenho que significa "promete CDI"
PUBLICO_VAREJO = "Público Geral"  # publico_alvo dos fundos que qualquer investidor pode comprar

# ---------- Limites das checagens de qualidade ----------
COBERTURA_MINIMA_CADASTRO = 0.95  # pelo menos 95% das classes com cota precisam achar par no cadastro
TAXA_CDI_MAXIMA_DIA = 0.001  # 0,1% ao dia (~28% ao ano): acima disso o dado está errado
FRACAO_MINIMA_CADASTRO_NOVO = 0.9  # cadastro novo com menos de 90% das linhas do atual = arquivo truncado: não sobrescreve
REMOCAO_MAXIMA_SILVER = 0.05  # se a limpeza remover mais de 5% das linhas, algo mudou na fonte
INTERVALO_MAXIMO_CDI_DIAS = 5  # entre duas datas de CDI cabe no máximo um feriado prolongado; mais que isso = dias faltando
CDI_ANUAL_MINIMO = 0.02  # CDI anualizado plausível: entre 2%...
CDI_ANUAL_MAXIMO = 0.30  # ...e 30% ao ano
MEDIANA_PCT_CDI_FUNDOS_DI = (0.5, 1.5)  # fundos que prometem CDI rendem, tipicamente, entre 50% e 150% do CDI

# ---------- Contratos de layout (colunas esperadas de cada fonte) ----------
COLUNAS_INF_DIARIO = [  # layout pós-Resolução CVM 175; se a CVM mudar, a ingestão para e avisa
    "TP_FUNDO_CLASSE", "CNPJ_FUNDO_CLASSE", "ID_SUBCLASSE", "DT_COMPTC", "VL_TOTAL",
    "VL_QUOTA", "VL_PATRIM_LIQ", "CAPTC_DIA", "RESG_DIA", "NR_COTST",
]
COLUNAS_REGISTRO_CLASSE = ["CNPJ_Classe", "Denominacao_Social", "Situacao"]  # mínimo que a Silver vai usar
COLUNAS_CDI = ["data", "valor"]  # formato da resposta da API do BCB

# COMMAND ----------


def listar_arquivos(pasta, extensao):
    """Lista, em ordem alfabética, os arquivos de `pasta` que terminam com `extensao`."""
    if not os.path.isdir(pasta):  # a pasta precisa existir no Volume
        raise FileNotFoundError(f"Pasta não encontrada: {pasta}")  # falha clara para o job
    nomes = sorted(n for n in os.listdir(pasta) if n.endswith(extensao))  # só os arquivos do tipo certo
    if not nomes:  # pasta vazia não é normal
        raise FileNotFoundError(f"Nenhum arquivo {extensao} em {pasta}")  # falha clara
    return nomes  # ex.: ["inf_diario_fi_202609.csv", "inf_diario_fi_202610.csv"]


def checar(condicao, mensagem):
    """Checagem de qualidade: se `condicao` for falsa, interrompe o notebook (e o job) com `mensagem`."""
    if not condicao:  # a regra foi violada
        raise ValueError(f"Falha de qualidade: {mensagem}")  # o job para e dispara o alerta
    print(f"OK {mensagem}")  # registra no log que a checagem passou


def avisar(condicao, mensagem):
    """Checagem de nível AVISO: se `condicao` for falsa, registra no log mas NÃO para o job (problema tolerável)."""
    if not condicao:  # a regra foi violada, mas não compromete o resultado
        print(f"AVISO {mensagem}")  # fica no log da execução para investigar
    else:  # a regra passou
        print(f"OK {mensagem}")  # registra no log que a checagem passou
