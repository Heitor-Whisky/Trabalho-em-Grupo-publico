# Receita TTM de 011207 e 022012: prova por célula (05/12/2026)

## Base, fontes e arquivos

- **Base lida:** latest `capunica_base`, cujo painel é igual ao da rodada3. A trilha vem de `C:/motor_execucoes/vivo_rodada3/{pit,restated}/reintegrado/analytical_long.parquet`.
- **`quebras_excecoes.json`:** não foi editado. Este documento só propõe as entradas.
- **Documentos:** 16 pacotes do RAD, gravados em `C:/motor_execucoes/docs_011207_022012_20261205`. O registro e o sha256 de cada um estão em `fontes.json`.
  - O texto foi extraído com `pdftotext` (`textos.py`), e todo o Python que leu os pacotes rodou com `python -I`.
  - O ITR 3T11 (12833) veio do pacote baixado em 29/11 (`receita_apresentacao_20261129/conferencia_50pct_20261130/documentos/011207/12833.zip`).
  - Nada baixado foi executado.
- **Arquivos desta pasta:**
  - `trilha_revenue_ttm.csv` (gerado por `trilha.py`): uma linha por rota e uma por conta usada. Traz visão, alvo, flag consolidated, status, reasons, rota (soma dos quatro trimestres, rota do acumulado, derivação rejeitada), valor da rota, escopo da conta, document_id, período e valor.
  - `quebras_011207_022012.csv`: as quebras de `quebras_receita.csv` das duas companhias.
  - `contas_3_01_entradas.csv` (gerado por `contas.py`): as contas 3.01, 3.02 e 3.03 das entradas nas duas visões.
- **Unidade:** valores em R$ mil, salvo indicação. Em `proven_value`, o campo `value` vai em R$.

## Resumo: as seis células vazias pela trava de quebra

| Visão | Célula | Alvo `consolidated` | Regra proposta | Valor (R$) | known_at |
|---|---|---|---|---|---|
| PIT | 011207 2013-09-30 | true | proven_value | 9.178.000 | 2014-04-04 |
| PIT | 022012 2013-09-30 | false | proven_value | 809.724.000 | 2013-11-06 |
| PIT | 022012 2018-09-30 | false | proven_value | 306.832.000 | 2018-11-07 |
| PIT | 022012 2019-06-30 | true | proven_value | 314.674.000 | 2019-08-14 |
| Reapresentada | 011207 2011-09-30 | false | proven_value | 101.655.000 | 2013-04-16 |
| Reapresentada | 011207 2013-09-30 | true | proven_value | 9.178.000 | 2014-11-14 |

**Por que proven_value e não keep_sum, mesmo quando a soma bate:**
- Nas seis células, a rota da soma tem outro motivo de rejeição além da trava de quebra. São eles: `incompatible_comparative_accounting_basis`, `accounting_basis_unproven_after_restatement` ou `account_period_not_available_at_cutoff`.
- keep_sum só tira a trava, então a célula continuaria NA.
- Em todas as seis, a rota do acumulado fecha com contas de documento, e esse é o valor proposto. Onde existe soma calculada, ela fica a menos de R$ 2 mil dele, diferença de arredondamento.

**Ressalva:** em 022012 2013-09 e 2018-09, o valor anual na base nova é **construído**: a conta 3.01 mais (ou menos) o valor de uma nota explicativa do mesmo documento. Ele não sai de uma conta reportada já reapresentada. Nos dois casos, a DFP seguinte reapresentou exatamente esse número. Se a regra de 29/11 aceitar só contas 3.01 reportadas, essas duas células ficam **empty**.

A 011207 PIT 2011-09-30 também está vazia, mas por outra causa (`valid_ttm_routes_disagree`, sem a trava de quebra). Está fora das seis células. O mecanismo é o mesmo da seção abaixo.

---

## 011207 (Tecnosolo Engenharia, "empresa falida")

