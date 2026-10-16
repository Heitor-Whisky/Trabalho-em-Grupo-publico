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
- **Mínimo de observações com a informação até t:** 0, 16 e 20 linhas da companhia conhecidas até t. Ele define **quais companhias têm previsão avaliada**: só as linhas de teste são filtradas, e o treino, os coeficientes e a média histórica usam todo o treino elegível. Não equivale aos cenários `minimo_16_obs` e `minimo_20_obs` da base, que retiram a companhia também da estimação (errata da v11.2; a versão que restringe treino e teste está na seção da comparação na mesma amostra).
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
- **Mínimo de observações:** conta o treino conhecido até t, mas só restringe as companhias avaliadas (ver a especificação). O mínimo da base (`n_firm_main`), contado na amostra final, só serve como cenário descritivo.

## Reexecução sobre a base v11.2 (descritiva)

O mesmo script rodou sem mudança sobre a [base v11.2](../../exports/mestrado_didatico_v11_2_20261005/LEIA_ME_BASE_DIDATICA_V11_2.md) ([v11_2/](v11_2), [log](v11_2_estimar.log)):

```powershell
& $py data/audits/estimacao_v11_20261004/estimar.py data/exports/mestrado_didatico_v11_2_20261005 data/audits/estimacao_v11_20261004/v11_2
```

Ampliado, retorno de 3 meses, 9.024 linhas e 304 companhias. O quadro não muda:

| | v11.1 | v11.2 |
|---|---|---|
| ROA no MQO com efeito de data | 0,094 (t = 2,76) | 0,094 (t = 2,77) |
| ROA com efeitos fixos | 0,013 (t = 0,34) | 0,013 (t = 0,33) |
| R² fora da amostra, mínimo 0 (MQO / EF / FM) | −0,69% / −12,75% / −0,42% | −0,69% / −12,75% / −0,44% |
| R² fora da amostra, mínimo 20 (MQO / EF / FM) | −0,53% / −2,64% / −0,27% | −0,54% / −2,64% / −0,29% |

Nenhum modelo supera a média histórica.

## Comparação do básico e do ampliado na mesma amostra (v11.2, ponto 3 da reavaliação independente)

Script: [comparar_mesma_amostra.py](comparar_mesma_amostra.py) (importa as funções de `estimar.py`, sem mudá-lo). Saídas em [v11_1_mesma_amostra/](v11_1_mesma_amostra) e [v11_2_mesma_amostra/](v11_2_mesma_amostra).

**Protocolo.** A amostra é única: as linhas `complete_ampliado` (o ampliado implica o básico). Em cada data de teste t, os dois conjuntos usam o mesmo treino (`return_known_date` ≤ t), o mesmo teste, o mesmo alvo winsorizado e uma única média histórica de referência. Só entra informação disponível em t. O mínimo de observações aparece nas duas formas: `so_teste` (como em `estimar.py`) e `treino_e_teste` (a companhia com menos linhas sai do treino e do teste; a média de referência sai desse treino).

**Testes.** Para cada modelo (MQO agrupado, efeitos fixos, Fama-MacBeth), a diferença de erro quadrático somada por data: Diebold-Mariano com variância de Newey-West (1 defasagem) e Clark-West unilateral (H1: o ampliado é melhor). Os p-valores são da normal. Conferências automáticas (treino anterior a t, mesmas chaves, média única) passam em todas as 20 combinações da [v11.2](v11_2_mesma_amostra/resumo.json).

**Resultado (v11.2; a v11.1 é equivalente).** O ampliado não melhora o básico de forma consistente:
- a variação do R² fora da amostra fica entre −0,46 e +0,18 ponto percentual nas 60 linhas (amostra completa e sem as novas, retorno e excesso sobre o Ibovespa, mínimos 0, 16 e 20, duas aplicações do mínimo);
- o Diebold-Mariano não rejeita a igualdade em nenhuma (p mínimo 0,08);
- o Clark-West (unilateral) dá p < 0,05 em duas linhas, ambas com efeitos fixos, excesso sobre o Ibovespa, mínimo 0 (p = 0,026 na amostra completa e 0,035 sem as novas), com ΔR² de +0,18 e +0,16 ponto percentual e DM p = 0,44 e 0,52. Entre 60 comparações, sem ajuste para múltiplos testes, isso não sustenta um ganho. No retorno de 3 meses, o menor p do Clark-West é 0,12.

Não há ganho validado do ampliado sobre o básico na previsão fora da amostra.

## Reexecução sobre a base v11.3

A [base v11.3](../../exports/mestrado_didatico_v11_3_20261006/LEIA_ME_BASE_DIDATICA_V11_3.md) tira da principal uma linha: a janela da Smiles S.A. de 30/06/2017, que é de construção. Os dois scripts foram reexecutados sem mudança ([v11_3/](v11_3), [v11_3_mesma_amostra/](v11_3_mesma_amostra), logs `v11_3_estimar.log` e `v11_3_mesma_amostra.log`).

**Dentro da amostra** (ampliado, retorno de 3 meses, 9.023 linhas e 304 companhias):
- ROA no MQO com efeito de data: 0,094 (t = 2,76);
- ROA no Fama-MacBeth: 0,095 (t = 2,57);
- ROA com efeitos fixos: 0,013 (t = 0,33).

**Fora da amostra:** os R² são os da v11.2, com diferença de até 0,01 ponto: −0,69% / −12,75% / −0,44% com mínimo 0 e −0,53% / −2,64% / −0,29% com mínimo 20. O teste continua com 5.075 previsões do ampliado.

**Na mesma amostra:** o ΔR² vai de −0,46 a +0,18 pp. O menor p do Diebold-Mariano é 0,08, e o Clark-West fica abaixo de 0,05 nas mesmas duas linhas (efeitos fixos, excesso sobre o Ibovespa). As 24 conferências automáticas passam.

A formulação da conclusão segue a auditoria independente da v11.2: não se encontrou ganho preditivo consistente do ampliado. Diebold-Mariano e Clark-West têm construções diferentes, e a falta de rejeição de um não anula o outro. Mas os sinais isolados, as 60 comparações e as 26 datas de previsão não sustentam uma afirmação de superioridade.
