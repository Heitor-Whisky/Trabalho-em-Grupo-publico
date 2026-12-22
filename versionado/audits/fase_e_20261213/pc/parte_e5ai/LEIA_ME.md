# E5ai: prova do PR 138 (head 3a74dfb5) contra a _r39

## Como rodou

- **Código:** clone novo em `C:/motor_execucoes/repo_e5ai`, no head 3a74dfb5. O head anterior, a640bacb, não chegou a rodar: o processo ainda esperava a trava quando foi parado. O registro está em `logs/sob_trava_a640_parado.log`.
- **Config:** `scripts/v2_25_pacote_pc_e5ai.json` é a config da _r39, com duas mudanças: a saída e `EVENTO_DE_CLASSE_UMA_VEZ: true`.
- **Rodada:** `scripts/sob_trava_e5ai.py`, sob a trava, das 05:28 às 05:48 UTC de 22/12, depois de a r40 terminar.
  - Copiou a `_r39` para `C:/motor_execucoes/ff3_pacote_v2_25_e5ai`.
  - Rodou `cadeia --so-registrar --desde e02_documentos_acoes` (1.140 s, código 0), depois `conferir` e `linhas`.
- **Base de comparação:** a _r39 rodou no head 6598761f, que já contém o PR 136 (o merge f859aa24 é ancestral de 6598761f). Por isso as 152 linhas×espécie da E5af não aparecem; a causa "PR 136" tem 0 linhas.
- **`conferir` contra a 2.24:** dá o mesmo resultado da _r39, com 52 tabelas iguais, 31 diferentes, 9 só no pacote e `tudo_ok` falso (código 1 nas duas).
- **`linhas`:** dá 987.055 linhas diferentes da 2.24, contra 986.989 na _r39.
- **Camada:** a cadeia desde o e02 não refaz a camada. `camada_dados` da E5ai é byte a byte a da _r39 (sha256 de `acoes_diarias`, `eventos` e `mktcap_mensal` conferidos).
- **Comparações:** os scripts de comparação rodaram por `python -m marketdata conferir` (`scripts/rodar.sh`), um de cada vez.

## 1. Linhas que mudam (capitalizacao_documental, 64.715 linhas nas duas rodadas)

São 53 linhas×espécie, em `saidas/e5ai_linhas_que_mudam.csv` (com o documento seguinte ao lado).

| Causa | Linhas×espécie | Companhias |
|---|---|---|
| Evento repetido nas emitidas (`n_eventos_repetidos_PN > 0`) | 23 PN | 021636 ×20, 012696, 014320, 021490 |
| Descarte da 021636 | 3 ON + 3 PN | 12/2020 (dezembro_formacao), 03 e 04/2021 |
| Descarte da 016101 | 1 ON | 05/2025 |
| PR 136 | 0 | — |
| Acumulado da espécie (A2), documento do e02 | 5 PN | 011398 ×4, 011592 ×1 |
| Evento repetido na tesouraria (o contador só cobre as emitidas) | 18 PN | 012653 ×2, 013986 ×9, 014320 ×7 |

A comparação marcou as 18 últimas como "sem causa conhecida". Lidas uma a uma, a causa é a mesma do PR 138: o ato repetido também multiplicava a tesouraria de PN.
- As emitidas não mudam nessas linhas.
- `n_eventos_repetidos` só conta a projeção das emitidas, por isso a comparação não as reconheceu.

Detalhe da tesouraria (`saidas/e5ai_sem_causa_tesouraria*.csv`):

| Companhia | Atos | Antes | Depois | Conferência |
|---|---|---|---|---|
| 014320, 10/2010 a 04/2011 | PNA e PNB, ×2 | 48.120.712 | 24.060.356 | Depois = FRE 8657, ITR 10459 e DFP 14749 (24.060.356) |
| 013986, 08/2010 a 04/2011 | PNA e PNB de 03/05/2010, 1,25 no mesmo dia | 1.527.759 × 1,25² | 1.527.759 × 1,25 = 1.909.699 | Não há posição publicada entre o evento e 05/2011. A seguinte (4.154.685, FRE 9084) vem depois de recompras e não decide |
| 012653, 05 e 06/2024 | PN e UNT de 07/05/2024, 1,1 | 98.165.006 | 89.240.914 | Nenhum dos dois bate com o ITR seguinte (140000, 30/06/2024: 80.097.982) |

Na 012653 a tesouraria publicada não cresceu os 10%. A conta antiga (×1,21) fica mais longe que a nova (×1,1). Se a tesouraria deve ou não receber a bonificação é outra questão, que esta prova não decide.

## 2. Evento repetido (`saidas/e5ai_evento_repetido.csv`)

