# Base 4.0: limites conhecidos

O que a base não sabe, não corrige ou só marca. São os limites já conhecidos em 26/12/2026, com o painel publicado. A lista final é **pendente**: a auditoria independente e os controles de estresse da base pronta podem acrescentar outros. O que ainda está aberto e deve fechar antes da base está em [PENDENCIAS](../PENDENCIAS_PROXIMA_VERSAO.md), e não aqui.

## Informação na data

- **Correção provada depois do mês.** O valor de mercado é o certo para o mês, mas parte das correções usa documento entregue depois. Filtre por `capitalizacao_prova_posterior` se o estudo só aceita o que se sabia. Desde 24/12/2026 a marca cobre também as correções da própria FF3 (FRE desmentido, tesouraria pela posição seguinte, leitura corrigida e outras), e não só o registro do erro provado. No ensaio com a FF3 2.25 definitiva são 715 meses de 158 companhias; nas formações da rodada5_base seriam 174 linhas de 104 companhias. Linhas na base: <!--n:linhas_prova_posterior-->pendente<!--/n-->.
- **Classe quase sem negócio, linha liberada da trava.** Das 189 linhas liberadas, 31 das 180 anteriores citam um FRE entregue depois do mês (decisão "FRE de qualquer data") e não levam a marca de prova posterior. A revisão independente conferiu que nas 31 já havia FRE da companhia entregue até o mês, sem múltiplo entre as classes. Nas 9 da Schulz o FRE anterior com o mesmo texto está citado no motivo.
- **Painel lido direto.** Algumas células usam uma versão entregue depois do corte, porque a original não está nos dados abertos. Na v17 são 1.862 células de 58 companhias com `result_known_at_observation_cutoff` falso, por essa causa ou por outra. No painel da 4.0 são <!--n:conhecidas_depois-->1.530<!--/n-->, de <!--n:conhecidas_depois_companhias-->49<!--/n--> companhias, listadas por linha em `variables_known_later`. A leitura com `as_of` respeita a data; quem abre o painel direto tem de olhar `result_available_from`. A regra geral ainda não foi decidida ([detalhe](../pendencias/ebitda_divulgado.md)).
- **Primeiro divulgado.** A base usa a primeira versão que sobrevive à seleção. Revisão posterior não entra; a linha leva `revisao_conhecida_nao_usada`.
- **Marcas do passado.** `company_rows_main` e `company_rows_common` contam a amostra inteira e só servem para cenário.

## Demonstrações

- **Vazio com causa.** Onde as rotas da DRE discordam e nada desempata, a célula fica vazia. O lucro dos controladores de doze meses fica vazio no meio da série em <!--n:controladores_vazios-->367<!--/n--> linhas do painel, de <!--n:controladores_vazios_companhias-->90<!--/n--> companhias. As linhas com valor passaram de 15.330 na 3.0 para 16.214. A causa está na linhagem.
- **Desempate pelo ITR seguinte.** Se o ITR seguinte repete o erro, ele confirma o número errado. O terceiro trimestre não tem ITR seguinte no exercício ([detalhe](../pendencias/dre_acumulado_e_trimestres.md)).
- **EBITDA divulgado cobre pouco.** A coleta que entrou na 4.0 tem 62 exercícios, e o divulgado vale como EBITDA em <!--n:ebitda_divulgado-->15<!--/n--> linhas do painel. Fora dela, a divergência entre DVA e DFC continua deixando o EBITDA vazio. A [coleta 6b](../../../versionado/audits/ebitda_6b_20261226/LEIA_ME.md), lida depois, fica para a versão seguinte ([detalhe](../pendencias/ebitda_divulgado.md)).
- **Risco sacado vazio não é zero.** Muitas companhias só abriram a conta com a regra contábil de 2024. A série não se compara no tempo sem cuidado ([medição](../../../versionado/audits/risco_sacado_20261223/LEIA_ME.md)).
- **Caixa e dívida que só a nota mostra.** A correção vale onde a nota foi lida. Nas demais, vale a conta do balanço ([medição](../../../versionado/audits/caixa_divida_20261223/LEIA_ME.md)).
- **"Ausente no painel" não é "inexistente na CVM".** O painel começa em 03/2011.
- **EBIT sem confirmação em 48 janelas de 29 companhias.** O lucro do documento foi corrigido ou esvaziado, mas nada confirma nem desmente o EBIT, que ficou como publicado ([lista](../../../versionado/audits/erros_de_conta_20261224/casos_lucro.csv), coluna `ebit`).
- **BR Malls (019909), EBIT de doze meses em 09/2024, na data.** Sai R$ 3.883.354 mil, e o certo é R$ 3.808.017 mil. O EBIT de 2023 tem R$ 75.343 mil a mais no ITR e na DFP, e a prova, o comparativo da DFP 2024, só foi entregue em 20/03/2025. Antes dela, vale o publicado. O de 09/2023 já está certo desde 14/11/2024, e por isso a subtração não anula a diferença.
- **BHG (020907), 2011 a 2014.** A companhia publicou como lucro total a parte dos controladores, e os outros quadros não concordam num total. O lucro de doze meses fica vazio em parte dessas datas, o dos controladores junto. O primeiro trimestre de 2012 segue como publicado: o fluxo de caixa não o desmente do mesmo modo nos dois documentos que o trazem, e a troca tira ou põe R$ 367 mil nos doze meses que o usam. O primeiro trimestre de 2011 também muda de um documento para outro: total de 6.022 e controladores de 5.779 no ITR de 2011, 6.265 e 6.022 no comparativo de 2012, com 6.265 na individual (R$ mil) ([detalhe](../../../versionado/audits/total_da_individual_20261225/LEIA_ME.md)).

