# Preparação didática configurável

Entrega: `data/exports/mestrado_didatico_20260926_final/base_principal.csv` e Parquet equivalente. Relatório: `LEIA_ME_BASE_DIDATICA.md` na mesma pasta. Não é necessário juntar tabelas de rodadas anteriores para estimar o modelo inicial.

São 4.509 observações de 177 empresas. As referências contábeis vão de dezembro de 2011 a junho de 2025; as datas dos sinais vão de janeiro de 2012 a setembro de 2025. A chave é `company_id` + `signal_period_id`. Datas fiscais não foram convertidas artificialmente.

## Colunas para o exercício inicial

- Dependente: `return_future_pct_winsor`, retorno futuro de três meses em pontos percentuais.
- Regressoras: `ln_assets`, `ebit_margin_pct_winsor`, `revenue_growth_pct_winsor`, `cfo_assets_pct_winsor`.
- Os nomes sem `_winsor` preservam as razões e retornos originais em pontos percentuais. O tratamento 1%/99% usa a amostra retrospectiva inteira. Não representa avaliação preditiva fora da amostra.
- `presence`, as datas da janela anterior e as contagens de pregões documentam o critério de 95%. Fonte, instrumento, datas e snapshots dos extremos acompanham o retorno.

O dicionário curto e os motivos de exclusão estão na entrega. Os retornos Yahoo são aproximações do provedor; dividendos não foram acrescentados novamente. Herança individual e hipótese de continuidade da política B permanecem identificadas. Não há imputação nem novas fórmulas financeiras.

## Executar

Na raiz do projeto, com o ambiente existente:

```powershell
$env:POLARS_MAX_THREADS='2'
$env:PYTHONPATH='.'
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m marketdata prepare-estimation examples/prepare_didactic_panel.json
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 scripts/describe_didactic_panel.py examples/prepare_didactic_panel.json examples/didactic_context.json
& .test_runs/round11_env/Scripts/python.exe -B -X utf8 -m pytest tests/test_estimation_preparation.py -q --basetemp=.test_runs/didactic_pytest_reproduction
```

O serviço produtivo é `marketdata.services.estimation_preparation`. A configuração externa define período, horizonte, variáveis, transformações, liquidez, defasagem, tratamento de extremos e caminhos. O script complementar apenas documenta o contexto da pesquisa e a triagem das 60 pendências; não altera a seleção do serviço.

Para uma nova configuração, copie o JSON e escolha outra pasta de saída. A execução compara hashes de código, configuração, entradas e produtos. Uma entrega concluída e íntegra é reutilizada; mudanças exigem saída nova. Não há download nesta rotina. A interface de extração existente continua independente desta amostra; a preparação tem comando CLI próprio, sem acrescentar outra interface.

## Limitações práticas

O painel é desbalanceado, com maior cobertura nos anos recentes. Quatro empresas têm apenas uma observação. Há sobreposição de janelas de retorno; considerar efeitos temporais e dependência dentro das empresas nos exercícios. Não houve escolha por p-valores ou estimação de regressões. A composição é condicionada por disponibilidade, seleção prévia e liquidez, e não representa todas as companhias brasileiras.

Manter 2011–2025 preservou mais observações do que os recortes mais curtos avaliados. EBITDA, ROIC, Capex e FCF não são exigidos no modelo inicial; permanecem disponíveis no painel financeiro v9 para análises adicionais. A ausência de primeira versão documental não é, por si só, exclusão: exige-se que os valores usados fossem conhecidos na data registrada.
