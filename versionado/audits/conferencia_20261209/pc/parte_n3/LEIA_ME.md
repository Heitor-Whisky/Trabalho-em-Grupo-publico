# Parte N3: as três correções do PR 23 depois da N2 (série da companhia dona, marcador de evento, liquidez mínima da referência), conferidas no PC (só leitura)

Conferência de 09/12/2026, no PC. Código: `claude/liquidez-referencia-20261209` em **94d615e** (worktree destacado em
`C:/motor_execucoes/conferencia_20261209_n3m2k2/n3`). Comparação com a N2 (o mesmo PR em e52bff2) e com o código anterior (a3e28fd), pelas saídas
da N2 que estão no PC (`conferencia_20261209_n2l2/saida/parte_n2`). As duas tabelas de sempre: v15.3 e FF3 2.24 bruta. `liquidez_conferida.json`
de 94d615e é igual ao de e52bff2 (as mesmas 81 linhas). Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público; sem download.

**COTAHIST refeita com o leitor novo.** Os 17 zips de `C:/motor_execucoes/cotahist_20261208` lidos pelo `ler_cotahist` de 94d615e, com `python -I`,
em `saida/parte_n3/cotahist_vista_especi.parquet` (scratch): 3.159.673 pregões, **iguais, coluna a coluna, aos da parte C** tirando a coluna nova
`especi` (nenhum `especi` vazio). Pico de memória: 1,14 GB (leitura), 1,22 GB (medição), 1,0 GB (análise).

**Como isolei cada correção.** Rodei o código de 94d615e em cinco variantes, cada uma o mesmo arquivo com uma troca de texto (conferida: a troca
acontece uma vez): `completa` (como está); `sem_marcador` (cotações sem a coluna `especi`, que o próprio código usa para desligar a correção 7);
`sem_minimo_ref` (sem a exigência de 9 meses da referência, correção 8); `sem_dona` (sem a coluna `da_companhia` na aceitação, correção 6);
`rigida` (correção 8 e, além dela, referência carregada com no máximo 90 dias até o fim do mês). Uma linha é atribuída a uma correção quando o
status ou o valor dela muda entre a `completa` e a variante sem aquela correção.

## 1. Item 1: contagens

`n3_1_contagens.csv` (todas as variantes, com as origens), `n3_1_linhas_n2_para_n3.csv` (linha a linha) e `n3_1_origem_n2_para_n3.csv` (classe a classe).

| | anterior | N2 com lista | **N3 com lista** | N3 sem lista |
|---|---|---|---|---|
| Linhas mudadas (v15.3) | 3.127 | 3.867 | **3.145** | 3.074 |
| Companhias mudadas | 98 | 95 | **89** | 87 |
| Trava, alta / queda | 72 / 106 | 85 / 78 | **36 / 68** | 61 / 114 |
| Trava, companhias | 37 | 31 | **22** | 28 |
| Unit é o papel líquido (linhas) | 0 | 74 | **74** | 74 |
| Sem preço de referência: classes / linhas / companhias | — | 52 / 43 / 17 | **1.008 / 872 / 50** | igual |
| Soma não fecha | 1 | 1 | 1 | 1 |
| Linhas mudadas (2.24 bruta) | 3.139 | 3.891 | **3.162** | 3.091 |
| Trava 2.24, alta / queda | 71 / 107 | 85 / 81 | **36 / 71** | 61 / 117 |
| Sem referência 2.24: classes / linhas / companhias | — | 41 / 32 / 7 | **1.004 / 868 / 41** | igual |

Origens na v15.3, N2 → N3: `passa_a_preco_da_mais_liquida` 4.448 → **3.495**; `abaixo_do_limite_sem_preco_de_referencia` 52 → **1.008**;
`passa_a_preco_proprio` 505 → 491; `preco_proprio_antes_de_evento_de_quantidade` 11 → **16**; `igual` 16.216 → 16.222; unit 74 e Azul 1 iguais;
séries aceitas 699 → **696** (as 3 da companhia dona).

