# Base v14 (19/10/2026)

A base v14 é a [base v13](../mestrado_didatico_v13_20261018/LEIA_ME_BASE_DIDATICA_V13.md) depois da [avaliação dos gaps](../../audits/avaliacao_gaps_v13_20261019/RELATORIO_GAPS_V13.md), que revisou cada política que corta observações.
- Configuração: [prepare_didactic_panel_v14.json](../../../examples/prepare_didactic_panel_v14.json), que herda da v13.
- Painel contábil: [v14](../../audits/v14_20261019/LEIA_ME.md).
- Formação: [v14](../../audits/formacao_v14_20261019/LEIA_ME.md).
- A v13 fica preservada.

Continuam como antes:
- lucro obrigatório;
- financeiras excluídas;
- companhias em recuperação judicial incluídas;
- disponibilidade temporal;
- nenhuma ausência preenchida com zero.

## Quantidades

| Amostra | v13 | v14 | v14 − v13 |
|---|---:|---:|---:|
| Modelo básico (linhas) | 9.368 | **11.124** | +1.756 |
| Modelo básico (companhias) | 320 | **346** | +26 |
| Modelo ampliado, amostra comum (linhas) | 9.197 | **10.890** | +1.693 |
| Modelo ampliado (companhias) | 316 | **341** | +25 |
| Conjunto mercado (linhas) | 8.121 | **9.001** | +880 |
| Conjunto mercado (companhias) | 302 | **315** | +13 |

Nenhuma linha sai da base nem de nenhum conjunto. A [trava](../../audits/didatico_v14_20261019/trava_v14.json) exige que cada linha nova tenha todos os motivos de exclusão da v13 explicados por uma causa da v14 ([mudancas_de_linhas_v14.csv](../../audits/didatico_v14_20261019/mudancas_de_linhas_v14.csv)):

| Causa | Tipo | Linhas novas | No ampliado | No mercado |
|---|---|---:|---:|---:|
| Maturação fora da principal | escolha | 1.267 | 1.229 | 672 |
| Liquidez pelo nível flexível | escolha | 336 (+6 com o ativo anterior individual) | 329 | 119 |
| Candidatos corrigidos (censura de 2011, fim de cobertura de 2026) | correção | 68 | 68 | 36 |
| Ativo anterior no escopo individual | escolha (hipótese marcada) | 46 | 34 | 22 |
| JSL 2011-2020 pela série B3 | correção | 33 | 33 | 31 |

**Linhas comuns:**
- As colunas contábeis só mudam nas companhias com mudança documentada no painel v14 ou na formação.
- Os sinais só mudam nas linhas alteradas na formação. Exemplo: o beta da BrasilAgro em 2013-2015 passa a usar o histórico de antes de 2011, pela censura corrigida.
- A proveniência (`source_*`) aponta para a formação v14.
- `maturity_via_predecessor` passa a falso: sem regra de maturação, nenhuma linha amadurece pela antecessora.

**Conferência das regras da v13 sobre a base v14:** filtrando a base v14 por `prior_eligible_formations >= 4` e sem as três marcas novas (`liquidez_flexivel`, `ativo_anterior_individual`, `contexto_restrito_superado`), ficam 9.589 linhas:
- 9.361 das 9.368 da v13. As 7 que faltam são linhas da v13 que agora têm a marca `contexto_restrito_superado`;
- 27 da JSL;
- 201 de maturação em cadeia: as formações anteriores admitidas pelas regras novas entram na contagem ex ante. O cenário `com_maturacao_4` refaz a contagem de forma completa.

Cada mudança de conjunto tem a regressora e a data de disponibilidade conferidas ([mudancas_de_conjunto_v14.csv](../../audits/didatico_v14_20261019/mudancas_de_conjunto_v14.csv)). Regressora conhecida depois da formação: nenhuma, nos conjuntos em que a linha fica completa.

## Correções necessárias (erros de origem ou de código)

