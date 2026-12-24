# Distribuição que muda sem marca de evento (24/12/2026)

A COTAHIST numera cada distribuição de um papel. Em 23 pregões das séries canônicas esse número muda, a B3 não marca evento, a série segue sem parar e o retorno do dia difere mais de 1% do Yahoo. A lista é da fase F; aqui está a leitura de cada um (`leitura.csv`). **Nenhum muda uma janela da base da v17.**

| Leitura | Pregões | O que é |
|---|---|---|
| `evento` | 7 | falta um evento em ação na série |
| `parada` | 4 | subscrição que a B3 não marcou nesse papel |
| `yahoo` | 6 | o Yahoo repete ou desloca um dia; nas cinco janelas da base com esses dias, o retorno da B3 é igual ao da v17 |
| `sem prova` | 5 | papel pouco negociado, sem causa lida |
| `sem evento lido` | 1 | CTAX3, sete anos sem pregão com esse código |

**Por que falta.** Quando uma companhia bonifica ou grupa as ações, as duas classes mudam no mesmo dia. A marca só aparece no pregão seguinte do papel. Se uma das classes passa semanas ou meses sem negócio, a marca já saiu quando ela volta, e só o número mudou. Em seis dos sete casos a outra classe já tem o evento com documento em [eventos_documentados.csv](../../live/eventos_documentados/eventos_documentados.csv): TEKA3, PATI3 (duas vezes), PATI4 (duas) e DOHL3.

**O que falta.** Ler nos documentos já citados (IPE 499028, 393882, 457051, 532577 e 421164; FRE 17.3 da Panatlântica de 2012) que o ato vale para as duas classes, e então pôr as seis linhas. A BTTL3 (hoje EPAR3) de 25/11/2015 parece um grupamento e não tem documento. Nada disso trava a rodada: TEKA3, PATI e DOHL3 não têm linha na base, e a EPAR3 só entra em 12/2020.

**Direitos negociados sem parada na série.** O caso da IFCM3 de 08/2022 mostrou que a B3 pode não marcar nem a subscrição. Por isso cruzei todos os códigos de direito da COTAHIST desde 2010 com as janelas da base: 237 janelas têm um direito que começa a negociar nelas, e em nove delas a série não para. Em sete o dia ex é o da entrada da janela ou anterior, e a janela não perde nada. Restam as duas da IFCM3: 06/2022, já corrigida na v17, e 09/2024, com ex em 13/11/2024. Nesta o direito fechou a R$ 0,01, o preço mínimo, com a ação a R$ 0,06 na saída, e o Yahoo não aplicou fator (−64,71% nas duas fontes). Pela regra do E10 ela fica como está, com alerta. A relação de direitos por ação está no aviso IPE 1300404, não lido.
