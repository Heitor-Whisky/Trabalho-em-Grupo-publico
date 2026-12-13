# Parte M: obra de concessão (ativo de contrato, ICPC 01 e CPC 47) como capex de intangível

Conferência de 09/12/2026, só leitura. Nada foi escrito em `vivo_rodada4`, em `vivo_rodada4_base` nem no worktree público. Sem git.
Valores em R$. "mi" é milhão, "bi" é bilhão. Célula é um par (companhia, data de referência) de uma variável do painel PIT.

## Resumo

- **Na DFP 2018 v2 da 015539 (82332, dados abertos) a obra está na 6.02.05, com o nome antigo "Concessão serviço público (Ativo
  financeiro)": −3.739.356 mil.** Não há linha chamada "ativo contratual" nesse documento. O nome "Ativo contratual" só aparece a partir do
  ITR 1T19. A F2.4 tinha lido a v1 (RAD); a v2 estava no PC, em `dfp_cia_aberta_2018.zip`.
- **O motor não conta a obra de concessão no `capex_intangible` nem no `capex`.** Em nenhuma célula com valor há linha de ativo de
  contrato, ativo financeiro da concessão ou infraestrutura entre os componentes (0 das 820 células de `capex_ttm` com valor, em 2.329 conferidas de 39 companhias).
- A obra só entra no `capex_extended` (decisão da v10d), e mal: das 653 células com linha contratual na janela, o `capex_extended_ttm`
  tem valor em **106 (16%)**. Em 367 ele fica NA porque o rótulo não está no catálogo de nomes.
- A linha contratual começa em 31/12/2018. Em 2025 são 58 companhias na CVM (24 no painel). No mesmo documento, a obra é **95% do
  investimento** (mediana, painel) e o intangível que sobra é quase zero.
- **Efeito na série: o `capex_intangible_ttm` cai de bilhões para perto de zero no ano da troca**, e o `fcf_ttm` sobe na mesma medida.
  Neoenergia: 3.587,9 mi (2018) para 6,6 mi (2019). Em 4 distribuidoras o motor publica **`capex_ttm` = 0,0 "principal" em 110
  células**, por causa da hipótese "sem linha de intangível, intangível = zero".
- Três opções, iguais para todas. A (a), contar a linha contratual pura como capex de intangível, muda 239 células de `capex_ttm`
  (16 companhias): a soma das células passa de 206,1 bi para 754,0 bi (células TTM sobrepostas, não é dinheiro investido).
- **A base não muda em nenhuma opção**: `base_principal` não tem coluna de capex nem de fcf.
- Pico de memória: **dois passos passaram do orçamento de 0,8 GB** (1.007 MB e 1.168 MB). Ver "Memória".

## M1. O mecanismo, em português simples

- **Concessão.** O governo entrega a uma empresa o direito de explorar um serviço público por um prazo: distribuir ou transmitir energia,
  água e esgoto, gás canalizado, rodovia. A rede (postes, tubos, pista) é do poder concedente. A empresa constrói, opera e, no fim do
  prazo, devolve.
- **ICPC 01.** Como a rede não é da empresa, ela não vai para o imobilizado. Vai para um de dois lugares:
  - **intangível da concessão**: o direito de cobrar tarifa do usuário enquanto durar o contrato;
  - **ativo financeiro da concessão**: a parte que o governo vai indenizar no fim do contrato (dinheiro certo a receber).
  Uma distribuidora tem os dois. Uma transmissora tem quase só o segundo tipo. Uma rodovia tem quase só intangível.
- **CPC 47 (desde 2018).** Enquanto a obra não está pronta, a empresa ainda não tem nem o direito de cobrar nem o direito à indenização.
  Ela tem um "direito em formação", que a norma chama de **ativo de contrato** (ou ativo contratual). Só quando a obra entra em operação
  o valor é transferido para o intangível ou para o ativo financeiro. Essa transferência não mexe no caixa.
- **O que muda na DFC.** O dinheiro gasto na obra sai do caixa do mesmo jeito. O que muda é o nome da linha em que ele aparece nas
  atividades de investimento (6.02):
  - até 2017: "Aquisição de intangível";
  - de 2018 em diante: "Adições ao ativo de contrato", "Concessão serviço público (Ativo contratual)" e variantes.
  A linha "Aquisição de intangível" continua existindo, mas só com software e licenças.
