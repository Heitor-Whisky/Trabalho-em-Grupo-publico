# Conferência T2: trava de tesouraria em escala trocada (12/12/2026)

Esta conferência continua a T1 (`../parte_t1/`). O código usado é o master público **2d18583d**, que já contém o PR 62 (merge 1ae228f).

Regras de execução:
- Cada passo rodou só por `python -m marketdata conferir --esperar --teto 4`, um por vez, nunca durante uma rodada. Os logs estão em `saida/log_*.txt`.
- Os pacotes do RAD foram baixados com a liberação do Heitor. Ficaram em pasta própria, foram lidos com `python -I` e nunca executados.
- O índice dos pacotes, com sha256 de cada um, está em `rad/indice.csv` (158 pacotes). Só a DFP 2015 da Celgpar (54518) falhou, por MemoryError do cliente; as demais leituras do período a cobrem.

**Nada foi aplicado em `data/live`.** As propostas ficam em `saida/`.

## Resultado

| | v15.3 | 2.24 bruta |
|---|---|---|
| Linhas pendentes na trava (master 2d18583) | 330 | 333 |
| Pares documento-classe | 60 | 63 |
| Trava depois das propostas | **resolvida (0 pendentes)** | **resolvida (0 pendentes)** |
| Correções do registro somado (antes → depois) | 340 → 566 | 465 → 692 |
| Correções vindas destas propostas | 226 (+1 em mês futuro) | 227 |
| Divergências novas criadas pelas propostas | 0 | 0 |
| Próxima parada da base inteira | 3 linhas antigas do registro | 4 linhas antigas do registro |

A próxima parada não vem destas propostas. São linhas que já estavam no registro do master e não batem com a linha-base. Elas já divergiam antes deste trabalho.

- **v15.3:** 023574, 025534 e 016101 em 2026-10, da camada `curadoria_mes_novo_20261207`. A v15.3 não tem as linhas novas de 2026-10 que essa camada corrige.
- **2.24 bruta:**
  - 021148 em 2026-09 (`correcao_bloco8`): a base traz 1.551.184.300 e o antes é 1.551.188.405,52; diferença de arredondamento de R$ 4 mil.
  - 014320 em 2016-09 e 023485 em 2017-06 e 2017-09 (`unica_A`, antes vazio): a base tem valor onde o registro esperava NA.

Lista completa em `saida/bi_*.erro_provado_divergente.csv`.

Propostas:
- `saida/tesouraria_conferida_proposta_t2.json`: 19 documentos, com motivo, documentos lidos e sha256.
- `saida/erro_provado_proposto_t2.csv`: 227 linhas, camada `conferencia_t2_20261211`, no formato de `ERRO_PROVADO_COLUNAS`. O tipo de cada linha está em `_tipos.csv`.

Validação, feita sobre uma cópia das regras:
- `validar_erro_provado`, `ler_erro_provado`, `ler_regras` e `erro_provado_base_inteira` passam.
- `conferir_tesouraria_escala` não para.
- Números em `saida/validacao_t2.json`.

Regra da proposta: **depois = antes + preço × (tesouraria da tabela − verdadeira)**.
- O preço é o que o FF3 usou na classe: `me_k/q_k`. Com q = 0, usa `p_k` e, sem ele, `preco_mais_liquida`.
- Só se aplica onde a linha reconcilia: q = emitidas − tesouraria, e me_documental = Σ me_k (vale em 53.370 de 53.370 linhas).
- Mês que já está no registro do master: o antes é o último depois da cadeia.

## Vereditos por documento (`saida/vereditos_t2.csv`, trechos em `saida/leitura/`)

### 1. Os 44 documentos lidos só pela composição na T1

**016616 CEG (25 documentos, ON): escala trocada. A tesouraria verdadeira é 12.206 ações, não 12.206.000.**
- O relatório da administração das DFP 2021 a 2025 dá as ações em tesouraria como 0,0047% de 259.637.732 ON. Isso dá 12.206 ações.
- Os relatórios de 2021, 2023 e 2024 dizem que não houve alteração no quadro acionário.
- Na DFP 2020, "Outros (e ações em tesouraria)" somam 0,18%, o que comporta no máximo 467 mil ações.
- O denominador do lucro por ação é o capital inteiro (259.638 mil ações).
- O formulário declara 12.206 numa composição em mil.

