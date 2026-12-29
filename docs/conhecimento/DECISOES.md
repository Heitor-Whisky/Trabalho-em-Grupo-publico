# Decisões metodológicas

As decisões que valem na v17, por tema, com o motivo. "Pesquisador" indica decisão sua; "implementação" indica escolha técnica confirmada depois. A cronologia está nos LEIA_ME das entregas e em [PENDENCIAS](../pesquisa/PENDENCIAS_PROXIMA_VERSAO.md).

## Universo

| Decisão | Motivo | Origem |
|---|---|---|
| Só não financeiras | Bancos e seguradoras têm outro plano de contas e outro sentido de alavancagem | v10, reafirmada no plano do instrumento |
| Lucro é obrigatório; companhia em recuperação judicial entra; histórico muito curto sai | Critérios mantidos na revisão da v11; o mínimo de 20 observações é só cenário | Pesquisador, v11 |
| Sem exigência de anos mínimos de ITR e DFP | Exigir 5 anos no período inteiro olhava para o futuro; entraram 75 companhias | v12 |
| Maturação fora da base principal, como cenário | Avaliação de lacunas: cortava observações válidas | v14 |
| Setor pela predominância acima de 50% em "Sem Setor Principal" | Mesma regra para todas, com o precedente da Fictor | v12.3 |
| Setor pelo formulário cadastral da CVM, não pela B3 | Fonte datável por FCA (`macrossetor_fca_na_data`) | [UNIVERSO](../pesquisa/UNIVERSO.md) |

## Informação no tempo

