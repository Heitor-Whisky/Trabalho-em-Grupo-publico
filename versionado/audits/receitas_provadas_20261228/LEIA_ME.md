# Receitas provadas na leitura das 419 colunas (28/12/2026)

A lista [receita_a_ler.csv](../janelas_fora_do_catalogo_20261225/receita_a_ler.csv) traz 419 colunas em que o resultado bruto do trimestre é a diferença dos acumulados e a receita não. Foram lidas entre 25 e 27/12/2026. Em 307 o publicado está certo, em 13 há outro valor provado e em 99 falta documento. Das 13, dez são de companhias da base, e são elas que entram aqui, com as janelas vizinhas que têm o mesmo erro: o semestre de 2012 e o começo de 2010 e 2011 da PRIO e, na Minupar, os nove meses de 2016 e todas as janelas de 2017 e 2018. São **83 regras em 17 documentos** (`linhas.csv`). Valem para a versão seguinte: a Base 4.0 não muda.

## O mecanismo

A companhia passa um valor da receita para o custo, ou o contrário: venda de sucata, crédito de imposto, reembolso, ajuste a valor de mercado. A receita e o custo mudam pelo mesmo valor, e o resultado bruto fica igual. No ano seguinte ela reapresenta a coluna de comparação na forma nova. O erro aparece quando ajusta só o acumulado e deixa o trimestre com o número antigo, ou ajusta o trimestre com o sinal trocado.

Na Minupar o caso é outro: os ITR de 2017 e 2018 trazem na demonstração do resultado a receita bruta, antes de impostos e devoluções, e o custo aumentado no mesmo valor. A nota e a DFP trazem a líquida. Trimestre e acumulado fecham entre si, e por isso só 2016 apareceu na lista.

## O critério, igual para todas as companhias

1. A diferença dos acumulados não basta: pode ser só mudança de forma entre dois documentos. A correção pede outra prova da companhia, como nota explicativa, quadro de desempenho, valor adicionado ou a mesma janela em outro documento.
2. A receita e o custo mudam pelo mesmo valor, e o resultado bruto fica o publicado. A subconta que recebeu o ajuste muda junto. `gerar_regras.py` recusa a linha que não cumpre isto.
3. A regra vale desde a entrega do próprio documento, porque em todos os casos a prova está nele ou em documento anterior.

## Os casos (R$ mil)

| Companhia | Janela | Documento | Receita publicada | Receita certa | Prova |
|---|---|---|---:|---:|---|
| 014460 Cyrela, individual | 2T12 | 30741 | 2.365 | 664 | ITR 06/2012 (20426), com o mesmo semestre |
| 022187 PRIO | 1T10 | 7970 | 1.840 | 1.541 | nota por segmento e valor adicionado |
| 022187 PRIO | 1S10 | 10741 | 7.737 | 6.605 | nota 21 e valor adicionado |
| 022187 PRIO | 2T10 | 10741 | 5.897 | 5.064 | semestre menos o 1T10 |
| 022187 PRIO | 1T11 | 7970, 17335 | 353 | 299 | nota por segmento e valor adicionado |
| 022187 PRIO | 1S11 | 10741, 20260 | 8.193 | 7.667 | nota 21 e valor adicionado |
| 022187 PRIO | 2T11 | 10741, 20260 | 7.840 | 7.368 | semestre menos o 1T11 |
| 022187 PRIO | 1S12 | 20260 | 3.714 | 3.138 | valor adicionado do próprio documento |
| 022187 PRIO | 2T12 | 20260 | 41 | −12 | o semestre certo menos o 1T12 (17335), 3.150 |
| 011932 Iochpe | 2T13 | 40161 | 1.574.981 | 1.512.311 | quadro de desempenho e nota 34 |
| 011932 Iochpe, individual | 2T13 | 40161 | 524.536 | 504.257 | nota 34 e 1T13 reapresentado (37874) |
| 013765 Minupar | 9M16 | 70142 | 160.140 | 149.489 | nota 22: 160.140 é a receita bruta |
| 013765 Minupar | 3T16 | 70142 | 51.018 | 48.829 | nota 22 e semestre líquido, 100.660 |
| 013765 Minupar | 1T17 | 65789, 74857 | 47.779 | 45.545 | nota de receita de cada documento |
| 013765 Minupar | 1S17 | 68291, 77171 | 96.242 | 91.495 | nota de receita de cada documento |
| 013765 Minupar | 2T17 | 68291, 77171 | 48.463 | 45.950 | semestre menos o 1T17 |
| 013765 Minupar | 9M17 | 70142, 79226 | 149.467 | 142.436 | nota de receita de cada documento |
| 013765 Minupar | 3T17 | 70142, 79226 | 53.225 | 50.941 | nove meses menos o semestre |
| 013765 Minupar | 1T18 | 74857, 83639 | 49.257 | 46.635 | nota de receita de cada documento |
| 013765 Minupar | 1S18 | 77171, 86426 | 101.347 | 95.733 | nota de receita de cada documento |
| 013765 Minupar | 2T18 | 77171, 86426 | 52.090 | 49.098 | semestre menos o 1T18 |
| 013765 Minupar | 9M18 | 79226 | 157.519 | 148.963 | nota de receita do documento |
| 013765 Minupar | 3T18 | 79226 | 56.172 | 53.230 | nove meses menos o semestre |
| 020745 SLC | 2T23 | 141113 | 2.113.902 | 2.146.482 | tabela 10 |
| 020745 SLC, individual | 2T23 | 141113 | 1.579.014 | 1.602.970 | ajuste do semestre e do 1T23 (136701) |
| 022020 JSL | 3T16 | 69699 | 1.734.485 | 1.677.658 | nota 2.6 |
| 022020 JSL, individual | 3T16 | 69699 | 739.479 | 708.842 | nota 2.6 |
| 025003 Simpar | 2T22 | 130049 | 5.463.418 | 5.387.147 | nota 2.4 e 1T22 reapresentado (125716) |

