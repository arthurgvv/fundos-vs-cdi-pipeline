# Camada Gold

Objetivo: responder à pergunta de negócio, **quais fundos batem o CDI?**, com uma tabela pronta para o dashboard.

## Notebook
| Notebook | Origem → destino | Grão |
|---|---|---|
| `01_gold_fundo_desempenho` | `cota_diaria` + `cdi_diario` + `classe_fundo` → `fundos_gold.fundo_desempenho` | 1 linha por fundo (`cnpj_classe + id_subclasse`) na janela inteira |

Fórmulas, diagrama e justificativas: [`docs/diagramas/06_calculo_metricas.md`](../../docs/diagramas/06_calculo_metricas.md).

## Colunas principais
| Grupo | Colunas |
|---|---|
| Resposta | `bate_cdi`, `pct_cdi`, `excesso_cdi`, `rentab_periodo`, `cdi_periodo` |
| Risco | `volatilidade_anual`, `max_drawdown` |
| Fluxo | `captacao_liquida`, `pl_final`, `nr_cotst_final` |
| Filtros | `elegivel` (+ `motivo_inelegivel`), `fundo_varejo`, `benchmark_cdi`, `classificacao`, `publico_alvo` |

**Para rankings, filtrar `elegivel = true`**: todos os elegíveis cobrem a mesma janela e são comparados com o mesmo CDI.

## Checagens (falha = job para)
- Todo fundo da Silver está na Gold, e há 1 linha por fundo.
- Há fundos elegíveis, e todos eles têm o **mesmo** `cdi_periodo`.
- O `cdi_periodo` confere com um cálculo independente do CDI da janela (diferença < 1e-12).
- Elegíveis têm `pct_cdi` e volatilidade; drawdown entre −100% e 0; elegível não tem motivo de exclusão.

## Validação (17/12/2026)
Execução serverless a partir da branch `feat/gold`: `SUCCESS`. Rodado de novo, com resultado idêntico.

| Item | Valor |
|---|---|
| Janela | 01/09 a 30/11/2026 |
| CDI do período | **3,10%** (60 dias úteis) |
| Fundos na Gold | 26.417 |
| Elegíveis | 24.705 (1.616 com período incompleto; 96 com retorno diário acima de ±50%) |

**Teste de sanidade de negócio:** os maiores fundos DI do país rendem de 90% a 99,5% do CDI, o esperado depois das taxas.

## A resposta
| Grupo (elegíveis) | Fundos | Batem o CDI | % que bate | Mediana (% do CDI) |
|---|---|---|---|---|
| **Varejo que promete CDI** | 2.203 | 504 | **22,9%** | 90,8% |
| Varejo, outros benchmarks | 2.957 | 877 | 29,7% | 61,3% |
| Não varejo que promete CDI | 7.780 | 2.389 | 30,7% | 90,1% |
| Não varejo, outros benchmarks | 11.765 | 3.982 | 33,8% | 81,1% |

**Leitura:** entre os fundos que o investidor comum consegue comprar e que **prometem render o CDI**, menos de 1 em cada 4
entregou o CDI no período. O fundo típico entregou cerca de 91% dele. A diferença é, em grande parte, a taxa de administração.

### Cuidados de interpretação
- **3 meses é pouco** para julgar fundos de risco (ações, multimercado). A métrica é mais justa para renda fixa e DI.
- O topo do `pct_cdi` é dominado por **fundos exclusivos** (1 cotista), com retornos e volatilidades extremos. Use `fundo_varejo` para a visão do investidor comum.
- A rentabilidade é a **da cota**, ou seja, já descontadas as taxas, mas antes do imposto de renda do cotista.
