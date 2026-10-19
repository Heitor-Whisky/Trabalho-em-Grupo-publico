# Plano: base didática v9 — revisão da v8 (retornos, tempo da informação, proventos, crescimento, cobertura) e recuperação das 60 excluídas

> **Plano executado em 03/10/2026**, na ordem revista: o ponto 7 primeiro, depois os pontos 1 a 6. A v9 e a v10g passaram a ser as versões oficiais. Resultados:
> - [base didática v9](../historico/entregas_removidas/mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md);
> - [rodadas da v10g](../../data/audits/v10g_20261003/LEIA_ME.md) (painel em [v10g_20261003](../historico/entregas_removidas/v10g_20261003/LEIA_ME_V10G.md));
> - [revisão dos retornos e alertas por janela](../../data/audits/revisao_v9_20261003/LEIA_ME.md);
> - [formação v9](../../data/audits/formacao_v9_20261003/LEIA_ME.md);
> - [preparação, travas e comparação v8 × v9](../../data/audits/didatico_v9_20261003/LEIA_ME.md).
>
> Principais desvios em relação ao plano:
> - **Correções de retorno por consenso.** A regra mecânica e uma verificação independente precisam concordar; quando discordam, a janela fica inconclusiva e mantém o Yahoo. Foram 23 correções: 20 nas 277 e 3 nas recuperadas.
> - **Política de preços.** As 277 ficam com a política v1 (BDI 58 fora) e as séries da v8; só a extração das recuperadas usa a política v2, com o BDI 58 aceito como o mesmo papel, com alerta.
> - **Formação.** As linhas das 277 são idênticas às da v8, exceto nas janelas corrigidas e na proveniência: o sha256 do arquivo suplementar, que agora reúne as séries das 335. O "calendário idêntico" do plano virou "as mesmas datas".
> - **Reapresentado e ICPC 09 das 277.** Reproduzem os valores da v10f. A trilha do ICPC 09 difere só na lista diagnóstica `precision_comparisons`, em 55 companhias; a causa provável é o `PYTHONHASHSEED` não fixado na rodada da v10f.
> - **Excel v10g.** Gerado em `PAINEL_FUNDAMENTOS_MESTRADO_v10g.xlsx`; a aba Empresas lê `data/exports/v10g_20261003/empresas_v10g.parquet` (as 335 companhias, de `empresas_v10g.py`, com as observações da v10g).
>
> O texto abaixo é o plano como foi aprovado e fica como registro.

> **Plano adiado.** Aprovado em 03/10/2026 e guardado a pedido do pesquisador, que preferiu primeiro reduzir o tempo de geração de uma nova base (ver `data/audits/desempenho_20261003/`). As decisões registradas aqui continuam valendo; os números vêm do diagnóstico só de leitura feito na mesma data. Retomar depois do trabalho de desempenho, incluindo a trilha por referência, que deve vir antes das rodadas das empresas recuperadas (v10g).

## Contexto

A base oficial é a v8 (7.380 obs., 230 companhias). O pesquisador pediu uma revisão em sete pontos, priorizando o que muda materialmente os dados ou sua interpretação. Diretrizes:
- preservar os originais e a versão anterior;
- documentar correções e limitações;
- esforço proporcional à finalidade didática;
- ajustes integrados ao processo de geração da base.

O diagnóstico, feito só com leitura, confirmou problemas em todos os pontos:

1. **29 janelas com Yahoo e B3 diferindo > 5 pp.** A diferença diária soma exatamente a diferença da janela nos 29 casos. Atribuição:
   - **22 erros do Yahoo** (15 claros e 7 prováveis). Os claros são:
     - restituições de capital não ajustadas (SYNE3, CASH3 ×2, CGAS5, ALPA3, OFSA3, MEAL3);
     - dividendos ausentes (CGRA4, MBRF3, CPFE3 ×2);
     - barras ruins (AXIA3 2018 ×2, BLAU3, TAEE11).
   - **3 prováveis erros da B3**:
     - MDNE3 e GRND3: proventos repetidos que a deduplicação conta uma vez só, mas que eram parcelas;
     - DXCO3: bonificação de 10% escondida numa marca "X".
   - **4 inconclusivos**: MILS3, VLID3 ×2, CSNA3.
   - Na v8 as 29 janelas usam o Yahoo.
