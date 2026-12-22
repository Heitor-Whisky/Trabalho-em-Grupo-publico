# E5ao: prova do PR 141 (head ef6d5309, `SERIE_DE_REFERENCIA_PELO_RAZAO`) contra a _e5am

## Resumo

- Fora de `mktcap_serie_v2`, nada muda na `capitalizacao_documental`.
  - A coluna nova `mktcap_serie_sem_curados` é igual, exata, à `mktcap_serie_v2` da _e5am.
  - `camada_dados/dados` é igual byte a byte, nos 29 arquivos.
  - As outras tabelas do e02 ao e04 têm o mesmo conteúdo. A única entrada nova é `dados/eventos_especie.parquet`.
- Dos 40 eventos curados em que a série errava pelo fator inteiro (E5aj), 36 ficam a 1% do e04 no mês do evento, e 34 ficam a 1% nos 4 meses medidos.
- O alerta `serie_diverge` cai de 1.445 para 958 linhas mensais: somem 500 e entram 13. Nas linhas de formação, o alerta cai de 131 para 87: somem 45 e entra 1.
- Dos 14 alertas novos, 9 vêm de erro da série (011215, 011312, 016632 e 021725) e 5 (012319) já estavam na fronteira do limite, sem mudança real (detalhes em d).
- As maiores pioras não aparecem como alerta novo, porque essas linhas já alertavam antes: 017450 (16 linhas, até 1,90 em |ln|), 012319 em 2019-02 e 03 (3,61) e 012572 (até 0,69). Ver c.

## Como rodou

- **Código:** worktree `C:/motor_execucoes/wt_e5ao` do clone único (`repo_e5ak`), em ef6d5309.
- **Config:** `scripts/v2_25_pacote_pc_e5ao.json`, a da _e5am com a saída `_e5ao` e `SERIE_DE_REFERENCIA_PELO_RAZAO` verdadeira. Contra a `v2_25_pacote.json` do PR, mudam só a saída, os insumos largos (r27) e os espelhos.
- **Python:** o da _e5am e da _r44 (anaconda base, polars 1.44.2).
- **Execução:** `scripts/sob_trava_e5ao.py`.
  - Peguei a trava às 09:51 UTC; não havia trava nem processo python antes.
  - Copiei a _e5am em 23 s.
  - `cadeia --so-registrar --desde e02_documentos_acoes` saiu com 0 em 2.656 s.
- **Tempo por etapa:**

| Etapa | Tempo |
|---|---|
| e02 | 2.534 s |
| **v2_08_serie_referencia** | **9 s** |
| e03 | 5 s |
| e05 | 2 s |
| e04 | 100 s |

- **Pasta temporária da v2_08:** 38,8 MB, apagada no fim (`logs/v2_08_serie_referencia.log`).
- **conferir:** saiu com 1, como na _e5am. Deu 51 tabelas iguais, 32 diferentes e 10 só no pacote (eram 9).
- **linhas:** 912.010, eram 910.026 na _e5am. Só a `capitalizacao_documental` muda: `so_no_pacote` e `so_na_referencia` passam de 49.574 para 50.566 cada, porque mais linhas da série diferem da 2.24.
- **Espaço livre:** 11,80 GB antes. O log da rodada diz 4,35 GB depois, mas a _e5ao ocupa só 0,35 GB.
  - A queda veio de `AppData/Roaming/Claude/vm_bundles/claudevm.bundle/rootfs.vhdx` (6,71 GB, gravado às 10:22 UTC).
  - Às 10:45 UTC havia 9,8 GB livres.
- **Comparação:** `scripts/e5ao_comparar.py`, depois `e5ao_extra.py` e `e5ao_alertas.py`, todos pelo `conferir` (`scripts/rodar.sh`; logs em `logs/`).

## a) Igualdade fora da série

| Arquivos | Quantos |
|---|---|
| Iguais byte a byte | 123 |
| Mesmo conteúdo com bytes diferentes | 12 |
| Diferentes | 8 |
| Só na _e5ao | 7 |

Lista completa em `saidas/e5ao_arquivos.csv`.

