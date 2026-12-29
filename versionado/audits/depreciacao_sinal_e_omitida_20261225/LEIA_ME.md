# Depreciação positiva ou omitida na demonstração do valor adicionado

A demonstração do valor adicionado mostra a riqueza que a companhia criou. A depreciação (7.04.01) entra nela como redução, com sinal negativo. O motor lê ali a depreciação de cada período e soma os trimestres para chegar aos doze meses.

Dois defeitos sobraram da [depreciação zerada](../depreciacao_zerada_20261225/LEIA_ME.md):

- **Sinal trocado.** A companhia digitou a depreciação positiva. Somada a trimestres negativos, ela diminui os doze meses, ou os deixa com o sinal errado.
- **Omitida.** A depreciação e o total das retenções (7.04) vêm zerados, mas o fluxo de caixa do mesmo documento traz depreciação.

## A regra

É aplicação da decisão "Corrigir com prova, esvaziar sem prova" (pesquisador, 25/12/2026), igual para todas as companhias. A diferença aceita é a da regra anterior: 1%, ou R$ 2 mil.

**Sinal trocado (`DVA_DEPRECIATION_SIGN_`).** O valor passa a negativo quando outra linha já entregue confirma quanto é: a depreciação do fluxo de caixa (uma linha ou a soma delas), ou a do valor adicionado de outro documento ou da outra demonstração. Sem confirmação na entrega, a conta fica vazia, porque o sinal positivo já mostra que ela está errada.

**Omitida.** Cinco casos (`DVA_DEPRECIATION_OMITTED_`), nesta ordem:

1. O mesmo valor do fluxo de caixa (R$ 100 mil ou mais) está entre os insumos do quadro (7.02): a companhia lançou a depreciação como custo. A conta recebe o valor desde a entrega do documento, e os insumos não mudam, porque o motor não os lê.
2. Outro documento traz a depreciação da mesma janela, igual à do fluxo de caixa: vale ela, desde a entrega da prova.
3. O quadro inteiro vem em branco: o zero é falta de preenchimento, e a conta fica vazia.
4. A depreciação está dentro de um custo maior, e uma de duas contas mostra isso:
   - a conta de insumos menos a depreciação do fluxo de caixa é igual ao custo de venda que a companhia mostra à parte (3.02.xx da demonstração do resultado ou 7.02.xx.xx do valor adicionado), no mesmo ano, no próprio documento ou em outro já entregue;
   - ou essa diferença é a mesma em outra janela acumulada do mesmo ano, e entre as duas só a depreciação cresceu.

   Vale a do fluxo de caixa, desde a entrega. Se o par só é entregue depois, a conta fica vazia, para o zero não entrar nos doze meses da visão da época.
5. Sem nenhuma dessas provas, mas a até um ano de uma janela em que a depreciação está nos insumos: a conta fica vazia. O zero dela, somado às vizinhas corrigidas, daria doze meses errados.

Fora desses casos, fica o publicado. Só o fluxo de caixa não basta: a depreciação pode estar dentro do custo, e o quadro não se desmente.

## O que entra

| | Corrigem | Esvaziam | Documentos | Companhias |
| --- | ---: | ---: | ---: | ---: |
| Sinal trocado | 135 (89 no consolidado) | 59 (18) | 118 | 29 |
| Omitida | 94 (43) | 96 (16) | 93 | 15 |

São 384 regras, em 208 documentos. O maior caso de sinal é a Technos (022519), nas DFPs. O de omissão no consolidado é a São Carlos (013781): em 2016, os 43.701 mil de depreciação estão na 7.02.01.

Os casos 4 e 5 só alcançam a São Carlos. No consolidado, a 7.02.01 menos a depreciação dá 17.168 mil no semestre e nos nove meses de 2010, 119.557 nos de 2012, e 44.548 no trimestre, no semestre e nos nove meses de 2013. Os semestres de 2015, 2016 e 2017 do consolidado não têm prova e ficam vazios. Os doze meses de 06/2012, que sairiam 12.658, passam a 26.179, e os de 09/2012, de 6.426 a 26.726.

O resto do custo é, em geral, o dos imóveis vendidos. Os 17.168 estão na 7.02.04.01 da DFP 2010 (5645), entregue antes do ITR do semestre. Os 44.548 estão na 3.02.01 da demonstração do resultado do próprio 1T13 (27249). Na individual, a mesma prova corrige o 1T10 (7390) e o semestre de 2015 do 58622; o 49523 é anterior a ela.

O semestre de 2012 do 20113, de 06/08/2012, só tem a prova em 05/11/2012, com os nove meses, e fica vazio nas duas demonstrações. A visão reapresentada usa o 30230 e não perde nada. No consolidado do semestre de 2015, a própria companhia separa a depreciação no comparativo do 60467, de 08/11/2016, depois da entrega dos dois documentos dessa janela.

## O que fica de fora

São 154 janelas com o zero publicado e nenhuma prova além do fluxo de caixa, 24 delas no consolidado: Atom (015423, 8), BR Properties (019925, 7), AES Elpa (019313, 5), Padtec (018414, 2), Sergen (010596, 1) e Mitre (024902, 1). Na BR Properties, as contas de insumos não têm custo que possa conter a depreciação, ou não há segunda janela do mesmo ano para comparar. Quem usar a depreciação do valor adicionado delas deve saber que o zero pode ser omissão. O EBITDA dessas companhias já pode vir da depreciação do fluxo de caixa.

## Como refazer

```
python versionado/audits/depreciacao_sinal_e_omitida_20261225/gerar_regras.py
```

Sem argumento, confere. Com `--gravar`, escreve. `linhas.csv` traz as contas do valor adicionado, e `provas.csv`, as linhas que dizem quanto é a depreciação, e `restos.csv`, os custos mostrados à parte. `buscar.py` faz os três a partir das tabelas liberadas e dos dados abertos.
