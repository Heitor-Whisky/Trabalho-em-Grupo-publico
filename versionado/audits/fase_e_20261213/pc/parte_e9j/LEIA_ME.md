# E9j: efeito do PR 107 nas células, para as 33 companhias da E9i

Prova do PR 107 do repositório público (commit 70cc903 do branch `claude/project-thread-fsu1j0`; o head 0bdf899 só acrescenta teste e docs). Conferência de 14/12/2026, só leitura de dados. Nada foi gravado em `versionado/live` e nada foi apagado.

O código rodou de um worktree separado, `C:/motor_execucoes/wt_e9j_codigo`, em 70cc903, com `PYTHONPATH` apontando para ele. Cada script confere `marketdata.__file__` antes de começar. Os insumos são os da rodada5 (`C:/motor_execucoes/vivo_rodada5`). Cada passo pesado rodou sozinho pelo `python -m marketdata conferir --esperar --teto 4`.

## O mecanismo, em português simples

Quando um documento reapresenta o ano anterior com um bloco inteiro zerado, e o próprio período desmente esse zero, a regra do zero do comparativo marca o bloco. São 2.184 regras `MECHANICAL_ZERO_CONTRADICTED_`, e com elas a linha zero vira NA (`documented_window_not_reported`).

O PR 107 acrescenta a chave de estágio `contradicted_zero_comparative_rules`. Com ela, a linha marcada sai da disputa e fica o melhor candidato entre as linhas que sobram e são conhecidas no corte. Esse candidato pode ser o documento do próprio período ou o comparativo de outro documento com a mesma janela; o revisor apontou essa segunda possibilidade.

## Dois achados sobre o PR 107 (ler primeiro)

1. **A chave só age na etapa basic.**
   - O PR passa `contradicted_zero_comparative_rules` ao `KnowledgeQuarters` em `QuarterlyResearch` (`quarterly_research.py`, linhas 349 e 429), que é a etapa basic, integrada como `round7`.
   - `AdvancedResearch.factory` (`advanced_research.py`, linhas 87–92) monta o motor das etapas legacy e current sem a chave.
   - O preparo (`update._contradicted_zero`) grava a chave em todas as configurações de estágio, mas legacy e current a ignoram.
   - Prova, em `etapas.json`: as partições de cada companhia são idênticas de B para C nas etapas legacy e current (33 de 33, nas duas visões). Na basic, mudam 12 companhias na PIT e 13 na reapresentada.
   - Por isso, as variáveis que a integração tira da etapa current (ativo, PL, EBITDA, dívida líquida/EBITDA, capital investido e ROIC, entre outras) ficam NA em C sempre que dependem de um zero marcado. Isso vale mesmo quando o próprio período tem o valor.
   - Das células que ficam NA `documented_window_not_reported` em C, vêm da current 43 de 130 na PIT e 567 de 671 na reapresentada.
2. **O aquecimento descarta a linha do próprio período antes da chave agir.**
   - `drop_superseded_warmup` (`quarterly_research.py`, linha 88) roda antes do motor.
   - Ele tira a linha de um documento anterior a `observation_start` (2011-01-01) quando um documento da janela observada publica a mesma janela de conta. E conta também a linha zero marcada.
   - Na 020540, a DFP 2011 (14734) traz 2010 zerado e marcado. Com isso, a DFP 2010 (5130), que é o próprio período, sai da história e a chave não tem com que substituir.
   - Nos saldos, ficou o comparativo do ITR 2T11 (10818), com o mesmo valor. Nos fluxos de 2010 (receita, EBIT, lucro e FCO do ano anterior), não há outro documento com a janela anual, e a célula fica NA em C.
   - A linhagem dessas células nem cita a 5130.
   - Isso afeta só janelas anteriores a 2011, ou seja, a 020540 (e a 022128, onde a própria DFP 2011 tinha outra linha da mesma conta).

Os números abaixo medem o PR como está no 70cc903, com esses dois limites.

## Estados comparados