- **Só na _e5ao:** `dados/eventos_especie.parquet` e os 6 arquivos de `camada_dados/referencia/`.
- **Diferentes:**
  - `dados/capitalizacao_documental.parquet`;
  - `conferencia/linhas/dados__capitalizacao_documental.parquet`;
  - os manifestos (`manifest.json` e `camada_dados/manifest.json`);
  - os resumos (`conferencia/resumo.json`, `conferencia/tabelas.csv`, `conferencia/linhas.csv` e `insumos/resumo.json`).
- **Mesmo conteúdo (bytes diferentes):** `acoes_docs_arquivados`, `_classes`, `_fluxos`, `_tesouraria_fre_classe` e `_tesouraria_fre_para_leitura`, `cadeia_entradas_curados`, `_empresas_com_pn` e `_tesouraria_fre`, `ipe_divulgacoes_capital`, e três de `conferencia/linhas/`.
- **`camada_dados/dados`:** os 29 arquivos são iguais byte a byte.
- **`capitalizacao_documental`:** 64.715 linhas nas duas rodadas. Só a coluna `mktcap_serie_v2` muda (3.449 células). A coluna nova `mktcap_serie_sem_curados` é igual, exata, à `mktcap_serie_v2` da _e5am em todas as linhas.

## b) Os 102 eventos curados da E5aj

**Regra:** é a mesma do `e5aj_b2_resumo.py`, aplicada na mesma ordem, a série sobre o `me_documental` no mês do evento:
- a menos de 1% de 1: igual;
- a 2% de 1/razão: fator inteiro;
- sem mês: sem mês;
- o resto: outro.

A E5aj mediu o pacote da E5ai. Aplicada à _e5am, a regra reproduz a razão do mês 0 da E5aj, com 3 exceções (`logs/log_e5ao_revisao_1.txt`): a 006173 ON (07/07/2011) já é "igual" na _e5am (0,9975, contra 0,9225 na E5ai), e a 010472 ON e PN ficam em 34,62 em vez de 35,00 (continuam fator inteiro). As colunas abaixo partem da categoria da E5aj. Tabelas em `saidas/e5ao_curados_categorias.csv`; meses em `saidas/e5ao_curados_meses.csv`.

| Categoria na E5aj | Eventos | Na _e5ao, no mês do evento | Os 4 meses a 1% (_e5am → _e5ao) |
|---|---|---|---|
| fator inteiro | 40 | **36 igual**, 2 fator inteiro, 2 outro | 0 → **34** |
| igual a 1% | 27 | 24 igual, 3 outro | 22 → 21 |
| outro | 26 | 7 igual, 19 outro | 1 → 7 |
| sem mês | 9 | 9 sem mês | (sem linha) |

- **Fator inteiro que não fica a 1%:**
  - 000094, ON e PN, em 30/05/2011 (bonificação de 1,037): a razão vai de 0,9456 a 0,9806;
  - 010472, ON e PN, em 23/12/2021 (grupamento de 1/35): a razão vai de 34,62 a 0,98907, ou seja, a 1,1% do e04.
- **Igual que passa a outro:**
  - 000094 PN em 23/08/2016: de 1,0049 a 1,0539;
  - 021725 ON em 23/01/2017: de 1,0032 a 0,2508. É um dos alertas novos (abaixo);
  - 026077 ON em 22/07/2024: de 1,00003 a 1,0147.
- **Outro que passa a igual:**
  - 000094 ON de 2013;
  - 006173;
  - 007811 de 2018;
  - 008192;
  - 019100 de 2019;
  - 020702 de 2019;
  - 021180.
- **Os três casos pedidos:**
  - **011398**, PNA em 19/01/2015 e PNB em 20/01/2015, grupamento de 1/100: a série sobre o e04 de 01 a 04/2015 vai de 100 para 1 nos quatro meses.
  - **020702**, ON em 02/05/2016, 1/100: vai de 98,21 para 0,99998 nos quatro meses. Em 15/04/2019, 1/10: o mês do evento vai de 7,24 para 0,99808, e os três meses seguintes vão de 1 para 0,99808.
  - **016632**, ON em 09/06/2016, 1/61: vai de 61 para 1 nos quatro meses.

## c) Mudanças em `mktcap_serie_v2`

- **Linhas que mudam:** 3.449, sendo 3.189 mensais e 260 de formação, em 58 companhias. Nenhuma passa de valor para nula, nem de nula para valor.
- **Distribuição de |ln(nova/antiga)|:**

