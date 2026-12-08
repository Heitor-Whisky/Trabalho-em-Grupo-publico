# Pendências e decisões abertas

**Base congelada na v17 (30/10/2026).** A v17 é a âncora da pesquisa e só muda com erro novo comprovado. Não haverá entrega do trabalho: a evolução do programa segue [PLANO_INSTRUMENTO.md](PLANO_INSTRUMENTO.md).

Lista do que ficou depois da v17, a entrega vigente ([LEIA_ME](../../ENTREGA_FINAL/ATUAL/LEIA_ME.md)). Cada item sai daqui quando é resolvido; o registro do que foi feito fica nos commits e nos LEIA_ME das entregas.

**A próxima entrega é a v17**, aprovada em 30/10/2026: uma entrega única que consolida a
[revisão geral](../../data/audits/revisao_geral_v16_2_20261030/LEIA_ME.md) e a auditoria independente da v16.2, e depois congela a
base. O plano está em [PLANO_V17.md](PLANO_V17.md).

## 0p. Estresse da base de 08/12/2026: o que a rodada inteira nova corrige

### Auditoria independente de 08/12/2026 (PRs 1 a 10): o que foi corrigido e o que fica aberto

Leitura cética de tudo o que entrou em 07 e 08/12/2026, antes da rodada inteira. Relatório: https://claude.ai/artifact/7fcZ5URrfFfdHr95Lht2DE. Nenhum valor publicado muda.

- **Achado 1, corrigido.** A receita `ebitda_ttm = ebit_ttm + dda_income_ttm` do contrato de integração roda em toda linha; no último recurso a D&A fica vazia, então o divulgado era apagado, o `ebitda_estimated_ttm` voltava ao estimado e o registro `ebitda_last_resort` saía da raiz da linhagem (a coluna `ebitda_ttm__source` sairia vazia). Agora a receita mantém a célula cuja origem é `divulgado` quando o cálculo da integração fica vazio (se os trimestres aceitos preencherem a D&A, o calculado vence), o estimado segue a ordem calculado, divulgado, estimado, e o registro fica na raiz (`analytical_contract._recipes_for_key`).
- **Achado 2, corrigido.** A regra da companhia-veículo, a da identidade do lucro e a do conflito de rotas só entram nos contratos junto com `--quebras-receita`. O preparo sem ela agora para quando esses arquivos existem em `data/live`; a reprodução da v17 pede `--contratos-v17`, que registra as regras desligadas no recibo (`regras_de_contrato`).
- **Achado 3, decidido e corrigido (pesquisador, 08/12/2026, cartão: faixa pela D&A das fontes).** O divulgado que entra como valor (sem par do juiz e último recurso) passa por uma faixa igual para todas as companhias: o divulgado menos o EBIT tem de ficar entre metade da menor e o dobro da maior D&A das fontes (DVA, DFC); sem fonte, o divulgado não pode ser menor que o EBIT; sem EBIT não há com o que comparar e ele entra. Fora da faixa, NA com a causa `disclosed_EBITDA_implied_DDA_outside_source_band`; a coluna `ebitda_disclosed_*` guarda o divulgado de qualquer modo. Chave opcional `implied_dda_band` (padrão 0,5 e 2).
- **Achado 4, corrigido.** O controle da tesouraria em escala trocada comparava só com o vizinho mais próximo e perdia o meio de uma sequência de documentos errados. Agora compara com o vizinho mais próximo de outra grandeza, marca a tesouraria sem nenhuma referência acima de 10% das emitidas (`TES_SEM_REFERENCIA`) e só aceita como resolvida a linha do registro cujo motivo trata da tesouraria. Na linha-base v15.3 os suspeitos passam de 16 para 33 documentos (72 para 225 linhas mensais), entre eles o ITR 3T19 da Grendene (88803), que a triagem tinha listado e o controle não via. Ficam para decisão: o piso de 5% das emitidas (a 2% seriam 154 documentos) e o erro no sentido contrário (tesouraria mil vezes menor).
- **Causas sem mapa nas lacunas, corrigido.** `profit_identity_routes_disagree` e cinco causas do juiz e do catálogo do divulgado caíam em `unmapped`, que a etapa de lacunas trata como falha.
- **Abertos, a levar ao pesquisador por cartão:** o acumulado do conflito de rotas sem trava de sinal nem de tamanho (medir na rodada4); a família do lucro que só alinha os controladores quando a identidade não fecha e não cobre receita, EBIT e FCO; o detector do veículo cego ao ativo anterior zero ou ausente; o conflito de divulgados por igualdade exata, a visão reapresentada e o caminho local no digest do catálogo; o erro provado sem a data de entrega da prova; e, nas regras ainda não programadas, a ordem da classe sem negócio com os direitos econômicos e a permanência do limite de liquidez, e o gatilho do aumento de capital (homologação, cancelamentos, troca pelo ITR).

Bateria só de leitura sobre o painel e a base da v17 e os registros de `data/live` (master 3a8d2f1). Relatório: https://claude.ai/artifact/Cynsqh2RaLMVdyDrXqTKx1. A base viva `viva_20261125_rodada4` mantém os valores brutos da v17 nas linhas comuns; confirmar os números nela no computador antes da rodada.

- **A1. Ativo médio com a companhia-veículo.** Em reorganizações (Ambev 2014-06, Natura &Co 2020, Auren 2021-06 e 2022-03, Smiles Fidelidade 2018, Vigor, Serena, CCX, A&T Energia, TC, Smiles S.A.), o ativo de doze meses antes é o da casca e o ROA, o FCO/ativo e o giro quase dobram (Ambev 2014-06: ROA 35,9). São 18 linhas da base com ativo de um ano antes abaixo de 1/20 do atual; `salto_ativo` não marca 5 delas. **Decisão do pesquisador (08/12/2026, cartão): NA com causa.** Regra igual para todas as companhias: quando o ativo de doze meses antes é menor que 1/20 do ativo atual e não há sucessão documentada, as razões sobre ativo médio (ROA, FCO/ativo, giro) ficam NA com causa; com sucessão documentada, usa-se o ativo da antecessora. Conferir também o TTM de resultado que ainda é da casca (Auren 2021-06: ROA 0 e giro 0). **Programado em 08/12/2026** (`marketdata/services/vehicle_stock.py`, regra em `data/live/veiculo.json`, gravada pelo preparo nos contratos de integração das duas visões; regra de release `veiculo_20261208`). Dois cartões do mesmo dia fecharam brechas da regra: (1) a antecessora só entra quando a janela de doze meses começa na eficácia da incorporação ou depois, porque antes disso o TTM ainda soma trimestres da casca (AES Brasil 2021-03: receita TTM zero); (2) quando o ativo dispara, todas as médias de estoque da linha (PL, capital investido) e as razões que leem delas (ROE, ROIC) ficam NA com a mesma causa. No painel v17: 39 linhas de 17 companhias, 38 NA e uma com a antecessora (Smiles Fidelidade 2018-06, ROA de 70,3% para 38,2%); conferência em [veiculo_20261208](../../data/audits/veiculo_20261208/LEIA_ME.md). Vale na rodada inteira nova. **Quarto cartão (08/12/2026): fluxos e crescimento NA com causa.** Nas linhas em que a regra dispara sem sucessão utilizável, os fluxos de doze meses ficam NA (`twelve_month_flow_of_vehicle_company`), e o crescimento de doze meses que as toma como base um ano depois também (`growth_base_of_vehicle_company`). No painel v17: 38 linhas e 180 células de 26 linhas do ano seguinte. Ficam de fora o trimestre isolado e os crescimentos do mesmo documento.
- **A2. Versão 1 ausente.** 309 linhas do painel (184 companhias) com `first_version_missing_alert` têm data de conhecimento mais de 15 dias depois do prazo legal (Copel 1T19 em 17/12/2020; Vale 2T19 em 29/05/2020; WEG 1T18 em 05/11/2018). Na base, 21 formações usaram demonstração mais velha e 29 ficaram sem linha. Errata da seção 0i: o atraso não fica entre 0 e 15 dias. Baixar do RAD a versão 1 desses documentos pela montagem da v15 (`rad_versoes`).
- **A3. TTM de lucro incoerente com LAIR, IR e descontinuadas:** 20 linhas de 9 companhias (Estrela 2022, Armac 2023, Energisa 2015-2016, Marisa 2023-2024, Oi 2021, Neoenergia, GPA, Brasilagro, Sondotécnica). Acrescentar à conferência do release um controle de identidade dos TTM.
  - **Causa (08/12/2026, trilha `vivo_rodada4/pit/reintegrado`):** cada trimestre fecha (só a Tecnosolo 2011 não fecha); quebra a soma de doze meses. O motor escolhe a rota do TTM de cada variável sozinha: doze meses publicados (R), soma dos trimestres no corte atual (Q), anual anterior + acumulado atual − acumulado anterior (A), e, quando o motor deixa NA, a soma dos trimestres aceitos nos próprios cortes (S, `accepted_quarters`). Nas 20 linhas, o lucro e os três termos vêm de rotas diferentes (Estrela 1T22: lucro e LAIR por A, IR por S). Quando as rotas usam versões diferentes de um documento, a soma deixa de fechar. Exemplo da Estrela: o ITR do 3T21 (versão 2) põe IR de −27,4 mi no acumulado de nove meses e zero nos trimestres, então o 4T21 derivado fica com +22,7 mi e o IR TTM publicado (+22,7 mi) está errado; pelo acumulado ele é −4,7 mi, e aí lucro = LAIR + IR fecha. Em 758 linhas da rodada4 as rotas são mistas; 734 delas fecham porque as rotas dão o mesmo número. Em 8 das 20 linhas, a soma S preencheu uma célula em que o motor tinha achado conflito entre rotas (`comparison: conflict`), que no modo `accepted_series_complete` vira só alerta. Isso acontece em 1.184 células dessas quatro variáveis na rodada4 (406 de lucro). A marca `ttm_rotas_divergentes` da base viva cobre o lucro, mas não LAIR, IR nem descontinuadas.
  - **Controle (08/12/2026):** `identidade_lucro_ttm` e `identidade_lucro_trimestre` no portão de qualidade do painel (`research_gate.panel_checks`, alerta, tabela `painel_identidade_lucro_*.parquet`). Material: diferença acima de R$ 4 mil e de 0,5% do maior termo. No painel v17: 20 linhas materiais em 9 companhias no TTM (mais 9 de arredondamento); no trimestre, 2 linhas da Tecnosolo 2011 (lucro sem LAIR nem IR). `research_gate` está no fecho de `panel_release`, então o controle entra na próxima rodada inteira.
  - **Decisão do pesquisador (08/12/2026, cartão): mesma rota para os quatro.** Regra igual para todas as companhias: os TTM de lucro líquido, LAIR, IR e descontinuadas de uma linha vêm da mesma rota, a primeira que valer para os quatro (doze meses publicados, acumulado, soma no corte atual, soma dos trimestres aceitos). Se nenhuma rota servir aos quatro e fechar a identidade, os quatro TTM e as razões que dependem deles ficam NA com causa. Implementar na rodada inteira nova.
  - **Programado (08/12/2026):** `marketdata/services/profit_identity.py`, chave `profit_identity_family` dos trimestres aceitos, com a regra em `data/live/identidade_lucro.json`. O preparo com `--quebras-receita` a grava nos contratos das duas visões. Ela age só onde a identidade não fecha, depois dos trimestres aceitos e antes das receitas (ROA, ROE, margem líquida, alíquota). A variável que muda de rota leva os documentos de uma irmã que já está na rota; uma rota em que nenhuma das quatro está fica de fora, porque não tem documento registrado. O lucro dos controladores segue a rota do lucro total. Simulação na trilha da rodada4: as 20 linhas ganham rota comum (A em 3, Q em 4, S em 13) e nenhuma fica NA ([efeito](../../data/audits/identidade_lucro_20261208/efeito_regra_rodada4.csv)). Muda o lucro líquido em 12 linhas, o IR em 7 e o LAIR em 1. Os trimestres aceitos estão no fecho da rodada viva: vale na próxima rodada inteira.
  - **Rotas em conflito (decisão do pesquisador, 08/12/2026, cartão: preferir o acumulado).** Quando o motor deixa um TTM vazio porque o acumulado (anual anterior + acumulado atual − acumulado anterior) e a soma dos quatro trimestres no corte atual discordam além da tolerância, os trimestres aceitos o preenchiam com a soma (no modo `accepted_series_complete` o conflito era só alerta). Regra igual para todas as companhias e todos os fluxos: entra o acumulado, marcado `accumulated_route_preferred_over_disagreeing_quarter_sum`, com a soma registrada na hipótese. Se o acumulado não tiver valor limpo, fica como antes. Na rodada4 são 2.125 células em 961 linhas de 191 companhias (403 de lucro líquido, 452 de EBIT, 107 de receita, mais as cópias `round7__`). Chave `route_conflict_accumulated` dos trimestres aceitos, regra em `data/live/conflito_rotas.json`, gravada pelo preparo com `--quebras-receita`. A regra da mesma rota trata o valor como rota A. Com as duas regras, as 20 linhas do A3 fecham ([efeito](../../data/audits/identidade_lucro_20261208/efeito_duas_regras_11cias.csv)).
