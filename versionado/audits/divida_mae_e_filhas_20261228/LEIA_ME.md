# Dívida em que a conta-mãe e as contas abaixo dela se desmentem

Leitura de 28/12/2026, para a versão seguinte à Base 4.0: 7 regras, em 3 documentos de 3 companhias. Em 29/12/2026 entraram mais 538, de 44 companhias ([debêntures dentro da linha de empréstimos](#debêntures-dentro-da-linha-de-empréstimos-29122026)). A Base 4.0 publicada não muda.

A 025640 é a Auren Participações, antiga AES Brasil. A Auren Energia é outra companhia (026620).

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

## Debêntures dentro da linha de empréstimos (29/12/2026)

Aqui a soma fecha, e por isso a busca acima não via o caso. A companhia lança a dívida toda na linha de empréstimos e deixa a de debêntures em zero. A dívida total está certa; `loans_long` sai alto demais e `debentures_long`, em zero.

**Critério, igual para todas.** A linha de empréstimos só é repartida quando um documento separa as duas parcelas na mesma data, e elas somam exatamente essa linha. A separação vem da nota explicativa do próprio documento ou do balanço de outro documento da companhia. Neste caso, a regra vale desde a entrega do documento que prova, e antes disso a visão da época fica como foi publicada.

Os casos da Auren no longo prazo:

| Documento | Data | Publicado (empréstimos / debêntures) | Certo | Prova | Vale desde |
|---|---|---|---|---|---|
| ITR 06/2022, 119235 | 06/2022 | 7.370.988 / 0 | 2.099.076 / 5.271.912 | nota 16 do próprio documento | 04/08/2022 |
| o mesmo | 12/2021 | 5.280.139 / 0 | 1.899.283 / 3.380.856 | a mesma nota | 04/08/2022 |
| DFP 2021, 112292 | 12/2021 | 5.280.139 / 0 | 1.899.283 / 3.380.856 | ITR 03/2022, 114376 | 05/05/2022 |
| ITR 06/2025, 150751 | 12/2024 | 8.979.293 / 0 | 1.986.040 / 6.993.253 | DFP 2024, 144974 | 07/08/2025 |
| ITR 09/2025, 153067 | 12/2024 | o mesmo | o mesmo | a mesma | 12/11/2025 |
| DFP 2025, 155032 | 12/2024 | o mesmo | o mesmo | a mesma | 03/03/2026 |

Na nota 16, os empréstimos de 06/2022 são 770.701 em moeda nacional e 1.328.375 em moeda estrangeira (página 50 do documento, consolidado, não circulante).

**Todas as companhias do painel.** [`buscar_debentures.py`](buscar_debentures.py) procurou o mesmo defeito no consolidado, na última versão de cada documento, e achou 206 colunas de 45 companhias ([lista](debentures_dentro_dos_emprestimos.csv)). As tabelas do motor, que têm também as versões anteriores, dão 271 colunas em 156 documentos. Fora as 4 da Azul (abaixo), ficam 267 colunas em 154 documentos, com duas regras cada: 534. Em 61 delas, de 22 companhias, a data é a do próprio documento; nas outras, é a do ano anterior.

- Quando mais de um documento separa a mesma data, vale o entregue primeiro. Só a 025950 tem provas diferentes entre si, por R$ 1 mil de arredondamento.
- Fica fora a Azul (024112), em 12/2022, nos documentos 123879 e 126628. O ITR 06/2023 separa só as debêntures conversíveis, e a nota 18 das demonstrações de 2022 traz mais 747.170 mil de debêntures simples dentro dos empréstimos (revisão independente de 29/12/2026). Falta ler a divisão por prazo na nota.
- Fica fora a 022691, no circulante de 12/2022: a separação soma R$ 1 mil a menos que a linha.

**O que continua em aberto**
- Os trimestres em que nenhum documento separa as parcelas seguem com debêntures em zero e empréstimos altos demais. Depois que a companhia deixa de preencher a linha, a série mostra debêntures em dezembro e zero nos trimestres seguintes. Se esse zero deve ficar vazio, com causa, é uma definição de método para todas as companhias.
- Na Auren, falta ler as notas de 03/2021 (5.161.820), 09/2021 (5.401.850) e dos períodos de 06/2025 em diante: ITR 103437, 111439, 150751, 153067 e 156741 e DFP 155032.

## A prova

[`provar.py`](provar.py) passa pelos controles do motor todas as linhas dos três documentos (7.432), com e sem o lote. Mudam as 7 linhas corrigidas e nenhuma outra. Para as de 29/12/2026, a conferência foi feita só com as linhas da dívida das 45 companhias (39.392): mudam as contas corrigidas e nenhum outro valor. Com todas as linhas dos documentos, ela sai junto com o ensaio do motor.

Falta o ensaio do motor, antes de mesclar:

```
python scripts/provar_regras.py <saída> --companhias <as de linhas.csv> --regras DEBT_PARENT_CHILDREN_
```

## Quando entra

Depois da tag `base-4.0`. A tag precisa do mesmo `regras_curadas.json` que gerou o painel publicado.

## Limite

Os arquivos anuais da CVM só trazem a última versão de cada documento. As versões substituídas não foram varridas.

A busca só olhou as companhias do painel. A revisão independente a refez em todas e achou 17 colunas. Fora as oito daqui, as outras são de seis companhias que não estão no painel, entre elas a 025615, cuja demonstração individual da DFP 2021 também cumpre o critério.

As debêntures dentro da linha de empréstimos só aparecem quando outro documento, na mesma data, as separa. Onde nenhum separa, só a nota explicativa mostra.

## Refazer

`python versionado/audits/divida_mae_e_filhas_20261228/gerar_regras.py` confere o catálogo, e com `--gravar` o escreve. Os valores estão em [`linhas.csv`](linhas.csv).
