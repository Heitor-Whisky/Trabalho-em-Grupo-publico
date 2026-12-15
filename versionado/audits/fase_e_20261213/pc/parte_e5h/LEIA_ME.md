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

A reprodução escolhe o mesmo documento e a mesma data que a tabela em **1.656 de 1.656 classes**. Comparo duas colunas:

- `tes_doc_<classe>`, o documento;
- `tes_ref_original_<classe>`, a data. Conto a data porque um FRE traz várias datas de exercício com o mesmo `doc_id`.

Para cada classe olhei a posição que supera, achada pela E5g (documento, data, entrega). Na pergunta da nota, a perda pode estar em dois lugares:

1. A posição não está entre os documentos que o e04 recebe.
2. A posição está lá, mas o `escolher()` não a usa.

A primeira linha da tabela abaixo fica entre os dois. A data existe na entrada, mas só como uma versão posterior. O `escolher()` a exclui pelo estado contemporâneo, que é a regra v2.14 T1: o documento vale desde a própria entrega. Isso é desenho, não defeito. A quantidade vigente em a não está na entrada.

Pela causa 2 em sentido estrito, quando a posição está presente e vigente e a ordenação a perde, a contagem é zero.

A rodada foi pelo `conferir --teto 4`: 2,0 s, pico de 0,33 GB.

## Causas

| Causa | Classes | Linhas |
|---|---:|---:|
| **Estado contemporâneo: só existe a versão posterior.** A linha com a data da posição existe em `acoes_docs_tesouraria_temporal`, mas só como FRE dos dados abertos entregue depois de a (a última versão do mesmo FRE, ou o FRE de anos seguintes). O `escolher()` a descarta pelo filtro de estado, `estado_desde > a`. A versão vigente em a, que está no RAD, não está na entrada. O atraso mediano é de 274 dias depois da entrega da versão do RAD (quartis 176 e 337). | 1.536 | 1.415 |
| ↳ a versão posterior traz a mesma quantidade | 1.506 | |
| ↳ a versão posterior traz **outra** quantidade: FRE reapresentado, vai para leitura (caso H) | 30 | 28 |
| **Ausente: posição intra-ano.** Trimestre do exercício em curso (71 em 31/03, 18 em 30/06, 25 em 30/09), lido numa versão do RAD; o FRE dos dados abertos daquele ano não traz essa data. | 114 | 97 |
| **Ausente: fim de exercício, espécie divergente.** 020788, 2018-12-31: o RAD dá 2.138.475 PN; os dados abertos dão a mesma quantidade como ON e nenhuma PN. Pede leitura. | 3 | 3 |
| **Ausente: ITR sem linha de tesouraria.** IMC 023574, ITR 1T26 (157470): está em `acoes_docs_emitidas`, mas o e02 não gera linha de tesouraria para ele. Não segui o filtro. | 3 | 3 |
| **Ordenação: presente e vigente em a, mas não escolhida** (distância, `preferir_doc`, `LIM_REF_APOS`, desempate) | **0** | **0** |
| **Total** | 1.656 | 1.518 |

A amostra de 30 linhas sorteadas (semente 0) tem 36 classes: 34 em "só versão posterior" e 2 em "intra-ano". As candidatas de cada uma, com filtro e chave, estão em `saidas/casos_e_amostra.json`.

## O mecanismo

**De onde vem o FRE nos dados abertos.** A tesouraria de FRE entra no e02 só pela função `tesouraria_fre()`, que lê `fre_tesouraria` dos dados abertos. Esses dados guardam só a última versão de cada FRE.

- A posição de 31/12/2015 que o FRE 2016 trazia em junho de 2016 aparece datada pela entrega da versão final. Em geral é o FRE do ano seguinte, por exemplo maio de 2017.
- O estado contemporâneo do e02 só a torna vigente a partir dessa entrega.
- Até lá, o `escolher()` fica com o melhor documento vigente, que é o DFP/ITR ou o FRE de um ano antes.

**As versões do RAD já estão coletadas.** As versões vigentes que a CVM não guarda estão no pacote, em `C:/motor_execucoes/fre_versoes_rad_20261207/trechos`: 1.653 das 1.656 classes estão na lista de 2.25 com decisão `incluido`. Os trechos baixados já trazem `MovimentacaoValoresMobiliariosMantidosTesouraria.xml`, listado com sha256 em `trechos.csv`. Conferi o de 57877: o sha256 começa com b988c1c39287 e bate. Mas `_versoes_rad()` lê desses FRE só o quadro de capital (`_capital_fre_trecho` → `fre_rad`, que tem `emitidas` e não tem tesouraria). As versões de ITR/DFP do RAD trazem tesouraria; as de FRE, não.

**Conclusão: a perda está toda na entrada.** Nenhuma classe cai por distância, `preferir_doc`, `LIM_REF_APOS` ou desempate. O `escolher()` recebe a data só como versão posterior e, pelo estado contemporâneo, ainda não pode usá-la em a. A versão vigente em a nunca chega a ele.

