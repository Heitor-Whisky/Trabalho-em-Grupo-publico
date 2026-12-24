# Janelas com retorno e sem linha nos alertas (24/12/2026)

Toda janela com retorno deveria ter uma linha na tabela de alertas: o rótulo que compara as duas fontes do retorno (`return_cross_check`) e as marcas do que aconteceu nela (papel em recuperação judicial, restituição de capital). Na v17, 771 das 11.768 linhas não têm. O rótulo ficou vazio e as marcas ficaram falsas, como se a janela tivesse sido conferida e estivesse limpa.

**Regra nova na cadeia.** `cadeia_base.retornos.complete_alerts` dá a cada uma a linha, pela mesma regra das outras (`return_crosscheck.classify`). O passo para se sobrar janela com retorno sem rótulo, e o recibo conta as janelas por rótulo. Nenhum retorno muda.

O que as 771 ganham ([janelas.csv](janelas.csv), gerado por `medir.py` com as séries canônicas de 24/12/2026):

| Rótulo | Janelas |
|---|---|
| `corrigido_para_b3`: a série da B3 é completa e a janela passa a ela | 541 |
| `somente_b3`: já eram da B3, sem par no Yahoo | 219 |
| `corrigido_documental`: valor do direito de subscrição somado (RSID3 e PFRM3) | 4 |
| `sem_comparacao_b3_quebra`: fica no Yahoo, porque a série da B3 quebra num direito que a regra não mede | 6 |
| sem rótulo, porque o retorno fica suspenso (REDE3 12/2019) | 1 |

As seis são AALR3 09/2024, BIED3 03/2023 e 06/2025, MEAL3 09/2015, RNEW3 09/2022 e VIVR3 12/2023.

**Errata da v17: 62 dessas janelas tinham alerta de evento e apareciam sem nenhum.** São 60 com pregões em situação especial (53 no boletim da recuperação judicial, as outras na extrajudicial, em papel sancionado ou no boletim 58) e duas com restituição de capital (OIBR3 12/2012 e BRPR3 06/2023). Estão na coluna `alerta_por_evento`. Na v17, elas ficaram no cenário `sem_janelas_com_alerta`, que deveria tirá-las. A amostra principal não usa esse alerta. Na base nova, 67 das 771 ficam com `janela_com_alerta`: as 62 e as seis sem comparação, com a RNEW3 09/2022 nas duas contas.

**As janelas que já tinham linha.** A mesma regra refaz as marcas de evento das outras 10.997 janelas, para que toda janela seja lida na mesma série. O rótulo delas não muda, porque pode vir de decisão. Mudam seis marcas em cinco janelas ([marcas_refeitas.csv](marcas_refeitas.csv)):

| Janela | Marca | v17 | Base nova | Causa |
|---|---|---|---|---|
| OIBR3 06/2012 | restituição de capital | não | sim | a série de hoje tem a restituição |
| SMLE3 06/2014 | restituição de capital | não | sim | idem |
| PRIO3 12/2013 | situação especial e boletim 58 | não | sim | a série de hoje inclui o boletim 58 |
| CGAS5 09/2019 | marca X sem fator | sim | não | a série de hoje tem o provento dessa marca |
| DXCO3 09/2021 | marca X sem fator | sim | não | idem |

**As três primeiras são errata da v17:** o evento existe e a janela aparecia sem ele. As células que mudam saem em `celulas_mudadas.csv`, e o recibo as conta em `marcas_refeitas`.
