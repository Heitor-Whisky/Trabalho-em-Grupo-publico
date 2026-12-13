# Parte N5: a mais líquida como referência sem os 9 meses (PR 23 em 2f61e77)

Data: 09/12/2026. Só leitura.

- Código: `claude/liquidez-referencia-20261209` em **2f61e77** (trazido com `git fetch publico`, só código), no worktree destacado `C:/motor_execucoes/conferencia_20261209_k3n4/n4`, que estava em 702af00 na N4 e agora fica em 2f61e77 (`git checkout --detach 702af006` o devolve).
- Mudança medida: sai de `medir()` a condição `maior["meses_anteriores_com_negocio"] >= minimos` na escolha da referência. O merge do master não toca a liquidez: `liquidez_classe.py` importa só a biblioteca padrão e o polars, e o único outro arquivo da liquidez que muda é o texto `decisao` de `liquidez_classe.json`.
- Cotações: a COTAHIST com `especi` da N3. Tabelas: v15.3 e FF3 2.24 bruta. `liquidez_conferida.json` igual (81 linhas).
- Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público. Não houve download. Pico de memória: 1,23 GB.

## Controle

Rodei também o código de 2f61e77 com a condição devolvida por uma troca de texto (`com_exigencia`). Ele dá **exatamente a N4**, nas duas tabelas, com e sem a lista: classes, mapa, fix e casos idênticos.

**Toda diferença abaixo vem da retirada da exigência.**

## 1. Contagens finais

| | N4 com lista | **N5 com lista** | N5 sem lista |
|---|---|---|---|
| Linhas mudadas (v15.3) | 3.136 | **3.793** | 3.712 |
| Companhias | 89 | **95** | 93 |
| Trava alta / queda | 35 / 68 | **61 / 77** | 92 / 127 |
| Trava, companhias | 21 | **29** | 37 |
| Unit (linhas) | 74 | **74** | 74 |
| Sem referência: classes / linhas / companhias | 1.018 / 882 / 51 | **144 / 137 / 34** | igual |
| Soma não fecha | 1 | 1 | 1 |
| Linhas mudadas (2.24 bruta) | 3.153 | **3.816** | 3.735 |
| Trava 2.24, alta / queda | 35 / 71 | **61 / 80** | 92 / 130 |
| Sem referência 2.24 | 1.014 / 878 / 42 | **134 / 127 / 25** | igual |

Os números estão em `n5_1_contagens.csv`.

**Nas classes**, a única transição é `abaixo_do_limite_sem_preco_de_referencia → passa_a_preco_da_mais_liquida`:

- 874 classes em 745 linhas na v15.3;
- 880 classes em 751 linhas na 2.24.

Nenhuma outra coluna de medida muda, e nenhuma referência troca de valor: ela só aparece onde antes era nula.

**Nas linhas**, das 745 da v15.3 (o "cerca de 738" da N3):

- **657 passam a mudar**;
- 26 vão à trava da alta;
- 9 vão à trava da queda;
- 53 ficam intocadas, porque a classe já estava no preço da referência (65 de 65 classes).

Nenhuma linha muda sem uma classe nova à referência. Por isso o aumento é de 657 linhas mudadas, e não de 738.

**As 81 liberadas: 71 → 81 mudam.** As 10 que voltam a mudar são as esperadas:

- 003182 2014-03;
- 003204 2021-06;
- 005150 2014-07, 08 e 09;
- 017949 2020-05 e 06;
- 020648 2012-06, 2014-03 e 2015-10.

As 71 que já mudavam ficam com o mesmo valor.

**Não há diferença que não venha da retirada.**

## 2. As linhas que voltam a mudar (v15.3, com a lista; a 2.24 dá o mesmo, com 663)

**Tamanho da mudança.** São 657 linhas, de 40 companhias:

- até 5%: 402;
- de 5% a 20%: 191;
- acima de 20%: 64. Destas, 10 são as liberadas e 54 são quedas entre 20% e 50%, abaixo da trava;
- mais 35 seguradas pela trava.

A mediana da mudança é de 2,8% e o percentil 90 é de 19,6%. Sobem 337 linhas e caem 320.

As tabelas por companhia estão em `n5_2_por_companhia_*.csv`.

**Onde fica a referência.** A referência teve negócio em 0 a 8 dos 11 meses anteriores:

| Meses com negócio | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| Linhas | 8 | 24 | 29 | 64 | 74 | 68 | 62 | 122 | 206 |

Distância do preço de referência:

- **493 linhas têm a referência negociada no próprio mês**;
- 101 linhas têm a referência de 1 mês antes;
- 63 linhas têm a referência de 2 meses antes;
- nenhuma linha tem referência mais velha.

**Li 17 casos distintos contra a COTAHIST crua** (as duas listas de 10 têm 3 em comum) (`n5_3_top10_cotahist.csv` e `n5_3_top10_fora_das_liberadas.csv`). Em todos, o preço de referência é o último da mais líquida na B3, ao centavo, e na data dita.

### Absurdos?

Nenhum caso está claramente em outra base por ação. Não há marcador de evento entre o preço e o mês. Só na 011975 há um EB, e ele vem antes do preço de referência. Dois casos não foram conferidos com documento: a 011975 tem um único mês em comum entre as classes, e a AZEV não negocia antes de mai/2011; a 005150 de 2012 se apoia no FRE que liberou as linhas de 2014, não num documento de 2012.

Os casos se dividem assim:

- **Aceitáveis.**
  - **011207 (TCNO) 2020-02 a 06:** ON 2,68 → PN 1,34 (−47%). As duas negociam 18 dias no mês e nenhuma atinge 9 meses. Em jan/2020 a ON dispara sozinha, sem evento: de 1,7 para 4,6, com a PN em 2,4. É o que a regra pede.
  - **011975 (AZEV) 2011-06/07:** ON a 10,01, em 2 negócios de R$ 1.001, vai à PNA de 3,30 e 2,95 (−40%/−44%). Esses preços da PNA são de depois da bonificação de maio/2011.
  - **005150 2012-01 a 03 e 2014-07 a 09:** ON de 1 a 2 negócios, a 50,36 ou a 19,00, contra a PN a 14,90 ou a 1,60 a 1,80. As de 2014 estão liberadas pelo FRE, que mostra que não há múltiplo entre as classes. A ON é a classe absurda, não a referência.
- **A referência é pouco negociada e é ela que define o valor.** Esse é o achado da N5.
  - **002909 (CIQU) 2013-12 e 2014-03:** a PNA negocia em 7 a 8 meses e tem negócio no mês, a 15,09 e 14,00. Ela vai à ON a 7,08 e 6,64 (−43%), que é **1 negócio, de R$ 664 em 2014-03**. A ON só é a "mais líquida" por **um pregão de R$ 13,4 milhões em mai/2013**. A razão ON/PNA foi de mediana 1,00 em 17 meses comuns.
  - **020648 (CEED) 2015-10, liberada:** a ON tem 6 meses e vai à PN, que tem 2 meses e **1 negócio a 1,13** (+121%). A razão PN/ON oscila de 0,78 a 2,26, com mediana 1,01.

**A medida do problema.** Em **153 das 657 linhas (26 companhias)**, a referência deixa de ser a mais líquida se tirarmos o seu maior pregão da janela:

- até 5%: 91 linhas;
- de 5% a 20%: 43 linhas;
- acima de 20%: 19 linhas.

Os detalhes estão em `n5_4_referencia_por_um_pregao.csv`. As companhias com mais linhas são 004782 (18), 003654 (15), 020648 (13), 012262 (12) e 017949 (11).