- **Consequência.** Quem mede investimento por "imobilizado + intangível" vê o investimento da concessionária despencar em 2018 ou 2019
  sem que ela tenha parado de investir.

## M2. A 015539 (Neoenergia) nos dados abertos

Arquivo: `m0_015539_dfc_602_zip.csv`. DFC consolidada, método indireto, R$ mil. Lido de `dfp_cia_aberta_2018.zip`,
`dfp_cia_aberta_2019.zip` e `itr_cia_aberta_2019.zip`, em memória.

| Documento | Coluna | Linha | Nome | Valor |
|---|---|---|---|---:|
| DFP 2018 v2 (82332, 23/04/2019) | 2018 | 6.02.04 | Aquisição de imobilizado | −402.615 |
| DFP 2018 v2 | 2018 | 6.02.05 | Concessão serviço público (Ativo financeiro) | **−3.739.356** |
| DFP 2018 v2 | 2018 | 6.02.06 | Aquisição de intangível | **−1.114** |
| DFP 2018 v2 | 2017 | 6.02.05 | Concessão serviço público (Ativo financeiro) | −4.771 |
| DFP 2018 v2 | 2017 | 6.02.06 | Aquisição de intangível | −2.984.641 |
| ITR 3T19 v2 (88731) | 9M18 | 6.02.06 | Aquisição de intangível | −874 |
| ITR 3T19 v2 | 9M18 | 6.02.11 | Concessão serviço público (Ativo contratual) | **−2.215.760** |
| DFP 2019 v1 (91020) | 2018 | 6.02.04 | Aquisição de intangível | −1.114 |
| DFP 2019 v1 | 2018 | 6.02.07 | Concessão Serviço Público (Ativo Contratual) | **−3.739.356** |
| DFP 2019 v1 | 2019 | 6.02.07 | Concessão Serviço Público (Ativo Contratual) | −3.881.449 |

- **A linha da obra na DFP 2018 v2 existe, mas com o nome errado.** A companhia pôs os 3.739.356 na linha 6.02.05, que na v1 se chamava
  "(Ativo financeiro)" e valia −152.616. O nome não foi trocado na v2. Na DFP 2019 o mesmo valor aparece com o nome "(Ativo Contratual)".
- As filhas da 6.02 fecham com o total na v2: −174.071 − 402.615 − 3.739.356 − 1.114 − 55.670 = −4.372.826.
- **Controles (reproduzem a F2.4):** −3.739.356 na coluna de 2018 da DFP 2019; −2.215.760 no 9M18 do ITR 3T19; e a identidade
  3.587.854 + 152.616 = 3.740.470 = 1.114 + 3.739.356. Em `m1_resumo.json`, chave `controle_015539`.
- A coluna de 2017 não foi reclassificada: a obra de 2017 continua em "Aquisição de intangível" (−2.984.641).

## M3. Como o motor mapeia o capex hoje

Lido em `C:/motor_execucoes/publico_klmn/marketdata/analytics/advanced_indicators.py` e no dicionário usado pela rodada4
(`data/audits/contas_20261130/current_dictionary_20261130.json`). Scripts: `m_dic`, `m_dic2`.