- São 23 linhas com `n_eventos_repetidos_PN > 0`: exatamente as 23 da E5ah, contadas como 22 pares (companhia, mês) mais 021636 12/2018 nas duas finalidades. Nenhuma fica fora; nenhuma das 23 fica sem a marca.
- **012696 2020-07:** 202.339.200 → 5.058.480. Bate com o FRE 95881 seguinte (5.058.480).
- **014320 2010-09:** 1.017.051.012 → 508.525.506. Bate com o FRE 3154 (508.525.506).
- **021636 2018-11 a 2020-05:** 873.950 → 8.739.500, ou seja, o grupamento de 10 para 1 entra uma vez.
  - O ITR seguinte (94407, 06/2020) tem 10.367.206.
  - A diferença, 1.627.706, é a conversão do CGI do Comunicado de 24/03/2020 (item 3 da E5ah), não erro.
- **021490 2016-04:** 185.625.226 (163.658.204 × 1,065²) → 174.295.987 (× 1,065). A bonificação entra uma vez, e é o certo:
  - o FRE 55452 (02/05/2016) e o FRE 56778 trazem 174.295.987 PN;
  - o FRE 57102, no 17.1 de 20/04/2016 (tipos 2 e 3), também traz 174.295.987.
  - O 196.652.815 do FRE 57102 (31/05/2016) é esse número mais a subscrição de 19/05/2016 (22.356.828 PN). O "seguinte" da tabela é esse FRE, por isso a razão 0,886.

## 3. 021636 (`saidas/e5ai_021636_ON.csv`, `_PN.csv`)

- **Documento que passa a valer:** em 12/2020 (dezembro_formacao), 03/2021 e 04/2021 vale a DFP 102453, com data de referência 31/12/2020: 31.352.518 ON e 10.367.206 PN.
  - Antes valiam o FRE 100847 ou o 102792, com 207.000.636 ON e 68.448.034 PN.
  - A DFP 102453 estava descartada por inconsistência na _r39 e deixou de estar.
- **Marca e data da prova:**
  - Em 03 e 04/2021, `evidencia_exclusao = documental_posterior` e `anchor_afetada_por_exclusao = true`. A prova é o ITR 104329, disponível desde 14/05/2021, depois desses meses.
  - Em 12/2020 (dezembro_formacao) não há marca: com o FRE fora, a DFP é a escolha natural da data.
- **Outro documento errado em 04/2021:** nenhum.
- **Meses seguintes:** 05 e 06/2021 não mudam (FRE 105375).

## 4. 016101: a expectativa não se cumpre

- **O que se esperava:** 05/2025 usar 134.576.000 (ITR 147900).
- **O que acontece:** 05/2025 passa a usar o **FRE 147220** (data de referência e entrega 09/05/2025), com os **mesmos 115.936.297 ON** do 148981 descartado.
  - Só mudam o documento e a tesouraria (32.913 → 33.000); as emitidas são iguais.
  - O motor prefere a data de referência mais recente (09/05) à do ITR (31/03).
- **A causa:** os FREs 143947, 144144, 146498 e 147220 repetem o 17.1 de 19/09/2024. O ITR 147900 (31/03/2025, entregue em 15/05/2025) já mostra 134.576 mil.
  - O 147220 está desatualizado pelo mesmo motivo do 148981, e só o 148981 foi descartado.
  - O 146498 (24/04/2025, mês 04/2025) é anterior à entrega do ITR.
- **06 e 07/2025:** não mudam, como pedido (FRE 149426 e FRE 149978, 6.728.781).
- Documentos de 12/2024 a 08/2025 nas duas rodadas: `saidas/e5ai_016101_documentos.csv`.

## 5. Conferências (`saidas/e5ai_conferencias.csv`)

- Linha nova NA, ON ou PN: 0.
- Tesouraria negativa: 0.
- ON que muda por evento repetido: 0. Linhas com `n_eventos_repetidos_ON > 0`: 0.
- A ON só muda nas linhas dos descartes (021636 ×3, 016101 ×1).

## A. Registros que saem do acumulado da espécie (`saidas/A_registros_fora_do_acumulado.csv`)

São 3, exatamente os esperados:

| Companhia | Sai | Fica |
|---|---|---|
| 011398 | PNB 20/01/2015, 0,01 (curado) | PNA 19/01/2015 |
| 011592 | PNA 25/04/2022, 1,1 | PNB 22/04/2022 |
| 021490 | PN 29/04/2016, 1,065 (FRE) | UNT 22/04/2016, 1,065 (curado) |

Na 021490 o acumulado da espécie passa a mudar em 22/04, e não em 29/04.

**e02** (`saidas/A_documentos_e02_que_mudam.csv`): nenhum documento dessas três muda de escala, de emitidas ou de descarte.
- **`q_normalizada`** (a quantidade na base comum) muda por fator constante:
  - 011398: 81 documentos;
  - 011592: 123 documentos, fator 1,1;
  - 021490: 23 documentos, fator 1,065.
- **Base dos documentos:**
  - no ITR 115297 da 011592 (31/03/2022), `ln_base_pos` vai de −0,1906 (1/1,21) para −0,0953 (1/1,1);
  - nos FREs 55452 e 56778 da 021490, `data_ref_efetiva` deixa de ser 22/04/2016 e volta à própria data.
- As outras mudanças do e02 são dos descartes: 016101 ×3 e 021636 ×10, entre eles a DFP 102453, que volta a valer.