| Faixa | Linhas |
|---|---|
| até 1e-9 | 748 |
| 1e-9 a 0,001 | 1.630 |
| 0,001 a 0,01 | 274 |
| 0,01 a 0,05 | 76 |
| 0,05 a 0,10 | 13 |
| 0,10 a ln 1,5 | 91 |
| ln 1,5 a ln 2 | 38 |
| ln 2 a ln 10 | 284 |
| ln 10 a ln 100 | 289 |
| acima de ln 100 | 6 |

- **Contra o `me_documental`:** 3.404 linhas têm as duas séries e o `me_documental` positivos.
  - 1.274 ficam mais perto do `me_documental`.
  - 1.387 ficam mais longe.
  - 743 ficam iguais em |ln|.
- **Quanto pioram:**
  - Das 1.387 que se afastam, 1.233 se afastam até 0,001 em |ln| e 83 entre 0,001 e ln 1,01.
  - **71 pioram mais de 1%**, em 16 companhias, sendo 64 mensais.
  - Lista em `saidas/e5ao_serie_piora_acima_1pct.csv`; todas as 1.387 em `saidas/e5ao_serie_piora.csv`.
  - A causa é o último evento do razão sem igual na camada (10 dias, razão a 1%) com data ex até o fim do mês. Há 143 eventos assim, em 65 companhias (`saidas/e5ao_eventos_so_do_razao.csv`).

**As 71 por evento:**

| Companhia | Evento do razão | Linhas | Meses | Maior \|ln(nova/me)\| |
|---|---|---|---|---|
| 000094 | PN 23/08/2016 × 1,0487 | 1 | 2016-08 | 0,052 |
| 002453 | PN 27/12/2013 × 1,3077 | 6 | 2013-12 a 2014-04 | 0,109 |
| 007811 | (nenhum antes) | 2 | 2015-05 a 06 | 0,278 |
| 011215 | PN 06/06/2016 × 0,1 | 2 | 2016-06 a 07 | 2,303 |
| 011231 | PN 06/05/2010 × 1,035 | 10 | 2010-06 a 2011-03 | 0,022 |
| 011312 | PN 17/06/2024 × 0,1 | 3 | 2024-11 a 12 | 1,583 |
| 011592 | ON 19/06/2019 × 1,1667 | 8 | 2019-06 a 12 | 0,084 |
| 012319 | (nenhum antes) | 1 | 2012-09 | 0,405 |
| 012319 | PN 24/09/2018 × 1/30 | 2 | 2019-02 a 03 | 3,612 |
| 012572 | PN 25/10/2017 × 0,4 | 1 | 2019-04 | 0,467 |
| 012572 | PN 10/07/2023 × 0,5 | 3 | 2023-11 a 12 | 0,693 |
| 016632 | ON 09/08/2011 × 2 | 3 | 2011-08 a 10 | 0,891 |
| 017450 | ON 03/08/2015 × 0,1 | 16 | 2015-08 a 2017-04 | 1,902 |
| 019100 | PN 18/01/2010 × 4 | 6 | 2010-08 a 12 | 0,043 |
| 020702 | (nenhum antes) | 3 | 2015-07 a 09 | 0,011 |
| 021725 | ON 23/01/2017 × 0,25 | 1 | 2017-01 | 1,383 |
| 025160 | ON 31/05/2024 × 0,05 | 1 | 2024-06 | 0,028 |
| 026077 | ON 22/07/2024 × 1/7 | 2 | 2024-07 a 08 | 0,015 |

"(nenhum antes)" quer dizer que não há evento do razão sem igual na camada até aquele mês. A piora vem de um evento posterior, que a série nova já reflete na âncora.

## d) Alertas, com os limites atuais do código

- **Os limites:**
  - `DETECTOR_RAZAO_SERIE` = 2,0 (`versionado/live/capitalizacao/regras.json`, usado em `apontar` de `marketdata/live/capitalizacao.py`);
  - `REFERENCE_CAP_RATIO` = 2,0 (`capitalizacao_referencia`, em `marketdata/validation/research_gate.py`).
- **Onde apliquei:**
  - A mesma conta, `me_documental` contra `mktcap_serie_v2` com |razão| acima de 2, em todas as linhas mensais (`serie_diverge`). No código, `apontar` só olha os meses depois do congelado.
  - Também nas linhas `dezembro_formacao`, no papel do `capitalizacao_referencia`. O portão da pesquisa roda sobre a base de estimação, que esta prova não monta.

