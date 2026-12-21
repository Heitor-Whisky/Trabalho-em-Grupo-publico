# E5aa: item 15.1 do FRE para as posições de tesouraria que seguem indeterminadas (base: _e5aa2)

**Em resumo:**
- São 55 posições, em 12 companhias.
- **Pela rota pedida, a dos pacotes do RAD, nenhuma das 55 tem 15.1 lido**, porque nenhum zip está no PC. Todas ficam com "15.1 não lido".
- **Pela segunda camada,** os dados abertos do FRE que já estavam no PC, 44 posições de 10 companhias ganham uma leitura. Essa camada tem só a última versão de cada FRE.
- **Para ler o 15.1 dos pacotes** faltariam 18 documentos, cerca de 133 MB, um FRE por posição a até 400 dias. Para as 11 posições da 003549 e da 005983 não há nenhum FRE a pedir.
- **Não baixei nada.**
- **Apaguei só três saídas minhas, provisórias e substituídas,** da pasta de trabalho local `fase_e_20261214/e5aa/saidas`: `p3_fre_400_dias.csv`, `p5_cobertura.csv` e `p2_companhias.csv`. O `scripts/e5aa_passo2.py` as refaz.
- O pacote lido é `C:/motor_execucoes/ff3_pacote_v2_25_e5aa2`, a prova do PR 132; ele toma o lugar da _r29d.

## O que entra na conta (`saidas/p2_posicoes.csv`)

Entram as posições ITR/DFP com estado `indeterminada_escala_sem_vizinha` ou `indeterminada_acima_de_10pct_sem_documento_que_confirme`, na tabela principal ou na temporal.

- **Quantas:** 55 posições em 12 companhias. 46 estão nas duas tabelas e 9 só na temporal, porque ficaram indeterminadas em algum corte e depois se resolveram.
- **Colunas:** companhia, espécie, documento, versão, referência, entrega, valor, emitidas do mesmo documento, estado, intervalo do estado e linhas NA que usam a posição.
- **Linhas sem valor que essas posições deixam:** 29 mensais e 1 de dezembro. São 25 linhas distintas, porque algumas linhas usam ON e PN.
- **Só 11 posições deixam linha NA:**
  - 004537 PN, 006173 PN, 013986 ON, 016632 PN e 016705 PN de 2023;
  - 022187 ON;
  - cinco da 027910.
- **Sem linha NA, 44 posições:**
  - 38 da 003549 e 1 da 004448;
  - 005983 ON 03/2020 e 009539 PN 06/2026;
  - 011312 ON DFP 2013;
  - as 2 da 016705 de 2025.

  Nessas, a companhia está fora das linhas na data, ou a linha usa outra posição.

## FRE do RAD e zips no PC (`saidas/p3_fre_rad_400_dias.csv`)

- **Nenhuma posição tem pacote do RAD no PC.**
  - Na coleta `fre_versoes_rad_20261207`, 50 FRE das companhias foram entregues a até 400 dias de alguma posição, e o zip de nenhum deles está no PC.
  - Procurei também em `fre_rad_rebaixar_20261214/baixados`.
- **Por que:** a coleta vai até 2023 e os zips foram apagados depois de extraídos os trechos. O item 15.1 (`ControleAcionario.xml`) não está nos trechos.
- **O script `e5a_0_item15_1.py` (`python -I`):** leu os 11 pacotes dessas companhias que ainda estão no PC, da 004448 e da 009539 (`saidas/p4_15_1_rad.csv`), mas nenhum fica a até 400 dias de uma posição.

## Leitura do 15.1 pelos dados abertos do FRE (`saidas/p_15_1_dados_abertos*.csv`, `p4_15_1_por_posicao.csv`)

**Fonte:**
- Os arquivos `C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_<ano>.zip`, de 2010 a 2026, baixados da CVM em 07/12/2026.
- O sha256 de cada um está na coluna `sha256` e em `fre_baixados.json`.

**Como li:**
- A tabela `posicao_acionaria` é o item 15.1. Dela li a linha "Ações Tesouraria" de topo (sem acionista relacionado), com a quantidade ON e PN e o percentual.
- O total da classe é a soma das linhas de topo. Nos documentos da amostra, o percentual dessas linhas soma 100.
- Não gravei nome nem documento de acionista.
- Script: `scripts/e5aa_dados_abertos_15_1.py`, rodado com `python -I`.