**Linha a linha, N2 → N3 (v15.3, com a lista):** 3.125 seguem mudadas, **742 deixam de mudar**, 49 altas e 10 quedas saem da trava e ficam como
estão, 20 passam de intocadas a mudadas, e nada entra na trava. A atribuição:

| Correção | Linhas afetadas (v15.3) | O que acontece |
|---|---|---|
| 6, série da companhia dona | 40 (só a 018309) | 26 intocada → mudada, 12 mudada → mudada com outro valor, 2 mudada → intocada |
| 7, marcador de evento | 3 (só a 011223) | 2 mudada → intocada, 1 queda da trava → intocada |
| 8, liquidez mínima da referência | **796** (40 companhias) | **738 mudada → intocada**, 49 alta e 9 queda da trava → intocada |

A 2.24 bruta tem o mesmo desenho: 40, 3 e 803 (745 + 49 + 9).

## 2. Item 2: série da companhia dona (018309, 027219, 010880)

`n3_2_series_rejeitadas_pela_companhia_dona.csv` e `n3_2_018309_027219_010880.csv` (todas as linhas das três, com o status no código anterior, na N2
e na N3, e as classes da N2 e da N3).

**Séries rejeitadas só por `da_companhia`: 3, iguais nas duas tabelas, todas com 2 meses casados na companhia que perdeu.** Nenhuma com 6 meses ou
mais, então não havia o que ler nesse critério.

| Série | Perdeu | Meses lá | Ficou com | Meses lá | Leitura |
|---|---|---|---|---|---|
| MLFTACNPR (MLFT4) | 018309 PNB (Celpa) | 2 (2015-05, 06) | 008672 PN | 69 (2012-05 a 2018-01) | Certo: a 008672 é a antiga Jereissati, hoje Iguatemi; a MLFT4 é a PN dela |
| AMBPACNOR (AMBP3) | 027219 ON | 2 (2026-05, 06) | 024961 ON (Ambipar) | 75 (2020-07 a 2026-09) | Certo: a 027219 negocia como EGGY (errata da coleta de eventos de 07/12) |
| LUXMACNOR (LUXM) | 010880 ON (Sondotécnica) | 2 (2012-01 a 03) | 008192 ON | 7 (2011-12 a 2015-05) | Certo: a 010880 negocia como SOND* |

**Sucessão.** Procurei toda série que passa nas outras regras do casamento (2 meses, densidade 0,5, tipo do ISIN) em duas companhias ou mais: só
essas três. **Nenhum empate** (série aceita em duas companhias) e **nenhuma série certa rejeitada** pela regra da companhia dona nas duas tabelas.
O risco de sucessão (o mesmo ISIN passando de um código CVM a outro) não aparece nos dados de hoje, mas a regra perderia a série na companhia
sucessora se ela tivesse menos meses casados que a antecessora: ver recomendação 3.

**018309 (as 18 linhas).** A MLFT4 saiu da 018309 em todas as classes (138 classes na N2, 0 na N3; a PNB deixou de ser a "mais líquida" em 31 linhas;
a mais líquida passa a ser a ON nas 138 linhas medidas).

- As **9 linhas de 2018-02 a 2018-10** em que a PNC ia ao preço da MLFT4 (22,85, ou 30,00 em 2018-10): agora a PNC vai ao preço da ON, a mais
  líquida (1,98; 1,86; 1,98; 1,75; 1,80; 1,88; 1,79; 1,88; 2,59). Seguem mudadas, com variação da linha entre −0,7% e +0,005%.
- As **9 linhas de 2015-07 a 2016-03** em que a PNB ia ao "preço próprio" da MLFT4 (0,98 a 0,45): a PNB agora fica no preço da linha (`igual`; a
  série certa da PNB, CELPACNPB, só tem 0 a 1 mês de negócio). Duas (2015-10 e 2015-11) ficam intocadas; as outras 7 seguem mudadas pela PNA ou PNC.
