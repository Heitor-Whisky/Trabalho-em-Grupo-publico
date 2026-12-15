# E5h: onde a cadeia FF3 2.25 perde a posição de tesouraria mais recente

Este é só um diagnóstico: não muda a cadeia nem a tabela.

- **Tabela:** 2.25 definitiva, critério contemporâneo, rodada de 14/12/2026 em `C:/motor_execucoes/ff3_pacote_v2_25`.
- **Código:** pacote `marketdata/ff3`, commit 59017ea6.
- **Linhas analisadas:** as 1.518 linhas (1.656 classes) que a E5g deixou travadas na 2.25. Uma classe está travada quando existe posição de tesouraria entregue até a data a, mais recente que a da tabela e diferente dela, depois dos fatores de evento, da escala e da versão.

## Método

`scripts/e5h_diagnostico.py` refaz o `escolher()` do e04 sobre `acoes_docs_tesouraria_temporal`, a entrada de tesouraria que o e04 usa no critério contemporâneo. A cópia mantém:

- o filtro de estado contemporâneo (`estado_desde <= a < estado_ate`);
- o filtro de publicação (`data_pub <= a`);
- o limite `LIM_REF_APOS` (200 dias);
- a chave de ordenação `(preferir_doc até 135 dias, |ref − d|, ref > d, −publicação, ITR/DFP antes de FRE, −versão, doc_id)`.

A reprodução escolhe o mesmo documento que `tes_doc_<classe>` da tabela em **1.656 de 1.656 classes**.

Para cada classe olhei a posição que supera, achada pela E5g (documento, data, entrega). Classifiquei a perda em dois tipos:

1. A posição não está entre os documentos que o e04 recebe na data a.
2. A posição está lá, mas o `escolher()` não a escolhe.

A rodada foi pelo `conferir --teto 4`: 2,0 s, pico de 0,33 GB.

## Causas

| Causa | Classes | Linhas |
|---|---:|---:|
| **1. Ausente em a: só existe em versão posterior.** Nos dados abertos, a data da posição só aparece em FRE entregue depois de a: a última versão do mesmo FRE, ou o FRE de anos seguintes. O atraso mediano é de 274 dias depois da entrega da versão vigente. | 1.536 | 1.415 |
| **1. Ausente: posição intra-ano.** Trimestre do exercício em curso (71 em 31/03, 18 em 30/06, 25 em 30/09), lido numa versão do RAD; o FRE dos dados abertos daquele ano não traz essa data. | 114 | 97 |
| **1. Ausente: fim de exercício, espécie divergente.** 020788, 2018-12-31: o RAD dá 2.138.475 PN; os dados abertos dão a mesma quantidade como ON e nenhuma PN. Pede leitura. | 3 | 3 |
| **1. Ausente: ITR sem linha de tesouraria.** IMC 023574, ITR 1T26 (157470): está em `acoes_docs_emitidas`, mas o e02 não gera linha de tesouraria para ele. Não segui o filtro. | 3 | 3 |
| **2. Presente, mas não escolhida** (distância, `preferir_doc`, `LIM_REF_APOS`, desempate) | **0** | **0** |
| **Total** | 1.656 | 1.518 |

A amostra de 30 linhas sorteadas (semente 0) tem 36 classes: 34 em "só versão posterior" e 2 em "intra-ano". As candidatas de cada uma, com filtro e chave, estão em `saidas/casos_e_amostra.json`.

## O mecanismo

**De onde vem o FRE nos dados abertos.** A tesouraria de FRE entra no e02 só pela função `tesouraria_fre()`, que lê `fre_tesouraria` dos dados abertos. Esses dados guardam só a última versão de cada FRE.

- A posição de 31/12/2015 que o FRE 2016 trazia em junho de 2016 aparece datada pela entrega da versão final. Em geral é o FRE do ano seguinte, por exemplo maio de 2017.
- O estado contemporâneo do e02 só a torna vigente a partir dessa entrega.
- Até lá, o `escolher()` fica com o melhor documento vigente, que é o DFP/ITR ou o FRE de um ano antes.

