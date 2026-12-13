# Frente 7d: valor de mercado de 2010 e 2011, dois casos e a coluna ticker (29/11/2026)

Só medição e proposta: nada foi corrigido e nenhum código de formação mudou. Fontes: base viva `viva_20261125_auditoria` (release `bloco8_3`), capitalização `ff3_capitalizacao_auditoria_20261128` (só leitura), COTAHIST e os ZIPs do FRE de `capital_2011_2019_20261129/fontes`. As seções 1 a 4 não usam download; os FRE do RAD só começaram a ser baixados depois da decisão (última seção). A contagem de 2010 e 2011 usa as companhias que têm alguma linha na base de estudo.

## 1. Valor de mercado de 2010 e 2011

| Visão | Mês | Com valor | Sem quantidade, FRE só no índice | Sem quantidade, FRE com tabela | Sem quantidade, sem FRE | Sem preço | Outra |
|---|---|---:|---:|---:|---:|---:|---:|
| dezembro, conhecido até 06/2011 | 2010-12 | 177 | 25 | 14 | 2 | 4 | 0 |
| dezembro, conhecido até 06/2012 | 2011-12 | 218 | 4 | 6 | 1 | 5 | 0 |
| mensal | 2010-12 | 31 | 180 | 2 | 5 | 4 | 0 |
| mensal | 2011-03 | 52 | 162 | 6 | 3 | 4 | 0 |
| mensal | 2011-06 | 184 | 27 | 16 | 2 | 3 | 0 |
| mensal | 2011-09 | 191 | 20 | 17 | 1 | 4 | 1 |
| mensal | 2011-12 | 193 | 18 | 17 | 1 | 4 | 1 |
| mensal | 2012-03 | 195 | 16 | 18 | 1 | 3 | 1 |

- **O que falta em geral é a quantidade, não o preço.** "FRE só no índice" quer dizer que havia FRE entregue até a data, mas nenhuma dessas versões tem quantidade na tabela dos dados abertos. Que a versão do RAD traga a quantidade é uma hipótese: nenhum pacote foi aberto.
- **"FRE com tabela" tem causa imediata (`diagnostico_fre_com_tabela/NOTA.md`, conferida em `revisao_final/REVISAO.md`).** São 96 linhas de 19 companhias (76 mensais e 20 de dezembro), todas por regra do motor do FF3, que fica fora do repositório. Em 95, o motor descartou o FRE ao comparar o quadro 17.1 com a distribuição do capital; em 46 delas, a distribuição zerada ou com percentual zero torna a comparação impossível. Na mensal 022454 de 2012-03, a escolha de um FRE por ano vem antes do corte por data: o FRE 26199 (19/04/2013) tirou o 13981 (27/01/2012). Isso é uso de informação do futuro, mas não está provado que a linha ganharia valor. Em 86 das 96 linhas, o FRE com tabela não é o último entregue, então só retirar o filtro traria uma quantidade mais antiga. A causa imediata não prova que a quantidade estivesse certa.
- **O "20 de 180" do plano não foi reproduzido.** Com este universo, são 31 de 222 na visão mensal e 177 de 222 na visão de dezembro.
- **Efeito na base de estudo, formações até 30/06/2012:** 37 linhas sem valor: 4 em 2011-06, 2 em 2011-09, 27 em 2012-03 e 4 em 2012-06. Das 33 até 2012-03, 17 são do grupo "só no índice", 11 do grupo "com tabela" e 5 não estão em nenhum dos dois. As 4 de 2012-06 não foram classificadas, porque a lista vai até 2012-03.
- **A série `mktcap_serie_v2` não serve para preencher.** Nas 316 linhas até 06/2012 que têm os dois valores, a diferença passa de 15% em 34.
- `fre_a_baixar_se_aprovado.csv` lista, para os dois grupos com FRE, a última versão entregue até cada data: 411 documentos de 192 companhias. De 2011-06 em diante são 112 documentos de 44 companhias.

## 2. Ferrovia Centro-Atlântica (015369, VSPT3)

