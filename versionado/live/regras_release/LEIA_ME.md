# Arquivos de regra da rodada 2 (30/11/2026)

Usados em `python -m marketdata atualizar publicar <rotulo> --regra <arquivo>` (ver `docs/operacao/ATUALIZACAO.md`, Release de regra). Os nomes são exatos desde 01/12/2026: a primeira montagem da rodada 3 mostrou que os padrões largos do EBITDA cobriam margens que só mudaram pela receita, e que a regra das quebras não cobria as consequências da receita (crescimento, giro, margens). Essas consequências ficam em `derivadas` e `colunas_derivadas`, presas à mudança da fonte. Uma regra não lista companhia.

- `ebitda_dfc_20261129.json`: D&A da DFC e EBITDA.
- `caixa_aplicacoes_20261130.json`: 5e, variáveis novas de caixa com aplicações.
- `quebras_receita_20261130.json`: 5a, receita TTM nas quebras de apresentação.

A retirada das duas versões com erro provado (5b, `data/live/versoes_fora.json`) não é regra: a publicação a reconhece pela lista e conta as células à parte.

## Rodada 4 (05/12/2026)

- `quebras_excecoes_20261205.json`: as cinco exceções da trava das quebras lidas nos documentos da 011207 e da 022012 (`data/live/quebras_excecoes.json`, versão `quebras_excecoes_20261205`; prova em `data/audits/receita_ttm_011207_022012_20261205/prova.md`). Variáveis, colunas e derivadas são as de `quebras_receita_20261130.json`; mudam o id, a data e a decisão. A publicação da rodada4 passa só esta regra (`data/audits/rodada4_20261205/LEIA_ME.md`): a 30/11 já está no painel anterior, e duas regras com os mesmos padrões dariam toda célula à primeira.

## Ativo da companhia-veículo (08/12/2026)

- `veiculo_20261208.json`: A1 do estresse de 08/12/2026. Na companhia-veículo de uma reorganização, as médias de estoque da linha e as razões que leem delas ficam NA com causa; com sucessão documentada e os doze meses inteiros depois da eficácia, entra o estoque da antecessora. A regra está em `data/live/veiculo.json`, que o preparo grava nos contratos de integração das duas visões (chave `vehicle_prior_year_stock`). Conferência no painel v17: [casos_painel_v17.csv](../../audits/veiculo_20261208/casos_painel_v17.csv).

## Rodada5: regras de 08 a 11/12/2026 com marcas (12/12/2026)

As regras de 08 e 09/12 mudam os mesmos nomes (`*_ttm`), e o recibo tem de contar cada célula na regra que a mudou (cartão de 11/12/2026, "Por causa"). Por isso cada arquivo traz `marcas`, os códigos que a regra escreve na linhagem da célula, e `causas`, as causas de lacuna que ela produz (ver `docs/operacao/ATUALIZACAO.md`, Release de regra). A regra com marcas é tentada antes das regras sem marcas.

- `conflito_rotas_20261208.json`, `rota_dre_20261208.json`, `identidade_lucro_20261208.json`, `versao_substituida_20261209.json`, `acumulado_contraditado_20261209.json` (inclui o primeiro trimestre e a DVA que decide o par): uma por arquivo de `data/live`.
- `dva_contradiz_20261211.json`: as regras curadas `DVA_CONTRADICTS_*` (004448, 3T26, vazio com causa).
- `veiculo_20261208_marcas.json`: o veículo com marcas; substitui `veiculo_20261208.json` na publicação da rodada5 (a de 08/12, só por nome, nunca foi publicada e daria ao veículo células das outras regras).
- `ebitda_divulgado_20261208.json`: só traz a entrada do dicionário de `ebitda_disclosed_ttm_restated` (`dicionario_ebitda_divulgado_20261208.csv`), coluna criada pelo último recurso do EBITDA divulgado de 08/12.

Montagem de ensaio da rodada5 com os oito arquivos (`--so-montar`, R5e): passa todas as travas; recibo por regra em [pc/parte_r5e](../../audits/conferencia_20261209/pc/parte_r5e/LEIA_ME.md).

## Veículo com ativo anterior zero ou ausente (13/12/2026)

