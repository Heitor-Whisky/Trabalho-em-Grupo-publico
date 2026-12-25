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

- **As quatro leituras de 25/12/2026, para a versão seguinte à 4.0:** [minoritários no resultado operacional](../../../versionado/audits/minoritarios_no_operacional_20261225/LEIA_ME.md), [total contra a soma dos sócios](../../../versionado/audits/total_contra_socios_20261225/LEIA_ME.md), [depreciação positiva ou omitida](../../../versionado/audits/depreciacao_sinal_e_omitida_20261225/LEIA_ME.md) e [lucro da individual](../../../versionado/audits/lucro_da_individual_20261225/LEIA_ME.md). São 3.275 regras novas no lugar de 122 antigas, e o catálogo vai de 18.176 a 21.329. As versões substituídas que o RAD ainda guarda têm de ser lidas antes de as regras irem a uma rodada: sem isso, na visão da época, o ano antigo publicado se soma ao acumulado corrigido. Faltam, antes de uma rodada: refazer os controles dos documentos com regra nova (B1), rodar o motor antes e depois nas companhias tratadas, e escrever o arquivo de cada regra em `versionado/live/regras_release`, com a lista da configuração nova.
- **O catálogo da próxima rodada:** às quatro leituras juntam-se as [janelas fora do catálogo](../../../versionado/audits/janelas_fora_do_catalogo_20261225/LEIA_ME.md), com as da lista feita depois da rodada definitiva, e o corte por companhia dos [minoritários na descontinuada](../../../versionado/audits/minoritarios_na_descontinuada_20261224/LEIA_ME.md). O catálogo vai a 24.187 regras em 2.553 documentos.
- **Receita do trimestre que não fecha com os acumulados:** 419 colunas de 110 companhias, 166 consolidadas ([lista](../../../versionado/audits/janelas_fora_do_catalogo_20261225/receita_a_ler.csv)). O resultado bruto fecha e a receita não. Pode ser erro ou reclassificação legítima, e a diferença dos acumulados não basta: só corrigir com segunda prova, como a coluna do ano seguinte ou a nota.
- **Versões substituídas das companhias dos minoritários no resultado operacional** (Lix, Othon, Inepar, Nadir, Tecnisa, PDG, BHG, Minerva e Direcional): as tabelas liberadas não trazem as contas 3.04.xx delas. Ler os pacotes do RAD pelo computador; da nuvem o site recusou o pedido em 25/12/2026.
- **PRIO Forte (027740), 03/2024:** dois quadros do ITR 142299 trazem o lucro de 263.751, e o ITR 03/2025 publica 274.144. Ler no RAD antes de corrigir.
- **Direcional (021350), ITR 06/2012 (20112):** o segundo trimestre isolado de 2012 traz lucro de 134.279, maior que o do semestre (97.618); a individual traz 48.351. O de 2011 tem o mesmo problema. A companhia trocou o documento no mesmo dia (20127), e o 20112 nunca foi o mais novo numa data de formação: sem efeito na base.
- **Hotéis Othon (006700), ITR 09/2026 (162570), da safra:** a parte dos minoritários está dentro do resultado operacional (−349 mil nos nove meses de 2025; −200 nos de 2026 e −148 no terceiro trimestre). A conta 3.04.06.02 vem positiva: conferir o sinal da soma do quadro. É o mesmo erro das [outras janelas da companhia](../../../versionado/audits/minoritarios_no_operacional_20261225/LEIA_ME.md). Tratar na próxima atualização.
- **Schlosser (003549), ITR 09/2020 (98645):** o trimestre comparativo traz os nove meses (receita de 547 e lucro de −4.002 mil; o certo, no 89570, é 83 e −1.857). A regra de escala do catálogo já ocupa cada linha, e por isso a correção vai pelo registro das datas de prova (entrega `schlosser_trimestres_20261225`, com mais doze documentos). O ITR 09/2026 (162378) tem o mesmo defeito e está fora da rodada: tratar na próxima atualização.
- **DFP 2010 de 008087 (5336 e 5480) e 009040 (5489), versões substituídas:** o lucro total repete a parte dos controladores e deixa de fora os minoritários (R$ 14.577 mil e R$ 663 mil em 2010; R$ 26.908 mil e R$ 411 mil em 2009). Lidas em 25/12/2026: é o caso dos minoritários no resultado operacional. Na 008087, a versão 3 (9803, de 21/06/2011) zerou a conta 3.04.05.04, e o EBIT de 2010 foi de 1.068.948 a 1.083.524, a mesma diferença do lucro. Na 009040, a versão 2 (11918, de 04/10/2011) tem os mesmos números da 1 e mostra a conta, e já está corrigida. Falta ver a conta dentro das versões antigas, no pacote do RAD, para a correção valer desde a entrega delas.
- **Fica (020630), ITR 09/2026 (162709):** a demonstração do resultado dos nove meses está toda zerada, com prejuízo de 5.130 nos outros quadros.
- **Neoenergia (015539), doze meses de 09/2017 na visão da época:** o lucro certo é 341.487 mil, e o motor dá 378.908 (antes destas regras, 410.280). A soma junta trimestres da entrega original com os reapresentados. É do método, e não de um documento errado.
- **Lupatech (020060), 2017 a 2019:** o lucro total e a parte dos minoritários divergem entre os quadros, e nenhum deles decide. Ler as notas.
- **Inepar, BHG, Sondotécnica e Economatica em `lidos_e_mantidos.csv`:** 21 janelas mantidas em 24/12/2026 mudam com as leituras de 25/12/2026, com o motivo em cada LEIA_ME.
- **Valor adicionado sem retenções, com depreciação só no fluxo de caixa:** 154 janelas, 24 no consolidado, ficam com o zero publicado, porque nada no quadro o desmente ([lista](../../../versionado/audits/depreciacao_sinal_e_omitida_20261225/LEIA_ME.md)).
- **Correção que não chegou ao outro documento (leitura da rodada definitiva, 25/12/2026):** 45 linhas de 12 companhias em que uma regra corrige um documento e outro documento do mesmo período repete o número publicado, sem regra ([lista](../../../versionado/audits/definitiva_leitura_20261225/comparativo_sem_regra.csv)). Os dois passam a discordar, e a coluna do ano anterior fica vazia (002100 em 2018 e 013439 em 2023). Ler cada documento e corrigir ou deixar como está. Fazer na rodada incremental.
- **Springer (010960), doze meses de 03/2016, erro conhecido na definitiva:** a receita sai 27.873 mil, e o certo é 43.779. O ITR de 03/2015 (48489) traz 28.409 mil no trimestre, mas o semestre inteiro soma 23.002, com 10.499 no segundo trimestre, e o ano usa um 1T15 de 12.503. O EBIT (−13.278, contra −19.176 na soma) e o lucro (−9.920, contra −16.175) da mesma data têm o mesmo defeito, antes e depois desta rodada. Na rodada incremental: estudar a restrição do 1T15 (48489 e a coluna do 56583) desde 14/08/2015, quando o semestre o desmentiu, e rever a regra ISOLATED_QUARTER_50045, que tomou o 1T15 como certo.
- **Rota única que esvazia receita e EBIT:** quando uma linha de lucro perde a conta que as outras usavam, a rota única da DRE (08/12/2026) esvazia também a receita e o EBIT de doze meses. Na definitiva há dois grupos. **As duas contas da linha concordam, e a perda é só do método:** 004448 (09/2023), 020028 (receita de 09/2023) e 020907 (03/2014). **As contas discordam, e vazio é o prudente:** 020028 (03/2023), 012823 (06/2024) e 020907 (03/2013). O EBIT da 020028 em 09/2023 usava um comparativo já reapresentado, e a soma da 010880 (09/2013) não foi refeita. Avaliar se a linha pode ficar quando as contas dela concordam entre si, o que só alcança o primeiro grupo. É mudança de método: decisão do pesquisador.
- **D&A validada que perde o controle sem ser desmentida (019909, 06 e 09/2024):** as regras restringem as linhas 3.07 e 3.08, e a prova da D&A deixa de fechar. O valor de antes (93.815 mil em 06/2024) não foi desmentido, e a D&A estimada continua. Ver junto da rota única.
- **008427, 09/2022:** o lucro de doze meses é a soma dos trimestres (−13.862 mil), e os nove meses publicados levam a −14.063. Falta ler a causa dos 201 mil.
- **Nexpe (021180), individual do segundo e do terceiro trimestre de 2023:** o lucro (−8.577 e 5.853) não é a diferença dos acumulados (−22.547 e −13.834). O consolidado já está corrigido, e é ele que a base usa.
- **009989, 2013:** a receita do ano (115.915 mil) é menor que a dos nove meses (167.896) porque os ITR 06 e 09/2013 trazem a receita bruta, e o ano e os primeiros trimestres, a líquida. Os doze meses de 03/2014 saem 46.648, e o certo é 83.786 ([prova](../../../versionado/audits/receita_apresentacao_20261129/prova_extremos.md)). Não é regra de conta: cabe um valor provado em `quebras_excecoes.json`, ou os trimestres líquidos lidos na nota.
- **Bradespar (018724), doze meses de 03/2012, na visão da época:** a depreciação (6 mil) e o EBITDA (1.927.199 mil) ficam vazios. O ITR 03/2011 (7908) consolidava a parte da Vale, e o seguinte já não. Os dois valores eram coerentes com o critério novo. Uma regra que use o comparativo do próprio documento os recuperaria.
- **Prio (022187), ITR 06/2017 (67688):** a depreciação do semestre no valor adicionado é 127 mil, menos que os 12.715 do primeiro trimestre. É erro do documento, e os doze meses ficam vazios na época.
