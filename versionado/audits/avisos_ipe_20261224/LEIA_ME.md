# Avisos aos acionistas lidos em 24/12/2026

A CVM recusa pedidos da nuvem, e estes 72 atos do IPE ficaram na lista do que ler. O PC os baixou em 24/12/2026. Aqui está o que eles dizem e o que muda. Os documentos ficam fora do repositório, porque trazem dados de pessoas; cada linha guarda o protocolo e o sha256.

```
python versionado/audits/avisos_ipe_20261224/medir.py <pasta das séries canônicas> <pasta dos anos da COTAHIST>
```

Rode sobre séries feitas **sem** as linhas de `eventos.csv`: com elas a série já não quebra nesses dias.

## Razão de grupamento, desdobramento e bonificação

Em 11 dias a série da B3 parava por falta de razão documentada ([eventos_acoes_b3_20261223](../eventos_acoes_b3_20261223/LEIA_ME.md)). As 12 linhas de `eventos.csv` estão em [eventos_documentados.csv](../../live/eventos_documentados/eventos_documentados.csv) (a AMBV3 tem duas, porque a mesma ação está nas séries de duas companhias).

| Papel | Data com | Razão |
|---|---|---|
| GFSA3 | 22/03/2017 | 13,483023074 ações viram 1 |
| GFSA3 | 22/09/2022 | 9 viram 1 |
| SAUD3 (então ODPV3) | 04/04/2022 | 1 nova para cada 10 |
| SLCE3 | 08/05/2023 | 10% |
| EZTC3 | 29/04/2016 | 5,0575541722% |
| EZTC3 | 26/04/2019 | 21,2108114007% |
| AMBV3 e AMBV4 | 17/12/2010 | cada ação passa a 5 |
| DMMO3 | 31/05/2019 | 10 viram 1 |
| RNEW3 e RNEW4 | 21/11/2018 | 10 viram 1 |

Na GFSA3 a razão veio diferente da do FRE porque houve cancelamento ou arredondamento no mesmo ato. Na de 2017 a série segue parada em 17/03/2017, o dia em que a ação perdeu o direito de comprar ações da Tenda.

Seis janelas da base da v17 passam por um destes dias (`janelas.csv`). Com a razão, a série da B3 fica completa nelas, e o retorno muda pouco: SLCE3 03/2023 −0,25 ponto, EZTC3 03/2019 −0,13 e as outras até 0,10. É a prova de que as razões estão certas.

## Direito de subscrição

Quem tem a ação na véspera do dia ex recebe o direito de comprar ações novas a preço fixo e pode vender esse direito na bolsa. O retorno certo soma o que o direito valia. A v17 fez essa conta em 295 janelas (regra E10), e 26 ficaram de fora ([lista](../proventos_fras_le_20261224/direitos_fora_do_e10.csv)) por falta da relação de direitos por ação. `direitos.csv` traz a relação lida em 24 delas. Faltam a PDGR3 06/2012, sem documento, e a HYPE3 09/2012, em que o direito era a uma ação de outra companhia e não tem valor por ação.

A regra é a do E10, sem mudança: soma-se à saída a relação vezes o último preço do direito na B3 até a saída, e a janela muda se a diferença passa de 1 ponto. Direito sem preço não mede nada. O que está no preço mínimo da bolsa (R$ 0,01) só não mede quando um tique dele vale mais de 1 ponto do retorno, como nas 35 linhas `direito_no_piso` do E10. Uma janela com um direito assim é suspensa, como a v17 fez nas 35, também nas 22 em que o Yahoo não ajustou (`correcoes_retorno_v17.parquet`; a coluna `decisao` do E10 ainda diz `manter`). Sem preço nenhum, ela é suspensa se o Yahoo aplicou um fator teórico, e fica com alerta se ele não ajustou.

| Janela | v17 | Com o direito | Decisão |
|---|---:|---:|---|
| RSID3 09/2012 | −4,98% | −2,45% | corrigir |
| PFRM3 12/2015 | 36,51% | 33,76% | corrigir |
| PFRM3 12/2016 | 26,66% | 28,34% | corrigir |
| PFRM3 12/2017 | −20,47% | −23,73% | corrigir |
| PDGR3 12/2017 | −19,48% | −18,10% | corrigir |
| PDGR3 12/2020 | 36,44% | 38,71% | corrigir |
| JALL3 06/2023 | 20,27% | 21,35% | corrigir |
| PDGR3 03/2015 | −31,36% | direito no preço mínimo | suspender |
| REDE3 12/2019 | 17,13% | direito sem negócio | suspender |
| PDGR3 06/2022 | −22,22% | direito no preço mínimo | suspender |
| PDGR3 09/2023 | −89,38% | direito no preço mínimo | suspender |

