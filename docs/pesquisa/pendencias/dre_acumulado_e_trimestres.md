# Acumulado contraditado e trimestres da DRE

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). Dois achados à parte da rota única da DRE (0p): a 014346 em 2024-09 e o primeiro trimestre contraditado pelo ITR seguinte. As regras estão programadas, conferidas no PC e em vigor desde a rodada5 (11/12/2026). Este arquivo guarda as decisões, os limites aceitos e o pouco que falta.

## 0p. Estresse da base de 08/12/2026: o que a rodada inteira nova corrige

### Auditoria independente de 08/12/2026 (PRs 1 a 10)

Continuação de "Uma rota para a DRE inteira" ([dre_rota_unica.md](dre_rota_unica.md)). As medições de 09/12/2026 citadas pelas letras das partes estão no [LEIA_ME da conferência](../../../versionado/audits/conferencia_20261209/pc/LEIA_ME.md) e nas pastas `parte_*` ao lado dele.

**Documento substituído na soma dos trimestres (achado da 014346 em 2024-09).** O 4º trimestre de 2023 vinha da versão 1 da DFP, substituída sete meses antes do corte, e o imposto de doze meses trocava de sinal. Regra em `versionado/live/versao_substituida.json`, código em `marketdata/live/superseded.py` e `marketdata/services/version_in_force.py` (PRs 18, 21, 24 e 35). Decisões do pesquisador de 09/12/2026, iguais para todas as companhias:
- **"Só se a versão nova muda número":** a versão posterior que repete os números não barra a soma. A versão que não foi lida barra.
- **"Recuperar com a versão nova" e "Anual novo menos 9 meses do ITR do ano":** a célula barrada é refeita com o trimestre da versão vigente no corte. O 4º trimestre é a DFP vigente menos os nove meses do ITR do 3º trimestre do mesmo exercício, e não o comparativo do ano seguinte.
- **"Só com prova dos nove meses":** quando a versão vigente muda só um lado da diferença entre dois períodos, o trimestre só é relido se um documento entregue depois dela, e até o corte, repete o valor do lado que não mudou. Sem isso, a célula fica vazia, com causa.
- **"Barrar se houver linha diferente":** quando os dois lados mudam, o trimestre vale, salvo se um documento posterior, até o corte, traz valor diferente para um dos lados.

Resultado conferido na trilha da rodada4 ([parte L2](../../../versionado/audits/conferencia_20261209/pc/parte_l2/LEIA_ME.md)): 217 das 742 células barradas voltam (146 na base) e 525 ficam vazias com causa, célula a célula como na medição. A 014346 em 2024-09 fica vazia, porque os nove meses de 2023 mudaram no documento seguinte. A rodada5 tem 408 documentos na trava ([recibo](../../../versionado/audits/conferencia_20261209/pc/parte_r5/preparo_rodada5.json)).

**Acumulado contraditado pelo próprio documento (achado da 004448, ITR de 2025-06).** Regra em `versionado/live/acumulado_contraditado.json`, código em `marketdata/live/accumulated.py` e `marketdata/services/accepted_quarters.py` (PRs 20, 40 e 45). O teste pega o acumulado do ITR com sinal trocado, ou cerca de mil vezes diferente, contra o acumulado do ITR anterior mais o trimestre isolado. Decisões do pesquisador de 09/12/2026:
- **"Barrar sinal trocado e fator 1.000":** só esses dois casos contam. Nas demais diferenças segue a preferência pelo acumulado.
- **"ITR seguinte desempata; sem ele, vazio":** até o ITR seguinte ser entregue, nem o acumulado nem a soma dos trimestres valem. Depois, vale o lado que ele confirma. Substitui o "vale a soma" da primeira decisão.
- **"Linha refeita também desempata" (`restated_row_decides`):** o documento posterior que refaz uma das duas linhas e desfaz a contradição prova que a linha refeita era a errada. É o único desempate possível do ITR do 3º trimestre.
- **"Inconclusivo fica vazio":** se o ITR seguinte não confirma nenhum dos dois lados, a célula cujas somas leem a linha barrada fica vazia (010472).

Conferido nas partes [I](../../../versionado/audits/conferencia_20261209/pc/parte_i/LEIA_ME.md), [I2](../../../versionado/audits/conferencia_20261209/pc/parte_i2/LEIA_ME.md) e [I3](../../../versionado/audits/conferencia_20261209/pc/parte_i3/LEIA_ME.md), sem veredito contra o documento. A rodada5 tem 11 linhas, de 8 companhias.