2. **A winsorização dos indicadores depende do retorno futuro.** Os limites por data são calculados na amostra final, que já excluiu linhas sem retorno observado. Calcular os limites sobre a população elegível na formação muda cerca de 190 valores por variável, em 49 datas. A maioria das mudanças é pequena, mas chega a 84 pp em PL/ativo e a 128 pp no crescimento. Os indicadores em si só usam informação conhecida na data. As 54 exclusões por lacuna interna cairiam de qualquer forma por indicador ausente: muda só o rótulo.
3. **Tempo do retorno.** Em 24 das 54 datas (todo 31/12 e quarter-ends em fim de semana), a janela anterior termina depois da formação. Isso atinge 3.539 linhas. A maturação conta datas anteriores **com retorno observado**, portanto com informação posterior. Quando a formação cai em pregão, um pregão fica fora das duas janelas.
4. **Proventos ambíguos.** Há 21 linhas da v8 com retorno B3 e provento repetido na janela. Há também 3 janelas com marca "X" sem fator; nelas o movimento diário fica abaixo de 1%, sem sinal de evento escondido. Ficam ainda 235 linhas do Yahoo sem comparação B3.
5. **Crescimento da receita.**
   - **Concentração:** 12 dos 14 casos acima de 1.000% têm a base do ano anterior abaixo de 1% do ativo. O alerta atual testa a receita TTM, não essa base.
   - **Período comparado:** o acumulado do exercício (3, 6, 9 ou 12 meses) não fica explícito. Há 3 janelas irregulares e 8 linhas com −100%.
   - **Mesma demonstração em duas datas:** 448 linhas repetem a demonstração da data anterior.
6. **Cobertura.** O `por_empresa` só tem as linhas finais. Faltam as etapas de cobertura, as perdas por saída de bolsa (50) e por quebra B3 (61), a sequência mais longa e as 47 companhias sem linhas.
7. **As 60 excluídas por `unverified_price_interval_boundaries`** (337 → 277, `marketdata/services/research_preparation.py:130`). Os "intervalos" da aba Tickers são janelas contínuas de negociação **BDI 02** observadas (regra reproduzida em todas as 118 chaves), não a vigência da listagem. Fatos verificados:
   - As 64.019 cotações fora deles têm, sem exceção, ticker e ISIN de um papel da própria empresa. Por código BDI: 08 = 57.504, 07 = 3.433, 58 = 2.120, 06 = 491, 05 = 471.
   - Nenhuma coincide com um pregão BDI 02 da empresa, e nenhum identificador é compartilhado com outra empresa.
   - Uma única cotação basta para excluir a empresa (Tecblu).
   - A política da round5 já trata 05, 06, 07 e 08 como o mesmo papel.

   Classificação das 60:
   - **51:** só limitação da janela cadastrada.
   - **2:** cotações isoladas (Tecblu e CPFL Renováveis).
   - **4:** só cotações BDI 58 (Energisa MT, Gol, Azul, CCX).
   - **3 com dúvida de continuidade:** PRIO Forte, Advanced Digital Health e Fictor.
   - Nenhuma é financeira, e todas têm 5 anos ou mais de ITR e DFP.

   Para as 60, há dados contábeis só em `round5/canonical`; não há preços em nenhum insumo de mercado.

**Decisões do pesquisador:**
- maturação pelas datas elegíveis na formação;
- cotações BDI 58 tratadas como o mesmo papel, com alerta;
- PRIO Forte restrita ao período listado (31/03/2015 a 06/01/2023);
- Advanced Digital Health e Fictor continuam excluídas;
- coleta de proventos da B3 e do Yahoo para as recuperadas, com a mesma regra das 277.

**Resultado pretendido:**
- **Painel v10g:** v10f mais as recuperadas, com as linhas das 277 idênticas.
- **Base v9:** numa pasta nova. v8, v10f e os insumos congelados ficam intocados.
- **Chaves de configuração:** todo comportamento novo fica atrás delas, e as configurações v4 a v8 continuam reproduzindo suas saídas.
- **Repositório:** branch `v10a`, sem push.

## Etapas

### 1. Divergências Yahoo × B3 e correções de retorno

**Script** `data/audits/revisao_v9_20261003/retornos/diagnosticar.py`. Para cada janela da formação com as duas fontes (inclusive as das recuperadas), ele recalcula o retorno B3 nas mesmas datas de entrada e saída. Grava `divergencias_yahoo_b3.csv`, com uma linha por janela acima de 5 pp:
- dia atribuído, evento B3, fatores de provento e de ações do Yahoo, movimento bruto da COTAHIST;
- decisão e evidência.

