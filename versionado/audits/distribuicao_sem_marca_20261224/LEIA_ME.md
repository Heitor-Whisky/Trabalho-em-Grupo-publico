# Distribuição que muda sem marca de evento (24/12/2026)

A COTAHIST numera cada distribuição de um papel. Em 23 pregões das séries canônicas esse número muda, a B3 não marca evento, a série segue sem parar e o retorno do dia difere mais de 1% do Yahoo. A lista é da fase F; aqui está a leitura de cada um (`leitura.csv`). **Nenhum muda uma janela da base da v17.**

| Leitura | Pregões | O que é |
|---|---|---|
| `evento` | 9 | falta um evento em ação na série |
| `parada` | 4 | subscrição que a B3 não marcou nesse papel |
| `yahoo` | 6 | o Yahoo repete ou desloca um dia; nas cinco janelas da base com esses dias, o retorno da B3 é igual ao da v17 |
| `sem prova` | 3 | papel pouco negociado, sem causa lida |
| `sem evento lido` | 1 | CTAX3, sete anos sem pregão com esse código |

**Por que falta.** Quando uma companhia bonifica ou grupa as ações, as duas classes mudam no mesmo dia. A marca só aparece no pregão seguinte do papel. Se uma das classes passa semanas ou meses sem negócio, a marca já saiu quando ela volta, e só o número mudou. Em seis casos a outra classe já tinha o evento com documento em [eventos_documentados.csv](../../live/eventos_documentados/eventos_documentados.csv): TEKA3, PATI3 (duas vezes), PATI4 (duas) e DOHL3.

**Os 16 eventos que entram** ([eventos.csv](eventos.csv)). Os documentos dizem que cada ato vale para todas as classes, na mesma razão. As linhas estão no fim da tabela de eventos documentados:

- **Dos nove pregões da lista:** TEKA3 (100 para 1), PATI4 05/2012 e 09/2013, PATI3 12/2014 e 08/2016, DOHL3 (20%) e EPAR3, então BTTL3 (25 para 1, com negociação grupada desde 09/11/2015: avisos IPE 490579, 492206 e 494112). As duas de 29/07/2013, antes sem prova, são a bonificação de 5,61594089% da Panatlântica (IPE 388047).
- **Fora da lista, pelo mesmo motivo:** procurei todo pregão com salto acima de 10%, número de distribuição novo e nenhum evento. Entram BTTL4 (25 para 1), CTNM3 (4 para 1), MTIG3 (50 para 1), MTIG4 07/2016 (30 para 1), MLFT3 (10 para 1), SPRI5 e SPRI6 (50 para 1). Não estavam na lista porque o Yahoo não tem o papel ou não difere.

[conferencia.csv](conferencia.csv) (`conferir.py`) mostra que cada linha cai num pregão sem evento gravado em que o número de distribuição mudou. Sem a linha, a TEKA3 subiria 8.082% num dia; com ela, cai 18%. **Nenhuma janela da base da v17 contém um desses pregões**, então nenhum retorno dela muda. As séries da B3 têm de ser refeitas para ler as linhas.

**O que continua sem causa lida:** CTAX3, RNEW3, AHEB3 e CALI3, da lista. Da busca mais larga, o maior salto que sobra é o da LFFE4 (0,65 para 1,20, dez meses sem negócio). Os demais são de dois tipos: papel que ficou meses parado, fora das janelas da base, e variação forte entre pregões seguidos em janelas da base (AMBP3, AZUL3, BRAV3, LOGN3, OGXP3, BHIA3 e MGLU3). Nestas o retorno da v17 já foi comparado com o Yahoo ou corrigido por documento, menos em AZUL3 09/2024 e OGXP3 08/2013, que só têm a B3. Os saltos menores que 10% não foram lidos.

**Uma ressalva.** A Panatlântica também ofereceu ações novas aos acionistas em 07/2013 (2,8% em PN a R$ 17,80, perto do preço de mercado). O valor desse direito não entra no retorno do dia.

**Direitos negociados sem parada na série.** O caso da IFCM3 de 08/2022 mostrou que a B3 pode não marcar nem a subscrição. Por isso cruzei todos os códigos de direito da COTAHIST desde 2010 com as janelas da base: 237 janelas têm um direito que começa a negociar nelas, e em nove delas a série não para. Em sete o dia ex é o da entrada da janela ou anterior, e a janela não perde nada. Restam as duas da IFCM3: 06/2022, já corrigida na v17, e 09/2024, com ex em 13/11/2024. Nesta o direito fechou a R$ 0,01, o preço mínimo, com a ação a R$ 0,06 na saída, e o Yahoo não aplicou fator (−64,71% nas duas fontes). Pela regra do E10 o retorno fica como está, e a janela ganha o alerta do direito que não dá para medir ([tabela](../../live/direitos_subscricao/LEIA_ME.md)).

**A relação da IFCM3 não muda a decisão.** Do aviso IPE 1300404 (07/11/2024) foi lido o começo: emissão de 160.394.980 ações a R$ 0,15, com direito negociável. Sobre as 637.483.368 ações do ITR de 30/09/2024, dá cerca de 0,25 direito por ação. Com esse número, um tique de R$ 0,01 no direito vale 2,10 pontos pela conta do E10, que divide pelo preço da véspera do dia ex (R$ 0,12), ou 1,48 ponto sobre o preço de entrada (R$ 0,17), e a regra do E10 não mede um direito assim. Se a relação exata fosse menor e o tique valesse menos de 1 ponto, a diferença também seria menor que 1 ponto, e o retorno ficaria igual. A relação exata segue em [documentos_so_no_rad.md](../../../docs/pesquisa/pendencias/documentos_so_no_rad.md), só para registro.
