# Continuidade, contas documentais e documentos concorrentes

O extrator preserva os CSVs da CVM e permite acrescentar, por configuração, contas exatamente publicadas em anexos oficiais. Não há descoberta automática de valores em PDF nem aprovação global por companhia.

## Conta documental reportada

`marketdata.services.documentary_accounts.DocumentaryAccounts` recebe catálogo JSON versionado. Cada registro exige companhia, documento/versão, conta/conceito, escopo, janela, moeda, escala, valor original, fator, disponibilidade histórica, revisão, URL, arquivo preservado, hash e página. O serviço valida a identidade e a integridade e acrescenta registros com `source_kind=reviewed_documentary_reported`; não modifica CSVs. `MILHAO`, `MIL` e `UNIDADE` são unidades explícitas, normalizadas uma única vez para reais. Contas locais de notas são identificadas como localizadores documentais, não como códigos CVM inexistentes.

Nas configurações de derivados, `documentary_accounts` aponta para o catálogo. CLI e interface continuam usando QuarterlyResearch / AdvancedResearch / ResearchConventions. O catálogo e o código integram as assinaturas de processamento. A disponibilidade de uma conta documental não autoriza reconstruir outros períodos, preencher escopos distintos ou usar divulgação posterior ao corte.

Exportação separada:

```powershell
python -m marketdata.services.documentary_accounts catalogo.json contas_documentais.parquet
```

Escolha sempre uma saída nova; o comando também aceita CSV. O catálogo não deve conter credenciais. A ausência de documento não é preenchida com outro emissor.

## Duas publicações na mesma data

O documento escolhido continua fixado. A restrição por documentos concorrentes é avaliada sobre as contas realmente utilizadas: mesma identidade, janela, código/descrição, moeda, escala e escopo. Valores conflitantes, qualidade inválida e conta ausente em janela concorrente mantêm a restrição. Uma janela que o outro tipo de formulário comprovadamente não publica não é uma medida concorrente: isso requer os períodos econômicos do documento completo, não a ausência no subconjunto carregado.

Não há troca automática de documento nem equivalência global dos formulários. A linhagem registra a conta selecionada, as contrapartes verificadas e a conclusão. Alternativas de peso zero não restringem valores independentes.

## Precisão e alternativas reportadas

Um anexo e o formulário podem imprimir representações arredondadas da mesma conta e janela. Se ambos possuem precisão documental conhecida no corte, o motor compara a diferença com a soma dos meios quantums. Somente quando a comparação é aprovada e as dimensões são idênticas, o valor estruturado é preservado sem alteração; o anexo permanece como alternativa corroborante. Não se calcula média. Duas linhas estruturadas conflitantes não são resolvidas por esse procedimento.

A mesma seleção é aplicada ao perfil de compatibilidade entre documentos. Não se presume precisão de mil reais apenas porque ESCALA_MOEDA=MIL. Diferença sem evidência suficiente ou acima do limite continua restrita. Zero e prejuízo continuam valores possíveis.

### Escala impressa e unidade analítica

Milhares e milhões não são unidades analíticas distintas quando a conversão para reais está explicitamente identificada e conferida contra valor original e fator. O comparador conserva `scale`, `value_original_canonical` e os valores tratados. Para grupos de contas com escalas distintas, usa `comparison_scale=NORMALIZED_BRL` somente nas linhas cuja conversão original é verificável e cuja unidade analítica é BRL. A evidência de conversão acompanha a linhagem.

Isso não converte valores novamente, não resolve metadados de escala conflitantes nem comprova comparabilidade econômica. Ausência de unidade/fator demonstrável mantém a dimensão original estrita; moeda, conceito, escopo, janela, disponibilidade, qualidade e precisão continuam sujeitos aos seus controles. Diferenças monetárias continuam sendo confrontadas com a precisão documental, não com uma tolerância universal.

## D&A documental

A extensão opcional `documentary_dda_mapping` do dicionário utiliza somente valor reportado para a janela exata e com abrangência comprovada no resultado compatível com EBIT. O sinal vem do mapeamento; não se usa valor absoluto. DFC e DVA permanecem candidatos separados, sem soma entre fontes. Direito de uso não é adicionado novamente. EBITDA calculado, divulgado e ajustado permanecem distintos.

## Continuidade

Consulte `FUNDAMENTAL_CONTINUITY.md`. O serviço separa posição, reportado, acumulado, trimestre e TTM; recebe expectativa externa e não deduz obrigação de divulgação de uma cotação ou do simples início/fim da amostra. Períodos externos ao painel são diagnóstico, sem inclusão automática na seleção.

Comparações por origem e testes sintéticos validam o funcionamento do programa. A validade econômica e a completude da divulgação exigem evidência específica; não são certificadas por testes aprovados.

## Layouts de demonstração e correções de metadados

O mesmo código pode significar conceitos diferentes em formulários industriais e financeiros. As identidades de conciliação verificam também a descrição dos operandos. Um layout não reconhecido produz `not_verifiable`; não é aprovação nem prova de erro da conta. Os registros permanecem disponíveis para consulta.

Mapeamentos analíticos podem declarar `source_variants`, com documento/versão, companhia, escopo, período, código, descrições, fonte, hash, data de disponibilidade e revisão. A regra delimitada substitui apenas o localizador daquele conceito naquele documento, preservando conta original em `semantic_sources`. Regras concorrentes, descrição incompatível ou disponibilidade posterior ao corte bloqueiam a aplicação. Isso não aprova continuidade entre documentos nem atribui natureza financeira a todo passivo. A projeção dos caches inclui as contas adicionais sem limitar a extração bruta.

`documentary_metadata_catalog` admite correções documentadas das datas de uma conta identificada por chave canônica. Datas originais ficam em campos separados. A regra só é aplicada quando a evidência estava disponível no corte; reaplicação é idempotente, conflitos entre destinos não são resolvidos arbitrariamente. Correção de data de comparativo não cria um novo valor corrente.

## Quadros não preenchidos, histórico parcial e exercícios fiscais

Zero reportado continua sendo um valor. Somente uma regra externa exata, com conferência do formulário e dos anexos, pode classificar uma linha estruturada como `documented_window_not_reported`. A ação `mark_not_reported_window` conserva o zero bruto e a regra aplicada, mas não o utiliza como candidato numérico de uma janela que não foi apresentada. O produto reportado identifica esse registro como `source_placeholder_not_reported_window`. Isso difere de uma restrição de escopo: um consolidado não apresentado não se torna comparável ao individual por essa ação.

O seletor preserva esses placeholders na linhagem e pode escolher uma conta válida do anexo para a mesma janela ou uma derivação admissível. Zeros efetivamente publicados, contas restritas e conflitos entre valores continuam concorrendo sob seus controles próprios. A ação não aprova a diferença entre acumulados nem permite assumir zero por ausência.

Uma conta documental pode trazer a versão histórica que faltava no acervo estruturado. `augment_documents` acrescenta apenas o contexto documental parcial comprovado, com disponibilidade e escopo explícitos. Não cria novas observações, não desloca o corte original e não presume que todas as contas daquela versão foram recuperadas. Metadados contraditórios são rejeitados.

O fallback fiscal procura dois acumulados com o mesmo início de exercício para formar exatamente três meses terminados em trimestre civil. Só é considerado quando não existe conta trimestral reportada válida e o acumulado corrente iniciado em janeiro está realmente ausente. Não contorna uma rota restrita, não converte a data efetiva de um balanço em trimestre e não flexibiliza comparabilidade. As datas dos operandos, controles, alternativas e motivos continuam na linhagem; exercícios fiscais irregulares não são anualizados.
