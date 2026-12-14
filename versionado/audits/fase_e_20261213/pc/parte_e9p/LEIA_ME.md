# E9p: o efeito nas células da trava da cópia (PR 109)

Medição no PC em 14/12/2026, sobre as 13 companhias da E9o. Nada foi gravado em `versionado/live` e nada foi apagado.

## A pergunta

O PR 109 (head 3422548) traz as 4.937 regras `MECHANICAL_COMPARATIVE_COPY_` da E9o e põe esse prefixo na chave da troca pelo próprio período (`own_period_also`). Com isso, a célula lê o balanço da própria data quando ele existe e fica NA quando não existe.

O Heitor decidiu essa leitura ("O balanço da própria data") às 22:07 UTC de 14/12. Ela é exatamente o estado B abaixo.

## Resposta curta

1. **Só 7 das 13 companhias mudam**: 110 células na PIT e 320 na reapresentada. Toda célula que muda cita uma linha da cópia na linhagem: **0 fora**, nas duas visões.
2. **Em B, nenhuma linha marcada é trocada por outra coisa que não seja o balanço consolidado da própria data.**
   - Todas as trocas ficaram com a linha do próprio período, no mesmo escopo e com o valor do documento daquela data: 140 células na PIT e 511 na reapresentada. Nenhuma pegou o individual no lugar do consolidado, e nenhuma pegou o comparativo de outro documento.
   - Sem o balanço da própria data, a célula fica NA. Isso só acontece com a 003174.
   - Nenhuma célula de B com valor ainda usa uma linha da cópia.
3. **003174:** o PL e o ativo consolidados de 2010 deixam de entrar como 85.263 e 249.762 e voltam a NA, nas duas visões. Eles entram nas variáveis do ano anterior da observação de 2011-12-31; o painel da 003174 começa em 2011-03-31.
4. **022187:** o ativo de 30/06/2011 em B é o do ITR da própria data (10741), 4.379.278 mil. Em A era 5.390.091 mil, o saldo de 31/12/2011 copiado no ITR 2T12.
5. **B′ ("NA sempre")** põe NA em tudo que a cópia alcança, mesmo quando o balanço da própria data existe. São 115 células que perdem valor na PIT e 406 na reapresentada. B tira o valor de só 15 células na PIT e 16 na reapresentada.
6. **Errata da rodada5.** O painel publicado tem 115 células na PIT e 386 na reapresentada com valor que vem de uma linha agora marcada. Todos esses valores são iguais aos do painel publicado. Lista em `errata_*.csv`.
7. **O preparo real não refaz esses documentos a partir da safra.** Veja "Um problema para o preparo", abaixo.

## Os estados

| estado | código e regra | controles | chave `contradicted_zero_comparative_rules` |
|---|---|---|---|
| A | master 4762f8f | A: os da rodada5 refeitos com as regras do 4762f8f (sha256 `19c0a0dc…`, idênticos aos da E9j) | CONTRADICTED, COMPARATIVE, WINDOW |
| B | PR 109 3422548 | B: A refeito com as regras do 3422548 (sha256 `fec46651…`) | as três de A e mais `MECHANICAL_COMPARATIVE_COPY_` |
| B′ | PR 109 3422548 | B | as três de A, sem a da cópia |

- A chave foi tirada de `zero_comparativo.replaced_prefixes` da regra de cada commit, como o `update._contradicted_zero` escreve. Para B′, o script confere que a chave é igual à de A.
- Entre 4762f8f e 3422548, o código só muda em `marketdata/live` (`comparativo_copiado.py`, `versao.py`, `zero_comparativo.py`). O motor que regenera é o mesmo.
- **Controle do caminho.** As 20 células da 003174 que a E9l mudou na reapresentada (estado D da E9l) são iguais em A.

## Os controles

**A** (`controles_e9p_A.json`) é o passo da E9j refeito: 39 documentos, 2.184 regras CONTRADICTED e o mesmo sha256 da E9j.

