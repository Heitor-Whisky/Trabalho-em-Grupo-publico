# E5ar: leituras que sobraram na fase E (só leitura, sobre a _e5aq)

## Resumo

Nada foi baixado e nada foi apagado. Para cinco dos seis casos, um documento que já está no disco decide. Só o 3 precisa de um ato para ter prova contemporânea.

| Caso | Hoje no e04 | O que os documentos dizem | Decide no disco? | Efeito no `me_documental` |
|---|---|---|---|---|
| 1. 021636 | Conversão aplicada desde o ITR de 03/2020, ou seja, em 06/2020 | Escriturador registrou 1.627.706 ON → PN em **24/03/2020** (comunicado 748234) | Sim | 03, 04 e 05/2020: −1,36%, −1,18%, −1,04% (iguais à série). Formação de 12/2019: +1,21% |
| 2. 004537 06/2020 | NA (tesouraria PN "indeterminada") | Versão 1 do ITR de 03/2020 traz tesouraria de 582.361 ON e 7.350.361 PN; a versão 2, nove dias depois, traz 23.100 e 297.600 | Sim (prova posterior: 09/07/2020) | De NA para 513.596.062,79 (série: 514.160.582,15) |
| 3. 016101 09/2024 | 89.443.291 ON (FRE 141366) | Homologação em 19/09/2024: 115.936.297 ON (FRE 142424 e ITR do 3T24) | Só com prova posterior (30/10 e 13/11/2024) | +29,6% |
| 4. 020710 12/2018 e 022799 12/2014 | Valor com a marca `tesouraria_queda_sem_ato` | Nenhum cancelamento no exercício (FRE). A "queda" é de emitidas, não de tesouraria | Sim: a marca é falso alarme | 020710: nenhum. 022799: +1,17% se contar as 131.520 ações homologadas e ainda não pagas |
| 5. 080152 | Sem valor (sem preço válido) | Divisão ON/PN diverge entre FRE e ITR em 2020. Conversão de 2022 já tratada no PR 142 | Não, mas sem efeito | Nenhum |
| 6. 011312 11 e 12/2024 | 328.544.466 ON (FRE 143542) | Integralizado com data de 28/10/2024; a DFP 2024 confirma | Sim: o e04 está certo, a série erra | Nenhum |

**Já resolvidos pela FF3 no PR 142:**
- 080152, conversão do 1T22: o fato relevante 929905 não fala da conversão. Não há valor de 12/2021 a 06/2022 por falta de preço.
- 080152, ITR do 3T21 em milhares com a espécie errada (`F2_080152_111379`).
- 021636, leituras de 2011 e 2012.
- 016101, os FRE de 2025 descartados e o aumento de 03/2025.

**Continuam abertos no PR 142:** 021636 (conversão), 016101 09/2024, 004537 ON 06/2020 e a marca de 020710 e 022799. Este relatório fecha a leitura de todos eles.

## Como rodou

- **Fonte:** só leitura, sobre a `_e5aq` (PR 143), com estes insumos:
  - o índice completo do IPE: zips anuais da CVM já no disco, em `Trabalho Fama 3 Fatores/ff3_v2_1/fontes/ipe`;
  - os trechos dos FRE do RAD (`C:/motor_execucoes/fre_versoes_rad_20261207/trechos`);
  - o texto do comunicado 748234, já baixado pela FF3 (`ff3_leituras_t`).
- **Scripts**, todos pelo `conferir` (`scripts/rodar.sh`):
  - `e5ar_casos.py`, `e5ar_linhas.py`: linhas do e04;
  - `e5ar_ipe.py`: índice do IPE, com o protocolo e se o PDF está no disco;
  - `e5ar_tes.py`: composição e tesouraria;
  - `e5ar_provas.py`: os números dos documentos;
  - `e5ar_efeitos.py`: efeito no `me_documental`.