**Mecanismo: o trimestre zerado é uma coluna que não existe.**
- Os ITRs da Tecnosolo de 2T11, 3T11, 2T13 e 3T13 trazem a DRE com duas colunas apenas: "Acumulado do Atual Exercício" e "Acumulado do Exercício Anterior". Não há coluna do trimestre. Conferi no texto de 12833, 36118 e 36120.
- Os dados abertos registram o trimestre como 0, enquanto o acumulado sobe: 1T13 1.129 → 1S13 2.191 → 9M13 8.159 (individual).
- Não é receita zero, nem mudança de apresentação. Os trimestres verdadeiros aparecem nos comparativos dos ITRs do ano seguinte:
  - 2T13 = 1.061 (ITR 2T14, 40790);
  - 3T13 = 5.968 individual e 6.033 consolidado (ITR 3T14, 42682);
  - 2T11 = 23.289 (ITR 2T12, 26034);
  - 3T11 = 25.164 (ITR 3T12, 26129).
- As quebras de `quebras_receita.csv` que atingem essas células: 2011-06 (11054), 2011-09 (12833), 2013-06 (36118) e 2013-09 (36120), todas com direto = 0.

**Início do consolidado.**
- A nota 26 do ITR 3T13 diz que a subsidiária integral Tecnosolo Serviços de Engenharia foi constituída em 16/09/2013. A nota 33 diz que o resultado da controladora é igual ao consolidado.
- Antes disso não havia controlada, logo o consolidado de 2012 é igual ao individual. O próprio ITR 3T13 mostra o consolidado de 9M12 = 15.710, igual ao individual. A DFP 2013 v2 (36136) mostra o consolidado de 2012 = 16.663, igual ao individual.

### PIT 011207 2013-09-30 (alvo consolidado; observação ITR 3T13 36120, entregue em 2014-04-04 19:17)

**Trilha no PIT:**
- Rota do acumulado: `account_period_not_available_at_cutoff`, porque o anual 2012 não está disponível no corte.
- Soma: 4T12 953 (individual) + 1T13 1.129 (individual) + 2T13 0 (individual) + 3T13 0 (consolidado) = 2.082, com os zeros de coluna inexistente.

**Por que o anual 2012 "não estava disponível":**
- A DFP 2012 v1 (36116) foi entregue em **2014-04-04 18:44**, 33 minutos antes do ITR 3T13.
- Os dados abertos só guardam a v2 (36134, de 2014-04-07), e por isso a entrada do PIT não a tem.
- A v1 e a v2 têm o mesmo texto. A única diferença é a unidade da composição do capital (Unidades contra Mil). Nas duas, a conta 3.01 de 2012 = 16.663.

**Regra: proven_value**
- **Valor:** R$ 9.178.000 = 16.663 + 8.225 − 15.710.
- **Contas e documentos:**

  | Documento | Conta | Período | Escopo | Valor |
  |---|---|---|---|---|
  | DFP 2012 v1 36116 | 3.01 | 2012 | individual (= consolidado, sem controlada) | 16.663 |
  | ITR 3T13 36120 | 3.01 | 9M13 | consolidado | 8.225 |
  | ITR 3T13 36120 | 3.01 | 9M12 | consolidado | 15.710 |

- **known_at:** 2014-04-04.
- **Conferência:** pelos trimestres verdadeiros, 953 + 1.129 + 1.061 + 6.033 = 9.176.

### Reapresentada 011207 2013-09-30 (alvo consolidado)

**Trilha:**
- Soma: 6.033 (42682) + 1.061 (40790) + 1.129 (39472) + 953 (DFP) = 9.176. Rejeitada por `incompatible_comparative_accounting_basis`, porque mistura trimestres individuais anteriores a 16/09/2013 com o consolidado.
- Rota do acumulado: 16.663 + 8.225 − 15.710 = 9.178.

**Regra: proven_value**
- **Valor:** R$ 9.178.000.
- **Contas e documentos:**

  | Documento | Conta | Período | Escopo | Valor |
  |---|---|---|---|---|
  | DFP 2013 v2 36136 | 3.01 | 2012 | consolidado | 16.663 |
  | ITR 3T14 42682 | 3.01 | 9M13 | consolidado | 8.225 |
  | ITR 3T13 36120 | 3.01 | 9M12 | consolidado | 15.710 |

