# Receita TTM 011207 e 022012: prova (PARCIAL, interrompida por limite de uso em 05/12/2026)

Base lida: latest `capunica_base` (painel igual ao da rodada3). Nada foi editado em `quebras_excecoes.json`.
Documentos: 14 pacotes do RAD em `C:/motor_execucoes/docs_011207_022012_20261205` (registro em `fontes.json`, sha256), texto por `pdftotext` (`textos.py`, `python -I`). Entradas da DRE em `contas_3_01_entradas.csv` (`contas.py`).

## Células vazias pela trava de quebra (`accepted_quarters_presentation_break`)

| Visão | Célula | Escopo do alvo |
|---|---|---|
| PIT | 011207 2013-09-30 | consolidado |
| PIT | 022012 2013-09-30 | individual (fora da nota) |
| PIT | 022012 2018-09-30 | individual |
| PIT | 022012 2019-06-30 | consolidado |
| Reapresentada | 011207 2011-09-30 | individual |
| Reapresentada | 011207 2013-09-30 | consolidado |

## 022012 (Mills) 2018-09-30, PIT: LIDO NO DOCUMENTO

- Trimestres somados: 4T17 72.452 (DFP 2017 v3 72387), 1T18 78.987 (74082), 2T18 71.614 (76804), 3T18 72.734 (78751), todos individuais; soma 295.787 mil.
- Rota do acumulado: 291.265 + 233.748 − 223.198 = 301.815, rejeitada (`restatement_without_period_bridge`).
- ITR 3T18 (78751), nota 2.5: no 3T18 a companhia passou a apresentar as vendas rotineiras de imobilizado de locação na receita líquida (antes em outras receitas operacionais) e reapresentou 3T17 e 9M17: 82.053→82.294 e 218.813→223.198. Nota 23 confirma 3T18 = 72.734 e 9M18 = 233.748.
- Conclusão: **mudança de apresentação**, não erro de coluna nem individual contra consolidado (tudo individual). 233.748 − 72.734 = 161.014 = 1S18 na base nova (ITR 2T19: 161.015). A diferença dos acumulados (83.148) mistura o 1S18 da base antiga (150.600) com o 9M18 da base nova.
- A soma mistura bases (4T17, 1T18, 2T18 na antiga; 3T18 na nova). O 4T17 na base nova exige o anual 2017 reapresentado (296.282), que só aparece na DFP 2018 (81207, entregue 2019-03-14, depois do corte 2018-11-07). O ITR 3T18 não traz 4T17 nem anual 2017 reapresentados (procurei nas notas e no release).
- Regra proposta: **empty** (nem a soma nem a rota têm documento numa base só no corte).

## Pendente (não concluído)

- 011207 2013-09-30 (PIT e reapresentada) e 2011-09-30 (reapresentada): ler DFP 2012 v1 36116 / v2 36134, ITRs 36117/36118/36120 e 26129; conferir se os trimestres zerados (2T13, 3T13) têm acumulado subindo (entradas: 1.129 → 2.191 → 8.159) e se a DFP 2012 v1 (2014-04-04 18:44) estava conhecida no corte. Candidato consolidado: 16.663 + 8.225 − 15.710 = 9.178 mil.
- 022012 2019-06-30: confirmar nos ITRs 2T19 (86471/86506) o início da consolidação; candidato keep_sum (soma 314.676 contra rota 314.674).
- 022012 2013-09-30: ler ITRs 2T13/3T13 (30241/32380); provável empty.
- Extrato CSV completo da trilha nas duas visões.