- **A quantidade confere com o FRE.** O FRE 2108 (entregue em 26/08/2010) traz 210.197.577.031.248 ON e 66.665.012 PN, para um capital de R$ 1.722.965.684,34: cerca de R$ 8,2 por **milhão** de ações.
- **O preço está em outra escala.** O COTAHIST traz 21 pregões com fator de cotação 1 (R$ 0,70 a 3,07) e 1 pregão, em 21/11/2016, com fator 1.000.000 (R$ 1,50). Com fator 1, o valor de mercado dá R$ 631 a 641 trilhões. Preço por milhão de ações é **provável, mas não provado**, e o fator errado no arquivo é só uma hipótese: com preço por milhão, os 32 negócios de 26/10/2016 (66.900 títulos, R$ 47.008) somariam R$ 0,047, então a quantidade negociada também pode estar em milhões. As duas hipóteses dão o mesmo valor de mercado. Cinco FRE dizem "Reais por ação" (lista em `conferencia_independente/NOTA.md`), o que também pesa contra. **Falta um documento da B3 que prove o fator antes de 21/11/2016**. O volume não decide: com o fator gravado, ele bate nos dois casos.
- **Linhas com `market_value`:** 2016-06 e 2016-09 (R$ 631 e 641 trilhões) e 2016-12 (R$ 315 milhões, fator 1.000.000). A de 2016-12 usa 210 trilhões de ON. O FRE 65138 traz 367.645.433.926.725 ON, com aprovação em 11/10/2016, mas foi entregue em 10/05/2017. O FRE 60113, entregue em 20/10/2016, não tem tabela e não foi aberto. Para 2016-12, também falta ler o ITR 60933 (14/11/2016). Na linha de 2016-06, o preço de R$ 3,00 é estimado e o último pregão até a data foi em 06/11/2013, 967 dias antes; corrigir a escala não torna esse preço recente. A `market_value_reference` tem a mesma escala em outras datas.
- **A companhia não tem nenhuma linha na base de estudo.** Entre 2010 e 2016, 9 símbolos têm mais de um fator no COTAHIST. Isso não prova erro nos outros 8, que não foram examinados.

## 3. AES Tietê (018350)

- **A troca de ticker não se confirma.** GETI3 e GETI4 têm 1.484 pregões cada, de 04/01/2010 a 30/12/2015, com um ISIN por símbolo. TIET3, TIET4 e TIET11 aparecem em 2016 e são da sucessora (018970).
- **"Sem valor de 2010 a 2015" não se confirma na base viva.** As formações de 2012-06 a 2015-12 têm valor. Entre as datas examinadas, faltam as anteriores a 2012-06. Na base de estudo, só falta a de 2012-03.
- **Causa:** a primeira quantidade usada na visão mensal vem do FRE 16450 (25/04/2012). Nas seis datas medidas, de 2010-12 a 2012-03, havia versões do FRE entregues, mas nenhuma com quantidade na tabela. A versão 8 de 2010 (FRE 8339) traz zero na tabela. É o mesmo problema da seção 1.

## 4. Coluna `ticker` do painel

| Painel | Linhas | Nulas | Divergentes, uma vez por referência | Divergentes, todas as formações |
|---|---:|---:|---:|---:|
| v17 | 19.229 | 7.653 | 1.959 de 8.675 | 1.975 de 8.719 |
| bloco8_3 | 19.537 | 7.961 | 1.959 de 8.675 | 1.975 de 8.719 |

As 7.653 nulas foram reproduzidas. Os 1.957 de 8.668 da documentação não: a contagem mais próxima é 1.959 de 8.675, e não achei o filtro que explica a diferença. Das 1.959, 1.002 têm a mesma raiz de quatro letras (por exemplo, PETR4 no painel e PETR3 na formação). As outras têm raiz diferente, como GUAR3 e RIAA3, e não foram classificadas uma a uma. Uma referência pode servir a mais de uma formação, e a classe é escolhida na formação. Por isso, um ticker por referência não tem resposta única.

## Propostas, nenhuma aplicada

1. **2010 e 2011 (a causa das linhas "com tabela" já foi medida, seção 1):** abrir no RAD a última versão do FRE entregue até cada data. A regra é a mesma para todas as companhias: só entra quantidade de documento entregue até a data, e sem prova fica NA. Recomendação: começar por 2011-06 em diante. Recuar até 2010-12 custa até 411 documentos, e o EBITDA e os outros dados de 2010 dependem da etapa 7a a 7c.
2. **Escala do preço:** quando a escala da cotação contradiz o capital do FRE e nenhum documento prova o fator, o valor de mercado fica NA, com causa. O limiar do controle ainda precisa ser medido em todas as companhias. Com a prova do fator, o preço é corrigido. Na Centro-Atlântica, isso anularia 2016-06 e 2016-09. A de 2016-12 espera a leitura do FRE 60113.
3. **AES Tietê:** segue a proposta 1, sem mexer nos tickers.
4. **`ticker`:** tirar a coluna do painel nos próximos releases e usar a leitura, que data cada símbolo pelo pregão (`instruments.py`). A alternativa é preencher pela formação, mas a coluna teria de ser por formação, não por referência. A v17 não muda. Antes, conferir quem ainda lê a coluna e o fecho de imports.

Qualquer mudança no valor de mercado entra numa capitalização nova, junto com a do tópico do plano. Depois, reestimar H5 a H8 e repetir a busca de saltos.

## Arquivos

- `medir.py`, depois `medir_casos.py` (`python -I <script> <raiz do repositório>`): refazem todos os CSVs.
- `cobertura_2010_2011.csv`, `base_estudo_por_formacao.csv`, `fre_a_baixar_se_aprovado.csv`.
- `casos_formacao.csv`, `fca_pregoes.csv`, `aes_tiete_pregoes.csv`.
- `ticker_resumo.csv`, `ticker_divergente.csv` (uma linha por referência, `bloco8_3`).
- A classificação das 37 linhas da base foi feita numa consulta avulsa. Ela cruza `fre_a_baixar_se_aprovado.csv` com a base por companhia e mês e não está nos scripts.

