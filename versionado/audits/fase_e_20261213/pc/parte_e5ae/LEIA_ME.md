# E5ae: atos de cancelamento de ações das reduções da E5ad

**O que foi feito:** baixei e li os atos de cancelamento de ações em tesouraria dos grupos da E5ad. Não apaguei nada.
- **Autorização:** Heitor, neste tópico, em 22/12/2026 01:08 UTC: "Pode baixar".
- **Download:** os 163 PDFs públicos do IPE da CVM, todos com sucesso.
  - Ficaram em `C:/motor_execucoes/atos_cancelamento_e5ae_20261222`, que é dado não confiável: lido com `python -I` e nada executado.
  - Fiz no máximo 1 pedido por segundo, só ao host `www.rad.cvm.gov.br`.
  - Os PDFs não vão para o git. `saidas/downloads_indice.csv` traz a url e o sha256 de cada um.
- **Texto:** extraído com pymupdf; 161 PDFs têm texto e 2 não. Não há OCR no PC.
  - 552039, ata do Conselho da 004537 de 09/03/2017: li a imagem da página. Ela aprova 300.000 ON e 900.000 PN e é o primeiro ato do grupo.
  - 318426, da 020575: é sobre garantia de dívida, não sobre cancelamento.

## Grupos

**De onde vêm:** `e5ad_universo.csv`, classe diferente de contradita, agrupado por (company_id, espécie, ref_tes, queda).
- São 63 grupos.
- Mais a 021130 ON: tesouraria de 31/12/2014, queda de 3.040.231, com a seguinte a mais de 400 dias.
- No total, **64 linhas** em `saidas/cancelamentos_curados_proposta.csv`.

**Como li:**
- Para cada grupo, li os trechos com "cancel" de cada ato (`saidas/candidatos.csv` e `atos_quantidades.csv`).
- Registrei o primeiro documento entregue que **aprova** o cancelamento, com a quantidade.
- Proposta à assembleia, parecer do conselho fiscal e programa de recompra não contam como prova.

**Quando nenhum ato serve, entra o FRE achado na E5ad:**
- 020125: o 15.1 da âncora dá tesouraria 0; a AGO/E só traz a proposta.
- 020974: movimentação de tesouraria do exercício de 2011.
- 021130: redução de capital do FRE, de 27/02/2015, entregue em 09/06/2015.

**Casos especiais:**
- **Duas quedas sobre a mesma tesouraria** (004537 PN 2016, 019917 ON 2014, 020931 ON 2013): uma linha por queda.
- **020745:** a queda está na base da ref_tesouraria. Houve bonificação (fator 1,099906, data ex 09/05/2023) antes do cancelamento de 7.000.000 em 15/05/2023.
  - A queda de 6.980.000 na base da linha equivale a 6.345.997 na base da ref_tesouraria.
  - Na mesma base, o ato dá 6.364.180. Confere a 0,3%.

## Resultado

**Coluna `confere`:**

| confere | linhas do CSV | linhas×espécie do painel | ato entregue até a data de informação |
|---|---|---|---|
| sim | 54 | 131 | 130 |
| soma de atos (014460, 016101) | 2 | 5 | 5 |
| não | 8 | 16 | 16 |

- **Quantidade conferida** (sim ou soma): 56 grupos e 136 linhas×espécie.
  - Em 135 delas, o documento foi entregue até a data de informação (a).
  - A exceção é 020974 2011-09: só o FRE de 31/05/2012 prova.
- **Efeito:**
  - 61 linhas com cancelamento aprovado em ato;
  - 1 pelo 15.1 do FRE, 1 pela movimentação do FRE e 1 pela redução do FRE;
  - nenhum grupo fica só com proposta ou programa de recompra.
- **Grupos sem prova:** nenhum (`saidas/grupos_fora.csv` está vazio).

