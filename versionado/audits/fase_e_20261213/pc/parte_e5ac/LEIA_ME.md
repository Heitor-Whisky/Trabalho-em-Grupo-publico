# E5ac: prova do PR 134 (TESOURARIA_DA_SERIE_DAS_EMITIDAS, só no e04)

**O que é:** a regra do PR 134 (cartão de 21/12/2026 23:48 UTC, "Corrigir, com a data da prova") rodada no PC e comparada com a `_r34`.

**Como rodei:**
- **Head da prova:** f0bd8150 (revisão A1, B1, B2). Rodei antes também o 2dd36279, que fica só para o item i.
- **Código:** a única diferença contra a `_r34` (79b5c482, via 0b86beb0) é esta regra.
- **Pastas:**
  - checkout em `C:/motor_execucoes/repo_e5ac`;
  - saídas em `C:/motor_execucoes/ff3_pacote_v2_25_e5ac2` (f0bd8150) e `C:/motor_execucoes/ff3_pacote_v2_25_e5ac` (2dd36279).
  - As duas partem de uma cópia da saída da `_r34` e rodam `cadeia --so-registrar --desde e04_capitalizacao`, depois `conferir` e `linhas`, sob a trava.
- **Configuração:**
  - Cópia local da `v2_25_pacote_pc_r34.json` com `TESOURARIA_DA_SERIE_DAS_EMITIDAS: true` (34 de 37 regras ligadas) e a saída trocada (`config/`).
  - O executor não recusou nada.
  - O checkout recebeu uma cópia sem mudança da declaração de insumos da `_r34` (`config/ff3/insumos_v2_25_largo_r27.csv`), que não está no git.
- **A regra está ligada:**
  - O log não imprime as chaves.
  - A prova está na configuração, nas 6 colunas novas de `capitalizacao_documental` e nas 149 marcas.
- **`conferir` e `linhas`:**
  - `conferir` sai com 1, como na `_r34` (mesmas contagens: 57 iguais, 26 diferentes, 9 só no pacote).
  - `linhas` dá 933.890 linhas diferentes contra 933.874 na `_r34`.
- **Motivo por linha:**
  - Rodei o e04 mais uma vez, sem gravar as tabelas da etapa, com a função da regra envolvida para registrar o motivo de marcar ou não (`scripts/e04_diag.py`).
  - Rodou sobre outra cópia, `C:/motor_execucoes/ff3_pacote_v2_25_e5ac2_diag`.
  - Reproduz as 149 marcas sem diferença.
- **Tempo:** cada rodada levou cerca de 2 minutos (cadeia 66–68 s, conferir 37 s, linhas 16 s).

Nada foi apagado. As três pastas novas em `C:/motor_execucoes` (`_e5ac`, `_e5ac2`, `_e5ac2_diag`) ficam até alguém autorizar a remoção.

## Resultado

**a) O que muda** (`saidas/a_linhas_marcadas_ou_que_mudam.csv`)
- **Volume:** 145 linhas (143 mensais e 2 de dezembro_formacao) em 43 companhias; 149 linhas×espécie marcadas (122 ON e 27 PN).
- **Colunas que mudam:** 34, todas em `saidas/a_colunas_que_mudam.csv`.
  - Mudam a circulação, a tesouraria e seu documento, referência e publicação, `q`, `me` da espécie, `me_documental`, `me_reconstruida` e os campos de prova.
  - **Nenhuma coluna da âncora muda** (`emitidas_*`, `doc_*`, `ref_*`, `versao_*`, `tipo_doc_*`), nem `n_mov_nao_comprovados_*`.
  - Também muda `movimento_sem_documento_razao`, em 5 linhas marcadas (`saidas/a_movimento_sem_documento_razao.csv`). A razão vai de 1,0001 a 1,0044, longe do limite de 20%, e nenhuma vira NA.
