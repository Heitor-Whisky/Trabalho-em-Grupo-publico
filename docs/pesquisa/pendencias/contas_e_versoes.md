# Obra de concessão, companhia-veículo e versão 1

Parte das [pendências abertas](../PENDENCIAS_PROXIMA_VERSAO.md). Revisto em 24/12/2026: o relato das medições já encerradas saiu daqui e está no histórico deste arquivo (`git show bb01d0c2:docs/pesquisa/pendencias/contas_e_versoes.md`) e nos LEIA_ME citados. As regras abaixo estão programadas, com arquivo de release em `rodada6.json`, e valem na rodada inteira nova.

## 0p. Estresse da base de 08/12/2026: o que a rodada inteira nova corrige

### O que falta

| Item | Quando e onde |
| --- | --- |
| Conferir a obra de concessão na rodada: quantas das 408 células o motor soma, as da 015539 de 2019-03 a 2019-09 (acréscimos esperados de 933,0, 2.029,7 e 3.073,8 milhões), quantas param por leitura de documentos diferentes, e a marca nas células preenchidas pelos trimestres aceitos | Fase F, computador |
| Geradores das regras do comparativo zerado e do copiado com a safra nova: **feito** em 25/12/2026, 3 regras novas (`FASE_F_RODADA_INTEIRA.md`, B5). Falta contar por classe as marcas `MECHANICAL_ZERO_WINDOW_` novas | Fase F, computador (B5) |
| O zero desmentido que deixa de disparar a regra da companhia-veículo não deixa marca na célula | Menor, sem efeito em valor. Fica para depois da Base 4.0, porque o módulo está no fecho de imports da rodada |
| "Ausente no painel" não é "inexistente na CVM": o painel começa em 2011-03 | Limite. O balanço da janela cobre quando existe |

### Versão entregue no mesmo dia do balanço, para a versão depois da 4.0

A visão da época tira a versão que foi trocada antes da primeira formação (`superseded_before_first_formation`). Isso é certo para o balanço da linha, mas a versão retirada pode ser parcela de outro balanço, entregue no mesmo dia. Nesse dia o motor volta à versão anterior, que já não valia. São 3 células de 34.984 na rodada5 ([auditoria](../../../versionado/audits/auditoria_base40_20261224/LEIA_ME.md)):

| Linha | O que leu | O que valia no dia | Na base (R$ mil) | Certo |
| --- | --- | --- | ---: | ---: |
| Cemig 09/2018, receita de 12 meses, formações 12/2018 e 03/2019 | ITR 06/2018 v1 (77366) | v2 (79540), de 27/11/2018 | 23.278.821 | 23.352.160 |
| Vulcabras 06/2017, caixa das operações de 12 meses, formação 09/2017 | DFP 2016 v2 (63120) | v3 (68361), de 21/08/2017 | 195.224 | 190.640 pelo comparativo, 179.129 pela soma |

Regra a propor: a versão trocada continua como parcela quando outro balanço da companhia foi entregue enquanto ela valia. Não entra na 4.0, para não mexer na seleção de versões às vésperas da rodada.

A rodada tem de carregar as regras curadas de escala: sem elas, 28 documentos voltam mil vezes fora.

### Obra de concessão em ativo contratual (decisões de 09/12/2026)

Mecanismo: a concessionária constrói uma rede que é do poder concedente. Desde o CPC 47, a obra em curso é ativo de contrato e só vira intangível quando entra em operação. A saída de caixa mudou de nome na DFC, e o motor deixava de contá-la (Neoenergia: capex intangível de 3.587,9 milhões em 2018 e 6,6 em 2019).

- **"Contar como capex, com marca":** entra a linha de investimento cujo nome é só adição ao ativo de contrato ou contratual. Ficam fora a linha mista, a de transmissão (na transmissora o ativo é recebível) e o direito de uso.
- **"Linha ausente antes vale zero":** no ano da troca, a janela que termina antes da primeira aparição da linha vale zero, se o documento lido publicou a DFC de investimento sem ela. A linha que some depois de aparecer não vale zero.
- **"Fica como hoje, com aviso":** sem prova, o capex da célula não muda e a causa fica na linhagem.

A base principal não tem coluna de capex; o efeito é no painel. Código em `marketdata/analytics/concession_works.py`.