**Primeiro trimestre contraditado pelo ITR seguinte (cartão K, "Barrar e desempatar pelo 3º tri").** O primeiro trimestre não tem acumulado anterior: só o ITR do 2º trimestre o confere (seis meses menos o 2º trimestre isolado). Chave `first_quarter` da mesma regra (PR 26). Decisões do pesquisador de 09/12/2026:
- Da entrega do ITR do 2º trimestre em diante, nenhuma rota lê o 1º trimestre contraditado nem as duas linhas do ITR do 2º. O ITR do 3º trimestre, ou a linha refeita em documento posterior, desempata. Sem desempate, ou com provas dos dois lados, tudo fica vazio com causa.
- **"Trocar pelo implícito, com marca":** com a prova de que o 1º trimestre estava errado, a célula trimestral dele passa a valer o implícito, com a marca `first_quarter_implied_by_next_itr_after_contradiction`, só a partir da entrega do documento que deu a prova. A célula conhecida antes não muda.
- As decisões de 11/12/2026 sobre a DVA do mesmo ITR estão na seção 0j de [v17_errata_e_antigos.md](v17_errata_e_antigos.md).

Conferido nas partes [K2](../../../versionado/audits/conferencia_20261209/pc/parte_k2/LEIA_ME.md) e [K3](../../../versionado/audits/conferencia_20261209/pc/parte_k3/LEIA_ME.md): os 156 pares batem com a medição (110 preenchem o implícito, 33 mantêm o 1º trimestre e 13 ficam barrados). A 004448 no 1T26 sai certa: +1.403.811 mil na visão da época e −1.403.367 mil, com a marca, na reapresentada. Com as regras curadas lidas antes (PR 45), a rodada5 tem 71 pares, de 15 companhias.

**Aberto:**
- **Outras células que leem a linha do primeiro trimestre errado.** A troca pelo implícito só alcança a célula do próprio 1º trimestre. A célula de outra data que lê a mesma linha, como o comparativo do ano seguinte ou o 2º trimestre feito por diferença, fica como está. Falta contar quantas são na trilha da rodada6, no PC. Se houver, mudar a regra é decisão do pesquisador.

**Limites aceitos:**
- A DFC do ITR só traz o acumulado e fica fora do teste do acumulado contraditado.
- O ITR do 3º trimestre não tem ITR seguinte no exercício. Sem linha refeita depois, a contradição nele nunca é desempatada.
- O desempate confia no ITR seguinte. Um ITR seguinte que repita o erro confirma o número errado; quando um caso assim for lido, ele vai às regras curadas.
- Na 025704, conta 3.01 do 1T20, por 224 dias a regra preenche o lado que um documento de 02/06/2021 depois contradiz. Nada publicado naqueles dias dizia o contrário. O caso segue anotado em [rodada_e_publicacao.md](rodada_e_publicacao.md).
- Na releitura, o lado principal da diferença não tem linha posterior até o corte, então a mistura em que só o ano mudou de base passa. A conferência do trimestre isolado contra a diferença dos acumulados não é refeita na versão vigente.
- Ficam sem fonte 11 trimestres da medição E: capex da 015539 com código diferente entre a DFP e o ITR (6), lucro dos controladores da 008427, 016705, 020036 e 022365 (4) e a D&A estimada da 025135 (1).

**Fechados em 24/12/2026:**
- **Versões que podiam faltar em 14 trimestres (007811, DFP 2011; 015539, DFP 2016).** O índice da CVM nos dados abertos mostra que nenhuma versão entregue até o corte ficou de fora. Na 015539, as versões 3 e 4 são de 05 e 06/11/2017, depois do corte de 10/08/2017, e a 5 é a vigente no corte de 28/11/2017 (a 6 é de 23/04/2019). Na 007811, o índice só tem as versões 1 e 2, e a 2 é a usada.
- **Obra de concessão da 015539 como capex:** decidida e programada em 09/12/2026 (PR 25). O que falta conferir está em [contas_e_versoes.md](contas_e_versoes.md).

## Doze meses que somam trimestres do individual e do consolidado (ensaio de 25/12/2026)

A soma dos quatro trimestres aceitos em cada data aceita parcelas de escopos diferentes, com o alerta `accepted_quarters_dimension_mismatch:consolidated`. Na Rede Energia (003190), em 30/06/2014, três trimestres vêm do balanço individual da holding, com receita zero, e o último do consolidado: a receita de doze meses sai igual à de um trimestre (1.409.418 mil; o consolidado dá 1.460.134 mil). Nessa célula a regra `colunas_de_outro_periodo_20261224` devolve a rota consolidada, e a soma mista deixa de ser usada. Falta contar na base as células com o alerta em que uma parcela do individual é zero e decidir se a soma mista continua valendo.

