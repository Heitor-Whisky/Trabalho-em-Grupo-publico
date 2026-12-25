# Lucro total que é o da demonstração individual

O lucro consolidado (3.11) soma a parte dos sócios da controladora (3.11.01) e a dos minoritários (3.11.02). O lucro da demonstração individual é só a parte dos controladores. Por isso, numa companhia que tem minoritários, o total consolidado não pode ser igual ao lucro da individual. Quando é, a companhia pôs a parte dos controladores no lugar do total, e a linha 3.11.01 fica com outro número.

Exemplo: BHG, 2011 (15234, em R$ mil). A demonstração do resultado traz total de 9.644, controladores de 7.957 e minoritários de 1.687. A individual traz 9.644. O fluxo de caixa parte de 20.176 antes do imposto; com o imposto de −12.219, dá 7.957. Um ano depois, a DFP 2012 (25973) publicou 2011 certo: total de 7.957, controladores de 9.644 e minoritários de −1.687.

## O critério

É o mesmo para todas as companhias. O acumulado muda quando, no próprio documento:

1. a 3.11 é o lucro da individual, a 3.11.02 não é zero e as duas partes somam a 3.11;
2. o fluxo de caixa (6.01.01.01) mais o imposto (3.08) dá a linha 3.11.01, e não a 3.11;
3. a diferença entre as duas é de 1% ou mais.

Então:

- **A 3.11.01 recebe o lucro da individual.**
- **O total fica vazio, com causa,** e também a 3.07, a 3.09 e a 3.11.02, porque a conta foi montada para chegar ao total errado. O resultado operacional (3.05) fica como publicado (decisão de 25/12/2026).
- **O total recebe o número do fluxo** só quando o valor adicionado (7.08.04) e a mutação do patrimônio (5.05.01) trazem esse mesmo número. Aí três quadros concordam.

**O trimestre isolado** não tem fluxo de caixa. Quando o acumulado do documento cai no critério e o total do trimestre também é o da individual, com minoritários, ele segue o acumulado: total vazio, controladores pela individual. Sem isso, a soma dos quatro trimestres devolveria o número errado.

As regras valem desde a entrega do próprio documento.

## O que muda

São 18 janelas em sete documentos, todos da BHG (020907), e 90 regras `TOTAL_IS_OWNERS_SHARE_`. Valores em R$ mil; os quatro quadros do acumulado:

| Documento | Período | Publicado (3.11) | Fluxo e imposto | Valor adicionado | Mutação | Total | Controladores |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 15234 | 2011 | 9.644 | 7.957 | 11.329 | 9.644 | vazio | 9.644 |
| 20521 | 06/2012 | −7.524 | −8.234 | −6.814 | −7.524 | vazio | −7.524 |
| 31011 | 06/2012 | −7.524 | −8.231 | −6.814 | −7.524 | vazio | −7.524 |
| 32618 | 09/2012 | −8.475 | −9.286 | −7.664 | −7.664 | vazio | −8.475 |
| 31011 e 40518 | 06/2013 | −7.640 | −7.817 | −7.463 | −7.463 | vazio | −7.640 |
| 32618 e 42409 | 09/2013 | −4.326 | −4.575 | −4.077 | −4.077 | vazio | −4.326 |
| 42409 | 09/2014 | −873 | −859 | −887 | −887 | vazio | −873 |
| 37170 | 03/2013 | −3.919 | −4.093 | −4.093 | −4.093 | −4.093 | −3.919 |

O 37170 repete, trocado, o que o ITR 03/2013 (26990) tinha publicado certo: total de −4.093, controladores de −3.919 e minoritários de −174.

Os trimestres isolados são o 2T12 (20521 e 31011), o 3T12 (32618), o 2T13 (31011 e 40518), o 3T13 (32618 e 42409) e o 3T14 (42409).

`doze_meses.md` traz o lucro de doze meses da BHG antes e depois, pelas duas rotas. Os doze meses de 09/2012 mostram por que o acerto era preciso: com os nove meses corrigidos e o ano de 2011 não, o acumulado dava −4.251, e nenhuma parcela sozinha o denunciava. Com o total vazio, a base também deixa vazio o lucro de doze meses dos controladores, que segue a rota do total.

## O que fica como está

- **Primeiro trimestre de 2012.** No 17264, o fluxo e o imposto dão −2.700, que não é nem o total (−2.549) nem a linha dos controladores (−2.916). No 26990, eles dão o próprio total. O total segue como publicado, e a troca vale R$ 367 mil nos doze meses que usam o trimestre.
- **Primeiro trimestre de 2011.** O ITR do próprio período (7743) traz total de 6.022, controladores de 5.779 e individual de 6.265; o comparativo de 2012 (17264) traz 6.265 e 6.022. Nenhum dos dois atende ao critério.
- **Primeiro semestre e segundo trimestre de 2014 (40518):** diferença de 5 mil, menos de 1%.
- **Minoritários lançados na 3.10** (12628 e 22454): tratados em [minoritarios_na_descontinuada_20261224](../minoritarios_na_descontinuada_20261224/LEIA_ME.md).

Passado em todos os documentos dos dados abertos da CVM, de 2010 a 2026, o critério não acha outra companhia além das que aquela regra já corrige.

## Os arquivos

- `linhas.csv`: as linhas dos documentos, dos dados abertos da CVM, com o identificador que o preparo calcula.
- `gerar_regras.py`: aplica o critério e escreve as regras em `versionado/live/regras_curadas.json`.
- `doze_meses.md`: os doze meses da BHG, de 12/2011 a 09/2014.

## Conferir

```
python versionado/audits/total_da_individual_20261225/gerar_regras.py
python versionado/audits/total_da_individual_20261225/gerar_regras.py --buscar "PASTA/accounting_released/*.parquet" --saida achadas
```

O primeiro confere que o arquivo tem as regras que saem das linhas; com `--gravar`, escreve. O segundo procura o caso em todas as versões de todos os documentos; rodar nas linhas da rodada nova. `tests/test_total_da_individual.py` passa as linhas pelos controles do motor.
