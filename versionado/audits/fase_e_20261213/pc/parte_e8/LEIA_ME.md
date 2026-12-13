# E8: saltos de preço com a mesma quantidade (13/12/2026)

Base: master be0ddb4d. Este trabalho só lê; nada foi gravado em `versionado/live`. Os casos vêm da varredura de 11/12 (PENDENCIAS, item 5).

Para cada caso li:

- as linhas das duas tabelas (v15.3 e 2.24 bruta);
- os pregões da COTAHIST, lote padrão e fracionário, com ESPECI e FATCOT;
- o FRE dos dados abertos (17.2 e 17.3);
- o IPE, e os documentos do RAD que faltavam.

## Causa de cada caso (`casos_e8.csv`)

| caso | causa | resultado |
|---|---|---|
| 004693 2021-01 (Oderich) | Mercado raso real. O preço anterior, 11,51, vinha carregado de 08/12/2017. O fracionário confirma o preço novo, com 1.767 negócios a 130–190 em fev/2021. | sem erro |
| 003549 2017-02 (Schlosser) | Preço carregado de 06/03/2012 (3,62). A negociação volta em 02/2017, a 0,40, com a companhia em recuperação judicial. A quantidade bate com o estatuto de 25/11/2016 (IPE 539336). | sem erro |
| 005983 2017-01 (Fiação São José) | A quantidade da linha é o capital em R$ mil lido como número de ações: 27.038 ações, contra 4.500.000 ON e 9.000.000 PN no estatuto de 09/09/2011 (IPE 539439). | erro provado |
| 008605 2015 (MTIG4F) | O grupamento de 50:1 (AGE de 29/04/2015, com o marcador EG em 29/05) foi aplicado no mês certo. A queda de 2015-12 é a regra de liquidez pondo a ON ao preço da PN. | sem erro |
| 019569 2025-06 a 2025-10 (GOL) | O aumento de capital da RCA de 06/06/2025 (Chapter 11) não entrou na quantidade, que só muda em 2025-11. | erro provado; 2025-06 fica para decisão |
| 021440 2023-03 (Veste) | A P8 corrigiu os meses vizinhos e deixou 2023-03 de fora. | erro provado (1 linha) |
| 024961 2025-10 (Ambipar) | Queda real: 297 mil negócios no mês, em recuperação judicial. A bonificação de 10:1 está aplicada. | sem erro |

Na GOL, "documento só de 02/03/2026" é o FRE 2025 v11, a única versão que ficou nos dados abertos. A quantidade já está provada antes, pela RCA de 06/06/2025 e pelo ITR 2T25, entregue em 15/08/2025.

## Propostas (camada `conferencia_e8_20261213`; validação em `validacao_e8.json`)

**Regra do valor corrigido (`depois`).** É a quantidade do documento vezes o preço de cada classe na linha. Quando a linha não traz o preço de uma classe, usa-se o preço que ela usou:

- na 2.24 bruta, o da classe mais líquida;
- na v15.3 da GOL, o da PN dividido por 35, que é a razão de direitos econômicos da ON.

**`erro_provado_proposto_e8.csv`: 78 linhas.**

- **São José: 73 linhas mensais.**
  - De 2011-09 a 2017-04 são 68 linhas, com 13.500.000 ações vezes o preço da linha. Por exemplo, 2016-10 passa de 12.167 para 6.075.000.
  - De 2011-04 a 2011-08 são 5 linhas que vão para NA. A quantidade delas está desmentida pelos negócios (13,7 milhões de SJOS4 negociadas em 08/2010), mas nenhum documento dá a quantidade antes da ata de 09/09/2011.
- **GOL: 4 linhas, de 2025-07 a 2025-10,** com 8.196.784.980.878 ON (já sem a tesouraria do ITR 2T25) e 969.160.400.803 PN. Na 2.24 bruta, o valor passa de cerca de R$ 16–21 milhões para R$ 47–60 bilhões, em linha com 2025-11 (R$ 47,3 bilhões).
- **Veste: 1 linha, 2023-03,** de 1,10 para 1,81 bilhão (113.426.924 ON × 16,00). O documento é o mesmo da linha de 2023-04 da P8.

**`erro_provado_dezembro_proposto_e8.csv`: 7 linhas da São José.**
- 2016-12 tem valor, porque o estatuto foi entregue em 28/11/2016, antes de 30/06 do ano seguinte.
- De 2010-12 a 2015-12 as linhas vão para NA: a regra de dezembro exige documento entregue até 30/06 do ano seguinte, e não há.
- Essas entradas vencem a herança automática da correção mensal.