| Decisão | Motivo | Origem |
|---|---|---|
| Primeiro divulgado como principal, reapresentado como variante rotulada | O teste de previsão precisa do que se sabia. A última versão disponível também seria point-in-time: é escolha, não correção | Pesquisador, v10 e v15.5 |
| Uma observação por companhia e referência, a primeira versão sobrevivente arquivada | Quando o período seguinte atrasa, a referência repete na formação seguinte com a mesma versão, mesmo que haja revisão no meio | v15.4 |
| Versões superadas até a primeira formação saem; revisões depois dela ficam | Revisão anterior à primeira formação já era conhecida | v15.1 |
| Regressora conhecida quando todo componente está disponível até o sinal (`available_by_signal`) | Aproveita valores adiados sem olhar o futuro | v11 |
| O painel mostra o número entregue depois do demonstrativo na linha, com a data ao lado | Nada se perde, e a leitura com data e a base só o usam a partir dela | Pesquisador, 24/12/2026 |
| A correção de escala vale desde o primeiro documento que a prova | A prova já era pública; muda só a DFP 2010 da IGB, na base 4.0 | Pesquisador, 24/12/2026 |
| Despesa digitada com sinal trocado: corrige só o resultado, com o lucro que abre o fluxo de caixa do mesmo documento, desde a entrega. Onde o fluxo de caixa não serve, a prova é a soma da parte dos controladores com a dos não controladores, confirmada por outro número da companhia. Sem prova, a versão sai | O lucro sai errado pelo dobro da despesa, e o fluxo de caixa já trazia o certo na mesma data ([prova](../../versionado/audits/sinal_trocado_20261224/LEIA_ME.md)) | Pesquisador, 24/12/2026 |
| Lucro inteiro lançado na linha dos minoritários: passa aos controladores quando o balanço não tem minoritários e o lucro individual é igual ao total | O documento prova que não há outro sócio com direito a ele ([prova](../../versionado/audits/lucro_dos_controladores_20261224/LEIA_ME.md)) | Pesquisador, 24/12/2026 |
| Divisão do lucro entre controladores e minoritários: onde a DRE discorda da mutação do patrimônio do mesmo documento, vale a mutação, se ela soma o lucro total e o lucro individual confirma | Três números do documento concordam contra a linha da DRE ([prova](../../versionado/audits/divisao_do_lucro_20261225/LEIA_ME.md)) | Pesquisador, 25/12/2026 |
| Sem a mutação do patrimônio, os controladores recebem o lucro individual quando o resto do lucro é igual a outro número do documento: a outra linha da DRE, os minoritários da mutação ou a variação deles no balanço | A confirmação é exata, e sem ela fica o publicado ([prova](../../versionado/audits/divisao_do_lucro_complemento_20261225/LEIA_ME.md)) | Pesquisador, 25/12/2026 |
| A divisão provada vale também na mesma janela de outro documento da companhia, com os mesmos números publicados, desde a entrega do mais recente dos dois | Junta "Usar, com a confirmação exata" e "Corrigir, com a data da prova"; em 36 de 70 janelas a correção só vale desde a prova, depois da entrega | Pesquisador, 21 e 25/12/2026; leitura da revisão independente |
| Quando só outro documento da companhia traz a divisão certa, com o mesmo total e o mesmo lucro individual na mesma janela, vale a dele, desde a primeira prova. Vale também quando o documento deixou as duas partes em branco. Não vale onde a mutação do próprio documento confirma a parte publicada | A demonstração individual e o outro documento concordam contra a linha da DRE; junta os mesmos dois cartões ([prova](../../versionado/audits/divisao_do_lucro_complemento_20261225/LEIA_ME.md)) | Pesquisador, 21 e 25/12/2026; leitura da revisão independente |
| Trimestre isolado com a DRE inteira em zero, que o acumulado do documento desmente: a janela conta como não informada, e o motor a tira dos acumulados. Se o acumulado está provado como de outro período, a linha fica vazia | O zero é campo em branco e entrava nos doze meses ([prova](../../versionado/audits/divisao_do_lucro_complemento_20261225/LEIA_ME.md)) | Regra "valor sem documento não entra"; revisão independente, 25/12/2026 |
| Conta que o próprio documento desmente: vale o que ele prova. No lucro, o valor que ao menos dois outros quadros do documento repetem; na receita, o valor antes do custo que está dentro dela; no caixa das operações, a soma das parcelas que fecha a variação do caixa. A conta entre o EBIT e o lucro que o documento não prova fica vazia; o EBIT sem confirmação fica como publicado (43 janelas) | O lucro, a receita ou o caixa estão digitados errados num quadro só, e os outros quadros do mesmo documento já traziam o certo ([prova](../../versionado/audits/erros_de_conta_20261224/LEIA_ME.md)) | Pesquisador, 24/12/2026 e 25/12/2026 (EBIT) |
| Coluna da demonstração do resultado com os números de outro período: a coluna inteira recebe os números certos da mesma companhia, de outra coluna ou da soma dos trimestres; onde nada prova, fica vazia, com causa | A coluna fecha sozinha, e os controles contábeis não acusam ([prova](../../versionado/audits/colunas_de_outro_periodo_20261224/LEIA_ME.md)) | Pesquisador, 25/12/2026 |
| Lucro publicado sem a parte dos minoritários, que foi lançada nas operações descontinuadas: o total volta a somar as duas partes quando o próprio documento prova de quem é a parcela e outro quadro confirma o lucro; sem a confirmação, fica vazio | O total publicado é só a parte dos controladores, e a soma do quadro fecha ([prova](../../versionado/audits/minoritarios_na_descontinuada_20261224/LEIA_ME.md)) | Aplicação de "Corrigir lucro, receita e caixa" (pesquisador, 24/12/2026) |
| Parte dos controladores que repete o lucro total, com minoritários no valor adicionado: a divisão segue o valor adicionado quando a individual o confirma; se a individual não confirma nenhum dos dois, fica vazia | Dois quadros do documento concordam contra um, e o lucro da individual é a parte dos controladores ([prova](../../versionado/audits/controladores_com_o_total_20261224/LEIA_ME.md)) | Aplicação de "Corrigir lucro, receita e caixa" (pesquisador, 24/12/2026) |
| Trimestre isolado que não é a diferença entre os acumulados: vale o acumulado certo menos o anterior, com uma segunda prova; a conta que a diferença não prova fica vazia | O lucro acumulado é o que os outros quadros do documento repetem, e o trimestre é, por definição, a diferença ([prova](../../versionado/audits/trimestre_isolado_20261225/LEIA_ME.md)) | Aplicação de "Corrigir lucro, receita e caixa" (pesquisador, 24/12/2026) e de "Usar o número certo da companhia" (25/12/2026) |
| Lucro total que repete o da individual, com minoritários: o total desmentido pelo fluxo de caixa fica vazio, e os controladores recebem o lucro da individual | O lucro da individual é a parte dos controladores, então ele não pode ser também o total ([prova](../../versionado/audits/total_da_individual_20261225/LEIA_ME.md)) | Aplicação de "Corrigir lucro, receita e caixa" (pesquisador, 24/12/2026) e da regra de que valor sem documento fica vazio |
| Depreciação zerada no valor adicionado, com valor no total das retenções: a conta recebe o valor quando o fluxo de caixa ou outra demonstração da companhia o confirma; sem prova, fica vazia se o quadro desmente o zero, e como publicada se nada o desmente | O total é a soma das contas de baixo, e o zero vira depreciação errada nos doze meses ([prova](../../versionado/audits/depreciacao_zerada_20261225/LEIA_ME.md)) | "Corrigir com prova, esvaziar sem prova" (pesquisador, 25/12/2026) |
| Parte dos minoritários lançada como despesa dentro do resultado operacional: sai do EBIT e do lucro quando a conta tem o nome deles e outro quadro confirma. Se os quadros se contradizem, o lucro total fica vazio e o EBIT, como publicado. A janela vizinha de uma corrigida segue a mesma regra, com prova própria, de outro documento ou da conta entre acumulados. Desde a base 4.0 | A parte de outro sócio não é despesa da operação, e o total publicado é só a parte dos controladores ([prova](../../versionado/audits/minoritarios_no_operacional_20261225/LEIA_ME.md)) | "Tirar, com prova" (pesquisador, 25/12/2026) |
| Lucro total que não é a soma das partes dos sócios: vale o lucro da individual mais a parte dos minoritários, quando dois quadros trazem esse total. Desde a base 4.0 | O lucro da individual é a parte dos controladores ([prova](../../versionado/audits/total_contra_socios_20261225/LEIA_ME.md)) | Aplicação de "Corrigir lucro, receita e caixa" (pesquisador, 24/12/2026) |
| Depreciação positiva no valor adicionado: troca de sinal com prova, e fica vazia sem ela. Zerada junto com o total das retenções: recebe o valor que outra linha do valor adicionado e o fluxo de caixa trazem, também quando ele está dentro de um custo maior e só a depreciação muda entre duas janelas do ano; se o quadro inteiro está em branco, fica vazia; só com o fluxo de caixa, fica como publicada. Desde a base 4.0 | No quadro ela é redução, e o erro vai aos doze meses ([prova](../../versionado/audits/depreciacao_sinal_e_omitida_20261225/LEIA_ME.md)) | Aplicação de "Corrigir com prova, esvaziar sem prova" (pesquisador, 25/12/2026) |
| Rota única da DRE: a conta sem valor no cálculo comum fica com o do outro cálculo quando os dois dão o mesmo número (folga de R$ 4 mil ou 0,1%). A receita que uma pessoa leu nos documentos vale sobre o conflito entre os cálculos | Se os dois batem, não há mistura de versões ([prova](../../versionado/audits/rota_dre_acordo_20261225/LEIA_ME.md)) | "Preencher quando os dois batem" (pesquisador, 25/12/2026) |
| Lucro da individual que o valor adicionado e a mutação desmentem: vale o deles, se o consolidado ou o fluxo de caixa confirma e o consolidado não repete o publicado. Desde a base 4.0 | O lucro da individual é a parte dos controladores e serve de prova da divisão ([prova](../../versionado/audits/lucro_da_individual_20261225/LEIA_ME.md)) | Aplicação de "Corrigir lucro, receita e caixa" (pesquisador, 24/12/2026) |
| Corte estrito na saída da janela | 773 de 773 células iguais ao contrafactual do auditor | v15.1 |
| Idade máxima do demonstrativo: 200 dias | Demonstrativo mais velho não é sinal da data | B9, mantida na v15 |
| Base congelada na v17, salvo erro novo comprovado | Fim da construção sem fim | Pesquisador, v17 |

