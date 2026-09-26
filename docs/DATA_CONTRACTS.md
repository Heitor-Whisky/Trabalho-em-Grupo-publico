# Contratos de dados, contexto e diagnósticos

## Produtos distintos

| Produto | Origem e contrato |
|---|---|
| Conta reportada CVM | `FinancialStatementsParser` e `ExtractionService`: todas as contas dos membros suportados, sem cálculo de indicadores. Preserva VL_CONTA, moeda, escala, fator, valor normalizado, documento, versão, regime, período e proveniência. |
| Trimestre genérico | API `income_statement`/`cash_flow`, `FinancialService` e `ExportService`: valor reportado isolado ou diferença de acumulados compatíveis; `selected_value` pode ser nulo, sem apagar `value_normalized`, `value_ytd` e predecessor. |
| Indicadores legados | Fórmulas anuais configuradas no módulo genérico, com identificadores e limitações próprios. ROIC legado não equivale a ROIC estrito, proxy ou research. |
| Pesquisa | `KnowledgeQuarters`, serviços trimestral/avançado e exportação analítica: dicionários e mapeamentos externos, TTM e variantes explícitas. Esta correção não altera fórmulas, impostos, seleção nem filtros. |
| B3 | Preços/quantidades originais, volume financeiro e negócios do COTAHIST. Conversão de unidade não equivale a ajuste por eventos. |
| Yahoo | Close e Adjusted Close originais do provedor em colunas separadas. Close não é automaticamente bruto B3; Adjusted Close não é retorno total independentemente auditado. Não há preenchimento, reparação ou reaplicação de eventos. |

DRA, DMPL e DVA **são extraídas** quando disponíveis, assim como BPA, BPP, DRE e ambos os métodos DFC. Não se promete fórmula analítica para toda conta/demonstração. Métodos DFC permanecem distintos; contas e colunas DMPL não são somadas indiscriminadamente.

A projeção genérica de períodos também preserva `equity_column`, moeda e escala na chave. Corrigiu-se a projeção antiga que colapsava colunas DMPL distintas: isso pode aumentar o número de linhas sem criar contas novas. Compare pela chave com coluna DMPL, e não apenas pelo código da conta. A extração reportada já preservava essas colunas.

## Versões e disponibilidade

`all` exporta todas as versões armazenadas; `latest` seleciona a mais recente por documento; `as_of` exige data de recebimento conhecida até o corte e escolhe a versão disponível. Não há reconstrução de versões ausentes. DT_REFER não substitui DT_RECEB e esta não garante precisão intradiária de disponibilidade pública.

A extração de contas reportadas não exige comprovar comparabilidade entre documentos. Já selecionar a versão mais recente **não prova** compatibilidade para subtração, soma TTM ou comparação de anos.

## Evidência de compatibilidade para derivações

O mesmo serviço `AccountingBasis` atende às derivações SQL e ao motor temporal de pesquisa. Classifica:

- `proven_by_implemented_controls`: componentes utilizáveis do mesmo documento ou documentos conectados por períodos **exatos, explicitamente reportados** com valores reconciliados, sem sobreposições conflitantes e com dimensões compatíveis.
- `incompatible`: conflito em períodos sobrepostos ou dimensões incompatíveis (companhia, regime, demonstração/método, moeda, escala; descrição quando exigida pelo mapeamento).
- `insufficient_context`: falta de origem utilizável, data conhecida ou ligação documental necessária. Motivos distinguem ausência de contexto e reapresentação sem reconciliação.

As ligações comparam o conceito selecionado e todos os seus períodos sobrepostos; não usam uma igualdade conveniente ignorando divergências. Um valor derivado não comprova a si próprio. Mapeamento semântico externo validado pode documentar equivalência de contas; trocar apenas o código ou reunir mais anos não basta.

API e exportação trimestral fornecem o histórico local da companhia antes do recorte de exibição. O controle aceita somente evidência disponível no corte e não posterior ao documento mais recente entre os componentes selecionados. Isso é conservador: contexto posterior não libera silenciosamente uma derivação anterior. Não consulta rede nem inventa contexto ausente.

`accounting_basis_evidence` exporta classificação, documentos, revisões, ligações ou contexto faltante; `transformation`/restrições explicam o nulo. A pesquisa incorpora a evidência em `calculation_json` e conserva origens. Um componente restrito propaga a restrição a TTM, crescimento e margens dependentes. Contas reportadas independentes e estoques não são bloqueados por essa falta de ligação. Valores negativos não são proibidos.

O teste estruturado não certifica o perímetro econômico de todas as companhias. Evidência documental adicional pode ser necessária. As tolerâncias e controles contábeis existentes continuam vigentes; não se ampliou tolerância para aumentar cobertura.

### Rota reportada para uma janela TTM exata

O motor temporal prioriza um fluxo reportado que cubra exatamente os doze meses solicitados, com conceito, regime, moeda, escala, documento/versão e disponibilidade válidos. A DFP não é considerada de doze meses apenas pelo nome: início e fim são verificados. Um exercício anual irregular não fornece automaticamente um TTM. O mesmo controle atende aos conceitos mapeados e às variantes que reutilizam o motor.

`reported_exact_twelve_months` identifica essa rota em `calculation_json`. `reported_route` e `quarter_sum_route` preservam valores, motivos e origens de ambas as alternativas. As dependências efetivas usam a rota escolhida; uma soma sem comparabilidade comprovada permanece como evidência rejeitada, sem invalidar por si só o total reportado válido. Q4 continua sujeito aos seus próprios controles, mesmo quando o TTM anual está disponível.

