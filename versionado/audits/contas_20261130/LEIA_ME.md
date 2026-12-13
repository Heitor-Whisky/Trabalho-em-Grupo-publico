# Regras de contas da base viva (frente 5 do plano de 28/11/2026)

Insumos da rodada 2, que publica junto o EBITDA com a leitura nova da DFC (decisão do pesquisador de 29/11/2026). A v17 não muda.

## 5e. Caixa com aplicações financeiras

A dívida líquida do painel desconta só caixa e equivalentes (1.01.01). Muitas companhias guardam liquidez em aplicações financeiras de curto prazo (1.01.02), e a dívida líquida fica maior do que a companhia apresenta. A dívida sem arrendamento já existe no painel (`gross_debt_without_leases` e `net_debt_without_leases`).

- `current_dictionary_20261130.json`: o dicionário de 29/11 (`../ebitda_dfc_20261129`) mais o componente `short_term_investments` (conta fixa 1.01.02 do BPA, "Aplicações Financeiras") e a chave `features.cash_with_investments`. Nenhum outro componente muda.
- Variáveis novas (`marketdata/analytics/research_indicators.py`), só com a chave ligada:
  - `short_term_investments`;
  - `cash_and_investments` = `eligible_cash` + `short_term_investments`;
  - `net_debt_identified_with_investments` = `financial_debt_identified` − `cash_and_investments`.
  Linha 1.01.02 ausente deixa as duas últimas nulas: ausência não é zero.
- `dicionario_variaveis_novas.csv`: as três entradas do dicionário do painel, que o arquivo de regra leva ao release (`dicionario`).

Preparo: `python -m marketdata atualizar preparar <rotulo> --dicionario data/audits/contas_20261130/current_dictionary_20261130.json`.
