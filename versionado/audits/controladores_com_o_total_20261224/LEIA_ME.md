# Parte dos controladores que repete o lucro total

O lucro consolidado (3.11) se divide entre os sócios da controladora (3.11.01) e os não controladores, ou minoritários (3.11.02). Alguns documentos repetem o total na linha dos controladores e deixam a dos minoritários zerada, embora o valor adicionado do mesmo documento dê uma parcela aos minoritários. O lucro total está certo; a divisão, não.

A maior parte dos casos já tem prova na mutação do patrimônio e é tratada pela divisão do lucro, em outra entrega. Ficam aqui os que ela não alcança.

## O critério

1. A 3.11.01 é igual à 3.11, e a 3.11.02 é zero ou não existe.
2. O valor adicionado (7.08.04) soma o mesmo total e separa uma parcela dos não controladores (7.08.04.04) de 1% do lucro ou mais.
3. O lucro da demonstração individual decide, porque ele é a parte dos controladores:
   - **igual à parte dos controladores do valor adicionado:** dois quadros do documento concordam, e a divisão recebe os números deles;
   - **igual ao total publicado:** nada muda;
   - **diferente dos dois, ou ausente:** nada prova a divisão, e as duas linhas ficam vazias. O total fica como está.

A regra vale desde a entrega do próprio documento.

**O trimestre isolado** não tem valor adicionado, porque ele só existe no acumulado do ano. Quando o acumulado do documento tem o erro e o trimestre também repete o total, o lucro individual do trimestre decide, e a prova é a diferença: a parte dos controladores no valor adicionado do acumulado, menos a do acumulado anterior, no último documento já entregue. Se ela dá o lucro individual, o trimestre recebe esse número. Se não dá, fica vazio. Se a individual é igual ao total, nada muda. É o critério que a divisão pela mutação do patrimônio já usa.

## O que muda

São 31 janelas do acumulado em 25 documentos de dez companhias, 24 corrigidas e sete vazias, e seis trimestres isolados, todos corrigidos. Ao todo, 74 regras `OWNERS_REPEAT_TOTAL_`. Valores em milhares de reais.

| Companhia | Janelas corrigidas | Exemplo: total, controladores, minoritários |
| --- | ---: | --- |
| Cobrasma (004448) | 13 | 06/2018: −664.230 = −648.820 − 15.410 |
| Profarma (020346) | 4 | 06/2014: −11.666 = −11.395 − 271 |
| Amil (021172) | 2 | 06/2010: 91.097 = 86.611 + 4.486 |
| Technos (022519) | 2 | 09/2013: 2.518 = 2.327 + 191 |
| Anima (023248) | 2 | 06/2014: 70.826 = 75.024 − 4.198 |
| Moura Dubeux (021067) | 1 | 09/2016: 30.530 = 23.403 + 7.127 |

As janelas de quatro companhias ficam vazias, porque a individual traz um terceiro número:

| Documento | Total | Controladores no valor adicionado | Individual |
| --- | ---: | ---: | ---: |
| Dexxos, 2009 (6245 e 6250) | −7.040 | −14.027 | −16.000 |
| Dexxos, 2010 (6245 e 6250) | −19.356 | −24.696 | −26.364 |
| Prumo, 03/2016 (56090) | 22.826 | 7.970 | 6.968 |
| Anhanguera, 03/2010 (7995) | 44.977 | 44.042 | 45.912 |
| Baumer, 2018 (81732) | 2.753 | 4.384 | 5.666 |

Em duas das sete, um documento posterior traz a mesma divisão do valor adicionado: a DFP 2019 da Baumer (4.384 e −1.631) e o ITR 03/2017 da Prumo (7.970 e 14.856). Elas ficam vazias mesmo assim. A correção só valeria desde a entrega desses documentos, e até lá a linha voltaria a mostrar o número errado.

No semestre de 2015 da Cobrasma (59161), a individual publicada (−218.863) é só o segundo trimestre. Com a correção de [colunas_de_outro_periodo_20261224](../colunas_de_outro_periodo_20261224/LEIA_ME.md), ela dá −419.315 e confirma o valor adicionado.

Os trimestres isolados:

| Documento | Trimestre | Total | Controladores | Minoritários |
| --- | --- | ---: | ---: | ---: |
| Amil (10646 e 12519) | 2T10 | 24.908 | 24.674 | 234 |
| Technos (30540) | 2T13 | 3.231 | 3.051 | 180 |
| Technos (32448) | 3T13 | 7.049 | 6.997 | 52 |
| Anima (49477) | 2T14 | 27.830 | 29.818 | −1.988 |
| Moura Dubeux (89976) | 3T16 | 6.727 | 3.879 | 2.848 |

## O que fica como está

- **Profarma, 2T14:** a individual do trimestre é igual ao total (2.141).
- **Cobrasma:** as tabelas da v17 não trazem o trimestre isolado consolidado desses documentos. No 59161 ele vem zerado, também na individual.

## Conferir

```
python versionado/audits/controladores_com_o_total_20261224/gerar_regras.py
python versionado/audits/controladores_com_o_total_20261224/gerar_regras.py --buscar "PASTA/accounting_released/*.parquet" --saida achadas
```

O primeiro confere que `versionado/live/regras_curadas.json` tem as regras que saem de `linhas.csv` e de `acumulados_anteriores.csv`; com `--gravar`, escreve. O segundo procura o caso em todas as versões de todos os documentos e deixa de fora a linha que já tem outra regra. `tests/test_controladores_com_o_total.py` passa as linhas pelos controles do motor.