**Limite:**
- Os dados abertos guardam só a última versão de cada FRE (por ano de referência). A data de entrega é a dessa versão (`DT_RECEB`).
- Exemplo: da 002429 em 2020 há a versão 14, e não as versões 1 a 13.
- "A até 400 dias" usa essa data de entrega contra a data de referência da posição, como pedido.

**Conferência do percentual,** quantidade ÷ total da classe contra o percentual (`saidas/p4_percentual_nao_confere.csv`):

| resultado | linhas |
|---|---|
| confere a 0,001 ponto | 252 |
| difere só pelo arredondamento a 2 casas (até 0,005) | 51 |
| classe sem ações | 50 |
| não confere | 13 |

- O arquivo lista à parte as 64 que falham no teste de 0,001 ponto, com a coluna `conferencia`: 51 `so_arredondamento_2_casas` e 13 `nao_confere`.
- Nas 13 que não conferem, o percentual parece calculado sobre outra base: 011312 (2012, 2013 e 2022), 005983 (2010 e 2011), 022187 (2017 e 2020) e 016632 (2021).
- As quantidades dessas linhas não estão erradas por isso, mas aqui não as uso para confirmar escala.

## O que o 15.1 diz das posições (`saidas/p_resumo_por_posicao.csv`)

| resultado | posições | companhias |
|---|---|---|
| FRE a até 400 dias com tesouraria zero | 32 | 4 (003549, 004448, 004537, 016705) |
| FRE com outro número, que não bate a 2% (nem ×1000 nem ÷1000) | 8 | 4 (013986, 016632, 022187, 027910) |
| um FRE com o valor do documento e outro com zero | 3 | 3 (006173, 009539, 016705 ON) |
| FRE com o valor do documento | 1 | 1 (011312, DFP 2013: 84.250.695) |
| 15.1 não lido | 11 | 2 (003549, 005983) |

**As 11 posições que deixam linha NA:**

| posição | valor do ITR/DFP | 15.1 do FRE a até 400 dias | leitura |
|---|---|---|---|
| 004537 PN ITR 03/2020 | 7.350.361 | 0 (FRE 82788, entregue em 07/05/2019; FRE 94077, 17/06/2020; FRE 103338, 04/05/2021) | o FRE diz zero e não confirma |
| 006173 PN ITR 09/2011 | 9.608.901 | 0 (FRE 7337, 09/05/2011); 9.608.901 (FRE 18439, 30/05/2012) | só o FRE entregue depois da posição confirma |
| 013986 ON ITR 03/2026 | 280.207.650 | 10,0 mi (FRE 146712, 30/04/2025); 28,07 mi (FRE 157605, 15/05/2026); 33,8 mi (FRE 162943) | 280,2 ÷ 28,07 = 9,98, um fator de 10, mas só com o FRE entregue depois |
| 016632 PN ITR 06/2026 | 758.622 | 361.279; 387.170; 198.622 | não bate |
| 016705 PN ITR 06/2023 | 34.968.050 | 0 (FRE 124153, 14/03/2023; FRE 135772) | o FRE diz zero |
| 022187 ON DFP 2022 | 391.523.650 | 39,17 mi (FRE 115628, 20/05/2022); 43,2 mi (FRE 127162, 23/05/2023) | 391,52 ÷ 39,17 = 9,995, um fator de 10, com o FRE entregue antes |
| 027910 ON e PN (ITR 06/2025, 09/2025, 06/2026; 5 posições) | 82,2 mi, 35 mi, 315 mi, 17,9 mi | ON 12,9 mi e 5,9 mi; PN 13,7 mi e 10,7 mi (FRE 155962 e 161694) | não bate |

**Em nenhuma das 11 o 15.1 dá o número do documento numa escala que as regras aceitam** (igual, ×1000 ou ÷1000, a 2%). A única exceção é a 006173, onde o FRE que confirma foi entregue depois.

**Duas posições mostram um fator de 10:** a 022187, com o FRE entregue antes, e a 013986, com o FRE entregue depois. Nenhuma regra trata esse caso. Fica registrado, sem aplicar.