- **Outras tabelas que o e04 grava:** as 8 são iguais às da `_r34` (`saidas/outras_tabelas_do_e04.csv`). Não há pasta de variante: a saída principal desta configuração já é a contemporânea.
- **Erro da _r34 sobre a nova:**
  - em quantidade: mediana −2,1%, de −11,3% a +11,1%;
  - em valor (`me_documental`): mediana −2,1%, de −9,0% a +10,7%.

**b) Linhas sem marca:** nenhuma muda, em nenhuma coluna.
- Toda linha marcada muda a circulação.
- Em 2 linhas (027910 PN 2026-09 e 10) muda a circulação, mas o `me_documental` continua NA, por outra causa.

**c) NA e estado:**
- Nenhuma linha vira NA ou sai de NA.
- Os estados do próprio pacote (`estado_ON/PN`, `tesouraria_indeterminada_*`, `causa_sem_valor`) são iguais antes e depois, linha a linha, e batem com o NA da circulação e do `me_documental` nas duas rodadas.
- Os testes de estado inconsistente não acham nada, nem antes nem depois. Os testes: circulação ou tesouraria negativa, tesouraria acima das emitidas, marca sem data da prova ou sem documento defasado, marca com tesouraria para leitura, documento novo igual ao defasado, prova posterior incoerente com a data de informação.

**d e j) Contra a E5ab** (`saidas/d_j_cruzamento_e5ab.csv`, `j_por_companhia.csv`)
- **148 das 154** linhas×espécie da E5ab entram.
- **Ficam de fora as 6 da 021130 ON (2015-06 a 2015-11):** a posição seguinte, FRE 60830, está a 639 dias, acima do limite de 400.
  - Nenhuma das 154 fica de fora porque a `_r34` mudou a linha em relação à e5aa2, base da E5ab.
- **Entra 1 linha que não estava na E5ab:** 020613 ON dezembro_formacao 2014.
  - Tesouraria 0 no documento 46987; a seguinte (52430, 365 dias depois) mostra 635.400.
  - Diferença de +1,56% entre as emitidas da linha e as do documento da tesouraria.
  - Na E5ab, o Delta dessa linha saiu infinito e por isso a assinatura não foi testada.
    - A E5ab juntou a versão do 46987 que traz tesouraria de 635.400, contra 0 na linha. O fator saiu zero.
    - O passo 1 da E5ab tem 9 linhas×espécie com Delta infinito, em 2 companhias.
  - A diferença das emitidas é exatamente igual à tesouraria da seguinte, como na 006211 do item f. Vale a sua leitura.
- **Total:** 145 linhas, ou 144 da E5ab mais essa.

**e) Prova** (`saidas/e_prova_e_circulacao.csv`)
- **Data da prova:** nas 149, é a entrega da posição seguinte.
- **Prova posterior:** todas as 149 têm prova posterior à data de informação.
  - É o desenho da regra: a seguinte nunca está entregue na data da linha, senão ela seria a usada.
  - Na 011312, as linhas de 2021-11 a 2022-04 levam a prova de 05/05/2022 (DFP 114301). A ITR 107583 (11/08/2021), que já mostrava 644 mi, não entra, porque a linha usava a ITR 109727 (09/2021), posterior a ela.
- **Circulação:** a nova circulação bate com "emitidas do documento da tesouraria antiga − tesouraria antiga", na base de d. Nenhuma passa de 1% (máximo 0,37%).

**f) Emitidas do documento seguinte contra as da linha** (`saidas/f_emitidas_do_seguinte_diferentes.csv`)
- **Mesma referência (123 de 149): 5 diferem mais de 1%.**

  | linha | documento seguinte | emitidas da linha | emitidas do seguinte | diferença |
  |---|---|---|---|---|
  | 004170 ON 2026-03 | ITR 156449 | 4,439 bi | 4,263 bi | +4,1% |
  | 006211 ON 2026-08 a 10 | ITR 162293 | 280,3 mi | 277,3 mi | +1,08% |
  | 008133 ON 2023-02 | ITR 125674 | 978,2 mi | 963,2 mi | +1,56% |

  - Na 006211, a diferença (3,0 mi) é igual à tesouraria nova. A ITR que prova já não conta essas ações nas emitidas, o que sugere coincidência ou cancelamento. Vale a sua leitura.
