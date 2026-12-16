# Modelo de dados (ERD)

> Bronze e Silver estão implementadas e validadas. A Gold ainda é uma proposta e será revisada na fase dela.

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

## Silver: limpa, tipada, uma linha por chave

Todas as tabelas carregam a linhagem (`_source_file`, `_ingestion_ts` da Bronze) e `_silver_ts`.
A ligação com o CDI é por data (`dt_comptc = data`), e não por chave estrangeira: fim de semana tem cota em alguns fundos, mas não tem CDI.

```mermaid
erDiagram
    SILVER_CLASSE_FUNDO ||--o{ SILVER_COTA_DIARIA : "cnpj_classe (14 dígitos)"
    SILVER_COTA_DIARIA }o..o| SILVER_CDI_DIARIO : "dt_comptc = data"

    SILVER_COTA_DIARIA {
        string cnpj_classe PK "só dígitos"
        string id_subclasse PK "'' = sem subclasse"
        date dt_comptc PK
        string tp_fundo_classe
        decimal vl_quota "DECIMAL(27,12), maior que 0"
        decimal vl_total "DECIMAL(20,2)"
        decimal vl_patrim_liq "pode ser negativo"
        decimal captc_dia
        decimal resg_dia
        int nr_cotst
    }
    SILVER_CLASSE_FUNDO {
        string cnpj_classe PK "só dígitos"
        int id_registro_classe
        int id_registro_fundo
        string denominacao_social
        string tipo_classe
        string classificacao
        string classificacao_anbima
        string indicador_desempenho "benchmark declarado"
        string situacao
        date dt_inicio_situacao
        date dt_inicio
        string forma_condominio
        string exclusivo
        string publico_alvo
        decimal patrimonio_liquido
        date dt_patrimonio_liquido
    }
    SILVER_CDI_DIARIO {
        date data PK "só dias úteis"
        decimal taxa_dia_pct "% ao dia: 0.051660"
        decimal taxa_dia "fração ao dia: 0.00051660"
    }
```

## Gold: proposta

```mermaid
erDiagram
    SILVER_CLASSE_FUNDO ||--o{ GOLD_FUNDO_DESEMPENHO : "cnpj_classe"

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