## Valor de mercado

- **Antes de 2020 a quantidade é menos conferida.** Os dados abertos de DFP e ITR não trazem a composição do capital de 2011 a 2019. Ali a prova vem do FRE, das atas e dos saltos entre formações.
- **Aumentos sem ata.** 324 eventos não estão no quadro do FRE nem têm ata no índice ([lista](../pendencias/quantidade_de_acoes.md)).
- **Aumento em companhia com mais de uma classe.** 23 linhas ficam vazias, porque o FRE diz só "preferenciais" e não separa PNA de PNB.
- **Tesouraria sem confirmação.** Uma posição acima de 10% das emitidas espera um documento que a confirme, e a linha fica vazia até lá. Eram 41 linhas de 12 companhias na última prova; recontar na rodada definitiva ([detalhe](../pendencias/capitalizacao_no_pacote.md)).
- **CTAX11** segue a regra geral de units, embora a composição do FRE erre o preço em 2,5%.
- **Documentos que só o RAD tem.** Sem eles, a linha fica como está ou vazia, com a causa ([lista única](../pendencias/documentos_so_no_rad.md)).

## Retornos, momento e betas

- **Janelas que ficam no Yahoo.** Onde a série da B3 quebra, a segunda fonte não confirma o retorno. Na medição sobre a v17 são 206, e 127 delas levam `retorno_yahoo_sem_serie_b3`. Na base ficam <!--n:janelas_yahoo-->pendente<!--/n-->, <!--n:linhas_yahoo_sem_b3-->pendente<!--/n--> com a marca.
- **Janela sem rótulo de segunda fonte.** Na v17, 771 linhas têm `return_cross_check` vazio, e 232 seguiriam assim ([detalhe](../pendencias/estresse_retornos_cadastro.md)). Linhas na base: <!--n:janelas_sem_rotulo-->pendente<!--/n-->.
- **Saída da bolsa por valor que não é certo.** Há saídas pelo teto da oferta (Somos), sem a parcela contingente (IGB) ou pela alternativa em dinheiro. A ressalva está na coluna própria do [registro](../../../versionado/live/deslistagem/LEIA_ME.md).
- **Onze janelas sem a ponta final** e fora do registro. Sete têm documento e esperam preço; as quatro de 2011 ficam antes do período da base ([detalhe](../pendencias/estresse_retornos_cadastro.md)).
- **Um pregão fora entre janelas.** A saída é o fechamento da formação seguinte, e a entrada, o pregão depois dela. Quem encadeia retornos perde cerca de um pregão por trimestre.
- **`return_extreme_review` só marca altas** acima de 100%. Quedas grandes ficam sem marca.
- **TIET em 2017** não tem beta de 06 a 12/2017.
- **`ret_capm_pct` e `ret_ff3_pct`** só existem até onde vão os fatores do NEFIN. A última janela com fator termina em <!--n:fatores_ate-->pendente<!--/n-->, e <!--n:linhas_sem_fator-->pendente<!--/n--> linhas ficam sem ele.

## Cadastro

- **O nome e a situação da tabela de companhias são os de hoje,** em todos os anos. Para a data, use as três colunas do FCA.
