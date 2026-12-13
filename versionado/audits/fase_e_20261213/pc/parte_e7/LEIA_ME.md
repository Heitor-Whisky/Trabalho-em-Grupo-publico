# E7: linhas da trava de liquidez sem prova (13/12/2026)

Conferência feita no PC sobre o master be0ddb4d (branch `claude/fase-e-medicoes-20261213`, merge caa60880). É só leitura: nada foi gravado em `versionado/live`. As propostas abaixo são para a nuvem levar ao registro por PR.

## O que é a trava, em português simples

Uma companhia com duas classes de ação (ON e PN) tem o valor de mercado calculado classe a classe: quantidade × preço. Quando uma das classes quase não negocia, o preço dela é velho ou fora de mercado. A regra de liquidez (`liquidez_classe_20261211b`) troca esse preço pelo da classe mais líquida, mas só quando há prova de três coisas:

- as classes têm a mesma base por ação, sem múltiplo entre elas;
- a quantidade da linha está num documento;
- a classe de referência negociou no mês.

Sem essa prova, a regra "trava": a linha fica como está e entra numa lista. A E7 pegou essa lista no master atual e procurou documento para cada linha.

## Passo 1: a lista atual (`trava_e7.csv`, `e7_1_resultado.json`)

`scripts/e7_1_trava.py` roda `medir` e `decisoes` de `marketdata/live/liquidez_classe.py` com as conferidas e as units do master, nas duas tabelas. Usa as COTAHIST de 2009 a 2026, com o sha256 de cada zip em `e7_1_resultado.json`.

| tabela | trava (mensal) | já em erro_provado | sem prova |
|---|---:|---:|---:|
| v15.3 | 77 | 37 | 40 |
| 2.24 bruta | 79 | 37 | 42 |

A união dá **42 linhas sem prova**. Contra as 45 da P10:

- **saíram 11:**
  - 008427, 9 linhas, liberadas na Q1;
  - 008605, 2016-05 e 2016-06.
- **entraram 8:**
  - 006505 2015-07..09 (unit VVAR11);
  - 017973 2012-05..09 (unit KROT11).
  As duas units entraram no registro depois da P10.

Duas notas sobre o pedido:

- **As 10 linhas da RNEW de 2016-17 não estão na lista.** As 15 linhas da RNEW na trava já estão em `erro_provado.csv`, camadas `conferencia_p12b_20261211` e `conferencia_q1_20261211`.
- **As linhas de 2010 são 5, não 6:** 005207 ×3, 006629 2010-11 e 012262 2010-10.

`historico_e7.csv` (de `scripts/e7_2_historico.py`) junta cada linha ao que a O3, a O4, a O4b e a P10 já disseram dela.

## Passo 2: documentos

**FRE dos dados abertos.** `scripts/e7_3_fre.py` lê os FREs de 2010 a 2026 em `C:/motor_execucoes/fre_capital_20261207`: direito, capital, classes, desdobramentos e aumentos. O sha256 de cada zip vai em cada entrada da proposta.

**Achado:**
- O FRE 2010 v1 existe nos dados abertos para a Döhler (ID 1340), a Hércules (1598), a 012262 (2803) e a 011215 (5467).
- A coleta do RAD da P10 não tinha esses FREs, por isso as linhas ficaram sem FRE.

**COTAHIST de 2009** (`meses_2010_e7.csv`, `scripts/meses2010.py`, `scripts/fatcot.py`):
- Para as linhas de 2010, conta os meses negociados nos 11 anteriores, lê o fator de cotação (FATCOT) e procura marcadores de evento (ESPECI).
- Resultado: FATCOT = 1 nas seis séries. Só há ED e EJ (proventos) na DOHL4, e nenhum EG, EB, EX ou EC.

**RAD baixado nesta parte** (`registro_downloads_e7.txt`, com o sha256 de cada arquivo; pasta `C:/motor_execucoes/provas_e678_20261213`):
- os ITRs da Kroton de 1T12, 2T12 e 3T12 (IDs 17510, 20209 e 22204): a nota 28 dá a quantidade fora da tesouraria em unidades;
- três avisos e uma ata da Cemat (014605) de 2014.