- `capex` = `capex_ppe` + `capex_intangible` (fórmula `cash_ppe_plus_intangibles`), ou uma linha única `capex_combined` ("imobilizado e
  intangível").
- Cada componente é uma lista fechada de nomes exatos de linha da DFC 6.02 (145, 149 e 136 nomes), mais 1.056 mapeamentos por companhia
  (`semantic_mappings`, 194 companhias).
  - Nenhum dos nomes de `capex_ppe`, `capex_intangible` ou `capex_combined` fala de ativo de contrato, contratual, ativo financeiro ou
    infraestrutura. Há só "Adições no Intangível – Concessão" e "Adições e construções de intangível".
  - Nenhum mapeamento por companhia aponta para linha de ativo de contrato. Os da 015539 são todos "Aquisição de imobilizado",
    "Aquisição de intangível" e, de 2019 em diante, "Aquisição de imobilizado e intangível".
- **`capex_intangible_absence` (v10d):** se o documento não tem nenhuma linha 6.02 com "intang|software|licenc", o intangível vale
  **zero por hipótese**.
- **`capex_extended` (v10d): coluna separada que já existe.** É `capex` + itens ampliados: propriedade para investimento, ativos
  biológicos e "ativos de contrato/financeiros da concessão". Também por lista fechada de nomes (95 de itens, 39 de linhas mistas).
  - 24 nomes de itens e 15 de linhas mistas falam de contrato, concessão ou construção.
  - Se o documento tem uma linha com "contrat|financeiros? (da|de|das) concess|infraestrutura|..." que não está na lista, o ampliado
    fica NA (`capex_extended_items_unresolved`).
- **Conferido nas células** (`m_painel`, `m5_resumo.json`): juntei os `canonical_components` de cada célula ao nome da linha.
  - As 820 células em que o `capex_ttm` tem valor foram todas abertas: todos os componentes foram achados na tabela de contas e a
    soma deles reproduz o valor do motor.
  - `capex_ttm` com valor e linha de obra entre os componentes: **0 células**.
  - `capex_intangible_ttm` com valor e linha de obra entre os componentes: **0 células**.
  - Em 109 células uma linha de obra chegou a ser candidata, mas a célula ficou sem valor. Exemplo: na CPFL (018660) o código 6.02.03
    é "Adições e construções de intangível" em uns documentos e "Adições de ativo contratual" em outros. O motor vê a troca de
    definição e restringe (`account_definition_not_verified`).
  - `capex_extended_ttm` com valor e obra dentro: 49 células com linha contratual pura (7 companhias), 62 com linha mista
    (6 companhias) e 38 com ativo financeiro (3 companhias).

## M4. Medida nos documentos

Fonte: zips DFP e ITR de 2011 a 2026 (32 arquivos, versão sobrevivente). Scripts `m_extrair`, `m_rotulos`, `m_medir`, `m_classes`.

**Como foi medido**
- Todas as linhas 6.02.* da DFC, método direto e indireto. Coluna do exercício corrente ("ÚLTIMO"). A coluna comparativa ficou à parte,
  como prova da reclassificação.
- Escopo: consolidado. Individual só quando o documento não tem DFC consolidada (várias distribuidoras só têm individual).
- Só folhas (linha sem filha), valor negativo (saída de caixa) e nome sem palavra de entrada (recebimento, baixa, venda, resgate etc.).
- 822.728 linhas lidas; 35.046 documentos com DFC.
- Classes pelo nome da linha (`m_classes`, censo em `m1_rotulos_classificados.csv`):

| Classe | O que é | Exemplo de nome |
|---|---|---|
| contratual | ativo de contrato, ativo contratual | "Adições de ativo contratual" |
| contratual mista | o mesmo nome junta contrato com intangível e/ou imobilizado | "Adições ao ativo de contrato e intangível" |
| financeiro da concessão | ativo financeiro ou indenizável da concessão | "Aquisições de ativo financeiro (concessão)" |
| financeiro mista | financeiro junto com intangível e/ou imobilizado | "Adições para Ativos Financeiros e Intangíveis da Concessão" |
| infraestrutura | infraestrutura em construção, linhas de transmissão, ativos da concessão | "Aplicações em linhas de transmissão de energia" |
| outorga | pagamento de outorga, uso do bem público (não é obra) | "Pagamento de uso do bem público" |

**Quantos documentos e companhias** (2011 a 2026, DFP e ITR)

| Classe | Documentos | Companhias | Documentos no painel | Companhias no painel |
|---|---:|---:|---:|---:|
| contratual | 852 | 45 | 413 | 19 |
| contratual mista | 471 | 36 | 183 | 15 |
| contratual, pura ou mista | 1.323 | 72 | 596 | 28 |
| financeiro da concessão | 165 | 21 | 135 | 12 |
| financeiro mista | 199 | 12 | 178 | 9 |
| infraestrutura | 388 | 27 | 126 | 7 |
| infraestrutura mista | 50 | 10 | 4 | 1 |
| outorga | 49 | 9 | 20 | 3 |
| qualquer classe na 6.02 | 2.124 | 110 | 1.017 | 39 |

**Por ano, pela DFP** (`m1_por_ano_todas.csv`, `m1_por_ano_painel.csv`; os mesmos arquivos trazem o ITR)

| Ano | Cias com DFC | Contratual | Contratual mista | Pura ou mista | No painel | Soma contratual (bi) | Soma mista (bi) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2011 a 2017 | 508 a 534 | 0 | 0 | 0 | 0 | 0,0 | 0,0 |
| 2018 | 522 | 8 | 9 | 17 | 8 | 7,2 | 6,2 |
| 2019 | 554 | 19 | 15 | 34 | 17 | 16,4 | 12,9 |
| 2020 | 624 | 21 | 17 | 38 | 19 | 19,3 | 12,6 |
| 2021 | 657 | 26 | 18 | 44 | 21 | 27,7 | 24,6 |
| 2022 | 663 | 28 | 20 | 48 | 22 | 44,2 | 29,9 |
| 2023 | 666 | 31 | 22 | 53 | 22 | 46,0 | 39,5 |
| 2024 | 654 | 32 | 23 | 55 | 24 | 59,2 | 49,0 |
| 2025 | 625 | 36 | 22 | 58 | 24 | 77,1 | 58,4 |

- A primeira linha contratual é de 31/12/2018. Antes só existem as classes antigas: ativo financeiro da concessão (2 a 5 companhias por
  ano na DFP) e infraestrutura (3 a 6).
- O ativo financeiro da concessão quase some depois de 2018 (1 ou 2 companhias por ano). Os 3,8 bi de 2018 são a DFP 2018 v2 da
  015539, com o nome antigo (M2).

**Tamanho no mesmo documento** (`m1_tamanho_dfp.csv`; DFP com linha contratual pura)

| | Todas | Painel |
|---|---:|---:|
| DFP com linha contratual pura | 201 | 97 |
| Companhias | 39 | 18 |
| Linha de intangível = 0 ou ausente | 113 | 52 |
| Contratual maior que o intangível | 189 | 95 |
| Contratual / intangível, mediana (quando há intangível) | 18 vezes | 48 vezes |
| Imobilizado + intangível = 0 no documento | 74 | 39 |
| Contratual / (contratual + imobilizado + intangível), mediana | 98% | 95% |
| idem, 1º e 3º quartis | 79% e 100% | 82% e 100% |
| Soma: contratual / intangível / imobilizado + intangível (bi) | 297,0 / 68,9 / 120,8 | 187,8 / 41,6 / 72,0 |

"Intangível" e "imobilizado" aqui são medidos pelo nome da linha no documento, não pelo motor. Serve só para comparar tamanho.

**Quais companhias** (`m1_companhias.csv`, com setor da CVM, datas de início por classe e somas)
- No painel, 28 companhias têm linha contratual pura ou mista: 16 de energia elétrica, 6 holdings de energia, 3 de saneamento e gás, e
  Comgás/Cosan (gás canalizado) e Trevisa.
- Maiores pela DFP de 2019 a 2025, linha pura (bi): Neoenergia 35,6; CPFL 25,5; Cemig 19,8; Coelba 18,7; Eletrobras/Axia 14,1 (desde
  2022); Copel 12,9; Equatorial Pará 11,7; Equatorial 10,5; Copasa 7,1; Elektro 6,3.
- Maiores com linha mista (bi): Sabesp 39,4; Energisa 28,0; Cosan 22,6; Rede Energia 14,2; Eletropaulo 10,6; Coelce 9,8.
- Trevisa (008192) é falso positivo: "Ativo de Contrato - Direito de Uso", 3 mi. Não é concessão.
- Fora do painel são 44 companhias (subsidiárias de distribuição, saneamento e transmissão). O setor delas não está no cadastro do PC:
  fica NA.
- Rodovias (Motiva/CCR, Arteris) não têm linha contratual: a obra continua em "intangível".

**Limite: obra dentro das atividades operacionais (6.01).** 77 companhias (29 no painel) têm linha com "contrato/contratual" na 6.01,
em 1.167 documentos. É o caso das transmissoras (TAESA: "Remuneração do ativo de contrato de concessão"; Eletrobras: "Receita
contratual - Transmissão"). Nelas a obra não passa pela 6.02. A classe da 6.01 também pega "ativos de contrato" com clientes de
companhias sem concessão (Embraer, Gol, Ultrapar). **Nenhuma regra feita na 6.02 alcança a obra das transmissoras.**

## M5. O que acontece com a série do motor na troca

Arquivos: `m4_queda_na_troca.csv`, `m4_serie_motor_dezembro.csv` (motor, dezembro de 2015 a 2021) e `m4_serie_dfp_documentos.csv`
(documentos, coluna do ano e coluna comparativa da DFP seguinte).

Motor, célula de dezembro, R$ mi. "Contratual" é a linha da obra nas mesmas janelas da célula (M6).

| Companhia | Anos | `capex_intangible_ttm` | `capex_ttm` | Contratual no ano da troca | `fcf_ttm` |
|---|---|---|---|---:|---|
| 015539 Neoenergia | 2018 → 2019 | 3.587,9 → 6,6 | 3.990,5 → 427,1 | 3.881,4 | −2.662,0 → 2.982,6 |
| 002453 Cemig | 2017 → 2018 | 1.033,9 → 29,8 | 1.117,0 → 106,8 | 770,6 | −537,4 → 901,0 |
| 014311 Copel | 2017 → 2018 | 806,2 → 7,6 | 2.011,7 → 1.496,7 | 792,8 | −1.022,5 → 274,3 |
| 014524 Coelba | 2018 → 2019 | 1.758,7 → **0,0** | NA → **0,0** | 2.141,0 | NA → 1.454,3 |
| 018139 Cosern | 2018 → 2019 | 340,3 → **0,0** | NA → **0,0** | 330,8 | NA → 477,7 |
| 014362 Celpe | 2018 → 2019 | 746,7 → **0,0** | NA → **0,0** | 739,6 (ver nota) | NA → 568,4 |
| 018309 Equatorial Pará | 2018 → 2019 | 530,5 → NA | NA → NA | 612,5 | NA → NA |
| 020648 CEEE-D | 2020 → 2021 | 1,3 → 4,8 | 5,2 → 16,7 | 429,1 | 31,5 → −433,4 |

- **9 trocas medidas; em 6 o intangível do motor cai mais de 50%**, e em 1 fica NA.
- **Os zeros em negrito são zero por hipótese**, não zero do documento. O documento não tem mais linha de intangível, e a regra
  `capex_intangible_absence` põe zero. O `capex_ttm` sai 0,0 com status "principal".
  - São **112 células** de intangível zero por ausência com linha contratual na mesma janela. Em **110** delas o `capex_ttm` é 0,0:
    Coelba 28, Celpe 28, Elektro 27 e Cosern 27 (de 2019-12 a 2026-09). As outras 2 são da Ampla.
  - Exemplo: Coelba, DFP 2019 (91012), individual. 6.02.01 "Aquisição de imobilizado" = 0; 6.02.03 "Concessão Serviço Público (Ativo
    Contratual)" = −2.140.982 mil. O motor publica capex de 2019 = 0.
- Nota da Celpe: a DFP 2019 (91014) declara escala "UNIDADE" com números que parecem estar em milhar. O motor lê 739.603 reais. É um
  problema de escala do documento, fora desta parte. A soma da opção (a) abaixo fica cerca de 0,7 bi menor por isso.
- **Pelos documentos** (R$ mi, DFP do ano):
  - CPFL (018660): intangível 1.885 (2017) → 17 (2018); contratual 1.770 em 2018. No motor a célula fica restrita (troca de definição
    no código 6.02.03).
  - Sabesp (014443): intangível 1.958 em 2017. Na DFP 2018 a linha passa a "ativo de contrato e intangível": 2.133. A coluna de 2017 da
    DFP 2018 também é renomeada. No motor, `capex_intangible_ttm` e `capex_ttm` ficam NA de 2018 em diante; o `capex_extended_ttm`
    sai com 2.132,6.
  - Cemig (002453): contratual pura em 2018 (771), **mista em 2019** (1.856, "ativo de contrato e intangível") e pura de novo em 2020
    (1.364). O rótulo não é estável.
  - Equatorial (020010): a DFP junta tudo numa linha ("intangível, ativos de contrato, imobilizado e obrigações especiais", 9.148 em
    2023) e o ITR separa ("Aquisições no ativo contratual", 3.199 no 6M23).
- **O ano de troca atravessado.** A célula TTM do meio do ano soma documentos de bases diferentes. Na 015539, 2019-03 a 2019-09: o ITR
  de 2019 já traz a obra em "ativo contratual" e o anual de 2018 ainda em "intangível" (v1) ou em "(Ativo financeiro)" (v2). O
  `capex_intangible_ttm` do motor vai caindo aos poucos: 3.027,5 (2019-03), 2.397,1 (2019-06), 1.440,0 (2019-09), 6,6 (2019-12).

## M6. Opções de regra e seus números

**Como medi o efeito no painel** (`m_painel`, `m_resumo`; saída em `m5_celulas_afetadas.csv` e `m5_resumo.json`)
- Uma companhia por vez, pelas partições de `vivo_rodada4/pit/reintegrado/partitions/`. 39 companhias do painel com alguma classe na
  6.02; 2.329 células TTM.
- **A âncora é o próprio motor.** Para cada célula peguei as origens (`canonical_components`) do `capex_ttm`; se o capex não tem
  origem, as do `cfo_ttm`, que sai da mesma DFC. Das janelas (documento, versão, início, fim) saem os pesos +1, 0 e −1 que somam 12
  meses.
- **Controle: os pesos têm de reproduzir o valor do motor** (tolerância de R$ 1). Reproduzem em **2.303 de 2.329 células** (820 pelo
  capex, 1.483 pelo cfo). As outras 26 ficam NA: 15 misturam consolidado e individual na âncora e 11 não têm origem.
- A linha da obra é lida **do mesmo documento, versão, escopo e janela**, com os mesmos pesos. Nada é reconstruído fora da âncora.
  - Linha contratual (pura e mista): da tabela de contas candidatas da rodada4, que tem todas as versões. Conferi que ela traz 100%
    das linhas contratuais dos zips, nos dois escopos: 938 puras (469 no consolidado e 469 no individual) e 460 mistas (167 e 293).
    Script `m_cobertura`.
  - Ativo financeiro e infraestrutura puros: só existem nos zips (versão sobrevivente). Se a versão da âncora é outra, fica NA: 335
    células.
- Controle com número conhecido: 015539, célula 2019-12, contratual = 3.881.449 mil, igual à linha 6.02.07 da DFP 2019.

**Células com obra de concessão na janela**

| | Células | Companhias |
|---|---:|---:|
| Linha contratual pura | 441 | 19 |
| Linha contratual mista | 234 | 15 |
| Pura ou mista | 653 | 28 |
| Ativo financeiro da concessão, puro (versão nos zips) | 130 | 13 |
| Infraestrutura, pura (versão nos zips) | 107 | 7 |

### Opção (a): contar a linha contratual pura como capex de intangível

Regra: toda linha 6.02 cujo nome é só de ativo de contrato ou contratual entra em `capex_intangible`, com o sinal das outras.

| | Células | Companhias |
|---|---:|---:|
| Com linha contratual pura na janela | 441 | 19 |
| Ficam NA: linha pura numa janela e mista em outra | 23 | 5 |
| Dão soma negativa (regra erra) | 10 | 5 |
| **Com acréscimo positivo** | **408** | **19** |
| ... `capex_ttm` com valor hoje, muda | 239 | 16 |
| ... `capex_intangible_ttm` com valor hoje, muda | 233 | 15 |
| ... `fcf_ttm` com valor hoje, muda | 239 | 16 |
| ... sem valor hoje (continuam NA) | 169 | |

- Com os apelidos `capex` e `fcf` (conferidos: 239 células com valor cada um), são **1.189 células com valor que mudam**
  (239 + 239 + 233 + 239 + 239).
- As variáveis trimestrais não foram recalculadas. Nas mesmas 239 linhas, têm valor hoje: `capex_quarter` 208,
  `capex_intangible_quarter` 169 e `fcf_quarter` 208. É o teto do que pode mudar nelas.
- **Quanto muda.** As somas abaixo juntam células TTM de trimestres seguidos, que se sobrepõem. Servem para comparar antes e depois,
  não são dinheiro investido.
  - `capex_ttm`: 206,1 bi → 754,0 bi (acréscimo de 547,9 bi). Mediana do acréscimo sobre o valor de hoje: 33 vezes.
  - `capex_intangible_ttm`: 110,0 bi → 516,9 bi (acréscimo de 406,9 bi). Em 192 das 233 células o intangível de hoje é menor que 10%
    da obra.
  - `fcf_ttm`: cai os mesmos 547,9 bi. Mediana do acréscimo sobre o módulo do fcf: 0,99.
- **Onde acerta pelo documento:** 015539 2019-12 (427,1 → 4.308,5 mi, igual a imobilizado + intangível + contratual da DFP 2019);
  Coelba, Cosern, Celpe e Elektro (o capex deixa de ser zero); Copel e Cemig 2018.
- **Onde erra ou não alcança:**
  - **Nome antigo com conteúdo novo.** DFP 2018 v2 da 015539: a obra está em "(Ativo financeiro)". A regra pelo nome não pega os
    3.739.356.
    - **No painel PIT isso não chega a morder.** Nenhuma célula tem a v2 (82332) na âncora. As células de 2019-03 a 2019-09 usam o
      anual de 2018 da v1 (80689), em que a obra ainda está em "Aquisição de intangível". A soma da (a) nessas três fica completa:
      intangível na base antiga mais contratual de 2019 (acréscimos de 933,0, 2.029,7 e 3.073,8 mi).
    - Morde onde a v2 for lida: na visão reapresentada (`restated/`, não medida aqui) e em qualquer releitura na versão vigente
      (PR 21), em que o anual de 2018 passa a ter intangível de 1.114 mil e nenhuma linha com nome contratual.
  - **A linha contratual mistura obra com o antigo ativo financeiro.** Na 015539, os 3.739.356 de 2018 são 3.586.740 que saíram do
    intangível mais os 152.616 que a v1 mostrava em "(Ativo financeiro)". Pela (a), o capex de intangível de 2018 na base nova seria
    3.740.470, contra 3.587.854 na v1: 4% a mais. A parte indenizável não é separada na DFC.
  - **Linha mista** (234 células, 15 companhias, 634,8 bi): Sabesp, Energisa, Cosan, Equatorial, Eletropaulo, Rede, Coelce, Light. Não
    dá para separar a obra do intangível ou do imobilizado. Hoje o `capex_ttm` é NA nas 234. Uma extensão da regra pode tratar
    "contrato + intangível" como intangível e "contrato + intangível + imobilizado" como linha combinada, mas "contrato + financeiro +
    intangível" continua misturando o que não é capex.
  - **Pura no ITR e mista na DFP** (23 células: Equatorial Pará 11, Equatorial 6, Cemig 3, Ampla 2, Comgás 1): a soma das janelas não
    fecha. Fica NA.
  - **Soma negativa** (10 células): Comgás 3 ("Adições ao ativo e ativos de contrato"), Trevisa 3 (não é concessão), CPFL 2 e CPFL
    Transmissão 1 (troca de linha entre documentos), Elektro 1.
  - **Transmissoras**: obra na 6.01 (M4). Não alcança.
  - **Ativo de contrato que não é concessão**: Trevisa. A regra é pelo nome e não distingue.
- Variante (a2), somar também ativo financeiro da concessão e infraestrutura puros: mais 130 células (13 companhias, 2,8 bi; 27 com
  soma negativa) e 107 células (7 companhias, 125,8 bi). A infraestrutura é quase toda Eletrobras ("Aplicações em linhas de
  transmissão", 60,4 bi, 2011 a 2017) e EDP ("Adições aos ativos da concessão", 45,1 bi). O ativo financeiro tem recebimentos
  misturados e 335 células sem prova.

### Opção (b): não contar (como hoje)

- Nenhuma célula muda.
- Fica o que está medido: queda de `capex_intangible_ttm` no ano da troca em 6 de 9 casos; **110 células com `capex_ttm` = 0,0
  "principal"** em 4 distribuidoras com obra de 0,3 a 2,4 bi por ano; `fcf_ttm` inflado na mesma medida.
- Variante (b'): manter a definição, mas **não pôr zero por ausência quando o documento tem linha contratual**. As 112 células de
  intangível zero e as 110 de capex zero virariam NA, com causa. Não cria valor; tira um zero que o documento não prova.

### Opção (c): contar só em coluna separada

- **A coluna já existe: `capex_extended`** (v10d). O que falta é cobertura.

| Células com linha contratual (pura ou mista) na janela | 653 |
|---|---:|
| `capex_extended_ttm` com valor (e a obra dentro) | 106 |
| `capex_extended_ttm` NA | 547 |
| ... NA porque o rótulo não está no catálogo (`capex_extended_items_unresolved`) | 367 |
| ... NA e o `capex_ttm` tem valor | 195 |

- 57 rótulos contratuais aparecem nas células. **31 não estão no catálogo do ampliado** (18 puros e 13 mistos; lista em
  `m5_rotulos_contratuais_e_catalogo.csv`). Os maiores: "Concessão Serviço Público (Ativo Contratual)" (120 células, as 5 do grupo
  Neoenergia), "Aplicações no imobilizado, intangível e ativo contratual - Infra-estrutura em construção" (Energisa 32, Rede 24),
  "Aquisições no ativo de contrato" (Equatorial Pará 28), "Em ativos de contrato - infraestrutura de distribuição e gás" (Cemig 26).
- Na 015539 o `capex_extended_ttm` é NA de 2019-03 em diante, exatamente quando a obra muda de linha.
- (c1) Completar o catálogo com os 31 rótulos: recupera parte das 367 células. O ampliado continua somando propriedade para
  investimento e ativos biológicos, que não são obra de concessão.
- (c2) Coluna própria `capex_concessao` (só ativo de contrato, por padrão de nome e não por lista fechada): daria valor nas 408 células
  da opção (a) sem mexer em `capex_ttm`, `capex_intangible_ttm` nem `fcf_ttm`. O `capex_ttm` continuaria zero ou quase zero nas
  concessionárias; quem usa teria de somar as duas colunas.
- Os erros pelo documento são os mesmos da (a): nome antigo com conteúdo novo, linha mista, pura no ITR e mista na DFP, 6.01.

### Efeito na base

- `base_principal.parquet` (11.771 linhas) **não tem coluna de capex nem de fcf**. Nenhuma variável do modelo muda em nenhuma opção.
- Linhas da base que caem em célula com obra contratual pura: 208 (10 companhias), 113 delas com `capex_ttm` com valor. Em célula com
  linha mista: 164.
- `observacoes_auditadas.parquet` (18.936 linhas) carrega `capex_ttm`, `capex_intangible_ttm` e `fcf_ttm` como contexto: 391 linhas
  caem em célula com obra pura, 231 com `capex_ttm` com valor.

## O que não foi feito

- Não rodei o motor com regra nova. Os números da (a) são a soma do valor do motor com a linha do documento, nas mesmas janelas.
- Não contei as variáveis trimestrais nem a visão reapresentada (`restated/`).
- Não li notas explicativas. A separação entre obra e outras coisas dentro de uma linha é só pelo nome.
- Companhias do painel sem nenhuma classe na 6.02 não foram abertas (391 de 430).
- A DFP 2018 v1 da 015539 não está nos zips (só a v2); o valor da v1 vem da F2.4 (RAD).

## Memória

Orçamento da parte: 0,8 GB. **Dois passos passaram.**

| Passo | Pico |
|---|---:|
| Perfil inicial do `analytical_long.parquet` (contagem por variável, arquivo inteiro) | **1.007 MB** |
| `m_extrair` (leitura dos 32 zips; as listas ficaram todas em memória até o fim) | **1.168 MB** |
| `m_medir` | 636 MB |
| `m_painel` (uma partição por vez) | 450 MB |
| `m_cobertura` | 224 MB |
| `m_rotulos`, `m_resumo`, `m_evidencia` e os demais | até 148 MB |

Depois do primeiro estouro passei a ler o painel só pelas partições, com colunas escolhidas. O `m_extrair` devia gravar um arquivo por
zip; do jeito que está, repete o pico se for rodado de novo.

## Arquivos

Em `pc/parte_m/`:
- `m0_015539_dfc_602_zip.csv`: DFC 6.02 da 015539 nos zips, 2017 a 2019.
- `m1_resumo.json`, `m1_por_ano_todas.csv`, `m1_por_ano_painel.csv`, `m1_companhias.csv`, `m1_tamanho_dfp.csv`,
  `m1_documentos_com_obra.csv` (2.999 documentos), `m1_rotulos_classificados.csv`.
- `m2_contratual_ja_no_capex.csv` (vazio: nenhuma célula com valor).
- `m4_queda_na_troca.csv`, `m4_serie_motor_dezembro.csv`, `m4_serie_dfp_documentos.csv`.
- `m5_resumo.json`, `m5_celulas_afetadas.csv` (851 células), `m5_rotulos_contratuais_e_catalogo.csv`.

Em `C:/motor_execucoes/conferencia_20261209_klmn/saida/parte_m/` (só no PC): `dfc_602_linhas.parquet` (5,1 MB),
`documentos_zip.parquet`, `m1_documentos_todos.parquet`, `m4_serie_dfp.parquet`, `m5_celulas.parquet`, `m5_celulas.csv`,
`rotulos_602_censo.csv`.

Scripts em `pc/scripts/`: `m_classes`, `m_extrair`, `m_rotulos`, `m_medir`, `m_cobertura`, `m_painel`, `m_resumo`, `m_evidencia`
(a sequência) e `m_dic`, `m_dic2`, `m_dbg`, `m_015539`, `m_tab`, `m_tab2` (consulta). Para rodar: copiar para uma pasta de scripts
como `.py` e usar `python -I -X utf8` com as variáveis das regras comuns (`-I` ignora `PYTHONUTF8`, por isso o `-X utf8`).