- **A4. Capitalização entre 20% e 50%:** 320 pares de formações sem evento nem erro provado, nunca triados (a triagem de 28/11 começava em 50%). **Triados em 08/12/2026** ([LEIA_ME](../../data/audits/capitalizacao_faixa_20a50_20261208/LEIA_ME.md)): 130 pares não são capitalização (proventos no retorno total, janela que começa no pregão seguinte, emissões reais documentadas, papéis de centavos); 116 vêm do preço de classes pouco líquidas e de units (classe sem negócio vale pela mais líquida; com negócio isolado, pelo próprio preço); 27 são aumentos de capital que já existiam na formação e só entraram com a entrega do ITR; 21 são cadeias de eventos conferidas; 16 pedem a COTAHIST diária. Erros: tesouraria informada em unidades com o capital em milhares, lida como milhares (Grupo Casas Bahia ITR 2T21 e Gafisa ITR 3T24, DFP 2024 e DFP 2025 conferidos no CSV da CVM; 11 linhas mensais no registro de erro provado, camada `triagem_faixa_20a50_20261208`, decisão de 08/12/2026); prováveis, a ler no RAD: Grendene DFP 2019, BR Properties ITR 2T17, Brookfield ITR 3T12, Movida FRE 05/2020, Suzano FRE 05/2026, T4F ITR 2T17, TAM ITR 1T12. O controle da tesouraria em escala trocada está no pacote (`capitalizacao.conferir_tesouraria_escala`, decisão de 08/12/2026: a base inteira para e lista as 61 linhas de 12 documentos ainda não lidos até que entrem no registro ou em `tesouraria_conferida`). Falta, também: a regra da classe sem negócio (**decidida em 08/12/2026: classe abaixo de uma liquidez mínima no mês vale sempre pelo preço da classe mais líquida, ou da unit quando a unit negocia; limite a medir no PC com a COTAHIST**), a regra do aumento entre o documento e a formação (**decidida em 08/12/2026: a quantidade nova entra na data da ata ou do anúncio de encerramento entregue à CVM (IPE) até a formação; depende dos IPE baixados do RAD**), e medir o salto contra o preço bruto do mesmo fim de mês, não contra o retorno da janela.
- **Menores:** Brasilagro 2023-03 com `cfo_assets_pct` bruto não conhecido na formação e `model_all_known_at_signal` verdadeiro; Ybyrá 2023-03 e 2023-06 com PL maior que o ativo; ativo zero na Belora e na Revee; giro vazio da Padtec 2017-03 com receita positiva; `return_extreme_review` não marca quedas acima de 90%.

## 0o. Levar ao pacote o que ainda vive em scripts (decisão de 05/12/2026)

O pesquisador decidiu, em 05/12/2026, levar tudo ao pacote `marketdata` em um momento oportuno, sem executar agora. Hoje estão fora do pacote:

- **Capitalização única** (`data/research/ff3_capitalizacao_unica_20261203/corrigir.py`, cadeia em `data/audits/base_capunica_20261204/`). Ela gera uma tabela de correções uma vez, e a base viva lê essa tabela pela configuração. Um mês novo não passa sozinho pelas regras:
  - erro provado por documento (parte A);
  - posição do FRE entregue até a data, com a tesouraria T2 e o filtro de aumento (parte B);
  - escala de preço que contradiz o capital (parte C).

  Destino provável: `marketdata/live`, aplicado a cada safra, com as constantes decididas (ESCOPO, K_AUMENTO, AUMENTO_OUTRA_POSICAO, JANELA_EX_DIAS, FATOR_SALTO, LIMITE_C).

  **Etapas 1 a 3 feitas em 07/12/2026, só reprodução:** `marketdata/live/capitalizacao.py`, as regras em `data/live/capitalizacao/` e `python -m marketdata atualizar capitalizacao`, com a trava de cobertura. Reproduz o parquet, o CSV de correções e o log da marca de 03 e 04/12/2026 byte a byte no contêiner (`tests/test_live_capitalizacao.py`); nenhum valor mudou e nada do fecho de imports foi tocado. Pela ordem da etapa 0, o merge espera o registro da `rodada4_base`, porque qualquer arquivo novo em `marketdata/` faz o preflight da rodada4 parar. A ida ao PC foi feita na etapa 6 (abaixo). Falta levar ao pacote a configuração da formação viva, que hoje é o `configurar.py` de cada rodada e deve chamar `capitalizacao.cobertura`.

  **Etapa 4 feita em 07/12/2026 (contrato do mês novo, decisões D1, D2, D3 e D5 aprovadas pelo pesquisador em 07/12/2026):** `atualizar capitalizacao` com `--anterior` (a tabela vigente) emenda a linha-base nova do FF3. Os meses até o último mês completo ficam congelados, iguais à vigente, e só entram os posteriores. As diferenças da linha-base nova no passado vão para `diferencas_passado.csv`, sem aplicar. O mês é completo quando o preço é do último pregão da B3; o 2026-10 (preço de 01/10) é substituído pela linha completa, e a troca fica listada. As correções de estrutura estão em `data/live/capitalizacao/estruturais.json` (Schulz, PN de classe U fora da soma; a execução para se o documento lido a contradiz), com a Tenda pendente (NA com causa até a triagem). O erro provado das camadas v17, Bloco 8, auditoria e única (228 linhas; 355 com a v15.3, que entrou na etapa 6) está copiado, com sha256 conferido, no registro único `erro_provado.csv`; o detector só aponta. A reprodução de 03/12 (sem `--anterior`) continua byte a byte. Abertos da etapa 4:
  - **v15.3 fora de `estruturais.json`:** as 127 linhas de escala de classe (11 companhias) terminam no documento que já traz a escala certa, então ficam fora de `estruturais.json`. **Fechado na etapa 6:** elas entraram em `erro_provado.csv` como a camada `correcao_v15_3`, com o documento e o sha256 de cada uma. Se o FF3 novo repetir o erro no passado, as linhas aparecem em `diferencas_passado.csv`, sem aplicar.
  - **Brisanet 2024-12 sem sha256:** o Bloco 8 anulou a linha citando o ITR 143189 (entregue em 13/11/2024), sem o sha256 do arquivo. **Fechado na etapa 6:** o sha256 foi conferido no PC e o registro passou a exigir sha256 em toda linha.
  - **Parte C nas linhas novas:** feita na etapa 5 (abaixo).
  - **Ensaio com dados reais, sem linha-base crua do FF3:** no teste de ponta a ponta, a linha-base nova é a tabela da auditoria com o 2026-10 completo, que já traz as correções da v17, do Bloco 8 e da auditoria. As 102 diferenças no passado (`valor_diferente`) vêm dessa escolha do ensaio, e não dizem nada sobre o FF3. Uma linha-base crua do FF3 v2.23 ainda não foi testada. Um teste encadeia duas execuções (2026-10 e um 2026-11 fabricado, com a saída da primeira como vigente): o passado fica idêntico e as colunas do mês novo se preservam. Na primeira safra real, revisar `diferencas_passado.csv` antes de usar a tabela.
  - **Correção curada de mês congelado (decisão "Só quando a base for refeita", 07/12/2026):** pela D1, o mês novo nunca muda o passado. Uma correção provada de um mês congelado entra no fim de `erro_provado.csv`, com documento, sha256, motivo e camada própria, mas não é aplicada pelo mês novo: o comando a lista em `casos_para_curadoria.csv` (`erro_provado_congelado_nao_aplicado`) e a conta no manifest, a cada execução, até a base ser refeita. Ela só passa a valer quando o pesquisador decide refazer a base inteira (uma versão nova, com rodada própria), e quem a aplica é essa rodada, de uma vez para todas as companhias e todos os meses. A regra vale igual para todas as companhias. Hoje as 355 linhas do registro batem com a tabela vigente.
  - **Errata, Schulz (014664) nos meses sem formação:** a v17 e o Bloco 8 somaram a PN de classe U só nos meses de formação (março, junho, setembro e dezembro, 49 linhas de 2013-06 a 2026-09). As outras 136 linhas mensais de 2011-05 a 2026-09 com a classe fora do conjunto ficam sem a PN (por exemplo, 2026-07 e 2026-08 com R$ 0,68 e 0,69 bi, entre 2026-06 com 1,71 bi e 2026-09 com 1,59 bi). Desde o mês novo, a regra de `estruturais.json` soma a PN em todo mês, então a série mensal fica desigual entre passado e mês novo. Os meses estão congelados (D1); a curadoria decide na próxima base, sem mudar valor agora. As linhas `dezembro_formacao` não recebem a regra, como nas camadas antigas.
  - **Linha retirada depois do congelado:** a linha vigente posterior ao congelado que a linha-base nova não traz sai da tabela (`retirada_sem_linha_nova` em `diferencas_passado.csv`) e, congelada na execução seguinte, a companhia fica sem linha naquele mês. Regra igual à da companhia que some (D4): lista, não para.
  - **Calendário da B3:** o último pregão vem dos feriados nacionais, do Carnaval, da Sexta-feira Santa, de Corpus Christi, de 24 e 25/12 e do último dia útil do ano. Ele reproduz a data do preço de todos os meses completos de 2010-01 a 2026-09; um fechamento extraordinário da B3 no fim de um mês futuro pede ajuste em `capitalizacao.dias_sem_pregao`.

  **Etapa 5 feita em 07/12/2026 (fontes de C para meses novos, decisões D7 e D8 aprovadas pelo pesquisador em 07/12/2026):** a parte C passa a valer nas linhas posteriores ao mês congelado. O capital vem do FRE dos dados abertos da CVM, de 2010 ao ano corrente, baixado por `atualizar fre-capital` (`capitalizacao.baixar_fre`, com a URL como constante em `marketdata/live`, fora de `config.py`) para uma pasta nova, com o sha256 de cada pacote; vale o último documento entregue até `a` (`capital_conhecido`, a regra de `medir_limite.py.txt`). O patrimônio é o `equity_total` do release com data de conhecimento até `a`, pela camada de leitura (`patrimonio_conhecido`). LIMITE_C 1000 nas duas razões; sem capital, sem patrimônio ou com patrimônio não positivo, a linha fica fora do alcance, com a causa em `teste_c_mes_novo.csv`, e o valor não muda. Testes sintéticos cobrem a data de entrega e a de conhecimento (sem informação do futuro) e o download com a rede simulada. Abertos da etapa 5:
  - **Errata (D8), teste C de 2021 a 2026-09:** nesses meses, já congelados (o último mês completo da tabela de 03/12/2026 é 2026-09; o 2026-10 dela, incompleto, é substituído pela linha nova pela D2 e passa pelo teste com as fontes novas, e não tinha correção nem NA de C), o teste C de 03/12/2026 usou o capital dos FREs de 2010 a 2020 (`range(2010, 2021)` em `medir_limite.py.txt`). De 2021 em diante o capital pode estar velho, e uma linha nova passa pelo teste com o FRE do ano. A regra é igual para todas as companhias, mas as fontes diferem entre o passado e o mês novo. Na próxima base, refazer o teste desses meses com os FREs atuais, o que pode mudar linhas para NA ou de volta, e listar as que mudam.
  - **Teste de reprodução no PC (feito na etapa 6: as 760 linhas batem, sem coluna divergente):** `test_reproduz_casos_extremos_linha_a_linha` refaz as 760 linhas de `casos_extremos.csv` com `capital_conhecido` (ZIPs de 2010 a 2020 em `data/audits/capital_2011_2019_20261129/fontes/`) e `patrimonio_conhecido` (`data/live/bloco8_3/painel_fundamentos.parquet`), sem as linhas de B. No contêiner ele fica pulado, porque esses arquivos só estão no PC. Dois pontos que o script deixava à biblioteca podem dar diferença, e o teste mostra a linha e a coluna: (1) dois documentos da mesma companhia entregues no mesmo dia (o script ficava com o que a ordenação deixasse por último; aqui vale o de maior `ID_DOC`); (2) a aprovação com ano 3013 (o `pd.to_datetime` com `errors='coerce'` pode tê-la lido como vazia, que o script mantinha; aqui ela é lida como data e sai, por ser depois da entrega, que é o que a NOTA de 29/11 diz).
  - **Versões do FRE:** a leitura supõe que o pacote dos dados abertos traz todas as versões entregues de cada FRE, cada uma com seu `ID_DOC` e sua data de entrega, como o script supunha. Se a CVM deixar só a última versão, um documento reapresentado depois de `a` esconderia a versão que valia em `a`, e a linha ficaria com o capital da versão anterior a ela (nunca com a do futuro, pela trava da data de entrega).
  - **Patrimônio pela camada de leitura:** a regra é a do script (a linha com a data de conhecimento mais recente até `a`), com uma trava a mais: a célula que a leitura só conhece depois da linha (`conhecimento_celulas`, 2 células de PL na v17, da 003190) não vale antes dessa data. O teste de reprodução lê o painel avulso do `bloco8_3`, sem essa tabela, como o script.
  **Etapa 6 feita em 07/12/2026 (ida ao PC e documentos da v15.3; decisões "Baixar e registrar no PC", "Exigir sempre" e "Só quando a base for refeita", do pesquisador, 07/12/2026).** Os resultados do PC estão em [data/audits/escala_v15_3_documentos_20261207/LEIA_ME.md](../../data/audits/escala_v15_3_documentos_20261207/LEIA_ME.md).
  - **Suíte no PC:** 2027 testes passaram e 1 falhou: o assert do sha256 do parquet em `test_reproduz_a_capitalizacao_unica_de_03_12`. No PC (Python 3.14.9, polars 2.1.0), o parquet difere do de 03/12 (`360f93d5…`) só no campo `created_by` do rodapé, que traz o build do polars (`build <unknown>` no PC, o hash do build no contêiner). A tabela é igual célula a célula (64.391 × 174), os bytes de dados são idênticos e o CSV de correções tem o mesmo sha256 (`62469687…`). **Corrigido:** `capitalizacao.sha256_parquet_dados` dá o sha256 do parquet com o `created_by` trocado por um texto fixo. O teste confere o sha256 do parquet versionado de 03/12, o sha256 normalizado do parquet novo contra o do versionado (`a9d0e11b…`) e, quando o `created_by` é o mesmo, o arquivo inteiro. O manifest da execução grava esse sha256 em `saidas_sha256_dados` (e, no mês novo, `sha256_dados` em cada insumo parquet), ao lado do sha256 do arquivo. Assim a execução no PC e a do contêiner têm a mesma identidade de dados, embora o `saidas_sha256` do parquet e o próprio manifest difiram. A troca de pasta continua exigindo os mesmos bytes: uma pasta gravada em outro build não é aceita como já gravada.
  - **`tests/test_reintegrate_panel.py` no Windows:** passou, 4 de 4.
  - **FRE de 2010 a 2026:** baixados por `python -m marketdata atualizar fre-capital` em `C:/motor_execucoes/fre_capital_20261207`, com o sha256 de cada pacote em `fre_baixados.json`. Os de 2010 a 2020 têm o mesmo sha256 dos de `data/audits/capital_2011_2019_20261129/fontes`. Essa pasta é a única cópia dos FREs de 2021 a 2026 e tem de ser mantida: o registro do erro provado cita os zips dela.
  - **Casos extremos:** `-k casos_extremos` rodou sem pular; as 760 linhas batem, sem coluna divergente.
  - **Brisanet 2024-12 (fechado):** o ITR 143189 está em `data/raw/safras/20261124/itr/itr_cia_aberta_2024.zip` (sha256 `c2fb52cb…`; CD_CVM 027693, DT_REFER 2024-09-30, VERSAO 1, DT_RECEB 2024-11-13). Ele entra no registro por um complemento em `erro_provado_fontes.json`, que só preenche o sha256 vazio e cita o LEIA_ME do PC. `validar_erro_provado` passou a exigir sha256 em toda linha, também quando o depois é vazio (decisão "Exigir sempre").
  - **Enjoei, atestado do FRE 104942 (fechado em 07/12/2026):** a auditoria apontou que nenhum arquivo do levantamento dizia, numa linha só, que o 104942 está em `fre_cia_aberta_2020.zip` com o sha256 `17d2d911…`. O PC rodou `levantar_104942.py` (com `python -I`) e gravou [documento.csv](../../data/audits/enjoei_fre_104942_20261207/documento.csv): ID 104942, BR_CVM_025259, FRE 2020 versão 16, entregue em 28/05/2021, 197.855.783 ações ON (aprovação de 13/05/2021), zip com sha256 `17d2d911…80ab`, situação encontrado. A substituição em `erro_provado_fontes.json` aponta para esse arquivo, e as seis linhas da Enjoei deixaram de ser pendentes. O mesmo zip, com o mesmo sha256, está também em `data/audits/capital_2011_2019_20261129/fontes/`.
  - **Identidade do parquet no PC (fechado em 07/12/2026):** `python -m pytest tests/test_live_capitalizacao.py -k "reproduz or identidade" -q -p no:cacheprovider` no PC (Python 3.14.9, polars 2.1.0, rodapé "build <unknown>"): 3 passed. O sha256 dos dados `a9d0e11b…` é o mesmo no PC e no contêiner.
  - **`sha256_dados` dos insumos:** no mês novo, um insumo parquet que não se normaliza fica com `sha256_dados` `null` e a causa no manifest, calculado no início da execução; antes, ele parava a execução depois de todo o cálculo. A tabela de saída continua parando.
  - **v15.3 (fechado):** as 127 linhas de `correcoes_capitalizacao_v15_3.csv` (sha256 conferido contra o manifesto da v15.3) entram em `erro_provado.csv` como a camada `correcao_v15_3`, montada por `montar_erro_provado` a partir de `linhas.csv` e `documentos.csv` do levantamento. O antes e o depois são o `me_documental` mensal da v15 e da v15.3, a mesma grandeza das outras camadas, e o depois é o valor da tabela de 03/12 nas 127 linhas. O documento é o de quebra, com o zip e o sha256. Na Automob, são o documento do mês e o FRE 157200, da volta. Na Enjoei, o FRE 105300 não tem quantidade nos dados abertos (versão substituída), e a prova é o FRE 104942 (FRE 2020 versão 16, entregue em 28/05/2021, 197.855.783 ações ON). O LEIA_ME do levantamento cita o 104942 como corroboração; a troca para prova foi decisão desta etapa, não do levantamento. O motivo traz também o documento do mês. Nada muda na reprodução de 03/12 nem no mês novo: os meses são congelados e o registro bate com a tabela vigente.
  **Curadoria do mês novo (07/12/2026), com a rodada real do FF3 2.24 no PC.** A revisão está em [data/audits/curadoria_mes_novo_20261207/LEIA_ME.md](../../data/audits/curadoria_mes_novo_20261207/LEIA_ME.md).
  - **16 casos revisados** de `casos_para_curadoria.csv` (2026-10 e 2026-11): 11 com o `me_documental` certo e a série da B3 divergente, 2 com o `me_documental` errado e prova (IMC 2026-11 e OceanPact 2026-10), 3 de classe PN fora do conjunto que não são candidatas a regra estrutural (golden shares da AXIA e da Vale, sem pregão nem preço). Fora da lista, a revisão achou e provou mais 4 linhas em que o `me_documental` e a série erram juntos, então o detector não as vê (IMC 2026-10, PDG 2026-11, Revee 2026-11 e Gafisa 2026-10).
  - **6 erros provados no registro:** as 6 linhas entraram no fim de `data/live/capitalizacao/erro_provado.csv` (agora 361 linhas) com a camada `curadoria_mes_novo_20261207`, cada uma com documento entregue antes da data `a`, sha256 do zip e motivo. As linhas copiadas das camadas antigas não mudaram. O `antes` é o `me_documental` da rodada real do mês novo, que não está no contêiner; por isso os testes com a base fabricada da origem de 03/12 usam o registro só com as camadas copiadas, e um teste confere as 6 linhas contra `erro_provado_curadoria.csv` da auditoria.
  - **Linha do registro de mês posterior ao fim da base:** o registro é permanente e também é lido por execuções cuja linha-base termina antes (uma reprodução, por exemplo). Regra igual para todas as companhias: a linha de mês posterior ao último mês da linha-base nova ainda não se aplica e não é erro; o manifest a conta e lista (`erro_provado_ainda_nao_aplicavel`). A linha de mês dentro da base cuja companhia e mês a base não traz continua parando a execução, e o `antes` continua conferido nas linhas que se aplicam.
  - **Quatro defeitos da série `mktcap_serie_v2`** (`camada_dados`, `v2_06_acoes.py` e `v2_07_montar.py`), que explicam os 11 casos em que a série diverge: (1) PN fantasma, porque as âncoras com quantidade zero são descartadas e a última PN positiva fica na série para sempre, avaliada pelo preço da ON (Contax, Manguinhos, Azul, IMC); (2) o FRE é ignorado depois do primeiro ITR/DFP, então um aumento que aparece primeiro no FRE só entra no ITR seguinte (Gafisa, PDG, Viveo); (3) grupamento aplicado duas vezes quando o ITR entregue depois da data ex já traz a quantidade nova (Azevedo & Travassos); (4) o valor do capital em reais lido como quantidade de ações (Revee). A série é só a referência do detector; nada nela muda valor. A correção da camada fica para a próxima versão do FF3.
  - **Zips a manter no PC:** os documentos das 6 linhas citam zips que só existem em `C:/motor_execucoes`, fora do git: `fre_capital_20261207/fre_cia_aberta_2025.zip` e `fre_cia_aberta_2026.zip` (a cópia do corte da 2.24 tem outro sha256), `curadoria_mes_novo_20261207/rad/161481.zip` (OceanPact) e `curadoria_mes_novo_20261207/rad_161294_t2/161294.zip` (Gafisa), baixados do RAD. Essas pastas têm de ser mantidas: sem elas, os sha256 do registro deixam de ser conferíveis.
  - **Mecanismos de leitura do motor (abertos):** uma versão substituída do FRE some dos dados abertos (OceanPact e Gafisa de outubro), e um documento entregue depois, mas com referência anterior, desloca um documento mais novo (PDG de novembro). Nenhuma regra mudou; as linhas ficaram corrigidas pelo registro, caso a caso, com documento.
  - **Regra para o FF3 2.25 (decisão do pesquisador, 07/12/2026):** quando o ITR traz uma quantidade de ações impossível (por exemplo, a ON 100 vezes maior ou uma classe que a companhia não tem) e um FRE entregue até a data tem a quantidade certa, vale o FRE. A regra é igual para todas as companhias e entra só na próxima versão do FF3 (2.25), em código. A 2.24 não muda: até lá, os casos ficam corrigidos pelo registro de erro provado. Caso que motivou a regra: IMC (023574), ITR 2T26 ID 160721 e ITR 3T26 ID 162471, com ON 28.667.654.000 e PN 2.866.765.400, contra o FRE 2025 ID 155177 com 286.676.540 ON.
  **Etapa 7 feita em 08/12/2026 (base inteira, decisão do pesquisador de 07/12/2026: refazer a base inteira a partir da FF3 2.25, sem congelar nada).** `atualizar capitalizacao --base-inteira` (`capitalizacao.executar_base_inteira`) aplica a todos os meses da linha-base nova, nesta ordem: o erro provado do registro, a estrutura de `estruturais.json` (só nas linhas com `a` igual ou posterior à `entrega` do documento que a prova, campo novo), B em `ESCOPO_B` com os FREs de 03/12/2026 e C com as fontes do mês novo, o que resolve a errata da D8. O que foi conferido antes de codificar: as partes A, B, C e a tesouraria T2 já estavam no pacote (etapas 1 a 6). A FF3 2.25 (`claude/ff3-v2-25-20261207`) só mexe em `data/audits`, sem conflito com o pacote. Nada do fecho foi tocado e nenhum valor publicado muda. No teste com a linha-base da v15.3 e o registro nas camadas copiadas, a base inteira dá a tabela de 03/12/2026 (A 119/5/2 e B 107/124 iguais). Ela só difere nos 110 meses da Schulz fora da formação (a errata acima), na Tenda em 2026-08 e 2026-10 e, sem C, nas 6 linhas da 015369. Abertos:
  - **Erro provado que não bate com a linha-base nova** (decisão do pesquisador de 08/12/2026, "Parar e listar para curadoria", implementada). Se a linha-base já traz o "depois", a linha só é listada. Se traz um terceiro valor, ou não tem a linha, a execução para com a lista. As 6 linhas de `curadoria_mes_novo_20261207` têm o "antes" da rodada 2.24 e vão divergir de qualquer outra linha-base. Na 2.25, a regra do ITR contra o FRE deve levar várias delas a `ja_na_base`.
  - **Correções anteriores à v15.3 fora do registro** (decisão do pesquisador de 08/12/2026, "Regras no pacote, com documento"; em curso): são 512 linhas que só existem nas tabelas antigas. As camadas são v12.3 (`data/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv`, 339 linhas: direitos econômicos da Gol 019569 1/35, da Azul 024112 1/75 e da Track & Field 025208 1/10; a unit da Iguatemi; e 37 casos isolados de escala 10^k, transitórios e casos examinados), v12.4 (179 linhas, units STBP11, TAEE11, ALUP11 e ABRE11, preço pela unit) e v15 (Azul, 2 linhas). O FF3 devolve o valor cru nelas: a linha-base 2.24 bate com a saída crua de 16/10/2026 em todas elas, e elas são cerca de 640 das 729 diferenças no passado (`data/audits/ff3_v2_24_20261207/diferencas_passado.csv`). Decidido: levar units e direitos econômicos a `estruturais.json` como regras, com documento, sha256 e entrega, e as linhas isoladas ao registro, com documento e sha256 levantados no PC. **Código feito em 08/12/2026:**
    - tipos `direitos_economicos`, `classes_pela_unit` e `classe_pela_unit`, com o campo `fim`, preço da unit de `data/research/cotahist_b3_20261002/cotacoes.parquet`;
    - as camadas da mesma companhia e mês se compõem em cadeia no registro (`capitalizacao._cadeias`).

    O teste reproduz as 472 linhas da v12.3/v12.4 exatamente. Falta o levantamento no PC, com o documento, a entrega e o sha256 das 8 regras e das 41 linhas do registro: [data/audits/capitalizacao_base_inteira_20261208/LEIA_ME.md](../../data/audits/capitalizacao_base_inteira_20261208/LEIA_ME.md). Enquanto ele não estiver feito, a base inteira não deve rodar para valer.
  - **Mês novo sem o fator de direitos econômicos:** na Track & Field (025208), o 2026-10 do mês novo 2.24 saiu sem o fator 1/10 da v12.3. Ele passou de R$ 1,99 bi para R$ 9,22 bi, porque a linha incompleta foi substituída pela D2 e a v12.3 não está em `estruturais.json`. O 2026-11 está igual. Esse mês novo não foi registrado. A base inteira corrige o caso quando a regra entrar.
  - **Marcas da base:** `marketdata/live/base.py` lê os logs de cada camada (v12.3, v12.4, v15, v15.3, v17, Bloco 8, auditoria e única). A base inteira grava um log só (`log_marca.csv`, com a origem `base_inteira:` e a correção). Ligar as marcas a ele é passo da cadeia da próxima base.
  - **Configuração da formação viva:** continua no `configurar.py` de cada rodada. Ela deve chamar `capitalizacao.cobertura`, como diz a etapa 1.