**As versões do RAD já estão coletadas.** As versões vigentes que a CVM não guarda estão no pacote, em `C:/motor_execucoes/fre_versoes_rad_20261207/trechos`: 1.653 das 1.656 classes estão na lista de 2.25 com decisão `incluido`. Os trechos baixados já trazem `MovimentacaoValoresMobiliariosMantidosTesouraria.xml`. Mas `_versoes_rad()` lê desses FRE só o quadro de capital (`_capital_fre_trecho` → `fre_rad`, que tem `emitidas` e não tem tesouraria). As versões de ITR/DFP do RAD trazem tesouraria; as de FRE, não.

**Conclusão: a perda está toda na entrada.** Não há nenhuma classe da causa 2. O `escolher()` não perde a posição nova: nunca a recebe.

## Os cinco casos verdadeiros (2.25)

| Caso | a | Tabela usa | Posição que supera | No e04 em a? | Primeira aparição nos dados abertos |
|---|---|---|---|---|---|
| B 020451 ON 2017-06 | 2017-06-30 | ITR 60651 (30/09/2016): 16.020.000 | FRE RAD 66936 v2, entregue em 28/06/2017, posição 31/12/2016: 1.580.963 | não | FRE 74563 v12, publicado em 15/05/2018 |
| G 011312 ON 2016-06 | 2016-06-30 | DFP 45350 (31/12/2014): 8.425.000 | FRE RAD 57877 v5, 28/06/2016, posição 31/12/2015: 148.282.004 | não | FRE 65101 v26, 10/05/2017 |
| H 020575 ON 2011-07 | 2011-07-31 | FRE 5472 (31/12/2009): 43.990.100 | FRE RAD 10174 v3, 18/07/2011, posição 31/12/2010: 88.730.600 | não | FRE 17605 v17, 15/05/2012, com **74.753.200** (outro valor) |
| I 014320 PN 2011-05 | 2011-05-31 | FRE 7172 (28/09/2010) | FRE RAD 8657 v1, 27/05/2011, posição 31/12/2010: 24.060.356 | não | FRE 17552 v14, 14/05/2012 |
| J 017892 ON 2015-05 | 2015-05-31 | FRE 46296 (31/12/2013): 128.337 | FRE RAD 47850 v1, 28/05/2015, posição 31/12/2014: 1.227.749 | não | FRE 55698 v12, 06/05/2016 |

Em todos os cinco, a data da posição existe na tabela de tesouraria do e02. Mas cada candidata é FRE dos dados abertos com `estado_desde` depois de a. No mês a, o melhor candidato vigente é o documento que a tabela usa.

Em H, a versão final dos dados abertos diverge da versão do RAD vigente em a: 74,75 milhões contra 88,73 milhões. Isso é FRE reapresentado com outro número. A regra decidida ("última versão entregue até a") pega 88,73 milhões até 15/05/2012 e 74,75 milhões depois.

## O que isso implica para a programação (só observação)

Para a regra decidida em 15/12 (posição mais recente, ajustada) valer na cadeia, o e02 precisa de duas coisas:

- **Tesouraria do FRE do RAD.** Gerar linhas `FRE_tesouraria` a partir dos trechos de movimentação das versões do RAD, datadas pela entrega de cada versão. Para essas 1.653 classes não é preciso baixar nada: os trechos já estão no pacote, conferidos por sha256.
- **Posições intra-ano.** Aceitar as posições de trimestre do exercício em curso que vêm nessas versões (as 114 classes intra-ano).

Os 6 casos restantes (020788 PN e IMC) pedem leitura antes de qualquer regra.

## Arquivos

- `scripts/e5h_diagnostico.py`: diagnóstico. Lê a 2.25, a lista do RAD e `classes_e5g.csv` da E5g.
- `scripts/rodar.sh`: rodador pelo `conferir`.
- `saidas/causas_classes.csv`: uma linha por classe travada, com causa, subcausa, documento escolhido e reproduzido, posição que supera, entradas de FRE dos dados abertos com a mesma data e a decisão do RAD na 2.25.
- `saidas/casos_e_amostra.json`: os 5 casos e as 30 linhas sorteadas, com todas as candidatas de tesouraria até 3 anos de d (documento, tipo, versão, referência, publicação, estado, quantidade, filtro que a exclui e chave de ordenação).
- `saidas/resumo_e5h.json`: contagens.
- `log_rodadas.txt`.

Não baixei nem apaguei nada.