| Alerta | Antes | Depois | Somem | Novos |
|---|---|---|---|---|
| serie_diverge (mensal) | 1.445 | 958 | 500 | 13 |
| capitalizacao_referencia (formação) | 131 | 87 | 45 | 1 |

- **Onde mais somem:**
  - mensais: 010960 (84), 011223 (48), 011207 (46), 012572 (39), 012319 (36), 016632 (35), 021725 (35), 020702 (24), 011398 (21), 021180 (18) etc. (`saidas/e5ao_alerta_mensal_somem.csv`);
  - formação: 010960 (7), 011207, 011223 e 012319 (4 cada) etc.
- **Os novos, um a um** (`saidas/e5ao_alerta_*_novos.csv`; o preço diário e as linhas do e04 estão em `logs/log_e5ao_alertas_3.txt`):

| Companhia, meses | Série/me antes → depois | Evento do razão | Erro de quem |
|---|---|---|---|
| 011215, 2016-06 e 07 | 0,99993 → 0,09999 | PN e ON 06/06/2016 × 0,1 (curado; a camada não tinha) | **Da série.** Não há pregão entre 16/05/2016 e 08/02/2017. O preço salta de 0,98 para 9,8 em 08/02/2017, que a camada inferia como evento 0,1. A série aplica o grupamento à quantidade em 06/2016, mas o preço é o último negócio antes do grupamento. O e04 não muda: 958.444,30. |
| 011312, 2024-11, 2024-12 e a formação de 12/2024 | 1,949 → 0,205 | PN e ON 17/06/2024 × 0,1 | **Da série.** O grupamento é real: o preço vai de 0,50 para 4,44 em 17/06/2024, e o e04 já tem 64.453.102 ON em 06/2024. Em 11/2024, o e04 tem 328.544.466 ON (FRE 143542, aumento de capital) a R$ 1,60. A série nova não vê esse aumento. A antiga também errava, por 1,95. |
| 012319, 2013-06 a 08 e 2014-07 e 08 | 2,0000000 → 2,00000003 | ON e PN 02/05/2013 × 0,01 | **Sem mudança real.** A série já era o dobro do e04 antes; a razão estava exatamente no limite e passou dele no oitavo algarismo. Os meses com o dobro são os que antecedem o documento em que a quantidade do e04 dobra: FRE 31600 (27/09/2013) e a ata curada 440505 (AGE, 26/09/2014). A série data o aumento antes do documento do e04. Qual data vale depende do ato. |
| 016632, 2011-08 a 10 | 1,218 → 2,436 | ON 09/08/2011 × 2 (desdobramento; na camada, sem data) | **Da série.** A camada põe em 08/08/2011 um aumento para 254.424.851 ações (+150.000.000), antes do desdobramento, e a série nova dobra também esse aumento. O FRE 13081 (21/11/2011) dá 358.849.702, o que é 2 × 104.424.851 + 150.000.000, ou seja, aumento depois do desdobramento. O e04 usa 208.849.702 até 10/2011, sem o aumento; se ele ocorreu em agosto, o e04 também fica abaixo nesses meses. |
| 021725, 2017-01 | 1,003 → 0,251 | ON 23/01/2017 × 0,25 | **Da série.** O grupamento é real: o preço de ADHM3 vai de 1,12 para 3,62 em 23/01/2017, e o e04 está certo: FRE 62210 (31/01/2017), 7.562.598 ON × 3,15. Na `mktcap_mensal` da referência, 01/2017 usa 7.562.598,23 ações (já agrupadas) com o preço de VTLM3, o ticker antigo: 0,79, de 29/12/2016, 33 dias sem negócio. A camada usava 30.250.392,91 ações com o mesmo preço velho, e por isso batia. É o mesmo padrão da 011215: quantidade nova com preço de antes do grupamento. Em 02/2017 o preço passa a ser o de ADHM3 e volta a bater. |

## e) `camada_dados/referencia`

- **`escala_itr_diferente`** (2 linhas, a tabela inteira): a 020478 ON, que nos dois documentos passa de ITR/DFP para ITR/DFP_milhares com os eventos do razão.

