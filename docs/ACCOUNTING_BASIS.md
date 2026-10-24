# Compatibilidade de bases contábeis nas derivações

O motor conserva os números reportados. Antes de subtrair acumulados, somar trimestres ou comparar TTM, verifica se as origens podem pertencer à mesma base contábil. Código, moeda, escala, regime e número de versão iguais são condições insuficientes para demonstrar comparabilidade.

## Controle implementado

`analytics/accounting_basis.py` compara períodos exatamente iguais em documentos disponíveis até o corte. Uma diferença acima da tolerância numérica já configurada constitui evidência de revisão do comparativo. Isso não identifica automaticamente sua causa econômica.

Quando há revisão relevante entre as origens selecionadas, o motor exige períodos reportados comuns compatíveis, diretamente ou mediante pontes documentais compatíveis. Todos os períodos sobrepostos são verificados: uma igualdade não neutraliza outra divergência. Uma alternativa derivada não certifica sua própria compatibilidade: somente períodos explicitamente reportados estabelecem essas pontes.

- `incompatible_comparative_accounting_basis`: períodos comuns apresentam valores incompatíveis.
- `accounting_basis_unproven_after_restatement`: há revisão conhecida e não existe ponte suficiente para a combinação.
- `accounting_basis_availability_unknown`: o fluxo genérico não dispõe da data necessária para demonstrar disponibilidade.

Os componentes, documentos, revisões e pontes permanecem na linhagem. A derivação fica nula. Se houver trimestre diretamente reportado válido, a incompatibilidade da alternativa calculada não invalida esse trimestre: o motor preserva o reportado e registra a alternativa rejeitada. Divergências efetivas entre alternativas compatíveis continuam sujeitas às restrições anteriores.

O controle usa somente documentos conhecidos até o corte; números futuros não completam comparativos. Mapeamentos semânticos externos continuam necessários para mudanças de conta ou abrangência. A regra não contém companhias, tickers, valores ou datas específicos de uma pesquisa.

## Integração

- `KnowledgeQuarterEngine`: trimestres e TTM, com evidência em `calculation_json`.
- `QuarterlyResearchService`: comparação do TTM corrente com o anterior, além dos componentes dependentes.
- `analytics/statements.py` e `statement_basis.py`: derivações trimestrais do caminho DuckDB, API e ExportService. Preserva histórico de versões para detectar revisões, mesmo quando a saída pede a última versão.
- Exportações analíticas: valores nulos, motivos, componentes canônicos e definições acompanham o arquivo.

Extração de contas reportadas e modos `all`, `latest`, `as_of` permanecem disponíveis. `latest` seleciona uma versão; não certifica que origens de documentos diferentes tenham a mesma base.

## Limites

A ausência de revisão detectável nos dados estruturados não certifica continuidade econômica. Igualdade de períodos comuns é evidência operacional, não substitui uma análise de notas explicativas. As restrições novas representam incompatibilidade observada ou comparabilidade não demonstrada; não significam que todos os números candidatos estejam errados. Casos restritos poderão exigir mapeamento/documentação externa de abrangência antes de recuperação.

Receita negativa e margens extremas não são filtros. Nenhuma empresa é excluída pelo controle. A tolerância padrão não é ampliada; precisão documental delimitada pode justificar um limite específico, conforme abaixo. Preços, liquidez, eventos e retornos não são modificados.

## Precisão documental e contradições entre janelas

`precision_evidence` associa evidência ao identificador canônico exato. A escala
`MIL`, isoladamente, não autoriza uma tolerância de mil reais. O contrato exige
fonte, hash, disponibilidade no corte, quantum e compatibilidade do valor com a
precisão declarada. Para arredondamento ao mais próximo, a incerteza é metade
do quantum por operando. A comparação entre documentos soma essas incertezas.

Um subtotal comprovadamente formado por componentes impressos arredondados pode
usar `sum_of_rounded_components`. Cada componente precisa de identidade única,
valor, quantum e peso explícitos; sua soma deve reproduzir exatamente o subtotal.
O limite soma as incertezas das parcelas. A configuração não altera os valores
originais nem permite aprovar diferenças materiais por uma tolerância global.
Os controles entre contas e o motor temporal usam o mesmo serviço de precisão.

Uma rota TTM por acumulados não pode contornar uma contradição entre
duas rotas válidas de um trimestre da mesma janela. O motivo
`ttm_constituent_reconciliation_conflict` identifica esse bloqueio e preserva
os candidatos na linhagem. Uma subtração rejeitada por comparabilidade não
comprovada não é uma segunda medição válida: sua divergência permanece na
linhagem, sem contaminar sozinha outra rota. Falta de trimestre ou de ponte,
isoladamente, não é essa contradição. Um anual diretamente reportado e válido continua disponível
para a janela exata de doze meses, mesmo quando Q4 não pode ser reconstruído.

Correções de publicação são externas, por documento, versão, conta, escopo e
período, com valor original esperado e fonte verificável. O serviço
`AccountingControls` aplica apenas regras disponíveis no corte. Uma nota do
mesmo protocolo pode sustentar correção delimitada; uma versão futura não pode
preencher silenciosamente o passado.

## Janelas das contas reportadas

`ReportedFundamentals`, utilizado pela extração, CLI e interface, preserva as
contas e acrescenta `reported_is_position`, `reported_is_calendar_quarter`,
`reported_is_calendar_ytd` e `reported_is_twelve_months`. São classificações de
datas exatas, sem cálculo. Uma posição não civil permanece posição. O acumulado
de janeiro a dezembro pode ser também anual, sem que isso crie duas contas ou
permita soma. Fluxos fiscais não civis permanecem com suas datas originais.
As etiquetas de D&A são candidatos para consulta, não aprovação de abrangência
para EBITDA. As contas originais e seu tratamento precisam permanecer separados.

## Validação

`tests/test_accounting_basis.py` cobre mistura de comparativos reapresentados, corte temporal, pontes contraditórias, trimestre reportado preservado, valores negativos legítimos e o caminho SQL/Parquet. Os testes existentes de períodos, API, exportação, indicadores e interface complementam essa regressão.

Para uma exportação analítica já reprocessada:

```powershell
python -m marketdata.services.analytical_export CAMINHO/indicadores_restricoes_longos.parquet destino.csv --company ID_INTERNO --variable revenue_ttm_yoy --format csv
```

Na interface, use **Ferramentas da pesquisa → Exportação de dados → Pesquisa: indicadores e componentes**, informe o Parquet reprocessado, configure filtros e gere a exportação. A interface e a CLI utilizam o mesmo serviço. Mudar um filtro invalida o download preparado anteriormente.

### DFP com exercício curto e janela reportada exata

O tipo DFP não impõe doze meses a toda conta. Um valor publicado com início e fim exatamente iguais ao trimestre solicitado pode ser entregue como reportado, mesmo em exercício fiscal curto. O motor não transforma um intervalo de dois meses em trimestre nem um trimestre em TTM. A rota anual/TTM continua exigindo exatamente doze meses e todas as restrições próprias do valor. Esta correção substitui o bloqueio `irregular_annual_document_duration` na seleção de uma linha reportada; não relaxa o controle entre documentos.

As classificações de consulta do catálogo reportado v1 são candidatos por código. Em apresentações com hierarquia diferente (por exemplo, esquema financeiro), o mesmo código pode designar outro conceito. A consulta desta entrega utiliza catálogo externo com código, demonstração e descrição, passado ao mesmo `ReportedFundamentals(catalog=...)`; os candidatos originais e as linhas sem classificação confirmada continuam preservados no Parquet. Essa classificação não constitui aprovação de D&A para EBITDA.