- De 2016-04 a 2018-01 a PNB era a "mais líquida" (pelo volume da MLFT4) e bloqueava a troca: agora a ON é a referência e a PNA e a PNC trocam.
  São as 20 linhas "intocada → mudada" da N2 para a N3 (26 contra a variante sem a correção 6), com variação da linha entre −0,04% e +0,06%.

**027219:** nenhuma linha com duas classes, nada muda (antes, durante e depois). **010880:** a correção 6 não muda nada nela (a série errada já não
mudava valor); o que muda nela é a correção 8: 30 linhas mudadas na N2 ficam como estão (a PNA, mais líquida, com menos de 9 meses), 7 que a N2
passava de intocadas a mudadas voltam a intocadas, e 26 seguem mudadas.

## 3. Item 3: o marcador de evento (011223 e as outras)

`n3_3_marcador_muda_a_decisao.csv`, `n3_3_classes_com_marcador.csv` (as 98 classes marcadas, com os pregões de evento), `n3_3_salto_no_primeiro_pregao_com_marcador.csv`
(por código do marcador) e `n3_3_pregoes_EX_EC.csv`.

- **011223 (Teka) 2016: as linhas ficam como estão, nas duas tabelas.** 2016-02 (na N2, na trava por −99% na classe), 2016-03 (mudada na N2) e
  2016-04 (mudada desde o código anterior): a ON passa a `preco_proprio_antes_de_evento_de_quantidade` e fica no preço da linha (11,00; 11,00; 6,99).
  O evento é o da N2: ON a 0,11 em 18/01/2016 e TEKA4 ex-grupamento (`PN  EG`) desde 28/01/2016, de 0,06 a 5,00.
- **Classes marcadas: 98** (v15.3; 98 na 2.24): 58 `igual`, 22 `passa_a_preco_da_mais_liquida` (o marcador não afeta a troca de quem está abaixo
  do limite), 11 preço próprio antes de evento, 4 mais líquidas, 3 unit.
- **Classes em que o marcador muda a decisão: 5**, em 2 companhias:
  - 011223 ON 2016-02, 03 e 04 (EG; certo, ver acima): as 3 linhas que mudam de status;
  - 006343 (Tupy) PN 2013-03 e 2013-04 (`EB`): a PN tem preço carregado de 08/02/2013 (48,21) e a TUPY3 negocia `ON  EB` desde 13/02/2013, de 49,48
    para 25,99 (bonificação de 100%). Marcador certo. A decisão passa de `passa_a_preco_proprio` para "antes de evento", mas o preço novo é o mesmo
    (48,21 = o da linha), então **o valor da linha não muda**. Observação: a linha traz a PN a 48,21, preço de antes da bonificação; a regra não
    corrige isso, só não mexe (conservador).
- **Falso positivo:** nas 5 decisões que mudam, nenhum. Mas o código `EX` não é sempre evento que muda a base: no primeiro pregão de cada
  sequência marcada, o preço cai pela mediana 0,976 e só 5 de 86 saem da faixa 0,8 a 1,25 (os 5 são desdobramentos de verdade: CEBR 2021-10, 1 por
  5; VIVT3 2025-04, 1 por 2; CGAS5 2019-12). Com `EB` a mediana é 0,82, com `EG` 9,7. Nos dados de hoje o `EX` só marca 7 classes da 018627 (Sanepar,
  `SAPR4 PN EX` em 02/01/2014, preço de 6,78 para 6,80), todas `igual`: não muda nenhuma decisão. É um falso positivo latente (recomendação 4).

## 4. Item 4: liquidez mínima da referência e a variante rígida

`n3_4_81_liberadas.csv`, `n3_4_rigida_linhas_a_mais_como_estao.csv` e `n3_4_738_magnitude.json`.