**e04:**
- **011398:** muda em 2014-12 (dezembro_formacao) e em 2015-05 a 07. O documento passa de 37227 para o FRE 46394, e as emitidas vão de 15.088.000 para 15.088.279, que é o FRE 46394 exato.
- **011592:** muda em 2022-04, de 67.805.296 para 67.567.391, que é o FRE 114070.
- **021490:** só a linha do item 2.

## B. Documento entre as duas datas ex

Nenhum, nos três pares, contando as datas inclusive.

## C. Evento só de UNT

- Há 6 eventos de UNT. Cinco têm par em ON ou PN (até 10 dias, razão a 1%).
- O sexto, 080152 de 18/03/2020 (grupamento de 1 para 30, curado), não tem par.
- Nenhuma linha tem essa data no intervalo de projeção da PN. A linha de 03/2020 já usa o FRE 92013 (30/03/2020).
- Arquivos: `saidas/C_*.csv` e `logs/log_e5ai_080152_1.txt`.

## D. Camada v2_06 (`marketdata/ff3/camada/v2_06_acoes.py`, não mexida)

Na camada, `eventos_especie` exclui a UNT e só junta as classes de PN quando a razão é idêntica no mesmo dia.
- Em toda a camada só há dois pares de classes de PN com razão igual a 1% mas não idêntica, no mesmo dia ou a até 10 dias. Os dois são da **011592**: 21/12/2018 e 25/04/2022, PNA e PNB no mesmo dia.
- Arquivos: `saidas/D_*.csv` e `logs/log_e5ai_pares_3.txt`.

**011592, 21/12/2018: o evento entra duas vezes.**
- A PN da camada vai de 55.700.000 para 66.288.000, isto é, × 1,0909². Com uma vez daria 60.764.000.
- A DFP 81222 (31/12/2018) dá 60.764.000, mas a camada não tem âncora ITR/DFP nessa janela.
- O erro fica de 21/12/2018 a 20/05/2019. Em 21/05/2019 a âncora do FRE 83931 (55.700.137, `dif_log` −0,174) reinicia a série com o tratamento `mudanca_de_capital_nao_datada`.
- O e04 não erra aqui (60.764.000 em 12/2018).

**011592, 25/04/2022: o evento entra duas vezes.**
- A PN da camada vai de 61.425.000 para 74.324.000 (× 1,21). Os documentos dão 67.567.391: FRE 114070 de 29/04/2022, FRE 115522, ITR 119531 e ITR 121725.
- As âncoras de 18/05 e 30/06/2022 têm `dif_log` −0,0953 (= ln 1/1,1). Foram tratadas como `defasagem_de_base_ignorada` e **não corrigem**.
- O erro fica de 25/04/2022 a 29/09/2022 (cerca de 10%). Só em 30/09/2022, com o tratamento `mudanca_de_capital_nao_datada`, a série volta a 67.567.391.
- O e04 da E5ai dá 67.567.391 em 04/2022.

**011398, 19 e 20/01/2015: o evento não entra nenhuma vez.**
- O grupamento de 100 para 1 é curado e não está em `camada_dados/dados/eventos.parquet`.
- A PN da camada fica em 1.508.800.000 até pelo menos 07/08/2015. Os documentos dão 15.088.279 (FRE 46394, 05/05/2015).
- O `mktcap_total` da camada salta de 0,17 bi (12/2014) para 15,6 bi (01/2015).
- O e04 aplica o grupamento uma vez (15.088.000 a partir de 01/2015).

**021490:** a camada exclui a UNT e só tem PN e ON em 29/04/2016, então não há repetição.

## E. 021490: FRE 57102 (`saidas/fre_021490.csv`, sha256 do XML conferido contra `trechos.csv`)

- **20.992.327 PN no 17.2:** não aparece. O 17.2 tem três linhas:
  - 22/04/2013: 80.000.000 PN;
  - 24/05/2013: 8.781.200 PN;
  - 19/05/2016, AGE: 63.009.025 ON e 22.356.828 PN.
- **De onde vem o 20.992.327:** é 22.356.828 / 1,065 (20.992.327,2), a mesma subscrição de 19/05/2016 escrita na base anterior à bonificação. Não é uma subscrição de março.
- **Bonificações no 17.3:** uma. O 17.3 tem dois registros:
  - 28/03/2013, tipo 1 (desdobramento: PN 24.959.000 → 74.877.000, × 3);
  - 20/04/2016, tipo 3 (bonificação: PN 163.658.204 → 174.295.987, × 1,065).
- O FRE 54117 (16/03/2016) não tem nada de 2016 no 17.2 nem no 17.3.

## Scripts

- `sob_trava_e5ai.py`: a rodada.
- `e5ai_comparar.py`: itens 1 a 5.
- `e5ai_pares.py`: itens A a D.
- `e5ai_tesouraria.py` e `e5ai_tes_seguinte.py`: as 18 linhas da tesouraria.
- `e5ai_016101.py`: item 4.
- `e5ai_080152.py`: item C.
- `e5ai_fre_rad.py`: item E. Lê só o XML.
- `rodar.sh`: roda cada script por `conferir`.

Nada foi apagado nem baixado.