| estado | controles | chave `contradicted_zero_comparative_rules` | M3 |
|---|---|---|---|
| A | os da rodada5 | não | não |
| B | refeitos com as regras novas | não | não |
| C | refeitos com as regras novas | sim, como o `update._contradicted_zero` grava | sim: o prefixo somado a `prior_year_balance_zero_comparative_rules` |
| C′ (Cp) | refeitos com as regras novas | sim | não |

## Passos

1. **`e9j_0_zips.py`** (rodado com `python -I`): acha, nos zips dos dados abertos da CVM que estão no PC, as 39 versões de documento que as regras alcançam. Todas estão em algum zip (`zips_documentos.json`, com sha256).
2. **`e9j_1_controles.py`**: refaz os controles da rodada5 como o preparo faz, por `vintage.refreshed_controls`, com as regras do 70cc903. Resultado em `controles_e9j.json`:
   - 38 dos 39 documentos passam na prova do próprio `refreshed_controls`: o zip, com as regras da rodada5, devolve os controles antigos.
   - O 110237 v1 (000701, ITR 3T21) diverge num único aviso, `income_attribution_unresolved_total_supported_by_same_document_dre`, numa linha DRE 3.11 fora do alcance das regras (`diagnostico_110237.csv`, script `e9j_1b`). Refiz esse documento à parte. A prova está no script: as regras novas mudam só as linhas que alcançam.
   - As 2.184 linhas ficam marcadas, sem nenhuma linha do alcance sem marca.
   - A conferência `e9j_1c` (`controles_fora_do_alcance.json`) mostra que, fora das 2.184, nenhuma linha muda. Entram 1.478 linhas novas, de 003190, 008427 e 022551; todas são neutras: sem regra, restrição ou aviso, e com o valor bruto.
   - O arquivo dos controles tem sha256 19c0a0dc…; o da rodada5 está em `rodadas_picos.txt`.
3. **`e9j_2_regenerar.py`**: regenera as 33 companhias em cada estado e visão (`derived_regeneration.regenerate`), com cópias das configurações de estágio da rodada5. Os caminhos foram localizados por `localizar_texto`, e `workers` é 1.
   - Na PIT, os quatro estados terminaram, cada um em cerca de 9 minutos, com pico de 3,4 a 3,65 GB.
   - Na reapresentada, o conferir parou as quatro rodadas acima do teto, com pico de 4,08 a 4,18 GB, ao juntar arquivos: em B e C na concatenação da etapa current, em A e Cp na integração.
4. **`e9j_4_integrar.py`**: as partições das etapas de todos os estados e visões batem com o hash do `regeneration_checkpoints.json`, mesmo nas rodadas reapresentadas paradas na concatenação (`etapas.json`). A seguir,: na reapresentada, integra cada companhia a partir das partições das etapas, que já estavam gravadas (`_integrate_company_from_parts`, com o mesmo preâmbulo do `integrate_analytical`). O pico foi de 1,9 GB. Nos estados A e Cp, onde a regeneração chegou a gravar as partições integradas, estas são iguais às minhas, sem contar a linhagem.
5. **`e9j_3_comparar.py`**: compara as células, com a chave company_id, reference_date e variable, em `analytical_long` na PIT e nas partições integradas na reapresentada. A atribuição é feita pela linhagem.

As células são medidas na saída da regeneração, antes de lacunas e da reintegração.

## Resultado

| visão | par | células que mudam | citam linha dos 106 blocos | fora | viram NA | saem de NA | valor muda |
|---|---|---|---|---|---|---|---|
| PIT | A→B | 344 | 344 | 0 | 86 | 22 | 1 |
| PIT | B→C | 63 | 63 | 0 | 0 | 24 | 4 |
| PIT | A→C | 335 | 335 | 0 | 74 | 34 | 3 |
| PIT | C′→C (M3) | 0 | | | | | |
| reapresentada | A→B | 1.481 | 1.479 | 2 | 288 | 78 | 164 |
| reapresentada | B→C | 384 | 384 | 0 | 35 | 72 | 71 |
| reapresentada | A→C | 1.505 | 1.503 | 2 | 272 | 99 | 180 |
| reapresentada | C′→C (M3) | 0 | | | | | |

