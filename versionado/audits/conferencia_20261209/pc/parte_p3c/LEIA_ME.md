# Parte P3c: Kroton (017973) em 2012-03 e 2012-04

Feita em 10/12/2026 no PC, por `python -m marketdata conferir --esperar --teto 4`. O pico foi de 0,31 GB e a coleta dos FREs seguiu rodando.
Usei só o que já estava no PC e não fiz nenhum pedido ao RAD. Validei com o leitor do master 913989a. Nada foi aplicado e nada foi apagado.
Script: `scripts/p3c_1_kroton_2012_03.py.txt`.

## Onde está o documento contemporâneo

- **IPE 2012.** No PC só temos o índice, sem o conteúdo das atas. Ele mostra a ata do conselho e o aviso aos acionistas de 05/03/2012
  ("Homologação do aumento do capital social"), mas não a quantidade de ações.
- **ITR 2012 (dados abertos).** Não traz a composição do capital.
- **FRE dos dados abertos.** Só guarda a última versão do FRE ref 2011, a 18078 (v24), entregue em 21/05/2012.
- **As versões anteriores do FRE ref 2011 que a coleta do RAD já trouxe** (`C:/motor_execucoes/fre_versoes_rad_20261207`, com índice, trechos e o
  sha256 de cada pacote) resolvem a questão:

| versão | ID | entregue | coletada | capital emitido que ela traz |
|---:|---:|---|---|---|
| 17 | 13799 | 2012-01-13 | não | — |
| 18 | 13980 | 2012-01-27 | não | — |
| 19 | 13982 | 2012-01-27 | sim | 2010-09-24: 234.113.715 ON e 232.125.907 PN |
| 20 | 14816 | 2012-03-08 | não | — |
| **21** | **14922** | **2012-03-12** | **sim** | **2012-03-05: 355.089.922 ON e 488.231.433 PN** |
| 22 | 15939 | 2012-04-03 | sim | 2012-03-05: 355.089.922 ON e 488.231.433 PN |
| 23 | 16625 | 2012-05-02 | não | — |
| 24 | 18078 | 2012-05-21 | dados abertos | 2012-03-05: 355.089.922 ON e 488.231.433 PN |

**O primeiro documento público com a quantidade depois da oferta é a versão 21, de 12/03/2012.** A v20, de 08/03, não foi coletada. A v21 vem
antes do fim de março e do fim de abril. A emissão foi em 09/03/2012. O trecho `017973201101010221.fre__CapitalSocial.xml` confere com o sha256
gravado em `trechos.csv` quando o pacote foi lido, e o sha256 do pacote está no `indice.csv` da coleta.

## As duas linhas (iguais na v15.3 e na 2.24 bruta)

| mês | a linha usa | documento público no fim do mês | antes | com a quantidade do documento | diferença |
|---|---|---|---:|---:|---:|
| 2012-03 | FRE 7407 (de 09/05/2011): 229.913.715 ON e 206.925.907 PN, menos a tesouraria de 980.200 units; ON e PN a 3,25 | FRE v21 (14922, de 12/03/2012): 355.089.922 ON e 488.231.433 PN | 1.397.429.222 | 2.718.494.854 | **+94,54%** |
| 2012-04 | o mesmo | o mesmo (e a v22, de 03/04) | 1.397.429.222 | 2.718.494.854 | **+94,54%** |

A tesouraria e os preços da linha foram mantidos. Proponho as duas linhas em `erro_provado_proposto_p3c.csv`, na camada
`conferencia_p3c_20261210`.
- O documento cita a v21, o pacote do RAD, o trecho e o zip do FRE 2011 dos dados abertos, com o sha256 de cada um.
- Validei as duas linhas com `validar_erro_provado` do master 913989a, sozinhas e somadas ao registro do master e às linhas da P3 e da P3b.
  Nenhuma combinação de companhia e mês se repete.

## O preço

As duas linhas, como as de 2012-06 a 2013-02, levam o caso `liquidez_classe_unit_e_o_papel_liquido`. Ele fica na lista para conferência e não vai
para a trava.
- A KROT3 e a KROT4 negociaram só 3 pregões entre fevereiro e abril, com o último em 29/03, a 3,25.
- A KROT11 (1 ON + 6 PN) fechou março a 26,59 e abril a 27,80, cerca de 3,80 e 3,97 por ação.
- Pela unit, o valor seria cerca de 3,2 e 3,3 bi. É uma questão de preço, separada desta.

## Arquivos

- `erro_provado_proposto_p3c.csv`: as 2 linhas.
- `kroton_2012_03_04.json`: as linhas, uma a uma.
- `p3c_resultado.json`: as versões do FRE, o índice do IPE de março e abril, os casos da liquidez e as linhas das duas tabelas.
