# Despesa com sinal trocado na demonstração do resultado (24/12/2026)

## O mecanismo

No formulário da CVM, as despesas entram com sinal negativo, e o lucro é a soma das linhas. Quando a companhia digita uma despesa positiva, o formulário a soma, e o lucro sai maior pelo dobro dela. O balanço e o fluxo de caixa são quadros à parte e continuam certos. O fluxo de caixa começa pelo lucro: é a prova, dentro do mesmo documento e na mesma data, de qual é o número certo.

## A decisão

O pesquisador escolheu em 24/12/2026 (cartão "Corrigir lucro que a companhia publicou com sinal trocado?") **corrigir só o resultado**, com o lucro que o fluxo de caixa do mesmo documento traz. Num segundo cartão, às 23:02 UTC do mesmo dia, ele escolheu **aceitar a soma das partes** como prova onde o fluxo de caixa não serve: a parte dos controladores mais a dos não controladores, no mesmo documento. Sem nenhuma das duas provas, a versão inteira sairia. A regra é igual para todas as companhias.

## O que a regra faz

`gerar_regras.py` lê `casos.csv` e `linhas.csv` e escreve as regras `SIGN_FLIP_` em `versionado/live/regras_curadas.json`. Para cada caso, ele:

1. exige que a conta esteja positiva no documento;
2. põe a conta e as filhas dela no sinal certo, e leva a diferença aos totais que a somam (lucro bruto, EBIT, lucro antes dos impostos e lucro);
3. compara o resultado com o lucro que abre o fluxo de caixa do mesmo documento, ou o do documento original quando a conta é a de um comparativo sem prova nele, e para se a diferença passar de R$ 5 mil.

O valor publicado continua guardado. A correção vale desde a entrega do documento e alcança o painel e a base.

| Companhia | Documento | Conta trocada | Lucro publicado (R$ mil) | Lucro corrigido | Fluxo de caixa do documento |
| --- | --- | --- | ---: | ---: | --- |
| Equatorial Pará | DFP 2025 v1, 155695 | 3.02 Custo | 19.245.764 | 1.552.654 | lucro, 1.552.654 |
| São Carlos | DFP 2024 v1, 145381 | 3.06.02 Despesas financeiras | 292.762 | −32.922 | lucro, −32.922 |
| Multiplan | ITR 03/2023 v1 e v2, 125500 e 126564 | 3.02 Custo | 355.880 | 207.238 | antes dos impostos, 243.049 |
| Biomm | DFP 2024 v1, 145888 | 3.04.05 Outras despesas | −59.254 | −77.238 | lucro, −77.238 |
| BrasilAgro | ITR 09/2021 v1, 109445, consolidado | 3.01.04 Provisão de produtos agrícolas | 125.401 | 107.871 | lucro, 107.871 |
| BrasilAgro | o mesmo, individual | 3.01.03 Provisão de produtos agrícolas | 129.551 | 107.871 | lucro, 107.871 |
| Padtec | DFP 2021, 112549 | 3.04.05 Outras despesas | 50.949 | 25.547 | antes dos impostos, com a operação descontinuada, 34.314 (corrigido: 34.311) |
| Padtec | comparativo de 2021 na DFP 2022, 124469 | a mesma | 50.949 | 25.547 | o da DFP 2021 |
| Guararapes | comparativo do 1S24 no ITR 06/2025, 150689 | 3.06.02 Despesas financeiras | 590.454 | −59.978 | o do ITR 06/2024: antes dos impostos, 28.945 |
| Bioma | ITR 06/2026, 160857 | 3.06.02 Despesas financeiras | 21.803 | −6.173 | lucro, −6.170 |
| Tenda | ITR 09/2026, 162016 | 3.04.05 Outras despesas | 624.602 | 404.632 | antes dos impostos, 451.771 |
| Ybyrá | ITR 03/2025 v1, v2 e v3: 147962, 148153 e 151873 | 3.04.02 Despesas gerais | 290 | −290 | lucro, −291 |
| Trevisa | comparativo de 2021 na DFP 2022, 124562 | 3.04.05 Outras despesas | 27.574 | 14.388 | lucro, 14.388 |
| Blau | comparativo de 2024 na DFP 2025 v1 e v2, 155446 e 157378 | 3.04.04 Outras receitas, com saldo de despesa | 245.894 | 213.524 | antes dos impostos, 291.889 |
| Mahle Metal Leve | comparativo de 9M18 no ITR 09/2019, 89630 | 3.04.03 Perdas de ativos | 235.382 | 225.184 | antes dos impostos, 297.179 |

Na BrasilAgro de 09/2021 a conta é uma dedução da receita, então a receita também muda: de 532.691 para 515.161 no consolidado.

