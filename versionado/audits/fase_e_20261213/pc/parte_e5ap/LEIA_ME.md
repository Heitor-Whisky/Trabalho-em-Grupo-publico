# E5ap: prova do PR 141, head 385e4f75 (preço levado à base do mês na v2_08), contra a _e5ao e a _e5am

## Resumo

- Só `mktcap_serie_v2` muda, e só nas linhas em que a v2_08 leva o preço à base do mês.
  - Contra a _e5ao, mudam 61 linhas do e04 (59 mensais, 2 de formação), todas ajustadas pela regra.
  - `mktcap_serie_sem_curados` continua igual, exata, à da _e5ao.
- A v2_08 ajusta 59 linhas mensais de `referencia/mktcap_mensal`, em 30 companhias. Elas entram no e04 em 61 linhas (59 mensais e 2 de formação). Das 54 dessas com e04, 53 se aproximam e 1 se afasta (011070, 09/2015). A 1% do e04: 4 antes e 46 depois.
- **Como esperado**, 011215 (06 e 07/2016) e 021725 (01/2017) voltam a conferir: 0,99993 e 1,0032.
- **Alertas contra a _e5am:**
  - mensais: 1.445 → 924 (somem 532, entram 11);
  - formação: 131 → 85 (somem 47, entra 1).
- **Contra a _e5ao:** dos novos alertas de lá, somem os da 011215 e da 021725. Entra um, 011070 09/2015, e nele quem erra é o e04, não a série.

## Como rodou

- **Código:** worktree `C:/motor_execucoes/wt_e5ao` atualizada com `git checkout` para 385e4f75. Contra ef6d5309, o código muda só em `marketdata/ff3/camada/v2_08_serie_referencia.py` (função `preco_na_base_do_mes`); fora dele mudam documentação e testes.
- **Config:** `scripts/v2_25_pacote_pc_e5ap.json`, a da _e5ao com a saída `_e5ap`.
- **Execução:** `scripts/sob_trava_e5ap.py`.
  - Trava obtida às 10:55:31 UTC, com 9,51 GB livres.
  - Cópia da _e5ao, depois `cadeia --so-registrar --desde v2_08_serie_referencia`, que saiu com 0 em 91 s.
- **Tempo por etapa:**

| Etapa | Tempo |
|---|---|
| v2_08 | 8 s |
| e03 | 5 s |
| e05 | 2 s |
| e04 | 74 s |

- **Pasta temporária da v2_08:** 38,8 MB. A v2_08 registrou "linhas com o preço levado à base do mês: 59" (`logs/v2_08_serie_referencia.log`).
- **conferir:** saiu com 1, igual à _e5ao (51 iguais, 32 diferentes, 10 só no pacote).
- **linhas:** saiu com 0.
- **Espaço:** 9,09 GB livres no fim. A _e5ap ocupa 0,36 GB.
- **Comparação:** `scripts/e5ap_comparar.py` (log `log_e5ap_comparar_2.txt`) e `scripts/e5ap_casos.py` (`log_e5ap_casos_1.txt`), pelo `conferir` (`scripts/rodar.sh`). A rodada 1 do comparar não tinha a contagem dos que ficam a 1%.

## 1. Igualdade fora da série

- **Contra a _e5ao:**
  - 64.715 linhas e as mesmas colunas;
  - só `mktcap_serie_v2` difere, em 61 células;
  - `mktcap_serie_sem_curados` é igual, exata, em todas as linhas.
- **Contra a _e5am:**
  - só `mktcap_serie_v2` difere, em 3.496 células;
  - a `mktcap_serie_sem_curados` da _e5ap é igual à `mktcap_serie_v2` da _e5am.
- **Na `referencia/mktcap_mensal`:** a única coluna nova é `preco_ajustado_por_evento`. Nenhuma linha não ajustada muda de `mktcap_total`.

## 2. As linhas com `preco_ajustado_por_evento`

A lista completa está em `saidas/e5ap_linhas_ajustadas.csv`, com a razão série/me antes e depois, o efeito e a marca de piora acima de 1%.

