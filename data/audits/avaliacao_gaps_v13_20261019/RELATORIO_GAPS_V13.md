# Avaliação dos gaps restantes da v13 e revisão das políticas (19/10/2026)

## Escopo e método

- **Bases avaliadas:**
  - a base v13: 9.368 linhas de 320 companhias, ampliado 9.197, mercado 8.121;
  - a formação v13: 18.299 linhas de 427 companhias;
  - o painel contábil v13: 19.211 linhas de 428 companhias.
- **O que se fez:** para cada grupo de ausência, a contagem, exemplos, a regra que o controla (arquivo e linha), a classificação e o efeito estimado de uma mudança.
- **Classificação:**
  - **justificada:** pela definição do indicador ou pela falta de fonte;
  - **erro:** de origem ou de código;
  - **escolha:** regra metodológica.
- **Levantamento:** reproduzível em [levantar_gaps.py](levantar_gaps.py).
  - Saídas: [gaps_por_grupo.csv](gaps_por_grupo.csv), [funil_v13.csv](funil_v13.csv), [quase_liquidez.csv](quase_liquidez.csv), [zeros_marcador.csv](zeros_marcador.csv) e [resumo_levantamento.json](resumo_levantamento.json).
  - A leitura foi só leitura, preguiçosa e por companhia.
- **Decisões do pesquisador (19/10):**
  - maturação fora da base principal;
  - liquidez afrouxada: presença de 90% e 6 meses de histórico;
  - ativo do ano anterior no escopo individual depois da passagem ao consolidado, como hipótese marcada;
  - executar as correções numa versão nova (v14).

## 1. O funil da base v13

| # | Etapa | Removidas | Restam | Companhias |
|---|---|---:|---:|---:|
| 3 | Referência ambígua | 1 | 18.298 | 427 |
| 4 | Fora do período confiável da companhia | 48 | 18.250 | 427 |
| 8 | Sem candidato listado | 1.548 | 16.702 | 422 |
| 10 | Sem série de preços no provedor | 4 | 16.698 | 422 |
| 11 | Histórico de liquidez incompleto | 948 | 15.750 | 414 |
| 12 | Liquidez abaixo do limite | **4.019** | 11.731 | **352** |
| 13 | Retorno suspenso | 95 | 11.636 | 352 |
| 14 | Instrumento ou retorno indisponível | 125 | 11.511 | 351 |
| 16 | Ponta sem negócio observado | 82 | 11.428 | 350 |
| 17–20 | Features (lacuna interna, ausente, tardia, escopo misto) | 793 | 10.635 | 340 |
| 23 | Maturação (4 formações elegíveis anteriores) | **1.267** | **9.368** | **320** |

Nenhuma regra é um erro de programação. Os motivos são acoplados: sem instrumento não há retorno, e um insumo ausente gera três rótulos. Por isso as contagens por motivo são maiores que as linhas.

Das 8.931 linhas excluídas, só 1.517 saem por um único motivo. Delas, 1.267 saem por maturação, 192 por ROA tardio, 54 por ponta sem negócio, 3 por escopo misto e 1 por período da companhia.

**Etapas que nunca disparam (sem efeito, mantidas):**
- `repeated_investment_window` e `another_signal_in_quarter`: a chave é companhia × data trimestral;
- `stale_statement`: a idade máxima na base é de 184 dias, contra o limite de 200.

## 2. Avaliação por grupo

### Ausências justificadas

| Grupo | Quantidade | Por que existe | Regra |
|---|---:|---|---|
| Sem candidato listado | 1.548 linhas, 215 companhias | 834 são depois da deslistagem (em 751 não há negócio da raiz do ISIN), 525 antes do IPO e 230 em intervalos sem negócio | `instrument_candidates.normalize_candidates` |
| Liquidez abaixo do limite | 4.019 | A presença é medida em negócios da B3 (sem o artefato do volume do Yahoo): em 3.870 linhas a contagem própria de pregões confere a até 5 | `formation_panel.yahoo_liquidity`; `estimation_preparation.py:516` |
| Retorno suspenso | 95 | Eventos sem ajuste confiável (E10, E17c, E08) | `inputs.return_corrections` |
| Fecho ausente na ponta | 51 | Deslistagens reais (FIBR3, AMBV3, LINX3, GNDI3, BRML3, SQIA3, NTCO3 e outras) | `build_returns` |
| ROA tardio | 192 | O documento só foi conhecido depois da formação (mediana de 130 dias); a versão 1 existe só nos metadados da CVM | `estimation_preparation.py:437-441` |
| Feature ausente em 2011 (T1 a T3) | ~569 | Não há ITR de 2010 nos dados abertos: sem ativo do ano anterior, não há ativo médio | `quarterly_research.py:365` |
| Rotas divergentes | 28 lucros | Conflitos reais: 20 de 28 são de 2011 (reapresentação de 2010), com diferença mediana de 5,6%. A tolerância de 0,5% não é o limite que corta: em 1%, recuperam-se 2 células, nenhuma selecionada | `knowledge_quarters.py:860-872`; `route_relative_tolerance` |
| Base sem ponte ou reapresentação misturada | ~103 lucros e 129 FCO; 40 com operandos completos | O waiver só aceita operandos todos posteriores à reapresentação; a mistura antes/depois continua bloqueada, como deve | `comparability_policy.py:97-122` |
| Documento ou janela nunca publicados | 103 lucros | Companhias novas sem DFP anterior, anos fiscais não civis no fim da série, janelas não arquivadas | — |
| Crescimento com receita anterior ≤ 0 | 721 | Holdings sem receita (Bradespar, Eletropar, Cemepe…): definição do indicador | `quarterly_research.py:40-50` |
| B/M com PL ≤ 0 | 739 | Convenção Fama-French (decisão da v12.3) | `positive_numerator` |
| Valor de mercado ausente | 41 | Capitalização documental ausente ou restrita (IGB, Enauta, Schulz) | FF3 |
| Fatores NEFIN | 208 linhas com saída em 30/09/2026 | A safra termina em 08/09/2026; só os retornos ajustados ficam nulos | — |