## Lucro dos controladores quando o comparativo perde a divisão entre sócios (ensaio de 25/12/2026)

Na 008575, em 30/09/2019, os doze meses do lucro dos controladores ficaram vazios (antes, 260.730 mil). As regras `SIGN_FLIP_89630` corrigiram o lucro total de janeiro a setembro de 2018 na coluna comparativa do ITR de 09/2019; a divisão entre sócios dessa coluna deixou de fechar com o total e saiu. O lucro dos controladores segue a rota do lucro total e, nela, não tem parcela provada. O vazio é conservador, mas o valor antigo se confirma por dois caminhos: a soma dos trimestres e o acumulado com a divisão do ITR original de 09/2018 (223.811 mil). Regra geral a decidir, igual para todas: quando o comparativo perde a divisão entre sócios, usar a do ITR original da mesma janela, se ela fecha com o total corrigido. Contagem no ensaio de 25/12/2026, com os dados abertos: 480 linhas do painel da época (179 companhias) têm o lucro dos controladores vazio porque ele segue a rota do lucro total; em 28 delas (27 companhias), mais a 008575, o comparativo perdeu a divisão que o ITR original traz e fecha. Recontar depois das correções da divisão do lucro (PR 226, complemento e PR 231), que alcançam parte dessas companhias.

## Receita de trimestre negativa (26/12/2026)

O quarto trimestre sai do ano menos os nove meses. Quando a companhia muda a apresentação da receita entre os dois documentos, a conta pode dar negativa: a 026077 reapresentada tem -8.021 mil no 4T25 (22.335 menos 30.356). No painel de 25/12 há 61 casos na visão da data (38 companhias) e 84 na reapresentada (55), alguns grandes, como a 014826 em 2015, 2019 e 2021. Parte pode ser real, como distratos ou estornos, e por isso não se esvazia sem ler. Falta separar os casos e levar ao pesquisador uma regra igual para todas. A soma de doze meses que termina em dezembro não é afetada, porque usa o ano publicado.

## Retorno sobre o capital vazio com os dois componentes prontos (26/12/2026)

O `roic_proxy` divide o lucro operacional depois do imposto (`nopat_proxy`) pelo capital investido médio (`invested_capital_average`). No painel de ensaio de 26/12, 7.880 linhas de 343 companhias têm os dois números e o `roic_proxy` vazio; em 7.873 delas a `roic_research`, que faz a mesma conta, está preenchida. **Causa (conferida em 28/12/2026):** o motor calcula a razão na etapa atual e depois a descarta. A configuração manda copiar `roic` e `roic_proxy` de uma etapa anterior (`preserve_variables`, em `marketdata/services/research_conventions.py`), que lê o dicionário antigo. Esse dicionário não trata a falta da linha de arrendamento como zero e não conhece as leituras novas de dívida e caixa. Os dois componentes que o painel mostra são da etapa atual. No painel publicado são 7.883 linhas vazias de 343 companhias na visão da época e 8.041 de 354 na reapresentada. Das 1.565 preenchidas na visão da época, 170 não reproduzem a conta com os componentes da própria linha; na reapresentada, 193 de 1.612. **Decidido em 29/12/2026 ("Calcular sempre"):** a razão sai sempre dos números da própria linha, na versão depois da Base 4.0 ([regras da versão seguinte](../../../versionado/audits/regras_versao_seguinte_20261229/LEIA_ME.md)).

## Doze meses com trimestres de duas bases contábeis (29/12/2026)

**Decidido em 29/12/2026 ("Vazio acima de 5%, marca abaixo")** para a visão da época e os trimestres do exercício corrente: [regra, medição e leitura](../../../versionado/audits/regras_versao_seguinte_20261229/LEIA_ME.md). Entra na versão depois da Base 4.0. Ficam em aberto dois alcances que o cartão não cobria, medidos só nos dados abertos, sem os descontos de escala e de releitura que o motor faz:

- **Visão reapresentada:** a mesma mistura aparece acima de 5% em cerca de 28 células de receita, 36 de EBIT, 20 de lucro e 8 de caixa operacional. O motor não tem o acumulado do próprio documento nessa visão, e a regra pede outra testemunha.
- **Trimestres do ano anterior:** o ano publicado menos o acumulado comparativo difere da soma dos trimestres usados em cerca de 79 células acima de 5%.

Antes de levar os dois ao pesquisador, refazer a contagem com a saída do motor: na visão da época, os mesmos descontos reduziram as cerca de 80 células estimadas a 39.