Quando a companhia corrigiu depois, a versão nova traz os mesmos números em todas as contas (Equatorial Pará, São Carlos, Multiplan, Biomm e BrasilAgro).

Um efeito a mais: com o total certo, a parte dos controladores e a dos não controladores voltam a fechar com ele. Hoje elas ficam vazias em São Carlos, Multiplan, Guararapes, Bioma, Tenda, Trevisa e Blau, e nos dez documentos da soma das partes, porque os controles viam a divergência.

Na Mahle acontece o contrário. A companhia dividiu entre os sócios o lucro errado (230.225 e 5.157), e a divisão não fecha mais com o total certo. Ela fica vazia, com causa, nesse comparativo. O ITR original de 09/2018 traz a divisão certa (223.811 e 1.373).

## A segunda prova: a soma das partes

O fluxo de caixa não serve em dois casos: no trimestre isolado, porque ele só traz o acumulado do ano, e quando a conta trocada é o imposto e ele começa pelo lucro antes dos impostos. Nesses, o documento ainda traz o lucro dividido entre controladores e não controladores. A regra pede três coisas:

1. a soma das partes dá o lucro corrigido;
2. outro número da companhia confirma. No trimestre, é a conta no acumulado do ano menos o do trimestre anterior. Na demonstração anual, é o lucro corrigido em outros quadros do mesmo documento: DVA, resultado abrangente e mutações do patrimônio;
3. o fluxo de caixa da mesma janela, se houver, não desmente a correção.

A data da correção é a do documento mais novo entre os que a prova usa. Uma confirmação que só existisse em documento posterior levaria a data desse documento. Nos dez casos, tudo já estava entregue na data do próprio documento.

A segunda exigência separa o erro da coincidência. Bardella 2T25, Sansuy 2T26 e Fica 2T26 passam na primeira e caem nela. Também pega o erro espelhado, em que a conta entrou negativa e era positiva (Rossi 2T25 e Log-In).

| Companhia | Documento | Conta trocada | Lucro publicado (R$ mil) | Lucro corrigido, igual à soma das partes | A confirmação |
| --- | --- | --- | ---: | ---: | --- |
| Bioma | 3T23, no ITR 09/2023 (132591) e no comparativo do ITR 09/2024 (143311) | 3.08.01 Imposto corrente, 2.066 | −15.005 | −19.137 | −3.863 em nove meses menos −1.797 em seis |
| Bardella | 2T24, ITR 06/2024, 140927 | 3.04.06 Equivalência patrimonial, 4.118 | −7.072 | −15.308 | −3.983 em seis meses menos 135 em três |
| Rossi | 2T25, ITR 06/2025, 160968 | 3.04.06 Equivalência patrimonial, −6.662 | −42.264 | −28.940 | 10.820 em seis meses menos 4.158 em três |
| Rossi | 3T25, no ITR 09/2025 (160969) e no comparativo do ITR 09/2026 (162632) | 3.04.05 Outras despesas, 38.299 | 3.902 | −72.696 | −62.039 em nove meses menos −23.740 em seis |
| Viver | DFP 2024, 146202 | 3.08.01 Imposto corrente, 1.389 | −40.454 | −43.232 | −43.232 na DVA (7.08.04), no resultado abrangente (4.01) e nas mutações do patrimônio (5.05.01) da própria DFP 2024; a DFP 2025, de 2026, também traz a conta com −1.389 |
| Log-In | 3T24, no ITR 09/2024 (142684) e no comparativo do ITR 09/2025 (152677) | 3.04.05 Outras receitas e despesas, −150 | −13.335 | −13.035 | 1.582 em nove meses menos 1.432 em seis |
| Allpark | 3T26, ITR 09/2026, 162005 | 3.08 Imposto, 5.710 | 28.122 | 16.702 | −14.482 em nove meses menos −8.772 em seis |

A Log-In estava lida como coincidência, porque a conta é negativa e se chama despesa. O acumulado mostrou que o saldo do trimestre é receita. Por isso o mesmo teste passou por todas as 25 coincidências (coluna `conta_em_outro_numero` de `candidatos_lidos.csv`): em 21 a conta tem o mesmo sinal em outro número da companhia, e em 4 o teste não se aplica, com o motivo escrito. Nenhuma outra caiu.

A soma das partes não prova nada quando a companhia dividiu o lucro errado, como fez a Mahle. Nesse caso ela fecha com o erro, e a busca não acusa.

