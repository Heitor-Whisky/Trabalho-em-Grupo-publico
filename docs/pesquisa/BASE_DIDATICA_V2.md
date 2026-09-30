# Base didática v2: lucro e dívida

Use `data/exports/mestrado_didatico_v2_20260927/base_gretl.csv`, também disponível em Parquet. São 4.499 observações de 177 companhias. Os arquivos `base_principal` contêm a mesma amostra com nomes canônicos e metadados completos. A entrega anterior continua preservada.

Dependente: `ret3m_w`. Regressoras: `roa_w debt_assets_w ln_assets growth_w cfo_assets_w`. Os sufixos tratados indicam winsorização em 1%/99% sobre a amostra final; originais permanecem nas mesmas linhas. Taxas estão em pontos percentuais; montantes, inclusive lucro líquido obrigatório, em reais nominais. Margem EBIT é complementar.

Índices: `firm_id` (código CVM numérico unívoco) e `time_id` (trimestre do sinal). No Gretl:

```gretl
open "base_gretl.csv" --quiet
setobs firm_id time_id --panel-vars
```

Execute a partir da pasta da entrega, ou use o menu Dados → Estrutura dos dados → Painel → Usar variáveis de índice. Gretl 2026b foi testado: importa 4.499 linhas e organiza 177 × 55 posições, com ausências estruturais, mantendo 4.499 observações utilizáveis. Não foram estimadas regressões. O log está na entrega. Essa organização não preenche os períodos ausentes.

Para reproduzir na raiz do projeto:

```powershell
$env:POLARS_MAX_THREADS='2'
$env:PYTHONPATH='.'
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata prepare-estimation examples/prepare_didactic_panel_v2.json
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 scripts/describe_didactic_profit.py examples/prepare_didactic_panel_v2.json
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m pytest tests/test_estimation_preparation.py -q --basetemp=.test_runs/didactic_v2_reproduction
```

O serviço utiliza `required: false` para colunas complementares, `dependencies` para disponibilidade e escopo, `ratio_percent` para razões, `checks` para reconciliação com componentes e `component_units` para unidades. A mesma configuração define colunas exportadas, nomes curtos do Gretl, dicionário e tratamentos. Alterações exigem outra pasta de saída; a retomada verifica hashes. Não há regras por empresa no serviço.

Referências contábeis: dezembro de 2011 a junho de 2025. Sinais: janeiro de 2012 a setembro de 2025. Não se confunde período contábil com início do retorno. Permanecem 95% de presença, defasagem máxima de 365 dias, política B e herança individual explícita. As 60 companhias em revisão não foram reabertas.

Consultar `LEIA_ME_BASE_DIDATICA_V2.md`, dicionário, comparações, filtros e validação na pasta de saída. A preparação não certifica ajustes Yahoo, primeiras versões ausentes, causalidade ou representatividade. Considerar efeitos temporais, dependência dentro de empresa e sobreposição dos retornos.
