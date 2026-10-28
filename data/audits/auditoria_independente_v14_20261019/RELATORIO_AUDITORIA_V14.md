# Auditoria independente da base v14

**Data:** 19/10/2026. **Escopo:** amostra, coerência dos dados, datas, recuperações em relação à v12.3/v13, exportações e verificações de estimação. Nenhum insumo ou resultado oficial foi alterado.

## 1. Diagnóstico

**A v14 está operacionalmente apta ao trabalho didático de regressão em painel.** Os testes executados não apontaram erro estrutural impeditivo. Lucro continua obrigatório, financeiras continuam fora pelas classificações registradas, RJ permanece incluída e as ausências não foram substituídas por zero.

O aumento da base combina correções reais com mudanças de critério. Por isso, **11.124 linhas não significam 1.756 erros corrigidos**. A documentação registra decisões do pesquisador de 19/10/2026 para retirar a maturação da principal, flexibilizar a liquidez e aceitar ativo anterior individual. São escolhas explícitas; sua adequação ao objetivo deve ser discutida separadamente da consistência numérica.

O principal refinamento de dados é dar tratamento transparente à capitalização aproximada pelas units. O principal refinamento metodológico é apresentar uma comparação conjunta com os critérios anteriores. Há oportunidades residuais de recuperação, mas elas não justificam reabrir indefinidamente toda a base.

## 2. Amostra conferida

| Conjunto | v12.3 | v13 | v14 | Companhias v14 |
|---|---:|---:|---:|---:|
| Principal / básico | 9.317 | 9.368 | **11.124** | **346** |
| Completo para o ampliado | 9.132 | 9.197 | **10.890** | **341** |
| Completo para o conjunto mercado | 8.005 | 8.121 | **9.001** | **315** |

Todas as 9.368 observações da v13 continuam na principal. Nas chaves comuns, não houve alteração dos valores brutos de retorno, lucro, ativos, ativo médio, ROA, PL/ativo, tamanho contábil, FCO, crescimento da receita e dívida/ativo que confrontei. Algumas transformações e sinais de mercado mudam com a população ou o histórico corrigido.

As formações vão de **30/06/2011 a 30/06/2026**, com retornos futuros de três meses. Há somente **cinco observações em 2011**; em 2012, 599. O período inicial deve aparecer com essa ressalva, e convém verificar os resultados começando em 2012.

### De onde vieram as 1.756 observações adicionais

| Causa registrada e conferida por chave | Linhas | Interpretação |
|---|---:|---|
| Retirada da maturação mínima | 1.267 | Mudança de critério |
| Liquidez flexível | 336 | Mudança de critério |
| Candidatos corrigidos | 68 | Correção de cobertura/listagem |
| Ativo anterior individual | 46 | Hipótese de comparabilidade contábil |
| Histórico da JSL pela B3 | 33 | Recuperação de fonte |
| Liquidez flexível e ativo anterior individual | 6 | Combinação de escolhas |

As categorias acima totalizam 1.756. A distinção é relevante: 101 são atribuídas diretamente às correções de candidatos/JSL; as demais dependem das escolhas de seleção ou escopo registradas na entrega.

## 3. Verificações executadas

