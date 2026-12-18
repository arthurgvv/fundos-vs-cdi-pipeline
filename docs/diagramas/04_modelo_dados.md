# Modelo de dados (ERD)

> Bronze, Silver e Gold estão implementadas e validadas.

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

## Gold: desempenho por fundo

1 linha por fundo (`cnpj_classe + id_subclasse`) na janela inteira. O ranking usa só `elegivel = true`.

```mermaid
erDiagram
    SILVER_COTA_DIARIA }o--|| GOLD_FUNDO_DESEMPENHO : "agrega por cnpj_classe + id_subclasse"
    SILVER_CLASSE_FUNDO |o..o{ GOLD_FUNDO_DESEMPENHO : "left join cnpj_classe"
    SILVER_CDI_DIARIO }o..o{ GOLD_FUNDO_DESEMPENHO : "acumulado de dt_inicio até a véspera de dt_fim"

    GOLD_FUNDO_DESEMPENHO {
        string cnpj_classe PK
        string id_subclasse PK
        string denominacao_social
        string tp_fundo_classe
        string classificacao
        string classificacao_anbima
        string indicador_desempenho
        boolean benchmark_cdi "promete CDI"
        boolean fundo_varejo "não exclusivo, público geral"
        string publico_alvo
        string exclusivo
        string situacao
        date dt_inicio
        date dt_fim
        long dias_com_cota
        long dias_cdi
        boolean periodo_completo "cota no 1º e no último dia da janela"
        boolean elegivel "entra no ranking"
        string motivo_inelegivel
        double cota_inicio
        double cota_fim
        double rentab_periodo
        double cdi_periodo
        double excesso_cdi
        double pct_cdi "1,0 = 100% do CDI"
        boolean bate_cdi "a resposta"
        double volatilidade_anual
        double max_drawdown
        double maior_retorno_abs_dia
        boolean retorno_suspeito "algum dia acima de ±50%"
        decimal captacao_liquida
        decimal pl_final
        int nr_cotst_final
        timestamp _gold_ts
    }
```