### Bateria de estresse de 08/12/2026 (A1 e A2)

- **A1. Ativo médio com a companhia-veículo.** Em reorganizações, o ativo de doze meses antes é o da casca, e ROA, FCO/ativo e giro quase dobram. Decisões, em `marketdata/services/vehicle_stock.py`:
  - **08/12/2026, "NA com causa":** ativo anterior menor que 1/20 do atual, sem sucessão documentada, deixa NA as razões sobre média, os fluxos de doze meses e o crescimento do ano seguinte. Com sucessão, entra o ativo da antecessora, desde que a janela comece na eficácia da incorporação ou depois.
  - **13/12/2026, "O mais antigo da janela":** sem ativo de doze meses antes, compara-se com o balanço próprio mais antigo da janela conhecido no corte.
  - **13/12/2026, "Só zero confirmado conta" e "Decide o balanço da janela":** o ativo anterior zero só dispara se o balanço próprio confirmar o zero ou não existir nenhum.
- **A2. Versão 1 ausente.** Os dados abertos guardam só a última versão, e o painel conhecia o documento na data da reapresentação. As 309 versões 1 e 87 intermediárias foram baixadas do RAD.
  - **08/12/2026:** na leitura de época, da entrega da versão 1 até a reapresentação vale o número da versão 1. O documento sem demonstração consolidada na versão 1 fica como está (003190, DFP 2012 e ITR 1T13; 027626, ITR 3T24).
  - **14/12/2026, "A da guardada, se os números batem":** a versão 1 cujo formulário diz unidade, mas repete os números em milhares da guardada, entra na escala da guardada.
  - Código em `marketdata/live/versao1.py`; [prova no PC](../../../versionado/audits/versao1_20261213/pc/LEIA_ME.md).
  - Só anotado: a DFP 2010 da 022675 tem ativo de R$ 17 mil, e pode ser real.

### Comparativo zerado ou copiado (fase E, 14/12/2026)

- **Zero desmentido pelo próprio período.** Quando um documento traz a coluna comparativa inteira zerada e o documento do próprio período tem valor, o zero sai. Decisões: "Só o bloco todo zerado"; "Demonstração inteira"; "Sim, desde a entrega"; "O valor do próprio período"; "Aceitar o comparativo" e "Aceitar tudo", para a troca de escopo entre individual e consolidado. Código em [zero_comparativo.py](../../../marketdata/live/zero_comparativo.py), 2.184 regras.
- **Comparativo copiado de outra data.** O balanço comparativo idêntico ao saldo de uma data posterior fica fora, e vale o balanço da própria data; sem ele, NA. Decisões: "Recusar a cópia (NA)"; "O balanço da própria data"; "Totais de 1º e 2º nível iguais". Código em [comparativo_copiado.py](../../../marketdata/live/comparativo_copiado.py), 4.937 regras em 22 blocos de 13 companhias.
- **Limites:** a regra curada não tem fim, então uma versão posterior do próprio período que volte a zerar as contas não a desfaz. Na leitura de época, a 003190 fica com o zero de 19/09 a 20/11/2014, antes da entrega do próprio período reentregue.
- **Errata da rodada5:** 115 células de época e 386 reapresentadas com valor copiado ([E9p](../../../versionado/audits/fase_e_20261213/pc/parte_e9p/LEIA_ME.md)).
- O preparo incremental parava nos documentos antigos dessas regras. Resolvido nos PRs 46 e 115: o preparo refaz os controles pelas linhas liberadas da v17, com prova.

## Contas que o próprio documento desmente: o que ficou aberto (24/12/2026)

A regra e os casos estão em [erros_de_conta_20261224](../../../versionado/audits/erros_de_conta_20261224/LEIA_ME.md). Faltam:

- **A individual de quem também publica o consolidado:** 96 janelas em 87 documentos em que o valor adicionado e a mutação desmentem o lucro ([lista](../../../versionado/audits/erros_de_conta_20261224/individual_desmentido_com_consolidado.csv)). Não foram lidas caso a caso. Não alimentam a base, e o documento inteiro fica fora das provas da divisão entre os sócios. Ler e decidir na próxima versão.
- **PRIO Forte (027740), 03/2024:** dois quadros do ITR 142299 trazem o lucro de 263.751, e o ITR 03/2025 publica 274.144. Ler no RAD antes de corrigir.
- **Direcional (021350), ITR 06/2012 (20112):** o segundo trimestre isolado de 2012 traz lucro de 134.279, maior que o do semestre (97.618); a individual traz 48.351. O de 2011 tem o mesmo problema. A companhia trocou o documento no mesmo dia (20127), e o 20112 nunca foi o mais novo numa data de formação: sem efeito na base.
- **Springer (010960), 1T15 (48489 e 56583):** a demonstração do resultado e o valor adicionado trazem −2.559 mil de não controladores, mas no balanço eles caem só 358, e a mutação do patrimônio não os traz. O lucro total certo é perto de −7.000 mil, e não −9.217. Nenhum quadro publica o número certo, e o trimestre segue como publicado. O 2T15 fica sem o total pela mesma razão ([trimestre isolado](../../../versionado/audits/trimestre_isolado_20261225/LEIA_ME.md)).
- **Schlosser (003549), ITR 09/2020 (98645):** o trimestre comparativo traz os nove meses (receita de 547 e lucro de −4.002 mil; o certo, no 89570, é 83 e −1.857). A regra de escala do catálogo já ocupa cada linha, e por isso a correção vai pelo registro das datas de prova (entrega `schlosser_trimestres_20261225`, com mais doze documentos). O ITR 09/2026 (162378) tem o mesmo defeito e está fora da rodada: tratar na próxima atualização.
- **Minoritários na descontinuada, versões do mesmo período com critério diferente:** o documento só entra quando alguma janela dele difere 1% ou mais, e a mesma janela pode ficar corrigida numa versão e publicada em outra. Na Refinaria de Manguinhos (009989), os ITR 06 e 09/2012 de 2012 (21450 e 22960) estão corrigidos, e os de 03/2017 (62829 e 62830), com diferença de 0,3% a 0,7%, não. Efeito medido no motor: os doze meses de 09/2012 ficam vazios na visão reapresentada (lucro total e dos controladores e ROA), e os dos controladores de 09/2013, na época, porque as bases não batem. Na próxima versão, corrigir a janela em todas as versões do documento quando uma delas entra.
- **DFP 2010 de 008087 (5480) e 009040 (5489):** o lucro total repete a parte dos controladores e deixa de fora os minoritários (R$ 14.577 mil e R$ 663 mil em 2010). Só o valor adicionado prova, e a regra pede dois quadros. Decidir na próxima versão.
- **Helbor (020877), ITR 03/2011 (8124 e 8308):** R$ 2.012 mil dos minoritários na 3.10.01, sem regra: abaixo do corte do documento.
- **BHG (020907), 2011 a 2014:** o total publicado é o lucro da individual, e cada quadro traz outro número. Ficou vazio onde o fluxo de caixa o desmente ([conta](../../../versionado/audits/total_da_individual_20261225/LEIA_ME.md)). O primeiro trimestre de 2012 (17264 e 26990) não atende ao critério e segue como publicado. Ler as notas ou o release para recuperar os totais.
- **Fica (020630), ITR 09/2026 (162709):** a demonstração do resultado dos nove meses está toda zerada, com prejuízo de 5.130 nos outros quadros.
- **Neoenergia (015539), doze meses de 09/2017 na visão da época:** o lucro certo é 341.487 mil, e o motor dá 378.908 (antes destas regras, 410.280). A soma junta trimestres da entrega original com os reapresentados. É do método, e não de um documento errado.
- **Total que é só a parte dos controladores, com minoritários na mutação:** é o caso da BHG em outras companhias. Na Inepar (007595), em 06/2011, a demonstração do resultado traz −7.763 de total, e a mutação, −7.763 dos controladores e −23.841 dos minoritários. A varredura da revisão do PR 231 achou 58 janelas de 15 companhias com diferença de 5% ou mais; oito delas estão na v17 (Inepar, Hotéis Othon, Mundial, Dexxos, Lupatech, Tecnisa, JHSF e Brasil Pharma). Não foram lidas caso a caso.
- **Correção que não chegou ao outro documento (leitura da rodada definitiva, 25/12/2026):** 45 linhas de 12 companhias em que uma regra corrige um documento e outro documento do mesmo período repete o número publicado, sem regra ([lista](../../../versionado/audits/definitiva_leitura_20261225/comparativo_sem_regra.csv)). Os dois passam a discordar, e a coluna do ano anterior fica vazia (002100 em 2018 e 013439 em 2023). Ler cada documento e corrigir ou deixar como está. Fazer na rodada incremental.
- **Springer (010960), doze meses de 03/2016, erro conhecido na definitiva:** a receita sai 27.873 mil, e o certo é 43.779. O ITR de 03/2015 (48489) traz 28.409 mil no trimestre, mas o semestre inteiro soma 23.002, com 10.499 no segundo trimestre, e o ano usa um 1T15 de 12.503. O EBIT (−13.278, contra −19.176 na soma) e o lucro (−9.920, contra −16.175) da mesma data têm o mesmo defeito, antes e depois desta rodada. Na rodada incremental: estudar a restrição do 1T15 (48489 e a coluna do 56583) desde 14/08/2015, quando o semestre o desmentiu, e rever a regra ISOLATED_QUARTER_50045, que tomou o 1T15 como certo.
- **Rota única que esvazia receita e EBIT:** quando uma linha de lucro perde a conta que as outras usavam, a rota única da DRE (08/12/2026) esvazia também a receita e o EBIT de doze meses. Na definitiva há dois grupos. **As duas contas da linha concordam, e a perda é só do método:** 004448 (09/2023), 020028 (receita de 09/2023) e 020907 (03/2014). **As contas discordam, e vazio é o prudente:** 020028 (03/2023), 012823 (06/2024) e 020907 (03/2013). O EBIT da 020028 em 09/2023 usava um comparativo já reapresentado, e a soma da 010880 (09/2013) não foi refeita. Avaliar se a linha pode ficar quando as contas dela concordam entre si, o que só alcança o primeiro grupo. É mudança de método: decisão do pesquisador.
- **D&A validada que perde o controle sem ser desmentida (019909, 06 e 09/2024):** as regras restringem as linhas 3.07 e 3.08, e a prova da D&A deixa de fechar. O valor de antes (93.815 mil em 06/2024) não foi desmentido, e a D&A estimada continua. Ver junto da rota única.
- **008427, 09/2022:** o lucro de doze meses é a soma dos trimestres (−13.862 mil), e os nove meses publicados levam a −14.063. Falta ler a causa dos 201 mil.
- **009989, 2013:** a receita do ano (115.915 mil) é menor que a dos nove meses (167.896). Ler a causa.
- **Total diferente da soma dos sócios, com a mutação confirmando a soma:** 42 janelas sem regra, da mesma varredura. Em parte delas a diferença pode ser operação descontinuada. Ler antes de virar regra.
- **Valor adicionado sem retenções, com depreciação no fluxo de caixa:** em 87 janelas do consolidado, de 13 companhias, a 7.04 e a 7.04.01 são zero, e o fluxo de caixa traz depreciação, como na 013781 em 2016 (43.701 mil). O quadro não se desmente, e a célula `dda_dva` fica zero ([depreciação zerada](../../../versionado/audits/depreciacao_zerada_20261225/LEIA_ME.md)).
- **Depreciação do valor adicionado publicada positiva:** em 196 linhas de 29 companhias a 7.04.01 está com o sinal trocado, como nas DFPs consolidadas da 022519 e nos documentos de 2019 e 2020 da 020036. Os doze meses somam sinais diferentes, e a D&A sai negativa ou menor que a certa. Falta uma regra igual para todas, com a prova do fluxo de caixa.
- **Bradespar (018724), doze meses de 03/2012, na visão da época:** a depreciação (6 mil) e o EBITDA (1.927.199 mil) ficam vazios. O ITR 03/2011 (7908) consolidava a parte da Vale, e o seguinte já não. Os dois valores eram coerentes com o critério novo. Uma regra que use o comparativo do próprio documento os recuperaria.
- **Prio (022187), ITR 06/2017 (67688):** a depreciação do semestre no valor adicionado é 127 mil, menos que os 12.715 do primeiro trimestre. É erro do documento, e os doze meses ficam vazios na época.