A contagem por variável e por companhia está em `comparacao_<visao>.json`. A lista célula a célula está em `celulas_<visao>_<par>.csv`.

- **Nada fora dos blocos.** Toda célula que muda cita, na linhagem de um dos dois estados, uma linha dos 106 blocos (`parte_e9i/e9h_linhas.csv`). A exceção são 2 células da reapresentada: 020540, 2010-12, `lease_outside` e `capex_intangible_ttm`, que passam de 0 para NA (`mapping_or_source_unavailable`). São zeros por ausência de conta, que dependem de a DFC consolidada de 2010 estar presente. Essa DFC é a do bloco marcado da DFP 2011 (14734, DFC_MI consolidada, janela de 2010), por isso a linhagem não cita a linha. Continuam NA em C.
- **M3 não tem efeito.** C e C′ são idênticos nas duas visões.
- **NA que fica em C.** Entre as células que mudam de A para C, 130 na PIT e 671 na reapresentada continuam `documented_window_not_reported`. A lista está em `na_em_C_<visao>.csv`, com a etapa de origem. As causas:

  | causa | PIT | reapresentada |
  |---|---|---|
  | etapa current, que ignora a chave (achado 1) | 43 | 567 |
  | variável `*_same_doc*`, que por definição usa o mesmo documento: NA correto, sem substituto possível | 70 | 0 |
  | 020540, janelas de 2010 descartadas pelo aquecimento (achado 2) | 10 | 73 |
  | outras da etapa basic: razões e margens que usam entradas da current, e FCO da 024929 (não conferidas uma a uma) | 7 | 31 |
- **Zero confirmado pelo próprio período (N1).** A conta que o próprio documento confirma em zero fica zero em C, não NA.
  - PIT, 78 células: 025640 (44), 013854 (14), 011215 (8), 020184 (8) e 022128 (4).
  - Reapresentada, 239 células: 025640 (116), 013854 (36), 011215 (29), 020184 (29), 022128 (25) e 026441 (4).
  - 027650: o bloco é a DVA de 2023 (148369). Ela só chega às células pela regra DFC=DVA do EBITDA, que é da etapa current. Por isso, as 65 células que mudam de A para C na reapresentada (EBITDA e dívida/EBITDA de 2023-12 a 2024-09) ficam NA em C, e não N1. É efeito do achado 1.
  - 024783: o bloco é a DFC de 9M18 no ITR 3T19 (98365). Nenhuma célula muda, em nenhum estado nem visão: as variáveis não usam essa janela do ITR 3T19.

## O documento que ficou, em C

Pedido da revisão: em cada nó com `contradicted_zero_replaced_by_own_period`, o candidato que ficou (`equivalent_candidates`) foi comparado com o valor do documento do próprio período, isto é, a última versão entregue até o corte cuja data de referência é o fim da janela. A lista completa está em `substituicoes_<visao>_C.csv`, com document_key, data de referência e entrega do documento que ficou, e com o documento e o valor do próprio período.

| | PIT | reapresentada |
|---|---|---|
| células com substituição | 313 | 973 |
| com o documento do próprio período | 271 | 897 |
| com outro documento | 42 | 84 |
| outro documento com valor diferente do próprio período | **0** | **0** |
| outro documento sem próprio período conhecido no corte | 0 | 0 |
| zero vindo de outro documento | 4 | 8 |

Os outros documentos são três, em 12 trocas distintas:
- ITR 2T11 da 020540 (10818), com o balanço de 31/12/2010;
- DFP 2011 da 022128 (15397), com a janela de 2010;
- DFP 2014 da 003190 (45630), com a janela de 2013.

Em todos esses casos o valor é igual ao do próprio período conhecido no corte, então a maior diferença é zero. Isso vale para a etapa basic, a única onde há substituição (achado 1). Os zeros vindos de outro documento são todos a participação de não controladores (BPP 2.03.09) da 020540 e da 022128, e o próprio período também traz zero.

