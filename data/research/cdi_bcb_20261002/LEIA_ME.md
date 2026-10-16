# CDI diário do Banco Central (02/10/2026)

Série SGS 12 (Taxa de juros - CDI, % ao dia), de 04/01/2010 a 01/10/2026: 4.207 dias úteis. Insumo do retorno livre de risco das bases didáticas.

- **Coleta:** [coletar_cdi.py](coletar_cdi.py), ano a ano (a API limita o intervalo por consulta). As respostas ficam como vieram em `respostas/`, com sha256 em [manifest.json](manifest.json).
- **Tabela:** `cdi_diario.parquet` (`date`, `cdi_pct_dia`).
- **Conferência:** o CDI acumulado no ano bate com os valores divulgados (por exemplo, 13,24% em 2015, 2,76% em 2020 e 12,39% em 2022).
- **Uso:** a taxa de cada dia rende do dia até o dia útil seguinte; numa janela de retorno, acumulam-se as taxas datadas da entrada até a véspera da saída (`marketdata/services/formation_panel.py: risk_free_between`).