- **JSL pela série B3:** o Yahoo não tem JSLG3 antes de 09/2020. A série da B3 existia e não estava ligada à formação. Identidade conferida: CVM, CNPJ e ISIN; a Simpar é outra companhia.
- **Candidatos:**
  - censura à esquerda de 2011 para os papéis que negociam desde 2010 (57 candidatos);
  - reabertura dos papéis fechados no fim de 2025 que negociam em 2026 (29 candidatos).
- **Linha restrita do mesmo período:** deixa de bloquear uma rota de operandos válidos do mesmo documento ou de um posterior.
  - Recupera células como o lucro da CELGPAR de 03/2024.
  - Na base, só 12 linhas têm a marca, e nenhuma linha nova vem só disso.

## Escolhas metodológicas (decisões do pesquisador de 19/10/2026)

- **Maturação fora da principal:** `minimum_prior_usable_quarters = null`.
  - TTM e ativo médio já carregam o histórico que os indicadores pedem. A regra cortava 1.267 linhas de 20 companhias e 565 formações de 2012, porque 2011 não forma ativo médio.
  - A regra da v13 é o cenário `com_maturacao_4` (9.838 linhas). Sem as formações da antecessora do D1, é `com_maturacao_4_sem_antecessora`.
  - A avaliação fora da amostra continua com o histórico ex ante (`prior_eligible_formations`).
- **Liquidez afrouxada como nível flexível:** presença de 0,90 ou 6 meses de listagem, só quando nenhum papel da companhia passa na regra da v13 (0,95 e um ano).
  - Marca `liquidez_flexivel`: 412 linhas na base. Destas, 141 com menos de um ano de listagem (`historico_menor_que_um_ano`).
  - Cenário `liquidez_v13`: 10.712 linhas.
  - **Ponto para o pesquisador (decisão de implementação):** a leitura direta (0,90 para todos os papéis) trocava o papel de 134 linhas já selecionadas, de PN muito negociadas para ON menos negociadas. 17 delas perdiam o retorno e 5 correções auditadas deixavam de valer. Por isso o nível flexível nunca troca o papel de uma linha da regra principal ([LEIA_ME da formação](../../audits/formacao_v14_20261019/LEIA_ME.md)).
  - Entram papéis pouco negociados de companhias pequenas: WLM, Hotéis Othon, Haga, Rede Energia, Minupar.
- **Ativo do ano anterior no escopo individual:** na passagem do individual ao consolidado (ou com o zero-marcador no comparativo consolidado), o ativo médio usa o saldo individual do ano anterior.
  - Marca `ativo_anterior_individual`: 52 linhas na base. Cenário `sem_ativo_anterior_individual`: 11.072 linhas.
  - Exemplos: Raia Drogasil, CSU, Sabesp, Boa Vista, TIM.
- **Rótulo do histórico incompleto** (`diagnostic_labels` "v14"): segue a razão da formação.

Cenários das marcas novas: `sem_historico_curto` (10.983), `sem_ativo_anterior_individual` (11.072) e `sem_contexto_restrito_superado` (11.112). Os cenários `sem_maturacao` e `sem_maturacao_antecessora` saem: sem regra de maturação, seriam iguais à principal. O cenário automático `maturacao_v8` só existe com a regra.

## Estimação ([estimacao_v14_20261019](../../audits/estimacao_v14_20261019/estimar_v14.py))

Retorno de 3 meses, grade principal (winsorização 1%/99%). Estatística t (v13 → v14):

| Regressora | Conjunto | MQO com efeito de data | Fama-MacBeth | Efeitos fixos de companhia e data |
|---|---|---:|---:|---:|
| ROA | básico | 2,66 → **4,20** | 2,54 → **2,86** | −1,02 → −0,34 |
| ROA | ampliado | 2,58 → 3,83 | 2,59 → 3,06 | −0,01 → 0,54 |
| Tamanho (ln ativo) | básico | 0,50 → 0,86 | 0,47 → 0,61 | −4,07 → −4,79 |
| Momento | mercado | 3,52 → 4,19 | 2,24 → 2,60 | 2,36 → 2,65 |
| B/M | mercado | 2,47 → 2,30 | −2,03 → −1,99 | 2,41 → 2,27 |
| ln valor de mercado | mercado | −0,85 → −1,46 | −2,00 → −2,15 | −4,33 → −4,93 |