O risco que a revisão apontou existe no código: o motor não procura o documento do próprio período. Nestas 33 companhias, porém, ele não muda nenhum valor.

## 020540, 2010-12 (ativo e PL consolidados)

| célula | A | C |
|---|---|---|
| PIT, 2011-12, `equity_total_prior_year_at_current_cutoff` | 0 | 882.611.000 |
| PIT, 2011-12, `assets_prior_year_at_current_cutoff` | 0 | 1.496.106.000 |
| reapresentada, 2010-12, `equity_total` e `equity_controlling` | 0 | 882.611.000 |
| reapresentada, 2010-12, `assets` | 0 | 1.496.106.000 |

O PL de R$ 882,6 milhões é o esperado. O ativo é R$ 1.496,1 milhões, e não 882,6: os R$ 882,6 milhões são o PL.

Nos dois casos o candidato que ficou é o comparativo do ITR 2T11 (10818, entregue em 11/08/2011). A DFP 2010 (5130) traz os mesmos valores.

Em B, as células de 2011-12 que usam o saldo de 2010 viram NA, e em C voltam com esses valores.

## 003190 na PIT e a data da regra (21/11/2014)

- Nos controles, as linhas do bloco da 003190 (ITR 2T14 v3, 41346, entregue em 19/09/2014) têm duas etapas: o zero vale de 19/09/2014 e vira NA em 21/11/2014.
- Com corte entre 19/09 e 20/11/2014, nenhuma célula muda de valor.
- As 30 células com `knowledge_date` 19/09/2014 que mudam de A para B são todas da observação de 2014-06-30, e se dividem em dois grupos.
  - **17 células que tinham valor em A** e são NA em B e também em C (C = B aqui). É um efeito do PR, não um erro de data: em 21/11/2014 já existem as versões v2 dos próprios documentos, mas a substituição não alcança essas células. O valor delas vinha da busca diferida (`deferred_cutoff` = 21/11/2014): o motor completou a célula com as versões de 21/11/2014 (DFP 2013 v2, ITR 3T13 v2 e ITR 1T14 v2). Nessa data, os zeros do bloco já estão marcados, então em B a busca diferida não fecha e a célula fica NA. O corte efetivo dessas células é 21/11/2014, a data da regra, então não há antecipação.
  - **13 células NA nos dois estados.** Mudam só no motivo, porque herdam o NA das 17 acima.
- `antes_da_data_da_regra` em `comparacao_pit.json` conta pelo corte efetivo, o maior entre `knowledge_date` e `deferred_cutoff`: dá 13, todas NA em A e em B. A contagem só pelo `knowledge_date` dá 30.

## Arquivos

| arquivo | o que é |
|---|---|
| `comparacao_pit.json`, `comparacao_restated.json` | Contagens por par de estados, variável e companhia; casos da 020540 e da 003190; substituições em C. |
| `celulas_<visao>_<par>.csv` | Cada célula que muda: valor, estado e motivos nos dois estados, se cita bloco, a menor data de regra citada e o corte diferido. |
| `substituicoes_<visao>_C.csv` | Cada substituição em C: zero trocado, documento que ficou, conta, valor e documento do próprio período. |
| `controles_e9j.json` | Recibo do `refreshed_controls` por documento e contagens das linhas marcadas. |
| `controles_fora_do_alcance.json` | As linhas fora do alcance das regras. |
| `zips_documentos.json` | Os zips onde cada versão de documento foi encontrada. |
| `diagnostico_110237.csv` | A linha do 110237 v1 cujo aviso diverge. |
| `rodadas_picos.txt` | Tempo e pico de memória de cada rodada, e o sha256 dos controles. |
| `etapas.json` | Igualdade B×C por etapa, conferência dos checkpoints e origem das células. |
| `na_em_C_<visao>.csv` | As células que ficam NA `documented_window_not_reported` em C, com a etapa de origem. |
| `scripts/` | Os passos 0 a 5. |

Os arquivos grandes ficaram fora do git, em `C:/motor_execucoes/fase_e_20261214/e9j`: os controles refeitos, as regenerações em `estados/` e as integrações em `integracao/`.
