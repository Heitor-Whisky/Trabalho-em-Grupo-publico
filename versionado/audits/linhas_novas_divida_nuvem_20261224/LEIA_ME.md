# Linhas novas da dívida e do risco sacado, provadas na nuvem (24/12/2026)

O PR 186 leu mais notas e nomes de conta depois da prova das chaves do balanço ([chaves_balanco_nuvem](../chaves_balanco_nuvem_20261224/LEIA_ME.md)). Esta prova roda o motor com todas as chaves ligadas e troca só o dicionário: **antes**, o do PR 179 (bcded59e); **depois**, o do PR 186 (3bae5c26). São 33 companhias com alguma linha nova e 5 de controle, nas duas visões.

## Resultado

| | visão da época | reapresentada |
| --- | --- | --- |
| Valores que mudam | 3.662 | 3.689 |
| Companhias com dívida ou risco sacado diferente | 30 | 30 |
| Controles que mudam | 0 | 0 |
| Valores que ficam vazios | 0 | 0 |
| Datas em que a dívida total muda | 211, sempre para cima | 215, sempre para cima |
| Datas do risco sacado que mudam | 22, em 3 companhias | 22, em 3 companhias |

- **Só mudam a dívida, o risco sacado e o que se calcula deles:** dívida líquida e a razão dela com o EBITDA, capital investido e retorno sobre ele. O risco sacado não entra na dívida.
- **As maiores somas:** MRV 06/2026 (R$ 4,7 bilhões), Casas Bahia 06/2026 (2,0), Embraer 2010 a 06/2021 (até 1,6), TOTVS de 06/2020 a 03/2022 (até 1,5), CESP 2010 a 06/2011 (até 1,3), Direcional e Quero-Quero 06/2026 (1,3 cada).
- **A 018350 não muda.** O nome novo aceito ("Encargo de Dívidas") é, nela, uma conta de dentro de 2.01.04, que já estava na dívida.

## A soma confere com o balanço da CVM

`conferir.py` refaz a soma pela medição das duas chaves da dívida, direto dos arquivos abertos da CVM e em toda data, com ou sem linha na base da v17. O resultado está em `soma_por_data.csv`: **208 de 212 datas batem na visão da época e 213 de 221 na reapresentada.** As outras doze foram lidas uma a uma. Em nenhuma o motor somou errado, mas em duas a visão reapresentada fica sem uma dívida pequena:

| Companhia e data | Visão | Por que difere |
| --- | --- | --- |
| Energisa (015253), 03, 06 e 09/2011 | época | O arquivo aberto traz a versão 2 ou 3; a época usa a primeira, com valor menor. Na reapresentada, batem |
| Moura Dubeux (021067), 06/2026 | as duas | A conta aparece na versão 2, recebida em 16/11/2026; o corte dos dados desta prova é 24/08/2026. Entra com a coleta da rodada |
| Cedro (003077), 12/2018 | reapresentada | A DFP de 2019 corrige o valor de R$ 80,4 para 89,7 milhões |
| Taurus (006173), 12/2011 | reapresentada | A DFP de 2012 corrige os saques cambiais em R$ 0,2 milhão |
| Gerdau (003980), 12/2020 | reapresentada | A DFP de 2021 escreve "FIDC" certo, e o dicionário anterior já somava |
| Taurus (006173), 12/2020 | reapresentada | A DFP de 2021 passa os saques cambiais (R$ 100,3 milhões) para empréstimos: já estavam na dívida |
| Rumo (017450), 12/2016 | reapresentada | A DFP de 2017 chama a conta de CRI, e o dicionário anterior já somava |
| **Embraer (020087), 12/2020** | reapresentada | A DFP de 2021 junta a conta a "Contas a Pagar": **faltam R$ 72,1 milhões** na dívida, sobre R$ 23,1 bilhões |
| **Even (020524), 12/2015** | reapresentada | A DFP de 2016 junta a conta a "Demais contas a pagar": **faltam R$ 2,8 milhões**, sobre R$ 2,0 bilhões |

As duas últimas são o limite da visão reapresentada: ela lê o balanço como o documento seguinte o mostra. A visão da época, que a base usa, soma as duas.

No risco sacado, 20 das 22 datas batem com a lista de [risco_sacado](../risco_sacado_20261223/LEIA_ME.md). As outras duas são de 06/2026, que a base da v17 não tem e a lista por isso não traz.

## Limites

- As chaves do EBITDA divulgado ficaram desligadas, porque o catálogo só existe no PC.
- As leituras posteriores ao PR 186 não estão aqui.

## Refazer

As rodadas saem com os scripts de [chaves_balanco_nuvem](../chaves_balanco_nuvem_20261224/LEIA_ME.md), uma por árvore. A conferência da soma:

```
python versionado/audits/linhas_novas_divida_nuvem_20261224/conferir.py <árvore antes> <árvore depois> <rodadas> <zips da CVM> <companhias>
```