- **Deixam de mudar por causa da liquidez mínima da referência: 738 linhas** (v15.3; 745 na 2.24), 40 companhias; todas ficam intocadas, e
  nenhuma linha passa a mudar por causa dela. Mais 49 altas e 9 quedas saem da trava. Por companhia: 003654 96, 017949 58, 016497 49, 004782 45,
  020648 42, 010880 37, 009415 34, 013285 29, 009040 27, 012262 26. Na variação que a N2 dava a essas linhas: 502 acima de 1%, 301 acima de 5%,
  65 acima de 20%; a soma quase não muda (890,62 → 890,08 bi). A mais líquida delas tinha 8 meses em 211, 7 em 128 e de 0 a 6 nos outros 399, e
  negociou no mês em 493.
- **Das 81 liberadas: 71 mudam, 10 deixam de mudar** (iguais nas duas tabelas): 003182 2014-03; 003204 2021-06; 005150 2014-07, 08 e 09;
  017949 2020-05 e 06; 020648 2012-06, 2014-03 e 2015-10. Em todas a classe mais líquida tem menos de 9 meses (de 2 a 7). A liberação continua válida (o FRE
  prova a mesma base), só não há referência.
- **017949 (MRS):** a linha de 2018-03 (que a N2 mudava, −4,9%) **fica como está**: a mais líquida é a ON com 1 mês de negócio. As 4 linhas de 2020 da
  parte N (2020-05 e 06 liberadas, 2020-08 e 09 na trava) também ficam como estão (a ON com 5 a 7 meses). Era o "risco 2" da N2; resolvido.
- **Variante rígida (9 meses e referência com até 90 dias): 8 linhas a mais ficam como estão** (5 companhias; as mesmas nas duas tabelas):
  009040 2019-12, 009415 2022-04, 010880 2019-01 e 2024-07, 011215 2014-01 e 2015-10, 018708 2015-08 e 2017-09. São referências carregadas de 91
  a 120 dias. Todas são também o caso do item 6.1.
- Linhas sem referência em que outra classe (não a mais líquida) atinge os 9 meses e negociou no mês: 11. A regra usa só a de maior volume; não é
  defeito, mas é o tamanho de uma alternativa ("a classe de maior volume entre as que atingem o limite").

## 5. Item 5: as 19 linhas dos grupos 1 e 1b e as formações da base viva

`n3_5_19_linhas.csv` e `n3_5_formacoes_que_mudam_n2_para_n3.csv` (vazio).

| Companhia | Linhas | N2 | N3 |
|---|---|---|---|
| 014451 (CEB) | 6 | 6 mudadas | **4 mudadas, 2 intocadas** (2015-04 e 2015-06: a PNB, mais líquida, tem 8 meses; ON e PNA ficam como estão) |
| 006505, 008672, 017973 | 5, 1, 3 | unit | unit (igual) |
| 014362 (CEPE) 2011-08 | 1 | trava (alta) | trava (alta), igual |
| 016861 (Casan) 2016-07 | 1 | trava (alta) | **intocada** (a PN, mais líquida, tem 1 mês) |
| 017949 (MRS) 2018-03 | 1 | mudada | **intocada** (ver item 4) |
| 024112 (Azul) 2018-03 | 1 | intocada | intocada |

**Formações da base viva (3.094):** nenhuma muda da N2 para a N3, nas duas tabelas. As 120 (v15.3) e 119 (2.24) que mudam desde o código anterior são
as mesmas da N2, com os mesmos valores, e a trava fica com as mesmas 5. As três correções só tocam companhias fora das formações.

## 6. Item 6: defeitos novos

