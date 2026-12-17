# Componentes

Quais peças existem e como o dado passa entre elas, da fonte ao dashboard.

```mermaid
flowchart LR
    subgraph Fontes
        A[CVM Informe Diário<br/>ZIP mensal]
        B[CVM Cadastro<br/>registro_fundo_classe.zip]
        C[BCB SGS série 12<br/>CDI diário JSON]
    end

    subgraph UC[Unity Catalog: workspace.fundos_*]
        V[(Volume<br/>fundos_landing.raw)]
        subgraph Bronze
            B1[inf_diario_fi]
            B2[registro_classe]
            B3[cdi_diario]
        end
        subgraph Silver
            S1[cota_diaria]
            S2[classe_fundo]
            S3[cdi_diario]
        end
        subgraph Gold
            G1[fundo_desempenho]
        end
    end

    D[Dashboard<br/>Databricks SQL]

    A -->|download + unzip| V
    B -->|download + unzip| V
    C -->|GET API| V
    V --> B1 & B2 & B3
    B1 --> S1
    B2 --> S2
    B3 --> S3
    S1 -.->|checagem de cobertura| S2
    S1 & S2 & S3 --> G1
    G1 --> D
```

A versão completa e editável (com Unity Catalog, orquestração e qualidade) está em [`01_componentes.drawio`](01_componentes.drawio). Abra em <https://app.diagrams.net> ou na extensão Draw.io do VS Code.
