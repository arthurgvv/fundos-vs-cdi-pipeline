# Diagramas

| Arquivo | Diagrama | Pergunta que responde | Status |
|---|---|---|---|
| [01_componentes.md](01_componentes.md) · [.drawio](01_componentes.drawio) | Componentes | Quais peças existem e como o dado passa entre elas? | pronto |
| [02_implantacao.md](02_implantacao.md) | Implantação | Onde cada peça roda, e como o código sai do GitHub e vira execução? | pronto (parte planejada indicada) |
| [03_orquestracao.md](03_orquestracao.md) | Orquestração | Em que ordem as tarefas rodam, e o que acontece se uma falhar? | planejado (fase 4) |
| [04_modelo_dados.md](04_modelo_dados.md) | Modelo de dados (ERD) | Quais tabelas existem em cada camada, e como se ligam? | Bronze e Silver prontas; Gold em proposta |
| [05_linhagem_silver.md](05_linhagem_silver.md) | Linhagem das colunas | De onde vem cada coluna da Silver e qual transformação ela sofre? | pronto até a Silver (Gold entra na fase dela) |

## Próximos diagramas (entram junto com a fase)
| Diagrama | Quando |
|---|---|
| Cálculo das métricas (rentabilidade, CDI acumulado, volatilidade, drawdown) | início da Gold, antes de codar |
| Sequência da ingestão e checagens de qualidade | fase de orquestração |
