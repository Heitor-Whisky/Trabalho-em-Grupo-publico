# Contas que o próprio documento desmente (24/12/2026)

## O mecanismo

No formulário da CVM, cada demonstração é um quadro à parte, e a companhia digita o mesmo número em mais de um. O lucro aparece na demonstração do resultado (3.11) e também na mutação do patrimônio (5.05.01), no valor adicionado (7.08.04), na primeira linha do fluxo de caixa e na soma da parte dos sócios (3.11.01 e 3.11.02). Quando uma linha da demonstração do resultado é omitida, repetida ou digitada errada, o formulário soma o erro e só o lucro daquele quadro sai errado. Os outros quadros continuam certos.

Há mais dois erros do mesmo tipo:

- **Receita.** A companhia lança o custo ou a despesa de seguros como parcela negativa da receita (3.01). O lucro bruto não muda, mas a receita sai líquida do custo.
- **Caixa das operações.** O total (6.01) deixa de fora uma das parcelas dele.

O sinal trocado, em que o lucro erra pelo dobro de uma despesa, tem regra própria ([sinal trocado](../sinal_trocado_20261224/LEIA_ME.md)). Os cinco casos que ela ou o catálogo da v17 já cobrem não estão aqui.

## A decisão

O pesquisador escolheu em 24/12/2026 (cartão "Corrigir as contas que o próprio documento prova erradas?") **corrigir lucro, receita e caixa**: vale o que o documento prova. A regra é igual para todas as companhias:

- **Lucro:** o valor que ao menos dois outros quadros do mesmo documento repetem.
- **Receita:** a receita antes do custo que está dentro dela. O custo passa para a 3.02, e o lucro bruto fica igual.
- **Caixa das operações:** a soma das parcelas, quando só ela fecha a variação do caixa do período com os saldos inicial e final.

## O que a regra faz com as contas acima do lucro

Corrigir só o lucro abriria uma divergência com o lucro antes dos impostos, e os controles do motor esvaziariam o valor certo. Por isso cada caso também diz o que acontece com as contas acima dele (coluna `forma` de `casos_lucro.csv`):

| Forma | Quando | O que faz | Janelas |
| --- | --- | --- | ---: |
| `documento_anterior` | Outro documento já entregue traz a mesma janela com o lucro provado, e só muda a partir de uma conta | Corrige essa conta e os totais até o lucro | 36 |
| `documento_anterior_inteiro` | O mesmo, com mais de uma conta errada, a mesma receita e uma demonstração que fecha | Corrige todas as contas que mudam | 1 |
| `pelo_trimestre` | O acumulado até o trimestre anterior mais o trimestre isolado do próprio documento dá o lucro provado e a mesma receita | Corrige as contas em que a soma difere | 7 |
| `parcela_na_descontinuada` | A diferença é uma parcela que entrou na 3.10 sem ser operação descontinuada: a parte dos não controladores ou a reversão dos juros sobre o capital próprio | Corrige a 3.10 e o lucro | 12 |
| `soma_da_propria_demonstracao` | As operações continuadas (3.09) mais as descontinuadas (3.10) já dão o lucro provado | Corrige só o lucro | 1 |
| `antes_dos_impostos` | O fluxo de caixa do documento traz o lucro antes dos impostos certo | Corrige 3.07, 3.09 e 3.11 | 12 |
| `conta_sem_prova` | O documento prova o lucro, mas não diz qual conta acima dele está errada | Corrige o lucro. 3.07, 3.08, 3.09 e 3.10 ficam vazias, com causa. A 3.07 fica quando o fluxo de caixa a confirma | 59 |
| `lucro_de_outro_periodo` | Os outros quadros repetem um valor, mas ele é o lucro de outra janela da companhia (`repeticoes.csv`) | Nenhum dos dois números vale: da 3.07 ao lucro, tudo fica vazio, com causa | 2 |

Seis regras completam:

- **A divisão entre os sócios** que não soma o lucro certo é trocada pela da mutação do patrimônio, que tem uma coluna para cada parte. Sem ela, fica vazia (o comparativo do ITR 06/2026 da Vivara e a versão 1 de três ITR, da Equatorial e da Contax).
- **O EBIT e as contas acima dele** só são corrigidos quando outro documento mostra a linha. Se ele é posterior, a correção vale desde a entrega dele, como manda a regra da data da prova. São sete casos: Sansuy 2022, Ferrovia Centro-Atlântica 2024, BR Malls 09/2023 e 2023, Log-In 03/2022, Serena 2021 e Cury 03/2023.
- **O EBIT que nenhum documento confirma** fica como publicado, por decisão do pesquisador (cartão respondido em 25/12/2026, 00:08 UTC: "Manter o publicado"). São 48 janelas de 29 companhias, com `sem_prova` na coluna `ebit`. Nas demais, a coluna traz o documento que o confirma. Quem usar o EBIT dessas janelas deve saber que ele pode carregar o mesmo erro do lucro: onde dá para conferir, o publicado estava errado em 15 de 24 casos.
- **Quadros que ficaram no trimestre anterior.** Se o valor dos outros quadros é o acumulado do trimestre anterior, e a demonstração do resultado publicada fecha com ele mais o trimestre, vale a publicada. O gerador confere isso em `acumulado_anterior.csv` e para. Só a CCX 09/2011 cai nela.
- **Período reapresentado só na demonstração do resultado.** Se um documento posterior, pelo acumulado seguinte menos o trimestre, repete o lucro publicado, vale o publicado: a companhia reapresentou o período e não atualizou os outros quadros. O gerador confere em `acumulado_seguinte.csv` e para. Só a Bombril 03/2016 cai nela.
- **Diferença menor que 1% do lucro**, sem prova de qual conta errou, fica como publicada. Corrigir trocaria um erro pequeno por quatro contas vazias. A Rossi 09/2023 e a Dasa 2024 estão nesse grupo e têm um documento posterior com o lucro certo.

O valor publicado continua guardado. A correção do lucro, da receita e do caixa vale desde a entrega do documento.

## A segunda leitura, pedida pela revisão

A primeira busca deixava de fora a companhia sem minoritários em que só a 3.11.01 traz o lucro certo, e contava como testemunha a favor o fluxo de caixa que abre pelo lucro antes dos impostos. Sem esses dois filtros, a revisão independente achou mais 93 janelas com diferença de 1% ou mais. Foram lidas uma a uma: 34 têm prova e entraram, com mais três janelas de outros documentos das mesmas companhias, e as outras 59 estão em `lidos_e_mantidos.csv`, com o motivo, junto com as duas da Dexxos. A regra que as separa é a mesma para todas:

- **Sem minoritários, a soma dos sócios repete o lucro e não é outra prova.** Vale o que os outros dois quadros dizem.
- **Com minoritários, a soma dos sócios que repete o lucro publicado é prova a favor dele.** São dois quadros contra dois, e o número fica.
- **A mutação do patrimônio pode trocar as colunas.** Na DFP 2010 da Dexxos (6250), ela e o fluxo de caixa trazem −24.696, e a demonstração do resultado, −19.356. O publicado é o total: é a soma das próprias contas, e o valor adicionado mostra que os 5.340 de diferença são o lucro dos minoritários. O −24.696 é a parte dos controladores. Fica como publicado, e 2009 também.
- **Quando só a parte dos minoritários difere,** o publicado também fica. Na JHSF 06/2023, por exemplo, o documento seguinte traz a parte deles que fecha o lucro publicado.

Entre os que entraram estão Boa Vista 06/2023 (de 70.083 para 103.323), Terra Santa 2021 (de 38.024 para 20.757), Helbor 2018 (de −340.931 para −408.181), Altona 06/2024 (de 31.432 para 25.918), Ourofino 03/2024 (de 18.399 para 12.849) e Melhoramentos 09/2026 (de −13.359 para −54.320).

## Os maiores casos do próprio período (R$ mil)

| Companhia | Documento | Publicado | Provado | A causa, quando se vê |
| --- | --- | ---: | ---: | --- |
| Agrogalaxy | ITR 03/2023, 126315 | 101.285 | −36.226 | o resultado financeiro ficou zerado |
| Smiles | ITR 06/2020, 95060 | 155.718 | 55.902 | a coluna do semestre inteira |
| Natura | DFP 2021, 112373 | 1.139.239 | 1.040.689 | a operação descontinuada ficou de fora |
| Contax | ITR 03/2024, 139103 | −21.390 | 129.515 | a operação descontinuada ficou de fora |
| Valid | ITR 09/2022, 121442 | 78.103 | 664 | a operação descontinuada ficou de fora |
| Valid, comparativo dos nove meses de 2021 | ITR 09/2022, 121442 | 48.337 | 31.772 | o mesmo |
| Valid | DFP 2022, 124198 | 36.503 | 15.503 | a reversão dos juros sobre o capital próprio entrou na 3.10 |
| Equatorial | ITR 09/2011, 12311 | 126.089 | 195.582 | a parte dos não controladores entrou na 3.10 |
| Helbor | DFP 2019, 92138 | −104.194 | −88.818 | o mesmo |
| Log-In | ITR 03/2022, 114707 | 88.437 | 60.299 | conta entre o lucro bruto e o EBIT |
| Vittia | ITR 03/2022, 114792 | 37.690 | 15.581 | o resultado financeiro |
| Ferrovia Centro-Atlântica | DFP 2024, 145792 | 236.558 | 263.558 | 27.000 a menos nas outras despesas |