- **As linhas:** 59 mensais em 30 companhias, que entram no e04 em 61 linhas (59 mensais e 2 de formação).
- **Efeito no e04:**
  - 53 se aproximam do e04;
  - 1 se afasta;
  - 7 não têm e04: 004650 de 2010-04, 006211 de 2010-04 e 05, 012696 de 2016-03 e 04, e 013986 de 2010-05 e 06.
- **A 1% do e04:** 46 depois, contra 4 antes. Das 8 que ficam fora de 1%, 7 se aproximam e 1 se afasta:

| Linha | Série/me antes → depois | Leitura |
|---|---|---|
| 008672, 12/2021 (mensal e formação) | 8,30 → 0,83 | o preço vem de JPSA3 |
| 021440, 2023-02 e 03 | 0,11 → 0,92 e 0,87 | |
| 021725, 2016-06 | 0,117 → 1,169 | |
| 024112, 2026-04 e 05 | 0,00001 → 1,013 e 1,52 | Azul, AZUL53 |
| 011070, 2015-09 | 1 → 0,308 | **a única que piora mais de 1%** |

- **Os casos esperados:**
  - 011215, 2016-06 e 07: de 0,09999 para 0,99993;
  - 021725, 2017-01: de 0,2508 para 1,0032.
- **011070, 09/2015 (a que piora).** Quem erra é o e04, não a série:
  - O desdobramento de 1 para 5 é de 29/09/2015.
  - SGAS4 não negociou entre 17/09 (R$ 50,50) e o fim do mês.
  - O e04 usa a PN já desdobrada (19.843.450, FRE 50696) com R$ 50,50, que é preço de antes do desdobramento: `me_PN` = 1.002.094.225.
  - A série divide esse preço por 5 e dá `mktcap_PN` = 200.418.845, que bate com 10/2015, quando o e04 já usa R$ 8,00 (158.747.600).
  - A regra v2.13 do e04 não pegou esta PN. Vale conferir no e04 por quê.
  - A série antiga tinha o mesmo erro do e04: a razão série/me era 1 na _e5am e na _e5ao. O "alerta novo" é a série passando a acertar.

## 3. Alertas (limite 2,0, como na E5ao)

| Alerta | _e5am | _e5ao | _e5ap | Somem e novos contra a _e5am | Somem e novos contra a _e5ao |
|---|---|---|---|---|---|
| serie_diverge (mensal) | 1.445 | 958 | 924 | 532 somem, 11 novos | 35 somem, 1 novo |
| capitalizacao_referencia (formação) | 131 | 87 | 85 | 47 somem, 1 novo | 2 somem, 0 novos |

As listas estão em `saidas/e5ap_alerta_*_contra_e5am.csv`.

**Os novos contra a _e5am, cada um:**

- **011070, 2015-09** (série/me 0,308): o erro é do e04 (preço de antes do desdobramento sobre a PN desdobrada; ver o item 2).
- **011312, 2024-11, 2024-12 e a formação de 12/2024** (0,205 e 0,206): o erro é da série.
  - O grupamento de 17/06/2024 é real.
  - A série não vê o aumento de capital que o FRE 143542 traz em 11/2024 (o e04 tem 328.544.466 ON).
  - Vem da E5ao; esta versão não o muda.
- **012319, 2013-06 a 08 e 2014-07 e 08** (2,00000003): sem mudança real.
  - A série já era o dobro do e04, e a razão passou do limite no oitavo algarismo.
  - Os meses com o dobro antecedem os documentos em que o e04 dobra a quantidade (FRE 31600 e a ata curada 440505).
- **016632, 2011-08 a 10** (2,436): o erro é da série.
  - A série dobra no desdobramento de 09/08/2011 também o aumento de 150 milhões que a camada põe em 08/08/2011.
  - O FRE 13081 (2 × 104.424.851 + 150.000.000) mostra o aumento depois do desdobramento.

## 4. Por que a série erra (âncoras de `referencia/conferencia_ancoras`)

**017450, de 08/2015 a 04/2017**