**B** (`controles_e9p_B.json`) parte de A, com as regras do 3422548:

- só mudam as 4.937 regras da cópia, nos 22 documentos da E9o, e os 22 estão na rodada5;
- os 22 foram refeitos pelo `refreshed_controls`, cuja prova passou em cada um: as linhas, com as regras de A, devolvem os controles A coluna a coluna;
- resultado: 4.937 linhas marcadas, nenhuma regra sem marca e 0 linhas mudadas fora do alcance.

O JSON mostra "10 fora do alcance", mas as 10 linhas são idênticas em A e em B. São linhas da 027707 com valor bruto nulo, e a comparação com `==` trata nulo contra nulo como diferença (`controles_B_fora_do_alcance_nulos.csv`).

As linhas desses 22 documentos vieram dos `accounting_released` das rodadas (`linhas_liberadas.json`), e não dos zips:

| documentos | origem |
|---|---|
| 15 | rodada5 ou round17 |
| 7, versões anteriores (8687 v2, 8958 v2, 42302 v1, 78942 v1, 104437 v1, 107503 v1, 121619 v1) | round18 `contabil_rad_versoes` |

### Um problema para o preparo

O preparo (`vintage.build`) só busca as linhas na safra: `released(archives(safra))`. A safra de 07/12/2026 tem ITR e DFP de 2020 a 2026, e os zips só trazem linhas da última versão de cada documento. Dos 22 documentos da cópia:

- 16 são de 2011 a 2019, anos fora da safra;
- 3 são versões anteriores de 2021 e 2022 (104437 v1, 107503 v1, 121619 v1).

Para esses 19, o `refreshed_controls` para com "a safra não traz o documento". Um preparo a partir da rodada5 com o PR 109 não passa. Ele precisaria das linhas das rodadas, como fiz aqui, ou de uma safra que cubra esses anos e versões.

## A para B, célula a célula (`celulas_*_A_para_B.csv`, `comparacao_*_A_para_B.json`)

| | PIT | reapresentada |
|---|---:|---:|
| células que mudam | 110 | 320 |
| citam linha da cópia | 110 | 320 |
| **fora** | **0** | **0** |
| valor muda | 90 | 299 |
| viram NA | 15 | 16 |
| saem de NA | 0 | 0 |
| só mudam o motivo do NA | 5 | 5 |
| células com valor em B que ainda usam linha da cópia | 0 | 0 |

### Por companhia e data

| companhia | tipo de bloco | PIT | reapresentada | o que acontece em B |
|---|---|---:|---:|---|
| 003174 | cópia | 20 (2011-12-31) | 20 (2011-12-31) | NA: não há balanço consolidado de 2010 |
| 011932 | trimestre do ano anterior | 17 (2018-03-31) | 60 (2017-03-31 e 2018-03-31) | ITR 1T17 |
| 011975 | trimestre do ano anterior | 16 (2021-03-31 e 2021-06-30) | 63 (2020-03-31, 2020-06-30, 2021-03-31, 2021-06-30) | ITR 1T20 e 2T20 |
| 013285 | trimestre do ano anterior | 17 (2018-09-30) | 60 | ITR 3T17 |
| 019305 | trimestre do ano anterior | 13 (2018-09-30) | 45 | ITR 3T17 |
| 020036 | cópia | 14 (2017-09-30) | 44 (2016-09-30 e 2017-09-30) | ITR 3T16 |
| 022187 | trimestre do ano anterior | 13 (2012-06-30) | 28 (2011-06-30 e 2012-06-30) | ITR 2T11 |

**Nenhuma célula muda** nas outras 6 companhias (012319, 020990, 022780, 023248, 025062, 026077), nem em nenhum dos 6 blocos com o dia errado (01/12 ou 30/12). Essas datas não são datas do painel, como a E9o previa.

- A 026077 121619 v1 foi substituída pela v2 no mesmo dia.
- A 020990 42302 v1 foi substituída pela v2 dois dias depois.

