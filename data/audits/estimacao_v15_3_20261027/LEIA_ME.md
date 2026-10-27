# Estimação da base v15.3

[estimar_v15_3.py](estimar_v15_3.py) é a estimação da [v15.2](../estimacao_v15_2_20261026/LEIA_ME.md) sem mudança de regra: os mesmos modelos, grade, winsorização, amostras e variantes. A variante de 5 pp lê a formação v15.3, que só troca o valor de mercado. As de 3 e 10 pp continuam as da formação v15.1, porque momento e beta não dependem da capitalização.

## O que entra: dois erros-padrão a mais por coeficiente

A auditoria da base v15.2 notou que os t publicados agrupam só por companhia, e os retornos de um mesmo trimestre andam juntos. Por isso, no MQO com efeito de data e nos efeitos fixos de companhia e data, cada coeficiente ganha:

- **por data** (`ep_data`, `t_data`, `p_data`): Liang-Zeger com as datas de formação como grupos e o mesmo fator de amostra pequena do `cluster_se` da v11, g/(g − 1) · (n − 1)/(n − k);
- **por companhia e por data** (`ep_duplo`, `t_duplo`, `p_duplo`): Cameron, Gelbach e Miller (2011), V = Vc + Vd − Vcd, cada parte com o fator do seu número de grupos. Na interseção companhia × data, cada grupo é uma linha. Quando o elemento da diagonal sai menor ou igual a zero, usa-se a maior das duas variâncias de um só agrupamento, e `ep_duplo_ajustado` fica verdadeiro.

O coeficiente e o ep, t e p de antes (agrupados por companhia) não mudam. Antes da grade, o script confere que o novo `in_sample` reproduz o da v11 no conjunto mercado da amostra completa: as mesmas chaves, os mesmos inteiros e os mesmos números até a tolerância relativa de 1e-9, a mesma da comparação com a v15.2. A igualdade exata não serve no Windows, porque a MKL não garante os mesmos últimos algarismos em duas chamadas iguais: na primeira rodada, um ep diferiu no 14º algarismo. As colunas novas vêm logo depois de `r2` em `dentro_da_amostra.csv`. No Fama-MacBeth (Newey-West com 1 defasagem), que já trata a correlação entre empresas na data, elas ficam vazias. Nada muda fora da amostra.

Os testes estão em [tests/test_estimation_two_way_v15_3.py](../../../tests/test_estimation_two_way_v15_3.py). Eles conferem, num painel sintético:

- que os valores por companhia são os da v11;
- que a covariância por grupos reproduz o `cluster_se` da v11;
- que, com uma data por linha, o duplo é o agrupamento por companhia;
- que o duplo é Vc + Vd − Vcd.

Na base v15.2, o t por companhia, por data e duplo do MQO com efeito de data no conjunto mercado (retorno, amostra completa) foi:

| Regressora | t por companhia | t por data | t duplo |
|---|---|---|---|
| ROA | 2,67 | 2,07 | 2,10 |
| FCO/ativo | 2,22 | 1,90 | 1,86 |
| ln_me | −1,83 | −1,09 | −1,22 |
| B/M | 2,17 | 0,93 | 1,14 |
| Momento | 4,18 | 3,10 | 2,97 |

O ROA do conjunto básico vai de 4,85 para 3,18 no duplo. O B/M e o FCO/ativo deixam de ser significativos a 5% (o FCO por pouco). Esses números são da base v15.2; os da v15.3 saem em `comparacao_resultados_v15_3_v15_2.json` e devem ficar muito próximos, porque as 8 linhas corrigidas não estão no conjunto mercado.

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
python data/audits/estimacao_v15_3_20261027/estimar_v15_3.py data/exports/mestrado_didatico_v15_3_20261027 data/audits/estimacao_v15_3_20261027/v15_3
python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_3_20261027 data/audits/estimacao_v15_3_20261027/v15_3_mesma_amostra
```

Os dois comandos fazem parte de [rodar_base_v15_3.sh](../didatico_v15_3_20261027/rodar_base_v15_3.sh).

Saídas:

- `v15_3/`: as especificações dentro e fora da amostra da v15.2, com as colunas novas, mais as previsões e o resumo;
- `v15_3_mesma_amostra/`: os conjuntos nas mesmas observações.
