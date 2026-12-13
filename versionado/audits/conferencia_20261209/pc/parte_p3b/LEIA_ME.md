# Parte P3b: Kroton (017973) de 2012-06 a 2013-12, linha a linha

Feita em 10/12/2026 no PC, por `python -m marketdata conferir --esperar --teto 4`. O pico foi de 0,28 GB e a coleta dos FREs seguiu rodando. Usei
só dados abertos que já estavam no PC: FRE 2012, 2013 e 2014, IPE 2012 e 2013, e a COTAHIST. Validei com o leitor do master 913989a, exportado em
`p3b/motor`. Nada foi aplicado e nada foi apagado. Script: `scripts/p3b_1_kroton.py.txt`.

## O caminho das quantidades (FRE 27986, ref 2012, e 37087, ref 2013)

| data | evento | ON | PN |
|---|---|---:|---:|
| 2012-03-05 | emitido, depois da oferta pública (emissão em 2012-03-09) | 355.089.922 | 488.231.433 |
| entre 2012-03-09 e 2012-09-28 | ON convertidas em PN | −4.418.127 | +4.418.127 |
| 2012-09-28 (AGE), emissão em 2012-10-01 | incorporação das holdings com 20% da Unopar | +13.877.460 | +83.264.760 |
| 2012-09-28 | emitido | **364.549.255** | **575.914.320** |
| 2012-11-30 (AGE) | o "antes" do grupamento é igual ao emitido de 28/09: nada muda entre as duas datas | 364.549.255 | 575.914.320 |
| 2012-11-30 | as PN viram ON e as ações são grupadas 7:1 | **134.351.938** | 0 |
| 2013-03-05 (AGE); KROT3 negocia ex a partir de 06/03 | desdobramento 1:2 | **268.703.876** | 0 |

**A conta fecha.** 355.089.922 + 13.877.460 − 4.418.127 = 364.549.255 ON, e 488.231.433 + 83.264.760 + 4.418.127 = 575.914.320 PN. O total,
940.463.575, é igual a 843.321.355 + 97.142.220.

A conversão de 4.418.127 ON em PN (troca de ON por PN para formar units, 1 ON + 6 PN) é a peça que faltava no 12,5% da P3. Os dados abertos não
dizem quando ela ocorreu. Só se sabe que foi entre a oferta e 28/09.

**Tesouraria (FRE 2013 e 2014).**
- 2012: 1.322.536 units no começo do ano e 385.999 no fim, com uma unit = 1 ON + 6 PN.
- 2013: 385.999 ON no começo e 322.944 no fim.
- Não há posição mês a mês. Por isso **a tesouraria de cada linha fica como está** na proposta; só a quantidade emitida é corrigida.

## Linha a linha (as duas tabelas são idênticas: `kroton_2012_06_a_2013_12_{v15_3,v2_24_bruta}.csv`)

| mês | a linha usa (emitidas ON / PN; tesouraria) | preço ON / PN | documento (emitidas) | antes | pelo documento | diferença |
|---|---|---|---|---:|---:|---:|
| 2012-06 a 09 | 355,09 mi / 488,23 mi; 980.200 units (FRE 18078) | 2,20–2,00 / 3,10–3,74 | total 843.321.355; divisão ON/PN depende da data da conversão | 1,69–2,58 bi | — | até ±0,3%, sem prova |
| **2012-10, 2012-11** | idem (sem a emissão da Unopar) | 4,99 / 5,12 | 364.549.255 / 575.914.320 | 4,237 bi | **4,733 bi** | **+11,71%** |
| 2012-12 a 2013-02 | 50,73 mi ON (só a ON grupada) / 488,23 mi PN fantasma | 46,25–51,80 / 5,12 | 134.351.938 / 0 | 4,81–5,09 bi | 6,20–6,94 bi | +28,8 a +36,3% (P3, já registrada) |
| **2013-03** | 101,45 mi ON / 488,23 mi PN ao preço da ON | 25,95 / (25,95) | 268.703.876 / 0 | 15,142 bi | **6,966 bi** | **−54,00%** |
| **2013-04** | idem | 28,00 / (28,00) | 268.703.876 / 0 | 16,339 bi | **7,516 bi** | **−54,00%** |
| 2013-05 a 12 | 268.703.876 ON, tesouraria 280.057 (FRE 28722) | 30,90–39,55 | 268.703.876 / 0 | 8,29–10,62 bi | igual | só a tesouraria; −0,02% se for a do fim de 2013, sem prova |