**Cobrasma, DFP 2025 (155957): as partes vêm do valor adicionado.** A conta 3.04.05 (Outras despesas operacionais) entrou positiva, 35.365, e a parte dos controladores (3.11.01) também está com o sinal trocado, 4.312.258. A soma das partes na DRE não serve, mas a DVA do mesmo documento repete o lucro e a divisão: −4.414.101 (7.08.04), com −4.312.258 dos controladores e −101.843 dos não controladores. Com a conta no sinal certo, o lucro passa de −4.343.371 para −4.414.101, igual ao da DVA. A demonstração individual confirma os −4.312.258. A regra (`valor_adicionado` em `casos.csv`) pede que a DVA some o lucro corrigido e que cada parte da DRE seja a da DVA, a menos do sinal; a parte trocada também é corrigida.

## O que o catálogo da v17 já corrigia

- **Guararapes 06/2024 (140549) e Arteris 06/2022 (119804):** corrigidas desde a entrega, pelo anexo do mesmo documento. Nada muda.
- **BrasilAgro 03/2022 (115809 v2 e 114676 v1):** corrigida, mas só desde 09/05/2023, quando o comparativo do ano seguinte veio certo. O fluxo de caixa do próprio documento já trazia 488.989. A data passa para a da entrega em `versionado/live/datas_de_prova.json`. Na rodada5, a formação 06/2022 usa o lucro de doze meses de R$ 869,7 milhões; o certo é R$ 616,9 milhões.

Uma regra nova nessas linhas seria a segunda na mesma célula, e os controles a deixariam vazia por conflito.

Outras oito correções do catálogo também têm prova posterior à entrega. São cópias da correção da versão seguinte para a anterior (documentos 124171 e 109850), e a prova está no anexo da versão seguinte. Ficam como estão.

## A demonstração que fica vazia

**Ybyrá, ITR 09/2025 (153389).** A demonstração dos nove meses repete a do trimestre (prejuízo de R$ 32.340), e a do trimestre repete a do trimestre anterior. O fluxo de caixa do mesmo documento abre com R$ −290.538, o mesmo do ITR 06/2025. Nenhuma conta trocada explica a diferença, e não há prova de qual é o número certo de cada linha. As duas janelas ficam vazias, com causa (`contraditas.csv`, regras `DFC_CONTRADICTS_`), junto com a divisão entre os sócios, que está zerada: sem o total, o motor leria esse zero. É o que já se fez com a demonstração que a DVA desmente. Sem isso, a correção do primeiro trimestre abriria a conta de doze meses de 09/2025 com R$ −47.925, que é errado.

**Cobrasma, ITR 06/2025 (151454), o comparativo dele no ITR 06/2026 (160871) e ITR 03/2026 (157567).** A despesa financeira entrou positiva (e, em 03/2026, as outras despesas também), e o prejuízo virou lucro. A DVA do mesmo documento traz o prejuízo, mas a troca do sinal não chega nele dentro da folga de R$ 5 mil:

| Janela | Lucro publicado (R$ mil) | Com o sinal trocado | DVA (7.08.04) | Diferença |
| --- | ---: | ---: | ---: | ---: |
| 1º semestre de 2025 | 1.937.473 | −1.968.485 | −1.968.631 | 146 |
| 1º trimestre de 2026 | 1.403.811 | −1.403.403 | −1.403.356 | 47 |

O fluxo de caixa não traz o lucro, e a mutação do patrimônio só traz a parte dos controladores: não há segunda prova do valor exato. As contas trocadas, os totais que as somam e a divisão do lucro ficam vazios, com causa (`contraditas_pela_dva.csv`, regras `DVA_CONTRADICTS_`), como já estava no ITR 09/2026 da mesma companhia (cartão de 10/12/2026, "Vazio com causa"). As contas certas, como a receita e a despesa administrativa, ficam.

A parte dos controladores da companhia também está errada nos trimestres de 03, 06 e 09/2025 e zerada em 06/2026. Ela não soma o total, e os controles já a deixam vazia: não precisa de regra.

Em 25/12/2026 a busca foi refeita com a DVA como prova: diferença entre a DRE e a DVA igual ao dobro de uma conta, com a folga de R$ 5 mil, em todos os documentos dos dados abertos. Entre as candidatas com despesa positiva e diferença acima de 2%, a DFP 2025 da Cobrasma era a única de companhia da base, no consolidado, sem regra e sem motivo escrito.

## Como foi procurado, e o que foi recusado

- **Versões substituídas:** `versionado/audits/auditoria_base40_20261224/procurar_sinal_trocado.py` compara 634 documentos com a versão que sobrou.
- **Todos os documentos dos dados abertos:** `procurar_nos_dados_abertos.py` olhou as 430 companhias da seleção, de 2010 a 2026, no período do próprio documento e no comparativo do ano anterior: 68.730 janelas com fluxo de caixa e 47.255 com a atribuição do lucro. São candidatas as janelas em que a diferença é o dobro de uma linha da demonstração. Foram 65, todas lidas em `candidatos_lidos.csv`. A coluna do comparativo entrou a pedido da revisão independente, que achou por ela a Trevisa, a Blau e a Mahle:

