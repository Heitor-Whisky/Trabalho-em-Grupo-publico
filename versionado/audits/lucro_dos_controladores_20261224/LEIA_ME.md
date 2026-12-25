# Lucro dos controladores lançado na linha dos minoritários (24/12/2026)

## O mecanismo

A demonstração consolidada divide o lucro em duas linhas: a parte dos sócios da empresa controladora (3.11.01) e a dos sócios não controladores (3.11.02), que são os minoritários das subsidiárias. Algumas companhias não têm minoritários e digitam o lucro inteiro na segunda linha, deixando a primeira zerada. O lucro total fica certo. O dos controladores sai zero, e a soma de doze meses que usa esse trimestre sai errada, sem que nenhum controle avise: zero mais o total dá o total.

Exemplo: a BrasilAgro, no ITR 03/2021, lançou R$ 189,8 milhões em 3.11.02. O lucro de doze meses dos controladores em 03/2022 sai R$ 806,6 milhões, e o certo é R$ 616,9 milhões.

## A decisão

O pesquisador escolheu em 24/12/2026, 23:24 UTC (cartão "Corrigir o lucro que a companhia pôs na linha dos sócios minoritários?") **passar para os controladores**, só quando o balanço não tem minoritários e o lucro da demonstração individual é igual ao total. A regra é igual para todas as companhias.

## O que a regra faz

`gerar_regras.py` lê `linhas.csv` e classifica cada janela em que 3.11.01 é zero e 3.11.02 não:

| Situação | Janelas | Documentos | Companhias | O que acontece |
| --- | ---: | ---: | ---: | --- |
| 2.03.09 zerada em todas as datas do balanço, 3.11.02 igual ao total e lucro individual igual ao total (folga de R$ 2 mil) | 279 | 93 | 21 | O total passa a 3.11.01, e 3.11.02 vira zero (`OWNERS_IN_NCI_LINE_`) |
| 3.11.02 igual ao total, sem uma das outras provas, e lucro individual diferente de zero | 52 | 26 | 15 | As duas linhas ficam vazias, com causa (`OWNERS_ZERO_CONTRADICTED_`) |
| Lucro individual zero (Tereos, 03/2013) | 1 | 1 | 1 | Fica para o B14: o zero individual é campo em branco, não prova. A DFP 03/2014 traz, na mesma janela, lucro individual e dos controladores de R$ 4 milhões |
| 3.11.02 diferente do total (BrasilAgro 03/2022, nas duas versões, e Eucatex 03/2024) | 3 | 3 | 2 | Nada: os controles já deixam a divisão vazia |
| Linha com regra do catálogo da v17 (Cemig 09/2021 e Schlosser, três ITR de 2021 e 2022) | 8 | 4 | 2 | Nada: ver abaixo |
| Janela que a correção do [lucro sem a parte dos minoritários](../minoritarios_na_descontinuada_20261224/LEIA_ME.md) já trata (Equatorial e AES Elpa) | 14 | 6 | 2 | Nada aqui: aquela correção acerta também o total |

O cartão falava em 68 documentos de 17 companhias, contados nos dados abertos, que só guardam a última versão. As tabelas da v17 têm também as versões substituídas e os documentos com o registro antigo da companhia. O critério é o mesmo.

**Por que 52 janelas ficam vazias.** O lucro da demonstração individual é o dos controladores, porque ela traz as subsidiárias por equivalência. Se ele não é zero, o zero publicado em 3.11.01 está errado. Mas com minoritários no balanço (Eucatex, GPS, Panatlântica, João Fortes), ou com lucro individual diferente do total (Imbituba, Americanas), o documento não prova quanto é de cada um. Vale a regra do projeto: valor sem prova fica vazio, com causa.

O valor publicado continua guardado. A regra vale desde a entrega do documento. O lucro total não muda, e a base não traz o lucro dos controladores.

## O que fica de fora