**Regra de confirmação** (mecânica; nenhuma fonte é presumida correta). A janela é corrigida para a B3 quando três condições valem juntas:
- a diferença vem de dia(s) identificado(s);
- há apoio independente: um evento B3 que o Yahoo omitiu ou contou errado, ou uma barra do Yahoo inconsistente;
- o movimento bruto da COTAHIST no dia é compatível com a B3 e incompatível com o Yahoo, além do ruído típico do papel.

Resultado esperado nas 29:
- 15 corrigidas;
- 7 corrigidas só se passarem no teste;
- 3 `yahoo_confirmado`;
- 4 marcadas como inconclusivas, com os dois retornos.

A faixa de 1 a 5 pp fica contada e registrada como limitação.

**Código.** `marketdata/services/formation_panel.py` ganha `apply_return_corrections`, ativado pela chave `inputs.return_corrections`, chaveado por `(company_id, formation_date)` e aplicado depois de `build_returns`, sem trocar o `provider_symbol`. O passo:
- confere datas, segmento único da série B3 e volume nos dois extremos;
- substitui o retorno e os preços ajustados de entrada e saída;
- marca a fonte como `b3_cotahist_total_return`, para que `return_source` e `numericmatch` continuem coerentes;
- recalcula o excesso sobre o Ibovespa e sobre o CDI;
- guarda `return_original_3m`, os preços originais, `return_correction_3m` e `return_correction_evidence_3m`.

### 2. Winsorização sobre a população conhecida na formação

Em `marketdata/services/estimation_preparation.py`:
- **Indicadores.** Nova chave `winsorization.population: "formation_eligible"`. Os limites são calculados, por data, sobre as linhas que passam em todos os filtros de informação da formação, inclusive a maturação. Ficam de fora só os passos que dependem do retorno (`instrument_or_return_unavailable`, `benchmark_unavailable`, `invalid_prices_or_dates`, `endpoint_not_observed`).
- **Retornos.** Continuam com limites nas linhas com retorno realizado; o LEIA_ME registra que são conhecidos na saída.
- **Implementação.** `prepare_frame` passa a expor a máscara `formation_eligible`, e `winsorize` recebe a população. O mesmo vale para `_winsor_w25` e para as descritivas.
- **Registro.** As mudanças em relação à regra da v8 ficam gravadas por variável e data.

### 3. Tempo do retorno e maturação

- **Colunas novas:** `return_known_date` (= saída), `previous_window_known_at_formation` e `formation_is_trading_day`.
- **Maturação.** Nova chave `maturity_basis: "formation_eligible"` (padrão = regra atual): contam as datas anteriores em que a companhia já passava nos filtros de informação da formação, sem exigir retorno. Sobre a v8, isso dá 7.398 linhas (+18). Cenário `maturacao_v8` com a regra antiga.
- **LEIA_ME:**
  - na estimação por janela expansiva, a data t só usa linhas com `return_known_date ≤ formation_date(t)`, o que em 24 das 54 datas exclui t−1;
  - a divisão fixa é segura;
  - registro do pregão que fica fora das duas janelas.

### 4. Alertas de proventos e de fontes por janela

**Script** `data/audits/revisao_v9_20261003/proventos/classificar.py` → `alertas_janela.parquet`.

**Proventos repetidos:**
- separa os códigos duplos (padrão MBRF/MRFG e TAEE/TRNA) das repetições verdadeiras;
- aplica o teste do movimento bruto no dia ex (uma vez × k vezes): `parcelas`, `repeticao` ou `inconclusivo`;
- calcula o retorno alternativo com `b3_total_return.total_return`;
- só corrige quando a evidência é clara.

**Colunas:**
- `return_cross_check`: `concordante`, `corrigido_para_b3`, `yahoo_confirmado`, `divergente_inconclusivo`, `sem_comparacao_b3_quebra`, `somente_b3` ou `divergencia_1_5pp`;
- `restituicao_capital_na_janela`;
- `provento_repetido_na_janela` (classe e retorno alternativo);
- `marca_x_sem_fator_na_janela`;
- `situacao_especial_na_janela`, para dias BDI 05/06/07/08/58 na janela, vindos da COTAHIST.

**Integração.** A entrada `inputs.window_alerts` junta os alertas na base e no Gretl (0/1). Cenário `sem_janelas_com_alerta`. `RATIO_MARKS` não muda; a lacuna da marca "X" fica documentada.

### 5. Crescimento da receita

