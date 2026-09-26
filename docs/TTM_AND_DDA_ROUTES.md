# Rotas TTM e abrangência da D&A

O motor `KnowledgeQuarters` distingue a existência de valores da prova de que podem ser combinados. Ter vários anos de dados ou dois acumulados no mesmo ITR não comprova ligação com uma DFP anterior.

## Rotas de doze meses

1. Valor reportado válido para o início e fim exatos da janela.
2. Soma dos quatro trimestres consecutivos, com seus controles.
3. Anual anterior + acumulado atual − acumulado do período equivalente anterior. A rota nova atende encerramentos intermediários de março, junho e setembro do calendário. Não cria atalhos para exercícios irregulares.

Cada operando passa pela seleção documental, versão, corte, conceito, regime, unidade e qualidade existentes. A rota de acumulados exige a mesma prova positiva de ligação entre documentos usada pelo motor. A identidade aritmética não valida a si mesma. `AccountingBasis` não foi flexibilizado: a ponte entre anual e comparativo subtraído continua obrigatória. Os componentes precisam cobrir exatamente a janela; faltas não são preenchidas com zero.

O total reportado tem preferência. Na sua ausência, a soma de trimestres mantém preferência quando válida; a rota de acumulados pode suprir a ausência dessa soma. Duas rotas válidas são comparadas; divergência restringe e registra ambas. Uma rota sem evidência suficiente não invalida, sozinha, outra rota comprovada. Q4 não é liberado por haver TTM anual disponível.

`calculation_json` mantém detalhes técnicos de cada rota: `reported_route`, `quarter_sum_route`, `accumulated_route`, períodos, valores, origens, prova de compatibilidade e escolha. Esses campos técnicos não substituem os textos explicativos do catálogo de exportação.

## D&A e EBITDA

A variante de pesquisa preservada soma ao EBIT a D&A compatível com seu resultado. A DVA é fonte primária candidata, não autorização universal. São mantidos os controles de retenções, reconciliação da DVA, construção própria, resultado continuado/total e divergências conhecidas com a DFC. DFC não é requisito universal de duplicação do mesmo número, mas uma divergência conhecida não pode ser apagada.

Quando as dependências relevantes são contas válidas reportadas na mesma janela exata de doze meses, no mesmo documento e dimensões, não é necessário obter a mesma prova por reconstrução de quatro trimestres. O serviço verifica os subperíodos **reportados** disponíveis e mantém bloqueios para evidência não nula, conflitante ou restrita. Não trata subperíodo ausente como zero: a base da decisão é a evidência anual válida. Sem esse contrato, os controles trimestrais anteriores permanecem.

Uma validação documental externa específica continua limitada ao documento, conceito, valores, regime e janela a que se refere. Ela não autoriza antecipar números nem preencher outras observações. Não se alteraram definições, limites de tolerância ou variantes.

O CPC 09 descreve D&A e situações de ativos construídos internamente; valores de construção própria não comprovam, isoladamente, a parcela de D&A capitalizada. A Resolução CVM 156 exige atenção à abrangência do LAJIDA divulgado, inclusive às operações descontinuadas. O campo calculado com EBIT da DRE não deve ser promovido silenciosamente à reconciliação divulgada ou ajustada. Fontes e limitações: relatório do piloto em `data/audits/revisao_cobertura_ttm_ebitda_20260917/`.

## Metadados legíveis reutilizáveis

O módulo `marketdata.exporting.metadata` lê um catálogo externo com `technical`, `label`, `definition_pt`, `formula_pt`, `unit_pt`, `period_pt`, `components_pt`, `scope_pt` e `unavailable_pt`. O catálogo de motivos tem código, categoria e explicação separados. Códigos desconhecidos são marcados como explicação pendente, nunca traduzidos automaticamente como ausência na fonte.

```powershell
python -B -m marketdata.exporting.metadata catalogo.json --output previa_dicionario
```

O comando produz HTML pesquisável, Parquet e CSV. Para usar o mesmo catálogo no exportador documentado, declare `metadata_catalog` na configuração e `source: "@metadata"` na aba. Os campos continuam externos ao núcleo do programa. O exemplo desta revisão é `dictionary_export_config.json`; o Excel v5 não foi alterado.
