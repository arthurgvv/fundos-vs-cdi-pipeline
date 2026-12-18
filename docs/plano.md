# Plano do projeto: fases e entregáveis

Prazo total: 3 a 4 semanas. Escopo de dados: 2 a 3 meses do Informe Diário.
Fora do escopo por enquanto: streaming, ML e outras fontes.

| Fase | Quando | Objetivo | Entregáveis |
|---|---|---|---|
| **0. Fundação** | dias 1–2 | Repositório, documentação e ambiente prontos | estrutura do repo, `.gitignore`, diagramas (draw.io + Mermaid), dicionário das fontes, decisões registradas, catálogo/schemas/Volume no Unity Catalog, teste de acesso à internet a partir do workspace |
| **1. Bronze** ✅ | semana 1 | Trazer os dados brutos, sem perder nada, para tabelas Delta | 3 notebooks de ingestão (informe diário, cadastro, CDI), arquivos brutos no Volume, tabelas `bronze.*` com `_ingestion_ts` e `_source_file`, ingestão idempotente, checagens básicas (contagem > 0, arquivo esperado presente) |
| **2. Silver** ✅ | semana 2 | Dados limpos, tipados e confiáveis | `silver.cota_diaria`, `silver.classe_fundo`, `silver.cdi_diario`; tipagem (datas, decimais), deduplicação, remoção de cotas nulas/zeradas, checagens (chave única, nulos, faixas) |
| **3. Gold** ✅ | semana 3 | Responder à pergunta de negócio | `gold.fundo_desempenho`: rentabilidade no período vs CDI acumulado, % do CDI, volatilidade anualizada, máximo drawdown, captação líquida, flag `bate_cdi`, filtros `elegivel` e `fundo_varejo`; 15 testes unitários das contas e checagens contra resposta errada (CDI cobre a janela, sanidade de negócio) |
| **4. Orquestração e qualidade** | semana 3–4 | Rodar sozinho todo dia e avisar quando falhar | Job no Databricks Workflows (tarefas encadeadas bronze → silver → gold), agenda diária, alerta por e-mail em falha, checagens de qualidade que interrompem o job |
| **5. Consumo e portfólio** | semana 4 | Mostrar o resultado | Dashboard no Databricks SQL, README final com prints, seção de aprendizados, roteiro de explicação para entrevista |

## Critério de "pronto" de cada fase
- Código versionado com commits pequenos (`feat:`, `fix:`, `docs:`).
- Documentação da fase atualizada (diagrama/ERD/decisões, se algo mudou).
- Você consegue explicar a fase em 2 minutos, sem ler.