- **Período comparado:** `revenue_growth_months` e `revenue_growth_comparative_months`, pelos `economic_starts` dos documentos v10b, v10f e v10g, com a regra de `fiscal_columns`. Chave `revenue_growth_period`.
- **Alertas** (sem exclusões):
  - `revenue_growth_period_irregular`;
  - `revenue_growth_prior_base_assets_pct`, contínuo, anualizado × 12/meses;
  - `revenue_growth_small_base`, com corte de 1% anualizado na configuração, que substitui o alerta sobre a receita TTM;
  - `revenue_current_zero`, conferido pela `calculation_route`/`reasons` dos metadados: se a receita zero for ausência, vira correção documentada;
  - `same_statement_as_previous_date`.
- **Saídas:**
  - cenário `crescimento_sem_base_pequena`;
  - `crescimento_extremos.csv`, com a classificação dos extremos acima de 300% e abaixo de −80%;
  - restrição pronta no `abrir_no_gretl.inp`.

### 6. Cobertura efetiva por companhia

Nova chave `company_coverage`. O `execute` grava duas tabelas descritivas, que não filtram nada.

**`cobertura_empresas`**, uma linha por companhia do universo de 337, inclusive as sem linhas e as que continuam excluídas, com o motivo:
- etapas: demonstração (histórico contábil disponível), elegível na formação (histórico utilizável), papel elegível, retorno observado, linhas finais;
- primeira e última data, sequência mais longa e número de trechos;
- perdas por motivo, incluindo saída de bolsa e quebra B3;
- alertas de série curta (limiares 4, 8 e 12) e `recuperada_v9`.

**`estado_empresa_data`**, uma linha por companhia × data.

### 7. Reavaliação das 60 e recuperação

**7a. Regra e decisão por empresa (leve, local).**
- **Funções puras novas** em `marketdata/services/universe_review.py`, testadas:
  - `classify_boundary_quotes`: classe por empresa;
  - `revise_intervals`: janelas contínuas pela mesma regra da aba Tickers (hiato > 365 dias abre nova linha), contando os BDI 02/05/06/07/08/58 do mesmo ticker e ISIN;
  - `drop_isolated_prints`: cotação isolada com preço incompatível com a vizinha, como a da Tecblu a 10× o último preço.
- **Script** `data/research/round14/reavaliar_60.py` (insumos: `round5/selection.parquet`, `cotacoes_classificadas.parquet` e as ZIPs COTAHIST locais). Grava:
  - `reavaliacao_60.csv` (classe, evidência, decisão, período confiável, motivo);
  - `selection.parquet` das recuperadas (esquema de `piloto_empresas.parquet`);
  - `intervalos_revisados.parquet`;
  - `universo_v9.parquet` (o 337 com `included` atualizado e as colunas `recovered`, `review_class` e `review_reason`).
- **Esperado:** 57 + PRIO Forte = 58 recuperadas; ADH e Fictor continuam excluídas.
- **PRIO Forte:** a nova chave de preparação `company_periods` restringe as linhas a 31/03/2015–06/01/2023, com o motivo `fora_do_periodo_confiavel_da_companhia`.
- **Asserções:**
  - a revisão de intervalos não muda nenhum intervalo das 277;
  - as 277 não têm cotações BDI 58 que mudariam suas séries B3;
  - nenhuma recuperada é financeira.

