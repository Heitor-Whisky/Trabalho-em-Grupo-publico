# E5af: prova da chave TESOURARIA_SEM_O_CANCELADO (PR 136)

## O que foi rodado

- **Código:** PR 136, head `8994b61e5c6944840439665df095af99578ace83`, clonado em `C:/motor_execucoes/repo_e5af`.
  - O head antigo (`b9a9d952`) não foi rodado: a nota trocando o head chegou antes de a rodada começar.
- **Configuração:** `config/v2_25_pacote_pc_e5af.json`. É a do head com os mesmos ajustes do PC da E5ac2:
  - saída em `C:/motor_execucoes/ff3_pacote_v2_25_e5af`;
  - declaração `insumos_v2_25_largo_r27.csv`;
  - os dois espelhos.
- **Rodada:** `scripts/sob_trava_e5af.py`, sob a trava de `conferir`.
  - Esperou a FF3 r36, pegou a trava às 22:58 e terminou às 23:00 (horário do PC).
  - Copiou a saída da `_r34` e rodou `cadeia --so-registrar --desde e04_capitalizacao` (71 s), `conferir` (40 s) e `linhas` (18 s).
  - Logs em `logs/`.
  - O `conferir` contra a 2.24 dá o mesmo resumo da E5ac2: 57 tabelas iguais, 26 diferentes, 9 só no pacote.
- **Base de comparação:** `ff3_pacote_v2_25_e5ac2`, o head final do PR 134. Ele só difere desta rodada pela chave nova, por isso não precisei rodar as duas.
  - As 64.715 linhas são as mesmas nas duas rodadas.
  - Nenhuma coluna antiga sumiu. As 8 novas são `tesouraria_sem_o_cancelado_*`, `tesouraria_queda_sem_ato_*`, `tesouraria_cancelamento_doc_*` e `tesouraria_antes_do_cancelamento_*`.
- **Scripts:** `e5af_comparar.py` (itens 1 a 4) e `e5af_emissao.py` (item 5), ambos por `rodar.sh`, que passa por `python -m marketdata conferir --teto 4`. Cada um levou cerca de 1 s de leitura.

## 1. Linhas que mudam

O arquivo é `saidas/e5af_linhas_que_mudam.csv`, uma linha por linha×espécie. Ele traz:
- tesouraria e circulação antes e depois;
- as marcas e o documento;
- a data da prova, e se a prova é posterior;
- a queda das emitidas e a quantidade do CSV, na base de d;
- o caso.

**Totais:**
- 152 linhas×espécie, 146 linhas (chave), 43 companhias, todas da finalidade mensal.
- Caso `igual` (a queda a 0,5%): 136 linhas×espécie, 40 companhias.
- Caso `ato_maior_que_a_queda`: 16 linhas×espécie, 6 companhias. São exatamente as 16 pedidas: 004537 PN 2017 e 2026, 008133, 019917, 020915, 020931 e 022187.
- A circulação sobe de 1,1% a 9,4%, com mediana de 3,4%. O máximo é 019917 ON 2015-03, do caso maior; no caso igual, o máximo é 016101 ON 2015-02, com 8,6%.
- Mudam também `q_*`, `me_*`, `me_documental` e `me_reconstruida`.

**Prova posterior:** uma linha só, 020974 ON 2011-09. A prova é o FRE entregue em 31/05/2012, posterior à data de informação de 30/09/2011, e a linha leva a marca.

## 2. Contra a E5ad

- **Esperadas:** as 146 linhas×espécie não contraditas do universo da E5ad, mais as 6 da 021130 (ON, 2015-06 a 2015-11). Total: 152.
- **Faltam:** nenhuma (`saidas/e5af_faltam.csv` está vazio).
- **Sobram:** nenhuma (`saidas/e5af_sobram.csv` está vazio). Nenhuma linha fora das 146+6 muda ou leva a marca, nem no caso maior.
- **Qualquer coluna:** 146 linhas (chave) têm alguma coluna comum diferente entre as duas rodadas, e nenhuma está fora das 146+6. As colunas que mudam são circulação, tesouraria, q, me, a data e a marca de prova, e `movimento_sem_documento_razao` (2 linhas).

## 3. Conferências

Todas dão zero (`saidas/e5af_conferencias.csv` está vazio):

