# Rota única da DRE: o número fica quando os dois cálculos concordam, e a leitura de pessoa vale sobre as rotas

## O mecanismo

Os doze meses de uma conta saem de dois cálculos: a soma de quatro trimestres, ou o ano anterior mais o acumulado de agora menos o acumulado de um ano antes. A regra de 08/12/2026 exige que todas as contas da DRE de uma data venham do mesmo cálculo, para não misturar versões. Quando uma conta não tinha valor nesse cálculo, ela ficava vazia, mesmo que o total desse o mesmo número pelos dois caminhos.

## A regra nova

Pesquisador, cartão de 25/12/2026, 22:29 UTC: **"Preencher quando os dois batem"**. Igual para todas as companhias, na chave `agreement` de `versionado/live/rota_dre.json`:

1. **Lucro dos controladores.** Sem valor no cálculo do lucro total, ele fica com o do outro cálculo quando, nesse outro, o lucro total é igual ao publicado.
2. **Contas sem cálculo comum.** A conta fica como publicada quando o acumulado dela é igual a todos os outros cálculos válidos dela. Precisa haver pelo menos dois. Lucro, resultado antes dos impostos e imposto só ficam juntos se fecharem entre si.
3. **Folga:** R$ 4 mil ou 0,1%, o maior dos dois.

A célula leva a marca `dre_single_route_kept_by_agreement`.

## A medição

Na nuvem, com o motor nas 74 companhias em que a definitiva de 25/12/2026 trazia a causa (as que têm linhagem extraída), o contrato com e sem a chave, e o catálogo de 18.176 regras. As células estão em `celulas.csv`.

| Visão | Células que ganham valor | Lucro dos controladores | Perdem ou mudam |
| --- | ---: | ---: | ---: |
| Na data | 134 | 94 de 126 vazios | 0 |
| Reapresentada | 178 | 136 de 173 vazios | 0 |

Na Eucatex (005770), em 2019 a 2021, o valor que volta é o do lucro total, e não o da rodada5, que trazia o erro dos minoritários já corrigido: em 06/2019, 64.479 mil contra 53.132 mil.

## A leitura de pessoa

Algumas receitas de doze meses foram lidas nos documentos e decididas uma a uma (`versionado/live/quebras_excecoes.json`, decisões de 30/11 e 05/12/2026). Na definitiva de 25/12/2026, quatro não saíram como decididas (R$ mil), pelo código:

| Célula | Decisão | Saiu | Causa |
| --- | --- | ---: | --- |
| 003182, 09/2013 | vazia | 17.095 | a rota única devolveu a soma recusada na leitura |
| 003182, 03/2014 | vazia | 6.338 | a mesma |
| 004448, 03/2026, na data | manter a soma, 405 | −10.902 | a regra do conflito levou ao acumulado |
| 022179, 09/2014 | valor provado, 33.412 | 37.208 | o conflito do motor barrou o valor provado, e a rota única pôs a soma |

A Hapvida (024392) em 03, 06 e 09/2024 tinha valor provado na visão da data e saiu vazia, pela mesma trava do conflito.

Agora a leitura decide a célula: o conflito entre as rotas fica como aviso, a célula vazia por leitura não volta, e a soma mantida não muda de rota. O valor provado continua fora enquanto a prova não tinha sido entregue. Quando o motor tem uma rota válida, sem conflito, ela continua valendo.

Entrou uma exceção, da Manguinhos (009989) em 03/2014: 83.786 mil, dos anuais e dos primeiros trimestres com receita líquida ([prova](../receita_apresentacao_20261129/prova_extremos.md)).