**7b. Contábil: painel v10g** (estágios por companhia; as 277 não são refeitas).
1. **`data/research/round14/`:** `accounting_released` = `round5/canonical` filtrado às recuperadas (mesma regra de `research_preparation.py:146`), mais DFP 2010 e ITR 2026 lidos das ZIPs locais. Reutiliza `parse()` de `preparar_2010.py`/`preparar_2026.py`, com o filtro trocado.
2. **Projeções anexadas** (padrão de `preparar_2026.py`): novos arquivos `*_v10g` de contas, documentos e controles, sem editar os da v10f. O corte do reapresentado fica fixo em 2026-08-24.
3. **Equivalência do código atual** (o `analytical_export.py` mudou depois das rodadas): rodar de novo o piloto de 16 empresas e comparar com `pit_completo2` (cerca de 8 min).
4. **Pesado, uma rodada por vez**: `run_{pit,restated,icpc09}_recuperadas.json`, cópias dos `*_completo2` com `selection` = recuperadas, seguidas de reintegração e de `audit-gaps` sem base de comparação.
   - **Atualização de 03/10/2026, depois do [trabalho de desempenho](../../data/audits/desempenho_20261003/LEIA_ME.md):**
     - gere as configurações com `preparar_amostra.py --fora-do-onedrive --selecao <recuperadas>` e os contratos `+lineage-ref` de `desempenho_20261003/contratos/`;
     - rode com `desempenho_20261003/executar_amostra.sh <variante> atual 4 4 <rodadas>` (4 processos na regeneração e na reintegração), não com o `executar.sh` da v10f;
     - grave fora do OneDrive;
     - traga para o projeto `integration_partitions`, `reintegrado/` e `lacunas/`, mantendo a estrutura;
     - estimativa para 58 companhias: cerca de 25 min ao todo.
   - **Formato da trilha:** a v10f das 277 tem trilha embutida, e as recuperadas virão com trilha por referência. Se o painel v10g precisar de um formato só, a rodada PIT completa de validação (`C:\motor_execucoes\desempenho_20261003\pit_completa`, já com trilha por referência e valores idênticos à v10f; apagada em 04/10/2026 depois da v10g) pode servir de base para as 277; o reapresentado e o ICPC 09 teriam de ser rodados de novo (cerca de 1 h).
5. **`data/exports/v10g_20261003/entregar.py`:** painel v10f mais as linhas novas, com os mesmos auxiliares. Afirma que todas as colunas das 14.565 linhas das 277 são idênticas. Gera também o Excel v10g e `metadados_v10g.parquet` (`metadados_v10f` mais a linhagem das recuperadas).

**7c. Mercado das recuperadas** (pastas novas; nada é rodado no lugar).
- **Candidatos:**
  - `normalize_candidates` com os intervalos revisados;
  - linhagens: INPR→VIVR, CMGR→ENMT, GPCP→DEXP, CTAX→LIQO, BBRK→NEXP, OGSA→DMMO, BRTO→OIBR e outras;
  - cada linhagem é validada por evidência mecânica: mesmo CVM e CNPJ, troca no pregão seguinte, continuidade de preço. Uma linhagem que falhe fica como série separada.
  - O arquivo final é o de candidatos v8 mais as linhas novas.
- **COTAHIST** das ZIPs locais, com BDI 02/05/06/07/08/58 para os tickers recuperados. Encontrado na verificação da 7a, em 03/10/2026, e obrigatório antes da v9:
  - o `research_policy_v1.json` marca o BDI 58 como `quarantine`;
  - o `cotahist_b3_20261002/extrair.py` só mantém os códigos permitidos;
  - por isso a extração nova precisa de uma política v2 com o BDI 58 aceito como o mesmo papel, com alerta (decisão do pesquisador). Sem isso, cerca de 33 linhas de 8 companhias (Gol, Azul, CCX e outras) se perdem.
  - A política v2 vale só para a extração dos tickers recuperados. As 277 têm 53 pregões BDI 58 dentro das próprias janelas (FJTA3, FJTA4, HRTP3) e mantêm as séries da v8, para que as linhas delas continuem iguais.
  - O Yahoo v6 não tem séries para os tickers recuperados.
  - MMX: a mediana do preço salta de 1,91 (2020) para 17,53 (2021), um provável grupamento a confirmar nos eventos da B3.
- **Rede:**
  - proventos B3 (`coletar_eventos.py` reapontado, cerca de 78 códigos);
  - Yahoo para os novos símbolos. Mesmo `start`/`end`, sem `--refresh`, e os `chart_sha256` dos 281 símbolos atuais conferidos como inalterados.
- **Séries B3** de retorno total e validação contra o Yahoo (`construir.py`/`validar.py` reapontados). Os preços suplementares passam a ser os atuais mais as séries novas.

**7d. Integração.**
- **Formação v9** sobre o painel v10g e os insumos estendidos, em duas passadas:
  - sem correções, para obter as janelas do diagnóstico das etapas 1 e 4;
  - com `return_corrections`.
- **Asserções da formação:** `calendario.parquet` idêntico ao da v8 e linhas das 277 iguais às da v8, exceto as correções.
- **Base:** coluna `recovered_company` e cenário `sem_recuperadas`.
- **Diferença de método:** as recuperadas não têm mapeamentos curados. A cobertura de cada indicador fica comparada entre recuperadas e 277.

### 8. Execução, verificação e documentação