## Passo 3: classificação (`classificacao_e7.csv`, uma linha por linha da trava)

`scripts/e7_4_classificar.py` escreve cada decisão com o critério e o motivo.

| resultado | linhas |
|---|---:|
| prova | 6 |
| prova com ressalva | 2 |
| desmente (>= 0,01%) | 3 |
| desmente (< 0,01%) | 17 |
| sem prova | 14 |
| **total** | **42** |

### Prova: `proposta_liquidez_conferida_e7.json`, chave `conferidas` (formato da O3/O4)

O critério é o "FRE de qualquer data" (cartão de 09/12/2026), com os critérios a–h.

| linha | documento | o que prova |
|---|---|---|
| 005207 2010-09, 10, 11 | FRE 2010 v1 (1340), recebido em 30/06/2010 | PN com dividendo 10% maior, sem múltiplo; 3.631.188 ON e 1.411.831 PN, iguais à linha |
| 006629 2010-11 | FRE 2010 v1 (1598) | ON e PNA com o mesmo mínimo de 25%; 5.135.950 ON e 10.164.050 PN |
| 012262 2010-10 | FRE 2010 v1 (2803) | PN com dividendo 10% maior; 336.676.262 ON e 207.125.185 PN. A PN tem 7 meses, abaixo de 9, e vale como referência pela decisão de 09/12 |
| 011215 2011-03 | FRE 2010 v1 (5467), recebido em 23/03/2011 | PNA, PNB e PNC com a mesma prioridade; quantidades iguais à linha |

### Prova com ressalva: chave `com_ressalva`, que `ler_conferidas` não lê

**012696 (Sansuy) 2026-10 e 2026-11.**
- **Direito:** o FRE 2022 v4 (126899).
- **Quantidade:** o FRE 2026 v3 (160168) dá a mesma ON e a mesma PN total que a linha. Mas a linha divide PNA e PNB por estimativa (4.884.050 e 174.430), e o FRE dá 5.052.280 e 6.200.
- A divisão não muda o valor, porque a PNB não tem série e fica com o preço da PNA. É o mesmo caso da O4 em 012696 2020-11.
- Só vale se o pesquisador aceitar a soma das preferenciais.

### Desmente, 0,01% ou mais: `erro_provado_proposto_e7.csv`, camada `conferencia_e7_20261213`

`depois` = quantidade do documento × preço da linha, classe a classe.

| linha | antes | depois | variação | documento |
|---|---:|---:|---:|---|
| 017973 2012-09 | 2.583.031.259,82 | 2.943.672.031,08 | +13,96% | ITR 3T12 (22204), nota 28. A linha tem o capital de março com a tesouraria de 2009; o ITR dá 364.051.857 ON e 572.929.932 PN depois da AGE de 28/09/2012, que é o ato pela regra A |
| 007544 2026-08 | 17.728.950,00 | 17.733.844,05 | +0,0276% | FRE 157549 (P10, revisto) |
| 008427 2024-03 | 30.721.100,00 | 30.717.300,00 | −0,0124% | FRE 133483 (P10, revisto) |

### Desmente, abaixo de 0,01%: `erro_provado_menor_que_0_01_e7.csv`, à parte

Na mesma camada e no mesmo formato:

| companhia | linhas | variação | origem |
|---|---|---|---|
| 006505 | 2015-07, 08, 09 | +0,0037% | FRE 2018 v19, aumento homologado pelo conselho em 27/07/2015 (regra A) |
| 011215 | 2011-04 | +0,0001% | O3 |
| 014362 | 2020-10 a 2021-02 (5 linhas) | — | P10 |
| 014869 | 2020-05 | 0% | só a divisão PNA/PNB |
| 016993 | 2024-03 e 2025-08, 09, 10 | — | — |
| 017949 | 2020-08 e 2020-09 | — | — |
| 017973 | 2012-06 | −0,0085% | ITR 2T12 |

As propostas da P10 e da O3 foram revistas: o antes delas é igual ao me_documental atual nas duas tabelas.

`datas_prova_e7.csv` dá a data da prova de cada uma, que é a data do último documento citado.

### Sem prova, com causa (14)