| Verificação independente | Resultado |
|---|---|
| Manifesto de insumos e saídas | 104 hashes conferidos; nenhuma divergência |
| Chaves companhia/data e painel | Sem duplicação; inclusão exportada confere com os critérios registrados |
| Lucro e variáveis básicas | Sem ausência impeditiva na principal; identidades numéricas conferem |
| Datas de disponibilidade | Sem uso de regressora com disponibilidade posterior à formação nos conjuntos completos, segundo os metadados auditados |
| Histórico elegível | Contagens recalculadas nas 18.299 observações auditadas; nenhuma divergência |
| Winsorização 1%/99% | 970 limites recalculados; nenhuma divergência; indicadores usam população elegível na formação |
| Sinais de mercado | Momentum, betas, meses de antecessoras e retornos ajustados recalculados nas 11.124 linhas; nenhuma divergência |
| Correções usadas nos sinais | Recálculo utiliza apenas diagnósticos de janelas já encerradas na formação |
| Capitalização, ln valor de mercado e B/M | Fórmulas e fontes selecionadas conferem; hipótese das units examinada separadamente abaixo |
| Intervalos de retorno | Zero sobreposição estrita; 4.812 contatos entre pontas consecutivas |
| CSV e Parquet | Conteúdo equivalente, com normalização de representação de booleanos e ausências |
| Planilha de estudo | 11.124 linhas, 88 colunas e 956.664 células de dados conferidas; nenhuma divergência |
| Gretl | Importação executada com sucesso, saída 0; mapeamento numérico confere |
| Testes existentes direcionados | 105 passaram, abrangendo formação, sinais, preparação, datas comuns e regras v14 |
| Separação temporal da estimação | 3.060 cortes conferidos; nenhuma divergência |
| Reprodução da estimação | 36 vetores de previsão selecionados e 360 métricas recalculadas; nenhuma divergência |
| Colinearidade do ampliado | Matriz de posto completo; VIF máximo 1,91 |

Essas verificações cobrem o processamento e a consistência dos insumos locais. Não representam uma nova confirmação documental de cada preço, evento societário e demonstração de toda a série. A data do evento e a existência atual de uma série revisada não comprovam, por si sós, que aquela versão exata da fonte estava acessível historicamente.

## 4. Correções anteriores efetivamente recuperadas

- **Allpark/Auren:** as 12 células de FCO apontadas anteriormente coincidem com os candidatos contábeis identificados na auditoria anterior.
- **Retornos:** as 36 observações recomendadas naquela investigação estão presentes.
- Considerando exatamente as células ausentes da v12.3, foram recuperadas **16 de FCO**, **1 de crescimento da receita**, **34 de ln valor de mercado**, **34 de B/M**, **45 de momentum** e **36 de beta**.

Essas contagens usam a coorte antiga. Não devem ser comparadas diretamente com o total de ausências da v14, pois as linhas adicionais também trazem novas lacunas. A lista individual permanece no arquivo de pendências reavaliadas.

## 5. Pontos que merecem atenção

### A. Identificar a aproximação de capitalização por units — refinamento prioritário

A recuperação utiliza, nos meses sem cotação própria das classes, **preço de cada ON e PN = preço da unit / número de ações na unit**. A aritmética reproduz exatamente o arquivo de origem e utiliza preços anteriores à formação. Entretanto, a equivalência entre os preços individuais das classes é uma hipótese econômica.

| Companhia | Linhas na principal | Linhas completas para mercado |
|---|---:|---:|
| Santos Brasil | 18 | 18 |
| Taesa | 18 | 17 |
| Alupar | 8 | 3 |
| Somos Educação | 8 | 3 |
| **Total** | **52** | **41** |

Nenhuma dessas 52 linhas tem marca específica para essa aproximação; `capitalizacao_corrigida`, `capitalizacao_restrita` e `capitalizacao_direitos_economicos` estão falsas. Nas linhas conferidas da Alupar, a rota do B/M aparece como `reported`, embora o denominador contenha a aproximação.

O próprio procedimento de origem registra que, para a Alupar, a convenção pode produzir valor de mercado cerca de 10% inferior ao implícito nas classes. Essa estimativa vem da documentação do projeto, não de uma nova avaliação independente dos preços de cada classe.

**Melhoria:** criar identificação própria, explicação no dicionário/planilha e cenário sem essas aproximações. Não é necessário descartar automaticamente as 52 observações nem tratar um preço aproximado como erro comprovado. O efeito é sobre ln valor de mercado e B/M; os modelos contábeis básico e ampliado não usam esses dois indicadores.

### B. Consolidar a decisão sobre histórico e liquidez — escolha de amostra

A v14 tem **141 observações com 182 a 363 dias de histórico de listagem** e **412 observações admitidas pela liquidez flexível**. Nesse segundo grupo, o volume financeiro diário mediano é aproximadamente **R$ 135 mil**, frente a **R$ 6,04 milhões** na base inteira. A ampliação adiciona exposição a papéis menos negociados.

