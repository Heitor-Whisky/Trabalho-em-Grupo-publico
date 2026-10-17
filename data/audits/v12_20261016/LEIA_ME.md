# v12 — registro da rodada (em andamento)

Plano aprovado em 16/10/2026 (fases 0 a 6). Esta pasta guarda os insumos, os scripts e as conferências da v12. A fase 0 (insumos externos congelados: NEFIN e capitalização do FF3) está em `data/research/nefin_20261016` e `data/research/ff3_capitalizacao_20261016` (commit beaf48e).

## Fase 1 — motor contábil

Toda mudança fica atrás de uma chave desligada por padrão. Com as chaves desligadas, o código novo reproduz o anterior (piloto A contra A0, abaixo) e as travas históricas v4 a v11.4 continuam idênticas (`data/audits/desempenho_20261016/travas_v12_fase1`, 344 s, salvo a exceção conhecida da formação v11-a sem correções).

| Item | Chave | Onde | O que faz |
|---|---|---|---|
| 1.1 Semente | `deterministic_basis` (política de comparabilidade) | `analytics/accounting_basis.py`, `analytics/precision.py` | Compara os períodos sobrepostos em ordem, uma vez por par não ordenado, e lê as origens em ordem. A trilha deixa de depender de `PYTHONHASHSEED` |
| 1.2 Trilha por consulta | `basis_evidence_scope: consulted` | `accounting_basis.check` | Cada conferência grava só as comparações que consultou e as dos seus documentos, em vez da lista acumulada da variável |
| 1.3 Integração por partes | `integration.company_partitions_input` (rodada) | `services/analytical_export.py`, `services/derived_regeneration.py` | A passagem do contrato lê os arquivos de cada companhia das etapas; o painel longo intermediário não é gravado |
| 1.4 Escopo por operando | `operand_level_individual_equivalent` (política de escopo) | `analytics/scope_policy.py`, `knowledge_quarters`, `accounting_basis`, `research_indicators`, `comparability_policy` | Nas janelas listadas, uma observação consolidada lê o individual do mesmo documento, com a hipótese `scope_operand_individual_equivalent` |
| 1.5 Tarefas do E07 | `fiscal_quarter_end_years`, `route_relative_tolerance` (política) e catálogos | `knowledge_quarters`, `comparability_policy`, `e07/` | Rota TTM fiscal para exercício que termina em março, junho ou setembro; tolerância relativa com teto em unidades; Cemig 9M20 e 3T20; Camil; datação E2 |
| 1.6 Controladores | `owners_total_without_nci` (política dos controles) | `services/accounting_controls.py`, `knowledge_quarters`, `comparability_policy` | Com 3.11.01 e 3.11.02 zerados contra 3.11 diferente de zero e o PL de não controladores zero no mesmo documento e data, controladores = total, com a hipótese `owners_equal_total_no_nci_proven` |
| 1.7 Escala | catálogo de regras v4 | `escala/` | Fator 1000 em todas as contas monetárias dos documentos com escala declarada errada, provada pelos comparativos da própria companhia |

### 1.4 Escopo por operando (`escopo/`)

