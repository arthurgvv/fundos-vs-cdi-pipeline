# Diagramas

| Arquivo | Diagrama | Pergunta que responde | Status |
|---|---|---|---|
| [01_componentes.md](01_componentes.md) · [.drawio](01_componentes.drawio) | Componentes | Quais peças existem e como o dado passa entre elas? | pronto (parte planejada tracejada) |
| [02_implantacao.md](02_implantacao.md) | Implantação | Onde cada peça roda, e como o código sai do GitHub e vira execução? | pronto (parte planejada tracejada) |
| [03_orquestracao.md](03_orquestracao.md) | Orquestração | Em que ordem as tarefas rodam, o que cada uma checa e o que acontece se falhar? | dependências e checagens prontas; agendamento na fase 4 |
| [04_modelo_dados.md](04_modelo_dados.md) | Modelo de dados (ERD) | Quais tabelas existem em cada camada, e como se ligam? | pronto (Bronze, Silver e Gold) |
| [05_linhagem.md](05_linhagem.md) | Linhagem das colunas | De onde vem cada coluna, da fonte até a Gold, e qual transformação ela sofre? | pronto |
| [06_calculo_metricas.md](06_calculo_metricas.md) | Cálculo das métricas | Como cada métrica da Gold sai da Silver, e por quê? | pronto |

## Próximos diagramas (entram junto com a fase)
| Diagrama | Quando |
|---|---|
| Sequência da ingestão e checagens de qualidade | fase de orquestração |
