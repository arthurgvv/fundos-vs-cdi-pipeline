# Etapa Bronze: especificação

Objetivo: trazer as 3 fontes para tabelas Delta **sem transformar nada**, com rastreabilidade e
sem duplicar se rodar duas vezes.

## Nomes
| Item | Nome |
|---|---|
| Catálogo | `monitor_fundos` |
| Schemas | `landing`, `bronze`, `silver`, `gold` |
| Volume | `monitor_fundos.landing.raw` (caminho `/Volumes/monitor_fundos/landing/raw/`) |
| Tabelas | `bronze.inf_diario_fi`, `bronze.registro_classe`, `bronze.cdi_diario` |

## Notebooks (você escreve)

### `00_setup` (SQL)
- `CREATE CATALOG / SCHEMA / VOLUME ... IF NOT EXISTS`.
- Se o workspace não deixar criar catálogo (Free Edition às vezes limita), use o catálogo `workspace`.

### `01_bronze_inf_diario`
1. Parâmetro: lista de meses, ex.: `["202608", "202609", "202610"]`.
2. Para cada mês: baixar o ZIP para `/Volumes/.../raw/inf_diario/` e descompactar ali.
   O Spark **não lê ZIP**, então use Python puro (`urllib`/`requests` + `zipfile`).
3. Ler os CSVs com `spark.read`: `sep=";"`, `header=True`, `encoding="ISO-8859-1"`, **sem** `inferSchema`.
4. Adicionar `_ingestion_ts` (timestamp atual) e `_source_file` (nome do arquivo de origem).
5. Gravar em Delta de forma **idempotente**: rodar duas vezes o mesmo mês não pode duplicar linhas.

### `02_bronze_registro_classe`
Mesma ideia: baixar `registro_fundo_classe.zip`, descompactar e ler **só** `registro_classe.csv`.
É um retrato completo, então pense em qual modo de escrita faz sentido.

### `03_bronze_cdi`
1. Chamar a API com `dataInicial` e `dataFinal` (cobrindo os mesmos meses do informe).
2. Salvar a resposta **crua** como `.json` no Volume.
3. Ler com `spark.read` (a resposta é um array JSON, então procure a opção certa) e adicionar as colunas de controle.

## Checagens mínimas (no fim de cada notebook)
- A tabela tem linhas (`count() > 0`).
- Cada arquivo esperado aparece em `_source_file`.
- Se falhar, `raise` para o job parar.

## Perguntas para pensar antes de codar
1. Como obter o nome do arquivo de origem de cada linha? Dica: no Unity Catalog, `input_file_name()`
   não é suportado; pesquise a coluna oculta `_metadata`.
2. `mode("append")`, `mode("overwrite")` ou overwrite com `replaceWhere`: qual garante a idempotência
   por arquivo sem apagar os outros meses?
3. Por que **não** usar `inferSchema=True` na Bronze?