- **known_at:** 2014-11-14.

### Reapresentada 011207 2011-09-30 (alvo individual)

**Trilha:**
- Soma: 3T11 25.164 (26129) + 2T11 23.289 (26034) + 1T11 24.182 + 4T10 29.020 (= 109.521 − 80.501) = 101.655. Rejeitada por `incompatible_comparative_accounting_basis`.
- Rota do acumulado: 109.521 (DFP 2011 v2 16052, comparativo de 2010) + 72.635 − 80.501 (ITR 3T11 12833) = **101.655**.
- As duas rotas dão o mesmo número.

**Regra: proven_value**
- **Valor:** R$ 101.655.000.
- **Contas e documentos:**

  | Documento | Conta | Período | Escopo | Valor |
  |---|---|---|---|---|
  | DFP 2011 v2 16052 | 3.01 | 2010 | individual | 109.521 |
  | ITR 3T11 12833 | 3.01 | 9M11 | individual | 72.635 |
  | ITR 3T11 12833 | 3.01 | 9M10 | individual | 80.501 |

- **known_at:** 2013-04-16. É a data do documento mais tardio da soma (26129). A rota sozinha já estaria conhecida em 2012-04-09.

---

## 022012 (Mills Estruturas e Serviços de Engenharia)

### PIT 022012 2018-09-30 (alvo individual, herdado; observação ITR 3T18 78751, corte 2018-11-07)

**O que aconteceu: mudança de apresentação, não erro de coluna nem individual contra consolidado.**
- A nota 2.5 do ITR 3T18 explica: no 3T18, as vendas rotineiras de imobilizado de locação passaram de outras receitas operacionais para a receita líquida, e o 3T17 e o 9M17 foram reapresentados: 82.053 → 82.294 e 218.813 → 223.198.
- A nota 23 confirma o 3T18 = 72.734 e o 9M18 = 233.748.
- O 1S18 na base nova é 233.748 − 72.734 = 161.014. O ITR 2T19 depois publica 161.015 = 150.600 + 10.415.
- Os R$ 83,1 mi "do trimestre" pela diferença dos acumulados misturam o 1S18 antigo com o 9M18 novo.
- Tudo aqui é individual: em 2018 não havia controlada.

**Trilha:**
- Soma: 72.452 + 78.987 + 71.614 + 72.734 = 295.787. Mistura as duas bases.
- Rota do acumulado: 291.265 + 233.748 − 223.198 = 301.815. Também mistura as bases, porque o anual 2017 está na base antiga. Rejeitada por `accounting_basis_unproven_after_restatement`.

**Ponte no corte:**
- A nota 32 da DFP 2017 v3 (72387, entregue em 2018-03-19) informa a receita das vendas de sucata do imobilizado de locação em 2017: **5.017** (custo 24.655).
- A DFP 2018 (81207, de 2019-03-14) reapresenta 2017 exatamente como 291.265 + 5.017 = 296.282. O custo também bate: 24.655.

**Regra: proven_value**
- **Valor:** R$ 306.832.000 = (291.265 + 5.017) + 233.748 − 223.198.
- **Contas e documentos:**

  | Documento | Conta | Período | Escopo | Valor |
  |---|---|---|---|---|
  | DFP 2017 v3 72387 | 3.01 | 2017 | individual | 291.265 |
  | DFP 2017 v3 72387 | nota 32, receita das vendas | 2017 | individual | 5.017 |
  | ITR 3T18 78751 | 3.01 | 9M18 | individual | 233.748 |
  | ITR 3T18 78751 | 3.01 | 9M17 reapresentado | individual | 223.198 |

- **known_at:** 2018-11-07.
- **Alternativa:** empty, se valor construído a partir de nota explicativa não for aceito.
- **Conferência:** a visão reapresentada dá 306.832 pela rota e 306.834 pela soma.
- **Correção:** isto substitui o "empty" da prova parcial (commit 03ba522).