## Lacunas e valores

| Decisão | Motivo | Origem |
|---|---|---|
| Lacuna entre dois valores se recupera por rota contábil, nunca por interpolação; o que sobra tem causa por célula | Valor sem documento não é dado | Pesquisador, v10 |
| Critério de fechamento: validação sem fonte primária vira limitação documentada, com janela suspensa ou NA | Evita curadoria sem evidência | Pesquisador, v11 |
| Recuperação contábil por um critério só, caso a caso, lendo o documento | Consistência entre empresas | Pesquisador, v17 |
| Comparativo zerado: bloco mecânico fica, com NA onde não há prova; equivalência individual por PDF recupera valor | Os valores antigos estavam errados (Sabesp) | Pesquisador, v16 e v16.1 |
| TIM DFP 2022 e Sendas DFP 2019 ficam NA | Sem prova de equivalência | v16.2 |
| Soma aceita com rotas divergentes é mantida, com marca e cenário; a rota do documento corrente (B5) foi encerrada | Mantém 1.503 células com rastreio | Pesquisador, v17 |
| FCO em três níveis | Corrige dupla contagem sem apagar o resto | Pesquisador, v17 |
| KLBN4 2013-09, ENEV3 2014-03 e PRIO3 2014-09 suspensas | Evidência de janela de direitos | Pesquisador, v17 |
| GPA 2020-12-31 mantém +42,52%, com cenário a +39,27% | Sem efeito visível: H7 vai de 1,8467 para 1,8461 | Pesquisador, v17 |

