# Modelo de dados (ERD)

> Versão inicial. A Bronze está fechada; Silver e Gold são a proposta atual e serão revisadas
> quando chegarmos nessas fases.

## Bronze: espelho da fonte

Todas as colunas da fonte entram como `STRING`, com os mesmos nomes. Somam-se duas colunas de controle.

```mermaid
erDiagram
    BRONZE_INF_DIARIO_FI {
        string TP_FUNDO_CLASSE
        string CNPJ_FUNDO_CLASSE
        string ID_SUBCLASSE
        string DT_COMPTC
        string VL_TOTAL
        string VL_QUOTA
        string VL_PATRIM_LIQ
        string CAPTC_DIA
        string RESG_DIA
        string NR_COTST
        timestamp _ingestion_ts
        string _source_file
    }
    BRONZE_REGISTRO_CLASSE {
        string CNPJ_Classe
        string Denominacao_Social
        string Tipo_Classe
        string Classificacao
        string Indicador_Desempenho
        string Situacao
        string etc "demais colunas do CSV"
        timestamp _ingestion_ts
        string _source_file
    }
    BRONZE_CDI_DIARIO {
        string data "dd/MM/yyyy"
        string valor "% ao dia"
        timestamp _ingestion_ts
        string _source_file
    }
```

## Silver e Gold: proposta

```mermaid
erDiagram
    SILVER_CLASSE_FUNDO ||--o{ SILVER_COTA_DIARIA : "cnpj_classe"
    SILVER_COTA_DIARIA }o--|| SILVER_CDI_DIARIO : "data = dt_comptc"
    SILVER_CLASSE_FUNDO ||--o{ GOLD_FUNDO_DESEMPENHO : "cnpj_classe"

    SILVER_CLASSE_FUNDO {
        string cnpj_classe PK
        string denominacao_social
        string tipo_classe
        string classificacao
        string indicador_desempenho
        string situacao
    }
    SILVER_COTA_DIARIA {
        string cnpj_classe PK
        string id_subclasse PK "vazio = classe sem subclasse"
        date dt_comptc PK
        decimal vl_quota "maior que 0"
        decimal vl_patrim_liq
        decimal captc_dia
        decimal resg_dia
        int nr_cotst
    }
    SILVER_CDI_DIARIO {
        date data PK
        decimal taxa_dia "fração ao dia: 0.00050788"
    }
    GOLD_FUNDO_DESEMPENHO {
        string cnpj_classe PK
        string id_subclasse PK
        date dt_inicio
        date dt_fim
        decimal rentab_periodo
        decimal cdi_periodo
        decimal pct_cdi
        decimal volatilidade_anual
        decimal max_drawdown
        decimal captacao_liquida
        boolean bate_cdi
    }
```