**Ordem** (revista em 03/10/2026, a pedido do pesquisador: o ponto 7 primeiro, porque define o universo sobre o qual os
pontos 1 e 4 fazem a revisão janela por janela, e tem a parte longa e incerta):
1. **Reavaliação 7a**, local e leve, com uma estimativa antecipada de impacto. A estimativa usa a COTAHIST local: quantas recuperadas passam na liquidez de 95% em cada data, com quantas demonstrações. **Parada para revisão do pesquisador**, com a tabela das 60 e a estimativa.
2. **Rodadas 7b.** Decisão do pesquisador: **as 335 (277 + 58) numa rodada só**, toda com trilha por referência (PIT, reapresentado e ICPC 09, cerca de 2 h, uma por vez). Antes de seguir, conferir que as 277 têm valores idênticos aos da v10f. Isso substitui o anexo das 58 à v10f.
3. **Coletas e séries 7c.** Podem rodar durante a 7b, porque os scripts ficam fora de `marketdata/`.
4. **Código e testes dos pontos 1 a 6, mais as travas.** Só fora das rodadas pesadas: elas conferem o hash de `marketdata/`.
5. Formação sem correções, diagnósticos 1 e 4 (já com as janelas das recuperadas), depois a formação v9.
6. `examples/prepare_didactic_panel_v9.json` (gerado por `gerar_config_v9.py`) → `data/exports/mestrado_didatico_v9_20261003/`, e depois `gretlcli abrir_no_gretl.inp`.

**Testes:**
- `tests/test_universe_review.py`;
- `tests/test_formation_panel.py`: correções, e sem a chave nada muda;
- `tests/test_estimation_common_dates.py`: população da winsorização, `maturity_basis`, colunas de tempo, alertas, crescimento, cobertura, `company_periods`, e sem as chaves = mesmas saídas;
- suíte completa com `MKL_THREADING_LAYER=sequential`.

**Travas:** formações v5 a v8 e preparações v4 a v8 idênticas (`travas/rodar_travas.py` estendido).

**Comparação v8 × v9** (`data/audits/didatico_v9_20261003/comparacao_v8_v9/`): cada linha ganha ou perdida e cada célula alterada atribuída a um dos pontos 1 a 7, com efeito nas descritivas.

**Relatório final ao pesquisador:**
- quais empresas foram recuperadas, quais continuam excluídas e por quê (tabela das 60);
- impacto em empresas, observações e período utilizável;
- quantas recuperadas passam na liquidez e na maturação.

**Documentação:**
- `LEIA_ME_BASE_DIDATICA_V9.md`, `LEIA_ME_V10G.md` e os LEIA_MEs da round14 e da revisão;
- `docs/pesquisa/UNIVERSO_277.md`, com uma seção nova sobre o universo de 335;
- READMEs de `data/audits`, `data/exports` e `examples`;
- v9 e v10g oficiais em `COMECE_AQUI.md`, `ENTREGA_FINAL` e `catalogo.json` (reversível);
- "Quinta rodada" em `ADEQUACAO_BASE_MESTRADO.md`;
- memória.

**Commit** em `v10a`, sem push.

## Arquivos principais
- **Alterados:**
  - `marketdata/services/formation_panel.py`;
  - `marketdata/services/estimation_preparation.py`.
- **Novos:**
  - `marketdata/services/universe_review.py`;
  - `data/research/round14/`;
  - `data/audits/v10g_20261003/`, com as rodadas das recuperadas;
  - `data/exports/v10g_20261003/`;
  - `data/audits/revisao_v9_20261003/`;
  - `data/audits/formacao_v9_20261003/`;
  - `data/audits/didatico_v9_20261003/`;
  - `examples/prepare_didactic_panel_v9.json`;
  - `data/exports/mestrado_didatico_v9_20261003/`.
- **Reutilizados:**
  - `instrument_candidates.normalize_candidates`, `apply_lineages` e `attach_ids`;
  - `b3_total_return.total_return`;
  - os parsers de `preparar_2010.py`/`preparar_2026.py`;
  - `executar_limitado.py`;
  - os auxiliares de `v10f_20261002/entregar.py`.

## Verificação
- Testes verdes e 9 travas idênticas.
- Piloto de 16 empresas idêntico com o código atual.
- Painel v10g: as 14.565 linhas das 277 idênticas à v10f.
- Formação v9: calendário idêntico; linhas das 277 iguais à v8, exceto as correções.
- Cada diferença v8 × v9 atribuída a um ponto; o script do Gretl roda.
- Sem as recuperadas (cenário `sem_recuperadas`), a base fica próxima de 7.398 linhas.