- **Política:** `scope_policy_v12.json` = a v11 mais os 39 documentos de 17 companhias do tema E06 (56 janelas). O `montar_politica_escopo_v12.py` confere que cada janela listada tem o consolidado zerado ou restrito e linhas individuais (`montagem.json`).
- **Mecanismo:** antes de qualquer filtro de escopo, as linhas consolidadas da janela saem e cada linha individual ganha uma cópia consolidada com o mesmo `canonical_id` (a trilha aponta para a linha individual publicada) e a evidência. O nome da conta é conferido como individual e a assinatura usa o nome canônico. Uma janela com consolidado disponível diferente de zero, ou sem individual, não é trocada (fica no registro como recusada).
- **Uma rota com o operando individual nunca anula uma rota só com consolidado:** quando as duas discordam, fica a consolidada e a outra vai para a trilha (`rejected_scope_operand_alternatives`, aviso `scope_operand_route_contradicted_by_consolidated_route`). Vale para o trimestre (direto contra diferença), o TTM, a conferência DVA × DFC da D&A e a estimativa da D&A (`estimated_ebitda`). Na estimativa, a fonte lida pelo operando sai quando há outra consolidada, e a conferência por período não compara um lado do operando com um consolidado. A revisão do piloto achou o caso que motivou isso: a D&A estimada da LCAM em 30/06/2017, no reapresentado. É o mesmo princípio já usado para a hipótese de continuidade contrariada por janela publicada.
- **Mills, ITR 2T11 (doc. 10588):** o consolidado de 2011 não é modelo zerado. A receita do 6M11 é 308.985 mil no consolidado e 308.843 mil no individual, e só o lucro coincide (44.755 mil). Por isso não cabe nem a ausência documentada de consolidado nem o operando individual (a janela que falta é o exercício de 2010 consolidado, e a DFP de 2010 só tem individual). O plano previa a inclusão; a conferência mostrou essa diferença. Por decisão do pesquisador (17/10/2026), a observação lê o individual por consistência da série: os outros documentos da Mills de 2010 a 2011 são só individuais. A chave nova é `individual_for_series_consistency` (política de escopo), com a hipótese `individual_equivalent_for_series_consistency`. A formação de 30/09/2011 fica fora das datas da base e conta só para a maturação.
- **Sondagem** (PIT das 7 companhias do efeito esperado, `sondar_escopo.py`, contra a v11.2): 589 células passam de NA para valor em 38 observações; nenhum valor da v11.2 muda ou se perde (`sondagem_d.json`). O lucro TTM passa a existir na Raia 30/06/2016, na Sabesp 1T24, na CSU 1T24 a 3T24 e na Petz 1T22. O ROA da Raia passa a existir em 2011 e 2015. As sondagens `_b` e `_c` mostram os dois ajustes que levaram a esse resultado: a conferência do nome da conta individual e a regra de rota contrariada.

### 1.5 Tarefas do E07

- **Rota fiscal:** com `fiscal_quarter_end_years`, um exercício que termina em março, junho ou setembro tem TTM acumulado no fim de trimestre civil: exercício fiscal anterior + acumulado fiscal atual − acumulado fiscal do ano anterior. Afeta Cosan, São Martinho e Tereos em 2011 (só maturação).
- **Tolerância relativa** (`route_relative_tolerance`, 0,5%, decisão do pesquisador em 17/10/2026): uma diferença entre rotas é aceita quando fica dentro de 0,5% do maior valor comparado; cada aceitação é hipótese rotulada (`immaterial_route_difference_accepted`). Casos do E07, todos de 2011 e só para a maturação:
  - aceitos: BR Properties (0,008%), Americanas (0,013%), Embpar (0,39%, reapresentação embutida) e Tec Toy (0,44%);
  - restritos: Bradespar (1,1%), Braskem (1,2%), Dexxos (28%) e Recrusul (24%).
  - Opções apresentadas: 0,1%, 0,5% e 0,5% com teto de 10 unidades da escala da fonte. O teto recusaria diferenças irrisórias em companhia grande: na Cosan, as rotas do TTM de 2011–2012 diferem 27 a 29 mil em 0,9 a 4,8 bilhões (0,003%). Ele continua como opção (`max_source_units`), desligado na v12.
- **Cemig, ITR 3T21 (doc. 109865):** os comparativos de 9M20 e 3T20 tinham o erro já corrigido no 9M21 (3.11 com a parcela dos não controladores e 3.11.01 zerado). Quatro regras com os valores do anexo 1 do mesmo protocolo: lucro 1.592.816 e 579.299 mil, controladores 1.592.047 e 578.987 mil (p.4 e p.5; a p.5 está em `e07/paginas/`). O 3.11.02 do formulário confere (769 e 312).
- **Camil, DFP 136924:** o exercício terminou em 29/02/2024 e o formulário traz 28/02/2024. A data de referência do documento e das suas linhas passa a 29/02/2024 (`e07/correcao_referencia_camil.json`, aplicada pelo `preparar_v12.py`), e entram 22 regras de período para as linhas que terminavam em 28/02 e não estavam nas 30 do E07. A chave do documento (`BR_CVM_024228|DFP|2024-02-28|1|136924`) não muda, para que as regras de metadados e de controle continuem a casar. Os leitores da chave usam só a companhia e a versão, nunca a data (`documentary_accounts`, `documentary_metadata`, `reported_fundamentals`), e a preparação da base usa a coluna `reference_date`.
- **Datação E2:** o gerador do catálogo de datas da v10b datava a evidência pelo 9M da versão mais recente, contra a própria docstring. Em `e07/documentary_metadata_v4.json`, cada regra E2 é datada por max(recebimento do DFP, primeiro recebimento de um 9M do mesmo exercício que satisfaz E2). Mudam 197 regras de 13 janelas em 7 documentos, todas para mais cedo, como o E07 previa.