| Data | Entregue em | Emitidas na camada | Emitidas pelo razão |
|---|---|---|---|
| 31/12/2022 | 26/10/2023 | 322.186 | 322.186.000 |
| 31/12/2024 | 31/03/2025 | 1.743.505 | 1.743.505.000 |

- **`eventos_desmentidos`:** 44 eventos; 13 deles não estão na camada. Há 11 marcados `suspeito` pela v2_08 (coluna `suspeito`; o tratamento é o que a v2_08 deu ao evento):

| Companhia | Espécie | Data ex | Razão | Âncora 1 | Âncora 2 | Tratamento | Na camada |
|---|---|---|---|---|---|---|---|
| 003980 | PN | 22/03/2023 | 1,05 | ITR/DFP 31/03/2023 | FRE 17/05/2023 | defasagem_de_base_ignorada | sim |
| 008575 | ON | 15/05/2012 | 3 | FRE 29/04/2013 | FRE 29/04/2014 | mudanca_de_capital_nao_datada | sim |
| 011258 | ON | 04/04/2016 | 0,1 | FRE 27/04/2016 | FRE 11/05/2017 | defasagem_de_base_ignorada | sim |
| 011258 | PN | 04/04/2016 | 0,1 | FRE 27/04/2016 | FRE 11/05/2017 | defasagem_de_base_ignorada | sim |
| 011592 | PN | 21/12/2018 | 1,0909 | FRE 21/05/2019 | ITR/DFP_milhares 31/03/2020 | mudanca_de_capital_nao_datada | sim |
| 012572 | ON | 10/07/2023 | 0,5 | ITR/DFP_milhares 30/09/2023 | ITR/DFP_milhares 31/12/2023 | defasagem_de_base_ignorada | não |
| 012572 | PN | 10/07/2023 | 0,5 | ITR/DFP_milhares 30/09/2023 | ITR/DFP_milhares 31/12/2023 | defasagem_de_base_ignorada | não |
| 018597 | ON | 28/06/2016 | 0,1 | FRE 18/05/2017 | FRE 08/02/2018 | escala_suspeita_ignorada | sim |
| 018597 | PN | 28/06/2016 | 0,1 | FRE 18/05/2017 | FRE 08/02/2018 | escala_suspeita_ignorada | sim |
| 018961 | ON | 02/05/2013 | 3 | FRE 09/05/2013 | FRE 21/05/2014 | defasagem_de_base_ignorada | sim |
| 020966 | ON | 22/10/2015 | 0,25 | FRE 10/05/2016 | FRE 15/05/2017 | mudanca_de_capital_nao_datada | sim |

  A tabela inteira está em `saidas/e5ao_eventos_desmentidos.csv`, e as colunas em `logs/log_e5ao_comparar_1.txt`.
- **`eventos_so_da_unit`:** 1 evento, 080152 UNT 18/03/2020 × 1/30. É o mesmo que a E5an achou.
- **`eventos_inferidos`, a referência contra a camada:** a referência tem 23 eventos e a camada tem 31. Comparei pela chave (companhia, espécie, data ex).
  - Novos, 2: 000094 PN 03/04/2014 × 0,80095 e 012572 ON 26/01/2016 × 1,86255.
  - Sumidos, 10:
    - 000094 ON 09/01/2014;
    - 007811 ON 22/11/2024;
    - 011215 PN 08/02/2017;
    - 012572 PN 19/01/2017;
    - 014133 ON 27/08/2015 e PN 26/08/2015;
    - 020702 ON 12/06/2023;
    - 021725 ON 19/12/2019;
    - 022454 ON 28/05/2025;
    - 025160 ON 31/05/2024.
  - 6 dos 10 têm um evento do razão da mesma companhia a até 60 dias: 007811, 020702, 022454 e 025160 no mesmo dia; 014133 ON e PN, 8 a 9 dias depois do grupamento de 18/08/2015. Os outros 4 não têm (000094 ON 09/01/2014, 011215 PN 08/02/2017, 012572 PN 19/01/2017, 021725 ON 19/12/2019); somem porque a série da referência não mostra mais esses saltos, e não verifiquei por quê. No 011215, o evento do razão de 06/06/2016 explica o salto de 08/02/2017 (o primeiro negócio depois do grupamento), e é isso que gera o alerta novo (d). Ver `logs/log_e5ao_revisao_1.txt`.
  - Nenhum dos novos tem a mesma chave na camada a até 60 dias, então nenhum é uma data mudada.
  - Arquivos: `saidas/e5ao_inferidos_novos.csv` e `saidas/e5ao_inferidos_sumidos.csv`.

