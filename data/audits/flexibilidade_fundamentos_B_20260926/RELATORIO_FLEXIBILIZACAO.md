# Cenário flexível de fundamentos — comparação com v4

## Resultado e alcance

Nova candidata: `PAINEL_FUNDAMENTOS_MESTRADO_v5.xlsx`. Preserva 277 companhias e 14106 observações. No cenário de presença de 95%, são 8559 observações e 235 companhias. Retornos, liquidez, chaves, fontes brutas e painéis anteriores são preservados. Não houve downloads, imputação, regressões, winsorização ou nova seleção.

A variante estimada é separada: não preenche os campos de EBITDA validado, divulgado ou ajustado divulgado. Os indicadores calculados preservam suas fórmulas; o cenário altera limites de comparação e normalização de nomenclatura conforme autorização do pesquisador.

## O que mudou no programa

1. Tolerância optativa e versionada de até quatro unidades da escala monetária de origem por comparação: UNIDADE, MIL ou MILHAO. Não é um percentual e não se multiplica pelo número de operandos. Aplica-se o maior entre esse limite e uma precisão documental anteriormente comprovada, sem somá-los. A convenção não prova que a publicação arredondou assim.
2. Caixa, espaços e acentos podem ser normalizados na projeção, mapeamento e comparação de bases. Códigos, hierarquia, composição, sinal e período continuam controlados. A reprojeção encontrou 4.274 linhas candidatas adicionais em 70 companhias; esse número não é recuperação de indicadores.
3. EBITDA estimado = EBIT + uma fonte de D&A. Prioriza D&A validada; na ausência dela, DVA e depois DFC conforme configuração externa. Não soma as duas fontes, não aplica valor absoluto indiscriminadamente e não duplica direito de uso. Incerteza de abrangência fica identificada. Conflitos conhecidos nos candidatos ou entre DVA/DFC continuam impedindo a estimativa quando não explicados.
4. A evidência da rota escolhida acompanha margens e múltiplos. D&A já validada não se torna hipotética por existir uma alternativa rejeitada. A hipótese adicional só é registrada quando utilizada.
5. As rotas TTM continuam avaliando anual exato, quatro trimestres no mesmo corte e anual anterior + acumulado atual − comparativo. Datas distintas de publicação não impedem a soma. Quatro valores em linhas com cortes diferentes não provam compatibilidade no corte atual; margens e posições não são somadas como fluxos.
6. O piloto detectou excesso de diagnósticos de igualdade na linhagem e estouro de página Parquet. Comparações que não usam a tolerância deixaram de replicar esse diagnóstico; comparações relevantes permanecem rastreáveis. Os gravadores produtivos passaram a limitar páginas e grupos de linhas, sem truncamento.
7. Equivalências semânticas já aprovadas agora usam a mesma normalização tanto para reconhecer o alias quanto para formar sua assinatura canônica. Uma composição incorreta dessas etapas gerava conflito artificial de nomes; o teste sintético cobre as opções antiga/nova, corte anterior à evidência e conceito diferente. A regressão real preservou os dois TTM de R$ 172,06 milhões, sem nova aprovação de abrangência nem alteração do valor de origem.

## Cobertura de campos existentes — presença 95%

| variavel | v4 | nova | diferenca |
| --- | --- | --- | --- |
| revenue_ttm | 6937 | 7248 | 311 |
| ebit_ttm | 6304 | 7040 | 736 |
| net_income_total_ttm | 6560 | 7220 | 660 |
| dda_income_ttm | 3492 | 3628 | 136 |
| ebitda_ttm | 2996 | 3474 | 478 |
| ebitda_margin | 2859 | 3351 | 492 |
| net_debt_ebitda_identified | 2660 | 3082 | 422 |
| capex_ttm | 2745 | 2795 | 50 |
| fcf_ttm | 2412 | 2472 | 60 |
| roic | 0 | 0 | 0 |
| roic_proxy | 455 | 601 | 146 |
| roic_research | 4002 | 4581 | 579 |

## Variantes estimadas — presença 95%

| variante | observacoes | companhias |
| --- | --- | --- |
| dda_estimated_ttm | 5720 | 212 |
| ebitda_estimated_ttm | 5371 | 212 |
| ebitda_margin_estimated | 5209 | 210 |
| net_debt_ebitda_estimated_identified | 4870 | 202 |

