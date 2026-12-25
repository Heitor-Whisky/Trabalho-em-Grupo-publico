# Depreciação positiva ou omitida na demonstração do valor adicionado

A demonstração do valor adicionado mostra a riqueza que a companhia criou. A depreciação (7.04.01) entra nela como redução, com sinal negativo. O motor lê ali a depreciação de cada período e soma os trimestres para chegar aos doze meses.

Dois defeitos sobraram da [depreciação zerada](../depreciacao_zerada_20261225/LEIA_ME.md):

- **Sinal trocado.** A companhia digitou a depreciação positiva. Somada a trimestres negativos, ela diminui os doze meses, ou os deixa com o sinal errado.
- **Omitida.** A depreciação e o total das retenções (7.04) vêm zerados, mas o fluxo de caixa do mesmo documento traz depreciação.

## A regra

É aplicação da decisão "Corrigir com prova, esvaziar sem prova" (pesquisador, 25/12/2026), igual para todas as companhias. A diferença aceita é a da regra anterior: 1%, ou R$ 2 mil.

**Sinal trocado (`DVA_DEPRECIATION_SIGN_`).** O valor passa a negativo quando outra linha já entregue confirma quanto é: a depreciação do fluxo de caixa (uma linha ou a soma delas), ou a do valor adicionado de outro documento ou da outra demonstração. Sem confirmação na entrega, a conta fica vazia, porque o sinal positivo já mostra que ela está errada.

**Omitida.** Três casos (`DVA_DEPRECIATION_OMITTED_`):

1. Outro documento traz a depreciação da mesma janela, igual à do fluxo de caixa: vale ela, desde a entrega da prova.
2. O mesmo valor do fluxo de caixa (R$ 100 mil ou mais) está entre os insumos do quadro (7.02): a companhia lançou a depreciação como custo. A conta recebe o valor, e os insumos não mudam, porque o motor não os lê.
3. O quadro inteiro vem em branco: o zero é falta de preenchimento, e a conta fica vazia.

Fora desses casos, fica o publicado. Só o fluxo de caixa não basta: a depreciação pode estar dentro do custo, e o quadro não se desmente.

## O que entra

| | Corrigem | Esvaziam | Documentos | Companhias |
| --- | ---: | ---: | ---: | ---: |
| Sinal trocado | 135 (89 no consolidado) | 59 (18) | 118 | 29 |
| Omitida | 70 (32) | 87 (9) | 91 | 15 |

São 351 regras, em 206 documentos. O maior caso de sinal é a Technos (022519), nas DFPs. O de omissão no consolidado é a São Carlos (013781): em 2016, os 43.701 mil de depreciação estão na 7.02.01.

## O que fica de fora

São 187 janelas com o zero publicado e nenhuma prova além do fluxo de caixa, 42 delas no consolidado: São Carlos (18), Atom (015423, 8), BR Properties (019925, 7), AES Elpa (019313, 5), Padtec (018414, 2), Sergen (010596, 1) e Mitre (024902, 1). Quem usar a depreciação do valor adicionado delas deve saber que o zero pode ser omissão. O EBITDA dessas companhias já pode vir da depreciação do fluxo de caixa.

## Como refazer

```
python versionado/audits/depreciacao_sinal_e_omitida_20261225/gerar_regras.py
```

Sem argumento, confere. Com `--gravar`, escreve. `linhas.csv` traz as contas do valor adicionado, e `provas.csv`, as linhas que dizem quanto é a depreciação. `buscar.py` faz os dois a partir das tabelas liberadas e dos dados abertos.