## Variáveis

| Decisão | Motivo | Origem |
|---|---|---|
| EBITDA aceita D&A da DVA quando bate com o DFC | DFC = DVA em 98,6% das células já aprovadas; marca por célula | Pesquisador, v10d |
| EBITDA divulgado como "consolidado" vale em companhia que só publica o individual, se menos o EBIT for igual, a 1%, à D&A do individual | O rótulo é da companhia; a conta prova que o número é o do único balanço dela. Vale na próxima rodada ([prova](../../versionado/audits/ebitda_rotulo_individual_20261228/LEIA_ME.md)) | Pesquisador, 28/12/2026 |
| Capex principal é imobilizado mais intangível; intangível zero, com hipótese rotulada, quando o grupo 6.02 não tem linha | Capex estendido (propriedade para investimento, ativo biológico, concessão) fica em coluna separada | Pesquisador, v10d |
| Arrendamento separado, com dívida líquida sem arrendamento | Comparabilidade antes e depois do IFRS 16 | Pesquisador, v10d |
| `assets_average` mantido | B10 da v15 | v15 |
| B/M com PL dos controladores (`2.03 − 2.03.09`); PL total como robustez | O valor de mercado só cobre a controladora | Pesquisador, v17 |
| B/M nulo com PL não positivo | Convenção Fama-French | Pesquisador, v12.3 |
| ln(B/M) e um só tamanho (`ln_me`) no mercado; a anterior como robustez | Assimetria e VIF perto de 10. Decidido **depois de ver resultados**, e isso consta do texto | Pesquisador, v17 |
| Razão de direitos econômicos em ON não negociada | Escolha de método com cenário | Pesquisador, v12.3 |
| Momento 12-1 encadeado em quebras documentadas; beta usa sucessão documentada e classe irmã | Mantém a série sem inventar preço | Pesquisador, v15 |
| Sucessões em sinais e liquidez | 5 pares com prova | Pesquisador, v17 |

## Mercado

| Decisão | Motivo | Origem |
|---|---|---|
| Preço abaixo de 1 fica na amostra, com cenário | Sem corte por preço | Pesquisador, v12.3 |
| Liquidez em dois níveis: regra da v13 e, se nenhuma classe passar, presença 0,90 em 6 meses | Confirmada na v17 depois de nascer como escolha de implementação | v14 e v17 |
| Regra de classe ON > PN > Unit, depois de volume primeiro | Definida nas versões didáticas v6 e v7 | Didática |
| Endpoint rola até 3 pregões; presença por negócios da B3 | Evita perda por ausência de barra | Pesquisador, v15 |
| Retorno de oferta com saída em dinheiro é regra geral | Depois de levantamento | v11 |

## Estimação

| Decisão | Motivo | Origem |
|---|---|---|
| Período principal desde 2012 | A winsorização por data não apara com n de 4 ou 2 (Pró Metalurgia 2011-06: PL/ativo de −12.423%) | Pesquisador, v15.5 |
| t agrupado por companhia e data, com p pela t de Student | O t só por companhia exagerava: na v15.3, 861 coeficientes significativos a 5% caíam para 634 | Pesquisador, v15.5 |
| Winsorização 1/99 por data como principal, 2,5/97,5 como robustez; limites das linhas elegíveis da formação | Regra fixa antes da estimação | Pesquisador, v12.3 e v17 |
| Família de 8 testes com Holm e BH, e regra de leitura de três condições | Sem ela, 14 significativos caíam para 9 ou 4 | Pesquisador, v17 |
| `ln_me` e `ln_assets` nos efeitos fixos não são lidos | São mecânicos: placebo sem previsibilidade dá −5,97 | v17 |
| Treino fora da amostra por `formation_known_date` | O alvo winsorizado só entra depois de conhecidos os limites | v17 |