Sem valor direto, existem a soma dos quatro trimestres consecutivos compatíveis e a rota anual anterior + acumulado atual − comparativo acumulado anterior. A segunda exige períodos exatos e compatibilidade entre os três operandos; dois acumulados no mesmo ITR não comprovam o vínculo com a DFP. O motor de pesquisa pode usar o catálogo delimitado descrito em `DOCUMENTARY_EVIDENCE.md`. Essa capacidade não deve ser confundida com um parâmetro de catálogo na API SQL genérica. Se duas rotas válidas divergirem além da tolerância existente, o TTM é restrito por `direct_derived_disagreement`; um valor reportado documentalmente restrito não é contornado pela soma. Não há alteração global de tolerâncias.

### Compatibilidade comportamental da API trimestral

AUD-01 preservou a assinatura de `select_periods`, mas mudou seu comportamento: diferenças antes numéricas podem retornar `selected_value`/`value_quarter` nulos quando falta evidência positiva. Isso é uma mudança incompatível para consumidores que presumiam resultado numérico sempre que havia dois acumulados. A documentação anterior deste contrato que negava a existência da rota TTM acumulada estava desatualizada; foi corrigida sem mudar a política.

`GoldPipeline.build_quarterly_financials`, API pública, `FinancialService` e `ExportService` compartilham o seletor. Consuma o valor selecionado e o motivo, sem preencher nulos com o acumulado. Q1 reportado, trimestre diretamente reportado (inclusive zero/negativo), estoques e dados brutos continuam disponíveis independentemente de uma derivação restrita. `basis_history` pode fornecer contexto local, mas nunca evidência posterior ao corte. Não há política implícita de continuidade nem liberação por quantidade de anos.

Comparativos reportados de doze meses também podem fornecer o TTM anterior, somente quando disponíveis no corte. A disponibilidade de dois totais anuais não comprova sua comparabilidade para crescimento: essa operação continua exigindo evidência positiva no `AccountingBasis`. Margens e demais razões mantêm fórmulas, controles dimensionais e restrições dos componentes efetivamente usados.

## Pacotes CVM: integridade não é cobertura

O validador verifica ZIP/CRC, membros reconhecidos, tipo/ano solicitado, colunas mínimas, legibilidade, datas de referência, versão e valores numéricos. Não exige todas as demonstrações opcionais. Diferenças históricas em colunas opcionais não invalidam o pacote; os defaults do parser permanecem identificáveis pelos campos originais ausentes.

| Estado | Significado |
|---|---|
| `invalid_source_file` | Nenhum membro contábil utilizável, ZIP corrompido ou conteúdo incompatível. Não equivale a companhia sem dados. |
| `content_partial` | Há membros válidos, mas outro membro falhou ou faltam metadados gerais. Membros rejeitados e motivos ficam no manifesto; as contas válidas continuam exportáveis. |
| `processed_without_matching_records` | Pacote válido processado, sem linhas da seleção após filtros. |
| `processing_completed` | Processamento concluído dos membros válidos; cobertura histórica não certificada. |

CSV de zero bytes é inválido. CSV com cabeçalho mínimo válido e zero linhas é um membro vazio válido. É necessário pelo menos um membro contábil válido; arquivo HTML dentro de ZIP não é sucesso.

Downloads passam pela validação antes da promoção. Resposta parcial/inválida fica em `rejected/<sha256>/`, com diagnóstico, sem substituir cache válido. Leitura local também valida e pode aproveitar membros de um pacote parcial, expondo a limitação. Reexecuções usam hashes e checkpoints; validade estrutural não prova que todos os documentos/empresas existem na fonte.

## Qualidade Yahoo

`price_diagnostics` é uma tabela de achados por registro/campo, preservando símbolo, associação instrumental disponível, data/timestamp, valor e versão do controle. `price_quality_summary` resume por símbolo e enriquece a cobertura. Classificações:

- `absence`: campo nulo;
- `objective_invalid`: preço não positivo/não finito, volume negativo/não finito ou Low maior que High;
- `suspect`: Open/Close fora do intervalo reportado High/Low; requer evidência adicional.

Volume zero é permitido. Nenhum valor é reparado, suprimido ou preenchido. Não há regra de salto intertemporal: volatilidade não demonstra erro ou evento. A qualidade de Adjusted Close é técnica; os ajustes econômicos do provedor não são certificados por este teste. `repair=False` permanece padrão.

Snapshots legados são enriquecidos em memória depois da verificação de seus hashes. Exportações novas possuem hashes próprios e preservam os hashes do snapshot original. A mesma rotina atende CLI e interface; não há segundo fluxo de diagnóstico.

## Uso

Na interface, **Extrair e exportar** permite consulta local CVM e **Snapshot local** permite reexportar Yahoo com diagnósticos. Em **Demonstrações**, consulte valores/linhagem e exporte a matriz ou contas; a ausência de resultado derivado não elimina a conta reportada.

```powershell
python -m marketdata extract examples/extract_cvm.json --offline --raw-dir data/raw --workspace data/extractions/nova_consulta --output contas.zip
python -m marketdata export-snapshot CAMINHO_DO_SNAPSHOT yahoo_diagnosticado.zip --format parquet
python -m marketdata gui
```

Use o interpretador do ambiente instalado e saídas novas. Os exemplos não dependem de seleção de pesquisa. Nenhum desses comandos promove automaticamente uma nova versão do painel acadêmico.