## f) Tempo e espaço

- A v2_08 levou 9 s, e a pasta temporária teve 38,8 MB.
- A _e5ao ocupa 0,35 GB.

## Acréscimo: 080152, de 12/2019 a 12/2020 (`saidas/e5ao_080152.csv`, `logs/log_e5ao_extra_1.txt`)

- **A 080152 está fora da capitalização.** Não tem preço em lugar nenhum.
  - `precos_classe` não tem linha dela, e a camada `mktcap_mensal` também não.
  - Nas 120 linhas da `capitalizacao_documental` (2017 a 2026), `p_ON`, `p_PN`, `p_PNA` a `p_PND` e `preco_mais_liquida` são todos nulos, e `classe_sem_preco_valida` é verdadeira.
  - `me_documental` e `mktcap_serie_v2` são nulos em todas as linhas; `me_ON` e `me_PN` são 0 até 10/2020, e `me_ON` é nulo de 11/2020 em diante.
- **Resposta à pergunta:** o preço da unit sobre o total de ações não é usado, porque não há preço nenhum. Nada é triplicado.
- **Quantidades e documentos:**

| Meses | Documento | ON | PN |
|---|---|---|---|
| 12/2019 a 02/2020 | FRE 90236, depois 90506 | 0 (estado `zero_documentado`) | 91.010.620 |
| 03 a 10/2020 | FRE 92013, 93702, 94819 | 0 | 2.814.667 |
| 11 e 12/2020 | ITR 98865 (formação de 12/2020: DFP 102165) | 938.223 | 1.876.444 |

- **A PN nas classes (`q_PNA`, `q_PNB`, `q_PNC`):**
  - até 02/2020: 30.336.873, 60.673.746 e 1;
  - de 03/2020: 938.222,32, 1.876.444,65 e 0,0309;
  - de 11/2020: 625.481,33, 1.250.962,65 e 0,0206.

  Com ON zero, a divisão da PN em classes acompanha a de antes (1 PNA para 2 PNB). Os números fracionários vêm de aplicar o grupamento a essa divisão.
- **Protocolos das 9 divulgações do índice do IPE no disco** (`dados/ipe_divulgacoes_capital` do pacote; numProtocolo e numSequencia tirados do link; não baixei nada):

| Entrega | Documento | numProtocolo | numSequencia |
|---|---|---|---|
| 08/01/2020 | RCA, cancelamento de ações em tesouraria (referência 30/12/2019) | 729375 | 254131 |
| 03/02/2020 | Fato Relevante, intenção de emissão de ações | 733325 | 258105 |
| 14/02/2020 | RCA, realização de grupamento | 737931 | 262706 |
| 14/02/2020 | Aviso aos Acionistas, grupamento de ações | 737922 | 262697 |
| 14/02/2020 | Fato Relevante, realização de grupamento | 737929 | 262704 |
| 18/03/2020 | AGE, grupamento de ações e reforma estatutária | 746529 | 271297 |
| 18/03/2020 | AGE, grupamento e reforma estatutária | 746531 | 271299 |
| 18/03/2020 | Comunicado ao Mercado, conclusão do grupamento | 746535 | 271303 |
| 09/04/2020 | Aviso aos Acionistas, data do leilão decorrente do grupamento | 753349 | 278107 |

## Scripts

- `sob_trava_e5ao.py`: a rodada sob a trava.
- `v2_25_pacote_pc_e5ao.json`: a config.
- `e5ao_comparar.py`: os itens a, b, c, d, e e a 080152.
- `e5ao_extra.py`: a piora por tamanho e os preços da 080152.
- `e5ao_alertas.py`: o preço diário e as linhas do e04 dos alertas novos. A rodada 1 saiu larga demais para ler, e a 2 falhou por erro meu de seleção de colunas; vale a 3.
- `e5ao_revisao.py`: as conferências da revisão (mês 0 da E5aj contra a _e5am, 021725 na `mktcap_mensal`, inferidos sumidos e `linhas.csv`).
- `rodar.sh`: roda cada script pelo `conferir`.
