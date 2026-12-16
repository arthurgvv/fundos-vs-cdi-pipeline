# Camada Silver

Objetivo: transformar a cópia fiel da Bronze em dados **confiáveis**: tipados, com chaves padronizadas,
**uma linha por chave** e sem registros inválidos. A Bronze responde "o que chegou?"; a Silver, "o que é verdade?".

## Ordem de execução
| # | Notebook | Origem → destino | Regras principais |
|---|---|---|---|
| 1 | `01_silver_cota_diaria` | `inf_diario_fi` → `cota_diaria` | tipagem, CNPJ só dígitos, `id_subclasse` nulo → `''`, remove cota nula/≤ 0, 1 linha por classe + subclasse + dia |
| 2 | `02_silver_classe_fundo` | `registro_classe` → `classe_fundo` | tipagem, texto vazio → `NULL`, 1 linha por CNPJ (desempate: não cancelada → situação mais recente → maior id); mede a cobertura do join com as cotas |
| 3 | `03_silver_cdi_diario` | `cdi_diario` → `cdi_diario` | data `DATE`, `taxa_dia_pct` (%) e `taxa_dia` (fração), 1 linha por dia |

O `02` depende do `01`, porque a checagem de cobertura lê a `cota_diaria`.
Todos fazem **recarga completa** (`overwrite`): rodar de novo dá o mesmo resultado.

## Padrões aplicados
- **Tipagem com `try_cast`/`try_to_date`** dentro de `selectExpr` (SQL): valor inválido vira `NULL`, que depois é contado ou filtrado, em vez de quebrar o job.
- **Deduplicação com `row_number()` sobre uma janela** ordenada por uma regra explícita, para que o desempate seja deliberado, e não aleatório.
- **Checagens com `checar()`** (definida em `00_config`): falha = `raise`, o job para.
- **Reconciliação:** Bronze − removidas = válidas. Nenhuma linha some sem explicação.
- **Linhagem preservada:** `_source_file` e `_ingestion_ts` da Bronze, mais `_silver_ts`.

## Validação (16/12/2026)
Execução serverless a partir da branch `feat/silver`: 3/3 `SUCCESS`. Rodado duas vezes, com contagens idênticas.

| Tabela | Linhas | Detalhe |
|---|---|---|
| `cota_diaria` | 1.560.332 | Bronze 1.564.693 − 2.492 cotas zeradas − 1.869 negativas; 0 nulas; 0 duplicatas; 25.893 classes; 01/09 a 30/11 |
| `classe_fundo` | 37.178 | 12 duplicatas removidas; 37 canceladas mantidas |
| `cdi_diario` | 72 | dias úteis de 01/09 a 15/12; taxa de 0,050788% a 0,051660% ao dia |

- **Cobertura do join:** 25.327 de 25.893 classes com cota acham cadastro (**97,8%**). As 566 restantes são, em geral,
  classes que existiam no período mas saíram do retrato atual do cadastro.
- **Desempate conferido** nos casos reais: ex.: `04684251000193` ficou com o registro "Em Funcionamento Normal", e não com o "Cancelado".

### Achados para a Gold
- **23 classes têm cota abaixo de R$ 0,01** em algum dia. São válidas (positivas), mas podem distorcer volatilidade e rentabilidade. Avaliar um filtro de outliers na Gold.
- **Benchmark declarado:** 10.149 classes com cota declaram "DI de um dia", ou seja, o CDI. Isso serve para separar "fundos que prometem CDI" do resto.
- O CDI não tem fim de semana; a Gold precisa alinhar as datas (só dias com cota **e** CDI).