## Instrumento (31/10/2026)

| Decisão | Motivo |
|---|---|
| Sem entrega do trabalho; a v17 é a âncora, e o novo fica em `versionado/live/` | [PLANO_INSTRUMENTO](../pesquisa/PLANO_INSTRUMENTO.md) |
| `as_of` é lista de permitidos por classe de coluna | A lista de proibidos deixava passar o que não previa |
| Símbolo datado por pregão; aberto nos últimos 90 dias dos dados | Fim do arquivo não prova saída |
| Sob `as_of`, `gap` não separa quem nunca entrega de quem ainda vai entregar | Seria viés de sobrevivência |
| Estudo não altera a estimação nem a base: copia e declara | Código congelado no fecho de imports; a declaração é travada por sha256 |
| Provento que a B3 repete em registros idênticos soma só com confirmação do Yahoo ou de documento; sem ela, conta uma vez e vai à lista de leitura | [parcelas_b3_20261223](../../versionado/audits/parcelas_b3_20261223/LEIA_ME.md); pesquisador, 23/12/2026 |
| Retorno da janela pela série da B3 sempre que ela está completa; o Yahoo só onde a B3 não fecha a conta | [yahoo_b3_completa_20261224](../../versionado/audits/yahoo_b3_completa_20261224/LEIA_ME.md); pesquisador, 24/12/2026 |
| Momento e betas com a série da B3 em todo mês em que ela está completa; o Yahoo só no resto, e o documento onde a série o contradiz | [sinais_b3_20261224](../../versionado/audits/sinais_b3_20261224/LEIA_ME.md); pesquisador, 24/12/2026 |
| Documento antigo cujos controles refeitos só diferem da v17 num aviso que o motor não lê é refeito, e o recibo lista o caso; qualquer outra diferença para o preparo | [prova_b1_nuvem_20261223](../../versionado/audits/prova_b1_nuvem_20261223/LEIA_ME.md); pesquisador, 23/12/2026 |
| Correção provada fica no mês, mesmo com documento entregue depois; a base marca a linha em `capitalizacao_prova_posterior`. A marca cobre também as correções que a própria FF3 faz com documento posterior ao mês (24/12/2026, "Marcar todas, numa coluna só"); o FRE que um documento posterior só confirma não marca; o FRE mantido por informação posterior marca sempre | A quantidade é um fato do mês, mas quem investia então não a conhecia; [auditoria e lucro](../pesquisa/pendencias/auditoria_e_lucro_20261208.md); pesquisador, 13/12/2026 |
| Aumento de capital conta desde a homologação entregue, e desde a entrega das ações novas quando o preço do mês é anterior a ela | Preço e quantidade na mesma base; [quantidade](../pesquisa/pendencias/quantidade_de_acoes.md); pesquisador, 08 e 13/12/2026 |
| A classe quase sem negócio vale pelo preço da mais líquida também quando esta entra na linha por regra de estrutura (Schulz, 014664) | A ON valia pelo último negócio isolado, até 11 vezes o preço da PN; [liquidez da classe](../pesquisa/pendencias/liquidez_da_classe.md); pesquisador, 24/12/2026, "Aplicar, pelo preço da líquida" | 4.0 |
| Demais regras de dezembro de 2026 (DRE, companhia-veículo, versão 1, comparativo zerado, dívida, liquidez da classe, tesouraria) | Resumo em [REGRAS da Base 4.0](../pesquisa/base_4_0/REGRAS.md); o detalhe por tema em [pendencias](../pesquisa/PENDENCIAS_PROXIMA_VERSAO.md#temas) |
| Financeiras fora; atualização sob demanda; acesso por Python, interface, Excel e sessões do Claude | Pesquisador |

## O que foi tentado e não ficou

- **Rodada 1 da v14.1:** admitia reapresentações de referências anteriores; descartada.
- **Item 1.2 da v12.3 (k próprio em `.B3`):** sem efeito, porque todas as 45 janelas cruzam quebra da série.
- **Zero por ausência na conta 7.01.03:** recuperava cerca de zero.
- **Rótulos `concordante`:** 119 herdados não foram refeitos; nenhum valor depende deles.
- **Chave que recupera os betas da TIET 2017:** muda 225 betas em 20 companhias e fica desligada.
