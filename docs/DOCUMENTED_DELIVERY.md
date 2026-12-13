# Regeneração e exportação documentada

O programa separa o cálculo de derivados da apresentação. Nenhum comando abaixo baixa dados ou promove automaticamente um painel.

## Regenerar toda uma seleção congelada

```powershell
python -m marketdata.services.derived_regeneration configuracao_execucao.json
```

O JSON fornece `output`, `selection` (Parquet com `company_id` único), `documents`, `stages` e `integration`. Cada etapa declara nome, motor (`basic`, `advanced` ou `conventions`), configuração e cache de contas local. Uma etapa que preserva variantes deve declarar `preserve_stage`, apontando para uma etapa anterior desta mesma execução. O `preserve_from` da configuração da etapa é substituído pela camada recém-calculada; sem `preserve_variables`, ele é descartado.

Todas as companhias selecionadas são transformadas; não há seleção por reapresentação ou por número de contas alteradas. Uma companhia sem componente utilizável continua produzindo observações com motivos de indisponibilidade. As fórmulas pertencem aos motores e dicionários existentes.

A identidade da execução inclui hashes do código, das configurações, seleção, metadados documentais, contas, dicionários e controles. A retomada verifica assinatura e hash de cada partição. Código ou entrada diferente exige uma saída nova; uma partição danificada da mesma execução é refeita. A integração usa chaves explícitas e preserva namespaces, sem preencher um nulo com outro cenário.

Exemplo vigente: `versionado/audits/v17_20261030/configs/run_pit_v17.json`, a rodada do painel v17 que a base vigente usa, com as etapas `basic`, `legacy` (motor `advanced`) e `current` (motor `conventions`, com `preserve_stage: "legacy"`). A da v15 é `data/audits/v15_20261024/configs/run_pit_v15.json`, e a da v14.1, `data/audits/v14_1_20261019/configs/run_pit_v14_1.json`. Os caminhos e a seleção são externos ao serviço.

## Exportar tabelas e metadados

```powershell
python -m marketdata.exporting.documented compartilhamento_config.json
# Reproduzir sem substituir o Excel já entregue:
python -m marketdata.exporting.documented compartilhamento_config.json --output nova_consulta.xlsx
```

O JSON contém `workbook` e `sheets`, além dos opcionais `engine` (`auto`, o padrão, ou `portable`; ver abaixo), `node_heap_mb` e `metadata_catalog`. Cada aba declara:

- `name` e `source`: nome Excel e arquivo Parquet ou JSON de linhas, relativo ao JSON de configuração (`@metadata` lê o catálogo de `metadata_catalog`);
- `columns`: lista ordenada de `field`, `label`, `format` e `width`;
- `keys`: chaves cuja unicidade deve ser verificada, quando aplicável;
- opcionais `wrap`, `header_height`, `row_height`, `freeze_columns`, `freeze_rows`, `table` e `preview_columns`.

Exemplo vigente: `versionado/exports/v17_20261030/exportacao_documentada.json`, que gera `PAINEL_FUNDAMENTOS_MESTRADO_v17.xlsx`.

O exportador não conhece companhias, tickers, fórmulas, amostras ou nomes de rodadas. Pode exportar outra tabela com outros rótulos e unidades. O arquivo de saída existente não é sobrescrito. Nomes técnicos permanecem nos arquivos canônicos; a configuração registra a correspondência exata com cada coluna amigável.

Parquet e CSV continuam sendo os formatos completos para análise. Excel é uma consulta dos resultados calculados pelo programa, sem fórmulas alternativas na planilha. Números e datas são tipados; nulos continuam vazios. Valores não finitos, chaves/rótulos duplicados e limites de linhas, colunas ou texto do Excel causam erro explícito. Para rastreabilidade volumosa, configure uma tabela auxiliar Parquet e indique sua localização nas abas de orientação; o exportador não trunca silenciosamente.

### Ambiente de apresentação

Se Node e `@oai/artifact-tool` estiverem acessíveis, o programa usa esse runtime e renderiza amostras de todas as abas. O caminho opcional pode ser informado sem alterar o código:

```powershell
python -m marketdata.exporting.documented compartilhamento_config.json --node CAMINHO_DO_NODE --modules CAMINHO_DO_NODE_MODULES
```

Sem esse runtime opcional, há alternativa Python com `openpyxl`, já declarado nas dependências do projeto. Ela preserva tabelas, filtros, formatos e painéis congelados, mas não gera prévias gráficas. O manifesto identifica o motor efetivamente utilizado. Falha durante uma exportação Artifact Tool não é mascarada por troca automática de motor. Nenhuma instalação é executada pelo programa.

Com `"engine": "portable"` na configuração, a alternativa Python é usada mesmo quando o runtime está disponível; as exportações da v15, da v15.1, da v16, da v16.1 e da v16.2 usam esse modo. A validação do conteúdo salvo deve ser feita contra o Parquet canônico, independentemente do motor de apresentação.

O adaptador aplica formatos antes dos valores e preserva explicitamente textos no OOXML salvo. Isso impede que a inferência do runtime transforme código CVM/CNPJ em número ou um texto descritivo de data em serial Excel. Não altera valores numéricos nem os arquivos de entrada. A validação reabre o arquivo e compara todas as células com os dados canônicos.

## Contratos de interpretação

Conta reportada, fluxo trimestral derivado, TTM e indicador são produtos distintos. TTM reportado válido não libera Q4 automaticamente. `all/latest/as_of`, controles de comparabilidade e restrições documentais permanecem nos serviços de origem; exportar não transforma ausência em zero nem libera um dado restrito.

Retornos Yahoo, liquidez e alertas podem acompanhar a entrega por junção validada quando suas entradas e definições permanecem iguais. A existência de preço Yahoo não prova negócio executável B3. Não combinar variantes de ROIC ou dívida sem decisão explícita do pesquisador.