A PRIO e a Minupar de 2017 e 2018 têm janelas do próprio período do documento, e mudam as duas visões. No 2T12 da PRIO muda só a visão da época, porque a reapresentada já traz −12, pelo ITR 06/2013. As outras são colunas de comparação e mudam só a visão reapresentada: o número do documento original continua certo na forma dele.

- **PRIO.** Os doze meses do ITR 06/2012 passam a somar trimestres na mesma forma. A receita de −12 no trimestre é um estorno, e o ITR 06/2013 (30557) a repete. O ensaio do motor mostrou que o mesmo erro vinha de 2010 e 2011: a demonstração do resultado do primeiro trimestre e do semestre traz a receita e o custo maiores que os da nota e do valor adicionado, e os nove meses e o ano já saem certos. Com 2012 corrigido e 2011 não, as duas contas dos doze meses de 06/2012 davam 4.882 e 5.408, e o motor esvaziava a comparação de 06/2013. Com 2011 corrigido, as duas dão 5.408: 9.937 − 7.667 + 3.138, e 640 + 1.630 + 3.150 − 12. Os doze meses de 03/2011 vão de 14.106 a 14.351, e os de 06/2011, de 16.049 a 16.655.
- **Minupar.** Corrigir só 2016 pioraria os doze meses. Em 09/2017 eles são o ano de 2016, menos os nove meses de 2016, mais os nove meses de 2017: 196.298 − 149.489 + 142.436 = **189.245**. A Base 4.0 traz 185.625 na reapresentada, porque os dois acumulados estão brutos e quase se compensam, e 196.276 na visão da data. As duas estão erradas. O quarto trimestre de 2017 passa de 40.956 para 47.987. Nos documentos em que a nota de custos traz o total do período, ele é exatamente o custo certo (37.202 no 1T17, 112.655 nos nove meses de 2017), e o ITR 09/2019 (89667) já reapresenta 2018 com estes valores. A revisão independente do PR achou esta parte.
- **SLC.** As subcontas que recebem o ajuste são a variação do valor justo (3.01.02) e o custo dos produtos (3.02.01). Na individual, as quatro contas certas são exatamente o semestre menos o 1T23 reapresentado.
- **JSL.** O acumulado menos o semestre reapresentado dá R$ 1 mil a mais que a nota, por arredondamento. Vale a nota.
- **Iochpe.** O quadro de desempenho traz custo de 1.259.692. Fica 1.259.693, que mantém o resultado bruto publicado.

## O que fica de fora

- **Sultepa (013030), individual, nove meses de 2024.** A receita certa é 47.733, pelo valor adicionado, contra 43.126 publicados em 143233 e 153300. No 143233 o custo também saiu com o sinal trocado, e o erro passa a todos os resultados até o lucro. A demonstração inteira pede correção, e a base usa a consolidada.
- **Imposto lançado dentro do custo** (Profarma, CEB, Tecnisa e outras): fica como publicado (pesquisador, cartão de 26/12/2026 00:35 UTC, "Manter o publicado").
- **Vinte colunas da base sem prova:** Cacique, Lix, Telebras 3T13, Tronox, Neoenergia, BR Malls e PRIO Forte. O publicado fica. Na PRIO Forte (027740), 3T25, falta ler o ITR 06/2025 (151293).
- **Três valores provados de companhias fora da base:** 018716 2T11 (11251), 015407 3T21 (109939) e 021377 2T17 (77106).

## A ler: outras receitas brutas

Este erro não aparece na lista das 419. [receita_bruta_a_ler.csv](receita_bruta_a_ler.csv) traz os ITR das companhias da base em que a receita é igual às vendas do valor adicionado (de 99% a 103%) e, na DFP do mesmo ano, fica abaixo delas (até 97,5%). É uma lista de suspeitas, não de erros: muitas companhias só mudaram a forma do valor adicionado, e a receita está certa. A nota de receita de cada documento decide.

## A prova

[`provar.py`](provar.py) lê os 17 documentos nos arquivos anuais da CVM e passa todas as linhas deles (34.962, de todos os quadros) pelos controles do motor, com e sem o lote. Mudam as 83 linhas corrigidas, todas para o valor certo, e nenhuma outra. As contagens de `config/fase_f/rodada6.json` ficam as da rodada publicada em 26/12/2026.

O ensaio do motor nas sete companhias mede o efeito nos doze meses. Foi feito em 28/12/2026 e repetido na PRIO com as regras de 2010 e 2011: as receitas saem como nas contas acima, nenhuma célula se perde, e na PRIO voltam as comparações com o ano anterior de 03/2012 a 03/2013. A prova B1 passou. Ele pede as tabelas liberadas da v17:

```
python scripts/provar_regras.py <saída> --companhias 014460 022187 011932 013765 020745 022020 025003 002577 --regras WINDOW_READ_REVENUE_20261228_
```

## Quando entra

Depois da tag `base-4.0`, em janeiro de 2027. A tag precisa do mesmo `regras_curadas.json` que gerou o painel publicado.

## Como conferir

`python versionado/audits/receitas_provadas_20261228/gerar_regras.py` confere o catálogo contra `linhas.csv`; `--gravar` grava, e não toca nas regras dos outros lotes. As regras usam a marca `WINDOW_READ_`, já coberta pelo arquivo de release das [janelas fora do catálogo](../janelas_fora_do_catalogo_20261225/LEIA_ME.md), que tem o mesmo mecanismo (leitura do documento, com segunda prova).