### 1.6 Controladores

Nos dados liberados de 2011 a 2025 há 1.612 janelas consolidadas com 3.11.01 e 3.11.02 zerados contra 3.11 diferente de zero:
- **927 (72 empresas):** o PL de não controladores (2.03.09) do mesmo documento e da mesma data é zero. A regra resolve essas.
- **95:** há não controladores, e as janelas continuam restritas.
- **590:** comparativos de ITR sem balanço na mesma data, que continuam restritos.

### 1.7 Escala (`escala/`)

- **Diagnóstico** (`diagnostico_escala.py`, `documentos.csv`): as 30 companhias com escala suspeita ou transição de escala no portão de qualidade, documento a documento. Cada documento é comparado com os comparativos que a própria companhia publicou nos documentos vizinhos. Só contam os pares entre escalas declaradas diferentes; os de balanço são o teste mais limpo, e os pares fora de 1000 são reapresentações de fluxo.
- **Critério** (`montar_regras_escala_v12.py`):
  - escala declarada UNIDADE com a companhia em MIL;
  - ao menos 3 pares e: 60% na razão 1000 nos comparativos, ou 80% só no balanço, ou 60% nas janelas republicadas;
  - nenhum par na razão 1.
- **Resultado:** 49 documentos de 18 companhias. Entre eles as sequências inteiras de ITRs de BR_CVM_003549 (3T20 a 2T26) e BR_CVM_023426 (2T23 a 2T26), que hoje estão no painel 1000 vezes menores.
  - 92.707 regras, uma por linha monetária dos dados liberados (todas as contas, para não deixar escala mista nas equações dos controles);
  - 11.539 restrições do v3 substituídas;
  - 2.119 correções do v3 mantidas.
- **Data da evidência:** o recebimento do próprio documento quando a prova está nos seus comparativos ou quando o v3 já tinha a unidade em milhares confirmada no PDF; senão, o primeiro documento em MIL que republicou as janelas.
- **Fora:** BR_CVM_010960 1T20 (o caixa não confere em 1000 e a DRE comparativa tem razões de 50 a 400) e BR_CVM_025640 DFP 2020 (empresa de prateleira). As outras marcas do portão são valor real: empresas de prateleira antes do IPO, saltos reais de porte e os modelos zerados de Rio Paranapanema e CelgPar.
- **Catálogo v4:** `documentary_control_rules_v4.json` = v3 − substituídas + escala + as 4 regras da Cemig.

### Insumos da v12 para as companhias da v11.2 (`preparar_v12.py anexos`, `anexos_v12.json`)

- Contas candidatas e documentos: os da v11.2, com só a troca da Camil (conferido).
- **Controles v8:** os v7 congelados com o efeito das regras novas, pelo método da v11: as companhias afetadas calculadas com o v3 e com o v4 mais a regra dos controladores, e as linhas que mudam substituem ou se juntam às congeladas.
  - 150 companhias recalculadas e 97.072 linhas alteradas: 92.707 de escala, 4.353 dos controladores, 4 da Cemig e 8 em consequência da Cemig (3.07 a 3.10 do 9M20 e do 3T20, antes restritas pela equação com o 3.11 errado);
  - nenhuma linha sem causa (o script para se houver);
  - nenhuma linha congelada substituída perde curadoria: o v3 recalculado reproduz todas, estado a estado.