- `veiculo_20261213.json`: a regra `veiculo_20261213` de `versionado/live/veiculo.json` (achado 7 da auditoria de 08/12/2026; dois cartões de 13/12/2026: ativo anterior zero dispara, e sem ativo anterior vale o balanço próprio mais antigo da janela de doze meses conhecido no corte). Mesmas variáveis, colunas e derivadas de `veiculo_20261208_marcas.json`, com a marca da versão nova; a publicação seguinte passa esta no lugar daquela.
- `veiculo_20261213b.json`: a regra `veiculo_20261213b` (terceiro cartão de 13/12/2026, "Só zero confirmado conta"): o ativo anterior zero só dispara confirmado pelo balanço próprio do ano anterior; se der valor, vale esse valor; sem ele, o balanço mais antigo da janela. Mesmas variáveis e colunas de `veiculo_20261213.json`, com a marca da versão nova e as bases novas da evidência; a publicação seguinte passa esta no lugar daquela.

## Conflito de rotas decidido pelo documento seguinte (13/12/2026)

- `conflito_rotas_desempate_20261213.json`: a regra `conflito_rotas_desempate_20261213` de `versionado/live/conflito_rotas_desempate.json` (cartão de 13/12/2026, "O documento seguinte desempata"). Só na visão reapresentada: onde a rota acumulada e a soma dos trimestres discordam, vale o lado que o ITR seguinte independente confirma a 5%; sem confirmação, fica a acumulada. Mesmas variáveis e derivadas de `conflito_rotas_20261208.json`, só as colunas `*_restated`, com as marcas da regra nova.

## Zero do comparativo desmentido pelo próprio período (14/12/2026)

- `zero_comparativo_20261214.json`: as 2.184 regras curadas `MECHANICAL_ZERO_CONTRADICTED_` de `versionado/live/regras_curadas.json` (geradas por `marketdata/live/zero_comparativo.py` na conferência E9i) e a chave de estágio `contradicted_zero_comparative_rules`, que o preparo grava em todas as configurações de estágio das duas visões. Cinco cartões de 14/12/2026: "NA sem confirmação própria", "Só o bloco todo zerado", "Demonstração inteira", "Sim, desde a entrega" e "O valor do próprio período". A linha zero marcada sai da disputa e vale a linha do documento do próprio período conhecida no corte (o seu zero, quando ele confirma o zero). Os padrões são `*` porque a regra vale para qualquer conta: a marca restringe a cobertura às células cuja linhagem traz o prefixo ou `contradicted_zero_replaced_by_own_period`. Desde o PR 108 (cartões de 14/12/2026 19:20 UTC, "Aceitar o comparativo" e "Aceitar tudo", medição E9l), a chave cobre também as marcas antigas `MECHANICAL_ZERO_COMPARATIVE_` (v16) e `MECHANICAL_ZERO_WINDOW_` (v17), e `lease_outside` é derivada de `gross_debt_reported`: o teste de ausência de arrendamento fora da dívida passa a rodar quando a dívida bruta ganha valor.
- `comparativo_copiado_20261214.json`: as regras curadas `MECHANICAL_COMPARATIVE_COPY_` (4.937, geradas por `marketdata/live/comparativo_copiado.py` na conferência E9o, pelos totais de 1º e 2º nível) marcam como NA o balanço comparativo consolidado que repete, em todas as contas diferentes de zero, o saldo de uma data posterior. Cartão de 14/12/2026 20:59 UTC, "Recusar a cópia (NA)", depois da E9m (003174). O prefixo entra na troca pelo próprio período (revisão do PR 109, A1): vale o balanço da própria data quando existe; sem ele (003174, 2010), NA.

## Rodada inteira da fase F (19/12/2026)

O preparo completo da rodada6 liga duas regras que a rodada5 (preparada por safra) deixou desligadas. Cada uma ganha seu arquivo, com as marcas que grava na linhagem, para a publicação contar cada célula na regra que a mudou. A montagem de ensaio (`--so-montar`) da rodada6 confere a cobertura.

