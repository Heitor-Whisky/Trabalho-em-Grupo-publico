# Dívida em que a conta-mãe e as contas abaixo dela se desmentem

Leitura de 28/12/2026, para a versão seguinte à Base 4.0. São 7 regras, em 3 documentos de 3 companhias. A Base 4.0 publicada não muda.

## O mecanismo

No balanço, "Empréstimos e Financiamentos" (2.01.04 no curto prazo e 2.02.01 no longo) é a conta-mãe. Abaixo dela vêm três parcelas: empréstimos (.01), debêntures (.02) e arrendamento (.03). A soma das três tem de dar a mãe. O motor lê a dívida na mãe e as parcelas nas contas abaixo. Quando as duas não batem, um dos números publicados está errado.

## O critério, igual para todas

A diferença sozinha não diz qual lado está errado. Só há regra quando o mesmo documento prova o valor certo, por um destes caminhos:

- **Mãe errada.** As parcelas não somam a mãe, e a mãe da demonstração individual do mesmo documento é igual à soma das parcelas do consolidado. A mãe recebe a soma.
- **Parcela errada.** A linha de empréstimos repete o total da mãe, com debêntures ou arrendamento preenchidos ao lado. As contas abaixo dela, somadas a essas outras parcelas, dão a mãe. A linha de empréstimos recebe a soma das contas abaixo dela.

A busca passou por todas as companhias do painel, pelas DFP de 2010 a 2025 e pelos ITR de 2011 a 2026, nas colunas do período e do ano anterior, com a mãe e as parcelas diferentes de zero e diferença acima de R$ 1 mil. Achou oito colunas, e sete cumprem o critério. A oitava é da demonstração individual da Auren em 12/2022, que o painel não usa.

## As leituras (R$ mil)

| Companhia | Documento | Conta e data | Publicado | Certo |
|---|---|---|---|---|
| CESP (002577) | ITR 06/2022, 119665 | 2.01.04, 06/2022 | 98.763 | 100.569 |
| CESP | o mesmo | 2.02.01, 06/2022 | 1.990.825 | 1.993.788 |
| CESP | o mesmo | 2.01.04, 12/2021 | 98.018 | 99.811 |
| CESP | o mesmo | 2.02.01, 12/2021 | 1.897.895 | 1.901.569 |
| CPFL Transmissão (003204) | ITR 06/2022, 119634 | 2.01.04, 06/2022 | 26.608 | 16.126 |
| Auren (025640) | DFP 2022, 123748 | 2.02.01.01, 12/2022 | 10.017.897 | 3.986.020 |
| Auren | o mesmo | 2.02.01.01, 12/2021 | 5.280.139 | 1.899.283 |

- **CESP.** A mãe do consolidado esqueceu o arrendamento. A da individual o inclui. No mesmo ITR, os totais 2, 2.01 e 2.02 do consolidado vêm em zero: o defeito é das somas do formulário, e não só do arrendamento.
- **CPFL Transmissão.** A lista da errata não trazia este caso. O total do passivo circulante, 568.740, também só fecha com 16.126.
- **Auren.** A linha de empréstimos repete a mãe, com 6.031.877 de debêntures ao lado. As duas contas abaixo dela somam 3.986.020, o valor que os ITR de 2023 e a DFP 2023 mostram na coluna de 12/2022.

## O que muda no painel

São efeitos calculados sobre o painel de 26/12/2026, e não uma rodada do motor.

- **CESP, 06/2022, nas duas visões:** a dívida bruta passa de 2.089.588 para 2.094.357. As de 12/2021 já estão certas, porque vêm da DFP 2021.
- **CPFL Transmissão, 06/2022, nas duas visões:** a dívida de curto prazo passa de 26.608 para 16.126, e a bruta, de 1.010.872 para 1.000.390.
- **Auren, 12/2022, visão da época:** os empréstimos de longo prazo passam de 10.017.897 para 3.986.020. A dívida total não muda.
- **Auren, 12/2021, visão reapresentada:** os empréstimos de longo prazo passam de 5.280.139 para 1.899.283. A dívida total não muda.

Mudam junto as razões que usam esses números, como a dívida líquida sobre o EBITDA da CESP.

## A prova

[`provar.py`](provar.py) passa pelos controles do motor todas as linhas dos três documentos (7.432), com e sem o lote. Mudam as 7 linhas corrigidas e nenhuma outra.

Falta o ensaio do motor, antes de mesclar:

```
python scripts/provar_regras.py <saída> --companhias 002577 003204 025640 --regras DEBT_PARENT_CHILDREN_
```

## Quando entra

Depois da tag `base-4.0`. A tag precisa do mesmo `regras_curadas.json` que gerou o painel publicado.

## Limite

Os arquivos anuais da CVM só trazem a última versão de cada documento. As versões substituídas não foram varridas.

A busca só olhou as companhias do painel. A revisão independente a refez em todas e achou 17 colunas. Fora as oito daqui, as outras são de seis companhias que não estão no painel, entre elas a 025615, cuja demonstração individual da DFP 2021 também cumpre o critério.

O critério também não vê a dívida posta na parcela errada quando as parcelas somam a mãe. É o caso das debêntures da Auren em 12/2021 e 06/2022, anotado nas [pendências](../../../docs/pesquisa/pendencias/contas_e_versoes.md).

## Refazer

`python versionado/audits/divida_mae_e_filhas_20261228/gerar_regras.py` confere o catálogo, e com `--gravar` o escreve. Os valores estão em [`linhas.csv`](linhas.csv).
