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
| `documento_anterior` | Outro documento já entregue traz a mesma janela com o lucro provado, e só muda a partir de uma conta | Corrige essa conta e os totais até o lucro | 25 |
| `parcela_na_descontinuada` | A diferença é uma parcela que entrou na 3.10 sem ser operação descontinuada: a parte dos não controladores ou a reversão dos juros sobre o capital próprio | Corrige a 3.10 e o lucro | 10 |
| `antes_dos_impostos` | O fluxo de caixa do documento traz o lucro antes dos impostos certo | Corrige 3.07, 3.09 e 3.11 | 8 |
| `conta_sem_prova` | O documento prova o lucro, mas não diz qual conta acima dele está errada | Corrige o lucro. 3.07, 3.08, 3.09 e 3.10 ficam vazias, com causa | 53 |

Três regras completam:

- **A divisão entre os sócios** que não soma o lucro certo é trocada pela da mutação do patrimônio, que tem uma coluna para cada parte. Sem ela, fica vazia (o comparativo do ITR 06/2026 da Vivara e a versão 1 de três ITR, da Equatorial e da Contax).
- **O EBIT e as contas acima dele** só são corrigidos quando outro documento mostra a linha. Se ele é posterior, a correção vale desde a entrega dele, como manda a regra da data da prova. São sete casos: Sansuy 2022, Ferrovia Centro-Atlântica 2024, BR Malls 09/2023 e 2023, Log-In 03/2022, Serena 2021 e Cury 03/2023.
- **Diferença menor que 1% do lucro**, sem prova de qual conta errou, fica como publicada. Corrigir trocaria um erro pequeno por quatro contas vazias.

O valor publicado continua guardado. A correção do lucro, da receita e do caixa vale desde a entrega do documento.

## Os maiores casos do próprio período (R$ mil)

| Companhia | Documento | Publicado | Provado | A causa, quando se vê |
| --- | --- | ---: | ---: | --- |
| Agrogalaxy | ITR 03/2023, 126315 | 101.285 | −36.226 | o resultado financeiro ficou zerado |
| Smiles | ITR 06/2020, 95060 | 155.718 | 55.902 | a coluna do semestre inteira |
| Natura | DFP 2021, 112373 | 1.139.239 | 1.040.689 | a operação descontinuada ficou de fora |
| Contax | ITR 03/2024, 139103 | −21.390 | 129.515 | a operação descontinuada ficou de fora |
| Valid | ITR 09/2022, 121442 | 78.103 | 664 | a operação descontinuada ficou de fora |
| Valid | DFP 2022, 124198 | 36.503 | 15.503 | a reversão dos juros sobre o capital próprio entrou na 3.10 |
| Equatorial | ITR 09/2011, 12311 | 126.089 | 195.582 | a parte dos não controladores entrou na 3.10 |
| Helbor | DFP 2019, 92138 | −104.194 | −88.818 | o mesmo |
| Log-In | ITR 03/2022, 114707 | 88.437 | 60.299 | conta entre o lucro bruto e o EBIT |
| Vittia | ITR 03/2022, 114792 | 37.690 | 15.581 | o resultado financeiro |
| Ferrovia Centro-Atlântica | DFP 2024, 145792 | 236.558 | 263.558 | 27.000 a menos nas outras despesas |

Receita: oito ITR da Hapvida, de 2023 a 2026, e a versão 1 do de 06/2024 (despesa de seguros), e o ITR 06/2021 da Vivara, repetido no comparativo do ITR 06/2022 (custo das mercadorias). Caixa: ITR 09/2022 da Agrogalaxy (122098), de −295.186 para −416.439.

## O efeito na Base 3.0

Refazendo os doze meses com a conta que reproduz o valor da base, mudam 61 das 11.704 formações, de 22 companhias: lucro em 51, receita em 8 e caixa em 2. As diferenças menores que 1% do lucro estão nessa conta e não são corrigidas aqui; elas mudam o ROA em 0,2 ponto ou menos. O motor com e sem as regras é a medida final.

## O que fica de fora

São 18 janelas, com o motivo em `casos_lucro.csv` (coluna `motivo_fora`):

- **10 com diferença menor que 1% do lucro** e sem a conta provada.
- **3 com a demonstração do resultado toda zerada.** É outro defeito, o do quadro sem apresentação. A Fica 09/2026 (162709) é a única do próprio período.
- **2 da PRIO Forte, 03/2024 (142299 e 147791).** Dois quadros trazem 263.751, e o documento seguinte publica 274.144. Falta ler no RAD.
- **2 da Sergen (50959 e 50961)**, em que o catálogo da v17 já tem regra de escala na mesma linha. Duas regras na mesma linha viram conflito.
- **1 da Automob (141876)**, que já está vazia: as tabelas trazem dois valores para a conta.

Outros limites:

- **Versões substituídas.** Os dados abertos só trazem a última versão, e a v17 lê também a anterior em 13 dos documentos. Elas foram lidas à parte: sete têm o mesmo erro no lucro, e uma, na receita, e entram aqui. Ficam como publicadas a DFP 2022 v1 da Valid (123969, no próprio ano), a DFP 2011 v1 da Sondotécnica (15872) e a DFP 2010 v1 da Dexxos (6245), em que só um quadro traz o lucro certo. A correção delas começa na versão 2.
- **Coluna inteira de outro período.** Em Afluente 09/2014, CEG 09/2024, Auren 03/2021, Tecblu 09/2016 e Smiles 06/2020, a coluna errada alcança também a receita e o EBIT. O documento só prova o lucro. As outras contas ficam como publicadas.
- **O trimestre isolado** não tem fluxo de caixa nem valor adicionado, e quase nunca dois quadros que provem o lucro. A busca só olhou o acumulado.
- **Kepler Weber, comparativo de 9M25 no ITR 09/2026 (162281).** O sinal trocado o recusou por R$ 214 mil de diferença no fluxo de caixa. Aqui ele entra, porque a mutação do patrimônio e o valor adicionado trazem o mesmo lucro do documento original (91.518).
- **Erro repetido em todos os quadros** não aparece nesta busca.

## Os arquivos

- `casos_lucro.csv`, `casos_receita.csv`, `casos_caixa.csv`: uma linha por janela, com o valor publicado, o provado e a forma da correção.
- `linhas.csv`: as linhas das tabelas que o motor lê, copiadas da v17 (as duas versões, quando ela lê as duas) e, em 162281, 162661 e 162698, da safra de 07/12/2026.
- `vizinhos.csv`: a demonstração do resultado de outro documento da companhia para a mesma janela, dos dados abertos da CVM.
- `gerar_regras.py`: confere cada prova e escreve as regras `STATEMENT_PROOF_` em `versionado/live/regras_curadas.json`.

## Conferir

```
python versionado/audits/erros_de_conta_20261224/gerar_regras.py
```

Sem `--gravar`, só confere que as regras do arquivo são as que saem das linhas. `tests/test_erros_de_conta.py` faz o mesmo e passa as linhas pelos controles do motor, com a política da v17: o valor provado sai disponível em todas as janelas.