- **EBITDA divulgado** (calibração da 6a, `data/audits/ebitda_divulgado_calibracao_20261129/`). Ainda é pesquisa.
  - **E1 feita em 07/12/2026 (decisão D9, aprovada pelo pesquisador em 07/12/2026):** a calibração está documentada em `docs/conhecimento/ACHADOS.md` (o que a comparação mede, pesos W1, referências `cvm`, `cvm_sem_prova` e `ajustado`, taxas, intervalos e limites) e numa nota em `PANEL_NOTES` de `marketdata/fundamentals/catalog.py`, que `scripts/gerar_conhecimento.py` leva a `docs/conhecimento/INDICADORES.md`. Nenhum valor mudou e nada do fecho foi tocado. No contêiner, a página foi regerada pela mesma função do script (`indicators_page`), porque as outras fontes do script só estão no PC; ela reproduzia a página anterior byte a byte antes da nota. O LEIA_ME do release não foi mexido.
  - **E2 e E3 não feitas, por decisão (D9):** o EBITDA divulgado não entra na camada de leitura (E2) nem vira coluna pelo importador (E3, dentro do fecho de `derived_regeneration`). Continua só nos arquivos da calibração, até nova decisão ou a coleta 6b.
  - **E4, o juiz no motor (07/12/2026, em revisão; cartões de 07/12 com o pesquisador):** a decisão de 28/11/2026 (o divulgado sem ajuste é juiz entre a D&A da DVA e a da DFC) passa a ser regra do motor: `ResearchIndicators._disclosed_ebitda_judge`, ligado pela chave `disclosed_ebitda_judge` do dicionário, lê um catálogo próprio (`DisclosedValues.for_period`, janela exata, entregue até o corte), montado da coleta por `atualizar ebitda-divulgado` e ligado por `preparar --juiz-ebitda`. O divulgado não vira coluna (D9 continua). Edita `research_indicators.py`, `disclosed_values.py`, `advanced_research.py`, `quarterly_research.py` e `derived_regeneration.py`, dentro do fecho: a próxima rodada tem de ser inteira. Sem a chave, o motor sai igual. Medição na amostra da 6a (`detalhe_por_vaga.csv`, sem pesos): na `dfc2`, das 11 células vazias com DVA e DFC divergentes e divulgado sem ajuste, o divulgado escolhe 9 (6 DVA, 3 DFC), não bate com nenhuma em 2 e nunca bate com as duas; só 1 das 11 tem prova da norma. A coleta da 6a dá 62 registros (54 `rotulo_sem_qualificador`, 6 `declarado`, 2 `conciliacao`; 2 de escopo `individual_unico` não alcançam o motor consolidado). **Prova (decisão do pesquisador, 07/12/2026):** decide o divulgado sem ajuste com ou sem prova da norma (`accepted_proofs` com `declarado`, `conciliacao` e `rotulo_sem_qualificador`); a célula leva a prova no registro do juiz. **Lugar (decisão de 07/12/2026):** no motor, ligado por chave. **Sem par (decisão de 07/12/2026):** quando o divulgado não bate com a DVA nem com a DFC, vale o divulgado, marcado (`no_match: use_disclosed`): a D&A é o divulgado menos o EBIT, com `scope_assumption` e `implied_dda_negative` quando fica negativa; na amostra, 2 das 11 células da `dfc2` (por exemplo, 020087/2018, a 7% e 8% das duas fontes). O empate continua vazio. Abertos:
    - **Escala:** o juiz só age onde há divulgado coletado (90 exercícios); para a base inteira, a coleta 6b das células vazias por divergência, no contrato da 6a.
    - **Data de conhecimento:** vale a entrega do documento no RAD. Um release entregue depois da DFP não decide a observação da DFP, e as observações seguintes têm outra janela de doze meses: ele só alcança a vista reapresentada.
    - **Exercício não civil:** a janela é de janeiro a dezembro; as companhias com exercício não civil (marca `exercicio_nao_civil` da base) entram em `--exercicio-nao-civil`.
    - **Último recurso** (decisão de 28/11/2026: o divulgado como valor onde não há candidato calculado): **código feito em 08/12/2026, D9 revista** (item 2 da fila do pesquisador). Decisões de 08/12/2026: o divulgado entra no próprio `ebitda_ttm`, marcado por célula, e a margem e a dívida sobre EBITDA herdam; a ordem é calculado, divulgado, estimado, também no `ebitda_estimated_ttm`. A chave `disclosed_ebitda_last_resort` do dicionário preenche `ebitda_disclosed_*` com o catálogo do juiz (janela exata, entregue até o corte, provas aceitas) e o `ebitda_*` vazio com o divulgado. A origem fica em `ebitda_last_resort` no `calculation_json` e em `ebitda_ttm__source` no painel. Ver [ATUALIZACAO.md](../operacao/ATUALIZACAO.md). Dentro do fecho: vale na próxima rodada inteira. Até a coleta 6b, o catálogo tem 62 exercícios, então quase nenhuma célula muda. Aberto: o divulgado só de trimestre, porque o catálogo traz exercícios.
    - **Primeira rodada com o juiz:** conferir no PC que o painel sem a chave sai igual ao da rodada anterior e listar as células que o juiz muda, com o documento.

Momento sugerido: antes da próxima safra de documentos, porque é quando meses novos passam a precisar dessas regras.

## 0n. Motor vivo: curadoria e ordem do preparo (05/12/2026)

- **Estado da curadoria.** A fila passa de um release ao seguinte (`curation.carry`), pelas regras decididas pelo pesquisador em 05/12/2026: `linha_nova` não passa adiante; o achado se encerra quando o documento sai das entradas do release, por versão nova do mesmo demonstrativo ou por `versoes_fora`; `escala_suspeita` revisada sai da fila, e esse detector, que relê o painel inteiro, não é carregado; a `v10d_ticker` sai junto com a coluna `ticker`. A publicação para com fila anterior registrada e ausente em disco, e com dois `ttm_policy_sha256` numa visão.
- **Registro de decisões preenchido em 05/12/2026.** `data/live/curadoria_decisoes.json` tem 11 decisões `revisado_sem_mudanca`, lidas na fila do `bloco7` (linha 67 de `ATUALIZACAO.md`), com as chaves copiadas da fila publicada do `bloco7_1`, que é a mesma menos a Celgpar. Os 7 da `bloco8_3` são as mesmas chaves, porque a fila foi copiada, e não pedem entrada própria. A Celgpar 3T26 virou regra (`MECHANICAL_ZERO_WINDOW_162684_*`), mas fica fora do registro: a fila do `bloco7`, a única que a tinha, não está mais no PC, e a chave não pode ser copiada. A frase do 2T26 em `ATUALIZACAO.md` foi refeita com o pareamento pela janela.
- **Ordem das linhas novas e a 025070.** Nas rodadas 2, 2b e 3, as mesmas linhas da 025070 em outra ordem mudaram o texto e os hashes do `calculation_json`, sem mudar valor. Agora o preparo ordena só as linhas novas (`canonical_id` nas contas, `document_key` nos documentos) e as antigas continuam conferidas byte a byte, então a v17 não muda. O `canonical_id` é um sha256: a ordem é fixa, mas intercala documentos. Na primeira rodada com a correção, o `calculation_json` das companhias com documento novo pode mudar de texto uma vez. Confirmar no próximo preparo real que nenhum valor depende da ordem.
- **Abertos, menores:** `_ttm_guard` compara só `accepted_quarters` dos contratos copiados; `comparability_policy_sha256` e `scope_policy_sha256` não têm conferência depois da rodada, embora a exportação recuse misturá-los; a suíte inteira e `test_reintegrate_panel.py` precisam rodar no PC.

## 0m. Plano de melhorias de 28/11/2026 (29/11/2026)

