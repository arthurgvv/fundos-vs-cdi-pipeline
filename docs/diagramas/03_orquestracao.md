# Orquestração: job diário (Databricks Workflows)

> **Planejado para a fase 4.** Hoje os notebooks rodam manualmente, ou como execução avulsa na ordem abaixo.

Cada caixa é uma **tarefa do job = um notebook**. As checagens de qualidade não são etapas separadas:
ficam **dentro de cada notebook** (função `checar()` do `00_config`). Se uma regra falha, o notebook lança erro,
a tarefa termina como `FAILED`, as tarefas que dependem dela não rodam e o job manda o alerta.

As setas são as dependências reais. Cada tarefa espera só pelo que ela realmente lê, então o CDI não espera o informe diário.

```mermaid
flowchart LR
    subgraph Bronze
        B1[bronze_inf_diario]
        B2[bronze_registro_classe]
        B3[bronze_cdi]
    end
    subgraph Silver
        S1[silver_cota_diaria]
        S2[silver_classe_fundo]
        S3[silver_cdi_diario]
    end
    subgraph Gold
        G[gold_fundo_desempenho]
    end

    B1 --> S1
    B2 --> S2
    S1 -->|checagem de cobertura<br/>lê cota_diaria| S2
    B3 --> S3
    S1 & S2 & S3 --> G
    G --> D[dashboard atualizado]

    B1 & B2 & B3 & S1 & S2 & S3 & G -.->|qualquer checar falhou| X[FAILED + e-mail de alerta]
```

## O que cada tarefa checa
| Tarefa | Checagens (falha = job para) |
|---|---|
| `bronze_*` | colunas esperadas presentes; linhas no arquivo = linhas gravadas; maior que 0 |
| `silver_cota_diaria` | chave única; CNPJ com 14 dígitos; cota maior que 0; Bronze − removidas = válidas |
| `silver_classe_fundo` | CNPJ único; nenhum CNPJ perdido; cobertura do join com as cotas ≥ 95% |
| `silver_cdi_diario` | 1 linha por dia; taxa entre 0 e 0,1% a.d.; sem sábado/domingo |
| `gold_fundo_desempenho` | definidas na fase Gold |
