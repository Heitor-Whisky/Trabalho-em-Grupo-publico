# Receitas provadas na leitura das 419 colunas (28/12/2026)

A lista [receita_a_ler.csv](../janelas_fora_do_catalogo_20261225/receita_a_ler.csv) traz 419 colunas em que o resultado bruto do trimestre é a diferença dos acumulados e a receita não. Foram lidas entre 25 e 27/12/2026. Em 307 o publicado está certo, em 13 há outro valor provado e em 99 falta documento. Das 13, dez são de companhias da base, e são elas que entram aqui, com as duas janelas acumuladas que têm o mesmo erro no mesmo documento. São **29 regras em sete documentos** (`linhas.csv`). Valem para a versão seguinte: a Base 4.0 não muda.

## O mecanismo

A companhia passa um valor da receita para o custo, ou o contrário: venda de sucata, crédito de imposto, reembolso, ajuste a valor de mercado. A receita e o custo mudam pelo mesmo valor, e o resultado bruto fica igual. No ano seguinte ela reapresenta a coluna de comparação na forma nova. O erro aparece quando ajusta só o acumulado e deixa o trimestre com o número antigo, ou ajusta o trimestre com o sinal trocado.

## O critério, igual para todas as companhias

1. A diferença dos acumulados não basta: pode ser só mudança de forma entre dois documentos. A correção pede outra prova da companhia, como nota explicativa, quadro de desempenho, valor adicionado ou a mesma janela em outro documento.
2. A receita e o custo mudam pelo mesmo valor, e o resultado bruto fica o publicado. A subconta que recebeu o ajuste muda junto. `gerar_regras.py` recusa a linha que não cumpre isto.
3. A regra vale desde a entrega do próprio documento, porque em todos os casos a prova está nele ou em documento anterior.

## Os casos (R$ mil)

| Companhia | Janela | Documento | Receita publicada | Receita certa | Prova |
|---|---|---|---:|---:|---|
| 014460 Cyrela, individual | 2T12 | 30741 | 2.365 | 664 | ITR 06/2012 (20426), com o mesmo semestre |
| 022187 PRIO | 1S12 | 20260 | 3.714 | 3.138 | valor adicionado do próprio documento |
| 022187 PRIO | 2T12 | 20260 | 41 | −12 | o semestre certo menos o 1T12 (17335), 3.150 |
| 011932 Iochpe | 2T13 | 40161 | 1.574.981 | 1.512.311 | quadro de desempenho e nota 34 |
| 011932 Iochpe, individual | 2T13 | 40161 | 524.536 | 504.257 | nota 34 e 1T13 reapresentado (37874) |
| 013765 Minupar | 9M16 | 70142 | 160.140 | 149.489 | nota 22: 160.140 é a receita bruta |
| 013765 Minupar | 3T16 | 70142 | 51.018 | 48.829 | nota 22 e semestre líquido, 100.660 |
| 020745 SLC | 2T23 | 141113 | 2.113.902 | 2.146.482 | tabela 10 |
| 020745 SLC, individual | 2T23 | 141113 | 1.579.014 | 1.602.970 | ajuste do semestre e do 1T23 (136701) |
| 022020 JSL | 3T16 | 69699 | 1.734.485 | 1.677.658 | nota 2.6 |
| 022020 JSL, individual | 3T16 | 69699 | 739.479 | 708.842 | nota 2.6 |
| 025003 Simpar | 2T22 | 130049 | 5.463.418 | 5.387.147 | nota 2.4 e 1T22 reapresentado (125716) |

Só a PRIO é o período do próprio documento, e muda as duas visões. As outras são colunas de comparação e mudam só a visão reapresentada: o número do documento original continua certo na forma dele.

- **PRIO.** Os doze meses do ITR 06/2012 passam a somar trimestres na mesma forma. A receita de −12 no trimestre é um estorno, e o ITR 06/2013 (30557) a repete.
- **Minupar.** Corrigir só o trimestre deixaria os nove meses antes das deduções e o ano depois delas. Na Base 4.0 a receita reapresentada de doze meses de 09/2017 sai 185.625, e na visão da data, 196.276: a diferença são os 10.651 de deduções.
- **SLC.** As subcontas que recebem o ajuste são a variação do valor justo (3.01.02) e o custo dos produtos (3.02.01). Na individual, as quatro contas certas são exatamente o semestre menos o 1T23 reapresentado.
- **JSL.** O acumulado menos o semestre reapresentado dá R$ 1 mil a mais que a nota, por arredondamento. Vale a nota.
- **Iochpe.** O quadro de desempenho traz custo de 1.259.692. Fica 1.259.693, que mantém o resultado bruto publicado.

## O que fica de fora

- **Sultepa (013030), individual, nove meses de 2024.** A receita certa é 47.733, pelo valor adicionado, contra 43.126 publicados em 143233 e 153300. No 143233 o custo também saiu com o sinal trocado, e o erro passa a todos os resultados até o lucro. A demonstração inteira pede correção, e a base usa a consolidada.
- **Imposto lançado dentro do custo** (Profarma, CEB, Tecnisa e outras): fica como publicado (pesquisador, cartão de 26/12/2026 00:35 UTC, "Manter o publicado").
- **Vinte colunas da base sem prova:** Cacique, Lix, Telebras 3T13, Tronox, Neoenergia, BR Malls e PRIO Forte. O publicado fica. Na PRIO Forte (027740), 3T25, falta ler o ITR 06/2025 (151293).
- **Três valores provados de companhias fora da base:** 018716 2T11 (11251), 015407 3T21 (109939) e 021377 2T17 (77106).

## A prova

[`provar.py`](provar.py) lê os sete documentos nos arquivos anuais da CVM e passa todas as linhas deles (15.852, de todos os quadros) pelos controles do motor, com e sem o lote. Mudam as 29 linhas corrigidas, todas para o valor certo, e nenhuma outra. As contagens de `config/fase_f/rodada6.json` ficam as da rodada publicada em 26/12/2026.

Falta, antes de mesclar: o ensaio do motor nas sete companhias, que mede o efeito nos doze meses. Ele pede as tabelas liberadas da v17:

```
python scripts/provar_regras.py <saída> --companhias 014460 022187 011932 013765 020745 022020 025003 002577 --regras WINDOW_READ_REVENUE_20261228_
```

## Quando entra

Depois da tag `base-4.0`, em janeiro de 2027. A tag precisa do mesmo `regras_curadas.json` que gerou o painel publicado.

## Como conferir

`python versionado/audits/receitas_provadas_20261228/gerar_regras.py` confere o catálogo contra `linhas.csv`; `--gravar` grava, e não toca nas regras dos outros lotes. As regras usam a marca `WINDOW_READ_`, já coberta pelo arquivo de release das [janelas fora do catálogo](../janelas_fora_do_catalogo_20261225/LEIA_ME.md), que tem o mesmo mecanismo (leitura do documento, com segunda prova).
