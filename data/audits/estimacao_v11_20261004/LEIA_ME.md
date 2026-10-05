# Estimação e avaliação fora da amostra sobre a base v11 congelada (fase 9 do plano v11)

Script: [estimar.py](estimar.py), que usa só numpy e pandas e só lê a base, sem alterar nada. Ele rodou depois que a v11 foi congelada (commit `290420a`), como pedia o contraponto 9 do [plano](../../../docs/pesquisa/PLANO_V11.md): rodar modelos antes de fechar a base convida a ajustá-la pelos resultados. **Os resultados abaixo são descritivos; nada na base foi mudado por causa deles.**

```powershell
$env:MKL_THREADING_LAYER = "sequential"
python data/audits/estimacao_v11_20261004/estimar.py data/exports/mestrado_didatico_v11_20261004 data/audits/estimacao_v11_20261004/v11
```

## Especificação

- **Variável dependente:** retorno de 3 meses winsorizado (`return_future_pct_winsor`). Robustez: excesso sobre o Ibovespa (`excess_return_pct_winsor`).
- **Regressoras winsorizadas** (só as linhas completas do conjunto):
  - básico: ROA, PL/ativo e ln do ativo;
  - ampliado: mais FCO/ativo, crescimento da receita e dívida/ativo.
- **Dentro da amostra:**
  - MQO agrupado com efeito de data, erro-padrão agrupado por companhia;
  - efeitos fixos de companhia e de data, erro-padrão agrupado por companhia;
  - Fama-MacBeth, com erro-padrão de Newey-West com 1 defasagem.
- **Fora da amostra:**
  - janela expansiva; teste em cada formação a partir de 31/03/2020;
  - em cada data t, o treino usa só as linhas com `return_known_date` ≤ t;
  - referência: a média histórica do treino;
  - R² fora da amostra de Campbell e Thompson, EQM, EAM e acerto do sinal.
- **Mínimo de observações contado só no treino:** 0, 16 e 20 linhas da companhia conhecidas até t. É a versão sem informação futura dos cenários `minimo_16_obs` e `minimo_20_obs`.
- **Amostras:**
  - completa;
  - sem as companhias novas da v11 (contraponto 10), que entram quase só no período de teste.

## Resultados (amostra completa, retorno de 3 meses)

**Dentro da amostra** ([dentro_da_amostra.csv](v11/dentro_da_amostra.csv)):

| Modelo | ROA | PL/ativo | ln ativo | FCO/ativo | Crescimento | Dívida/ativo |
|---|---|---|---|---|---|---|
| MQO com efeito de data (ampliado) | 0,102 (t = 2,97) | −0,001 (−0,09) | −0,06 (−0,33) | 0,065 (1,89) | 0,001 (0,21) | 0,027 (1,27) |
| Efeitos fixos companhia e data (ampliado) | 0,017 (0,45) | 0,010 (0,40) | −3,63 (−3,78) | 0,016 (0,37) | −0,006 (−1,02) | 0,099 (1,60) |
| Fama-MacBeth (ampliado) | 0,098 (2,61) | 0,003 (0,21) | 0,08 (0,30) | 0,011 (0,24) | 0,016 (1,34) | 0,019 (1,19) |

O conjunto ampliado tem 9.015 linhas de 303 companhias. No básico (9.203 linhas, 306 companhias) o quadro é o mesmo: o ROA sai positivo e significativo no MQO (0,090; t = 2,96) e no Fama-MacBeth (0,093; t = 2,58), e some com os efeitos fixos de companhia. Com efeitos fixos, o ln do ativo é fortemente negativo (−3,2; t = −4,4), o que reflete a variação dentro da companhia ao longo do tempo.

**Fora da amostra** ([fora_da_amostra.csv](v11/fora_da_amostra.csv), conjunto ampliado):

| Mínimo no treino | MQO agrupado | Efeitos fixos | Fama-MacBeth | Linhas de teste |
|---:|---:|---:|---:|---:|
| 0 | −0,67% | −12,54% | −0,41% | 5.075 |
| 16 | −0,80% | −3,51% | −0,54% | 3.486 |
| 20 | −0,53% | −2,61% | −0,29% | 3.248 |

Em todas as combinações, nenhum modelo supera a média histórica do treino (R² fora da amostra negativo), e o acerto do sinal fica perto de 50%. Os efeitos fixos de companhia são os piores, porque o intercepto estimado no treino não se transfere bem. Por ano ([fora_da_amostra_por_ano.csv](v11/fora_da_amostra_por_ano.csv)), o Fama-MacBeth e o MQO só ficam positivos em 2025 (de +0,8% a +2,8%). O excesso sobre o Ibovespa e a amostra sem as companhias novas dão o mesmo quadro. Exemplos com o ampliado e mínimo 0: o Fama-MacBeth vai a −0,53% sem as novas; no excesso sobre o Ibovespa, o MQO fica em −0,51% e o Fama-MacBeth em −0,46%.

## Reexecução sobre a base v11.1 (descritiva)

O mesmo script rodou sem mudança sobre a [base v11.1](../../exports/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md) ([v11_1/](v11_1), [log](v11_1.log)):

```powershell
& $py data/audits/estimacao_v11_20261004/estimar.py data/exports/mestrado_didatico_v11_1_20261004 data/audits/estimacao_v11_20261004/v11_1
```

O quadro não muda (ampliado, retorno de 3 meses; 9.011 linhas e 303 companhias):

| | v11 | v11.1 |
|---|---|---|
| ROA no MQO com efeito de data | 0,102 (t = 2,97) | 0,094 (t = 2,76) |
| ROA no Fama-MacBeth | 0,098 (t = 2,61) | 0,095 (t = 2,58) |
| ROA com efeitos fixos | 0,017 (t = 0,45) | 0,013 (t = 0,34) |
| R² fora da amostra, mínimo 0 (MQO / EF / FM) | −0,67% / −12,54% / −0,41% | −0,69% / −12,75% / −0,42% |
| R² fora da amostra, mínimo 20 (MQO / EF / FM) | −0,53% / −2,61% / −0,29% | −0,53% / −2,64% / −0,27% |

Nenhum modelo supera a média histórica; as mudanças da v11.1 não alteram a conclusão.

## Saídas

Em [v11/](v11):
- `dentro_da_amostra.csv`;
- `fora_da_amostra.csv`;
- `fora_da_amostra_por_ano.csv`;
- `previsoes.parquet`: cada previsão, com a média histórica, o número de linhas de treino e de datas;
- `resumo.json`.

## Limitações

- **Distribuição dos p-valores:** são da normal, porque o ambiente não tem scipy.
- **Cobertura:** sem ajuste para múltiplos testes e sem custos de transação; não é uma estratégia.
- **Mínimo de observações:** contado no treino. O mínimo da base (`n_firm_main`), contado na amostra final, só serve como cenário descritivo.
