# Estimação da base v15.5 (28/10/2026)

**`estimar_v15_5.py`** é a estimação da v15.3: modelos, grade, amostras, variantes e t por companhia, por data e duplo. Ela usa a formação v15.5 e as variantes dela, e acrescenta três colunas a `dentro_da_amostra.csv`:

- **`p_t`, `p_data_t` e `p_duplo_t`:** o p bilateral pela t de Student com G − 1 graus de liberdade. G é o número de companhias para o t por companhia, o de datas para o t por data e o menor dos dois, na prática o de datas, para o duplo; no Fama-MacBeth, o de datas.
- **`r2_tipo`:** "total" no MQO com efeito de data e "within" nos efeitos fixos.
- **`r2_datas` e `r2_incremental`:** no MQO, o R² só das dummies de data e o que as regressoras acrescentam a ele.

Antes da grade, o script confere que o `in_sample` reproduz o da v11. Saídas em `v15_5/`; a comparação nas mesmas observações está em `v15_5_mesma_amostra/`.

**`analises_v15_5.py`** faz as análises da especificação principal (desde 2012, retorno, 1/99, variante base; básico, ampliado e mercado). As saídas ficam em `analises_v15_5/`:

| Arquivo | Conteúdo |
|---|---|
| `tabela_principal.csv` | Coeficiente, t principal (duplo no painel, Newey-West no Fama-MacBeth) e o seu p pela t de Student, t por companhia, n, R² e R² incremental |
| `magnitudes.csv` | Efeito de um desvio-padrão dentro da data, em pp do retorno trimestral |
| `bootstrap_selvagem.csv` | Wild cluster bootstrap restrito por data do MQO (pesos de Webb, 999 réplicas, semente 20261028) |
| `driscoll_kraay.csv` | t de Driscoll-Kraay com L = 0, 1 e 3, no MQO e nos efeitos fixos |
| `fora_da_amostra_testes.csv`, `quintis.csv` | R² fora da amostra, Clark-West, IC de Spearman por data e carteira long-short Q5 − Q1, com o alvo winsorizado e com o retorno bruto |
| `vif_por_periodo.csv` | VIF por conjunto, na base completa e desde 2012 |
| `analises_v15_5.json` | O resumo |

**Fora da amostra** (de `previsoes.parquet`): a janela é expansiva, o treino usa só retornos conhecidos e a referência é a média histórica do treino. O Clark-West usa a série das médias por data, com Newey-West 1. O alvo winsorizado é cortado pela seção cruzada da própria data, igual para o modelo e a referência; o bruto é `return_future_pct`.

**`manifesto_estimacao_v15_5.py`** grava o sha256 de cada saída. Desde a v15.5, os `previsoes*.parquet` (60 a 80 MB, regeneráveis) não entram no git; o sha256 fica no manifesto, e o selo confere os arquivos quando eles existem. A planilha e as comparações leem os CSV; só as análises fora da amostra leem as previsões.

Os testes de `student_p` e das colunas novas estão em `tests/test_estimation_v15_5.py`.