**Divergências** (a quantidade do ato difere da queda; cada uma explicada em `observacao`):
- 004537 PN 2016, segunda queda: 823.544 contra 900.000 no ato.
- 004537 PN 2026: 270.107 contra 343.317.
- 008133 ON 2022: 11.836.007 contra 13.000.000.
- 019917 ON 2014: 10.985.579 e 10.322.903 contra 12.684.458.
- 020915 ON 2013: 5.880.657 contra 6.000.000.
- 020931 ON 2013, segunda queda: 2.601.154 contra 5.230.532.
- 022187 ON 2025: 23.850.910 contra 26.890.385.

**Causa das divergências (revisão depois do commit 8d32776f, conferida na E5af):** a queda é o saldo entre cancelar e emitir ações antes da linha.
- Em 004537 PN 2017, 008133, 019917, 020931 e 022187, as emitidas caem exatamente a quantidade do ato e depois sobem.
- Em 020915, um passo só, mas o mesmo ato emite as 119.121 ações.
- Em 004537 PN 2026, um passo só de 270.107 contra 343.317 no ato, e os 73.210 de diferença não têm documento no PC. O `observacao` de cada linha `nao` traz a conta; o detalhe está em `parte_e5af/LEIA_ME.md`, item 5. Isso corrige a premissa do cartão de que a quantidade cancelada é a queda das emitidas: com emissão no meio, é a quantidade do ato.

**Listados à parte** (`saidas/casos_sem_arquivo.csv`):
- **Contraditas da E5ad**, 020710 ON 2018-12 e 022799 ON 2014-12: nenhum ato de cancelamento no índice do IPE no intervalo.
- **`sem_posicao_seguinte` com a queda cabendo na tesouraria:**
  - 020362 ON 2026-11 e 024848 ON 2026-11.
  - Há atos de cancelamento no índice (1587840; 1584151 e 1584227), mas não foram baixados, porque ficam fora dos 163.

## Formato do CSV

**`cancelamentos_curados_proposta.csv`:**
- Codificação: UTF-8, quebra LF, quantidades em inteiros sem separador (até o commit 8d32776f tinham ponto de milhar).
- Colunas: company_id, especie, ref_tesouraria, quantidade_cancelada, quantidade_no_ato, confere, efeito, documento_tipo, documento_titulo, documento_data_entrega, numProtocolo, url, sha256, trecho_literal, observacao.
- **Soma de atos:** os protocolos, as urls e os sha256 vêm separados por `;`, e a data de entrega é a do último ato.
- **FRE:** numProtocolo é `FRE:<id do documento>`, como no CSV do PR 136.
- **020745:** a base é convertida pelo fator da própria bonificação no `eventos_ledger` (1,0999058…), lido do pacote, e não mais digitado; a quantidade muda em 1 ação.
- **011592 PN:** numProtocolo é só a ata da Diretoria (775126), porque `;` ali é soma de atos. O fato relevante do mesmo dia (775121), que dá as espécies, vai no trecho e na observação.

**`atos_cancelamento.csv`:** as mesmas linhas, mais a data da deliberação e o total de ações da espécie depois do cancelamento, quando o ato traz.

## Scripts

- `e5ae_grupos.py`: grupos e protocolos.
- `e5ae_baixar.py`: download.
- `e5ae_texto.py`: extração do texto.
- `e5ae_trechos.py`, `e5ae_quantidades.py`, `e5ae_candidatos.py`: leitura.
- `e5ae_curar.py`: as decisões por grupo, com o motivo de cada uma.
- `e5ae_resumo.py`: o resumo.
- `e5ae_sem_arquivo.py`: os casos à parte.

## Releitura dos candidatos mistos

017671, 023248 e 024090 tinham candidatos de aprovação e de proposta. Relidos até o fim do parágrafo:
- **017671:** a ata 1403848 apresenta a "proposta de cancelamento" ao Conselho, e o Conselho a aprova no mesmo item, por unanimidade; o comunicado 1403845 confirma.
- **023248:** o fato relevante 793966 diz que o Conselho deliberou o cancelamento de 3.500.000.
- **024090:** o comunicado 1086060 diz que o Conselho aprovou o cancelamento de 4.139.434.

Nenhum vai à assembleia: os três ficam como `cancelamento_aprovado`.
