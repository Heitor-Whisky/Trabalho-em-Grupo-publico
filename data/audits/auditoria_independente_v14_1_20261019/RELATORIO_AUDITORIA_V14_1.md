# Auditoria independente da v14.1

**Data:** 19/10/2026. **Conclusão:** a v14.1 atende aos refinamentos solicitados após a auditoria da v14. Não identifiquei erro estrutural impeditivo nas duas entregas verificadas. A recomendação é encerrar esta rodada de construção e passar à análise e redação, após explicitar qual amostra será a principal.

## 1. Amostras verificadas

| Item | v14.1 ampla | Cenário conjunto dos critérios anteriores |
|---|---:|---:|
| Observações | **11.124** | **9.399** |
| Companhias | **346** | **320** |
| Completas para o ampliado | **10.891** | **9.229** |
| Completas para mercado | **9.002** | **8.149** |
| Primeira formação | 30/06/2011 | 31/03/2013 |
| Última formação | 30/06/2026 | 30/06/2026 |
| Última saída de retorno | 30/09/2026 | 30/09/2026 |
| Linhas com menos de um ano de histórico de listagem | 141 | 0 |
| Linhas selecionadas por liquidez flexível | 412 | 0 |
| Companhias com menos de oito observações finais | 32 | 31 |

O cenário conjunto exige quatro formações elegíveis anteriores, liquidez da v13 e exclusão da hipótese de ativo anterior individual. Confirmei a recontagem do histórico na população desse cenário, a correspondência integral com as 9.399 chaves da auditoria anterior e a ausência de violações desses critérios. Ele possui os próprios limites de winsorização, recalculados corretamente.

A regra de quatro formações anteriores é conhecida na data de seleção. Ela não garante oito ou vinte observações finais por companhia: o painel continua desbalanceado. Isso deve ser explicado no trabalho, sem confundir histórico disponível na formação com quantidade final de linhas.

## 2. Atendimento ao último pedido

| Pedido | Resultado da conferência | Situação |
|---|---|---|
| Identificar capitalização aproximada por units | As marcas coincidem exatamente com as 52 chaves identificadas na auditoria, incluindo as oito da Alupar. Há 41 linhas completas para mercado | **Atendido** |
| Sensibilidade das units | Cenários sem as 52 linhas e sem as oito da Alupar, com 11.072 e 11.116 observações respectivamente; estimações entregues | **Atendido** |
| Comparação conjunta com os critérios anteriores | Entrega própria com 9.399 linhas/320 companhias, histórico recontado e processamento próprio | **Atendido** |
| FCO da Sinqia em março/2022 | Recuperado do DFP recebido em 18/03/2022, anterior à formação de 31/03/2022, sem retroagir a disponibilidade | **Atendido** |
| Explicar histórico e liquidez | Documentação distingue as três medidas de histórico e corrige a condição para 90% de presença **e** 182 dias | **Atendido** |
| Cobertura inicial de 2011 | Identificadas as cinco linhas e entregue cenário com sua exclusão | **Atendido** |
| Cobertura final dos fatores | O arquivo local continua terminando em 08/09/2026; ausências mantidas e explicadas | **Limitação externa mantida** |

A hipótese de preço das classes pela unit continua existindo. A melhoria foi identificá-la e medir sua influência, sem apresentar a aproximação como preço observado. O campo de rota do B/M ainda pode aparecer como `reported`, mas a nova marca e a documentação esclarecem a natureza do denominador. Não há motivo demonstrado nesta rodada para exigir outra reconstrução de todas essas capitalizações.

## 3. O que efetivamente mudou em relação à v14

**Nenhuma observação ou companhia entrou ou saiu da base ampla.** As únicas colunas novas são `capitalizacao_unit` e `capitalizacao_unit_alupar`.

Nos valores brutos examinados, a única linha alterada é **Sinqia, formação de 31/03/2022**:

- FCO de 2021: **R$ 50.115.000**;
- ativo médio utilizado: **R$ 946.255.000**;
- FCO/ativo médio: **5,296141%**;
- disponibilidade da regressora: **18/03/2022**.

Rastreei o valor à conta 6.01 do DFC consolidado, documento `BR_CVM_022799|DFP|2021-12-31|1|112710`, período de 01/01 a 31/12/2021. O documento originalmente fixado recebeu data de 17/03/2022, mas a regressora recuperada mantém sua disponibilidade própria em 18/03. Essa distinção está correta e precisa ser preservada nas estimações.

A recuperação acrescenta uma observação completa ao ampliado e ao mercado nas duas entregas. Na base ampla, a winsorização do FCO muda em sete células no padrão 1%/99% e quinze no padrão 2,5%/97,5%, exclusivamente em 31/03/2022. São consequências esperadas da inclusão de um novo valor naquela distribuição.

Os retornos, demais fundamentos brutos, capitalizações e sinais de mercado da principal permanecem iguais aos da v14. As diferenças de metadados de origem, admissibilidade e contagem de linhas comuns foram registradas à parte. No painel contábil anterior à seleção, as alterações numéricas se limitam às duas companhias documentadas, Sinqia e Estrela. A recuperação da referência antiga da Estrela não acrescentou linha à amostra principal.

## 4. Validações independentes

| Checagem | Resultado |
|---|---|
| Identificação, lucro obrigatório, fórmulas básicas e datas | Sem divergência impeditiva; sem duplicação de companhia/formação |
| Integridade dos arquivos | 104 hashes conferidos em cada entrega, todos iguais ao manifesto |
| Limites de winsorização 1%/99% | 970 na ampla e 864 no cenário conjunto; todos reproduzidos |
| CSV, Parquet e mapeamento para Gretl | Sem diferenças de conteúdo nos arquivos confrontados |
| Gretl | Executado nas duas entregas; código de saída 0 |
| Planilha de estudo | 11.124 linhas, 90 colunas; 978.912 células de dados comparadas, sem divergência |
| Sinais de mercado | Recálculo independente nas 11.124 linhas; nenhuma divergência |
| Sobreposição dos retornos | Zero sobreposição estrita nas duas bases; contatos entre pontas são registrados separadamente |
| Estimação da ampla em amostra comum | 3.060 cortes temporais, 36 vetores de previsão e 360 métricas conferidos |
| Grade principal do cenário conjunto | 918 cortes temporais, 27 vetores de previsão e 108 métricas conferidos |
| Reprodução das previsões selecionadas | Diferença máxima zero nos 63 vetores reestimados |
| Testes de formação, sinais, preparação e regra documental | **138 testes passaram** |

As verificações temporais usam a disponibilidade individual das regressoras e a data em que cada retorno fica conhecido. Reproduzi as previsões selecionadas com implementação independente das funções de estimação do programa.

A entrega informa uma suíte completa de 1.032 testes. Nesta auditoria, executei os **138 direcionados** e as conferências de dados acima; não reapliquei a suíte completa nem regenerei o painel contábil inteiro. Também não fiz uma nova confirmação externa de todos os eventos societários e documentos históricos.

## 5. Limitações que permanecem

### Histórico e definição da amostra

A ampla preserva as escolhas de flexibilização da v14. O cenário conjunto é mais coerente com a preferência por histórico suficiente **na formação**, sem remover RJ nem exigir que uma companhia sobreviva ou acumule determinado número futuro de observações. Entretanto, ainda há 31 companhias com menos de oito linhas finais nesse cenário. Se o trabalho quiser um mínimo final, deverá tratá-lo como uma escolha adicional, com efeito sobre a seleção da amostra, e não como correção de dados.

A documentação chama a ampla de principal na seção de decisões e, ao final, registra a escolha da principal como pendente. **O ajuste editorial necessário é uniformizar essa decisão** entre o texto, o LEIA_ME e as tabelas de resultados.

### Ausências e cobertura