- **Seguinte sem emitidas na mesma referência:** as outras 26 têm como seguinte um FRE de tesouraria (006173, 014761, 020613), sem emitidas naquela data. A comparação com outra data do documento não serve: fica listada, sem conclusão.

**g) Continuidade** (`saidas/g_continuidade.csv`)
- **Volume:** 52 janelas mensais em 42 companhias.
- **Não piora em 50:** o salto some ou diminui.
- **Pioram 2:**
  - 008133 ON 2023-02: 957,4 → 970,6 → 942,4 mi;
  - 022519 ON 2022-05 a 07: 73,5 → 73,9 … 73,9 → 71,9 mi.

**h) Casos pedidos:** em `saidas/h_casos_inteiros.csv`, com todas as colunas na `_r34`, na f0bd8150 e na 2dd36279.
- **011312 ON:** as 9 linhas passam de circulação de 6,4405 bi a 5,7965 bi (−10%).
  - Tesouraria nova: 644,02 mi (ITR 107583) em 2021-05 a 07 e 644,05 mi (DFP 114301) em 2021-11 a 2022-04.
  - Os meses do meio já usavam a 107583 e não mudam.
- **006173 PN 2014-08 a 2015-04:** tesouraria de 9,61 mi (0,87 mi depois do grupamento) passa a 0 (FRE 48174); circulação +12,8%.
- **006211 ON:** ver o item f.
- **022357 ON 2025-09 e 10:** tesouraria de 43,3 mi (151134) passa a 5,0 mi (ITR 153086); circulação de 460,9 a 499,2 mi.

**i) 2dd36279 contra f0bd8150:** nenhuma linha difere, em nenhuma coluna.
- O código do e04 muda entre os dois heads (`e04_capitalizacao.py`, 16 linhas, entre os 5 arquivos do diff), então o zero não vem de rodar o mesmo código duas vezes.
- A regra foi chamada com a âncora depois de d em 6.132 linhas×espécie.
- Em nenhuma delas a troca da quantidade crua da âncora pelas emitidas da linha (A1) muda o resultado neste pacote.

**k) dezembro_formacao marcadas:** `saidas/k_dezembro_formacao.csv`.
- 014761 ON 2016-12: tesouraria 2,89 mi → 0,32 mi.
- 020613 ON 2014-12: 0 → 635.400.

**l) Campos:**
- As 149 marcadas têm data da prova, prova posterior e documento defasado.
- Nas 64.570 linhas sem marca, o `me_documental` é igual ao da `_r34`.

## Motivos da regra, em todas as chamadas

Fonte: `saidas/diag_motivos_contagem.csv`. O detalhe das marcadas, das que quase passam e das 154 da E5ab está em `diag_motivos_selecionados.csv`.

| motivo | linhas×espécie |
|---|---|
| Delta até 1% | 38.306 |
| emitidas e tesouraria do mesmo documento | 26.829 |
| sem emitidas na linha | 26.324 |
| a seguinte não confirma (fora de 0,9–1,1) | 2.889 |
| seguinte a mais de 400 dias | 1.404 |
| sem emitidas próprias no estado do corte | 711 |
| marcada | 149 |
| sem posição seguinte | 131 |
| evento indeterminado | 35 |
| conversão no intervalo | 5 |

## Arquivos

- `scripts/`:
  - `sob_trava_e5ac.py`, `sob_trava_e5ac2.py`: as rodadas;
  - `sob_trava_diag.py`, `e04_diag.py`: o motivo por linha;
  - `e5ac_comparar.py`: os itens a a l;
  - `e5ac_outras.py`, `e5ac_movimento.py`: revisão (outras tabelas, colunas, estados);
  - `e5ac_explorar.py`, `e5ac_colunas.py`, `rodar.sh`: consultas pelo `conferir`.
- `config/`: as três configurações locais (com os caminhos do PC, como as das partes anteriores).
- `logs/`: logs das rodadas, do e04 e das consultas.