Receita: oito ITR da Hapvida, de 2023 a 2026, e a versão 1 do de 06/2024 (despesa de seguros), e o ITR 06/2021 da Vivara, repetido no comparativo do ITR 06/2022 (custo das mercadorias). Caixa: ITR 09/2022 da Agrogalaxy (122098), de −295.186 para −416.439.

## O efeito na Base 3.0

Refazendo os doze meses com a conta que reproduz o valor da base, mudam 61 das 11.704 formações, de 22 companhias: lucro em 51, receita em 8 e caixa em 2. Essa conta é da primeira busca, sem as 37 janelas da segunda. As diferenças menores que 1% do lucro estão nela e não são corrigidas aqui; elas mudam o ROA em 0,2 ponto ou menos. O motor com e sem as regras é a medida final.

## O que fica de fora

São 28 janelas, com o motivo em `casos_lucro.csv` (coluna `motivo_fora`):

- **10 com diferença menor que 1% do lucro** e sem a conta provada.
- **3 com a demonstração do resultado toda zerada.** É outro defeito, o do quadro sem apresentação. A Fica 09/2026 (162709) é a única do próprio período.
- **2 da PRIO Forte, 03/2024 (142299 e 147791).** Dois quadros trazem 263.751, e o documento seguinte publica 274.144. Falta ler no RAD.
- **2 da Sergen (50959 e 50961)**, em que o catálogo da v17 já tem regra de escala na mesma linha. Duas regras na mesma linha viram conflito.
- **1 da Bombril, 03/2016 no comparativo do ITR 03/2017 (65799).** A mutação e o valor adicionado repetem o número antigo, 20.752. A demonstração do resultado traz −23.795, e o ITR 06/2017 (67900) confirma: −50.640 no semestre menos −26.847 no trimestre. O ano de 2016 também foi reapresentado, de 59.068 para −26.818 (74077).
- **1 da CCX, 09/2011 (12721).** Os outros quadros trazem −17, que é o lucro do semestre, sem atualizar. A demonstração do resultado fecha com ele mais o trimestre (−17 menos 16 dá −33), e o ITR 09/2012 repete −33. Vale a publicada.
- **1 da Automob (141876)**, que já está vazia: as tabelas trazem dois valores para a conta.
- **8 em que a coluna inteira é de outro período**, corrigidas em [outra pasta](../colunas_de_outro_periodo_20261224/LEIA_ME.md).

Outros limites:

- **Versões substituídas.** Os dados abertos só trazem a última versão, e a v17 lê também a anterior em 13 dos documentos. Elas foram lidas à parte: sete têm o mesmo erro no lucro, e uma, na receita, e entram aqui. Ficam como publicadas a DFP 2022 v1 da Valid (123969, no próprio ano) e a DFP 2010 v1 da Dexxos (6245), em que só um quadro traz o lucro certo. A correção delas começa na versão 2. As outras versões substituídas estão na seção abaixo.
- **Coluna inteira de outro período.** Em oito janelas (Afluente 09/2014, CEG 09/2024, Auren 03/2021, Tecblu 09/2016, Smiles 06/2020, Vivara 06/2025 e Correa Ribeiro 09/2015, em dois documentos), a coluna errada alcança também a receita e o EBIT. Elas são corrigidas inteiras em [colunas de outro período](../colunas_de_outro_periodo_20261224/LEIA_ME.md).
- **O trimestre isolado** não tem fluxo de caixa nem valor adicionado, e quase nunca dois quadros que provem o lucro. A busca só olhou o acumulado.
- **Kepler Weber, comparativo de 9M25 no ITR 09/2026 (162281).** O sinal trocado o recusou por R$ 214 mil de diferença no fluxo de caixa. Aqui ele entra, porque a mutação do patrimônio e o valor adicionado trazem o mesmo lucro do documento original (91.518).
- **A individual de quem também publica o consolidado** não é corrigida, porque a base usa o consolidado. Em 96 janelas, de 87 documentos e 62 companhias, o valor adicionado e a mutação da individual concordam entre si e diferem 1% ou mais da demonstração do resultado (`individual_desmentido_com_consolidado.csv`). Elas não foram lidas caso a caso: são suspeitas, não erro provado. A individual desses documentos não serve de prova da divisão entre os sócios, no documento inteiro e não só na janela da lista, porque o trimestre do mesmo ITR costuma ter o mesmo erro. Na Valid 121442, a individual traz 77.132 nos nove meses, e os outros dois quadros, −307.
- **Erro repetido em todos os quadros** não aparece nesta busca.

## As versões que a companhia depois substituiu (25/12/2026)

