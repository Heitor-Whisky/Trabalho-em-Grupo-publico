# Revisão da camada de mercado e formação (v16.2)

Só leitura: `git status` limpo, sem pytest nem regeneração. Scripts e rascunho em `C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao\`. Não li `auditoria_independente_v16_2_20261030`.

Resumo: os retornos e o momentum estão sólidos contra a série B3. Os defeitos reais estão no valor de mercado (e, por ele, no B/M; SHUL4 sozinha são 48 linhas), nas sucessões entre emissores não cadastradas, no B/M com não controladores e em janelas Yahoo com quebra B3 que ninguém compara.

## A. Confirmado por dados

### 1. Valor de mercado errado: classe PN fora da soma e quantidade em fator que não é 10^k
- **Classe:** correção. **Severidade:** alta.
- **Onde:** insumo `data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet`, lido em `marketdata/services/market_signals.py:511-521`; regra em `corrigir.py` (só 10^k); gate em `marketdata/validation/research_gate.py:51,90-109`.
- **O que está errado:** é o irmão do erro da v15.3. A correção e o gate só enxergam 10^k com |k| ≥ 2. Uma classe inteira fora da soma, ou um documento com quantidade fora por 11×, 5× ou 3×, passa sem flag (`capitalizacao_restrita` e `capitalizacao_quantidade_documental` falsas nos casos conferidos).
- **Evidência (ME da base × `mktcap_serie_v2`):**
  - SHUL4, 48 formações de 2013-06-30 a 2026-06-30: `classe_pn_fora_do_conjunto` guarda as PN (2,04e8 em 2025-12) e `me_documental` é igual a `me_ON`. Em 2021-12, ME 6,42e8 contra 1,50e9; a soma das duas classes ao preço de 8,41 dá 1,50e9. O ME fica 2,3× abaixo e o bm 2,3× acima, sendo a PN a classe selecionada.
  - EALT4, 6 formações de 2018-12-31 a 2020-03-31: ME 1,04–2,42e9 contra 0,94–2,20e8, exatamente 11×. O FRE de 2018 traz `q_ON` 1,0725e8, e o ITR de 2020-06-30 volta a 9,755e6. O bm fica em 0,07–0,14 e salta para 0,89 nessa data.
  - GMAT3 2023-09-30: q 2,21e9 → 4,64e8 → 2,21e9 (ITR 2023-06-30); ME 3,17e9 contra 1,51e10; bm 2,54.
  - RDNI3 2016-12-31: q 4,24e7 → 4,96e8 → 4,22e7; ME 2,71e9 contra 2,31e8.
  - PRIO3 2023-03-31: q 8,44e8 → 5,11e8 → 8,47e8; ME 1,59e10 contra 2,64e10.
  - DOTZ3 2023-03-31: q ×3 (DFP 2022); ME 3,25e8 contra 1,07e8.
  - Fracos: JFEN3 2018-03-31 (2,04e8 contra 1,57e8, FRE de 2015) e NEXP3 2022-06-30.
  - Fora da base, mesma classe: MMXM3 2012-09-30 e TCNO4 2019-06-30.
- **Muda valores:** sim, em `ln_me`, `bm` e na winsorização por data. São 60 linhas da base (48 de SHUL4 mais 12), 56 em `complete_mercado`.
- **Correção:** incluir a classe PN de SHUL4 no conjunto e criar gate por excursão de quantidade (sobe ou desce mais de 1,6× e volta a ±15% sem evento de capital) com `|ln(me/mktcap_serie_v2)| > ln 2`, sem exigir 10^k.
- **Hipótese a testar:** em GMAT3 (21% do total) e PRIO3 (61%), a quantidade do ITR/DFP pode ser ações em circulação livre lida como total. Se for, o conserto é no leitor do documento, não no gate.
- **Confiança:** alta em SHUL4 e nos casos com volta exata; média em JFEN3 e NEXP3.
- **Triagem pendente:** 415 das 11.756 linhas da base divergem mais de 2× de `mktcap_serie_v2`, mas a série não é gabarito. Em MEAL3 (0,06; 44 linhas) o erro é da série: 1,6e8 ações a R$ 4,97 dão os 8,1e8 do FF3. Parte é direito econômico (GOLL54, AZUL3, TFCO4). TCNO4 (0,06), SGPS3 (0,25) e PDGR3 (5,1) pedem conferência documental.

### 2. Sucessões entre emissores fora de `signal_previous_selection_predecessors`
- **Classe:** correção. **Severidade:** alta.
- **Onde:** `data/audits/formacao_v16_2_20261030/formacao_v16_2.json:93-110`; `market_signals.py:205-229`; `marketdata/services/formation_panel.py:808-821` (a sucessão de liquidez exige a mesma companhia); `maturity_predecessors` no config do didático.
- **O que está errado:** é a classe ABEV3/MEAL3/TIET/RUMO3 com casos faltando. A config tem 4 pares. Faltam:

| Sucessora | Antecessora | Encerra → inicia | Última seleção da antecessora | 1ª seleção da sucessora | Beta nulo na base | Momentum nulo na base |
|---|---|---|---|---|---|---|
| TIMS3 | TIMP3 | 09/10/2020 → 13/10/2020 | 2020-09-30 | 2021-06-30 | 6 | 2 |
| AESB3 | TIET11/3/4 | 26/03/2021 → 29/03/2021 | 2020-12-31 | 2021-09-30 | 3 | 4 |
| SRNA3 | OMGE3 | 23/12/2021 → 27/12/2021 | 2021-09-30 | 2022-06-30 | 5 | 4 |
| AURE3 | CESP3/6 | 25/03/2022 → 28/03/2022 | 2021-12-31 | 2022-09-30 | 7 | 2 |
| SMLS3 | SMLE3 | 20/10/2017 → 23/10/2017 | 2017-09-30 | 2018-06-30 | 6 | 2 |

- **Evidência adicional:** cada sucessora perde 2 formações por `history_incomplete`. O Yahoo já trata TIMS3.SA como continuação: 2.633 pregões com volume de 2010 a 2020 sem negócio B3 no código.
- **Muda valores:** 27 betas e 14 momentums nulos na base, mais 10 formações sem instrumento, em linhas fora de `complete_mercado`.
- **Correção:** acrescentar os pares em `signal_previous_selection_predecessors` e `maturity_predecessors` e estender a sucessão de liquidez a pares entre emissores documentados.
- **Confiança:** alta no fato. Cada par precisa de prova de relação de troca, como a do RUMO3. Smiles: conferir antes a decisão da v11.3 sobre identidade de emissor.
- **Fora da lista:** LAND3 ← TESA3 parece cisão, não sucessão.
- **Inconsistência a conferir:** a formação tem 4 pares, e `maturity_predecessors` tem 3 (sem Rumo).

### 3. Janelas Yahoo com quebra B3 ficam sem comparação; há retorno errado na base
- **Classe:** correção. **Severidade:** média-alta.
- **Onde:** `market_signals.py:135` e `:196-198` (o mês que cruza a quebra não tem `ret_b3`, logo não é reconstruído); `marketdata/services/return_crosscheck.py:78-79` (`sem_comparacao_b3_quebra`, tratado como fonte única no gate).
- **O que está errado:** o controle fica cego justamente no mês do evento. Há 312 janelas observadas e não corrigidas com barra de quebra B3 (304 na base). Em 29, o Yahoo move mais de 0,10 log só nessa barra.
- **Evidência forte, GSHP3 2018-12-31 (na base, -54,1%, `return_cross_check` nulo, sem alerta):** em 27/03/2019 a B3 tem BONIFICACAO sem razão e dividendo de 3,07; o bruto vai de 7,16 a 1,40. O Yahoo aplicou só o dividendo (fator 0,5713) e deixou um dia de -66%. O fator residual implícito é 2,92, o que indica retorno real do dia próximo de zero.
- **A verificar:**
  - CTSA3 2020-07-02: close Yahoo +63% e bruto B3 -42%. A janela de 2020-06-30 fica em +0,5%, e 4 formações seguintes têm esse salto no momentum.
  - Barras G de PDGR3, LUPA3, RCSL4 e VIVR3: -0,2 a -0,57 log no dia. O rótulo `concordante` nessas janelas parece herdado (`return_crosscheck.py:97-100`), porque a regra nova daria `sem_comparacao_b3_quebra`.
- **Momentum:** 44 barras com |ln Yahoo| > 0,12 fora de janela corrigida caem em 63 linhas (17 companhias), a maioria sem `mom_adjustment`. Nem todas são erro: FRAS3 2014-04-15 é bonificação legítima.
- **Muda valores:** sim, pelo menos GSHP3 (retorno e sinais seguintes). O total depende da fila de revisão.
- **Correção:** fila por barra de quebra comparando `ln(Yahoo)` com `ln(bruto) + ln(razão documentada)`, depois corrigir ou suspender; refazer os rótulos herdados.
- **Confiança:** alta em GSHP3; média nos demais.

### 4. B/M usa PL total, com não controladores
- **Classe:** correção de definição. **Severidade:** média-alta.
- **Onde:** feature `bm` (`source: equity_total`) em `data/exports/mestrado_didatico_v16_2_20261030/config_used.json`; `marketdata/estimation/grid.py:87`; conta já mapeada em `marketdata/services/accounting_controls.py:50-53`.
- **O que está errado:** `equity` é igual a `equity_total` em 99,97% das linhas com valor, e o dicionário define o campo como patrimônio líquido total (leitura da definição, sem rastrear conta a conta). O ME só cobre acionistas da controladora, então o numerador e o denominador têm bases diferentes.
- **Evidência (CVM bruto, `2.03.09/2.03`):** DFP 2023, 32 de 221 companhias acima de 10% e 14 acima de 25%. BEEF3 74%, MBRF3 69%, GOAU3 66%, CSAN3 59%, SIMH3 51%. DFP 2020: 26 de 192 e 10 de 192. O bm de GOAU3 fica cerca de 3× acima do correto.
- **Muda valores:** sim, em cerca de 15% das companhias; número exato de linhas não medido, porque o painel não tem a conta.
- **Correção:** levar `2.03.09` ao painel e usar `2.03 - 2.03.09`, mantendo a regra de PL ≤ 0.
- **Confiança:** alta.

### 5. Momentum some em séries B3 por qualquer quebra e penaliza as deslistadas
- **Classe:** melhoria (viés de seleção). **Severidade:** média.
- **Onde:** `market_signals.py:330` e `:454-508`.
- **O que está errado:** o mesmo tipo de evento anula o momentum em `.B3` e passa em `.SA`, e as séries B3 são as das empresas que saíram da bolsa. `chained_momentum` só encadeia com uma janela corrigida documentada.
- **Evidência (papéis listados há pelo menos 400 dias):** momentum nulo em 2,1% das linhas Yahoo (201 de 9.385) e 12,9% das B3 (274 de 2.118). Destas, 254 são segmento diferente. `complete_mercado` fica em 85% contra 70%. Na ponta Yahoo, 1.130 linhas atravessam quebra B3 com momentum (939 sem marca).
- **Muda valores:** recupera até 254 linhas da base, concentradas nas empresas que saíram da bolsa.
- **Correção:** cenário que compõe os segmentos fora da barra do evento, com marca própria.
- **Confiança:** alta no fato; média na correção.

### 6. Preço de classe fina faz o ME saltar
- **Classe:** melhoria. **Severidade:** média-baixa.
- **Onde:** montagem de `me_documental` no insumo FF3; consumo em `market_signals.py:511-521`.
- **O que está errado:** sem negócio no mês, a classe fina herda o preço da líquida. Com negócio, entra o preço isolado dela. O ME salta sem nada ter acontecido na empresa. `mktcap_serie_v2` repete o salto, então é método, não digitação.
- **Evidência:** HETA4 4,7e6 → 2,49e7 → 4,05e6 (ON a 120 contra PN a 12,83); EMAE4 1,13e9 → 2,98e9 → 1,65e9 (ON a 150 contra PN a 34,9); também DOHL4, FRAS4, ESTR4.
- **Muda valores:** 37 saltos só por preço de classe (18 companhias), 35 na base e 19 em `complete_mercado`; 22 são troca de disponibilidade do preço. ME real fora de [0,7; 1,4]× do ME a preço único em 341 de 12.398 linhas.
- **Correção:** manter o último preço da própria classe com idade máxima, ou avaliar a classe fina pelo preço da líquida.
- **Confiança:** alta no fato; a regra é decisão de método.

### 7. Correção de uma classe não alcança a classe irmã
- **Classe:** correção. **Severidade:** baixa-média.
- **Onde:** `market_signals.py:161-163` e `:191-194`.
- **Evidência:** 16 linhas de momentum cruzam janela material de outro símbolo da companhia, 13 sem ajuste. Exemplos: BRAP3/BRAP4 2012T4, RAPT3/RAPT4 2016T2, BRKM3/BRKM5, RCSL3/RCSL4. Nos casos ELPL3, SUZB3 e UGPA3 a janela é da antecessora. Onde a comparação B3 existe, nenhum momentum diverge mais de 0,10 log, o que limita o dano.
- **Correção:** propagar a janela material às classes da companhia quando o evento for societário, não de classe.
- **Confiança:** média.

### 8. Janela terminal descartada mesmo com retorno parcial observável
- **Classe:** melhoria. **Severidade:** baixa-média.
- **Onde:** `formation_panel.py:259-260` e `:186-191`; cenário em `marketdata/services/estimation_preparation.py:1106-1109`.
- **Evidência:** das 66 linhas `adjusted_close_missing_at_endpoint`, 60 têm negócio dentro da janela. O retorno até o último pregão tem média +1,6% e mediana +1,4%; só 4 ficam em -30% ou menos (BPHA3 -57%, CCXC3 -46%, MMXM3 -43%, AESB3 -31%). A maioria parece fusão, então os cenários -30/-100 não descrevem o conjunto.
- **Correção:** cenário com retorno até o último negócio e, nas fusões, valor de saída documentado (como `opa_cash_exit`, hoje com 13 linhas).
- **Confiança:** média-alta.

### Menores, confirmados
- **^BVSP sem preço em 2012-01-02:** `formation_panel.py:291-295`. Deixa 382 linhas selecionadas sem benchmark; só 2 na base. Baixa.
- **Pontas de `_corrected_momentum`:** `market_signals.py:427-446`. Janela b3_series pode somar mês reconstruído e k. Só BLAU3 tem mistura hoje, sem efeito (fator 1,0).
- **Lacunas internas na troca de classe:** `market_signals.py:372-392` só preenche antes de `occurrence_start`. Caso típico: PTNT3 e SAPR3 com 21–23 meses e beta nulo; 16 linhas no total.
- **`event_dates`:** `market_signals.py:399-416`. A evidência cita as datas da própria janela, que contam como evento, e `dd/mm` aceita razão como data. O efeito observado é conservador (mais `restrito`).
- **`minimum_coverage = 1,0`:** barra só NATU3 2019-03-31 (cobertura 0,98).
- **8 janelas Yahoo × B3 acima de 5 pp sem marca:** MDNE3, DXCO3, TIMS3, MGEL4, VLID3 (2), HOOT4, GRND3. Fica para a outra auditoria.

## B. Só por leitura
- **`return_crosscheck.py:49-50`:** mantém "primeiro arquivo ganha por barra", padrão que a v16 removeu de `load_signal_reference_series` por misturar bases de ajuste.
- **`formation_panel.py:820`:** `_liquidity_successions_plain` junta por `provider_symbol` sem companhia. Sem efeito hoje (nenhum símbolo em duas companhias).
- **`market_signals.py:336-343`:** `_previous_months` só roda se o símbolo atual tiver retorno próprio. Nenhuma linha afetada hoje.
- **`formation_panel.py:902-904`:** a alternativa usa `fixed` da principal, então uma janela de outro símbolo perde a rolagem.
- **Coluna `close` do Yahoo:** vem ajustada por desdobramento, não bruta (GSHP3 em 26/03/2019: 257,76 no Yahoo, 7,16 na B3). Conferir marcas que tratem `entry_close_3m` como preço bruto (`preco_abaixo_1`, `preco_bruto_abaixo_1`).
- **`instrument_candidates.py:57`:** `left_censored` corta em 2011-01-03, mas a janela de liquidez de 2011 começa em 2010. Afeta só formações de 2011.
- **Calendário:** faltam 9 sessões B3 (2011-02-24 a 2020-11-20). Nenhuma é fim de trimestre.

## C. Examinado e correto
- **Yahoo × B3 trimestral:** 9.458 janelas, mediana da diferença 0 e 8 acima de 5 pp. Não há viés de fonte (convenção de provento igual).
- **Momentum × B3 no mesmo segmento:** nenhuma linha acima de 0,10 log.
- **Look-ahead:** momentum (m-12 a m-1), beta (até m-1) e `known_at_formation` estão certos. `known_at_rolled_exit` desligado é decisão documentada.
- **Sucessões por data:** nenhuma seleção da sucessora antes de `succession_date`.
- **Demonstrações:** escolha por `knowledge_date <= formação`, com referência primeiro.
- **`market_value_date`:** nunca depois da formação; defasagem máxima de 3 dias. `pub > d` só em 5 linhas, por 1 a 3 dias, nos últimos dias do mês.
- **Janelas:** rolagem sem sobreposição; entrada na sessão seguinte à formação.
- **CDI:** acumula de entrada a saída-1, e a base diária está certa.
- **NEFIN:** sem nulos, sem lacuna acima de 5 dias, e cobre todo o calendário até 2026-09-08. Janela de 2026-06-30 sai como `nefin_sem_cobertura`, corretamente.
- **BDI:** volumes incluem 05–08 e 58; empresas em recuperação não somem da liquidez.
- **Seleção:** usa só janela passada, e nenhum símbolo aparece em duas companhias. São 84 trocas de instrumento, 2 A-B-A.