## Decisões do Heitor (29/11/2026)

1. **2010 e 2011:** recuar até 12/2010 (opção b). O lote começa pelos documentos do grupo "só no índice". Os de "com tabela" entram depois, porque o diagnóstico mostrou que o último FRE precisa ser aberto. `fre_extra_dezembro.csv` acrescenta os 8 FRE de dezembro de 2011 que a lista mensal de 411 não traz. Os pacotes ficam em `C:/motor_execucoes/fre_2010_2012_20261129`, e o registro com o sha256 em `fre_baixados.csv` (`baixar_fre.py`). Uma quantidade só entra se o documento foi entregue até a data. **Falta definir, no tópico do plano, se a aprovação vale até `d` (data do preço) ou `a` (data da formação).** Isso afeta quatro linhas de dezembro (015253, 019771, 020370 e 022330). Nas linhas mensais, não foi medido. A leitura usa `le_capital.py`, com a regra de classe e tesouraria da capitalização. O teste inicial com 4 pacotes **não** prova que todos trazem a quantidade: os dois da companhia 002100 só trazem capital autorizado, que não serve. Os códigos de tipo do pacote (1 emitido, 2 subscrito, 3 integralizado, 4 autorizado) foram medidos por `codigos_tipo.py` contra a tabela aberta do mesmo documento; o do código 2 tem só um caso limpo. `ler_fre.py` grava todas as posições (`fre_capital_lido.csv`) e não escolhe nenhuma.
2. **Escala do preço:** opção (a). Vale para todas as companhias: escala que contradiz o capital, sem prova, deixa o valor vazio, com causa. O limite é medido em todas antes de aplicar.
3. **Coluna `ticker`:** opção (a). Sai dos próximos releases, mas não já: `formation_panel.py` para sem ela e o Excel de `panel_release.py` a exige; `live/symbols.py`, dois scripts de símbolos e a tela Explorar também a usam (`conferencia_independente/fecho_leitores.csv`). Os dois primeiros estão em fechos de código. Nada foi removido nem testado.

Nada foi aplicado. Qualquer mudança de capitalização depende de combinar com o tópico do plano, que está mexendo nos mesmos arquivos. A v17 não muda.

## Pacotes do FRE lidos (29/11/2026)

Os 419 documentos (411 da lista mensal e 8 de dezembro de 2011) foram baixados, 2,3 GB em `C:/motor_execucoes/fre_2010_2012_20261129`. `3325_diagnostico.zip`, na mesma pasta, é um teste e não está no registro. `ler_fre.py` confere o sha256 e leu os 419. Nenhuma aprovação é posterior à entrega do próprio FRE, e o total é igual a ON + PN em todas as posições. As falhas passageiras (página vazia, erro de rede e serviço da CVM indisponível) foram resolvidas em novas tentativas. `fre_baixados.csv` guarda também as tentativas que falharam: use só as de status `ok`.

- **Capital autorizado (código 4) nunca é quantidade de ações em circulação ou emitidas.** 52 documentos, de 20 companhias, só trazem autorizado ou zero.
- `fre_linhas_resumo.csv` (507 linhas: 499 mensais e 8 de dezembro) liga cada linha ao último FRE entregue e mostra a posição com aprovação mais recente de cada tipo, fora o autorizado. **Não escolhe nada:**

| Visão e grupo | Iguais | Tipos diferentes | Sem quantidade |
|---|---:|---:|---:|
| mensal, só no índice | 339 | 16 | 68 |
| mensal, com tabela | 69 | 7 | 0 |
| dezembro de 2011 (só os 8 acrescentados) | 5 | 1 | 2 |

"Iguais" inclui os casos em que só um tipo traz quantidade (177 linhas), que não confirmam nada.

**Antes de usar, quem fizer a capitalização precisa decidir e conferir:** (1) a ordem entre emitido, subscrito e integralizado quando são diferentes; (2) se a posição é o total ou só um aumento, porque já houve casos assim (020370 e 022365); (3) escala, com a mesma atenção da regra de escala; (4) ações em tesouraria e classes de PN, que o resumo não trata; (5) a data de aprovação, `d` ou `a`; (6) eventos entre a aprovação e a data. Uma linha com quantidade no resumo ainda **não** é um valor de mercado recuperado.

Arquivos: `baixar_fre.py`, `fre_baixados.csv`, `fre_extra_dezembro.csv`, `codigos_tipo.py`, `ler_fre.py`, `fre_capital_lido.csv`, `fre_capital_documentos.csv`, `resumir_fre.py`, `fre_linhas_resumo.csv`. As leituras não tiveram conferência independente.