**As 16 células que viram NA:**

- 15 são da 003174: ativo e PL do ano anterior, as médias, ROA, ROE e giro.
- 1 é da 011932, `debentures_short` de 2017-03-31 na reapresentada. Em B ela lê o ITR 1T17 da própria data, e o valor dele tem sinal inesperado (`unexpected_component_sign`), por isso vira NA.

**As que só mudam o motivo** são da 003174 (ROIC e médias de não controladores). Já eram NA em A e passam a ter também `documented_window_not_reported`.

### O que entrou no lugar da linha marcada em B (`substituicoes_*_B.csv`)

| | PIT | reapresentada |
|---|---:|---:|
| pares (linha marcada → candidato que ficou) | 266 | 1.071 |
| células | 140 | 511 |
| próprio período, mesmo escopo | 140 | 511 |
| individual no lugar do consolidado | **0** | **0** |
| comparativo de outro documento | **0** | **0** |
| valor igual ao do documento do próprio período | 266 de 266 | 1.071 de 1.071 |
| valor igual ao da linha marcada (contas que de fato não mudaram, como capital social) | 34 | 279 |

Por tipo de bloco, as células são 20 de cópia e 120 do trimestre do ano anterior na PIT; na reapresentada, 73 e 438.

Há mais células com troca do que células que mudam: nas contas em que o valor da própria data é igual ao copiado, a célula fica igual.

## A para B′ (`celulas_*_A_para_Bp.csv`)

| | PIT | reapresentada |
|---|---:|---:|
| células que mudam | 160 | 538 |
| viram NA | 115 | 406 |
| só mudam o motivo | 45 | 132 |
| valor muda | 0 | 0 |
| fora | 0 | 7 |

As 7 células fora são `lease_outside`, nas datas com bloco marcado: 011932 2017-03, 011975 2020-03 e 2020-06, 013285 2017-09, 019305 2017-09, 020036 2016-09 e 022187 2011-06. Em A valem 0; em B′ ficam NA. É o mecanismo descrito na E9l:

1. `lease_outside` vale zero quando o documento que dá a dívida bruta não tem linha de arrendamento fora da dívida.
2. Em B′ a dívida bruta dessas datas vira NA, então o teste não roda.
3. A linhagem de `lease_outside` cita documentos e não ids de linha, por isso não aparece a citação da cópia.

## Os casos diretos (`casos_diretos.csv`)

**003174, PL e ativo consolidados de 2010.** Eles entram nas variáveis do ano anterior da observação de 2011-12-31:

| variável (2011-12-31) | A | B | B′ |
|---|---|---|---|
| `equity_total_prior_year_at_current_cutoff` | 85.263 mil (ITR 3T11 12924) | NA | NA |
| `assets_prior_year_at_current_cutoff` | 249.762 mil (ITR 3T11 12924) | NA | NA |
| `equity_total_average` | 92.556,5 mil | NA | NA |
| `roe_total_ttm` | −0,183 | NA | NA |

- É igual nas duas visões.
- Na PIT, quem fornece o 2010 em A é o ITR 3T11 (12924), o bloco que só a regra pelos totais pega (E9o).
- A observação de 2010-12-31 da reapresentada continua igual nos três estados: PL −72.562 mil e ativo 88.959 mil. Ela é individual (`no_consolidated_in_known_inventory_individual_inherited`), lida da DFP 2011 v2, e não é alcançada pela regra.

**022187, ativo de 30/06/2011:**

| célula | A | B | B′ |
|---|---|---|---|
| reapresentada, `assets` de 2011-06-30 | 5.390.091 mil (ITR 2T12 20260, o 31/12/2011 copiado) | **4.379.278 mil (ITR 2T11 10741)** | NA |
| PIT, `assets_prior_year_at_current_cutoff` de 2012-06-30 | 5.390.091 mil | 4.379.278 mil (10741) | NA |
| PIT, `equity_total_prior_year_at_current_cutoff` de 2012-06-30 | 3.871.719 mil | 3.929.551 mil (10741) | NA |