**De onde vem o ROA mais forte** ([amostra_maturacao_v13.py](../../audits/estimacao_v14_20261019/amostra_maturacao_v13.py)): com a maturação da v13 aplicada à base v14 (9.838 linhas), o t do ROA no básico fica em 3,31 (MQO) e 2,21 (Fama-MacBeth).
- Cerca de metade do ganho em MQO vem das 1.286 linhas que só entram sem a regra de maturação; a outra metade, das demais linhas novas.
- Em Fama-MacBeth, o ganho vem das linhas de maturação.
- Nas amostras por marca, o t do ROA fica entre 3,40 (`sem_liquidez_flexivel`) e 4,25 (`sem_ativo_anterior_individual`). Exceção: `sem_sinal_mercado_ajustado`, 2,78, que tira 2.620 linhas.
- O resultado depende das linhas jovens. No texto, convém mostrar a principal e o cenário com maturação lado a lado.

**Fora da amostra:** nenhum modelo bate a média histórica de forma relevante. O R² fora da amostra vai de −0,15 a +0,0013; o único positivo é o MQO agrupado do FF3 no conjunto mercado, com treino mínimo de 20. Na v13, ia de −0,16 a −0,0003. As comparações nas mesmas observações estão em `v14_mesma_amostra`.

## Pendências que permanecem

As da [v13](../mestrado_didatico_v13_20261018/LEIA_ME_BASE_DIDATICA_V13.md) que a avaliação classificou como justificadas, mais:

| Caso | Situação |
|---|---|
| Eventos não registrados na série B3 (JBS, LAME3, BRPR3, BLUT3; 45 linhas com `adjustment_break_in_window`) | Os proventos da JBS de 2020 a 2025 não estão na API da B3 (só 10 registros, de 2008 a 2019). Sem evidência, a quebra continua |
| Ponta sem negócio (54 linhas; 51 com negócio na B3 a até 5 pregões) | Exigir negócio na ponta é a definição do retorno. O cenário com tolerância de 5 pregões não foi implementado |
| Beta com menos de 24 meses (67 linhas) | Antecessoras não emendadas (AMBV3, IMCH3, JPSA, ALLL3). Falta verificar as sucessões documentadas |
| Referência ambígua (Eletropar 2014-06) | Pendente desde a v11.3 |
| Zeros comparativos da receita acumulada | Justificados: o crescimento é uma definição do mesmo documento |

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

Painel contábil: ver o [LEIA_ME do painel v14](../../audits/v14_20261019/LEIA_ME.md). Depois:

```
python data/audits/didatico_v14_20261019/preparar_metadados_v14.py
python data/audits/formacao_v14_20261019/preparar_formacao_v14.py   (e com 3 e 10 para as variantes)
cd data/audits/formacao_v14_20261019 && python -m marketdata formation formacao_v14.json && cd -
python data/audits/formacao_v14_20261019/comparar_formacao_v14.py
python data/audits/didatico_v14_20261019/montar_marcas_v14.py
python data/audits/didatico_v14_20261019/gerar_config_v14.py
python -m marketdata prepare-estimation examples/prepare_didactic_panel_v14.json
python data/audits/didatico_v14_20261019/trava_v14.py
python data/audits/didatico_v14_20261019/conjuntos_v14.py
python data/audits/didatico_v14_20261019/gerar_abrir_no_gretl_v14.py
python data/audits/estimacao_v14_20261019/estimar_v14.py data/exports/mestrado_didatico_v14_20261019 data/audits/estimacao_v14_20261019/v14
python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v14_20261019 data/audits/estimacao_v14_20261019/v14_mesma_amostra
python data/audits/estimacao_v14_20261019/amostra_maturacao_v13.py data/exports/mestrado_didatico_v14_20261019 data/audits/estimacao_v14_20261019/v14_maturacao_v13
```