Das outras 15, doze ficam como estão (diferença de até 0,9 ponto) e três ficam com alerta (`direitos_janelas.csv`).

**Entrada na base nova.** A cadeia só aplicava a deslistagem e a série completa da B3, e estas janelas têm a série parada no dia do direito. As onze entram pela [tabela dos direitos](../../live/direitos_subscricao/LEIA_ME.md), no campo `direitos` de `retornos_novos`. `conferir_regra.py` confere que a regra da cadeia dá os retornos medidos aqui.

- **IFCM3 12/2025.** A janela tem dois direitos com o mesmo código IFCM1 e ISIN diferente, e a conta soma os dois. O de 16/01/2026 terminou em R$ 0,01 (0,07 ponto) e o de 27/03/2026 em R$ 0,25 (1,02 ponto; fato relevante de 20/03/2026, protocolo 1493327, achado na revisão do PR 188). Com eles o retorno é −23,70%, contra −24,06% da v17: a janela fica como está.
- **PDGR3.** Dois avisos corrigem a relação do anterior (2018 e 2023): vale o último.
- **BIED3.** O aviso diz ex em 20/04/2023 e em 07/07/2025; a B3 marca 24/04/2023 e 08/07/2025. Vale o dia da B3, em que o preço passou a ser sem o direito.

## Proventos em que o Yahoo ajusta mais que a B3

Nos cinco casos em aberto ([yahoo_b3_completa_20261224](../yahoo_b3_completa_20261224/LEIA_ME.md)) o documento confirma o valor da série da B3. Nada muda.

| Papel | Dia ex | O que o documento diz | Protocolo |
|---|---|---|---|
| ROMI3 | 14/03/2018 | JCP bruto de R$ 0,0623031263 | 602044 |
| RANI3 | 29/04/2020 | R$ 0,0107973454 | 761727 |
| WLMM4 | 02/05/2022 | dividendo total de R$ 9.709.820,02, que dá os R$ 0,27815 da B3; o JCP de R$ 0,094534 é de outro dia (ex 05/04/2022) e também está na série | 974744 e 957344 |
| CLSC4 | 02/05/2024 | R$ 0,033726577, em duas parcelas iguais | 1231675 |
| PTBL3 | 24/03/2022 | R$ 0,02474647 | 955538 |

## Outras leituras

- **RECV3 03/2022 e CVCB3 03/2022.** As ofertas de 04/06/2022 (RECV3, R$ 23,50) e de 14/06/2022 (CVCB3, R$ 7,70) foram públicas, com esforços restritos e prioridade aos acionistas (protocolos 987988, 990898, 990605 e 992790). O Yahoo cortou os preços anteriores por causa delas. A prioridade não se negocia, e a B3 não marca dia ex: vale o retorno da B3.
- **Ações de outra companhia.** Em quatro janelas da base o acionista recebeu ações de outra companhia, e a v17 ficou com o fator teórico do Yahoo. A conta é a das cisões que a v17 já corrigiu (E02): o retorno da ação na B3 mais a relação vezes o fechamento da ação recebida, no dia da saída (`acoes_janelas.csv`). Três diferem mais de 1 ponto e entram na [tabela dos direitos](../../live/direitos_subscricao/LEIA_ME.md):
  - **ENEV3 03/2012** (então MPXE3): uma ação da CCX por ação (protocolos 332182 e 337316), −24,05% contra −16,16%.
  - **CSAN3 09/2014:** uma da Cosan Logística por ação (protocolos 439732 e 440849, assembleia de 01/10/2014), −17,52% contra −15,98%.
  - **BRAP3 09/2021:** 0,332373453 da Vale por ação (protocolos 926814 e 915967), 9,65% contra 11,42%.
  - **MRVE3 09/2018** (Log) difere 0,79 ponto e fica. A relação veio de uma circular da B3 sem arquivo guardado, e por isso não serve de prova.