### PIT 022012 2013-09-30 (alvo individual; observação ITR 3T13 32380, corte 2013-11-06)

**O que aconteceu: operação descontinuada (CPC 31).**
- A Divisão de Serviços Industriais foi vendida. A nota 2.2 do ITR 2T13 e a nota 2.3 do ITR 3T13 reapresentam 2012 sem ela: 1S12 410.238 → 304.551; 9M12 632.465 → 477.958.
- A quebra de 2013-06 (30241) vem daí: o 1T13 original (239.889) inclui a divisão.

**Ponte no corte:**
- A nota 26 da DFP 2012 (24656, entregue em 2013-03-04) dá a receita líquida por segmento em 2012:
  - Construção 174.059;
  - Jahu 237.955;
  - **Serviços Industriais 213.800**;
  - Rental 253.460;
  - total 879.274, sem eliminações.
- Logo, a receita sem a divisão é 879.274 − 213.800 = **665.474**. É exatamente o comparativo de 2012 que a DFP 2013 (35121, de 2014-03-11) publicaria.

**Regra: proven_value**
- **Valor:** R$ 809.724.000 = (879.274 − 213.800) + 622.208 − 477.958.
- **Contas e documentos:**

  | Documento | Conta | Período | Escopo | Valor |
  |---|---|---|---|---|
  | DFP 2012 24656 | 3.01 | 2012 | individual | 879.274 |
  | DFP 2012 24656 | nota 26, receita do segmento Serviços Industriais | 2012 | individual | 213.800 |
  | ITR 3T13 32380 | 3.01 | 9M13 | individual | 622.208 |
  | ITR 3T13 32380 | 3.01 | 9M12 reapresentado | individual | 477.958 |

- **known_at:** 2013-11-06.
- **Alternativa:** empty, com a mesma ressalva de valor construído.
- **Conferência:** a visão reapresentada dá 809.724.

### PIT 022012 2019-06-30 (alvo consolidado; observação ITR 2T19 v2 86506, entregue em 2019-08-14)

**O que aconteceu: o consolidado começa no 2T19.**
- A Mills incorporou a Solaris Equipamentos. A contraprestação foi de R$ 400.405 mil em ações.
- A tabela de controladas do ITR 2T19 mostra Solaris 100% em 30/06/2019 e nenhuma controlada em 31/12/2018.
- A nota de receita diz que o consolidado contempla seis meses da controladora e só dois meses da controlada.
- Até 2018, consolidado = individual. A DFP 2019 (91826) depois publica o consolidado de 2018 = 304.189, igual ao individual.

**Trilha no PIT:**
- Rota do acumulado: o anual 2018 consolidado não está disponível, porque a DFP 2018 só tem individual.
- Soma: faltam os trimestres consolidados de 3T18 a 1T19 (`accounting_basis_context_insufficient`).
- A quebra que atinge a célula é a do 3T18 (78751). Ela já foi explicada acima: o 3T18 de 72.734 está certo na base nova.

**Regra: proven_value**
- **Valor:** R$ 314.674.000 = 304.189 + 171.500 − 161.015.
- **Contas e documentos:**

  | Documento | Conta | Período | Escopo | Valor |
  |---|---|---|---|---|
  | DFP 2018 81207 | 3.01 | 2018 | individual (= consolidado, sem controlada) | 304.189 |
  | ITR 2T19 86506 | 3.01 | 1S19 | consolidado | 171.500 |
  | ITR 2T19 86506 | 3.01 | 1S18 | consolidado | 161.015 |

- A v1 (86471, de 2019-08-13) tem os mesmos números.
- **known_at:** 2019-08-14.
- **Conferência:** a soma por trimestres dá 72.734 + 70.441 + 71.045 + 100.455 = 314.675. A visão reapresentada dá 314.676 pela soma e 314.674 pela rota.
- keep_sum valeria economicamente, mas não preenche o PIT, porque a soma não tem os trimestres consolidados.