Essas contagens incluem observações em que a D&A validada já estava disponível. Não devem ser somadas às contagens validadas. Disponibilidade da estimativa não comprova sua abrangência econômica.

## Conjunto pretendido e retornos

Conjunto validado: ROIC research, EBITDA TTM, margem EBITDA, dívida identificada líquida/EBITDA, Capex TTM, FCF TTM e lucro total TTM. A especificação estimada substitui apenas EBITDA, sua margem e seu múltiplo pelas variantes estimadas. ROIC estrito e proxy não preenchem research. São especificações diferentes, apresentadas lado a lado; não há seleção pelo retorno observado.

| version | specification | horizon | observations | companies |
| --- | --- | --- | --- | --- |
| Anterior | Seis + lucro total | 3 | 478 | 53 |
| Anterior | Seis + lucro total | 6 | 467 | 53 |
| Anterior | Seis + lucro total | 12 | 441 | 50 |
| Nova candidata | Seis + lucro total | 3 | 585 | 55 |
| Nova candidata | Seis + lucro total | 6 | 572 | 55 |
| Nova candidata | Seis + lucro total | 12 | 539 | 51 |
| Nova candidata | Seis estimados + lucro total | 3 | 946 | 71 |
| Nova candidata | Seis estimados + lucro total | 6 | 921 | 71 |
| Nova candidata | Seis estimados + lucro total | 12 | 866 | 67 |

Cobertura por ano, companhia, variável e horizonte está nos arquivos `cobertura_*`. A quantidade de linhas não comprova adequação estatística; atrasos de recebimento, versões originais ausentes e limitações dos ajustes Yahoo permanecem sinalizados.

## Quatro trimestres e lacunas intermediárias

Janelas que antes tinham quatro valores trimestrais nas linhas históricas, mas não TTM:

| variable | before | recovered |
| --- | --- | --- |
| fcf_ttm | 242 | 21 |
| cfo_ttm | 950 | 89 |
| ebitda_ttm | 708 | 395 |
| dda_income_ttm | 186 | 18 |
| net_income_owners_ttm | 1353 | 709 |
| revenue_ttm | 1199 | 431 |
| ebit_ttm | 1939 | 984 |
| capex_ttm | 116 | 9 |
| net_income_total_ttm | 1692 | 909 |

Essas linhas podem ter usado cortes distintos. A tabela não rotula todos os casos antigos como erro de processamento. O censo da rota no mesmo corte encontrou 0 bloqueios sem causa específica identificada segundo o verificador. Os bloqueios remanescentes e seus documentos ficam em `remaining_four_quarter_blocks.parquet`.

| variable | gap_kind | before | recovered | companies_recovered |
| --- | --- | --- | --- | --- |
| net_income_total_ttm | internal_sequence | 1676 | 651 | 128 |
| capex_ttm | internal_sequence | 947 | 45 | 8 |
| capex_quarter | sandwich_immediate | 265 | 0 | 0 |
| net_income_owners_ttm | internal_sequence | 1809 | 559 | 115 |
| capex_ttm | sandwich_immediate | 158 | 11 | 8 |
| ebit_quarter | internal_sequence | 130 | 0 | 0 |
| cfo_quarter | internal_sequence | 715 | 0 | 0 |
| net_income_owners_ttm | sandwich_immediate | 501 | 233 | 106 |
| revenue_quarter | internal_sequence | 134 | 3 | 1 |
| cfo_ttm | sandwich_immediate | 326 | 61 | 45 |
| net_income_owners_quarter | internal_sequence | 472 | 33 | 17 |
| ebitda_ttm | sandwich_immediate | 307 | 144 | 78 |
| dda_income_ttm | sandwich_immediate | 217 | 67 | 44 |
| ebitda_quarter | internal_sequence | 1810 | 177 | 58 |
| fcf_quarter | sandwich_immediate | 279 | 0 | 0 |
| dda_income_quarter | internal_sequence | 1807 | 177 | 58 |
| net_income_total_ttm | sandwich_immediate | 487 | 283 | 131 |
| dda_income_ttm | internal_sequence | 1852 | 167 | 44 |
| cfo_ttm | internal_sequence | 1922 | 34 | 18 |
| revenue_quarter | sandwich_immediate | 139 | 4 | 4 |
| net_income_total_quarter | sandwich_immediate | 159 | 3 | 3 |
| fcf_ttm | sandwich_immediate | 167 | 19 | 14 |
| cfo_quarter | sandwich_immediate | 253 | 0 | 0 |
| capex_quarter | internal_sequence | 779 | 56 | 5 |
| revenue_ttm | sandwich_immediate | 498 | 158 | 78 |
| dda_income_quarter | sandwich_immediate | 310 | 36 | 22 |
| revenue_ttm | internal_sequence | 1135 | 286 | 76 |
| ebit_ttm | internal_sequence | 1927 | 744 | 141 |
| ebit_ttm | sandwich_immediate | 577 | 263 | 129 |
| ebitda_quarter | sandwich_immediate | 325 | 36 | 22 |
| net_income_owners_quarter | sandwich_immediate | 263 | 23 | 20 |
| ebit_quarter | sandwich_immediate | 203 | 1 | 1 |
| fcf_quarter | internal_sequence | 940 | 53 | 3 |
| net_income_total_quarter | internal_sequence | 139 | 0 | 0 |
| fcf_ttm | internal_sequence | 1354 | 47 | 9 |
| ebitda_ttm | internal_sequence | 2443 | 516 | 110 |

