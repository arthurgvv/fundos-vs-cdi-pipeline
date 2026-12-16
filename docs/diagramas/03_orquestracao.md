# Orquestração: job diário (Databricks Workflows)

> **Planejado para a fase 4.** Hoje os notebooks rodam manualmente.

As três ingestões são independentes, então rodam em paralelo. Cada camada só roda se a anterior
passar nas checagens de qualidade.

```mermaid
flowchart TD
    I1[bronze_inf_diario] --> Q1{checagens bronze}
    I2[bronze_cadastro] --> Q1
    I3[bronze_cdi] --> Q1
    Q1 -->|ok| S[silver_*]
    Q1 -->|falha| X[alerta por e-mail]
    S --> Q2{checagens silver}
    Q2 -->|ok| G[gold_fundo_desempenho]
    Q2 -->|falha| X
    G --> Q3{checagens gold}
    Q3 -->|ok| R[dashboard atualizado]
    Q3 -->|falha| X
```