| Leitura | Do documento | Do comparativo |
| --- | ---: | ---: |
| Regra nova, pelo fluxo de caixa (Padtec, Bioma, Tenda e Ybyrá; nos comparativos, Padtec, Guararapes, Trevisa, Blau e Mahle) | 4 | 5 |
| Regra nova, pela soma das partes | 7 | 3 |
| Já corrigida na v17 | 2 | 0 |
| Data da prova corrigida (BrasilAgro) | 1 | 0 |
| Coincidência: a diferença tem outra causa | 13 | 12 |
| Demonstração individual de companhia que consolida: a base não a lê | 12 | 6 |

## O que fica de fora

- **Kepler Weber, comparativo de 9M25 no ITR 09/2026 (162281).** Tem o mesmo erro (3.04.05 com 23.820, e lucro de 139.372 contra 91.518 no original), mas a correção deixa R$ 214 mil de diferença para o fluxo de caixa, acima da folga de R$ 5 mil, e não há divisão entre sócios que prove. Fica como publicado.
- **Mahle, o terceiro trimestre isolado de 2018 no mesmo ITR 09/2019.** Traz a conta positiva (1.247), e a divisão entre os sócios foi feita sobre o lucro errado: nenhuma das duas provas serve. O ITR original está certo.
- **Versão que não está nos dados abertos.** A busca não a lê. A versão 1 da DFP 2025 da Blau (155446) foi vista nas tabelas da v17, porque a versão 2 tinha o erro. Nos casos da soma das partes, as outras versões dos mesmos períodos que a v17 tem (Bardella 151335; Viver 155865 e 155982) já trazem a conta certa. A versão 1 do ITR 06/2026 da Rossi não está nem na v17 nem na safra de 07/12/2026.
- **Erro sem rastro:** se a companhia nunca corrigiu, e o fluxo de caixa começa por um número que também não bate com o dobro de uma linha, a busca não o vê.

## O que muda no motor

Em 24/12/2026, na nuvem, o motor rodou com e sem as regras nas doze companhias, nas duas visões (a Ybyrá, antes de entrarem as versões 1 e 2 do ITR 03/2025 e a do ITR 09/2025).

| Visão | Células | Mudam |
| --- | ---: | ---: |
| Da época | 114.240 | 568 |
| Reapresentada | 121.920 | 504 |

São 201 células que ganham valor e 25 que o perdem, todas em `motor_perdidas.csv`, com a causa: 18 razões que não se calculam com lucro negativo (Padtec, São Carlos e Guararapes), 6 da Mahle (a parte dos controladores, dividida sobre o lucro errado, e um `roic_proxy`) e 1 da BrasilAgro, que estava errada. A revisão independente refez pelos dados abertos os 112 valores novos de doze meses, e todos batem.

**Uma célula fica errada até a correção seguinte:** BrasilAgro 03/2022, `net_income_owners_ttm`, com 806.635 em vez de 616.872. A companhia lançou o lucro dos controladores na linha dos minoritários; é o bloqueio B12 de `config/fase_f/rodada6.json`.

**Ybyrá, com as versões 1 e 2 e o ITR 09/2025:** mudam 66 células na época e 52 na reapresentada, em `motor_perdidas_ybyra.csv` as 32 que ficam vazias (trimestres de 09 e 12/2025). O lucro do trimestre de 03/2025 passa de R$ 290.280 para R$ −290.234. Os doze meses dos controladores de 03 e 06/2025, na época, seguem errados por outro erro da companhia, no 2T24: bloqueio B13.

**Soma das partes, seis companhias:** mudam 290 de 53.600 células na época e 225 de 57.440 na reapresentada. Dez se perdem (`motor_perdidas_soma_das_partes.csv`): oito da Bardella, porque o 3T23 e o 3T24 isolados não cabem nos acumulados que ela publicou, o que já era assim (B13), e duas da Viver, em que o valor antigo misturava a DFP 2024 reapresentada com o ITR original de 2025. A revisão independente refez os 46 valores de doze meses pelos dados abertos, e todos batem.

## Conferir

```
python versionado/audits/sinal_trocado_20261224/gerar_regras.py
```

Sem `--gravar`, só confere que as regras do arquivo são as que saem das linhas. `tests/test_sinal_trocado.py` faz o mesmo e passa as linhas corrigidas pelas somas da demonstração. As linhas vêm das tabelas liberadas da v17; as da Tenda, da Allpark e da Rossi de 09/2026, da safra de 07/12/2026, e as dos ITR 03/2025 v3, 06/2025 e 09/2025 da Ybyrá, dos dados abertos, com o mesmo tratamento do preparo (na Bioma, as 2.174 linhas têm o mesmo identificador nas duas fontes).
