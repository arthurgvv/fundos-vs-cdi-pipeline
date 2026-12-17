# Orquestração: job diário (Databricks Workflows)

> **Planejado para a fase 4.** Hoje os notebooks rodam manualmente, ou como execução avulsa na ordem abaixo.

Cada caixa é uma **tarefa do job = um notebook**. As checagens de qualidade não são etapas separadas:
ficam **dentro de cada notebook** (função `checar()` do `00_config`). Se uma regra falha, o notebook lança erro,
a tarefa termina como `FAILED`, as tarefas que dependem dela não rodam e o job manda o alerta.

As setas são as dependências reais. Cada tarefa espera só pelo que ela realmente lê, então o CDI não espera o informe diário.

```mermaid
flowchart LR
    T[unit_tests<br/>pytest: 15 testes] --> B1 & B2 & B3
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

    T & B1 & B2 & B3 & S1 & S2 & S3 & G -.->|teste ou checar falhou| X[FAILED + e-mail de alerta]
```

## O que cada tarefa checa
**ERRO** = `checar()`: o job para. **AVISO** = `avisar()`: registra no log e segue.

| Tarefa | ERRO | AVISO |
|---|---|---|
| `unit_tests` | 15 testes de `src/fundos_utils.py`: deduplicação, retorno, drawdown, CDI composto, janela do CDI, elegibilidade | |
| `bronze_inf_diario` | colunas esperadas; todas as datas do arquivo são do mês do nome do arquivo; linhas no arquivo = gravadas | |
| `bronze_registro_classe` | colunas esperadas; **cadastro novo com ≥ 90% das linhas do atual** (senão não sobrescreve); linhas no arquivo = gravadas | |
| `bronze_cdi` | colunas `data`/`valor`; linhas no arquivo = gravadas | |
| `silver_cota_diaria` | **nenhuma conversão falhou em silêncio**; Bronze − removidas = válidas; remoção ≤ 5%; chave única; CNPJ com 14 dígitos; cota > 0; data não nula | |
| `silver_classe_fundo` | CNPJ único; nenhum CNPJ perdido; CNPJ com 14 dígitos; toda classe tem nome; cobertura do join ≥ 95% | conversões de datas/PL; situação desconhecida |
| `silver_cdi_diario` | 1 linha por dia; sem nulos; taxa entre 0 e 0,1% a.d.; sem sábado/domingo; **sem buraco maior que 5 dias** | |
| `gold_fundo_desempenho` | todo fundo da Silver na Gold; 1 linha por fundo; elegíveis com o mesmo CDI; CDI = cálculo independente; **CDI cobre a janela inteira**; **CDI anualizado entre 2% e 30%**; **fundo DI típico rende entre 50% e 150% do CDI**; métricas completas; drawdown entre −100% e 0 | |

Em negrito, as checagens que protegem contra uma **resposta errada sem erro nenhum**, que é o pior tipo de falha.