- **Dados pessoais:** os comunicados 748234 e 929905 trazem nomes de pessoas físicas. Não publico os nomes. O script do 748234 imprime só as quantidades e a data.
- **Logs no disco, fora do commit:** a lista do índice do IPE (`log_e5ar_ipe_2.txt`, `e5ar_ipe_*.csv` e a parte IPE de `log_e5ar_casos_1.txt`) fica em `C:/motor_execucoes/fase_e_20261214/e5ar`. Não a publiquei porque os assuntos podem trazer nomes. Os protocolos que importam estão abaixo.

## 1. 021636: conversão de ON em PN

- **O que o e04 usa:**
  - de 11/2018 a 05/2020, o FRE 77949 (27/09/2018), com 32.980.224 ON e 8.739.500 PN depois do grupamento;
  - em 06/2020, o ITR de 03/2020 (94407, entregue em 29/06/2020), com 31.352.518 ON e 10.367.206 PN;
  - na formação de 12/2019, também o ITR de 03/2020 (31.352.518 e 10.367.206).
- **O documento:** o comunicado 748234 (entregue em 25/03/2020, já no disco) descreve uma sequência:
  - o fundo controlador foi liquidado e as ações foram distribuídas aos cotistas;
  - parte delas saiu do acordo de acionistas;
  - dois acionistas converteram 1.627.706 ON em PN;
  - o escriturador informou "no dia 24 de março de 2020" que registrou as movimentações.
- **Depois da conversão:** 31.352.518 ON e 10.367.206 PN, num total de 41.719.724. É o total do FRE de 2018, que portanto vale até 23/03/2020.
- **Conclusão:** a conversão não aconteceu "entre 22/11/2018 e 31/03/2020", e sim em 24/03/2020. De 11/2018 a 02/2020 o e04 está certo.
- **O que erra:**
  - 03, 04 e 05/2020 ainda contam ON e PN de antes;
  - a formação de 12/2019 (d = 30/12/2019) conta as de depois.
- **Efeito:**

| Linha | Hoje | Pelo documento | Efeito | Série |
|---|---|---|---|---|
| 2020-03 mensal | 151.277.956,36 | 149.227.046,80 | −1,36% | 149.227.046,80 |
| 2020-04 mensal | 105.166.840,32 | 103.929.783,76 | −1,18% | 103.929.783,76 |
| 2020-05 mensal | 97.212.031,04 | 96.202.853,32 | −1,04% | 96.202.853,32 |
| 2019-12 formação | 199.095.916,48 | 201.504.921,36 | +1,21% | 201.505.767,19 |

- **Limite inferior da data:**
  - a camada não tem a composição de 31/12/2019: a DFP 2019 (754665) está no índice, mas não em `cvm_composicao`;
  - o limite vem do próprio comunicado, pela ordem dos atos e pela data do registro.
- **Downloads:** nenhum.

## 2. 004537 ON, 06/2020

- **O que o e04 usa:** emitidas do FRE 94077 (17/06/2020: 8.174.413 ON e 11.926.570 PN). A tesouraria vem da versão 1 do ITR de 03/2020 (94518, entregue em 30/06/2020): 582.361 ON e 7.350.361 PN.
  - A tesouraria PN é 61,6% das emitidas e fica `indeterminada_acima_de_10pct_sem_documento_que_confirme`, então a linha fica NA.
  - A ON entraria com circulação de 7.592.052.
- **Documento vizinho, no disco:** a versão 2 do mesmo ITR (94671, entregue em 09/07/2020) traz 23.100 ON e 297.600 PN.
  - A camada já liga as duas: `acoes_docs_errata_reapresentacao`, com `errata_tesouraria` verdadeiro.
  - O mesmo saldo aparece na DFP 2019 (91592), no ITR de 06/2020 (96235) e no ITR de 09/2020, todos com 23.100 e 297.600.
