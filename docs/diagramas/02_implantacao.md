# Implantação

Onde cada peça roda, e como o código sai do GitHub e vira execução.

Tudo roda em **serviços gerenciados do Databricks** (serverless), sem servidor nem container próprio.
A diferença em relação a um projeto com dados estáticos: as fontes são **serviços públicos na internet**
(CVM e BCB), e o pipeline depende deles estarem no ar.

**Legenda:** linha contínua = funciona hoje · linha tracejada = planejado (fases 4 e 5).

```mermaid
flowchart TB
    DEV[VS Code local] -->|git push| GH[(GitHub<br/>arthurgvv/fundos-vs-cdi-pipeline)]

    subgraph EXT[Fontes públicas na internet - HTTPS]
        CVM[dados.cvm.gov.br<br/>informe diário + cadastro]
        BCB[api.bcb.gov.br<br/>SGS série 12 - CDI]
    end

    subgraph WS[Workspace Databricks]
        GF[Git folder<br/>/Users/seu-usuario/fundos-vs-cdi-pipeline]
        NB[Notebooks<br/>00_setup · bronze · silver · gold]
        TS[tests/run_unit_tests<br/>+ src/fundos_utils.py]
        SL[[Compute serverless]]
        JOB[Job diário<br/>Databricks Workflows]
        WH[[SQL warehouse serverless]]
        DASH[Dashboard<br/>Databricks SQL]
        GF --> NB & TS
        NB -->|execução manual| SL
        TS -->|pytest| SL
    end

    subgraph UC[Unity Catalog: catálogo workspace]
        VOL[(Volume<br/>fundos_landing.raw)]
        DELTA[(Tabelas Delta<br/>fundos_bronze · fundos_silver · fundos_gold)]
    end

    GH <-->|pull / push| GF
    CVM -->|download manual + upload| VOL
    BCB -->|download manual + upload| VOL
    SL -->|lê arquivos| VOL
    SL -->|grava| DELTA

    NB & TS -.->|tasks| JOB
    JOB -.->|executa em| SL
    JOB -.->|download automático| CVM
    JOB -.->|download automático| BCB
    JOB -.->|falha| MAIL[E-mail de alerta]
    DASH -.->|consulta via| WH
    WH -.-> DELTA
```

## Pontos de atenção
- **Saída para a internet:** o download automático precisa que o compute serverless consiga acessar
  `dados.cvm.gov.br` e `api.bcb.gov.br`. Isso precisa ser testado no workspace antes da fase 4.
- **Dependência externa:** se a CVM ou o BCB estiverem fora do ar, a tarefa de download falha sozinha e
  as camadas seguintes não rodam. Como a Bronze só lê o Volume, dá para reprocessar sem baixar de novo
  (ver [decisões](../decisoes.md), D7).
- **Sem segredos:** as duas fontes são públicas, sem token nem senha. Não há credencial para guardar.