**Os zeros do FRE** (004537, 016705, 003549) são linhas "Ações Tesouraria" com quantidade zero.
- Dos 23 zeros usados na leitura das posições, só 2 têm data de última alteração, ambos da 004537 (2019-04-23 e 2021-04-30). Nenhum tem data de composição do capital.
- Por isso trato esses zeros como linhas zeradas sem data, não como zero documentado numa data.
- Pela regra "NA até um documento confirmar", nada muda sem decisão.

## 15.1 não lido e o que faltaria baixar (`saidas/p5_pacotes_a_baixar.csv`)

**Pela rota dos pacotes, as 55 posições ficam com "15.1 não lido".**

| camada | posições com 15.1 lido |
|---|---|
| pacotes do RAD (`e5a_0_item15_1.py`) | 0 |
| dados abertos do FRE (última versão do ano) | 44 |

**O que faltaria baixar, um FRE por posição** (o mais próximo entregue a até 400 dias, pelo índice de versões dos dados abertos):
- **44 posições têm candidato.** São 18 documentos distintos, cerca de 133 MB. Não baixei nada.
- **4 estão na coleta do RAD,** e o tamanho é o `zip_bytes` dela:
  - 91291 (004537), 11,1 MB;
  - 11350 (006173), 13,2 MB;
  - 33507 (011312), 5,9 MB;
  - 122710 (022187), 9,3 MB.
- **Os outros 14 são de 2023 a 2026** e estão fora da coleta. O tamanho é estimado pela média dos FRE da mesma companhia na coleta ou, sem eles, pela média da coleta, cerca de 10 MB.
- **Sem nenhum FRE a até 400 dias:** 11 posições, 10 da 003549 (03/2022 a 03/2023) e 1 da 005983 (03/2020). Para elas não há documento a pedir, e nenhuma deixa linha NA.

## 002429 de 2019 a 2021

**Nos pacotes do RAD,** o item 15.1 não está legível: nenhum zip da 002429 está no PC.

**O que os dados abertos deixam de fora:** eles guardam só a última versão de cada ano. De 2019 a 2021 a 002429 entregou 22 versões do FRE, e 19 não estão nos dados abertos.
- Para ler todas, seriam cerca de 204 MB (`saidas/p6_002429_versoes.csv`).
- 12 delas estão na coleta do RAD, mas com o zip apagado.

**Nos dados abertos (última versão de cada ano):**

| FRE | entregue | ON em tesouraria | PN em tesouraria |
|---|---|---|---|
| 2019 v4 (89988) | 09/12/2019 | 24.000 | **2.352.100** (18,36% de 12.810.260; 18,361 pelo cálculo, diferença só do arredondamento) |
| 2020 v14 (103613) | 07/05/2021 | 2.376.116 (0,93%) | 0, classe PN sem ações |
| 2021 v4 (115475) | 17/05/2022 | 7.603.216 (2,96%) | 0, classe PN sem ações |
| 2022 v9 (126910) | 16/05/2023 | 2.705.600 (1,10%) | 0 |

- **Para a PN,** o 15.1 confirma 2.352.100 ações em 2019. Na versão de 2020, a PN já não existe: foi convertida em ON, e a ON em tesouraria (2.376.116) é a soma das duas.
- **Isso coincide com a E5aa2:** 2,352 mi de PN até 2020-11, depois 2,376 mi de ON e o zero da PN da DFP 2020 em diante.
- **O FRE 89988** é o mesmo documento que confirmou as ITR de 2020 na E5aa2.

## Arquivos

- **`scripts/`:**
  - `e5aa_passo2.py`: primeira versão do passo 2, só com a tabela principal, substituída pelo `e5aa_juntar.py`;
  - `e5aa_dados_abertos_15_1.py`;
  - `e5aa_juntar.py`, que faz os passos 2 a 5;
  - `e5aa_resumo.py`;
  - `e5aa_pacotes.py`, para a rota dos pacotes, os zeros e as versões da 002429;
  - `rodar.sh`.
  - As consultas aos pacotes rodaram por `python -m marketdata conferir --esperar --teto 4`, com pico de 0,2 GB. Os zips foram lidos com `python -I`.
- **`saidas/`:** os CSVs citados acima.
- **`logs/`:** a saída de cada script.
- **Script de leitura do RAD:** `pc/parte_e5a/scripts/e5a_0_item15_1.py`, sem alteração.