- `capex_obra_concessao_20261209b.json`: a obra de concessão em ativo contratual no capex, no capex de intangível e no capex ampliado (`versionado/live/capex_obra_concessao.json`, três cartões de 09/12/2026). O fluxo de caixa livre segue o capex como derivada. As marcas são só as que mudam valor (a obra contada e a janela anterior contada como zero): a linha sem prova não muda valor (revisão de 19/12/2026, R3).
- `juiz_ebitda_divulgado_20261208.json`: o EBITDA divulgado como juiz entre DVA e DFC e como último recurso dentro do `ebitda_ttm` (cartões de 07/12, 08/12 e 13/12/2026). As marcas são os códigos do juiz, a fórmula da célula divulgada (`externally_disclosed_exact_period`) e as hipóteses que o juiz grava em `hypotheses_json` (`dda_source_DVA_selected_by_disclosed_EBITDA`, `dda_source_DFC_selected_by_disclosed_EBITDA`, `ebitda_taken_from_disclosed_without_DVA_DFC_match`), as únicas que chegam às células de EBITDA depois da integração; a D&A estimada entra nas variáveis (revisão de 19/12/2026, R1 e R2). O registro `ebitda_last_resort`, que toda célula de EBITDA leva, não é marca, porque cobriria células mudadas por outra causa. As derivadas são as de `ebitda_dfc_20261129.json`.

A versão 1 do RAD (`versionado/live/versao1.json`) não tem arquivo: os documentos dela têm chave que a rodada anterior não tem, e a publicação os aceita como documento novo da companhia.

## Dívida pela soma das contas de baixo (23/12/2026)

- `divida_pelas_filhas_20261223.json`: a chave `debt_from_children` do dicionário da rodada (cartão de 23/12/2026, "Somar se o passivo fechar"). A marca é a versão da chave, que vai ao cálculo da célula e ao de tudo o que se lê dela. Medição em [caixa_divida_20261223](../../audits/caixa_divida_20261223/LEIA_ME.md): Viver 12/2021 e Mosaico 06/2021 na base.
- `divida_outras_obrigacoes_20261223.json`: a chave `debt_in_other_obligations` do dicionário da rodada (cartão de 23/12/2026, "Somar, sem partes relacionadas"), com os nomes e as exceções de [divida_outras_obrigacoes](../../audits/divida_outras_obrigacoes_20261223/LEIA_ME.md). As parcelas `loans_*`, `debentures_*` e do arrendamento não levam a marca, porque não mudam: nessas linhas elas deixam de somar a dívida total.
- `risco_sacado_20261223.json`: a chave `supplier_finance` (cartão de 23/12/2026, "Fora da dívida, em coluna própria"), com os nomes de [risco_sacado](../../audits/risco_sacado_20261223/LEIA_ME.md). Só cria `supplier_finance_short` e `supplier_finance_long`.
- `divida_pela_nota_20261224.json`: a chave `debt_by_note` (cartões de 23/12/2026, "Somar só com a nota lida" e "Somar só o que paga juros"), com as companhias, os períodos e os valores de [divida_pela_nota](../../audits/divida_pela_nota_20261224/LEIA_ME.md). Mesma forma da regra anterior.
- `caixa_pela_dfc_20261223.json`: a chave `cash_from_cash_flow` do dicionário da rodada (cartão de 23/12/2026, "Só onde a nota explicativa confirmar"), com as companhias e os períodos de [notas_caixa.csv](../../audits/caixa_divida_20261223/notas_caixa.csv). Mesma forma da regra da dívida: a marca é a versão da chave.

## Linha que mudou de código (24/12/2026)

- `linha_documento_recente_20261224.json`: a chave `latest_document_lines` do dicionário da rodada. Corrige um defeito, sem regra nova: a conta achada pelo nome que mudou de código entre dois documentos passa a contar uma vez ([medição](../../audits/linha_repetida_20261224/LEIA_ME.md)). Na D&A da DFC, a linha que só existe em outro acumulado da janela entra no trimestre e nos 12 meses quando a DVA o prova ([medição](../../audits/linha_so_no_acumulado_20261224/LEIA_ME.md)). No capex ampliado, só onde os documentos da companhia foram lidos e provam que a linha é zero no outro acumulado: cinco células da 002429 em 2016 ([prova](../../audits/linha_provada_no_documento_20261224/LEIA_ME.md)). São três marcas, a versão da chave e as duas de `lines_only_before` dentro dela: a primeira vai só à célula em que um código antigo saiu, a segunda só à célula em que a DVA decidiu ou faltou prova, a terceira só às cinco da 002429, e todas ao que se calcula delas.

## Data da prova de escala (24/12/2026)