- **Schlosser (104648, 107954 e 115264; prejuízo de R$ 933 mil no maior caso).** O catálogo da v17 multiplica por mil todas as contas desses documentos, e a segunda regra na mesma linha seria conflito, que para o preparo. O zero dos controladores continua errado neles, até o B14.
- **Cemig 09/2021 (109865).** O catálogo já corrige o lucro e a parte dos controladores nas quatro janelas, pelo anexo do documento.
- **As duas linhas zeradas com lucro no total.** A política `owners_total_without_nci` já trata: vale o total quando 2.03.09 é zero na data final da janela, e a célula fica vazia sem o balanço da data.

- **DRE que divide o lucro de outro jeito que a mutação do patrimônio (bloqueio B14).** A mutação do patrimônio (DMPL) do mesmo documento também divide o lucro entre controladores e minoritários. Comparada com a DRE, ela mostra companhias que dividiram o próprio lucro entre os acionistas delas (a CTEEP, na DFP 2010, dá R$ 305 milhões aos controladores, e o lucro é de R$ 812 milhões) e linhas trocadas (Hapvida 09/2017). São até 639 janelas de 86 companhias nos dados abertos, já com as desta pasta. A Inepar e a Lix da Cunha têm minoritários na DMPL, com o balanço zerado: a divisão publicada está certa.
- **Equatorial (5913, 6178, 12197, 21893 e 21904) e AES Elpa (5479).** Estavam aqui na primeira versão. O total publicado é só a parte dos controladores, e os minoritários foram lançados nas operações descontinuadas. O total e a divisão são tratados juntos na correção do [lucro sem a parte dos minoritários](../minoritarios_na_descontinuada_20261224/LEIA_ME.md), e as linhas entram em `ja_tratadas.csv`.

**Conferido pela DMPL dos dados abertos (revisão independente):** das 285 janelas corrigidas na primeira versão, 171 não têm minoritários no lucro da DMPL, as 4 da Equatorial têm (saíram daqui), e 110 não trazem a linha. Essas 110 se conferem pela DMPL das tabelas da v17, no B14.

## Efeito no motor

O motor rodou com e sem as duas correções do PR (esta e a da [soma das partes](../sinal_trocado_20261224/LEIA_ME.md)), em 43 companhias, em 24/12/2026.

| Visão | Células | Mudam |
| --- | ---: | ---: |
| Da época | 352.320 | 703 |
| Reapresentada | 379.840 | 661 |

Fora das companhias da soma das partes, só muda o lucro dos controladores: o do trimestre, o de doze meses e a cópia dele de um ano antes. São 376 células que ganham valor, 320 que mudam de valor e 59 que o perdem (`motor_perdidas.csv` traz as 69 das duas correções, com a causa). A BrasilAgro, em 03/2022, passa de 806.635 para 616.872 (R$ mil), como esperado.

**O que se perde não estava certo.** Das 42 perdas do trimestre e dos doze meses, 38 diferem do lucro total da mesma data: 22 eram o zero falso, e 16 somavam um trimestre assim. As outras quatro são de doze meses, sem o total para comparar, e foram conferidas pelos dados abertos (R$ mil):

| Companhia | Data | Valor antigo | Pelos documentos |
| --- | --- | ---: | --- |
| 000094 | 06/2016 | 8.441 | 12.509 |
| 003549 (Schlosser) | 06/2020 | −4.394 | −2.363 |
| 003549 (Schlosser) | 09/2020 | −5.127 | −1.125 |
| 007811 | 06/2012 | 24.161 | 24.161 pelos quatro trimestres e 26.669 pelos acumulados: a companhia se contradiz, e a célula fica vazia |

## Conferir

```
python versionado/audits/lucro_dos_controladores_20261224/gerar_regras.py
```

Sem `--gravar`, só confere que as regras do arquivo são as que saem das linhas. `tests/test_lucro_dos_controladores.py` faz o mesmo e testa o critério. Em 24/12/2026 os controles do motor (`AccountingControls`) rodaram sobre as linhas dos 146 documentos em que o erro aparece ou foi procurado, com e sem as regras: mudavam as 690 linhas das regras de então, das quais 28 passaram à outra correção, e nenhuma outra. As linhas vêm das tabelas liberadas da v17.