- **Efeito:**
  - Com a versão 2, a linha passa de NA para 513.596.062,79; a série dá 514.160.582,15.
  - Só a ON, com a tesouraria da versão 2: circulação de 8.151.313 em vez de 7.592.052 (+7,4% na ON).
- **Decide no disco?** Sim. A prova é posterior a d (09/07 > 30/06), então é questão de regra, não de documento. É a mesma da E5ac ("Corrigir, com a data da prova").
- **Downloads:** nenhum.

## 3. 016101, 09/2024

- **O que o e04 usa:** o FRE 141366 (22/08/2024), com integralizado de 89.443.291 ON e data de 03/06/2024. A linha dá 199.458.538,93.
- **Documentos no disco, todos posteriores a 30/09/2024:**
  - o FRE 142424 (entregue em 30/10/2024), quadro 17.1 com integralizado, subscrito e emitido de 115.936.297 ON, todos com data de 19/09/2024;
  - o ITR do 3T24 (entregue em 13/11/2024), com posição em 30/09/2024 de 115.936 mil ON e tesouraria de 32.913 (a mesma quantidade, em ações, que o FRE 142849 traz).
- **No índice do IPE:** ata do conselho de 19/09/2024, "Homologação do Aumento de Capital Social da Companhia" (1283905), e aviso aos acionistas de mesma data (1283907, versão 2 em 1284554).
- **Efeito:**
  - com 115.936.297 ON: 258.537.942,31 (+29,6%);
  - com a tesouraria do ITR do 3T24: 258.464.546,32 (+29,6%);
  - a série dá 185.141.290, porque usa 83,0 milhões de ações em todo o período.
- **Decide no disco?** Só com prova posterior. A prova contemporânea é a ata 1283905, entregue em 19/09/2024, antes de d.
- **Downloads:** a ata **1283905**.

## 4. 020710 (formação de 12/2018) e 022799 (formação de 12/2014): a marca de tesouraria

- **De onde vem a marca:** `defasagem_das_emitidas` compara as emitidas da linha com as do documento da tesouraria. Se a diferença é negativa e cabe na tesouraria, sem cancelamento curado, marca `tesouraria_queda_sem_ato`.
- **020710:**
  - A linha tira as emitidas do FRE 79806 (19/12/2018): 38.074.958 ON, de 18/12/2018.
  - A tesouraria vem do FRE 85152 (26/06/2019), que traz o capital de 14/06/2019: 38.990.248 ON.
  - A diferença de 915.290 cabe nas 1.218.772 em tesouraria, e a marca acende.
  - Mas as 915.290 são ações novas de 2019 (exercícios de bônus homologados em 16/01, 05/02, 15/03, 16/04 e 14/05/2019, no índice do IPE), não um cancelamento.
  - O item 19 do FRE 85152 mostra a tesouraria de 2018 sem aquisição nem cancelamento: 1.218.772 no início e no fim.
  - **Falso alarme, sem efeito.**
- **022799:**
  - A linha tira as emitidas do integralizado do FRE 45818 (06/04/2015): 11.655.683 ON.
  - O FRE da tesouraria (48531, 08/06/2015) traz 11.787.203 nos três blocos.
  - A diferença de 131.520 é o aumento de 30/08/2013 ("verificação da subscrição integral", RCA no índice): ações subscritas e homologadas, ainda não pagas em 04/2015.
  - O item 19 do FRE 48531 mostra a tesouraria de 2014: 0 no início, 432.300 compradas, nenhum cancelamento, 432.300 no fim. A tesouraria está certa e a marca é falso alarme.
  - Pela decisão de 11/12/2026 (a ação conta desde a homologação, paga ou não), as emitidas seriam 11.787.203. Com elas, a formação vai de 95.959.924,65 para 97.084.420,65 (+1,17%).
  - As linhas mensais de 2014-05 a 2015-03 usam o mesmo 11.655.683.
- **Downloads:** nenhum.

## 5. 080152