- Política B v12 (`policy_B_v12.json`), metadados v4, escopo v12 e configurações das rodadas em `configs/`.

### Piloto da fase 1 (`piloto/`)

**Companhias (26):** as 5 do piloto da v11.2 e as afetadas por cada item:
- 1.4: as 7 do escopo por operando e a Mills;
- 1.5: Cemig, Camil, Cosan, São Martinho, Tec Toy, BR Properties e Americanas;
- 1.6: 2 com atribuição zerada;
- 1.7: 4 de escala.

**Rodadas.** São PIT e reapresentado, com insumos e configurações em `configs/run_*_piloto_*.json`:
- **A0:** o código do commit beaf48e (cópia em C:/motor_execucoes/v12_codigo_base, posta antes no `sys.path`), com os insumos da v11.2;
- **A:** o código novo com os mesmos insumos e as chaves desligadas;
- **B:** os insumos e as chaves da v12;
- **B2:** B com `PYTHONHASHSEED=12345`. Esta rodada chama `regenerate` direto, porque o CLI reexecuta com a semente 0.

**Passagens:**
- `rodar_piloto.sh` e `rodar_piloto_2.sh`: as duas primeiras passagens, com a tolerância provisória;
- `rodar_piloto_final.sh`: a final, com as decisões de 17/10 e o ajuste da D&A, e com o B2 também no reapresentado. Em 17/10, o computador travou durante a última rodada (restated_B2). As 7 anteriores tinham terminado, e todas as 110 tabelas de cada uma foram conferidas como legíveis. `rodar_piloto_final_b2.sh` refez só essa rodada, com 1 processo; o número de processos não muda os resultados.

**Resultados** (`comparar_piloto.py`, `comparacao_piloto.json`, `diferencas_B_contra_A_{pit,restated}.csv`):

| Comparação | PIT | Reapresentado |
|---|---|---|
| A contra A0 (todas as tabelas Parquet) | idênticas | idênticas |
| B contra B2, sementes 0 e 12345 | idênticas | idênticas |
| B contra A: células de variável diferentes | 4.636 | 4.287 |
| NA → valor / valor → NA / valor alterado | 2.935 / 180 / 1.521 | 2.716 / 299 / 1.272 |
| Sem causa ("outra") | 0 | 0 |

**Causas das diferenças.** Cada diferença tem causa lida das trilhas:
- marca da hipótese (escopo por operando, Mills, controladores, tolerância relativa, rota fiscal);
- regra aplicada na linha (escala, Cemig, Camil);
- origem corrigida nos controles v8;
- "derivada": outra célula da mesma observação traz a marca;
- "base_contabil": a célula era NA em A só pela base contábil, e a trilha de A cita um documento corrigido da companhia;
- "trilha_cita_corrigida": a trilha de A ou de B cita o `canonical_id` de uma linha corrigida da companhia. Um exemplo é o contexto sobreposto que A restringia e B aceita; a comparação que passa não fica gravada, mas a linha de contexto fica.

As duas últimas exigem prova na trilha. Uma versão anterior, que bastava a companhia ter linhas corrigidas, foi trocada depois da revisão, porque podia absorver diferença sem causa. Com a prova exigida, as 39 células que ela absorvia (LCAM, Americanas e São Martinho pelos controladores; Odontoprev pela escala) citam linhas corrigidas.

**Perdas (valor → NA).** São rotas que passam a existir e discordam:
- BR_CVM_003549 (159 no PIT): em A, o EBIT TTM de 30/06/2021 era −300.266 reais, a soma de −300.000 da DFP em MIL com −266 dos trimestres em UNIDADE. Era valor errado da v11.2. Em B as rotas dão −566 mil e −345 mil (a companhia reapresentou trimestres de 2020) e a célula fica restrita;
- BR_CVM_023426: a D&A da DVA e da DFC passam a divergir na escala certa;
- Cosan (63, só no reapresentado): a rota fiscal discorda acima de 0,5%;
- casos isolados: 1 da BR Properties (duas rotas do lucro dos controladores), 1 da Mills e, no reapresentado, 2 da Cemig, 1 da BR_CVM_007811 e 1 da LCAM.