As contagens são por campo e incluem dependentes; não representam problemas econômicos independentes. `continuity_before_after` distingue recuperações, novas restrições e ausências antigas que se tornaram internas porque suas extremidades passaram a estar disponíveis.

## Comparação integral

| change | observations |
| --- | --- |
| Alterada | 587 |
| Nova variante estimada | 112848 |
| Nula preservada | 759231 |
| Preservada | 750166 |
| Recuperada | 27421 |
| Restringida | 149 |

As oito novas colunas estimadas são classificadas separadamente, inclusive quando nulas. Nenhuma célula antiga é preenchida por simples cópia da v4. As diferenças numéricas e motivos estão em `comparacao_celulas.parquet`; componentes, documentos e rotas permanecem no formato longo.

O cache de conciliações foi reavaliado antes dos derivados. De 2598 grupos, 2577 reproduziram o tratamento anterior. Os 21 restantes tinham somente a antiga restrição de lucro bruto propagada para receita; a regra produtiva já preservava a receita sem localizar nela o erro. Foram atualizadas 21 linhas dessa família, separadamente de 520 linhas que mudaram sob a tolerância autorizada. São linhas de controles contábeis, não observações do painel nem recuperações independentes. Não restaram diferenças de cache sem explicação liberadas automaticamente. Evidência: `statement_controls_scale4/changes.parquet` e `groups.parquet`.

## Validação executada