**`datas_prova_e8.csv`:** a data da prova de cada linha, que é a data do último documento citado.

**`gol_tabela_v15_3_e8.csv`.** O valor anterior (`antes`) da GOL não é o mesmo nas duas tabelas, porque a v15.3 põe a ON a 1/35 do preço da PN. O arquivo traz as mesmas 5 linhas calculadas na v15.3: de R$ 6,1 a 7,9 bilhões em julho–outubro e R$ 171 bilhões em junho. A proposta principal segue a 2.24 bruta. Qual tabela vai ao registro é escolha do PR.

**Validação.** O leitor do master (`validar_erro_provado`) aceita todas as propostas, sozinhas e somadas ao registro:

| arquivo | resultado somado ao registro |
|---|---|
| mensal | 908 linhas |
| dezembro | 25 linhas |
| decisão da GOL | 831 linhas |

Nenhuma chave das propostas já está no registro.

## GOL em 2025-06: decidido (`decisao_gol_2025_06_e8.csv` fica só como registro da medição)

**Decisão do pesquisador de 13/12/2026, 23:26 UTC (cartão "Contar desde a entrega").** No mês cujo preço é de antes da entrega das ações novas ao mercado, vale a quantidade antiga. A regra A (desde o ato) vale a partir da entrega. A GOL 2025-06 fica como está (R$ 455 mi), e a linha de `decisao_gol_2025_06_e8.csv` não vai ao registro. As linhas de 2025-07 a 10 esperam a E9f: qual tabela é a linha-base e qual o preço da ON. A varredura da regra nas outras linhas é a E9e.

### A medição que levou à decisão

O valor de R$ 1,3 trilhão de 2025-06 é a quantidade nova vezes um preço de antes da entrega das ações novas. Os números do mercado mostram isso:

- **Junho.** O GOLL54 (FATCOT 1000) fechou junho a 142,00 por lote de mil, ou seja, R$ 0,142 por ação. O volume conferido é de 32,3 milhões de ações e R$ 4,8 milhões em 30/06. É o mercado da base antiga, de 3,2 bilhões de ações.
- **Julho.** As 9,16 trilhões de ações novas existem desde 06/06 pela ata, mas só chegaram ao pregão depois do fim da preferência, em 14/07. Em 15/07 o volume passa de 1 bilhão de ações e o preço cai de 25,00 para 9,64 por mil. Fecha julho a 6,55.

Pela regra A, as ações contam desde o ato. Com o preço da linha, o valor de 2025-06 fica em R$ 1,3 trilhão (0,142 × 9,17 trilhões). A quantidade antiga dá R$ 455 milhões, que é o valor de hoje. As opções, iguais para todas as companhias:

1. contar as ações desde o ato, com o preço da linha (R$ 1,3 trilhão);
2. contar desde a entrega ao mercado quando o preço do mês é de antes dela (a linha fica com R$ 455 milhões);
3. NA no mês em que o preço e a quantidade não estão na mesma base.

## Documentos baixados (`registro_downloads_e8.txt`)

Ficam em `C:/motor_execucoes/provas_e678_20261213`, todos com sha256, lidos com `python -I` ou por imagem:

- GOL: RCA de 06/06/2025 (IPE 1387960), aviso aos acionistas de 06/06 e FR de 16/07/2025;
- estatuto da Schlosser (IPE 539336);
- ata e estatuto da São José (IPE 539439), PDF escaneado lido por imagem.

Os dados abertos usados são o ITR 2025 da safra 20261207 (sha 6df2922b…) e o FRE de `C:/motor_execucoes/fre_capital_20261207`.

## Reproduzir

Rode na raiz do worktree, com `<saida>` = `C:/motor_execucoes/fase_e_20261213/e8`:

```
python versionado/audits/fase_e_20261213/pc/parte_e8/scripts/e8_1_linhas.py <saida>
python -I -X utf8 versionado/audits/fase_e_20261213/pc/parte_e8/scripts/e8_2_cotahist.py C:/motor_execucoes/cotahist_20261208 <saida>
python -I -X utf8 versionado/audits/fase_e_20261213/pc/parte_e7/scripts/e7_3_fre.py <saida>/fre 008605 004693 003549 005983 021440 019569 024961
python versionado/audits/fase_e_20261213/pc/parte_e8/scripts/e8_3_propostas.py <saida>
python -m marketdata conferir --esperar --teto 4 versionado/audits/fase_e_20261213/pc/parte_e8/scripts/e8_4_validar.py <saida>
```