### Erros (corrigidos na v14)

| Grupo | Quantidade | Erro | Correção |
|---|---:|---|---|
| JSL 2012–2020 | 32 linhas limpas (44 fora da base) | O Yahoo só tem JSLG3 a partir de 2020-09. A série JSLG3.B3 existe (`serie_b3_20261002`), mas não foi ligada à formação, e a cobertura fica zero | Ligar as séries B3 dos papéis sem cobertura do Yahoo (JSLG3, NATU3, MOVI3), conferindo a identidade do emissor |
| Quebra de ajuste na série B3 | 45 linhas limpas (62 no total) e parte de 225 momentos nulos | Eventos não registrados na série: a JBS tem 11 dividendos fora do registro; também LAME3, BRPR3 e BLUT3 | Acrescentar os eventos com evidência (B3 ou RI) |
| Zeros-marcador nos comparativos | 36 ativos do ano anterior e 60 receitas comparativas | O comparativo vem como 0, mas o documento original da janela traz valor não nulo. O zero era lido como valor (ex.: Raia Drogasil 2016-03: comparativo 0 contra 1,97 bilhão) | Restringir o zero (fica ausente, nada é preenchido) |
| `restricted_overlapping_context` | 5 lucros (4 selecionados: CELGPAR ×3, CEB) e 3 FCO | Uma linha restrita duplicada do mesmo período bloqueia uma rota cujos operandos são todos válidos (CELGPAR 2024: 48,73 + 10,94 − 11,01 = 48,66 milhões) | Chave nova: a linha restrita deixa de bloquear quando os operandos selecionados são válidos, com marca de hipótese |
| Rótulos e candidatos | 174 rótulos trocados, 176 linhas de 2011 e 42 de 2026 | 174 linhas com razão de liquidez `below_threshold` aparecem como histórico incompleto. A censura à esquerda de 2011 não reconhece o papel que negocia desde 2010. O fim de cobertura em 2025-12-30 fecha papéis ilíquidos que negociam em 2026 | Corrigir (sem efeito na base v13; com 6 meses de histórico, a censura de 2011 passa a importar) |

### Escolhas metodológicas (decisões de 19/10)

| Regra | Efeito na v13 | Decisão |
|---|---|---|
| Maturação de 4 formações elegíveis anteriores (`estimation_preparation.py:585-602`) | 1.267 linhas e 20 companhias, com a contagem de 0 a 3 distribuída por igual. A 2012 perde 565 linhas, porque 2011 não forma ativo médio. Nenhuma regressora precisa dela: TTM e ativo médio já carregam o histórico | Fora da base principal; o cenário `com_maturacao_4` reproduz a regra. A avaliação fora da amostra continua com o treino contado ex ante |
| Presença ≥ 0,95 | 229 linhas entre 0,90 e 0,95 (325 pela melhor classe candidata; 98 companhias) | Limite de 0,90 |
| 12 meses completos de histórico de liquidez | 355 linhas líquidas na janela disponível (IPOs: Sendas, Serena, Azul, LWSA, Priner) | 6 meses (182 dias) |
| Ativo do ano anterior sem mistura de escopo | 141 células de ROA, FCO/ativo e ativo médio (59 selecionadas), nos 3 trimestres seguintes à passagem do individual ao consolidado (BIOMA 2017, BR_CVM_002577 2020) | Saldo individual do ano anterior como hipótese marcada, com cenário que o exclui |

### Mantidas, com cenário ou verificação