- Suíte: ====================== 347 passed, 2 warnings in 17.20s =======================
- Piloto produtivo final: oito companhias, 480 observações; identidades de EBITDA e controle negativo GPA aprovados. A primeira tentativa falhou na gravação Parquet e foi preservada; `pilot_v2` passou após a correção genérica, e `pilot_v4` repetiu os controles com o cache final.
- Conferência independente do piloto: 33 valores reproduzidos em CSVs originais, dois controles restritos preservados, 239 linhas de origem examinadas.
- A normalização final de aliases recebeu teste real adicional em `alias_regression_verified.parquet`, após o piloto. As tentativas completas interrompidas foram mantidas, sem promover seus dados; a saída canônica é somente `regenerated_v4`.
- As 26 rotas dos 13 novos conflitos de TTM básico foram reproduzidas em 72 linhas dos CSVs originais (`route_conflict_independent.json`). A diferença mínima é R$ 5 mil, acima dos R$ 4 mil aplicáveis a essas fontes; a máxima é R$ 11,347 milhões. Isso evidencia a contradição, sem provar qual base é economicamente preferível. Uma restrição adicional de lucro dos controladores permanece por revisão pertinente de comparativos sem ponte reconciliada. A aba “Novas restrições TTM” mostra os valores das alternativas.
- Conferência estratificada final: 61 células, 41 companhias, 375 linhas CSV e 0 linhas documentais. Resultados: {"not_reproduced_by_auditor": 8, "restricted_not_released_by_arithmetic": 8, "passed": 45}. Aritmética e origem não provam comparabilidade econômica.
- Os 45 resultados preenchidos da amostra foram reproduzidos. Oito casos nulos permitiram conferir a aritmética sem autorizar sua liberação; outros oito casos nulos têm árvore interrompida por restrição e o auditor aritmético não produz um número. Esses oito não são testes de valor aprovados nem valores preenchidos sem verificação.
- A normalização também tornou visíveis divergências DVA/DFC antes não reconhecidas pelo comparador literal de acumulados. Permaneceram restritas 17 células de D&A (10 trimestrais e sete TTM), em três companhias. `new_DDA_restrictions_source_windows.parquet` preserva 76 candidatos originais, janelas, documentos e sinais, todos conhecidos no corte. Seus dependentes estão nas 149 células restringidas da comparação integral; não são 149 conflitos independentes. A diferença entre as fontes não localiza, sozinha, um erro econômico: falta reconciliação de abrangência para liberar esses casos.
- Um teste AppTest excedeu três segundos durante concorrência com o piloto; a suíte foi repetida sem essa concorrência. Não se ampliou o timeout nem se mudou a expectativa para aprovar o teste.
- Os 40 testes de controles finais também passaram. Uma tentativa anterior encontrou bloqueio de acesso à pasta temporária padrão antes de um teste; a execução com pasta temporária isolada no projeto passou. Os logs das tentativas foram preservados.
- Os 66 testes direcionados de TTM/rotas passaram. O piloto foi retomado com reutilização das 24 partições e igualdade dos valores, tipos e nulos. A assinatura distingue caminho relativo e absoluto da configuração: repetir a mesma grafia do comando é necessário; uma variação é rejeitada explicitamente.
- A execução integral também foi retomada: 831 partições reutilizadas, nenhuma recalculada, mesma assinatura, valores/tipos/nulos idênticos e chaves longas únicas (`full_resume_validation.json`).
- `whole_universe_checks.json` registra identidades, integridade das chaves, GPA e disponibilidade dos componentes no corte. A interface foi exercitada por AppTest, não por inspeção visual em navegador.
- O Excel é reaberto e confrontado com todas as linhas, valores, nulos e formatos das tabelas canônicas. A conferência visual usa recortes do arquivo salvo; não substitui a validação dos dados.
- Conferência final do Excel: 23 abas verificadas integralmente; inspeção visual dos recortes de apresentação, painel, dicionário, seleção, cobertura, retornos e comparação de EBITDA. Não houve inspeção visual de todas as 14.106 linhas, que foram verificadas automaticamente.

## Limitações remanescentes

Persistem conflitos de fontes ou versões, falta de componentes no corte, falta de detalhamento de Capex e restrições tributárias do ROIC. D&A estimada pode ter abrangência diferente do EBIT, inclusive capitalização ou operações descontinuadas não inteiramente segregadas. A evolução histórica fica em diagnóstico contínuo, sem autorização automática por aparente estabilidade e sem exclusão de extremos.

O limite de quatro unidades é absoluto: em contas pequenas, uma diferença aceita pode ter peso relativo grande. Não foi criado um limite percentual oculto. As magnitudes, fontes e motivos permanecem disponíveis; aceitação pela convenção não é uma certificação de arredondamento nem preenche componentes ausentes.

Casos com quatro trimestres históricos e TTM ausente devem ser lidos com os componentes efetivamente disponíveis no corte atual e as divergências entre rotas. Não foram preenchidos por soma cega. As pendências específicas estão no catálogo de ausências e na linhagem. Ausência de componente localizado não é apresentada como prova de que a fonte jamais o divulgou.

As fórmulas de ROIC estrito, proxy e research permanecem iguais. Não se criou uma alíquota normativa para preencher resultados negativos. A cobertura estimada é um cenário autorizado para avaliação, não uma confirmação documental de EBITDA nem uma aprovação definitiva de modelo econométrico.

## Arquivos e reprodução

Planilha: `PAINEL_FUNDAMENTOS_MESTRADO_v5.xlsx`. Canônico: `painel_fundamentos.parquet`. Linhagem: `regenerated_v4/analytical_long.parquet`. Configuração: `run.json`, `policy_B_scale4.json` e dicionários por etapa. Comandos de execução, retomada, interface e exportação: `LEIA_ME.md`. Preservação das entradas e hashes: manifesto da entrega.
