# Monitor de Fundos e Macro

> **Quais fundos de investimento batem o CDI?**
> Pipeline de dados no Databricks, em arquitetura medalhão, com dados públicos da CVM e do Banco Central.

![status](https://img.shields.io/badge/status-em%20constru%C3%A7%C3%A3o-orange)

## Problema
O investidor compara fundos pelo CDI, mas os dados oficiais estão espalhados. As cotas diárias de
mais de 25 mil classes de fundos vêm da CVM, e o CDI vem do Banco Central, em formatos e granularidades
diferentes. Este projeto junta essas fontes em um pipeline diário e confiável e calcula, para cada fundo:
rentabilidade vs CDI, volatilidade, drawdown máximo e captação líquida.

## Arquitetura

```mermaid
flowchart LR
    F[CVM + BCB<br/>dados públicos] --> V[(Volume UC<br/>arquivos brutos)]
    V --> B[Bronze<br/>dado bruto em Delta]
    B --> S[Silver<br/>limpo e tipado]
    S --> G[Gold<br/>métricas vs CDI]
    G -.-> D[Dashboard<br/>Databricks SQL<br/>planejado]
    T[15 testes unitários<br/>+ checagens por camada] -.- B & S & G
```

| Camada | O que faz |
|---|---|
| **Bronze** | Cópia fiel da fonte em Delta (tudo `STRING`) + `_ingestion_ts` e `_source_file` |
| **Silver** | Tipagem, CNPJ padronizado, deduplicação, remoção de cotas nulas, zeradas ou negativas |
| **Gold** | Rentabilidade vs CDI (`bate_cdi`, `pct_cdi`), volatilidade, drawdown, captação líquida, filtros `elegivel` e `fundo_varejo` |

- **Orquestração:** Databricks Workflows, com job diário e alerta em falha *(planejado; hoje roda como execução avulsa)*
- **Governança:** Unity Catalog (catálogo, schemas e Volume para arquivos brutos)
- **Qualidade:** 15 testes unitários + checagens em cada camada (ver [Qualidade e testes](#qualidade-e-testes))

Mais detalhes: [diagramas](docs/diagramas/README.md) (componentes, implantação, orquestração, modelo de dados, linhagem, cálculo das métricas) ·
[decisões](docs/decisoes.md) · [fontes](docs/fontes.md) · [plano](docs/plano.md)

## Resultado

Janela de 01/09 a 30/11/2026, com **CDI acumulado de 3,10%**. Foram 24.705 fundos comparáveis (cota no período inteiro e sem erro de dado).

| Fundos de varejo (qualquer investidor compra) | Fundos | % que bateu o CDI | Fundo típico entregou |
|---|---|---|---|
| **Prometem render o CDI** | 2.203 | **22,9%** | 90,8% do CDI |
| Outros benchmarks | 2.957 | 29,7% | 61,3% do CDI |

**Menos de 1 em cada 4 fundos de varejo que prometem CDI entregou o CDI.** A diferença é, em grande parte, a taxa de administração.
Detalhes e cuidados de interpretação em [notebooks/gold/README.md](notebooks/gold/README.md).

## Fontes
| Fonte | Conteúdo | Formato |
|---|---|---|
| [CVM: Informe Diário](https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/) | cota, PL, captação e resgate por classe e dia | ZIP mensal, CSV `;` latin1 |
| [CVM: Cadastro](https://dados.cvm.gov.br/dados/FI/CAD/DADOS/) | nome, classificação e benchmark das classes | ZIP, CSV `;` latin1 |
| [BCB SGS 12](https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial=01/10/2026&dataFinal=31/10/2026) | CDI diário (% a.d.) | API JSON |

Detalhes e armadilhas de cada fonte em [docs/fontes.md](docs/fontes.md).

## Qualidade e testes
- **15 testes unitários** (pytest) das contas em `src/fundos_utils.py`: deduplicação, retorno diário, drawdown, CDI composto e elegibilidade.
  Rodam no Databricks por `tests/run_unit_tests`, que será a 1ª tarefa do job.
- **Checagens de dados em todas as camadas**, com dois níveis: **ERRO** para o job e **AVISO** só registra.
  As mais importantes protegem contra uma resposta errada sem nenhum erro: CDI incompleto, unidade trocada, conversão silenciosa e cadastro truncado.
  Lista completa em [docs/diagramas/03_orquestracao.md](docs/diagramas/03_orquestracao.md).

## Estrutura do repositório
```
notebooks/
  00_setup/ configuração compartilhada e setup do Unity Catalog
  bronze/   ingestão dos arquivos da landing para Delta
  silver/   limpeza e tipagem
  gold/     métricas de negócio
src/        funções reutilizáveis (dedup, métricas) com testes unitários
tests/      pytest + notebook run_unit_tests
docs/       diagramas/ (componentes, implantação, orquestração, ERD), decisões, fontes, plano
```

## Como rodar
1. No Databricks, crie uma Git folder apontando para este repositório.
2. Rode `notebooks/00_setup/01_unity_catalog.sql` uma vez para criar os schemas `fundos_*` e o Volume no catálogo `workspace`.
3. Coloque os arquivos das fontes no Volume, conforme [notebooks/bronze/README.md](notebooks/bronze/README.md).
   Por enquanto isso é manual; o download automático entra na fase de orquestração.
4. Bronze, na ordem: `01_bronze_inf_diario` → `02_bronze_registro_classe` → `03_bronze_cdi`.
5. Silver, na ordem: `notebooks/silver/01_silver_cota_diaria` → `02_silver_classe_fundo` → `03_silver_cdi_diario`.
6. Gold: `notebooks/gold/01_gold_fundo_desempenho`.
7. O job agendado e o dashboard entram nas próximas fases.

## Stack
Databricks · PySpark · Delta Lake · Unity Catalog · Databricks Workflows · Databricks SQL

## Aprendizados
> Preenchido ao longo do projeto.

- **Medir antes de confiar na documentação:** o `cad_fi.csv` parecia o cadastro certo, mas só cobria 5,7% das classes do informe. O `registro_classe.csv` cobre 97,8%.
- **`COUNT(DISTINCT a, b, c)` ignora linhas com nulo:** isso fez 1,56 milhão de linhas parecerem 62 mil chaves. Por isso a chave da Silver nunca tem nulo.
- **Git folder com alteração não commitada não troca de branch:** abrir um notebook no Databricks pode acrescentar um cabeçalho de ambiente (`environment_version`). Antes de trocar de branch, confira o que mudou.
- **Confira os bytes, não a tela:** "GALÁPAGOS" aparecia quebrado no terminal do Windows, mas `hex()` mostrou que o dado estava certo. O problema era só a exibição.

## Autor
Arthur: [GitHub](https://github.com/arthurgvv)