| conferência | linhas |
|---|---|
| muda sem `tesouraria_sem_o_cancelado` | 0 |
| leva a marca e não muda | 0 |
| vira NA (circulação, tesouraria ou estado) | 0 |
| tesouraria negativa | 0 |
| tirado da tesouraria ≠ queda (igual) ou quantidade do ato (maior), a 0,5% | 0 |
| caso igual: circulação nova ≠ emitidas do documento da tesouraria − tesouraria, a 0,5% | 0 |
| caso maior: a mesma conta + (ato − queda), a 0,5% | 0 |
| caso maior com o ato entregue depois da data de informação | 0 |

**Como medi:**
- As emitidas do documento da tesouraria vêm de `acoes_docs_emitidas`, levadas à base de d pelos eventos do `eventos_ledger`.
- Em 020974 (2011-09) e 022020 (2016-05 a 07), o pacote não tem as emitidas do documento da tesouraria. Nessas linhas a queda vem do delta da E5ad (coluna `fonte_queda`).

## 4. Linhas com tesouraria_queda_sem_ato

O arquivo é `saidas/e5af_queda_sem_ato.csv`. São 4 linhas×espécie, nada baixado. O cache `f_ipe` da E5ad não tem 020362 e 024848; os atos dessas duas vêm da busca no índice do IPE feita na E5ae (`casos_sem_arquivo.csv`), e a coluna `atos_no_indice` junta as duas fontes.

| companhia | espécie | tesouraria | mês | queda | % da circulação | ato no índice do IPE |
|---|---|---|---|---|---|---|
| 020362 | ON | 2026-09-30 | 2026-11 (mensal) | 2.000.000 | 1,47% | sim: 1587840 (RCA de 11/11/2026, não baixado) |
| 020710 | ON | 2018-12-31 | 2018-12 (dezembro_formacao) | 915.290 | 2,48% | nenhum (contradita na E5ad) |
| 022799 | ON | 2014-12-31 | 2014-12 (dezembro_formacao) | 131.520 | 1,17% | nenhum (contradita na E5ad) |
| 024848 | ON | 2026-09-30 | 2026-11 (mensal) | 6.306.587 | 2,18% | sim: 1584151 e 1584227 (não baixados) |

## 5. Caso "ato maior que a queda": emissão no meio

Em nenhum dos 7 grupos (16 linhas×espécie) o PC mostra cancelamento parcial. A queda que a E5ad mediu é o saldo entre cancelar e emitir ações antes da linha. O apoio a isso varia por grupo:
- **Fluxo do FRE que fecha a conta (12 linhas):** 004537 PN 2017, 008133, 019917, 020915 e 020931. Em todos, as emitidas caem exatamente o ato, exceto 020915, onde o mesmo ato emite as ações.
- **Só a série de emitidas (2 linhas):** 022187. As emitidas caem exatamente o ato e depois sobem, sem fluxo no FRE.
- **Nada (2 linhas):** 004537 PN 2026. Um passo só, e a diferença não tem documento.

A conferência do caso maior no item 3 é uma identidade, porque usa ato − queda como a emissão. O apoio independente é este item.

Fontes: `saidas/e5af_emissao_no_meio.csv` e `logs/log_emissao.txt`, este com os fluxos, as emitidas e as tesourarias por referência, e a movimentação e as reduções do FRE.

**008133 ON 2023-01 (ato 13.000.000, queda 11.836.007):**
- **Emissão:** o FRE 126261 registra um aumento de 1.163.694 em 23/11/2022. As emitidas passam de 990.063.299 a 991.226.993 já no documento de 02/12/2022.
- **Cancelamento:** as emitidas caem a 978.226.993 em 27/01/2023, exatamente −13.000.000.
- **A conta:** 13.000.000 − 1.163.694 = 11.836.306. A queda medida é 11.836.007; a diferença de 299 é o arredondamento do ITR de 30/09/2022, que informa em milhares (990.063.000).
- **Tesouraria:** é 20.842.000 em 30/09 e em 31/12/2022, e 7.636.000 em 31/03/2023. Com o ato, vai a 7.842.000.
  - Em 27/03/2023 as emitidas caem mais 15.000.000. Esse é outro cancelamento: com recompras no trimestre, ele fecha nos 7.636.000.
- **Conclusão:** cancelamento inteiro com emissão no meio.

