# Depreciação zerada na demonstração do valor adicionado

A demonstração do valor adicionado traz o total das retenções (conta 7.04) e, abaixo dele, a depreciação, amortização e exaustão (7.04.01) e as outras retenções (7.04.02). Em alguns documentos o total tem valor e a depreciação vem zerada. Às vezes todas as contas de baixo vêm zeradas; às vezes o valor está em "Outras".

O motor lê a depreciação da 7.04.01. Com o zero, a depreciação de doze meses sai menor, zero ou errada para mais (quando o zero está no acumulado que se subtrai), e o EBITDA aproximado e o estimado saem errados com ela. A revisão do PR 235 achou o defeito na Biomm (019305), na DFP de 2021: total de −11.624 mil, depreciação zero, e o fluxo de caixa com os mesmos 11.624.

## A regra

Igual para todas as companhias, em cada janela em que a 7.04 tem valor e a 7.04.01 é zero:

1. **Qual é o valor.** Se "Outras" tem contas de baixo com nome de depreciação, amortização, exaustão ou mais valia, o valor é a soma delas. Se não tem, é o total das retenções.
2. **Com prova, corrige.** Se uma demonstração da companhia traz, na mesma janela, depreciação igual ao valor, a 7.04.01 o recebe. Serve o fluxo de caixa (uma linha, ou a soma das linhas de depreciação, amortização e exaustão) ou a 7.04.01 de outro documento ou da outra demonstração (consolidada ou individual). A diferença aceita é de 1%, ou R$ 2 mil (R$ 1 mil quando o valor é menor que R$ 10 mil).
3. **Sem prova na entrega, com o zero desmentido, esvazia.** O próprio quadro desmente o zero quando há conta de baixo com nome de depreciação, ou quando nenhuma outra retenção tem valor. A conta fica vazia, com causa, desde a entrega. Isso vale também quando a prova chega num documento posterior: o motor aceita uma regra por linha, e o valor certo está na linha do documento posterior.
4. **Nada desmente o zero, fica o publicado.** É o caso do valor em "Outras" sem conta com nome de depreciação e sem prova. Se a prova chega depois, a correção vale desde a entrega dela.

A CESP (002577) mostra por que ler as contas de baixo. No documento 131724, os nove meses de 2022 têm total de −299.771 mil: −307.980 de "Depreciação e amortização" e +8.209 de contratos futuros de energia. O fluxo de caixa confirma os 307.980. Os doze meses de setembro de 2023 são 404.119 + 292.849 − 307.980 = 388.988 mil. Sem a regra dos nove meses de 2022, sairiam 696.968.

Não servem de prova as linhas do fluxo de caixa que a definição do EBITDA deixa de fora: ágio, custo de captação, juros, despesas antecipadas e perda por valor recuperável. A depreciação entra negativa, como nas outras janelas da demonstração, também onde o documento publicou o total com o sinal trocado (BrasilAgro, 020036).

## O que entra

São 540 regras `DVA_DEPRECIATION_ZEROED_`, em 277 documentos de 65 companhias: 497 corrigem (172 no consolidado) e 43 esvaziam (7 no consolidado). Das que esvaziam, 15 têm a prova num documento posterior, onde a linha está certa ou é corrigida. Em outras duas (025747) a prova também é posterior, mas nada no quadro desmente o zero, e a correção vale desde ela. Outras 71 janelas ficam como publicadas, pelo item 4. O consolidado tem 31 companhias.

As que ficam vazias no consolidado sem prova nenhuma: CEB (014451), junho de 2020 (96654), com 29.339 mil no total e 4.212 em outro documento; CBD (014826), junho de 2016 (67309), com 371 milhões no total e 558 milhões no fluxo de caixa; e Prio (022187), março de 2019 (83785 e 93166), com 16.639 mil no total e 34.034 no fluxo de caixa. Com prova posterior: 018821, dezembro de 2011 (14776); Prio, março de 2018 (74261); e 022799, dezembro de 2021 (112664).

Na Alphaville (025275), individual, a mesma amortização se chama "mais valia" nas DFPs, e entra, e "ágio sobre investimento" nos ITRs, e não serve de prova: os trimestres ficam vazios.

`linhas.csv` traz as linhas das tabelas que o motor lê; `provas.csv`, as linhas que confirmam o valor.

## O efeito no motor

O motor rodou as 65 companhias com e sem as regras, nas duas visões (25/12/2026). Só mudam a depreciação, o EBITDA e as razões que o usam. Somando as duas visões, 3.250 células ganham valor, 576 trocam de valor e 125 ficam vazias.

As 518 células da depreciação do valor adicionado (trimestre e doze meses) que ganham ou trocam valor foram refeitas a partir dos quadros dos documentos, com as regras. Todas conferem. Na Bradespar (018724) e na BrasilAgro (020036, 09/2019 e 06/2020) os documentos dão mais de um valor possível para a mesma janela, e ali a conferência prova menos. Das 51 que ficam vazias, 48 estavam erradas, porque somavam ou subtraíam o zero. As outras três:

- **Bradespar (018724), segundo trimestre de 2011 (3 mil) e doze meses de 03/2012 (6 mil), na época.** Estavam certas por acaso. O ITR 03/2011 (7908) consolidava a parte da Vale, com 92.828 mil de depreciação lançados em "Outras". A companhia mudou o critério no ITR seguinte e passou a publicar 3 mil. Com o zero, a troca de critério não aparecia. Com o valor certo, o motor vê que os dois documentos não se somam e esvazia. O EBITDA de doze meses de 03/2012 (1.927.199 mil) fica vazio junto.
- **Prio (022187), doze meses de 06/2017 (51.747 mil), na época.** Fechava com a conta dos quadros, mas o semestre de 2017 está errado no documento: publica 127 mil, menos que os 12.715 do primeiro trimestre.

## O que fica de fora

- **O total também zerado.** Em 87 janelas do consolidado, de 13 companhias, a 7.04 e a 7.04.01 são zero e o fluxo de caixa traz depreciação. Aí o quadro não se desmente: a depreciação pode estar dentro do custo, em outra linha dele. Fica nas pendências.
- **A depreciação publicada positiva.** Em 196 linhas de 29 companhias a 7.04.01 não é zero, mas está com o sinal trocado (022519 em todas as DFPs, 020036 em 2019 e 2020). Somada aos trimestres negativos, erra os doze meses. Não é desta regra, e fica nas pendências.
- **A linha "Outras" (7.04.02)** não muda, também onde o valor foi reconhecido como depreciação. O motor não a lê.
- **Bancos e seguradoras** usam outra estrutura na 7.04 e não estão na base.

## Como refazer

```
python versionado/audits/depreciacao_zerada_20261225/gerar_regras.py
```

Sem argumento, confere que `regras_curadas.json` tem as regras que o script gera. Com `--gravar`, escreve.