**Proposta: as 4 linhas em negrito**, em `erro_provado_proposto_p3b.csv`.
- Camada `conferencia_p3b_20261210`.
- O documento cita os FRE 2012 e 2013, o IPE 2012 e 2013 e a COTAHIST 2013, com o sha256 de cada um.
- Validei com `validar_erro_provado` do master 913989a sozinhas e somadas ao registro do master (390 linhas) e às 4 da P3. Nenhuma companhia e mês
  repete.

**Faixa da tesouraria, que não foi corrigida.**
- 2012-10/11: entre 385.999 e 1.322.536 units, contra 980.200 na linha. Dá de −0,26% a +0,45%.
- 2013-03/04: até 771.998 ON (as 385.999 do fim de 2012 desdobradas), contra 280.057 na linha. Dá até −0,18%.

## A série com a P3 e a P3b (`serie_kroton_com_p3_e_p3b.csv`)

| mês | 2012-09 | 2012-10 | 2012-11 | 2012-12 | 2013-01 | 2013-02 | 2013-03 | 2013-04 | 2013-05 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| antes (bi) | 2,58 | 4,24 | 4,24 | 4,81 | 4,94 | 5,09 | 15,14 | 16,34 | 8,44 |
| depois (bi) | 2,58 | 4,73 | 4,73 | 6,20 | 6,55 | 6,94 | 6,97 | 7,52 | 8,44 |

O salto de 15,1 bi em 2013-03 some. O que sobra de degrau, de 4,73 em novembro para 6,20 em dezembro, é de preço e não de quantidade. Em out e
nov/2012 a ON e a PN levam 4,99 e 5,12, preços pouco negociados. Pela KROT11 (1 ON + 6 PN), que fechou novembro a 41,44, o preço por ação seria
cerca de 5,92 e o valor cerca de 5,6 bi. Esse é o caso `liquidez_classe_unit_e_o_papel_liquido`, que já está listado nas linhas de 2012-06 a
2013-02. A regra da liquidez deixa a linha como está e não a manda à trava.

## A trava da liquidez

- **2013-03 e 2013-04 não dependem da trava.** Não há caso da liquidez nessas linhas: a ON é a mais líquida e a PN entra com o preço dela
  (origem `igual`). Com a correção, a PN deixa de existir. Como o erro provado vem antes da regra da liquidez, nada da trava muda.
- **2012-06 a 2013-02** levam o caso `unit_e_o_papel_liquido`, que é uma lista para conferência e não a trava. A correção de quantidade não muda
  isso.

## Achado fora da janela (só medido)

As linhas de 2012-03 e 2012-04 usam o FRE 7407 (2011): 229,9 mi ON e 206,9 mi PN emitidas. O FRE 18078 (ref 2011, v24) já traz o emitido
aprovado em 2012-03-05, depois da oferta pública: 355.089.922 ON e 488.231.433 PN. Com a mesma tesouraria e o preço da linha (3,25), o valor iria de
1,40 bi para cerca de 2,72 bi (+94%). Esse FRE foi publicado em 21/05/2012. Já o aviso de homologação do aumento está no IPE em 05/03/2012. Não
propus nada: está fora da janela pedida e vale decidir primeiro qual documento é o contemporâneo.

## Arquivos

- `erro_provado_proposto_p3b.csv`: as 4 linhas.
- `kroton_2012_06_a_2013_12_v15_3.csv` e `kroton_2012_06_a_2013_12_v2_24_bruta.csv`: linha a linha.
- `serie_kroton_com_p3_e_p3b.csv`: a série.
- `p3b_resultado.json`: caminho, tesouraria e propostas.