- `data_prova_escala_20261224.json`: a data nova das regras `V12-SCALE-6725-` (DFP 2010 da IGB, 006815, versões 1 e 2) em `versionado/live/datas_de_prova.json`: 15/06/2011, a entrega do primeiro documento que prova a escala, no lugar de 26/11/2013 (cartão de 24/12/2026, "Sim, desde a primeira prova"). O catálogo da v17 não muda. Só cobre a célula cuja linhagem traz a marca, e as derivadas dela.
- `data_tardia_herdada_20261224.json`: a data que a conta derivada passa a herdar do componente entregue depois do demonstrativo (PR 202, `versionado/audits/conhecido_depois_20261224`). Tem `so_data`: nunca cobre célula cujo valor mudou.

## Divisão do lucro (25/12/2026)

- `divisao_do_lucro_20261225.json`: a divisão do lucro entre controladores e minoritários pela mutação do patrimônio do mesmo documento (cartão de 25/12/2026, "Usar a mutação do patrimônio"), com a prova em [divisao_do_lucro](../../audits/divisao_do_lucro_20261225/LEIA_ME.md). As marcas `V12-SCALE-` são as da Schlosser, em que o valor entra pela regra de escala do catálogo.
- `divisao_do_lucro_complemento_20261225.json`: o complemento, em todas as versões (cartão de 25/12/2026, "Usar, com a confirmação exata"), com a prova em [divisao_do_lucro_complemento](../../audits/divisao_do_lucro_complemento_20261225/LEIA_ME.md).

## Dívida líquida sobre EBITDA nas regras de dívida e caixa (25/12/2026)

- `caixa_pela_dfc_20261223.json`, `divida_outras_obrigacoes_20261223.json`, `divida_pela_nota_20261224.json`, `divida_pelas_filhas_20261223.json` e `linha_documento_recente_20261224.json`: cada razão `net_debt_ebitda*` passa a ser derivada da dívida líquida que ela lê: a identificada (também a `net_debt_ebitda`, cópia dela), a com arrendamento ou a sem arrendamento, e o mesmo nas de EBITDA estimado (na última regra, também do EBITDA da razão). A razão é calculada depois do balanço e não leva a marca da regra, só a dívida líquida leva; no ensaio de 25/12/2026, 6.603 células nessa situação pararam a montagem. A razão só é aceita quando a fonte dela mudou na mesma companhia e data com a marca da regra. Nenhum valor muda.

## Depreciação zerada no valor adicionado (25/12/2026)

- `depreciacao_zerada_20261225.json`: as regras curadas `DVA_DEPRECIATION_ZEROED_` ([prova](../../audits/depreciacao_zerada_20261225/LEIA_ME.md)). Mesma forma da regra do trimestre isolado: os padrões são largos, e a marca na linhagem diz a célula.

## Rodada corrigida da Base 4.0 (25/12/2026)

- `rota_dre_acordo_20261225.json`: a chave `agreement` de `versionado/live/rota_dre.json` (cartão de 25/12/2026, "Preencher quando os dois batem"). A conta sem rota comum fica com o valor quando os dois cálculos de doze meses dão o mesmo número ([medição](../../audits/rota_dre_acordo_20261225/LEIA_ME.md)).
- `leitura_de_pessoa_20261225.json`: as receitas de `versionado/live/quebras_excecoes.json` lidas por pessoa passam a valer sobre o conflito de rotas e a rota única. Muda o código, que não as respeitava, e entra a 009989 em 03/2014.
- `minoritarios_no_operacional_20261225.json`, `total_contra_socios_20261225.json`, `depreciacao_sinal_e_omitida_20261225.json`, `lucro_da_individual_20261225.json` e `janelas_fora_do_catalogo_20261225.json`: uma por leitura do catálogo único (PR 242), com a decisão e a prova em cada arquivo. Os padrões são largos, e a marca na linhagem diz a célula. As marcas `V12-SCALE-` da última são de onze documentos em que o valor entra pela regra de escala do catálogo.

## Três regras para a versão depois da Base 4.0 (29/12/2026)

- `divida_parcelas_pelo_nome_20261229.json`, `razoes_da_linha_20261229.json` e `bases_misturadas_20261229.json`: três cartões de 29/12/2026, com o mecanismo e a medição em [regras_versao_seguinte](../../audits/regras_versao_seguinte_20261229/LEIA_ME.md). A das bases misturadas tem `so_epoca`: só age na visão da época e não cita a reapresentada. A do `roic_proxy` não tem marca: cobre a coluna inteira pelo nome.
- `divida_so_no_total_20261229.json`: dois cartões de 29/12/2026, "Vazio, com causa", o das parcelas da dívida e o do arrendamento. A marca é a própria causa, `debt_total_reported_without_parts`.