Onde está a prova em cada documento:
- Nas DFP a prova está no próprio documento.
- Nos ITR, a prova vem da DFP vizinha mais o quadro inalterado. As notas dos ITR não falam de tesouraria.

Efeito: +4,93% no valor de mercado das 73 linhas.

**011991 Wetzel (7 documentos, ON e PN): escala trocada. A tesouraria verdadeira é 107 ON e 217 PN.**
- Os FRE 2020 v1 (RAD 95205) e 2021 v1 (RAD 105335), item 15.1, trazem a linha `TipoRegistro=AcoesTesouraria` com 107 ON e 217 PN (0,016%).
- A posição acionária só fecha nos totais de 686.001 ON e 1.372.002 PN com essas quantidades.
- A CWS Participações sozinha tem 666.955 ON, então 107 mil ON em tesouraria é impossível.
- O balanço não tem conta de ações em tesouraria.

Na linha, a PN tem q = 0 e fica fora do valor de mercado: a correção da PN não muda o valor. A da ON muda: de +6,2% a +15,4% nas 21 linhas.

**002437 Eletrobras/AXIA PN (13 documentos): certa.**
- A nota de ações em tesouraria soma PNA 4.361 mais as PNB da recompra.
- Valores pela nota: 4.361 PNA + 7.032.800 PNB em 30/06/2023; 4.361 PNA + 7.237.000 PNB em 30/06/2025 (ITR 2T25, que traz também a recompra de 7.432.000 PNB).
- Isso bate com a composição do documento em mil: 7.037, 6.842, 7.241 e 7.367.
- 2T26: 15.798.876. 3T26: 8.343.244.
- A PN tem q = 0 na linha, então fica fora do valor.

**027910 OranjeBTC PN A (4 documentos): certa.**
- A nota do próprio documento dá 13.705.000 PN A em tesouraria.
- Depois do cancelamento, 10.701.500 (ITR 3T26).

### 2. Leitura no RAD dos quatro documentos citados

- **019100 Contax DFP 2014 (44808), PN: certa.**
  - Nota 25.2: 1.358.300 ações em tesouraria a custo médio de R$ 17,15. Isso dá R$ 23,3 milhões, que é a conta do balanço.
  - Cada unit CTAX11 é 1 ON + 4 PN, então são 5.433.200 PN, como na tabela.
- **011312 Oi FRE 82968, ON: posição superada.**
  - O FRE 2018 v28, entregue em 09/05/2019, traz a posição de 31/12/2017: 148.282.004 ON.
  - Em 2018 foram alienadas 116.251.405 ON. A DFP 2018 (81560, entregue em 26/03/2019) e o ITR 1T19 (83346, entregue em 14/05/2019) dão 32.030 mil.
  - Proposta: 32.030.000 nas 3 linhas (2019-05..07). Efeito: +2,0%.
- **Eletrobras 002437 PN 2023-24: certa** (ver acima).
- **Petrobras 009512 ITR 1T24 (137205), PN: certa.**
  - Nota 26.1: 222.760 ON e 134.986.509 PN em tesouraria.
  - A PN tem q = 0 na linha (fora do valor).

### 3. 021393 Celgpar, FRE 16548, 21435 e 31876 (97 linhas)

Tesouraria verdadeira: **0**.
- Todos os ITR/DFP de 2011 a 2019 lidos no RAD (45 pacotes, conferidos um a um em `saida/resumo_xml.csv`) dão tesouraria zero em 32.774 mil ON.
- Os dados abertos de 2020 também dão zero.
- O "tesouraria" de 32.774.246 nos FRE é a quantidade total de ações.

