# As 11 janelas em que a B3 e o Yahoo mais diferem (28/12/2026)

Fecha o item D4 da [auditoria do programa](../auditoria_programa_20261224/LEIA_ME.md): das janelas que passam à série da B3, 11 diferem do Yahoo em mais de 5 pontos percentuais. Cada uma foi lida pregão a pregão, com o preço da COTAHIST ao lado do preço do Yahoo ([janelas.csv](janelas.csv)).

**Dez estão certas na B3 e uma estava errada.**

| Causa | Janelas |
|---|---|
| mesmo provento nas duas fontes, fórmula diferente para o dia ex (a da base é a decidida em B4) | SYNE3, WEST3, SCAR3, UNIP6 |
| o Yahoo ajusta um valor errado ou não ajusta | CLSC4, TIMS3, OIBR3, GFSA3 |
| o Yahoo tem outro fechamento na entrada ou na saída | MGEL4, HOOT4 |
| **falta um evento na B3** | **DXCO3 09/2021** |

## A bonificação da Dexco

Bonificação é ação nova entregue de graça a quem já tem a ação. A companhia não muda de valor: quem tinha 10 ações passa a ter 11, e o preço de cada uma cai na mesma proporção. Se a série não sabe da bonificação, essa queda vira prejuízo que ninguém teve.

A Dexco deu 1 ação para cada 10, com dia ex em 15/12/2021 (RCA de 09/12/2021, IPE 923981). A quantidade de ações da base já lia esse ato (`versionado/insumos/ff3/eventos_data_ex_2_25.csv`), mas a série de preços não. A B3 não devolve o evento, e a marca do pregão é a letra X. Como havia dividendo e JCP na mesma data, a série dava a letra por explicada e não parava.

A linha entrou em `versionado/live/eventos_documentados/eventos_documentados.csv`. Com ela, só um pregão muda nas 639 séries, e em % ou fração:

| Medida | Formação | Sem a linha | Com a linha | v17 (Yahoo) |
|---|---|---|---|---|
| retorno de três meses | 09/2021 | -12,1608 | -4,0168 | -3,4280 |
| momento | 03/2022 | -0,2054 | -0,1317 | -0,2114 |
| momento | 06/2022 | -0,4920 | -0,4449 | -0,4958 |
| momento | 09/2022 | -0,3746 | -0,3166 | -0,3793 |

Os betas das formações seguintes também usam o mês de 12/2021. O que a linha muda neles sai na rodada. O retorno da v17 veio do Yahoo, que tem a bonificação. O momento da v17 já trazia a queda falsa: a regra dela trocava o mês pela B3 quando as duas fontes diferiam em mais de 5 pontos.

A tabela da errata da v17 traz -12,1608 para essa janela, com a nota "medido, a confirmar na rodada nova". O valor certo é -4,0168. Os três momentos acima também são errata da v17.

## O que foi procurado além das 11

- **Os 14 atos com data ex lida na FF3 2.25** (`eventos_data_ex_2_25.csv`) contra a série de preços: fora a Dexco, os que têm pregão dos dois lados já estão na série ou são de papel fora da base. O da CLAN4 (desdobramento de 1 para 2 em 10/2010) falta na série, e a companhia não tem linha na base.
- **A letra X, B ou G nova num dia que só tem provento em dinheiro:** 32 pregões. A Dexco é o único com queda acima de 7% depois de somado o provento.
- **Fator de quantidade do Yahoo sem par na B3, dentro das janelas da base:** 91 mudanças. A da Dexco é a única que vem com provento e sem registro. As demais são direito de subscrição, preço arredondado do Yahoo ou fator sem dia ex, já tratados em [avisos_ipe_20261224](../avisos_ipe_20261224/LEIA_ME.md) e [proventos_fras_le_20261224](../proventos_fras_le_20261224/LEIA_ME.md). Essas não foram relidas uma a uma aqui.
