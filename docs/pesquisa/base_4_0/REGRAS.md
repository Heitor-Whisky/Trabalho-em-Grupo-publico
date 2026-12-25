# Base 4.0: regras de método decididas

As regras abaixo valem para todas as companhias. Todas são decisões do pesquisador, tomadas entre 28/11 e 24/12/2026. Aqui fica o resumo; o mecanismo, as datas e as provas estão no documento de cada linha. As decisões anteriores, que continuam valendo, estão em [DECISOES.md](../../conhecimento/DECISOES.md).

**Conferido em 24/12/2026, na nuvem:** as chaves do motor e as da FF3 estão ligadas nos arquivos de configuração da rodada. O que cada regra muda na base é pendente.

## Demonstrações

| Regra | Onde está ligada | Desde |
| --- | --- | --- |
| **Uma rota para a DRE inteira.** Receita, EBIT, lucro antes do imposto, imposto e lucro de doze meses de uma linha saem da mesma conta. O lucro dos controladores segue a do lucro total. Sem conta comum, ficam vazios, com causa ([detalhe](../pendencias/dre_rota_unica.md)) | [rota_dre.json](../../../versionado/live/rota_dre.json) | 3.0 |
| **Acumulado que contradiz os trimestres.** Com sinal trocado ou mil vezes diferente, nem o acumulado nem a soma valem até o ITR seguinte desempatar. O primeiro trimestre contraditado segue a mesma ideia ([detalhe](../pendencias/dre_acumulado_e_trimestres.md)) | [acumulado_contraditado.json](../../../versionado/live/acumulado_contraditado.json) | 3.0 |
| **Despesa com sinal trocado.** Quando a companhia digita uma despesa positiva, o lucro sai maior pelo dobro dela. A despesa e os totais que a somam são corrigidos desde a entrega, com o lucro que abre o fluxo de caixa como prova ou, onde ele não serve, a soma das partes do lucro: 29 documentos. A demonstração que o fluxo de caixa desmente sem uma conta trocada que explique fica vazia, com causa: um documento. O mesmo vale para as linhas que a DVA desmente quando a troca do sinal explica quase toda a diferença, mas não dentro da folga: três documentos da Cobrasma ([detalhe](../../../versionado/audits/sinal_trocado_20261224/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `SIGN_FLIP_`, `DFC_CONTRADICTS_` e `DVA_CONTRADICTS_` | 4.0 |
| **Lucro dos controladores na linha dos minoritários.** Sem minoritários no balanço e com o mesmo lucro na demonstração individual, o lucro é todo dos controladores: 94 documentos corrigidos. Quando a individual desmente o zero mas não há prova da divisão, as duas partes ficam vazias, com causa: 23 documentos. O lucro total não muda ([detalhe](../../../versionado/audits/lucro_dos_controladores_20261224/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `OWNERS_IN_NCI_LINE_` e `OWNERS_ZERO_CONTRADICTED_` | 4.0 |
| **Divisão do lucro pela mutação do patrimônio.** Onde a DRE divide o lucro entre controladores e minoritários de outro jeito que a mutação do patrimônio do mesmo documento, vale a mutação, se ela soma o lucro total e o lucro individual confirma. O trimestre isolado segue o lucro individual quando a divisão se prova. Onde o documento desmente a divisão sem provar a certa, ela fica vazia, com causa: 34 janelas. São 354 documentos. O lucro total não muda ([detalhe](../../../versionado/audits/divisao_do_lucro_20261225/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `OWNERS_FROM_EQUITY_STATEMENT_` e `OWNERS_SPLIT_CONTRADICTED_` | 4.0 |
| **Divisão do lucro pelo lucro individual, com confirmação exata.** Onde a mutação do patrimônio não resolve, a parte dos controladores é o lucro individual quando o resto do lucro é igual a outro número do documento, ou quando não há minoritários. Vale para todas as versões dos documentos: 261 documentos. O trimestre com a DRE inteira em branco, que o acumulado desmente, conta como não informado e sai da diferença dos acumulados. Quando só outro documento da companhia traz a divisão certa da mesma janela, com o mesmo total e o mesmo individual, vale a dele, desde a data da prova: mais 192 documentos, quase dois terços deles com a divisão em branco ([detalhe](../../../versionado/audits/divisao_do_lucro_complemento_20261225/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `OWNERS_CONFIRMED_BY_DOCUMENT_`, `OWNERS_PROVEN_BY_OTHER_DOCUMENT_` e `BLANK_QUARTER_` | 4.0 |
| **Conta que o próprio documento desmente.** Quando a demonstração do resultado traz um lucro e ao menos dois outros quadros do mesmo documento trazem outro, vale o dos outros quadros. A receita publicada já sem o custo volta ao valor cheio, e o caixa das operações que omite uma parcela passa a somá-la: 129 documentos ([detalhe](../../../versionado/audits/erros_de_conta_20261224/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `STATEMENT_PROOF_` | 4.0 |
| **Coluna com os números de outro período.** Quando uma coluna da demonstração do resultado repete outro trimestre ou o acumulado de outro período, ela recebe os números certos da mesma companhia, e fica vazia onde nenhum documento os prova: 97 colunas em 63 documentos ([detalhe](../../../versionado/audits/colunas_de_outro_periodo_20261224/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `WRONG_PERIOD_` | 4.0 |
| **Lucro sem a parte dos minoritários.** Quando a companhia lança a parte dos minoritários nas operações descontinuadas, o lucro total volta a somar as duas partes: 111 documentos de quinze companhias ([detalhe](../../../versionado/audits/minoritarios_na_descontinuada_20261224/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `NCI_IN_DISCONTINUED_` | 4.0 |
| **Parte dos controladores que repete o lucro total.** Quando a linha dos controladores traz o lucro total e o valor adicionado separa a parte dos minoritários, a divisão recebe os números do valor adicionado se o lucro da demonstração individual os confirma, e fica vazia se ele não confirma nenhum dos dois: 25 documentos de dez companhias ([detalhe](../../../versionado/audits/controladores_com_o_total_20261224/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `OWNERS_REPEAT_TOTAL_` | 4.0 |
| **Trimestre isolado que não é a diferença entre os acumulados.** Vale o acumulado certo menos o do trimestre anterior, se outra demonstração, a soma dos sócios ou o tamanho do erro o confirma: 94 trimestres, em 92 documentos. Em outros sete, sem segunda prova do total, o lucro fica vazio ([detalhe](../../../versionado/audits/trimestre_isolado_20261225/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `ISOLATED_QUARTER_` | 4.0 |
| **Lucro total que é o da individual.** Quando o total consolidado repete o lucro da individual, há minoritários e o fluxo de caixa leva a outro número, o total e o resultado antes do imposto ficam vazios, e os controladores recebem o lucro da individual. Se o valor adicionado e a mutação do patrimônio também trazem o número do fluxo, o total recebe esse número: 18 janelas em 7 documentos, todos da BHG ([detalhe](../../../versionado/audits/total_da_individual_20261225/LEIA_ME.md)) | [regras_curadas.json](../../../versionado/live/regras_curadas.json), `TOTAL_IS_OWNERS_SHARE_` | 4.0 |
| **Versão substituída.** Um trimestre de versão que já tinha sido trocada não entra na soma se a nova muda o número. A célula é refeita com a versão que valia ([detalhe](../pendencias/dre_acumulado_e_trimestres.md)) | [versao_substituida.json](../../../versionado/live/versao_substituida.json) | 3.0 |
| **Acumulado e soma discordam.** Vale o acumulado, com marca. Na visão reapresentada, o ITR seguinte decide ([detalhe](../pendencias/auditoria_e_lucro_20261208.md)) | [conflito_rotas.json](../../../versionado/live/conflito_rotas.json) e [conflito_rotas_desempate.json](../../../versionado/live/conflito_rotas_desempate.json) | 3.0; o desempate, 4.0 |
| **Companhia-veículo.** Numa reorganização, o ativo de um ano antes pode ser o de uma casca. Se era menor que 1/20 do atual, sem sucessão documentada, as razões sobre o ativo médio ficam vazias ([detalhe](../pendencias/contas_e_versoes.md)) | [veiculo.json](../../../versionado/live/veiculo.json) | 3.0; balanço mais antigo da janela e zero só confirmado, 4.0 |
| **Versão 1 do RAD.** Até a reapresentação, vale o número da versão 1, que os dados abertos não guardam ([detalhe](../pendencias/contas_e_versoes.md)) | [versao1.json](../../../versionado/live/versao1.json), no preparo com `--versao1` | 4.0 |
| **Comparativo zerado.** A coluna inteira zerada que o documento do próprio período desmente sai, e vale o próprio período ([detalhe](../pendencias/contas_e_versoes.md)) | [zero_comparativo.json](../../../versionado/live/zero_comparativo.json) | 4.0 |
| **Comparativo copiado de outra data.** Sai, e vale o balanço da própria data; sem ele, vazio ([detalhe](../pendencias/contas_e_versoes.md)) | [comparativo_copiado.json](../../../versionado/live/comparativo_copiado.json) | 4.0 |
| **Data da prova de escala.** A correção de escala vale desde a entrega do primeiro documento que a prova. Muda a visão da época da IGB (006815) em 2011 ([detalhe](../pendencias/v17_errata_e_antigos.md)) | [datas_de_prova.json](../../../versionado/live/datas_de_prova.json) | 4.0 |
| **Linha que muda de código.** A mesma linha em dois códigos conta uma vez, pelo documento mais recente ([detalhe](../pendencias/v17_errata_e_antigos.md)) | `latest_document_lines` | 4.0 |

As chaves sem link estão no [dicionário do motor da rodada6](../../../versionado/live/dicionario_rodada6.json).

## Caixa, dívida, capex e EBITDA

| Regra | Onde está ligada | Desde |
| --- | --- | --- |
| **Dívida sem arrendamento** em `debt_assets_pct`, para todas as companhias e anos ([detalhe](../pendencias/estresse_retornos_cadastro.md)) | `debt_without_leases`, passo das decisões da cadeia | 4.0 |
| **Conta-mãe da dívida zerada.** Vale a soma das contas de baixo, se o passivo só fecha com elas ([medição](../../../versionado/audits/caixa_divida_20261223/LEIA_ME.md)) | `debt_from_children` | 4.0 |
| **Empréstimo lançado em "Outras obrigações"** soma à dívida, sem partes relacionadas ([medição](../../../versionado/audits/divida_outras_obrigacoes_20261223/LEIA_ME.md)) | `debt_in_other_obligations` | 4.0 |
| **Recebível vendido e banco do próprio grupo** somam à dívida só com a nota lida: o primeiro se a companhia ainda responde pelo pagamento, o segundo se paga juros ([leituras](../../../versionado/audits/divida_pela_nota_20261224/LEIA_ME.md)) | `debt_by_note` | 4.0 |
| **Risco sacado** fica fora da dívida, em `supplier_finance_short` e `supplier_finance_long`, só no painel ([medição](../../../versionado/audits/risco_sacado_20261223/LEIA_ME.md)) | `supplier_finance` | 4.0 |
| **Caixa pela DFC** só onde a nota chama a aplicação de equivalente de caixa: 45 companhias ([notas](../../../versionado/audits/caixa_divida_20261223/LEIA_ME.md)) | `cash_from_cash_flow` | 4.0 |
| **Obra de concessão** em ativo de contrato conta como capex, com marca. Só o painel tem capex ([detalhe](../pendencias/contas_e_versoes.md)) | [capex_obra_concessao.json](../../../versionado/live/capex_obra_concessao.json) | 4.0 |
| **EBITDA divulgado.** Decide entre a D&A da DVA e a da DFC quando divergem, e entra quando o cálculo fica vazio. A ordem é calculado, divulgado, estimado. Só o painel tem EBITDA ([detalhe](../pendencias/ebitda_divulgado.md)) | `disclosed_ebitda_judge` e `disclosed_ebitda_last_resort` | 4.0 |

## Valor de mercado

Quantidade de ações vezes preço, por classe. A quantidade vem da FF3 2.25 e passa pelos registros da [capitalização da base inteira](../../../versionado/live/capitalizacao/LEIA_ME.md).

| Regra | Onde está ligada | Desde |
| --- | --- | --- |
| **Base inteira refeita**, sem congelar meses ([detalhe](../pendencias/capitalizacao_no_pacote.md)) | `capitalizacao_nova`, passo da cadeia | 4.0 |
| **FF3 2.25.** Quantidade impossível, documento desmentido, tesouraria pela posição mais recente e conferida, um evento uma vez só, entre outras: 50 regras exigidas pelo roteiro, todas ligadas ([FF3.md](../../operacao/FF3.md)) | [v2_25_pacote.json](../../../config/ff3/v2_25_pacote.json) | 4.0 |
| **Aumento de capital** conta desde a homologação entregue à CVM, e desde a entrega das ações novas quando o preço do mês é anterior a ela ([detalhe](../pendencias/quantidade_de_acoes.md)) | FF3 2.25 e registro do erro provado | 4.0 |
| **Classe quase sem negócio.** Com negócio em menos de 9 dos 11 meses anteriores, vale pelo preço da classe mais líquida ou da unit, também quando a mais líquida entra na linha por regra de estrutura (Schulz, 24/12/2026). Alta acima de 20% ou queda acima de 50% espera documento ([detalhe](../pendencias/liquidez_da_classe.md)) | [liquidez_classe.json](../../../versionado/live/capitalizacao/liquidez_classe.json) | 4.0 |
| **Giro mínimo.** Abaixo de 0,001% em doze meses, a linha fica sem valor ([detalhe](../pendencias/quantidade_de_acoes.md)) | A mesma pasta | 4.0 |
| **Prova posterior.** A correção fica no mês, mesmo com documento entregue depois, e a linha leva `capitalizacao_prova_posterior`. Vale para o registro do erro provado e para as correções da própria FF3 (pesquisador, 24/12/2026, "Marcar todas, numa coluna só") ([detalhe](../pendencias/auditoria_e_lucro_20261208.md)) | [erro_provado.csv](../../../versionado/live/capitalizacao/erro_provado.csv) | 4.0 |

## Retornos, momento e betas

| Regra | Onde está ligada | Desde |
| --- | --- | --- |
| **B3 sempre que a série está completa.** O Yahoo só fica onde a B3 não fecha a conta ([medição](../../../versionado/audits/yahoo_b3_completa_20261224/LEIA_ME.md)) | `retornos_novos`, passo da cadeia | 4.0 |
| **Dia ex:** (preço + provento) / preço anterior, também nas janelas que já eram da B3 ([medição](../../../versionado/audits/b10_formula_dia_ex_20261223/LEIA_ME.md)) | Séries da B3 e `retornos_novos` | 4.0 |
| **Saída da bolsa** entra com o que o acionista recebeu: dinheiro, ações ou os dois. Sem valor documentado, o último negócio, marcado. Sem documento, vazia ([registro](../../../versionado/live/deslistagem/LEIA_ME.md)) | `retornos_novos.registro` | 4.0 |
| **Direito de subscrição e ação de outra companhia** somam ao retorno pelo que valiam na bolsa ([tabela](../../../versionado/live/direitos_subscricao/LEIA_ME.md)) | `retornos_novos.direitos` | 4.0 |
| **Proventos iguais e repetidos** na B3 somam só com confirmação ([medição](../../../versionado/audits/parcelas_b3_20261223/LEIA_ME.md)) | `retornos_novos.parcelas` | 4.0 |
| **Momento e betas pela B3** em todo mês completo ([medição](../../../versionado/audits/sinais_b3_20261224/LEIA_ME.md)) | `sinais_b3`, passo da cadeia | 4.0 |

## Cadastro

| Regra | Onde está ligada | Desde |
| --- | --- | --- |
| **Situação e nome na data.** `situacao_emissor_fca_na_data`, `situacao_registro_fca_na_data` e `nome_fca_na_data` vêm do último FCA recebido até a formação. Só marcam ([detalhe](../pendencias/estresse_retornos_cadastro.md)) | `fca_situation`, passo das decisões da cadeia | 4.0 |

O passo a passo da cadeia e as chaves dela estão na seção F4 de [FASE_F_RODADA_INTEIRA.md](../FASE_F_RODADA_INTEIRA.md) e em [rodada6.json](../../../config/fase_f/rodada6.json).