- **Quem registra:**
  - As chaves não mostram troca: `company_id` e `entidade_acoes` são BR_CVM_017450 em todas as linhas.
  - O CNPJ é 02.387.241/0001-60 (RUMO S.A., a antiga ALL).
  - O ticker é RUMO3 de 01/04/2015 a 10/03/2017 e RAIL3 depois.
  - Em `continuidade`, ALLL3 → RUMO3 em 01/04/2015 tem "razão estimada pelo preço" de 2,92 (3,97 → 1,36) e não tem razão documentada.
- **De onde vem a quantidade da série** (`fre_capital` da camada, `logs/log_e5ap_casos2_2.txt`):
  - O FRE 2014 (ID 47598, entregue em 19/05/2015) e o FRE 2013 (ID 37848) trazem 687.664.312 ON, com data de aprovação de 28/12/2011.
  - O FRE 2015 (ID 56770, entregue em 20/05/2016) traz 681.995.165, com a mesma data de 2011.
  - Ou seja, os FRE de 2014 e 2015 repetem o capital da ALL de antes da incorporação da Rumo Logística (04/2015).
  - O e04 usa a quantidade curada (FRE 47955, referência 01/04/2015): 2.990.158.984 ON.
- **Resposta à hipótese (d): os dados confirmam a hipótese.** Em 12/2015, a série usa 68.345.316,5 ações (as 683 milhões da ALL, agrupadas por 10 em 03/08/2015) com o preço de RUMO3 (6,24), contra 299.015.898 no e04. Não há troca de `company_id`. A quantidade é a da ALL de antes da incorporação, e o preço é o do ticker de depois dela. Por isso a série fica em 0,2286 do e04 de 07/2015 a 02/2016 (683.453.165 / 2.990.158.984).
- **Âncoras da ON:**

| Data | Fonte | Âncora | Projetada | dif_log | Tratamento |
|---|---|---|---|---|---|
| 19/05/2015 | FRE | 687.664.312 | 689.122.312 | −0,0021 | confere |
| 17/05/2017 | FRE | 1.339.015.898 | 2.002.955.068,2 | −0,4027 | mudanca_de_capital_nao_datada |
| 09/05/2018 | FRE | 1.559.015.898 | 1.559.015.898 | 0 | confere |

  A âncora de 05/2015 "confere" porque é o mesmo FRE desatualizado que deu a quantidade.
- **O salto de 03/2016 (não fechei a conta):**
  - A série vai a 2.002.388.153,5 em 03/2016, e o e04 vai a 1.339.015.898 em 04/2016 (IPE 509647).
  - O FRE 2016 (ID 65812, entregue em 17/05/2017) traz o histórico do capital: 2.616.038.002 ações em 15/03/2016, 3.694.629.941 em 08/11/2016 e 1.339.015.898 em 19/12/2016.
  - A série parece somar o aumento de 15/03/2016, contado numa base de antes do grupamento, à base já agrupada.
  - A série fica 1,4954 vezes o e04 até 04/2017 e volta a bater em 05/2017 (0,9996), depois do FRE de 17/05/2017.

**012572, 11 e 12/2023**

- **Âncoras da ON** (a PN segue igual, com 84.634.000):

| Data | Fonte | Âncora | Projetada | dif_log | Tratamento |
|---|---|---|---|---|---|
| 31/03/2023 | ITR/DFP_milhares | 12.704.000 | 12.704.500 | −0,00004 | confere |
| 30/06/2023 | ITR/DFP_milhares | 42.655.000 | 12.704.500 | 1,2112 | mudanca_de_capital_nao_datada |
| 30/09/2023 | ITR/DFP_milhares | 42.655.000 | 21.327.500 | 0,6931 | defasagem_de_base_ignorada |
| 31/12/2023 | ITR/DFP_milhares | 42.655.000 | 21.327.500 | 0,6931 | mudanca_de_capital_nao_datada |
| 31/03/2024 | ITR/DFP_milhares | 42.655.000 | 42.655.000 | 0 | confere |

