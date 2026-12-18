# Linhagem das colunas: da fonte até a Gold

De onde vem cada coluna e qual transformação ela sofre no caminho. É o mapa para responder
"este número veio de onde?". As fórmulas da Gold em detalhe estão em [06_calculo_metricas.md](06_calculo_metricas.md).

## Informe diário → `cota_diaria`

```mermaid
flowchart LR
    subgraph F[CSV da CVM]
        f1[CNPJ_FUNDO_CLASSE<br/>00.017.024/0001-53]
        f2[ID_SUBCLASSE<br/>vazio ou código]
        f3[DT_COMPTC<br/>texto 2026-10-01]
        f4[VL_QUOTA<br/>texto 44.990762600000]
        f5[VL_PATRIM_LIQ · CAPTC_DIA<br/>RESG_DIA · VL_TOTAL]
        f6[NR_COTST]
    end
    subgraph B[fundos_bronze.inf_diario_fi]
        b[mesmas colunas<br/>tudo STRING<br/>+ _source_file, _ingestion_ts]
    end
    subgraph S[fundos_silver.cota_diaria]
        s1[cnpj_classe<br/>00017024000153]
        s2[id_subclasse<br/>'' se nulo]
        s3[dt_comptc DATE]
        s4[vl_quota DECIMAL 27,12]
        s5[vl_patrim_liq · captc_dia<br/>resg_dia · vl_total DECIMAL 20,2]
        s6[nr_cotst INT]
    end
    f1 & f2 & f3 & f4 & f5 & f6 --> b
    b -->|regexp_replace: só dígitos| s1
    b -->|coalesce com ''| s2
    b -->|try_to_date yyyy-MM-dd| s3
    b -->|try_cast + filtro: maior que 0| s4
    b -->|try_cast| s5
    b -->|try_cast| s6
```

## Cadastro → `classe_fundo`

```mermaid
flowchart LR
    c1[registro_classe.csv<br/>CNPJ_Classe só dígitos<br/>37.190 linhas] --> cb[fundos_bronze.registro_classe<br/>tudo STRING]
    cb -->|snake_case, nullif trim, try_cast, try_to_date| ct[tipado]
    ct -->|1 por CNPJ: não cancelada, situação mais recente,<br/>maior id_registro_classe| cs[fundos_silver.classe_fundo<br/>37.178 linhas]
```

## CDI → `cdi_diario`

```mermaid
flowchart LR
    j[JSON da API BCB<br/>data: 01/09/2026<br/>valor: 0.051660] --> jb[fundos_bronze.cdi_diario<br/>data, valor STRING]
    jb -->|try_to_date dd/MM/yyyy| d[data DATE]
    jb -->|try_cast DECIMAL 12,6| p[taxa_dia_pct 0.051660<br/>em %]
    jb -->|try_cast / 100| t[taxa_dia 0.00051660<br/>em fração: entra nas contas]
```

## A chave que liga tudo

```mermaid
flowchart LR
    A[informe: 00.017.024/0001-53] -->|regexp_replace| K((cnpj_classe<br/>00017024000153))
    C[cadastro: 00017024000153] -->|já só dígitos| K
    K --> J[join cota_diaria ↔ classe_fundo<br/>cobertura: 97,8% das classes]
```

## Silver → Gold: de onde sai cada coluna de `fundo_desempenho`

```mermaid
flowchart LR
    subgraph S[Silver]
        q[cota_diaria.vl_quota]
        cp[cota_diaria.captc_dia / resg_dia]
        pl[cota_diaria.vl_patrim_liq / nr_cotst]
        t[cdi_diario.taxa_dia]
        k[classe_fundo.indicador_desempenho]
        e[classe_fundo.exclusivo / publico_alvo]
        n[classe_fundo.denominacao_social / classificacao]
    end
    subgraph G[fundos_gold.fundo_desempenho]
        r[rentab_periodo]
        v[volatilidade_anual]
        dd[max_drawdown]
        cdi[cdi_periodo]
        b[pct_cdi · excesso_cdi · bate_cdi]
        el[elegivel · motivo_inelegivel]
        cl[captacao_liquida]
        fim[pl_final · nr_cotst_final]
        bc[benchmark_cdi]
        vj[fundo_varejo]
        nm[denominacao_social · classificacao]
    end
    q -->|cota_fim / cota_inicio − 1| r
    q -->|retorno diário → desvio padrão × √252| v
    q -->|cota / pico − 1 → mínimo| dd
    q -->|datas e maior retorno diário| el
    t -->|∏ 1 + taxa − 1 no período do fundo| cdi
    r & cdi --> b
    cp -->|Σ captação − resgate| cl
    pl -->|valor do último dia| fim
    k -->|= DI de um dia| bc
    e -->|N e Público Geral| vj
    n -->|left join cnpj_classe| nm
```
