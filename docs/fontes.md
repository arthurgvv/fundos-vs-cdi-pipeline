# Fontes de dados

Inspecionadas em 16/12/2026.

## 1. CVM: Informe Diário de Fundos
- **URL:** `https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_AAAAMM.zip`
- **Formato:** ZIP mensal com um CSV dentro; `sep=";"`, encoding `latin1` (ISO-8859-1), com cabeçalho.
- **Volume:** cerca de 540 mil linhas e 25 mil classes por mês (outubro/2026, 55 MB descompactado).
- **Layout atual (após a Resolução CVM 175):**

| Coluna | Significado |
|---|---|
| `TP_FUNDO_CLASSE` | tipo (ex.: `CLASSES - FIF`) |
| `CNPJ_FUNDO_CLASSE` | CNPJ da **classe** (antes era `CNPJ_FUNDO`) |
| `ID_SUBCLASSE` | subclasse; vazio quando a classe não tem subclasses |
| `DT_COMPTC` | data de competência (`yyyy-MM-dd`) |
| `VL_TOTAL` | valor total da carteira |
| `VL_QUOTA` | valor da cota, a base da rentabilidade |
| `VL_PATRIM_LIQ` | patrimônio líquido |
| `CAPTC_DIA` / `RESG_DIA` | captação e resgate do dia |
| `NR_COTST` | número de cotistas |

- **Atenção:** a CVM **republica meses anteriores**. O arquivo de outubro/2026 foi atualizado em 12/12/2026.
  Por isso a ingestão precisa ser idempotente e reprocessar os meses recentes (ver [decisões](decisoes.md)).
- Arquivos antigos (antes da CVM 175) usam `TP_FUNDO`/`CNPJ_FUNDO` e não têm `ID_SUBCLASSE`.
  Como vamos usar só meses recentes, não precisamos tratar os dois layouts.

## 2. CVM: Cadastro de fundos
- **Planejado originalmente:** `cad_fi.csv`. Ele **ainda está no layout antigo** (`CNPJ_FUNDO`) e não
  traz as classes criadas pela CVM 175, então não faz join confiável com o informe diário.
- **Usaremos:** `https://dados.cvm.gov.br/dados/FI/CAD/DADOS/registro_fundo_classe.zip`, que contém:
  - `registro_classe.csv`: chave `CNPJ_Classe`, que liga com `CNPJ_FUNDO_CLASSE` (cobertura de 99,1% contra 5,7% do `cad_fi.csv`).
    O CNPJ vem **só com dígitos** (`00017024000153`), enquanto no informe vem formatado (`00.017.024/0001-53`). Traz `Denominacao_Social`,
    `Classificacao`, `Indicador_Desempenho` (o benchmark declarado, útil para a pergunta de negócio), `Situacao` etc.
  - `registro_fundo.csv`: o fundo "guarda-chuva" (gestor, administrador); liga por `ID_Registro_Fundo`. Opcional.
  - `registro_subclasse.csv`: subclasses. Opcional.
- Mesmo formato: `sep=";"`, `latin1`. É um retrato completo atualizado diariamente, não um incremental.

## 3. BCB: SGS série 12 (CDI)
- **Confirmado:** a série 12 é a *Taxa de juros: CDI*, **em % ao dia** (ex.: `0.050788` = 0,050788% a.d.,
  cerca de 13,6% ao ano em 252 dias úteis). A série 4389 é a mesma taxa anualizada; não vamos usar.
- **URL:** `https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa`
- **Atenção:** para séries diárias a API **exige** `dataInicial` e `dataFinal`, com janela máxima de 10 anos.
- **Resposta:** um array JSON `[{"data": "01/10/2026", "valor": "0.050788"}, ...]`, com uma linha por dia útil.
  Os valores vêm como **texto**.
