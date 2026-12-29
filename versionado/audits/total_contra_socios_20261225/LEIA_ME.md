# Lucro total que não é a soma das partes dos sócios

O lucro do período (3.11) é dividido entre os controladores (3.11.01) e os minoritários (3.11.02). A parte dos controladores é também o lucro da demonstração individual da companhia-mãe. Em alguns documentos o total da demonstração do resultado não é a soma das duas partes certas, e a mutação do patrimônio do mesmo documento traz a soma.

A revisão do PR 231 listou 43 janelas. Destas, 34 são de companhias fora da base. As da Arteris (119804), da BrasilAgro (115809) e da Valid (121442) o catálogo já corrige.

## A regra

É aplicação da decisão "Corrigir lucro, receita e caixa" (pesquisador, 24/12/2026), igual para todas as companhias:

1. **O valor certo** é o lucro da individual mais a parte dos minoritários da mutação do patrimônio (sem ela, a do valor adicionado). O lucro da individual tem de ser igual à parte dos controladores na mutação.
2. **A prova** são dois destes quadros com o mesmo total: a mutação, o valor adicionado, a soma das partes publicadas, e a variação do saldo dos minoritários no balanço igual à parte deles. Com um só, precisa de outro documento da mesma janela com dois.
3. **O trimestre isolado** é o acumulado certo menos o anterior certo.
4. **As contas acima do lucro** seguem a forma `conta_sem_prova` da [regra dos erros de conta](../erros_de_conta_20261224/LEIA_ME.md): imposto, continuadas e descontinuadas ficam vazios, e o resultado antes dos impostos fica quando o fluxo de caixa o confirma. Se as operações continuadas já trazem o lucro certo, só a descontinuada fica vazia: ela foi somada duas vezes.
5. **Corte:** o exercício entra quando algum período dele muda 1% ou mais. Corrigir só uma parcela criaria outro erro nos doze meses.

## O que entra

São 93 regras `TOTAL_NOT_OWNERS_SUM_`, em 12 documentos de cinco companhias (R$ mil):

| Companhia | Janela | Publicado | Certo |
| --- | --- | ---: | ---: |
| Marisa (022055) | 2022 | −378.488 | −519.382 |
| IMC (023574) | 1º semestre de 2023 | −32.777 | −22.192 |
| IMC | 2º trimestre de 2023 | 29.098 | 35.068 |
| Simpar (025003) | 1º trimestre de 2025 | −565 | 11.521 |
| Economatica, antes TC S.A. (026077) | 1º semestre de 2025 | −10.478 | −10.849 |
| Economatica | 2º trimestre de 2025 | 232 | −89 |
| Economatica | 1º semestre de 2024 | −35.572 | −37.521 |
| Economatica | 2º trimestre de 2024 | −24.026 | −25.044 |
| Sondotécnica (010880) | 1º trimestre de 2024 | −2.493 | −2.623 |
| Sondotécnica | 1º semestre de 2024 | −549 | −651 |
| Sondotécnica | nove meses de 2024 | 6.082 | 6.609 |
| Sondotécnica | 2024 | 14.903 | 15.031 |

## Leituras anteriores que mudam

Cinco destas janelas estavam em [lidos_e_mantidos.csv](../erros_de_conta_20261224/lidos_e_mantidos.csv):

- **Sondotécnica, 1º semestre e nove meses de 2024.** Ficou o publicado porque a soma das partes o repete e o documento seguinte o confirma. A leitura nova traz o que faltava. O lucro da individual, que é a parte dos controladores, é 6.653 mil nos nove meses, e não os 6.126 publicados. No ITR 09/2025 (153343) a companhia corrigiu essa parte para 6.653 e, para manter o total, passou os minoritários a −571. Mas o saldo deles no balanço só variou −44, o mesmo número da mutação e do valor adicionado. O total certo é 6.609.
- **Economatica, 1º semestre de 2024 e de 2025.** O motivo anotado era que os outros quadros trazem só as operações continuadas. A individual mostra que não: o lucro dela, que já inclui a parte da descontinuada, mais os minoritários dá o valor das continuadas. A descontinuada entrou duas vezes.

## O que fica de fora

Klabin (118698) e JSL (107410): o total publicado é a soma dos sócios, e a mutação é que está com as colunas mal preenchidas.

## Como refazer

```
python versionado/audits/total_contra_socios_20261225/gerar_regras.py
```

Sem argumento, confere. Com `--gravar`, escreve, depois de [minoritários no operacional](../minoritarios_no_operacional_20261225/LEIA_ME.md). `buscar.py` tira `linhas.csv` dos dados abertos.