- **Ponta sem negócio (54 linhas):** em 51 há negócio na B3 a até 5 pregões. Exigir negócio na ponta é a definição do retorno, por isso a regra fica e entra um cenário com tolerância de 5 pregões.
- **Beta com menos de 24 meses (67 linhas):** 40 têm de 19 a 23 meses, e há antecessoras não emendadas (AMBV3, IMCH3, JPSA, ALLL3). Verificar se cabem nas sucessões documentadas.
- **Regra de tempo do ROA:** `available_from ≤ signal_date` (2 linhas atrasadas em 1 dia). Está certa: o sinal é decidido na data de formação.
- **Referência ambígua (1 linha, Eletropar 2014-06):** a lista está pendente desde a v11.3. Verificar.

## 3. Efeito esperado na v14 (ordens de grandeza; cada linha conferida na trava)

| Mudança | Tipo | Linhas a mais na base (aprox.) |
|---|---|---:|
| Maturação fora da principal | escolha | +1.267, mais o efeito em cadeia das demais |
| Presença de 0,90 | escolha | +229 a 325 |
| 6 meses de histórico | escolha | +133 a 215 |
| Ativo anterior individual | escolha (hipótese marcada) | +~59 células selecionadas |
| JSL e séries B3 ligadas | correção | +~32 a 41 |
| Eventos da série B3 | correção (com evidência) | até +45 |
| Zeros-marcador | correção | crescimento e ativo médio (alguns ficam ausentes por outra rota) |
| `restricted_overlapping_context` | correção | +4 a 8 |

## 4. O que a v14 fez (19/10/2026)

Resultado: base v14 com 11.124 linhas de 346 companhias (v13: 9.368 de 320); ampliado 10.890, mercado 9.001. Nenhuma linha sai ([LEIA_ME da base v14](../../exports/mestrado_didatico_v14_20261019/LEIA_ME_BASE_DIDATICA_V14.md)).

### Correções necessárias

| Grupo | Feito | Efeito na base |
|---|---|---:|
| JSL 2012–2020 | Série JSLG3.B3 ligada ao intervalo de 2011 a 2020, com a identidade conferida. NATU3 e MOVI3 ficam no Yahoo (o retorno existente não muda) | +33 linhas |
| Rótulos e candidatos | Censura de 2011 (57 candidatos), fim de cobertura de 2026 (29) e rótulo do histórico pela razão da formação | +68 linhas |
| `restricted_overlapping_context` | Chave `restricted_context_action`: 1.163 células no PIT recuperadas com marca. 17 células passam a NA por rotas divergentes, fora das variáveis dos modelos | 12 linhas com a marca, nenhuma linha nova só por isso |
| Zeros-marcador | No ativo: tratados como ausentes na hipótese de escopo, com o saldo individual. Na receita comparativa: mantidos como ausência justificada (o crescimento é definição do mesmo documento) | incluído na hipótese de escopo |
| Quebra de ajuste na série B3 | **Não feito.** Os proventos da JBS de 2020 a 2025 não estão na API da B3 (só 10 registros, de 2008 a 2019). Sem evidência, a quebra continua | — |

### Escolhas metodológicas

| Regra | Feito | Efeito na base |
|---|---|---:|
| Maturação | Fora da principal; cenário `com_maturacao_4` (9.838 linhas) | +1.267 linhas |
| Liquidez | Em dois níveis: a regra da v13 e, só quando nenhum papel passa nela, presença de 0,90 ou 6 meses. A leitura direta trocava o papel de 134 linhas já selecionadas e foi descartada (ponto para o pesquisador confirmar). Cenário `liquidez_v13` (10.712) | +342 linhas |
| Ativo do ano anterior com troca de escopo | Hipótese marcada; cenário `sem_ativo_anterior_individual` | +52 linhas (46 só por isso) |

### Mantidas sem mudança

- Ponta sem negócio: o cenário de tolerância de 5 pregões não foi implementado.
- Beta com menos de 24 meses.
- Referência ambígua da Eletropar.

As três seguem na [seção 9 das pendências](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md).

**Conferência das regras da v13 sobre a base v14:** filtrando a base v14 por `prior_eligible_formations >= 4` e sem as três marcas novas (`liquidez_flexivel`, `ativo_anterior_individual`, `contexto_restrito_superado`), ficam 9.589 linhas:
- 9.361 das 9.368 da v13. As 7 que faltam são linhas da v13 que agora têm a marca `contexto_restrito_superado`;
- 27 da JSL;
- 201 de maturação em cadeia: as formações anteriores admitidas pelas regras novas entram na contagem ex ante. O cenário `com_maturacao_4` refaz a contagem de forma completa.

### Efeito na estimação

- O t do ROA no modelo básico sobe de 2,66 para 4,20 (MQO com efeito de data) e de 2,54 para 2,86 (Fama-MacBeth). Com a maturação da v13 sobre a base v14, fica em 3,31 e 2,21: parte do ganho vem das linhas que só entram sem a regra de maturação.
- Fora da amostra, nenhum modelo bate a média de forma relevante: o maior R² é +0,0013.