Em 124 linhas, a classe que muda negociou em mais meses que a referência: 81 até 5%, 30 de 5% a 20% e 13 acima de 20%. 59 delas também estão nas 153; as duas condições juntas somam 218 linhas.

## 3. Trava nova e formações

**Trava, com a lista:**

- 26 linhas entram na trava da alta e 9 entram na da queda;
- nenhuma sai.

Companhias que entram:

| Trava | Companhias (linhas) |
|---|---|
| Alta | 014451 (9), 020648 (7), 016861 (2), 017949 (2), 003654, 008192, 011070, 013854, 014397 e 014605 (1 cada) |
| Queda | 013854 (6), 003182 (3) |

**Sem a lista**, entram 32 na alta e 13 na queda. As linhas a mais são as 10 liberadas que voltam a mudar: na alta, 003204, 017949 e 020648; na queda, 005150 e 003182.

**Formações da base viva (3.094): nenhuma muda contra a N4**, nas duas tabelas. Continuam 347 mudadas e 5 na trava. O arquivo `n5_4_formacoes_que_mudam_n4_para_n5.csv` está vazio.

## 4. As correções da N3/N4

As 9 linhas do defeito da N3 e a 016497 2014-02, nas duas tabelas:

- todas as colunas das 27 classes são **idênticas** às da N4;
- as 10 linhas seguem **intocadas**.

Nessas linhas a referência continua barrada pela conferência ao centavo (a): a retirada dos 9 meses não as reabre. Ver `n5_6_correcoes_n3_n4.csv`.

## O que corrigir antes do merge

1. **A versão da regra.** `liquidez_classe.json` mudou de comportamento, mas mantém `"version": "liquidez_classe_20261209"`, e o `@documento` de cada linha cita essa versão. Convém uma versão nova, por exemplo `liquidez_classe_20261209b`, para que o fix diga qual regra o produziu.
2. **O docstring.** "738 linhas, 301 delas mudando mais de 5%" é número da N3. Pela N5 (v15.3, com a lista), são 745 linhas com classe à referência, 657 mudadas (255 mais de 5%), 35 na trava e 53 sem mudança de valor.
3. **Para decisão do pesquisador (não é defeito de código).** Em 153 linhas, a mais líquida é mais líquida por um único pregão, e depois disso a referência é um preço de 1 negócio. A CIQU é o exemplo claro: uma PNA com negócio no mês cai 43% para o preço de 1 negócio de R$ 664 na ON. Há duas regras possíveis, iguais para todas as companhias:
   - (a) aceitar como está;
   - (b) medir a mais líquida sem o maior pregão da janela, ou por dias com negócio, em vez de por volume.

   A N2 já descrevia esse risco ("trocar um preço pouco negociado por outro pouco negociado"). A decisão "Aceitar como está" o cobre; registro só a medida.

## Arquivos

- `n5_1_contagens.csv`: contagens N4 × N5.
- `n5_1_linhas_n4_para_n5.csv`: as 692 linhas que mudam de status.
- `n5_2_classes_que_passam_a_referencia.csv`: as 874 e 880 classes, com a referência e a idade dela.
- `n5_2_por_companhia_*.csv`: as faixas por companhia.
- `n5_3_*`: as leituras contra a COTAHIST e as linhas novas.
- `n5_4_formacoes_*`: as formações.
- `n5_4_referencia_por_um_pregao.csv`: o corte do pregão único.
- `n5_5_81_liberadas.csv`: as 81 liberadas.
- `n5_6_correcoes_n3_n4.csv`: as correções da N3/N4.
- `resumo_n5*.json`: os resumos.
- Scripts: `../scripts/n5_1_medir.py.txt` (com o controle), `n5_2_analisar.py.txt`, `n5_3_cortes.py.txt` e `n5_4_pregao_unico.py.txt`.
- No PC, em `C:/motor_execucoes/conferencia_20261209_k3n4/saida/parte_n5`: as classes, os mapas, o fix e os casos das duas variantes.
