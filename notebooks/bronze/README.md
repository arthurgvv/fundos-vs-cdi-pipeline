# Camada Bronze

Objetivo: trazer as 3 fontes para tabelas Delta **sem transformar nada**, com rastreabilidade
e sem duplicar se rodar de novo.

## Pré-requisito: arquivos na landing
Por enquanto a ingestão é manual. Os arquivos ficam em `/Volumes/workspace/fundos_landing/raw/`:
```
inf_diario/inf_diario_fi_AAAAMM.csv      ← CSV de dentro do ZIP mensal da CVM
cadastro/registro_classe.csv             ← CSV de dentro do registro_fundo_classe.zip da CVM
cdi/cdi_AAAAMMDD_AAAAMMDD.json           ← resposta crua da API do BCB (série 12)
```

## Ordem de execução
| # | Notebook | Destino | Escrita |
|---|---|---|---|
| 0 | `../00_setup/01_unity_catalog.sql` | schemas e Volume (uma vez) | n/a |
| 1 | `01_bronze_inf_diario` | `workspace.fundos_bronze.inf_diario_fi` | `overwrite` + `replaceWhere` por arquivo |
| 2 | `02_bronze_registro_classe` | `workspace.fundos_bronze.registro_classe` | `overwrite` total (retrato) |
| 3 | `03_bronze_cdi` | `workspace.fundos_bronze.cdi_diario` | `overwrite` + `replaceWhere` por arquivo |

Nomes e caminhos ficam centralizados em `../00_setup/00_config`.

## Padrões aplicados
- **Processa o que está na pasta**: cada arquivo novo ou republicado é carregado. Rodar de novo não duplica.
- **Tudo `STRING`**, sem `inferSchema`: a Bronze não interpreta, só preserva.
- **`_source_file`** vem da coluna oculta `_metadata.file_name`. `input_file_name()` não é suportado no Unity Catalog.
- **`_ingestion_ts`** = `current_timestamp()` da carga.
- **Contrato de layout**: se a fonte vier sem as colunas esperadas, o notebook falha antes de gravar.
- **Checagem pós-carga**: linhas no arquivo = linhas gravadas para aquele arquivo, e o total precisa ser maior que 0.
- Qualquer falha usa `raise`, para o job parar e disparar o alerta.

## Validação (16/12/2026)
Execução serverless dos 3 notebooks a partir da Git folder: todos com `SUCCESS` na primeira execução.

| Tabela | Arquivo | Linhas | Observação |
|---|---|---|---|
| `inf_diario_fi` | `inf_diario_fi_202609.csv` | 538.878 | 25.597 classes, 01 a 30/09 |
| `inf_diario_fi` | `inf_diario_fi_202610.csv` | 539.053 | 25.545 classes, 01 a 30/10 |
| `inf_diario_fi` | `inf_diario_fi_202611.csv` | 486.762 | 25.526 classes, 02 a 30/11 |
| `registro_classe` | `registro_classe.csv` | 37.190 | 37.178 CNPJs distintos |
| `cdi_diario` | `cdi_20260901_20261216.json` | 72 | dias úteis de 01/09 a 15/12 |

- **Idempotência testada:** informe e CDI rodaram uma segunda vez, e o total continuou em 1.564.693 e 72 linhas.
  O `DESCRIBE HISTORY` mostra cada carga como `WRITE` com o predicado `_source_file = '...'`.
- **Tipos:** todas as colunas de origem estão como `STRING`.
- **Encoding:** acentos corretos (ex.: "FUNDO DE INVESTIMENTO IMOBILIÁRIO").

### Achados para a Silver
- `registro_classe` tem **12 CNPJs repetidos** (37.190 linhas e 37.178 CNPJs), então a Silver precisa deduplicar por CNPJ.
- O CDI do período tem **2 taxas diferentes** (mudança da Selic pelo Copom). Isso é esperado, e não é erro.
- CNPJ formatado no informe vs. só dígitos no cadastro: padronizar antes do join (D5).