| causa | linhas |
|---|---|
| b2: a referência não negociou no mês nem no anterior | 013854 2023-05 e 2023-08, 014451 2016-05, 020648 2012-08 |
| quantidade reconstruída, sem documento no fim do mês (o ITR é trimestral e a tesouraria muda) | 017973 2012-05, 07, 08 |
| evento no mês: a trava acerta | 008192 2015-04 |
| PNA/PNB estimadas contra tesouraria indivisa | 010880 2026-03 |
| espera a decisão dos cenários da O4b; ITR em milhares não prova a unidade | 011223 2024-02 |
| sem documento do direito da PN | 014397 2011-04 (Wiest) |
| conflito pequeno entre documentos | 014451 2017-09, 016993 2025-07 |
| a data do ato do aumento não se decide entre a AGE de 11/06, com AFAC, e o aviso de conclusão de 16/07/2014 | 014605 2014-06 (Cemat) |

Nota sobre 007544 2026-08: a linha também é b2 (a PN não negocia desde 02/06/2026), então não se libera; mas a quantidade é desmentida em 0,0276%, e ela fica na classificação como "desmente".

## Passo 4: validação com os leitores do master (`validacao_e7.json`)

`scripts/e7_5_validar.py` roda por `python -m marketdata conferir --teto 4`: pico de 1,55 GB, 81 s. Usa uma cópia das regras em `<saida>/regras_rascunho`.

**Leitores:**
- `validar_erro_provado` passa:
  - nas 3 propostas, sozinhas e junto com as 830 do registro (833);
  - nas 17 menores (847);
  - em todas juntas.
- Nenhuma chave das propostas já está no registro.
- `ler_conferidas`: 174 no master; 180 com as conferidas; 182 com as de ressalva.

**Efeito na trava** (linhas mensais; "sem prova" = trava fora do erro_provado do master):

| cenário | v15.3: trava / sem prova | 2.24 bruta: trava / sem prova |
|---|---:|---:|
| master | 77 / 40 | 79 / 42 |
| + conferidas | 71 / 34 | 73 / 36 |
| + erro provado (>= 0,01%) | 68 / 31 | 70 / 33 |
| + as menores | 51 / 14 | 53 / 16 |
| + ressalva | 49 / 12 | 51 / 14 |

As 14 que sobram sem prova no último cenário, na 2.24 bruta, são em número as 14 da tabela "sem prova".

**Valores que a liberação muda** (antes → depois, na regra):

| linha | antes | depois |
|---|---:|---:|
| 005207 2010-09 | 143.119.058 | 173.984.156 |
| 005207 2010-10 | 146.493.334 | 186.036.971 |
| 005207 2010-11 | 146.634.517 | 186.541.273 |
| 006629 2010-11 | 46.372.906 | 7.956.000 |
| 011215 2011-03 | 2.186.192 | 3.096.002 |
| 012262 2010-10 | 807.393.682 | 1.006.032.677 |
| 012696 2026-10 e 2026-11 (com ressalva) | 37.617.824 | 17.284.736 |

A queda da Hércules vem da ON. Ela negociou 21 vezes no mês a 8,00, contra 0,52 da PN. Com a mesma base por ação, a regra põe a ON ao preço da PN.

## Reproduzir

Pasta de saída `C:/motor_execucoes/fase_e_20261213/e7`. Rode na raiz do worktree, nesta ordem:

```
python -m marketdata conferir --esperar --teto 4 versionado/audits/fase_e_20261213/pc/parte_e7/scripts/e7_1_trava.py <saida>
python versionado/audits/fase_e_20261213/pc/parte_e7/scripts/e7_2_historico.py <saida>
python -I -X utf8 versionado/audits/fase_e_20261213/pc/parte_e7/scripts/e7_3_fre.py <saida> <códigos>
python versionado/audits/fase_e_20261213/pc/parte_e7/scripts/e7_4_classificar.py <saida>
python -m marketdata conferir --esperar --teto 4 versionado/audits/fase_e_20261213/pc/parte_e7/scripts/e7_5_validar.py <saida>
```

`fre_e7.json` e `fre_e7.txt` (1,4 MB e 1 MB) ficam só na pasta de saída: o passo 3 os refaz.