A base usa, em cada data de formação, o documento mais novo já entregue. A versão 1 conta enquanto a 2 não chega. Os dados abertos não a trazem, e por isso a primeira busca não a via. A revisão achou o caso da Cobrasma: a DFP 2021 v1 (113359) para no resultado operacional, com lucro de R$ 403 mil, e a versão 2, com prejuízo de R$ 2.977.241 mil, só veio um ano depois.

A busca foi refeita nas 3.903 versões substituídas das tabelas da v17, de 410 companhias:

| Passo | Documentos |
| --- | ---: |
| O lucro difere 1% ou mais do que outros quadros do documento trazem, sem regra | 61 |
| Eram o documento mais novo em alguma data de formação (fim de trimestre) | 18 |
| Entram aqui | 5 |
| Entram em [colunas de outro período](../colunas_de_outro_periodo_20261224/LEIA_ME.md), porque a coluna inteira está errada | 4 |
| Lidos e mantidos | 9 |

| Companhia | Documento | Janela | Publicado (R$ mil) | Provado | Era o mais novo em |
| --- | --- | --- | ---: | ---: | --- |
| Cobrasma | DFP 2021 v1, 113359 | 2021 | 403 | −2.977.241 | 03/2022 a 12/2022 |
| Whirlpool | DFP 2023 v1, 135157 | 2023 | 854.075 | 254.064 | 03/2024 |
| Whirlpool | DFP 2023 v1, 135157 | 2022 | 1.536.144 | 418.695 | 03/2024 |
| Estrela | DFP 2021 v1, 113050 | 2021 | −28.449 | −4.313 | 03/2022 |
| Sondotécnica | DFP 2011 v1, 15872 | 2011 | 6.278 | 9.778 | 03/2012 a 03/2013 |
| Sondotécnica | DFP 2012 v1, 25773 | 2012 | 99.890 | 103.390 | 03/2013 |
| Sondotécnica | DFP 2012 v1, 25773 | 2011 | 6.278 | 9.778 | 03/2013 |

A versão seguinte repete o valor provado em todos eles. Ela só confirma a leitura: a prova é do próprio documento, e a correção vale desde a entrega dele. As contas entre o resultado operacional e o lucro ficam vazias, e o resultado operacional fica como publicado, como nos outros casos.

**A individual como prova.** As tabelas não trazem a mutação do patrimônio das versões substituídas. O lucro da demonstração individual é a parte dos controladores. Somado à parte dos não controladores, do valor adicionado ou da 3.11.02, ele é mais um quadro que diz o lucro total, e só conta quando há não controladores. Sem a mutação, a divisão entre os sócios vem dele e do valor adicionado, se os dois somam o lucro provado. Nenhuma regra anterior muda de valor com isso.

**Lidos e mantidos.** Na maioria a companhia manteve a demonstração do resultado na versão seguinte: CCX (72877, 81711 e 93656), Ecorodovias (95140), International Meal (151433), Vulcabras (53997 e 63120) e Inepar (6161 e 25694).

## Os arquivos

- `casos_lucro.csv`, `casos_receita.csv`, `casos_caixa.csv`: uma linha por janela, com o valor publicado, o provado e a forma da correção.
- `lidos_e_mantidos.csv`: as janelas da segunda leitura que ficam como publicadas, com o motivo.
- `repeticoes.csv`: os lucros provados que repetem o de outra janela da companhia, com a leitura de cada um. O gerador para numa repetição que não foi lida.
- `acumulado_anterior.csv`: nos nove meses e semestres em que os dados abertos trazem as duas parcelas, o lucro do trimestre isolado do documento e o acumulado até o trimestre anterior, de cada documento já entregue.
- `acumulado_seguinte.csv`: o acumulado seguinte e o trimestre dele nos documentos posteriores.
- `linhas.csv`: as linhas das tabelas que o motor lê, copiadas da v17 (as duas versões, quando ela lê as duas) e, em 162281, 162661, 162698 e 162730, da safra de 07/12/2026. As das cinco versões substituídas de 25/12 trazem a demonstração do resultado, o valor adicionado, a primeira linha do fluxo de caixa e o lucro da individual.
- `vizinhos.csv`: a demonstração do resultado de outro documento da companhia para a mesma janela, dos dados abertos da CVM.
- `gerar_regras.py`: confere cada prova e escreve as regras `STATEMENT_PROOF_` em `versionado/live/regras_curadas.json`.

## Conferir

```
python versionado/audits/erros_de_conta_20261224/gerar_regras.py
```

Sem `--gravar`, só confere que as regras do arquivo são as que saem das linhas. `tests/test_erros_de_conta.py` faz o mesmo e passa as linhas pelos controles do motor, com a política da v17: o valor provado sai disponível em todas as janelas.