**Trilha (1.2, `medir_trilha.py`, `trilha.json`):**
- texto de `calculation_json` −13% no PIT e −27% no reapresentado;
- painel longo −9% e −22%;
- partições da etapa current −13% e −28%.
- **Desvio do plano:** o plano previa gravar `precision_comparisons` uma vez por companhia, com referência por sha256. O que foi feito é o escopo por consulta, mais simples e sem leitor novo. A redução é menor do que a fatia dessas comparações sugeria.

## Fase 2 — universo e insumos contábeis das companhias novas

- **Universo** (`data/research/round17`, ver o LEIA_ME de lá): 59 companhias novas, 56 sem o requisito de 5 anos e 3 antecessoras pela decisão D1 do pesquisador (17/10). Ficam fora 21 candidatas, com motivo. A seleção v12 tem 428 companhias.
- **`preparar_v12.py fontes`:** as ZIPs da CVM (DFP 2010–2025 e ITR 2011–2026), com o método da v11. A conferência do GATE (3 companhias) reproduz o congelado nos 32 arquivos. As 59 têm linhas (`fontes_v12.json`).
- **`preparar_v12.py projecao`:** a conferência do código no GATE é idêntica nas três etapas (5.828, 14.020 e 19.812 linhas). As novas, em 2011–2025, têm 18.182 linhas no basic, 42.280 no legacy e 62.520 no current (`projecao_v12.json`).
- **`preparar_v12.py anexos`:** as novas entram depois das linhas da v11.2, que ficam intactas:
  - contas candidatas: 19.561 no basic, 45.713 no legacy e 67.667 no current;
  - 668 documentos;
  - 54.598 linhas de controle, calculadas com o catálogo v4 e a regra dos controladores (213 linhas liberadas por ela);
  - as configurações das rodadas passam a usar a seleção v12.
- **Piloto das novas** (`piloto_novas/`, PIT, as 10 novas com mais meses de preço e o GATE): o GATE é idêntico ao piloto B da fase 1 nas três etapas. As novas têm de 15 a 19 observações, e o lucro TTM existe em 11 a 19 delas.


## Fase 4 — rodada contábil completa e painel v12 (17/10/2026)

- **Rodada** ([rodar_v12.sh](rodar_v12.sh), [log](rodar_v12.log), registros das etapas em [rodada/](rodada/)): PIT, reapresentado e ICPC 09 das 428 companhias, com as chaves da fase 1. Levou 2 h 17 min, com 2 processos na regeneração, sem interrupção.
- **Cópia** ([copiar_para_o_projeto.py](copiar_para_o_projeto.py), [copia_para_o_projeto.json](copia_para_o_projeto.json)): 491 arquivos (4,0 GB) com sha256 idêntico, no recorte que a v11.2 guardou. O staging foi removido com registro ([staging_v12_20261017](../../maintenance/staging_v12_20261017/LEIA_ME.md)).
- **Comparador** ([comparar_v12_v11_2.py](comparar_v12_v11_2.py), [comparacao_v12_v11_2.json](comparacao_v12_v11_2.json)): nenhuma diferença sem causa.
  - PIT: 11.068 células; reapresentado: 9.307.
  - São as regras do piloto, mais duas: `ano_anterior`, para o crescimento do painel cujo TTM de um ano antes mudou, e `regeneracao`, para o preenchimento em cascata da reintegração.
  - A primeira versão do comparador lia as trilhas inteiras e chegou a 19 GB de memória, com a máquina perto de travar. A versão final lê uma companhia por vez e tem um vigia de memória.
- **Painel v12** ([LEIA_ME_V12.md](../../exports/v12_20261017/LEIA_ME_V12.md)): sai pelo `release-panel`, com chaves novas:
  - `renamed_keys`, para a Camil;
  - `allowed_columns`, para a identificação das políticas;
  - `dictionary_supplement`;
  - `csv_outputs`;
  - `quality_gate` com `scale_explanations`.
  - O diagnóstico de escala da v12 ([escala/diagnostico_escala_v12.py](escala/diagnostico_escala_v12.py)) explica as 59 linhas de escala suspeita.