- **Versão original do RAD conferida (subetapa 4b):** as 993 linhas do painel (v17 e `bloco8_3`) cujo documento não é a versão dos dados abertos foram lidas contra os 4.623 pacotes do RAD da v15 e três ZIPs abertos anteriores. Nos campos caixa 1.01.01, dívida 2.01.04 e 2.02.01, receita 3.01, EBIT 3.05 e lucro 3.11, 5.921 de 5.958 células são idênticas. As 6 diferentes são da 003190 (ITR 3T12 e DFP 2012): o consolidado do pacote vem zerado e o painel usa a versão posterior pela regra `operand_surviving_version_filed_after_cutoff`, com `result_known_at_observation_cutoff` falso. As 31 vazias no painel têm motivo. A auditoria de 28/11 contou 992 linhas e 546 na base; a conferência achou 993 e 558, sem causa achada para a diferença. Arquivos só no Windows, em `data/audits/rad_992_20261129`.
- **Marcas de perímetro misto e de exercício não civil (subetapa 5c):** a base viva ganha duas marcas de regra quando recebe os documentos do release (`FlagSources.documents`), sem mudar valor. `ttm_perimetro_misto`: em março, junho e setembro, o próprio documento apresenta a janela do ano anterior (o comparativo) a mais de 5% do que o documento do ano anterior informou, em receita, lucro total ou FCO; o TTM soma o acumulado na apresentação nova com o resto do ano anterior na antiga. Na v17 isso dá 2.101 de 14.556 demonstrativos de março a setembro, de 348 companhias; 1.083 só pelo FCO, cujo comparativo é reclassificado com frequência. Pega GPA (2017 e 2021 a 2024), Oi 2021 e 2025, Hypera 2016 e JSL 2020 e 2021. Dezembro não é marcado: o TTM é a DFP de um documento só. `exercicio_nao_civil`: linhas cujo demonstrativo cai nos doze meses depois de uma DFP fechada fora de dezembro e já entregue na formação; são 14 companhias no painel v17, entre elas Estrela (até 2011) e Marambaia.
- **Receita que muda de apresentação no meio do ano (subetapa 5a, errata da v17):** na primeira versão de um ITR, o trimestre isolado da receita pode não bater com a diferença dos acumulados, porque a companhia mudou a apresentação no meio do exercício. Na v17, o TTM somado de quatro trimestres junta as duas apresentações sem marca: a Hapvida tem 1T e 2T líquidos da despesa de seguros e 3T e ano brutos, e o TTM de 31/03/2025 dá R$ 17,1 bi contra R$ 28,9 bi do ano de 2024. Medição de 29/11/2026 (`data/audits/receita_apresentacao_20261129/medir_quebras.py`, quebra acima de 5% e de R$ 1 mi): 142 quebras no consolidado da seleção, em 86 companhias; dos TTMs que cruzam uma quebra, 198 vêm da soma de quatro trimestres; 296 linhas da base viva, em 60 companhias, são para revisar. Regra do pesquisador (29/11/2026), para a rodada 2 (`preparar --quebras-receita`, `marketdata/live/breaks.py` e `presentation_break_guard` em `accepted_quarters.py`): o TTM somado que cruza uma quebra passa para a rota do acumulado do motor, marcado; sem ela, fica vazio com a causa. A v17 não muda.
- **Rastreabilidade:** nas células que usam a versão posterior por `operand_surviving_version_filed_after_cutoff` (as 6 da 003190 e uma de caixa), `component_documents` fica vazio e a versão posterior só aparece na hipótese e em `scope_resolution_json`. Preencher na próxima rodada.
- **Trilha da `vivo_bloco7_1` apagada em 30/11/2026:** por falta de disco e por decisão do pesquisador, saíram da pasta da rodada `C:/motor_execucoes/vivo_bloco7_1` 4.864 arquivos (25,4 GB). Ficaram a trilha PIT final (`pit/reintegrado/analytical_long.parquet`), `insumos`, `configs` e os recibos da pasta principal: 45 arquivos, 2,8 GB, com o sha256 conferido antes e depois. O release `bloco8_3` continua com os arquivos publicados, mas os caminhos de trilha reapresentada, lacunas, ICPC 09 e publicação citados no manifesto dele não existem mais no PC. O `montar.py` da base viva mantém as fontes que lê da rodada. `rodar --a-partir bloco7_1` não funciona mais, porque os resultados por companhia saíram; `preparar --a-partir bloco7_1` tem as configurações e os insumos, sem teste. O sha256 dos 4.909 arquivos e as listas do que saiu e do que ficou estão só no PC, em `data/audits/receita_apresentacao_20261129/vivo_bloco7_1_recibo_20261130`.

## 0j. Revisão independente do Bloco 6 (02/11/2026)

30 agentes revisaram a atualização, o kit de estudos e a leitura. Foram 39 achados únicos: 20 passaram por um verificador que tentou refutá-los, 16 se confirmaram e 4 caíram. Os 16 foram corrigidos, e 3 dos 19 não verificados também. O relatório está em `data/audits/revisao_bloco6_20261102/`.

**Errata da v17, que não é editada:**
- **ATMP3 da Atma (BR_CVM_019100).** Negociado em BDI 07 e 08 de 2020-03-24 a 2025-06-04, pregões que o universo aceita como o mesmo papel. As janelas de símbolos da v17 não o têm, então `tickers_at` fica vazio nesse período. Corrigir na renovação do mercado (Bloco 8).
- **CYRE4 da Cyrela (BR_CVM_014460).** PN negociada desde 2026-01-02, com R$ 2,6 bilhões até 2026-10-01. As janelas da v17 só têm CYRE3. O valor de mercado conta as PN, conferido em 03/11/2026: na formação de 2026-03-31, 72,8 milhões de PN a R$ 25,29 somam R$ 1,84 bilhão, e o total de R$ 11,85 bilhões é o `market_value` da base. Só as janelas de símbolo da leitura ficam sem o CYRE4.
- **Clark-West do par ampliado × mercado.** O mercado da v17 não tem `ln_assets`, que o ampliado tem, então o par não é aninhado e o teste de Clark-West entre os dois não vale. Ele aparece em `comparacao_mesma_amostra` com p unilateral de 0,3% a favor do mercado nos efeitos fixos, enquanto o Diebold-Mariano do mesmo par dá 0,90. Leia o Diebold-Mariano. Os testes contra a média continuam válidos. A chave nova `cw_so_aninhados` deixa o teste nulo em par não aninhado; desligada, reproduz a v17.
- **Leitura da família pelo kit.** A leitura da v17 está certa, porque `conferir_kit.py` declara a especificação anterior como robustez do mercado. O kit, porém, aplicava em silêncio a robustez do ampliado a uma hipótese no mercado. Agora ele exige a declaração.

**Preparo do Bloco 7, em 03/11/2026:**
- **Brisanet:** seleção, universo, referência e janelas de ticker em `data/research/round20`, com BRIT3 para a 026085 até 04/12/2024 e BRST3 para a 027693 desde 05/12/2024. A planilha de referência atribui os dois à 026085; as janelas novas separam os papéis quando o mercado for renovado (Bloco 8). A atualização viva lê a seleção nova; a v17, a anterior.
- **COTAHIST de 2026:** safra datada em `data/raw/safras_b3/20261103`, até 2026-11-03, com sha256. O cache do mercado só é refeito no Bloco 8.
- **Companhia nova na publicação, corrigida em 04/11/2026:** a tabela de companhias do release era a do release anterior, então a 027693 ficaria fora dela. A Ficha e a busca falhariam para ela, e a conferência da leitura podia quebrar ao sorteá-la. Agora a linha vem da planilha de referência, como a da Rumo na v16, e a marca de companhia nova vem da seleção da rodada, não do universo da v17. O preparo de uma safra com seleção nova exige o disco da rodada completa. O roteiro do dia está em [ATUALIZACAO.md](../operacao/ATUALIZACAO.md). Até o Bloco 8, o BRST3 com data responde a 026085.
- **Ambiente das tarefas destacadas, corrigido em 05/11/2026:** `atualizar rodar --destacado` gravava no `job.json` o ambiente inteiro do processo, então uma chave de API definida como variável de ambiente iria para o disco em texto puro. Nenhum `job.json` existente tinha chave de API, e nenhum está no git. Agora o arquivo guarda só as cinco variáveis do projeto (`update.RUN_ENV`), e o processo supervisor herda o resto do ambiente ao iniciar.
- **Ensaio geral, em 04 e 05/11/2026:** o roteiro do Bloco 7 com a safra de 04/11/2026, aprovado em todas as conferências. Os números estão em [ATUALIZACAO.md](../operacao/ATUALIZACAO.md).

**Bloco 7, em 24 e 25/11/2026:**
- **Memória da junção do reapresentado, corrigida:** a rodada parou duas vezes na junção dos 430 arquivos de companhia, porque o Polars usava uma thread por núcleo, e cada uma segurava um bloco descomprimido grande. Agora `update.RUN_ENV` limita a 4 (`POLARS_MAX_THREADS`), e o `job.json` guarda seis variáveis. O número de threads não muda o arquivo: o do PIT saiu byte a byte igual com 4 e com 20.
- **Lacunas não continuam de checkpoint:** a etapa para se a pasta de saída já existe, então relançar uma rodada que passou das lacunas do PIT pede renomear a pasta. Pular uma saída completa com as mesmas entradas seria melhor; por ora, o roteiro manda renomear.
- **Regras curadas fora do catálogo da v17:** `data/live/regras_curadas.json`, somado no preparo (`vintage.release_catalog`). A primeira são as 31 regras do ITR 3T26 da Celgpar, em liquidação, pelo critério D4/D11 da v17. O preparo ao vivo não gera regra para documento novo, nem a mecânica D4/D11 nem a de liquidação. Um formulário zerado só aparece na fila pelos detectores, e só vira NA com uma regra curada. Enquanto a Celgpar estiver em liquidação, cada ITR dela pede o mesmo passo.
- **O release `bloco7` não foi registrado.** A rodada `bloco7` serviu de base para o incremental `bloco7_1`, que só recalculou a Celgpar.

**Decidido em 02/11/2026:**
- **Sucessora da Brisanet (027693), pela regra D1.** Negocia BRST3 desde 2024-12-05, depois da reorganização, e passa na regra de inclusão do universo. A Brisanet do universo (026085) tem a última referência em 2024-09-30. O pesquisador escolheu a regra D1, a mesma de Ambev, AES Tietê e IMC: a sucessora com documentos e ações próprios entra como companhia nova a partir da estreia, sem herdar o histórico da antecessora. A inclusão muda a seleção compartilhada e entra na rodada completa do Bloco 7, com a preparação completa.

**Os 16 achados sem verificação, conferidos em 03/11/2026.** Todos se confirmaram, e todos foram corrigidos:
- **Leitura:** `document` citava o demonstrativo também em colunas de mercado, retorno futuro, ICPC 09, comparação e diagnóstico, onde o número não está. Agora só o contábil, os rótulos e o reapresentado citam documento, e o retorno futuro diz o instrumento em `provider_symbol`, como o mercado. A conferência da leitura deu os mesmos números.
- **Catálogo:** a guarda de versão valia só dentro do processo. Agora o catálogo é conferido a cada import contra `marketdata/resources/catalogo_publicado.json`. O texto do EBITDA aproximado dizia "igual a `ebitda_ttm` onde os dois existem"; são 4 exceções em 11.606 linhas, todas pela diferença entre a D&A da DVA e a da DRE, e a conferência agora olha todas as linhas. A identidade do crescimento repetia a fórmula e passou a usar o ativo publicado um ano antes.
- **Carga tributária do DuPont, decisão do pesquisador:** a versão 1 dividia o lucro total, com as operações descontinuadas, pelo lucro antes dos tributos, e deixava de medir o tributo em 1.158 linhas de 123 companhias. A versão 2 usa só as operações continuadas e é igual a 1 menos a taxa efetiva. O indicador novo `dupont_discontinued_effect` leva o efeito das descontinuadas, e os seis fatores continuam dando `roe_total_ttm`.
- **Kit de estudos:** um indicador novo recebe as marcas de inconsistência da base sobre os mesmos operandos (as 2 linhas de `revenue_growth_period_irregular`). `estudo comparar` aceita `--amostra` e para quando o filtro não deixa nenhuma linha. Num estudo sem o conjunto mercado, a conferência do mercado reconstruído não roda mais contra o ampliado, o que dava 2.001 discrepâncias falsas.
- **Estimação, errata da v17:** `mesmas_linhas_mercado` rodou nas 9.520 linhas de `mercado_anterior`, e não nas 9.518 do mercado, como dizia a documentação do módulo. São 6 linhas diferentes. A chave nova `same_rows_set` escolhe o conjunto; sem ela, a v17 se reproduz.
- **Atualização:** `atualizar comparar` olhava só as companhias da rodada, então uma companhia perdida passava como idêntica. Agora ele compara as companhias dos dois lados e lista as que só existem em um deles.
- **Conferências da atualização:** `conferir_safra.py` lia o efeito dos controles só do lado refeito; agora lê o da v17 pelo `treatment_timeline` do próprio arquivo da v17 e foi refeito. `conferir_safra_piloto.py` passa a contar a origem da célula e foi refeito: nenhuma diferença fora das duas companhias de pacote do RAD do piloto. `conferir_safra_inteira.py` compara todas as colunas das contas, e `conferir_release_vivo.py` confere cada causa e as chaves dos dois relatórios. Essas duas não foram refeitas, porque as rodadas que elas leem já foram apagadas: os JSON guardados são da versão anterior, como dizem os scripts e o guia. O guia também passa a dizer que a prova da rodada completa comparou valor e situação, sem a origem.

