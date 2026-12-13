# Estudos sobre um release fixado

Um estudo testa uma hipótese nova sem refazer a base nem mexer na estimação. Ele vive em uma pasta própria, com a declaração, a cópia da base com as colunas novas e os resultados. Leva menos de 2 minutos, depois de escrita a declaração.

## Passo a passo

```bash
python -m marketdata estudo novo accruals
# preencha data/estudos/accruals/estudo.json e ESPECIFICACAO.md
python -m marketdata estudo preparar data/estudos/accruals
python -m marketdata estudo estimar data/estudos/accruals
python -m marketdata estudo ler data/estudos/accruals
```

Rode com `MKL_THREADING_LAYER=sequential`. `examples/estudo_accruals/` é um estudo completo, com a resposta em `leitura_familia.csv`.

## A declaração

`estudo.json` diz o que será testado:

| Chave | Conteúdo |
|---|---|
| `release`, `base`, `configuracao` | O que fica fixado: release, pasta da base e configuração de estimação |
| `amostra` | A amostra da configuração, normalmente `desde_2012` |
| `indicadores` | Nome, `expressao`, `definicao` e `unidade`. A expressão segue as regras de [CONSULTA.md](CONSULTA.md) |
| `conjuntos` | Cada novo conjunto parte de um `base` da configuração, com `mais` e, se preciso, `menos`. Um nome em `menos` que não está no `base` é recusado |
| `familia` | As hipóteses, com `conjunto`, `modelo`, `variavel` e `robustez`. A robustez é obrigatória no mercado e nos conjuntos feitos a partir dele, porque a regra de leitura pede ali a especificação anterior, que só você pode nomear. Fora do mercado, sem `robustez`, valem os limites refeitos no conjunto e macrossetor × data |
| `replicas` | Réplicas do bootstrap |

`preparar` guarda o sha256 de `estudo.json` e `ESPECIFICACAO.md`, e `ler` recusa a leitura se algum deles mudar depois. `ler` também recusa um `resultado/` que não veio da preparação atual: preparou de novo, estime de novo. Uma hipótese escrita depois de ver o resultado não passa por teste. Mudou de ideia: prepare de novo e diga isso no estudo.

Atenção à colinearidade: um indicador que é combinação de regressoras do conjunto pede `menos`. Accruals é exatamente ROA menos FCO sobre ativo, então o exemplo tira o FCO.

**Amostra de um conjunto:** é a mesma regra de todos os conjuntos da v17: as linhas completas do básico (`complete_basico`) com valor em cada regressora do conjunto que não está no básico. Por isso, uma regressora tirada com `menos` devolve as linhas que só faltavam nela, e as regressoras do básico continuam exigidas mesmo fora do conjunto, como `ln_assets` no mercado da v17. No exemplo de accruals, a amostra não muda: 11.519 linhas.

## Como o indicador entra

- **Operandos:** vêm de `observacoes_auditadas.parquet`, com as correções da base, e do painel quando a coluna não está lá. O painel guarda `cfo_ttm` antes da regra de três níveis da v17, então ler só o painel daria outro número em 32 linhas.
- **Bases:** só células do primeiro divulgado. Coluna reapresentada é recusada.
- **Data:** vale o maior entre o demonstrativo, as células e a disponibilidade dada pela base. Valor desconhecido no sinal vira nulo.
- **Escopo:** escopo misto vira nulo, fora os casos do catálogo de equivalência da base.
- **Winsorização:** 1% e 99% por data, com os limites das linhas elegíveis da formação, pela mesma função da estimação (`winsor_on_population`).

**Marcas da base:** um indicador novo recebe as marcas de inconsistência (`inconsistent_flags`) de toda regressora da base que usa um dos seus operandos. Um crescimento sobre `revenue_ytd_yoy_same_doc` perde as 2 linhas que a base anulou por comparar períodos irregulares, como a v17 fez em `revenue_growth_pct`. As checagens de unidade e de razão da base não se aplicam a uma fórmula nova; na v17, elas não anulam nenhuma linha.

**Limitação:** uma correção que a base registrou em uma coluna derivada não alcança os operandos de uma fórmula nova. A base anulou `asset_turnover_ttm` em 3 linhas com receita TTM sem sentido, mas `revenue_ttm` segue nessas linhas. Antes de usar `revenue_ttm` em denominador ou em razão extrema, leia `correcoes_valor_v17.csv` da base.

## O que a estimação faz

A configuração é a da base, cortada para os conjuntos usados, uma amostra e as dependentes `retorno` e `bruto`. As variantes ficam só nas duas que a regra de leitura pede: limites refeitos no conjunto e macrossetor × data. A pasta `marketdata/estimation` não muda. O resultado sai em `resultado/`, com manifesto e sha256.

## Regra de leitura

`ler` aplica a regra de `docs/pesquisa/ESPECIFICACAO_V17.md`. Um coeficiente só é `resultado` se tiver, ao mesmo tempo:

1. p ajustado de Benjamini-Hochberg abaixo de 5% na família;
2. sinal e significância a 10% com a dependente bruta;
3. sinal mantido em cada robustez.

Caso contrário, a saída diz `sensivel:` e as condições que falharam. A correção por múltiplos testes vale dentro da família do estudo: quem roda vários estudos sobre a mesma base precisa contar isso ao ler.

## Comparar resultados

`python -m marketdata estudo comparar antiga intermediaria nova` mostra o coeficiente do mesmo modelo em cada pasta e o passo entre elas. Com especificação antiga na base antiga, especificação antiga na base nova e especificação nova na base nova, o primeiro passo é o efeito dos dados, e o segundo, o da especificação. Só entram modelos presentes em todas as pastas. A leitura é a da amostra desde 2012; outra amostra pede `--amostra completa`, por exemplo. Uma pasta sem linha da amostra, ou pastas sem modelo em comum, fazem o comando parar, em vez de mostrar uma tabela vazia.

## Fontes externas

`python -m marketdata fontes nefin` e `fontes cdi` criam uma safra datada em `versionado/research`, com sha256. Uma safra existente nunca é sobrescrita, e o NEFIN só cria pasta se o arquivo mudou. Trocar de safra em um estudo é uma decisão, não um efeito colateral: a configuração da base aponta para a safra.

## Garantia

`versionado/audits/instrumento_20261031/conferir_kit.py` confere o kit contra a v17:

- **Preparação:** ROA, FCO sobre ativo e PL sobre ativo, refeitos pelo kit, batem com a base nas 11.768 linhas, em nível e winsorizados.
- **Estimação:** a família de 8 testes da v17, rodada pelo kit, dá os mesmos coeficientes, os mesmos n e as mesmas 8 leituras.
