# Decisões de arquitetura

Registro curto do *porquê* de cada escolha, útil para revisar o projeto e para entrevistas.

## D1. Arquivos brutos em um Volume do Unity Catalog
Os ZIP, CSV e JSON baixados ficam em `/Volumes/monitor_fundos/landing/raw/<fonte>/`.
**Por quê:** guarda o original exatamente como veio, permite reprocessar sem baixar de novo e é governado
pelo Unity Catalog (permissões e auditoria), em vez de DBFS ou caminho solto.

## D2. Bronze guarda tudo como STRING
**Por quê:** a Bronze é um espelho fiel da fonte. Se a CVM mandar uma data inválida ou um número com
formato estranho, a ingestão não quebra e nada se perde. A tipagem fica na Silver, onde dá para tratar
e medir os erros.

## D3. Colunas de controle `_ingestion_ts` e `_source_file`
**Por quê:** linhagem e auditoria. Dá para saber de qual arquivo e de qual execução veio cada linha,
e isso é a base da idempotência (D4).

## D4. Ingestão idempotente por arquivo de origem
Rodar a ingestão duas vezes não pode duplicar linhas. Para cada arquivo, a carga **substitui** as linhas
daquele `_source_file` em vez de só acrescentar.
**Por quê:** a CVM republica meses anteriores, e o job diário vai reprocessar o mês atual e o anterior.

## D5. Cadastro via `registro_fundo_classe.zip` em vez de `cad_fi.csv`
**Por quê:** depois da Resolução CVM 175 o informe diário é identificado por `CNPJ_FUNDO_CLASSE`.
O `cad_fi.csv` continua no layout antigo (`CNPJ_FUNDO`) e não cobre as classes novas.
Ver [fontes](fontes.md).

## D6. Granularidade da Silver: classe + subclasse + dia
**Por quê:** o informe traz uma linha por subclasse quando ela existe, cada uma com sua cota.
Juntar as subclasses misturaria cotas diferentes e distorceria a rentabilidade.

## D7. Escopo inicial: 3 meses
**Por quê:** cerca de 1,6 milhão de linhas é suficiente para métricas com sentido (volatilidade, drawdown)
e é leve para o compute gratuito ou serverless. O código recebe os meses como parâmetro, então ampliar
depois é só configuração.