## Errata da rodada5 (`errata_pit.csv`, `errata_restated.csv`, `errata.json`)

Estas são as células do painel publicado (`data/live/rodada5`) cuja linhagem (`canonical_components`) cita uma linha que agora é marcada:

| | PIT | reapresentada |
|---|---:|---:|
| células que citam a cópia | 160 | 511 |
| com valor | 115 | 386 |
| com valor igual ao do painel publicado | 115 | 386 |

**Por companhia e data:**

- PIT:
  - 003174 2011-12-31: 15
  - 011932 2018-03-31: 17
  - 011975 2021-03-31 e 2021-06-30: 10 e 10
  - 013285 2018-09-30: 17
  - 019305 2018-09-30: 15
  - 020036 2017-09-30: 16
  - 022187 2012-06-30: 15
- Reapresentada:
  - 011932 2017-03-31 e 2018-03-31: 50 e 17
  - 011975 2020-03-31, 2020-06-30, 2021-03-31 e 2021-06-30: 36, 36, 10 e 10
  - 013285 2017-09-30 e 2018-09-30: 50 e 17
  - 019305 2017-09-30 e 2018-09-30: 41 e 15
  - 020036 2016-09-30 e 2017-09-30: 41 e 16
  - 022187 2011-06-30 e 2012-06-30: 32 e 15

Na reapresentada publicada, a 003174 não aparece: na rodada5 essas células eram NA. Foi a regra da E9l (master) que passou a dar valor a elas, e é por isso que estão em A.

## Tempo e memória (`rodadas_picos.txt`)

| passo | tempo | pico |
|---|---:|---:|
| controles A, 1ª tentativa (lendo os zips) | 370 s | 4,01 GB (parou no teto, depois de gravar as linhas dos zips) |
| controles A, 2ª tentativa (linhas já gravadas) | 138 s | 2,80 GB |
| controles B | 114 s | 3,75 GB |
| regeneração PIT, 6 lotes (A, B e B′, 2 lotes cada) | 158 a 173 s cada | 2,64 a 2,67 GB |
| regeneração reapresentada, 6 lotes | 196 a 218 s cada | 2,81 a 3,41 GB |
| integração reapresentada, por companhia | 22 a 25 s | até 1,62 GB |
| comparações (4) | 9 a 12 s | até 1,23 GB |
| casos diretos e errata | menos de 5 s | até 1,05 GB |

Tudo passou pelo `conferir`, um passo por vez. A integração da PIT dá código 1, como na E9l: a regeneração da PIT termina sozinha, e a comparação usa as partições dela.

## Scripts

| script | o que faz |
|---|---|
| `e9p_0_linhas_liberadas.py` | onde estão as linhas liberadas dos 22 documentos |
| `e9p_1a_controles_A.py` | o `e9j_1_controles.py` com o código do 4762f8f |
| `e9p_1b_controles_B.py` | controles B pelo `refreshed_controls` do 3422548 |
| `e9p_1c_marcadas.py` | as 4.937 linhas marcadas, com bloco e tipo |
| `e9p_2_regenerar.py` | regeneração; chave como o preparo escreve |
| `e9p_4_integrar.py` | integração por companhia (cópia do da E9l) |
| `e9p_3_comparar.py` | comparação célula a célula e trocas |
| `e9p_5_errata.py` | errata da rodada5 publicada |
| `e9p_6_casos.py` | os casos diretos |
| `rodar_controles_A.sh`, `rodar.sh` | encadeamento das rodadas |

A pasta de trabalho `C:/motor_execucoes/fase_e_20261214/e9p` (690 arquivos, 2,32 GiB) foi apagada em 14/12/2026 com autorização do Heitor (cartão "Apagar agora", 22:45 UTC), depois de registrar caminho, bytes e sha256 de cada arquivo em `apagado_e9p.csv` (`scripts/e9p_7_apagar_e9p.py`).