| Variável preparada | Ampla | Critérios anteriores |
|---|---:|---:|
| FCO/ativo | 26 | 15 |
| Crescimento da receita | 209 | 157 |
| ln valor de mercado | 92 | 41 |
| B/M | 970 | 759 |
| Momentum | 689 | 461 |
| Beta | 685 | 71 |
| Retorno ajustado CAPM | 898 | 279 |

As ausências não têm todas a mesma natureza. Na ampla, 908 faltantes de B/M decorrem de PL não positivo; a empresa permanece nos modelos que não exigem B/M. Os retornos ajustados ausentes se decompõem em 685 casos sem beta e 213 sem cobertura NEFIN. No cenário conjunto são 71 e 208, respectivamente. Nenhuma dessas contagens autoriza preencher ausências com zero.

A cobertura da fonte local termina em 08/09/2026. Confirmei esse limite nos dados e sua consequência nos resultados, sem realizar nova consulta ao site nesta rodada. Isso limita os modelos com retornos ajustados; não impede usar os retornos brutos observados até 30/09/2026.

Continuam as restrições documentadas de eventos societários não conciliados, pontas sem negócio e sucessões sem evidência suficiente. Não surgiu nesta comparação um novo grupo de exclusões indevidas. Também não é possível certificar que o universo histórico de todas as companhias da B3 esteja globalmente maximizado.

## 6. Leitura dos resultados

Na grade principal de 108 especificações por entrega:

- ampla: melhor R² fora da amostra de **0,001323**, cerca de **0,13% de redução do erro quadrático** frente à média histórica; apenas uma especificação positiva;
- cenário conjunto: melhor R² fora da amostra de **−0,000093**; nenhuma especificação positiva.

Os resultados continuam sem ganho preditivo relevante. Os arquivos de estimação também mostram que o ROA perde significância com efeitos fixos de companhia e data nas duas amostras. A significância em outros modelos depende da especificação e da composição da amostra; não deve ser apresentada como evidência de causalidade ou de previsão robusta.

## 7. Recomendação

**Não proponho outra rodada ampla de reconstrução.** As pendências solicitadas foram resolvidas ou adequadamente documentadas.

Para o objetivo discutido neste chat, minha preferência é apresentar **o cenário conjunto de 9.399 observações como principal** e a amostra ampla como robustez. Essa é uma recomendação metodológica, não uma alteração aplicada aos arquivos. A definição final deve ficar explícita no trabalho. Depois disso, congele a versão, mantenha as hipóteses e limitações visíveis e prossiga com as regressões e a redação.

## 8. Evidências

- [Entrega ampla](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/exports/mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md>)
- [Resultados da conferência das alterações](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/resultado_refinamentos.json>)
- [Células numéricas alteradas](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/valores_numericos_alterados.csv>)
- [Conta de origem da Sinqia](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/sinqia_conta_origem.csv>)
- [Units identificadas](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/units_identificadas.csv>)
- [Validação estrutural da ampla](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/resultado_estrutura.json>)
- [Validação estrutural do cenário conjunto](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/criterios_anteriores/resultado_estrutura.json>)
- [Estimação da ampla](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/resultado_estimacao.json>)
- [Estimação do cenário conjunto](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/resultado_estimacao_conjunto.json>)
- [Planilha de estudo](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/resultado_excel_estudo.json>)
- [Testes executados](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_1_20261019/testes.log>)

Os arquivos oficiais foram preservados. Hashes SHA-256 conferidos novamente ao concluir:

- mestrado_didatico_v14_20261019: `75b635adaeb020112ebd7dd34d782f98c74a7bd6dc77d9cc5e2df1aa5638a7c0`.
- mestrado_didatico_v14_1_20261019: `bed2ac55e95faacad4f607ab3abaccda64bff082350d56787ede03cc86196689`.
- mestrado_didatico_v14_1_criterios_anteriores_20261019: `1988fce92da4ffadd1dce3e0b836f2988af588bbd442078a85f99fbbeb24ef18`.