**019917 ON 2015-03 e 04 (ato 12.684.458, quedas 10.985.579 e 10.322.903):**
- **Emissão antes do ato:** aumentos de 558.879 (10/12/2014) e de 1.140.000 (19/12/2014). As emitidas vão de 158.877.285 a 160.576.164.
- **Cancelamento:** em 06/03/2015 caem a 147.891.706, exatamente −12.684.458.
- **Conta de 2015-03:** 12.684.458 − 1.698.879 = 10.985.579, exato.
- **Conta de 2015-04:** mais um aumento de 662.676 em 02/04/2015 dá 12.684.458 − 2.361.555 = 10.322.903, exato.
- **Tesouraria:** era 12.936.958 e fica com 252.500 depois do ato. O ITR de 30/06/2015 mostra 0, então o restante saiu depois, por um caminho que os documentos do PC não dizem.
- **FRE:** a movimentação de 2014 não registra cancelamento, porque ele foi em 2015. A redução de 16/12/2014 é de capital em dinheiro (R$ 205 milhões), sem ações.
- **Conclusão:** cancelamento inteiro com emissão no meio.

**Os outros cinco grupos:**
- **004537 PN 2017-05 a 09** (ato 900.000, queda 823.544): as emitidas caem de 13.278.949 a 12.378.949 (−900.000) e sobem 76.456 no aumento de 28/04/2017 (FRE 65904). A conta 900.000 − 76.456 = 823.544 é exata. O mês 2017-04, antes do aumento, é do caso igual.
- **004537 PN 2026-05 e 06** (ato 343.317, queda 270.107): o ato cancela toda a tesouraria PN de 31/03/2026, que é 0 no ITR de 30/06/2026. As emitidas PN caem 270.107 num passo só em 28/05/2026.
  - Os 73.210 de diferença **não têm documento no PC**: nem fluxo no FRE, nem aumento ou total de PN na ata 1509830, que só ratifica aumentos de 2025, já nas emitidas de 31/03/2026.
  - A tesouraria zerada combina com o ato inteiro, mas não exclui um cancelamento parcial com saída do resto.
- **020915 ON 2014-02 a 04** (ato 6.000.000, queda 5.880.657): a mesma RCA de 27/01/2014 emite 119.121 ações por opções; os fluxos do FRE mostram 7.653 + 111.468 na mesma data. A conta 6.000.000 − 119.121 = 5.880.879 difere 222 da queda, pelo arredondamento do ITR.
- **020931 ON 2013-10** (ato 5.230.532, queda 2.601.154): as emitidas caem exatamente 5.230.532 em 23/09/2013, e por isso 2013-09 é do caso igual. Sobem 2.629.378 em 03/10/2013 (FRE 38081).
  - O ITR de 30/09/2013 mostra tesouraria 0, enquanto a regra deixa 3.815.700 (9.046.232 − 5.230.532).
  - A linha não usa esse ITR: já na E5ac2 a tesouraria da linha era a de 30/06/2013, então não confirmei se ele foi entregue depois da data de informação (31/10/2013). A diferença é saída da tesouraria por outro motivo, não um cancelamento maior.
- **022187 ON 2026-01 e 02** (ato 26.890.385, queda 23.850.910): as emitidas caem exatamente o ato em 26/12/2025 e sobem 3.039.475 em 19/01/2026, sem fluxo no FRE do PC. A conta 26.890.385 − 3.039.475 = 23.850.910 é exata.
  - A tesouraria do ITR de 31/12/2025 (59.533.057 = 85.997.942 − 26.890.385 + recompras de 425.500) confirma o cancelamento inteiro.

**O que isso diz da regra:** no caso maior, tirar a quantidade do ato, e não a queda, é o que os documentos mostram em 14 das 16 linhas; nas 2 de 004537 PN 2026, falta documento para a diferença. Isso se afasta do texto do cartão ("a quantidade cancelada é a queda das emitidas"), que só vale sem emissão no meio, e cabe ao Heitor confirmar.

## Comparação com o CSV do PR

O PR traz `versionado/insumos/ff3/cancelamentos_curados_2_25.csv`, com 61 linhas e a quantidade do ato. Comparei com o meu `parte_e5ae/saidas/cancelamentos_curados_proposta.csv`, que foi refeito depois desta revisão (`saidas/e5af_csv_e5ae_contra_pr.csv`):
- As 61 chaves são as mesmas, e todas as quantidades e documentos conferem.
- A única diferença é 020745: 6.364.180 no PR contra 6.364.181 no meu. A diferença de 1 ação vem de eu ter passado a usar o fator do `eventos_ledger` (1,0999058…) no lugar de 1,099906, e fica dentro da folga de 0,5%.

## Nada apagado, nada baixado

A cópia de trabalho `C:/motor_execucoes/ff3_pacote_v2_25_e5af` (362 MB) e o clone `C:/motor_execucoes/repo_e5af` ficam no PC.