Das 26 companhias novas, **23 têm menos de oito observações finais**. Na base inteira, 123 têm menos de 20 e 32 têm menos de oito. Isso não torna um painel desbalanceado inválido, mas exige explicitar o que o estudo entende por histórico suficiente. Tempo de listagem, quantidade de formações anteriores e quantidade de linhas finais são três critérios diferentes.

Construí uma sensibilidade conjunta: retirar liquidez flexível e ativo anterior individual, depois **recontar** as quatro formações anteriores no universo restante, preservando correções e antecessoras documentadas. Resultado:

- **9.399 observações e 320 companhias**;
- **9.228** completas no ampliado e **8.148** no mercado;
- mantém todas as 9.368 observações da v13 e acrescenta 31;
- as chaves estão exportadas nesta auditoria; não é uma nova base oficial nem uma reestimação com limites próprios de winsorização.

Esse recálculo evita contar, para amadurecer uma observação, períodos que seriam excluídos pelas próprias regras antigas. O simples filtro das marcas sobre a v14 não reproduz essa comparação.

**Melhoria:** incluir esse cenário conjunto na entrega e confrontar seus resultados com a v14. Se a restrição anterior a históricos curtos continua sendo central, ele é o ponto de partida mais coerente para a principal; se as decisões de 19/10 representam a escolha final, a v14 pode continuar principal, com essa comparação de robustez. A regra de quatro formações anteriores não garante, por si só, um número mínimo de linhas no painel final.

### C. Explicar o uso de ativo anterior individual — hipótese já marcada

Há **52 observações de 22 companhias** cujo ativo médio combina o escopo atual consolidado com ativo anterior individual. Esse é um grupo diferente das 52 linhas de units. A hipótese pode alterar ROA e outros indicadores normalizados pelo ativo médio se o saldo individual não representar o mesmo perímetro econômico.

**Melhoria:** manter a marca e o cenário já existentes, destacá-los na metodologia e incluí-los na comparação conjunta. Não identifiquei erro aritmético que obrigue a remover o grupo inteiro.

### D. Corrigir a redação da regra de liquidez — ajuste simples

O LEIA_ME da base descreve presença de 90% **“ou”** seis meses. A configuração, o código e as linhas selecionadas exigem **presença mínima de 90% e pelo menos 182 dias**, somente quando nenhum papel da companhia passa na regra principal de 95% e um ano.

**Melhoria:** uniformizar a redação. Explicar também que `full_history` indica histórico suficiente para o nível de seleção aplicado; em uma linha flexível, não significa necessariamente 12 meses completos.

## 6. Lacunas restantes: distinguir erro de regra ou falta de evidência

| Tema | Situação confirmada na v14 | Encaminhamento proporcional |
|---|---|---|
| FCO | 27 ausências | Preservar a distinção entre ausência no documento e bloqueio pela seleção documental |
| Crescimento da receita | 209 ausências | Não transformar base anterior zero/negativa ou comparativo inadequado em crescimento zero |
| Valor de mercado | 92 ausências de ln ME | Prosseguir apenas onde quantidade, classe e preço contemporâneos são verificáveis |
| B/M | 970 ausências: 908 com PL não positivo e 62 com PL positivo | As 908 são efeito da definição da principal, não falha de coleta; preservar RJ na base contábil |
| Momentum | 689 ausências | Separar histórico insuficiente de eventos ainda não conciliados |
| Beta | 685 ausências | Parte do aumento decorre da entrada de linhas jovens; não reduzir automaticamente o mínimo de 24 meses |
| Retorno ajustado CAPM | 898 ausências: 685 sem beta e 213 sem cobertura dos fatores | A safra NEFIN local termina em 08/09/2026; atualizar quando houver cobertura, ou declarar o corte temporal efetivo |