Em cada linha, a tesouraria verdadeira é a posição do último ITR/DFP entregue até a data `a`. Como a tabela tinha q_ON = 0 e me = 0, o depois é 32.774.246 × p_ON (por exemplo, R$ 557 milhões em 2012-04).

### 4. 008753 Metisa, FRE 7355 (11 linhas)

Não há linhas anteriores à entrega da prova. A primeira linha tem `a` = 31/05/2011, depois do FRE 8318 (19/05/2011) e do ITR 1T11 7855 (13/05/2011).

Aplicando a mesma regra de posição, a tesouraria verdadeira por período é:

| Período | PN em tesouraria | Documento |
|---|---|---|
| maio a jul/2011 | 1.100 | 7855 |
| ago a out/2011 | 1.800 | 10840, entregue em 12/08 |
| a partir de 31/10/2011 | 3.400 | 12241, entregue no próprio dia 31/10 (a entrega até a data `a` inclusive vale) |
| a partir de mar/2012 | 4.120 | 14837 |

O 500 do FRE 8318 é a posição de 31/12/2010, já superada pelo ITR 1T11. Efeito: de +1,6% a +2,5%.

### 5. Linhas da trava com a classe em q = 0 (`saida/trava_q_zero_*.csv`)

Nenhum código foi alterado para esta contagem.

| | v15.3 | 2.24 bruta |
|---|---|---|
| Linhas da trava | 330 | 333 |
| q = 0 | 209 | 211 |
| q = 0 porque tesouraria = emitidas (o padrão da escala trocada) | 145 | 145 |
| q = 0 com emitidas > tesouraria (classe fora do valor de mercado) | 64 | 66 |

Classe fora do valor de mercado, por companhia (v15.3; na 2.24, Eletrobras 33 e Oranje 9):

| Companhia | Linhas |
|---|---|
| Eletrobras PN | 32 |
| Wetzel PN | 21 |
| Oranje PN | 8 |
| Petrobras PN | 3 |

### 6. Erro contrário (a tabela traz tesouraria menor que a do documento)

| Documento | Tesouraria (tabela → verdadeira) | Prova | Efeito no valor |
|---|---|---|---|
| 019909 BR Malls 86211 (2T19) | 29.604 → 29.604.000 ON | nota de patrimônio | −3,39% em 3 linhas |
| 020044 CSU 136781 (1T24) | 544 → 543.535 | nota 21 | −1,30% em 3 linhas |
| 025070 Plano & Plano 109790 (3T21) | 1.527 → 400.000 | nota: o 1.527 é o valor em R$ mil; a quantidade é 400 mil a R$ 3,79. Não é escala | −0,20% em 4 linhas |
| 019100 Contax 16456 (1T12) | 352 → 352.000 ON | nota 23 em milhares; o FRE dá 351.796 em 31/12/2011 | −0,55% a −0,58% em 6 linhas |
| 019100 Contax 34778 (DFP 2013) | 352 / 1.408 → 352.011 ON / 1.408.044 PN | composição acionária | −0,46% a −0,50% em 6 linhas |
| 002437 Eletrobras 125782 (1T23) | 4.000 PN | nota: 4.361 PNA | **certa; o veredito da T1 cai.** Sem proposta |

## Correções em relação à T1

- **125782 (Eletrobras 1T23):** deixa de ser erro contrário. A tabela está certa.
- **CEG e Wetzel:** a T1 os tinha como certos, lendo só a composição. A leitura do documento mostra escala trocada.

## Arquivos

| Pasta | Conteúdo |
|---|---|
| `scripts/` | `t2_0_lista.py` (lista no master), downloads `t2_1*.py`, `t2_2_propostas.py` (vereditos, propostas, q = 0, validação, base inteira) e `rodar.sh` |
| `scripts_leitura/` | Leitura dos pacotes, sempre com `python -I` |
| `saida/` | Listas, propostas, validação, divergências, logs e `lista_pr62/` (primeira lista, no código do PR 62) |
| `rad/indice.csv` | id, motivo, bytes, sha256 e URL de cada pacote |

Os sha256 destes arquivos estão em `SHA256SUMS`.
