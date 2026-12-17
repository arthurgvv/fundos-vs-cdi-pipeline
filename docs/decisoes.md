# Decisões de arquitetura

Registro curto do *porquê* de cada escolha, útil para revisar o projeto e para entrevistas.

## D1. Arquivos brutos em um Volume do Unity Catalog
Os ZIP, CSV e JSON baixados ficam em `/Volumes/workspace/fundos_landing/raw/<fonte>/`.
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
**Medido no informe de nov/2026 (25.526 classes):** 1.444 acham par no `cad_fi.csv` (5,7%) e 25.288 acham par
no `registro_classe.csv` (99,1%). Detalhe: no `registro_classe` o CNPJ vem **sem pontuação**, então
a Silver precisa padronizar os dois lados (só dígitos) antes do join. Ver [fontes](fontes.md).

## D6. Granularidade da Silver: classe + subclasse + dia
**Por quê:** o informe traz uma linha por subclasse quando ela existe, cada uma com sua cota.
Juntar as subclasses misturaria cotas diferentes e distorceria a rentabilidade.

## D7. Download (landing) separado da carga Bronze
Os notebooks Bronze **só leem o Volume** e processam todo arquivo que estiver na pasta da fonte.
Por enquanto os arquivos são colocados manualmente; o download automático entra como uma tarefa
separada na fase de orquestração.
**Por quê:** é a separação clássica entre *extract* e *load*. Se a carga falhar, reprocessa sem bater de novo
na CVM ou no BCB. Se a fonte cair, o erro fica isolado na tarefa de download. E a Bronze não muda quando o
download deixar de ser manual.

## D8. Cadastro: substituição total; Informe e CDI: substituição por arquivo
O cadastro é um retrato completo, então cada carga troca a tabela inteira. O histórico fica no *time travel* do Delta.
Informe e CDI chegam em vários arquivos, então cada arquivo substitui só as próprias linhas (`replaceWhere` em `_source_file`).
Se dois arquivos de CDI cobrirem o mesmo dia, a Bronze guarda os dois e a Silver fica com o mais recente.

## D9. Contrato de layout na entrada
Cada notebook Bronze confere se as colunas esperadas vieram e falha se não vieram.
**Por quê:** foi exatamente uma mudança de layout (CVM 175) que encontramos na fase 0. É melhor parar o job
do que gravar dado errado em silêncio.

## D10. Escopo inicial: 3 meses
**Por quê:** cerca de 1,6 milhão de linhas é suficiente para métricas com sentido (volatilidade, drawdown)
e é leve para o compute gratuito ou serverless. O código recebe os meses como parâmetro, então ampliar
depois é só configuração.

## D11. Silver com recarga completa, não incremental
Cada execução relê a Bronze inteira e sobrescreve a tabela.
**Por quê:** com cerca de 1,6 milhão de linhas, a recarga leva segundos e é idempotente por definição. O incremental (`MERGE`)
traria complexidade sem ganho nesta escala. É a primeira coisa a mudar se o histórico crescer para anos.

## D12. `id_subclasse` nulo vira `''`
**Por quê:** a coluna faz parte da chave, e chave com `NULL` engana. `COUNT(DISTINCT cnpj, id_subclasse, data)` ignora
as linhas com nulo e mostrou 62 mil "chaves" para 1,56 milhão de linhas. Com `''`, toda linha tem chave completa.

## D13. Remover cota nula, zerada ou negativa; manter PL negativo
Sem cota positiva não existe rentabilidade (divisão por zero ou sinal invertido), então essas linhas saem:
2.492 zeradas e 1.869 negativas. PL negativo é um dado real (comum em FIDC), então fica.

## D14. Desempate explícito na deduplicação do cadastro
Para 12 CNPJs com mais de um registro: 1) não cancelado, 2) situação mais recente, 3) maior `ID_Registro_Classe`.
**Por quê:** `dropDuplicates` escolhe uma linha qualquer. Uma regra explícita torna o resultado reproduzível e explicável.

## D15. Unidade no nome da coluna do CDI
`taxa_dia_pct` (0.051660) e `taxa_dia` (0.00051660).
**Por quê:** confundir % com fração multiplica o CDI acumulado por 100. Com a unidade no nome, o erro fica visível.

## D16. Gold com grão de 1 linha por fundo na janela inteira
Uma tabela, com todas as métricas, pronta para o dashboard. Uma visão mensal pode ser adicionada depois, se o dashboard pedir.
**Por quê:** a pergunta é "quem bateu o CDI no período?". Uma linha por fundo responde direto, sem o consumidor precisar agregar.

## D17. Ranking só entre fundos `elegivel`
Elegível = tem cota no período inteiro **e** nenhum retorno diário acima de ±50%. Os demais ficam na tabela, com `motivo_inelegivel`.
**Por quê:** comparar um fundo de 20 dias com um de 61 dias é injusto, porque cada um é medido contra um CDI diferente.
Retorno de +527 milhões de % num dia é erro de dado ou reset de cota. Excluir sem apagar mantém a transparência.

## D18. CDI acumulado por produto, de `dt_inicio` até a véspera de `dt_fim`
`exp(Σ ln(1 + taxa_dia)) − 1`. Juros compõem, então somar subestima. A cota do primeiro dia é a base, e o CDI de um dia útil
rende até o dia seguinte, por isso o CDI do último dia não entra. Uma checagem recalcula o CDI da janela de forma independente.

## D19. Coluna `fundo_varejo`
Não exclusivo e público-alvo "Público Geral". Quase metade dos elegíveis é de fundos exclusivos (1 cotista), que dominam o topo
do ranking com retornos e riscos extremos. **Por quê:** a pergunta mais útil é a do investidor comum. A coluna é um filtro e não
remove nada, então o dashboard pode mostrar as duas visões.

## D20. Volatilidade anualizada com √252 e retornos de todos os dias com cota
Inclui os feriados em que o fundo informou cota (retorno ≈ 0). **Por quê:** é a série que o próprio fundo publica. O efeito na
volatilidade é desprezível, e alinhar às datas do CDI esconderia dias reais da cota.

## D21. Dois níveis de checagem: ERRO e AVISO
`checar()` para o job; `avisar()` só registra. ERRO para o que deixaria a resposta errada (chave duplicada, CDI incompleto,
conversão falhando nos números da cota). AVISO para campos secundários (datas do cadastro, situação nova).
**Por quê:** parar o job por um campo que não entra na conta gera alarme falso, e o time aprende a ignorar alertas.

## D22. Checagens contra "resposta errada sem erro"
As mais importantes do projeto: o CDI cobre a janela inteira (CDI atrasado faria quase todo fundo "bater o CDI"), o CDI
anualizado é plausível (pega % confundido com fração), o fundo DI típico rende perto do CDI (teste de sanidade de negócio)
e nenhuma conversão de tipo falhou em silêncio (`try_cast` esconde erro de formato).

## D23. Cadastro só é sobrescrito se o arquivo novo tiver ≥ 90% das linhas do atual
O cadastro é substituído inteiro a cada carga. Um download truncado apagaria o cadastro bom. A checagem roda **antes** da escrita.

## D24. Contas em `src/` com testes unitários
Deduplicação e métricas da Gold ficam em `src/fundos_utils.py`, testadas com pytest (`tests/`) usando casos de resultado conhecido
(ex.: 2 dias a 1% = 2,01%, e não 2%). Checagens de dados dizem se **o dado** está certo; testes unitários dizem se **a conta** está certa.
