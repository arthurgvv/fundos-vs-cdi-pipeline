# Cálculo das métricas da Gold

Como cada métrica de `fundos_gold.fundo_desempenho` sai da Silver. O grão é **1 linha por fundo**
(`cnpj_classe + id_subclasse`) para a janela inteira de dados (hoje, 01/09 a 30/11/2026).

## Visão geral

```mermaid
flowchart TB
    subgraph S[Silver]
        C[(cota_diaria<br/>1 linha por fundo + dia)]
        I[(cdi_diario<br/>taxa_dia em fração)]
        K[(classe_fundo<br/>nome, classificação, benchmark)]
    end

    C -->|lag da cota| R[retorno_dia<br/>cota_t / cota_t-1 − 1]
    C -->|máximo acumulado da cota| P[pico até o dia<br/>drawdown_dia = cota / pico − 1]

    C --> A{{agrega por fundo}}
    R --> A
    P --> A

    A --> M1[rentab_periodo<br/>cota_fim / cota_inicio − 1]
    A --> M2[volatilidade_anual<br/>desvio padrão do retorno_dia × √252]
    A --> M3[max_drawdown<br/>menor drawdown_dia]
    A --> M4[captacao_liquida<br/>Σ captc_dia − resg_dia]

    I -->|dias úteis de dt_inicio até a véspera de dt_fim| CDI[cdi_periodo<br/>exp Σ ln 1 + taxa_dia − 1]
    A -->|dt_inicio, dt_fim do fundo| CDI

    M1 & CDI --> B[pct_cdi = rentab / cdi<br/>excesso_cdi = rentab − cdi<br/>bate_cdi = rentab maior que cdi]
    A --> E[elegivel<br/>período completo E sem retorno diário acima de ±50%]
    K -->|left join cnpj_classe| G[(fundo_desempenho)]
    B & M2 & M3 & M4 & E --> G
```

## Fórmulas

| Métrica | Fórmula | Exemplo / leitura |
|---|---|---|
| `retorno_dia` | `cota_t / cota_(t-1) − 1` (`lag` na janela do fundo, ordenada por data) | 44,9908 → 45,0096 = +0,042% |
| `rentab_periodo` | `cota_fim / cota_inicio − 1` | igual a juntar todos os retornos diários |
| `cdi_periodo` | `∏(1 + taxa_dia) − 1` nos dias úteis com `dt_inicio ≤ data < dt_fim`, calculado como `exp(Σ ln(1 + taxa_dia)) − 1` | ~0,0517% a.d. × ~61 dias ≈ 3,2% |
| `pct_cdi` | `rentab_periodo / cdi_periodo` | 1,10 = rendeu 110% do CDI |
| `excesso_cdi` | `rentab_periodo − cdi_periodo` | em pontos percentuais, positivo = bateu |
| `bate_cdi` | `rentab_periodo > cdi_periodo` | a resposta da pergunta de negócio |
| `volatilidade_anual` | `stddev_samp(retorno_dia) × √252` | risco: quanto a cota oscila |
| `max_drawdown` | `min(cota_t / max(cota até t) − 1)` | pior queda desde um pico; −0,05 = caiu 5% do topo |
| `captacao_liquida` | `Σ (captc_dia − resg_dia)` | entrou ou saiu dinheiro do fundo |
| `fundo_varejo` | `exclusivo = 'N'` e `publico_alvo = 'Público Geral'` | o investidor comum consegue comprar |

## Por que essas escolhas
- **Produto, e não soma, no CDI:** juros compõem. Somar as taxas diárias subestima o acumulado.
  `exp(Σ ln(1+x))` é o jeito de fazer um produto com funções de agregação (SQL e Spark não têm `PRODUCT`).
- **CDI em `dt_inicio ≤ data < dt_fim`:** a cota de `dt_inicio` é a base. Os juros do CDI de um dia útil rendem até o dia seguinte,
  então o CDI do último dia não entra.
- **Mesmo intervalo para fundo e CDI:** cada fundo é comparado com o CDI do **seu** período. Para o ranking, só entram fundos
  `elegivel` (período completo), que dividem exatamente o mesmo CDI.
- **√252:** convenção brasileira de dias úteis por ano para anualizar volatilidade.
- **Fundo com retorno diário acima de ±50%** (ex.: +527 milhões de % num dia) é erro de dado ou reset de cota: fica na tabela,
  mas com `elegivel = false` e o motivo registrado.