## Os cinco casos verdadeiros (2.25)

| Caso | a | Tabela usa | Posição que supera | No e04 em a? | Primeira aparição nos dados abertos |
|---|---|---|---|---|---|
| B 020451 ON 2017-06 | 2017-06-30 | ITR 60651 (30/09/2016): 16.020.000 | FRE RAD 66936 v2, entregue em 28/06/2017, posição 31/12/2016: 1.580.963 | não | FRE 74563 v12, publicado em 15/05/2018 |
| G 011312 ON 2016-06 | 2016-06-30 | DFP 45350 (31/12/2014): 8.425.000 | FRE RAD 57877 v5, 28/06/2016, posição 31/12/2015: 148.282.004 | não | FRE 65101 v26, 10/05/2017 |
| H 020575 ON 2011-07 | 2011-07-31 | FRE 5472 (31/12/2009): 43.990.100 | FRE RAD 10174 v3, 18/07/2011, posição 31/12/2010: 88.730.600 | não | FRE 17605 v17, 15/05/2012, com **74.753.200** (outro valor) |
| I 014320 PN 2011-05 | 2011-05-31 | FRE 7172 (28/09/2010) | FRE RAD 8657 v1, 27/05/2011, posição 31/12/2010: 24.060.356 | não | FRE 17552 v14, 14/05/2012 |
| J 017892 ON 2015-05 | 2015-05-31 | FRE 46296 (31/12/2013): 128.337 | FRE RAD 47850 v1, 28/05/2015, posição 31/12/2014: 1.227.749 | não | FRE 55698 v12, 06/05/2016 |

Em todos os cinco, a data da posição existe na tabela de tesouraria do e02. Mas cada candidata é FRE dos dados abertos com `estado_desde` depois de a. No mês a, o melhor candidato vigente é o documento que a tabela usa.

Chave de ordenação do escolhido. O 1 inicial significa sem `preferir_doc`; o segundo número é |ref − d| em dias.

| Caso | Chave | Documento | Concorrentes |
|---|---|---|---|
| B | `(1, 273, False, …, 0, −1, '60651')` | ITR 60651 | único usável a menos de 2 anos |
| G | `(1, 547, False, …, 0, −1, '45350')` | DFP 45350 | |
| H | `(1, 575, False, …, 1, −12, '5472')` | FRE 5472 | o mesmo FRE com 31/12/2008, a 940 dias |
| I | `(1, 516, False, …, 1, −8, '7172')` | FRE 7172 | |
| J | `(1, 514, False, …, 1, −6, '46296')` | FRE 46296 | |

Em todos, o escolhido é a referência vigente mais próxima. As listas completas estão em `saidas/casos_e_amostra.json`.

Em B, G e J também não há linha de ITR/DFP com tesouraria entre a referência da tabela e a. Em B, por exemplo, falta tudo entre 2016-12 e 2019-06. Não segui o motivo, como no ITR da IMC; fica como limite deste diagnóstico.

Em H, a versão final dos dados abertos diverge da versão do RAD vigente em a: 74,75 milhões contra 88,73 milhões para 31/12/2010. São duas versões do FRE com números diferentes para a mesma data, o caso que o cartão manda para leitura. Há 30 classes assim (28 linhas), marcadas em `versao_posterior_mesma_quantidade = false`.

## O que isso implica para a programação (só observação)

Para a regra decidida em 15/12 (posição mais recente, ajustada) valer na cadeia, o e02 precisa de duas coisas:

- **Tesouraria do FRE do RAD.** Gerar linhas `FRE_tesouraria` a partir dos trechos de movimentação das versões do RAD, datadas pela entrega de cada versão. Para essas 1.653 classes não é preciso baixar nada: os trechos já estão no pacote, conferidos por sha256.
- **Posições intra-ano.** Aceitar as posições de trimestre do exercício em curso que vêm nessas versões (as 114 classes intra-ano).
- **Reapresentação.** As 30 classes cuja versão posterior traz outra quantidade vão para leitura antes.

Os 6 casos restantes (020788 PN e IMC) pedem leitura antes de qualquer regra.

## Arquivos

- `scripts/e5h_diagnostico.py`: diagnóstico. Lê a 2.25, a lista do RAD e `classes_e5g.csv` da E5g.
- `scripts/rodar.sh`: rodador pelo `conferir`.
- `saidas/causas_classes.csv`: uma linha por classe travada, com causa, subcausa, documento escolhido e reproduzido, posição que supera, entradas de FRE dos dados abertos com a mesma data e a decisão do RAD na 2.25.
- `saidas/casos_e_amostra.json`: os 5 casos e as 30 linhas sorteadas, com todas as candidatas de tesouraria até 3 anos de d (documento, tipo, versão, referência, publicação, estado, quantidade, filtro que a exclui e chave de ordenação).
- `saidas/resumo_e5h.json`: contagens.
- `log_rodadas.txt`.

Não baixei nem apaguei nada.