## 0k. Bloco 8 (26/11/2026)

- **Resolvidos no release vivo `bloco8_1`:** o ATMP3 da Atma, o CYRE4 da Cyrela e o BRST3 da 027693 desde 05/12/2024. A v17 continua com as errata da seção 0j, porque não é editada. O registro está em `data/audits/bloco8_20261126/LEIA_ME.md`.
- **Aberto:** a tabela de companhias, que vem com o painel, lista o BRST3 também na 026085. O BRST3 sem data, ou com data anterior a 05/12/2024, segue ambíguo entre as duas Brisanet.
- **Revisões da fonte no passado, listadas sem aplicação** (decisão de 26/11/2026, congelar e emendar):
  - um JCP da PNVL;
  - quatro grupamentos que a B3 não publica mais (IFCM, RCSL ON e PN, TCSA);
  - o dividendo de 30/04/2026 do CPFE3 no Yahoo;
  - o histórico do Yahoo de EMAE3, EMAE4 e RAIZ4 antes de 17/07, e o SHOW3.

  A lista está em `data/audits/bloco8_20261126/LEIA_ME.md`.
- **Errata, coleta de eventos da B3 (achada em 07/12/2026):** `renew_events` (`marketdata/live/market_sources.py`) só consultava os códigos dos tickers das séries de referência da v17, que terminam em 01/10/2026. Um código negociado só depois disso nunca era consultado. Na coleta de 07/12/2026, ficaram fora 8 códigos de 7 companhias: FASA e FICT (015423, ex-ATOM), EQMA (016608), MRSA (017949), PASS (025127), OBTC (027910), RIOS (025720) e EGGY (027219). Com isso, o grupamento de 37 para 1 da FASA, com último dia com em 19/11/2026, não entrou nos eventos. **Corrigido em 07/12/2026:** a coleta passa a consultar também todo código negociado no à vista depois do fim das séries, com a companhia pelo FCA e pelo cadastro da CVM; o que não tem uma única companhia fica no `pedido.json` com a causa ([ATUALIZACAO.md](../operacao/ATUALIZACAO.md#mercado-e-base-viva)). Os códigos das séries continuam com a mesma companhia. As safras de eventos já gravadas não mudam: a correção vale a partir da próxima coleta, que deve ser refeita antes de usar eventos posteriores a 01/10/2026 dessas companhias. Como `eventos_b3_20261207` já existe, a nova coleta precisa de outra data (`fontes b3` em outro dia, ou `renew_events` com `today` de outro dia). Os 8 códigos e o grupamento da FASA vêm da coleta do PC e não foram conferidos no contêiner da correção: na próxima coleta, ler `depois_das_series` no `pedido.json`, confirmar FASA e FICT em `acrescentados` com a 015423 (se o FCA ainda não declarar FICT3 ou FASA3, o código aparece em `sem_companhia`) e o grupamento em `eventos_acoes`, e ajustar estes números se divergirem.
  - **Escopo dos códigos acrescentados (fica tudo, 07/12/2026):** a regra consulta todo código negociado depois das séries que não está nelas, e não só os que estrearam depois. Entram bancos, seguradoras e companhias fora do universo que já negociavam, com mais requisições à B3 e um `pedido.json` longo; cada BDR fica em `sem_companhia`. Não há atribuição errada, porque os eventos são usados por `company_id`. Ficou assim porque restringir aos que estrearam depois das séries perderia o próprio caso que motivou a correção: a FASA3 negocia desde 31/08/2026, antes do fim das séries. Restringir ao universo pede manter a lista do universo em dia na coleta; fica como melhoria, se o tamanho do pedido incomodar.
- **Base viva (8.6), corrigido em 26/11/2026 por decisão do pesquisador:** o cenário de deslistagem (`services/quality_flags.py::delisting_rows`) tomava as janelas de 30/09/2026, ainda sem vencer, como deslistagens (224 linhas a mais com −30% e −100%). Agora uma janela com `horizon_not_matured` nunca é deslistagem. Controle: a base v17 refeita com a correção é igual à v17 (`data/audits/bloco8_20261126/base/controle_deslistagem.json`). A mudança está dentro do fecho de imports: a identidade de código das rodadas novas é outra; a reprodução exata da v17 continua na tag `v17-final`.
- **Múltiplos da base viva:** `multiples` mostra só a marca `capitalizacao_corrigida`. As correções da curadoria viva (Schulz e Tenda em 2026-09) estão em `capitalizacao_viva_corrigida`, que a consulta ainda não mostra.
- **Base viva, registrado:** os releases vivos apontam `successions` para as sucessões da v17. O leitor não as usa, e a formação viva lê as dela (`data/research/formacao_viva_bloco8_20261126/sucessoes_liquidez.csv`, com a Brisanet). Trocar exige uma pasta de mercado nova.
- **Kit:** o passo da família de `conferir_kit.py` apaga e refaz `data/estudos/reproducao_v17`. Em 26/11/2026 ele apagou o conteúdo de `resultado/analises` e `resultado/grade` e parou nessas pastas, porque o OneDrive as marca como somente leitura e o Windows recusa `rmdir` de pasta somente leitura. O passo das colunas foi conferido igual ao versionado; a família não foi refeita. Saídas: tirar o atributo das pastas (`attrib -r`) ou levar os estudos para fora do OneDrive.

## 0l. Auditoria de 28/11/2026: errata da v17

Auditoria do programa, da v17 e da base viva `viva_20261125`, com reprodução por caminho independente. O registro está em [data/audits/auditoria_20261128](../../data/audits/auditoria_20261128/LEIA_ME.md). Decisão do pesquisador em 28/11/2026: a v17 não é editada, e a correção entra só na base viva.

- **Errata da v17, valor de mercado com quantidade de ações errada.** Atinge `market_value`, `ln_me`, `bm`, `ln_bm` e `bm_pl_total` destas linhas, e as cópias winsorizadas das suas datas, na v17 e na `viva_20261125`, que herda os valores. O valor de mercado é quantidade vezes preço, e a quantidade usada não é a do ITR ou DFP já entregue na data.

  | Ticker | Formações | Valor na v17 contra o do documento |
  |---|---|---|
  | MEAL3 | 30/06/2022, 30/06/2023 e 30/06/2024 | 32% menor |
  | NEXP3 | 30/06/2021 | 54% menor |
  | NGRD3 | 30/06/2021 (fora do conjunto mercado) | 32% menor |
  | ENGI3 | 31/03/2021 | 43% menor |
  | RCSL3 | 30/09/2023 | 50% menor |
  | AMER3 | 31/03/2022 | 40% maior |
  | AURE3 | 31/12/2024 | 41% maior que o do ITR 3T24, 35% maior que o da DFP 2024 |
  | SOMA3 | 30/09/2021 (fora do conjunto mercado) | 52% maior |
  | MBRF3 | 30/09/2025 | 53% maior que o da ata de 22/09/2025 |
  | LEVE3 | 30/06/2012, 30/09/2012, 31/12/2012 e 31/03/2013 | 3 vezes maior |
  | GOAU3 | 31/12/2015 e 31/03/2016 | 55% menor |
  | TELB4 | 31/03/2018 | 9% maior (PN 80% maior) |
  | CGRA3 | 30/06/2020 | 39% menor |
  | RNEW3 | 31/12/2022 e 31/03/2023 | 55% e 56% menor |
  | AXIA3 | 31/12/2025 | 35% maior |

- **Efeito nas hipóteses.** Com as 22 linhas corrigidas pelo valor documental (20 no conjunto mercado), sem refazer a winsorização: momento, MQO 0,0301 (t 3,02) para 0,0301 (t 3,01) e Fama-MacBeth 0,0310 (t 3,25) para 0,0310 (t 3,24); ln(B/M), MQO 1,847 (t 3,78) para 1,851 (t 3,78) e Fama-MacBeth 1,315 (t 2,44) para 1,316 (t 2,44). Nenhuma leitura de H5 a H8 muda.
- **Preparado para a base viva:** `data/research/ff3_capitalizacao_auditoria_20261128` corrige 22 linhas pela quantidade do documento entregue até a data. Dez vêm da triagem desde 2020. Doze vêm dos documentos da CVM baixados em 28/11/2026, entre elas a MBRF3 de 30/09/2025, que a primeira rodada tinha anulado. **Feito em 29/11/2026:** a base viva `viva_20261125_auditoria` (release `bloco8_3`, o `latest`) usa essa capitalização ([cadeia e resultado](../../data/audits/auditoria_20261128/base_viva/LEIA_ME.md)).
- **Resolvido, antes à espera de documento:** LEVE3, GOAU3, TELB4, CGRA3, RNEW3, AXIA3 e MBRF3, com os documentos em `data/audits/auditoria_20261128/documentos`. Os ZIPs DFP e ITR de 2011 a 2019 não trazem a composição do capital, então antes de 2020 a quantidade só foi conferida pelos saltos entre formações vizinhas.
- **Aberto, não examinado:** as 16 linhas sem ticker da classe `anterior_confere` da triagem, de companhias fora da amostra.
- **Errata do dicionário da v17** (o texto descreve mal, os dados estão certos): `target_date` é o fim do trimestre seguinte à formação nas 11.768 linhas, não "entrada mais três meses"; `exit_date` fica até 5 dias antes do alvo em 74 linhas, pela regra `endpoint_roll_sessions`; `statement_age_days` tem limite de 200 dias na configuração, não 365.
- **Painel, uma célula a conferir:** a receita da Cosern (BR_CVM_018139) em 30/09/2011 cita o ITR 3T11 v1 (documento 12251) com 837.448 mil no acumulado, e esse documento traz 1.214.301 mil no ZIP da CVM. O valor do painel é o da coluna comparativa do ITR 3T12. A Cosern não tem linha na base. No mais, o painel de 2011 a 2019 confere com a CVM: 10.762 demonstrações, ativo igual em 10.077 de 10.095, e as diferenças examinadas são erro de escala do formulário, com o painel certo.
- **Preservação:** `painel_formacao`, `retornos_formacao` e `demonstracoes_anteriores` da `viva_20261125` só existem em `C:/motor_execucoes/bloco8_formacao_2/B/resultado`, que é staging. Copiar para `data/research` antes de qualquer limpeza.

## 0i. Limitações registradas na v17 (30/10/2026)

- **Smart Fit 2T26 no painel PIT.** A versão 1 do ITR (documento 160180, 05/08/2026) traz a receita individual na coluna consolidada do trimestre, R$ 702,8 mi, e a versão 2 (160235, 06/08/2026) corrigiu para R$ 2.177,1 mi. A regra da v17 é a primeira versão arquivada, então ela lê a versão 1 com o erro: são 59 células da referência 2026-06-30, e `Fundamentals("v17").value` devolve R$ 702,8 mi. A base principal vai até a referência 2026-03-31, então nenhuma regressão usa esse dado; `metadados_regressoras` traz 6 dessas células. A leitura do reapresentado está certa.
- **Primeira versão numa safra só de ZIPs.** Documento reapresentado antes do download chega só como versão 2, com `first_version_missing` verdadeiro e data de conhecimento mais tarde. Nos 10 documentos da prova, foram de 0 a 15 dias. Só um download anterior à reapresentação, ou um pacote do RAD, guarda a versão 1.
- **IGB 2011.** O TTM das referências 2011-03, 2011-06 e 2011-09 mistura escalas: os ITR 9734 e 10485 foram corrigidos e a DFP 2010 (documento 6725), não. Só o painel é afetado; a IGB não tem linha na base antes de 2013-06-30.
- **TIET 2017.** Betas nulos de 2017-06-30 a 2017-12-31. A chave que os recupera muda 225 betas em 20 companhias e fica desligada.
- **Rótulos `concordante`.** Os 119 herdados não foram refeitos. Nenhum valor depende deles.
- **Direitos: cerca de 30 janelas E10 "manter".** Sem prova de suspensão: ficam como estão.
- **`ticker` do painel.** Nulo em 7.653 de 19.229 linhas, inclusive todas as 896 depois de 2025-09-30, desde a v12: o release só carrega a coluna adiante, e quem a escrevia não existe mais. Onde há valor, ele diverge do ticker da formação em 1.957 de 8.668 linhas. Consulte por `company_id`. A base não é afetada, porque usa `provider_symbol`.
  - **Saída da coluna: código pronto (05/12/2026), ainda não entregue.** Decisão do pesquisador em 29/11/2026 (frente 7d, opção a): a coluna sai dos releases vivos seguintes, sem ser trocada por outra, e quem quiser o símbolo usa a leitura (`instruments.ticker_at`, `resolve`). A medição refeita é 7.653 nulas de 19.229 na v17, 7.961 de 19.537 no bloco8_3, e divergência do ticker da formação em 1.959 de 8.675 referências; os números 1.957 de 8.668 acima não se reproduzem. Como fica no código: `panel_release.deliver` aceita a chave `dropped_columns` (vazia por padrão). A coluna listada sai do painel anterior antes da comparação, da exigência de colunas e da aba Painel do Excel, e o manifest registra o que saiu, então `mudancas_vs_<anterior>` não acusa mudança sem causa. `marketdata/live/release.py` passa `dropped_columns: ["ticker"]` em todo release vivo, tolera um anterior que já não tenha a coluna e reescreve a orientação "Ticker" do guia. `formation_panel` usa só as colunas de mercado que o painel tem: sem `ticker` no painel, a `v10d_ticker` (cópia dela) some da formação, de `selecao_instrumentos.csv` e, por consequência, da base (`estimation_preparation` só exporta as colunas presentes). `symbols.reading_symbols` também tolera a ausência. Com painel que tem a coluna e sem `dropped_columns`, a entrega é idêntica à de antes (teste `test_deliver_with_an_empty_dropped_columns_is_the_delivery_of_today` e conferência contra o código de 989a8d6). A v17 e as entregas preservadas não mudam.
  - **Entra no próximo release de painel, que precisa ser rodada inteira.** `panel_release.py` está no fecho de imports de toda rodada viva (`incremental.CODE_MODULES`): a assinatura compartilhada muda, e `--a-partir` é recusado. `formation_panel.py` muda a identidade das formações e bases novas. A capitalização única (base_capunica_20261204) não trouxe painel novo, então a coluna continua lá e na rodada3_base. Na próxima base viva, a trava precisa declarar a causa da saída de `v10d_ticker` (a configuração da trava de base_capunica a lista). Conferir no computador, fora de rodada: a suíte inteira, `ruff`, e depois da rodada `conferir_leitura.py` e `conferir_kit.py` (a leitura não lê a coluna, então os números do guia não devem mudar), o painel novo sem `ticker` e o resto igual ao anterior, e os controles `chaves_painel` e `dicionario_painel` ok. O dicionário herdado mantinha a linha de `ticker`, e o controle `dicionario_painel` não reclamava, porque só olha coluna sem entrada. Desde a revisão de 05/12/2026, `dropped_columns` também tira a linha do dicionário, e o manifest a lista em `retiradas_do_dicionario`; sem `dropped_columns`, o dicionário é o de antes (teste).
- **Teste instável, resolvido em 01/11/2026.** `test_cancel_ends_the_command_and_keeps_cancelled` falhava raramente, em cerca de 3 segundos. Causa provada: no Windows, abrir `job.json` no instante em que outro processo o troca dá `PermissionError`. Com um processo gravando e outro lendo por 20 segundos, foram 136 falhas de leitura em 99 gravações. A gravação já repetia a tentativa, e a leitura não. Agora `job_runner._read` também repete. O mesmo erro podia derrubar a tela Tarefas.
- **Errata do LEIA_ME selado da v16.2:** o texto da Locamerica fala em outro mecanismo. O certo são os operandos `FY_prior` e `YTD_prior`, nas janelas ÚLTIMO, como consta na seção 4 deste arquivo. O arquivo selado não foi editado.

## 0h. Feito na v16.2 (30/10/2026)

- **Decisão do pesquisador (30/10/2026):** das 9 entradas antigas restritas à DRE que a v16.1 não estendeu, as 7 cujo ano comparativo
  só tem documentos individuais passam a cobrir os fluxos (Raia 2, Locamerica 3, Bemobi e Boa Safra), e o ITR 1T16 da Raia ganha uma
  entrada nova. Critério e evidência em `data/audits/v16_2_20261030`.
- **Revisão fechada para as outras 2:** TIM DFP 2022 (os ITR de 2021 publicam os dois escopos e as subcontas do DFC diferem; o 4T21
  não é conferível) e Sendas DFP 2019 (sem documento de 2018 no acervo). O NA fica como ausência justificada.
- **Rodada contábil inteira refeita.** Contra a v16.1, 98 células do PIT (71 de NA para valor e 27 de arredondamento na Raia) e 74 do
  reapresentado mudam, em 4 companhias, todas com a causa `escopo_estendido_v16_2`; nenhuma observação entra ou sai.
- **Base:** as mesmas 11.762 linhas. Raia Drogasil 2016-06 e 2016-12 voltam ao ampliado (11.500) e ao mercado (9.510).
- **Aba Como usar do Excel do painel:** 5 orientações antigas atualizadas (`data/audits/v16_2_20261030/painel/corrigir_orientacoes_v16_2.py`).
  As próximas entregas herdam o texto corrigido; as preservadas ficam como estão.
- **Do plano v16, fica só a Fase 6** (calendário, §4).

## 0g. Feito na v16.1 (29/10/2026)

- **Decisão do pesquisador (29/10/2026):** o bloco mecânico dos comparativos zerados fica, e as 12 entradas antigas de equivalência
  individual restritas à DRE que seguem o critério da decisão 1 (primeira consolidação, acumulado corrente igual nos dois escopos) são
  estendidas aos fluxos (DFC, DVA, DRA) das mesmas janelas. Os saldos continuam com a correção 7.
- **Rodada contábil inteira refeita** com a política de escopo v16.1 (`data/audits/v16_1_20261029`). Contra a v16, 100 células do PIT
  e 192 do reapresentado passam de NA para valor, em 7 companhias, todas com a causa `escopo_estendido_v16_1`; nenhuma observação
  entra ou sai.
- **Base:** as mesmas 11.762 linhas. Sabesp 2024-06 e 2024-09 e TIM 2023-06 voltam ao ampliado (11.498) e ao mercado (9.508).
- **Errata da v16:** o texto de `beta_capm` no dicionário citava a Méliuz entre as sucessoras da correção 5; é a IMC. Corrigido na v16.1.
- **Do plano v16, fica só a Fase 6** (calendário, §4).

## 0f. Feito na v16 (Fase 5, 29/10/2026)

- **Rodada contábil inteira refeita**, com:
  - a Rumo Logística;
  - as correções 1, 3, 4 e 7 do motor;
  - a decisão 1 (crescimento pelo comparativo individual: TIM S.A. 2021 e Unicasa 2T13).

  Comparador v16 × v15.1: nenhuma célula sem causa. O PIT tem 1.348 células alteradas, de 31 companhias, e o reapresentado, 1.950, de 29.
- **Achado dos comparativos zerados da primeira consolidação:** 85 documentos de 29 companhias. Entram no catálogo v7 em dois blocos:
  - conferido no PDF: 1.575 regras;
  - mecânico: 12.683 regras.

  A política de escopo v16 tem 17 entradas novas, das quais 11 mecânicas.
- **Formação e base:**
  - **Correção 5:** betas com antecessora de outra companhia, em 59 linhas da base (Ambev, IMC, AES Tietê e Rumo S.A.). Ambev e IMC entram no mercado.
  - **Correções de valor:** Padtec 2016-12 e RJ Capital 2013-03 ficam NA.
- **Base v16:** 11.762 linhas e 352 companhias.
  - Entram as 4 linhas da Rumo e saem 4 linhas do bloco mecânico: Raia Drogasil 2012 (×3) e Mater Dei 2022-06.
  - Ampliado: 11.495 linhas. Mercado: 9.505.
- **Estimação pelo módulo:** com o bootstrap selvagem também nos efeitos fixos. A especificação principal é a da v15.5: 8 de 38 coeficientes em painel significativos com o t duplo.
- **Planilha e cadeia:**
  - planilha v16;
  - Excel do painel v16;
  - cadeia de 26 passos (`data/audits/didatico_v16_20261028/cadeia_v16.json`);
  - selo.
- **Gerador da planilha:** o fim do NEFIN voltou a ser lido do dicionário. Na planilha v15.5, preservada, a aba Resultados mostra "None" no lugar de 08/09/2026, e a aba Limitações diz "Fim do NEFIN não encontrado".

## 0e. Feito no plano da v16 antes da rodada, sem mudar valores (28/10/2026)

- **Fase 1:** conferências antigas classificadas (ver §4).
- **Fase 2, higiene da formação:**
  - símbolo B3 num só lugar;
  - uma só contagem de antecessora;
  - erro explícito para símbolo em dois arquivos de `signal_reference_series`;
  - teste de ponta a ponta da leitura pela formação.
  - Trava: a formação e a base v15.5 refeitas saem iguais, dentro de 1e-12 nas regressões, com o código anterior como controle
    (`data/audits/higiene_formacao_v16_20261028/`).
- **Fase 3, estimação como módulo:** `marketdata/estimation` com `python -m marketdata estimate <config>`, no lugar da cadeia de 14
  scripts.
  - Configuração da v15.5 em `examples/estimate_v15_5.json`.
  - Os scripts e os testes deles ficam como registro.
  - Para a Fase 5:
    - `compare_tables` admite linhas novas, mas recusa toda célula mudada. A comparação v16 × v15.5 precisa de um modo que
      classifique as mudanças por causa: especificações cujo n mudou pelas linhas da Rumo ou pelas correções da Fase 1.
    - O gerador da planilha v16 lê `bootstrap_selvagem.csv` pelo nome das colunas, que agora inclui `modelo`, e o resumo
      `analises.json`, que substitui `analises_v15_5.json`.
  - Bootstrap selvagem por data também nos efeitos fixos.
  - Trava: o módulo reproduz a estimação v15.5 (17 saídas, 1e-9 relativo ou 1e-12 absoluto), em
    `data/audits/estimacao_modulo_v16_20261028/`.

- **Fase 4, Rumo Logística:** universo, seleção e referência v16 (`data/research/round19`).
  - Insumos da rodada contábil, com as conferências do método e da projeção no GATE.
  - Piloto do PIT idêntico à v15.1 no GATE: 27.900 células.
  - Candidato, série e volumes da RUMO3 para a formação.
  - Regra e espelho dos alertas de comparabilidade.

## 0d. Feito na v15.5 (revisão geral do projeto de 28/10/2026)

- **Correções de dados:**
  - beta das sucessões com o sucessor já listado (ELPL3, PCAR3; 28 linhas): o mês da sucessão contava duas vezes;
  - crescimento da receita de período irregular fora dos conjuntos (6 linhas);
  - variantes de limiar com a escala da capitalização v15.3;
  - coluna bruta do Gretl com disponibilidade posterior (1 célula);
  - textos do dicionário e colinearidade por conjunto.
- **Decisões adotadas:** período principal desde 2012; t agrupado por companhia e data com p pela t de Student; primeiro
  divulgado. A tabela principal e as análises (magnitudes, wild bootstrap, Driscoll-Kraay, Clark-West, IC, quintis) estão em
  `data/audits/estimacao_v15_5_20261028/analises_v15_5`.
- **Projeto:**
  - portão com disponibilidade, meses do beta, limites da winsorização e liquidez flexível;
  - hash da configuração com LF e fins de trimestre numa função;
  - configuração achatada, ponto de entrada único e gerador da planilha próprio;
  - insumos da base no git e previsões fora dele;
  - teste dos links no CI e 37 testes novos;
  - relatórios das auditorias no git.

## 0c. Feito na v15.4 (resposta à validação independente da v15.3, de 27/10/2026)

- **Versão do documento da observação:** a descrição absoluta (sempre a versão mais recente) foi corrigida no dicionário, nos LEIA_ME,
  no guia de uso, no guia do método e na planilha. Em 4 linhas da base (Tecnosolo, Blue Tech, Marisa e Grupo Toky) a referência se
  repete de uma formação anterior e fica a versão da primeira formação, pela convenção do primeiro divulgado; todas já tinham a marca
  `revisao_conhecida_nao_usada`. Duas são reapresentações (escolha metodológica) e duas não mudam as regressoras; nenhuma é erro
  comprovado ([lista](../../data/audits/didatico_v15_4_20261028/documento_observacao_versao_anterior_v15_4.csv)). Dados iguais aos da v15.3.
- **Propostas metodológicas ao pesquisador, não aplicadas:** (1) período principal desde 2012; (2) t agrupado por companhia e data
  como principal; (3) manter a convenção do primeiro divulgado (a alternativa exigiria mudar a regra das observações e refazer a rodada).

## 0b. Feito na v15.3 (resposta à auditoria da base v15.2, de 27/10/2026)

- **Escala do valor de mercado:** 8 linhas de 6 companhias com o valor de mercado cerca de 1000 vezes abaixo (ou 100 vezes acima)
  corrigidas na [capitalização v15.3](../../data/research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md) (127 meses de 11 companhias);
  mudam também o `bm_winsor` e o `bm_winsor_w25` das 5 datas afetadas. Checagem nova `escala_valor_mercado` no portão de qualidade.
- **Inferência:** t agrupado por data e por companhia e data (Cameron, Gelbach e Miller) no MQO com efeito de data e nos efeitos fixos;
  o t por companhia de antes não muda. Com o agrupamento duplo, 227 dos 861 coeficientes significativos a 5% deixam de ser.
- **Decisão proposta ao pesquisador:** relatar o t duplo como principal, mantendo o t por companhia para comparar com as versões
  anteriores. Continuam abertas as duas da v15.2 (período desde 2012; convenção do primeiro divulgado).

## 0a. Feito na v15.2 (resposta à auditoria independente da v15.1)

- **Revisões contábeis:** convenção do primeiro divulgado descrita e medida; os 226 pares da auditoria classificados (todos escolha
  metodológica); marca `revisao_conhecida_nao_usada` (347 linhas) e cenário `sem_revisao_conhecida_nao_usada`.
- **Gretl:** calendário civil preservado (2011T4 vazio), conferido no Gretl.
- **Período e cobertura:** período desde 2012 recomendado, com o impacto medido; companhias com poucas observações classificadas.
- **Decisões propostas ao pesquisador:** adotar o período desde 2012 como principal; manter (recomendado) ou trocar a convenção do
  primeiro divulgado pela última versão disponível em cada formação (exigiria mudar a regra dos trimestres aceitos e refazer a rodada).

## 0. Feito na v15.1 (resposta à auditoria independente da v15)

- **Versões contábeis:** saem 2.824 versões substituídas antes da primeira formação e 1 com erro evidenciado no próprio documento
  ([version_selection.py](../../marketdata/sources/cvm/version_selection.py)). Iochpe-Maxion e Coelce iguais aos contrafactuais da
  auditoria; as 116 formações da triagem classificadas ([triagem_116_v15_1.csv](../../data/audits/v15_1_20261026/triagem_116_v15_1.csv)).
- **Corte estrito dos sinais de mercado:** `known_at_rolled_exit` desligado; as 773 células das 128 observações iguais ao corte
  estrito da auditoria, sem exclusão de linha.
- **Rastreabilidade, manifesto, colunas novas e cobertura:** conferidos e descritos no
  [LEIA_ME da base v15.1](../../data/exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md).
- A auditoria independente da v15.1 foi feita em 26/10/2026; a v15.2 responde a ela.

## 1. Feito na v15

- **Cadeia da v15, etapas 1 a 12 do plano:** coleta e montagem das versões originais do RAD, passo `anexos`, piloto, rodadas PIT,
  reapresentada e ICPC 09, cópia conferida, comparador v15 × v14.1, release-panel, formação v15, base v15 sem o cenário dos
  critérios anteriores, estimação, Excel e documentação (commits fb96cc4 e f3c14fe). O LEIA_ME da v15 ficou na base
  ([LEIA_ME_BASE_DIDATICA_V15.md](../../data/exports/mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md)) e nos scripts
  ([didatico_v15_20261025](../../data/audits/didatico_v15_20261025/LEIA_ME.md)); `data/audits/v15_20261024` não tem LEIA_ME próprio.
- **C1, C2 e C3:** versões originais dos documentos reapresentados no PIT (283 versões com escala trocada ficam fora), curadoria
  documental (PL da Viver, da CBA e da CESP; escala da Sergen; comparativos da Sabesp e da CSU; capitalização da Azul, com a marca
  `capitalizacao_quantidade_documental`) e 34 eventos de provento documentados na série B3 (entre eles os da FRAS4 e da BRST3).
- **Regras A e B:** as regras mal aplicadas (A) foram corrigidas, e as regras B1, B2, B3, B4, B6, B7, B8 e B11 foram adotadas por decisão
  do pesquisador (ver o LEIA_ME da base).
- **Recontagem das lacunas** nas três camadas da auditoria ([recontar_lacunas_v15.py](../../data/audits/didatico_v15_20261025/recontar_lacunas_v15.py),
  seção "Recontagem" do LEIA_ME da base): formações intermediárias excluídas 1.190 → 859, todas ausência justificada (D).
  A recontagem achou que a checagem de datas da preparação e o portão de qualidade rejeitavam a saída recuada pela B2 (89 janelas);
  corrigido, com as marcas `entry_roll_sessions` e `exit_roll_sessions` na base.
- **B3, equivalência de escopo misto, e TIM 1T24** (25/10/2026): catálogo gerado por
  [equivalencia_escopo_b3.py](../../data/audits/didatico_v15_20261025/equivalencia_escopo_b3.py) com os documentos conhecidos no corte
  (275 das 494 somas mistas do PIT), lido pela preparação da base; 24 formações voltam, com a marca `escopo_equivalente_b3` e o cenário
  `sem_escopo_equivalente_b3`. O FCO TTM da TIM de 31/03/2024 passa (trimestres consolidados iguais aos individuais). Achado à parte, sem
  tratamento: a TIM de 31/03/2026 usa um trimestre individual de documento que tem o consolidado (fica D).
- **Variantes de limiar da formação v15** (3 e 10 pp): faltavam (a estimação pulava a variante ausente); geradas por
  [gerar_variantes_v15.py](../../data/audits/formacao_v15_20261024/gerar_variantes_v15.py) e estimadas.
- **Limpeza de 25/10/2026:** a área de rodadas (28,7 GB) e o material da v14.1 que a v15 não lê (2,38 GB; conferida e apagada com a confirmação do
  pesquisador).
- **Cenário dos critérios anteriores e seletor de amostra da interface:** retirados. A amostra principal do trabalho é a base v15; a
  v14.1 e o cenário conjunto ficam preservados ([histórico](../../ENTREGA_FINAL/HISTORICO/LEIA_ME.md)).

## 2. Cadeia e curadoria que continuam

- **Casos documentados de `data/audits/v15_20261024/c2/casos_pendentes.json`:** TIM 1T24 (resolvido pela B3), Locamerica 2015 e
  CELGPAR 2022 (ausências justificadas) e Americanas 3T21 (total do FCO ausente do formulário; ausência justificada, com a opção de
  código registrada). O LEIA_ME da base lista também o PL ambíguo da Viver e da CBA como ausência justificada.
- **Marcas por linha das regras B1–B11 na base:** a rolagem das pontas (B2) tem marca na base; as demais regras ficam nas trilhas
  do painel e não viram marca na base.

## 3. Decisões abertas do pesquisador

Nenhuma aberta. A **B5** (rota acumulada do documento corrente, `route_disagreement_action`) foi **encerrada como não adotada** em
30/10/2026: no piloto da v15, a rota bateu com o reapresentado em 8 de 81 células (a v14.1 em 55; evidência em
`data/audits/v15_20261024/piloto/b5_guarda_comparativo.json`). As 1.503 células de TTM com rotas divergentes ficam com a soma aceita;
a v17 acrescenta marca e cenário e corrige a documentação.

## 4. Itens antigos ainda abertos

**Conferidos na Fase 1 da v16 (28/10/2026).** A evidência caso a caso está em
`data/audits/conferencias_v16_20261028/` ([LEIA_ME](../../data/audits/conferencias_v16_20261028/LEIA_ME.md) e
`classificacao_v16.csv`).

Fechados, sem pendência:
- ROA tardios (Profarma, BrasilAgro, Grupo Mateus): recuperados pela versão 1 do RAD.
- Reapresentações sem ponte: 6 casos ok e 10 ausências justificadas.
- Betas curtos AMBV3, JPSA4, ALLL3 (2011) e IMCH3: ausências justificadas. IGTI3 e RAIL3: ok.
- Eletropar 2014-06: ausência justificada. O ITR veio datado de 30/03 por erro de preenchimento, e a companhia não tem linha na base.
- E06: CelgT (ausência justificada), Bemobi e Padtec no E05 (ok).
- Invariância do DFC fora dos 13 escopos: ok, 60 pares e nenhum divergente.
- Desempenho do motor: a trilha por referência já entrou. Integrar sem o arquivo longo e usar grupos de linhas maiores são
  otimizações opcionais, sem efeito nos valores.

Executados na v16 (29/10/2026), cada um atrás de chave nova ou como dado curado (ver §0f e o LEIA_ME da base v16):
- invariância do DFC pelo escopo efetivo, janela substituída da JBS e ITR 2026 da TIM;
- método do DFC da RJ Capital 03/2013: entrou como correção de valor da base (NA), não no motor;
- betas com antecessora de outra companhia (ABEV3, MEAL3, TIET e o par RAIL3 ← RUMO3): 59 linhas da base;
- crescimento pelo comparativo individual (TIM S.A. 2021 e Unicasa 2T13) e giro da Padtec 2016-12 como NA;
- Rumo Logística (CVM 23450), com a emenda RUMO3 → RAIL3 documentada no IPE, os alertas de comparabilidade pelo espelho do EVT023,
  `new_v16` no painel e na base e a amostra `sem_novas_v16`;
- BrasilAgro em 03/2023: retirada na revisão (a data do motor está certa);
- data do ITR da Eletropar: fica como está, pela regra de não deslocar datas.

**Fechados na v17 (conferidos na base v17 em 30/10/2026):**
- **Locamerica 2T17, 3T17 e 1T18 (formações de 30/09/2017, 31/12/2017 e 30/06/2018):** o FCO TTM voltou nas três linhas, que estão no ampliado e no mercado. O gargalo
  era o `FY_prior` da DFP 2016 (65995) no 2T17 e no 3T17 e o `YTD_prior` do ITR 1T17 (64636), janelas ÚLTIMO só individuais, e a versão 1 do 1T18 (73882). **Errata:** a v16.2
  registrou "outro mecanismo" aqui e no LEIA_ME da base, e as entradas dela miraram janelas PENÚLTIMO de outros documentos.
- **Raia Drogasil 2012 e Mater Dei 2022:** entraram com a leitura do documento, com alerta de comparabilidade (a Raia absorveu a Drogasil em 2011). A Raia ganhou 3 linhas em 2012, e a Mater
  Dei ganhou a linha de 2022-06.

**Fechado em 31/10/2026:** formação reproduzível. A variação dos betas no último dígito não vinha da ordem de soma, como se supunha, e sim do MKL, que muda a rotina conforme o alinhamento da memória. Com `MKL_CBWR=COMPATIBLE`, agora no ambiente das rodadas, duas execuções dão arquivos iguais, e a diferença contra a v17 é de até 2,7e-14.

**Dependem de calendário (Fase 6 do plano v16, na versão seguinte à v16.2):**
- Fatores do NEFIN para as janelas com saída depois de 08/09/2026: renovar a safra quando o NEFIN publicar. Em 28/10/2026, o arquivo
  publicado ainda era idêntico ao de 18/10/2026.
- ITR do 3T26 (novembro de 2026): a formação de 30/09/2026 só tem retorno completo em janeiro de 2027.
