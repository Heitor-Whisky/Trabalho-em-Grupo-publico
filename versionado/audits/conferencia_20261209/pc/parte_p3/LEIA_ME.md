# Parte P3: quantidades da Kroton (017973, 2012-12 a 2013-02) e da 008672 (2018-02)

Feita em 10/12/2026 no PC, só com dados abertos já baixados: FRE da CVM (`C:/motor_execucoes/fre_capital_20261207`), IPE 2012 e 2018 (parte O3),
COTAHIST 2012, 2013 e 2018. Nenhum pedido a rad.cvm.gov.br. Nada foi gravado no motor nem em `data/live`.
Scripts: `scripts/p3_1_quantidades.py.txt` (proposta) e `scripts/p3_2_vizinhas.py.txt` (achado fora do pedido).

## O mecanismo, em português simples

**Kroton.** Na AGE de 30/11/2012 (ata no IPE, entregue no mesmo dia) a companhia entrou no Novo Mercado: todas as PN viraram ON e, junto, as ações
foram grupadas 7 para 1. O FRE conta 364.549.255 ON + 575.914.320 PN antes e **134.351.938 ON e zero PN** depois (FRE 37087, tabelas
`capital_social` e `capital_social_desdobramento`). A tesouraria era de 1.322.536 units no começo de 2012 e terminou o ano com **385.999**; o FRE
seguinte (47644) abre 2013 com 385.999 *ações ordinárias*, o que confirma que cada unit (1 ON + 6 PN) virou 1 ON.

A linha da tabela continua lendo o FRE 18078 (publicado em 21/05/2012): aplicou o grupamento só à ON (354.109.722 / 7 = 50.587.103) e manteve
482.350.233 PN, que não existem mais. A PN fica com o último preço da KROT4, R$ 5,12 de 30/11/2012 (a KROT4 não negocia depois disso). Resultado:
a parte ON está com 1/7 das ações que deveria e a PN fantasma soma R$ 2,47 bi.

**008672 (Jereissati, MLFT).** Na AGE de 18/01/2018 (Fato Relevante e atas no IPE 2018) todas as PN viraram ON, 1 PN para 0,9 ON. O FRE 2018
(83422) traz o capital emitido aprovado nessa data: **87.889.174 ON e zero PN**, tesouraria zerada no fim de 2017. A MLFT4 negocia pela última
vez em 31/01/2018 a R$ 22,85. Em fevereiro a linha ainda tem 38.577.000 ON a R$ 25,00 e 54.794.000 PN a R$ 21,98.

Sobre os 21,98: a PN não negocia em fevereiro, e o preço que a linha carrega não é o último da B3 (22,85). Com a quantidade certa a PN some, e a
diferença de preço deixa de importar; por isso a proposta corrige a quantidade e não o preço.

## Quantidade certa e efeito no valor (iguais na v15.3 e na 2.24 bruta)

Regra da parte O2: depois = antes + soma de (q_documento − q_linha) × p_classe_da_linha; antes = `me_documental`.

| companhia | mês | linha (ON / PN) | documento (ON / PN) | antes (R$) | depois (R$) | variação |
|---|---|---|---|---:|---:|---:|
| 017973 | 2012-12 | 50.587.103 / 482.350.233 | 133.965.939 / 0 | 4.809.286.713 | 6.195.924.679 | +28,83% |
| 017973 | 2013-01 | 50.587.103 / 482.350.233 | 133.965.939 / 0 | 4.943.342.537 | 6.550.934.417 | +32,52% |
| 017973 | 2013-02 | 50.587.103 / 482.350.233 | 133.965.939 / 0 | 5.090.045.136 | 6.939.435.640 | +36,33% |
| 008672 | 2018-02 | 38.577.000 / 54.794.000 | 87.889.174 / 0 | 2.168.797.120 | 2.197.229.350 | +1,31% |

A ON da Kroton é 134.351.938 emitidas menos 385.999 em tesouraria. Para jan e fev/2013 a tesouraria é a do fim de 2012: o FRE só traz o total do
ano de 2013 (+987.342 compradas, −1.050.397 vendidas, 322.944 no fim). Pelo tamanho, a dúvida é de até 0,8% do valor.

**Classificação: erro provado, material (todas acima de 0,01%).** As 4 linhas estão em `erro_provado_proposto_p3.csv`, no formato do
`erro_provado.csv`, camada `conferencia_p3_20261210`, com documento e sha256 dos zips. Passaram no validador do master (`validar_erro_provado`),
sozinhas e somadas ao registro atual, e nenhuma delas está no registro hoje. Nada foi aplicado.

Ponto para a decisão: o número exato (134.351.938) vem de FRE entregue depois do mês (a CVM só guarda a última versão de cada FRE nos dados abertos).
O que já estava público no mês é a ata da AGE de 30/11/2012, com a razão de troca. Na variante contemporânea isso é um uso de documento posterior,
como em outras linhas do registro.

## Achado fora do pedido: as vizinhas da Kroton (só medidas, sem proposta)

Em `vizinhas_kroton.json`. As mesmas linhas leem o FRE 18078:

- **2013-03 e 2013-04:** a linha tem 101.174.206 ON e as 482.350.233 PN fantasmas, agora sem preço próprio. A PN leva o preço da ON (R$ 25,95 e
  R$ 28,00), então o valor sobe para R$ 15,1 bi e R$ 16,3 bi. Pelo documento (desdobramento 2 para 1 em 05/03/2013: 268.703.876 ON) são cerca de
  R$ 7,0 bi e R$ 7,5 bi: **cerca de −54%**. Essas linhas estão na base inteira, não só nesta conferência. Não fiz proposta porque a tesouraria do mês
  não tem documento; a faixa vai de −53,95% a −54,08%.
- **2012-10 e 2012-11:** o FRE mostra o capital aprovado em 28/09/2012 com 364.549.255 ON e 575.914.320 PN, contra 354.109.722 e 482.350.233 na
  linha: cerca de **+12,5%**. Não fecha com o aumento de 28/09/2012 sozinho (355.089.922 + 13.877.460 ≠ 364.549.255), então falta entender o
  caminho antes de propor.

## Arquivos

- `erro_provado_proposto_p3.csv`: as 4 linhas propostas.
- `p3_resultado.json`: os números por tabela (v15.3 e 2.24 bruta).
- `vizinhas_kroton.json`: as 4 vizinhas.