1. **Mais líquida "estimada" na linha com referência carregada (9 linhas, 6 companhias, iguais nas duas tabelas).** Quando a mais líquida não
   negociou no mês, a referência é o último preço dela na B3; mas a própria mais líquida fica com o preço da linha, que em 8 dessas linhas é
   estimado (marca `estimada_*`) e em 1 é carregado. A linha fica com duas classes a preços diferentes, embora a regra diga que valem o mesmo. O
   pior: 009415 em 2022-04, a ON (mais líquida) fica a 41,20 na linha e a PNB vai a 27,50 (último negócio da ON, de 05/01/2022), 50% abaixo; 011215
   2014-01 (PNC 0,54 contra 0,92); 010880 2019-01 (PNA 16,00 contra 20,01). Estão em `n3_4_rigida_linhas_a_mais_como_estao.csv` (as 8 da rígida) mais
   008672 2018-02 (PN carregada a 21,98 contra 22,85, −3,8%). Regra possível, igual para todas: com a mais líquida sem negócio no mês, só usar o
   último preço dela se o preço da linha for esse mesmo preço (a mesma prova exigida quando ela negocia no mês); senão, a linha fica como está.
   A variante rígida tira 8 das 9.
2. **O `EX` como marcador** (item 3): hoje não muda nenhuma decisão, mas na maior parte das vezes não é evento que muda a base.
3. Nenhum outro: nenhuma série aceita em duas companhias, a regra da companhia dona só tirou as 3 séries erradas, nenhuma linha entrou na trava,
   nenhuma formação mudou, e as contagens de unit, Azul e "soma não fecha" são as da N2.

## 7. O que recomendo corrigir antes do merge

1. **Item 6.1 (9 linhas):** exigir que o preço da linha da mais líquida sem negócio no mês seja o último preço dela na B3 (ao centavo), como já se
   exige quando ela negocia no mês; ou adotar a variante rígida (90 dias), que dá quase o mesmo (8 das 9) e é mais simples de explicar.
2. **Decisão do pesquisador sobre o tamanho da correção 8.** Ela tira 738 linhas (v15.3) das mudanças, 301 delas com mais de 5%, quase todas de
   empresas pouco líquidas (a mais líquida com 8 meses em 211 delas). É coerente com a regra ("pouco negociado por pouco negociado não melhora"),
   mas é a maior mudança do PR e deveria constar da decisão em `liquidez_classe.json` (hoje a decisão registrada não fala dela). O texto do docstring
   ("744 linhas na conferência N2") é o risco medido na N2; o efeito medido aqui é 738 + 58 da trava.
3. **Sucessão na regra da companhia dona:** hoje não acontece, mas a regra dá a série a quem casa mais meses, inclusive quando a sucessora é a dona
   atual do papel. Uma salvaguarda simples: comparar os meses casados só dentro do período em que as duas companhias têm linha, ou listar nos casos
   toda série rejeitada por `da_companhia` com 6 meses ou mais (zero hoje), para ninguém perder uma série em silêncio.
4. **`EX`:** tirar o `EX` da lista, ou exigir o salto de preço junto (o `EB`/`EG` já trazem). Hoje não muda nada; previne um falso positivo futuro.
5. **Observação, sem correção pedida:** 006343 2013-03 e 04 traz a PN a preço de antes da bonificação de 100%; a regra não mexe, o que está certo
   para ela, mas o valor da linha está acima do certo. Vale uma nota na curadoria.

## 8. Arquivos

Em `parte_n3/`: `LEIA_ME.md`, `resumo_n3.json` (todos os itens), `n3_1_*`, `n3_2_*`, `n3_3_*`, `n3_4_*`, `n3_5_*` (descritos acima).

Em `scripts/` (como `.py.txt`): `n3_0_cotahist` (refaz o parquet das cotações com `python -I`), `n3_1_medir` (as variantes), `n3_2_analisar`
(itens 1 a 5). As leituras do item 6 foram consultas pontuais sobre as mesmas saídas.

No PC, em `C:/motor_execucoes/conferencia_20261209_n3m2k2/saida/parte_n3/`: o parquet das cotações com `especi` e classes, mapas, fix e casos de cada variante.