**Oportunidade pontual: Sinqia, formação de 31/03/2022.** A conferência documental local registra que o ITR recebido em 17/03 não traz o total de FCO, mas o DFP de 18/03 contém R$ 50,115 milhões para 2021. Ambos são anteriores à formação. Portanto, a indisponibilidade decorre da regra de primeiro documento escolhida, e não de inexistência de informação até 31/03. Se for adotado um fallback uniforme para documento posterior já disponível na formação, essa célula merece reavaliação com disponibilidade em 18/03. Não se deve retroagir essa data nem preencher pela soma não conciliada das sublinhas.

A documentação também mantém eventos B3 não resolvidos, pontas sem negócio na data exigida e sucessões ainda não verificadas. Não fiz nova confirmação externa de cada um desses casos nesta rodada. São limites à afirmação de “amostra globalmente maximizada”; a auditoria confirmou a seleção sob as regras atuais, não que todos os casos recuperáveis possíveis já foram esgotados. Não recomendo mudar a definição da ponta ou emendar emissores apenas para aumentar contagens.

## 7. O que os testes estatísticos permitem concluir

Na grade principal de estimação — amostra completa, winsorização 1%/99%, variante base — há **108 especificações**. Somente uma tem R² fora da amostra positivo: **0,001331**, equivalente a redução de aproximadamente **0,13% do erro quadrático** frente à média histórica. O mínimo é −0,15236. Considerando também todos os cenários, o maior R² encontrado é 0,006169; essa busca maior não deve ser confundida com o resultado principal.

Assim, os dados podem sustentar o exercício econométrico, mas **não demonstram ganho preditivo relevante**. A significância maior do ROA no MQO/Fama–MacBeth depende da composição da amostra; não é evidência de que a mudança de regra “melhorou” os dados ou revelou causalidade. A comparação de modelos deve continuar usando as mesmas observações e datas.

## 8. Prioridades finais

1. **Refinamento de dados:** marcar e testar a capitalização aproximada por units.
2. **Decisão metodológica:** fechar o critério de histórico/liquidez e acrescentar o cenário conjunto de 9.399 linhas, com processamento consistente se ele for oficializado.
3. **Documentação:** corrigir “ou” para “e”, separar hipótese de escopo de correção comprovada e explicitar cobertura inicial/final.
4. **Recuperação pontual:** avaliar Sinqia pela disponibilidade na formação; atualizar fatores quando cobertos. Manter ausências justificadas.

Depois desses pontos, é razoável congelar uma versão para escrever o trabalho. A auditoria não encontrou motivo para reiniciar a construção inteira ou exigir precisão absoluta de todas as observações.

## 9. Arquivos e evidências

- [Relatório de entrega analisado](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/exports/mestrado_didatico_v14_20261019/LEIA_ME_BASE_DIDATICA_V14.md>)
- [Comparação das amostras](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/comparacao_amostras.csv>)
- [52 casos de capitalização por units](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/capitalizacao_por_unit_caso_a_caso.csv>)
- [Chaves do cenário conjunto de critérios anteriores](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/chaves_cenario_criterios_anteriores.csv>)
- [Companhias novas e extensão dos históricos](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/companhias_novas.csv>)
- [Pendências antigas reavaliadas célula a célula](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/pendencias_v12_3_reavaliadas.csv>)
- [Resultado estrutural](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/resultado_estrutura.json>)
- [Resultado dos sinais de mercado](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/resultado_sinais.json>)
- [Resultado da estimação independente](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/resultado_estimacao.json>)
- [Resultado da planilha de estudo](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/resultado_excel_estudo.json>)
- [Testes direcionados](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/auditoria_independente_v14_20261019/testes.log>)
- [Conferência documental local da Sinqia](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/contabilidade_v13_20261018/sinqia/CONFERENCIA_SINQIA.md>)
- [Procedimento de capitalização por units](<C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/research/ff3_capitalizacao_v12_4_20261018/corrigir.py>)

SHA-256 do Parquet principal, conferido novamente ao concluir: `75b635adaeb020112ebd7dd34d782f98c74a7bd6dc77d9cc5e2df1aa5638a7c0`. Os resultados oficiais foram preservados.
