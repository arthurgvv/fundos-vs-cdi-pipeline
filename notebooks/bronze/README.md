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
