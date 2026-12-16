# Fluxo de dados

A arquitetura completa (com Unity Catalog, orquestração e qualidade) está em
[`arquitetura.drawio`](arquitetura.drawio); abra em <https://app.diagrams.net> ou na extensão Draw.io do VS Code.

## 1. Da fonte ao dashboard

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
    S1 & S2 & S3 --> G1
    G1 --> D
```

## 2. Job diário (Databricks Workflows)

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
