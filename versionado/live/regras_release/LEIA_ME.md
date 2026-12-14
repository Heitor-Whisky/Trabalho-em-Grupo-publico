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