- **Conversão de PN em ON no 1T22:** já resolvida pelo PR 142.
  - O fato relevante 929905 trata da mudança do grupo de controle, não da conversão.
  - A DFP 2021 traz 938.223 ON e 1.876.444 PN, e o ITR de 03/2022, 2.814.666 ON e 1 PN.
  - As linhas não têm valor por falta de preço válido.
- **Divisão ON/PN de 03 a 10/2020:** os documentos divergem.
  - O FRE 92013 (30/03/2020) e os seguintes põem as 2.814.667 ações todas na PN, e o e04 as estima como 1/3 PNA e 2/3 PNB.
  - Os ITR de 03 e 06/2020 põem tudo na ON (2.814.666 e 0).
  - Do ITR de 09/2020 em diante: 938.223 ON e 1.876.444 PN.
  - Não há preço válido em nenhuma dessas linhas (`classe_sem_preco_valida`), então o efeito no valor é nenhum.
- **O ato que decidiria:** a ata da AGE do grupamento de 18/03/2020 (746529). Prioridade baixa, fora da lista.

## 6. 011312, 11 e 12/2024

- **O que o e04 usa:** FRE 143542 (26/11/2024) em 11/2024 e FRE 143937 (20/12/2024) em 12/2024. Os dois trazem integralizado, subscrito e emitido de 328.544.466 ON e 1.577.272 PN, com data de 28/10/2024.
- **O que confirma:**
  - a DFP 2024 traz 328.544 mil ON em 31/12/2024;
  - o ITR do 3T24 (30/09/2024) ainda traz 64.453 mil;
  - no índice do IPE: fato relevante "Homologação do Aumento de Capital" de 28/10/2024 (1295400) e ata do conselho de 28/10/2024 (1297911, entregue em 04/11/2024).
- **Conclusão:** o aumento já existia em 29/11 e em 30/12/2024. **O e04 está certo; a série erra:** 109.163.090 e 91.722.104, contra 531.786.279,76 e 445.669.025,16.
- **Observação sobre 10/2024**, fora do pedido: d = 31/10/2024 cai depois de 28/10.
  - Com as 328,5 milhões de ON, a linha iria de 277.630.819,98 para 1.463.401.044,34.
  - Mas o FRE só saiu em 26/11. O índice mostra a anuência prévia da ANATEL (04/11) e o "Cumprimento das Condicionantes Anatel para Aumento de Capital" (08/11). O preço cai de R$ 4,49 (31/10) para R$ 1,60 (29/11).
  - Tudo indica que as ações novas não existiam em 31/10. Quem diria a data de emissão é o fato relevante 1295400. Não entra na lista, porque o e04 hoje não muda 10/2024.

## Lista única de downloads

| Protocolo | Companhia | Entrega | Assunto | Para quê |
|---|---|---|---|---|
| 1283905 | 016101 | 19/09/2024 | Ata do conselho: "Homologação do Aumento de Capital Social da Companhia" | Prova contemporânea (antes de 30/09/2024) das 115.936.297 ON de 09/2024 |

**Opcionais, sem efeito no valor hoje:**
- 1295400 (011312, 28/10/2024, fato relevante da homologação), para a data das ações novas em 10/2024;
- 746529 (080152, 18/03/2020, ata da AGE do grupamento), para a divisão ON/PN de 2020.

## Arquivos

- `scripts/`: `e5ar_casos.py`, `e5ar_linhas.py`, `e5ar_ipe.py`, `e5ar_tes.py`, `e5ar_provas.py`, `e5ar_efeitos.py`, `rodar.sh`.
- `saidas/`:
  - `e5ar_efeitos.csv`: efeito por linha;
  - `e5ar_<cvm>_e04.csv`: linhas do e04 nas janelas de cada caso.
- `logs/`: `log_e5ar_provas_1.txt` (os números dos documentos), `log_e5ar_efeitos_2.txt`, `log_e5ar_linhas_1.txt` e `log_rodadas.txt`.
