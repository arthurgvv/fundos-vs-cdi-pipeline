# Componentes

Quais peças existem e como o dado passa entre elas, da fonte ao dashboard.

**Legenda:** linha contínua = funciona hoje · linha tracejada = planejado (fases 4 e 5).

```mermaid
flowchart LR
    subgraph Fontes[Fontes públicas]
        A[CVM Informe Diário<br/>ZIP mensal]
        B[CVM Cadastro<br/>registro_fundo_classe.zip]
        C[BCB SGS série 12<br/>CDI diário JSON]
    end

    subgraph UC[Unity Catalog: workspace.fundos_*]
        V[(Volume<br/>fundos_landing.raw)]
        subgraph Bronze[Bronze: cópia fiel, tudo STRING]
            B1[inf_diario_fi]
            B2[registro_classe]
            B3[cdi_diario]
        end
        subgraph Silver[Silver: tipada, 1 linha por chave]
            S1[cota_diaria]
            S2[classe_fundo]
            S3[cdi_diario]
        end
        subgraph Gold[Gold: resposta de negócio]
            G1[fundo_desempenho<br/>bate_cdi · pct_cdi · elegivel · fundo_varejo]
        end
    end

    U[src/fundos_utils.py<br/>dedup + métricas<br/>15 testes pytest]
    D[Dashboard<br/>Databricks SQL]

    A -->|download manual| V
    B -->|download manual| V
    C -->|download manual| V
    V --> B1 & B2 & B3
    B1 --> S1
    B2 --> S2
    B3 --> S3
    S1 -.->|checagem de cobertura| S2
    S1 & S2 & S3 --> G1
    U -->|importado por| Silver & Gold
    G1 -.-> D
```

Cada notebook tem as próprias checagens de qualidade (ERRO para o job, AVISO só registra). A lista completa está em
[03_orquestracao.md](03_orquestracao.md).

A versão editável, com Unity Catalog, orquestração e qualidade, está em [`01_componentes.drawio`](01_componentes.drawio).
Abra em <https://app.diagrams.net> ou na extensão Draw.io do VS Code.