- **Resposta à hipótese (e): sim.**
  - Os ITR de 06, 09 e 12/2023 trazem 42.655.000 ON. O FRE 128669 (29/06/2023) tem 85.311.011 antes do grupamento, e o FRE 129072 (19/07/2023) tem 42.655.505 depois. Então os ITR já trazem a quantidade agrupada, inclusive o de 30/06, que é anterior à data ex.
  - A série toma 42.655.000 na âncora de 06/2023 e aplica de novo o grupamento de 10/07/2023 (×0,5), ficando com 21.327.500.
  - As âncoras de 09 e 12/2023 desmentem com dif_log = ln 2, mas são ignoradas (defasagem de base e mudança não datada).
  - A série fica na metade até 01/2024. Em 11 e 12/2023, série/me = 0,5 exato, com o e04 no ITR 131916 (42.655.000 ON e 84.634.000 PN).
  - Nos meses 07 a 10/2023, a razão de 0,72 a 0,77 também vem do e04: ele usa a PN do FRE 129072 (37.733.203), enquanto o ITR traz 84.634.000.
  - Em `eventos_desmentidos`, os dois eventos (ON e PN) de 10/07/2023 estão com `suspeito` verdadeiro e `na_camada` falso.

**012319, 02 e 03/2019**

- **Âncoras da ON:**

| Data | Fonte | Âncora | Projetada | dif_log | Tratamento |
|---|---|---|---|---|---|
| 22/09/2017 | FRE | 1.356.559 | 185.830,04 | 1,99 | mudanca_de_capital_nao_datada |
| 31/03/2020 | ITR/DFP | 1.673.066 | 1.674.573,9 | −0,0009 | confere |

  Não há âncora entre essas duas datas.
- **O mecanismo:**
  - O `fre_aumento` da camada traz um aumento deliberado em assembleia em 21/02/2019 e emitido em 25/02/2019: +1.627.848 ON e +3.255.660 PN, no FRE de referência 29/04/2019 (ID 90543).
  - A série põe o aumento em 02/2019, na data de emissão: 1.674.573,9 ON.
  - O e04 segue no FRE 76261 (05/07/2018) com 45.218,6 ON até 03/2019 e só sobe em 04/2019 (1.673.066,6).
  - Daí série/me = 37,03 em 02 e 03/2019.
- **Leitura:** a quantidade da série é a economicamente certa, e o ITR de 31/03/2020 confere. Mas ela usa em 02/2019 um aumento que só aparece no FRE de referência 29/04/2019, e o próprio e04 só o aplica em 04/2019. O erro da série nesses dois meses é de data de informação (look-ahead), não de quantidade.
- **Outro ponto:** de 09/2018 a 01/2019 a série fica 1,0333 vezes o e04. O `fre_aumento` traz em 21/09/2018 (ID 322120, preço 0) 45.218 ON e 90.435 PN, que são o capital depois do grupamento, registrado como se fosse aumento. A série soma esse valor: (1.356.559 + 45.218) / 30 = 46.725,9, contra 1.356.559 / 30 = 45.218,6 no e04. A mesma sobra explica o −0,0009 das âncoras de 2020: 46.725,9 + 1.627.848 = 1.674.573,9, contra 1.673.066 no ITR (contas em `log_e5ap_casos2_2.txt`).

## Arquivos

- `scripts/`:
  - `sob_trava_e5ap.py` e `v2_25_pacote_pc_e5ap.json`: a rodada e a config;
  - `e5ap_comparar.py`: os itens 1 a 4;
  - `e5ap_casos.py`: âncoras da 012319, `fre_aumento` e 011070;
  - `e5ap_casos2.py`: cadastro, continuidade e `fre_capital` da 017450, e a conta da 012319;
  - `rodar.sh`.
- `saidas/`:
  - `e5ap_linhas_ajustadas.csv`;
  - `e5ap_alerta_{mensal,formacao}_{somem,novos}_contra_e5am.csv`.
- `logs/`:
  - os da rodada (`sob_trava.log`, `tempos.json`, `e5ap_cadeia.log`, `e5ap_linhas.log`, `e5ap_conferir_fim.txt`, `v2_08_serie_referencia.log`);
  - os da comparação.
