# Formação v12.3 (18/10/2026)

A formação v12.3 é a [formação v12.2](../formacao_v12_2_20261017/LEIA_ME.md) com a capitalização documental corrigida da v12.3 e o k das janelas da série B3 tirado da própria série.

O plano veio da auditoria geral de 18/10/2026 (itens 1.1 a 1.3). O resto não muda:
- instrumentos, janelas e retornos (`retornos_formacao` é idêntico);
- contabilidade;
- correções de retorno;
- sinais de mercado (momento, betas, retornos ajustados por fatores).

## 1. Capitalização ([ff3_capitalizacao_v12_3_20261018](../../research/ff3_capitalizacao_v12_3_20261018/corrigir.py))

O detector sistemático ([detectar.py](../didatico_v12_3_20261018/capitalizacao/detectar.py)) roda sobre a capitalização da v12.2 e as linhas da base. Ele procura quatro sinais:
- salto e reversão da quantidade de ações sem evento registrado no FF3;
- resíduo do valor de mercado contra o retorno do papel maior que *e* entre formações vizinhas;
- nível anômalo persistente: ME acima de 10 vezes o ativo ou B/M abaixo de 0,05;
- valor de mercado repetido com o preço mudando.

Na v12.2, eram 156 linhas da base com algum sinal, de 59 companhias (113 no conjunto mercado). Cada caso foi confrontado com o documento vizinho, com a COTAHIST e com eventos e correções documentados, e corrigido em quatro regras, nesta ordem.

| Regra | Tipo | Meses do FF3 | Companhias | Linhas da base |
|---|---|---:|---:|---:|
| 0. `direitos_economicos_classe` | escolha metodológica | 286 | 3 | 77 |
| 0b. `classe_pela_unit` | correção necessária (achado E1 da auditoria independente) | 9 | 1 | 3 |
| 1. `escala_potencia_10` | correção necessária | 30 (mês e classe) | 12 | 7 |
| 2. `transitorio_sem_evidencia` | restrição | 10 | 5 | 10 |
| 3. `caso_examinado` | restrição | 4 | 3 | 4 |

**Regra 0: direitos econômicos das classes (escolha do pesquisador de 18/10/2026).** O FF3 avalia a ON sem negociação ao preço da PN. Em três companhias, porém, uma ON vale só uma fração de uma PN em dividendos e liquidação:

| Companhia | Valor de uma ON | Período | Evidência |
|---|---|---|---|
| Gol | 1/35 da PN | desde o desdobramento das ON de abril de 2016 (141,7 milhões → 5,03 bilhões) | Insper, "Considerações a respeito das ações superpreferenciais" |
| Azul | 1/75 da PN | até a conversão das PN de 2026 | estatuto; a conversão foi feita na mesma razão |
| Track & Field | 1/10 da PN | todo o período | JCP de R$ 0,0086249 por ON e R$ 0,0862492 por PN |

Sem a regra, o valor de mercado ficava de 3 a 15 vezes maior. Exemplos:
- Azul em 12/2019: de R$ 73,3 bilhões para R$ 19,9 bilhões;
- Gol em 03/2018: de R$ 113,3 bilhões para R$ 7,5 bilhões;
- Track & Field em 12/2022: de R$ 9,9 bilhões para R$ 1,6 bilhão.

A convenção do FF3 fica como variante da estimação (`convencao_ff3`) e como cenário (`sem_direitos_economicos`).

**Regra 0b: PN pela unit (Iguatemi, 12/2021 a 08/2022).** A PN não tem negociação própria nesses meses (IGTI4 só negocia desde 09/2022), e o FF3 a avaliava ao preço da ON. A unit IGTI11 é 1 ON + 2 PN; a composição foi conferida quando as três negociam (12/2022: 2,65 + 2 × 8,16 = 18,97 contra 18,50; 28/12/2023: 24,40 contra 24,38). O preço da PN passa a ser (IGTI11 − IGTI3) / 2, pelo último pregão do mês.

| Formação | Valor de mercado antes | Depois |
|---|---:|---:|
| 12/2021 | R$ 3,07 bilhões | R$ 4,86 bilhões |
| 03/2022 | R$ 2,97 bilhões | R$ 5,24 bilhões |
| 06/2022 | R$ 2,59 bilhões | R$ 4,60 bilhões |

O salto sem evento de 09/2022 (para R$ 5,22 bilhões, quando a IGTI4 começa a negociar) desaparece.

**Regra 1: erros de escala.** A quantidade de uma classe muda por uma potência exata de 10 e volta ao nível anterior. Foram corrigidos dois padrões:
- o salto e a volta são potências exatas, dentro de 3 meses;
- só a volta é exata, sem evento nem movimento do preço, depois de um nível que começou com um salto de 3 vezes ou mais no sentido oposto. É o caso da Iguatemi em 12/2021: a reorganização multiplicou as ações por 9,2, mas o documento traz 92.

Casos: CSN Mineração 03/2026 (×10), Iguatemi, IGB, Paranapanema, Telebras, Rossi, Azzas 2154, Grupo Mateus, Cruzeiro do Sul, Três Tentos e dois emissores fora da base.

**Regra 2: salto transitório.** O valor de mercado muda mais de *e* contra o retorno e reverte em uma ou duas formações. Só é restrito quando o FF3 mostra a causa:
- a quantidade muda mais de 10% sem evento registrado (Usiminas 2016, Marisa 2017, Cosan Logística 2017, TPI 2024 e 2025); ou
- o preço de uma classe ilíquida se repete em meses seguidos (Schulz).

Sem uma das duas causas, o salto é de preço real e a linha fica. Exemplo: a Recrusul em 2025, em que a PN subiu de R$ 1,09 para R$ 6,71 e a ON, que dá o retorno, de R$ 1,56 para R$ 2,34.

Na Cosan Logística, a subscrição documentada no E10 (direito de 0,2586 por ação) explica a passagem de 368 milhões para 463 milhões de ações em dezembro de 2017. Não explica os 1,055 bilhão de maio a setembro, que voltam em outubro.

**Regra 3: casos examinados.**
- **Odontoprev 06/2026:** houve incorporação com a Bradesco Saúde em maio de 2026. Na COTAHIST, o nome passa de ODONTOPREV a BRADSAUDE em 04/05/2026 e o ticker de ODPV3 a SAUD3, com ISIN novo, em 05/05/2026. O ITR 2T26 traz ativo de R$ 41,7 bilhões.
  - Os 2,92 bilhões de ações e o valor de mercado de R$ 42 bilhões são os da companhia combinada.
  - Os fundamentos da linha são do ITR 1T26, anterior à incorporação, por isso o valor de mercado fica nulo nessa linha.
  - A primeira versão desta pasta dizia "sem evento". A auditoria independente da v12.3 corrigiu a evidência (achado E2).
  - As formações de 03/2026 (janela que atravessa o evento) e de 06/2026 têm a marca `evento_societario_sem_alerta` na base.
- **Veste 03/2023:** grupamento visível no preço, com a quantidade só no documento seguinte.
- **Infracommerce 12/2025 e 03/2026:** o mesmo padrão.

Nas regras 2 e 3, o valor de mercado do mês fica nulo. `ln_me` e B/M ficam nulos só nessas linhas, que saem só do conjunto mercado.

**Destino de cada sinal** ([classificacao.csv](../didatico_v12_3_20261018/capitalizacao/classificacao.csv), [classificacao.json](../didatico_v12_3_20261018/capitalizacao/classificacao.json)). Nenhum dos 167 sinais fica sem destino.

| Destino | Sinais |
|---|---:|
| corrigido | 30 |
| restrito | 15 |
| resolvido pela correção do mês vizinho | 13 |
| mantido com motivo | 109 |

Motivos dos 109 sinais mantidos:

| Motivo | Sinais |
|---|---:|
| evento registrado no FF3 (grupamento, conversão, aumento de capital) | 13 |
| mudança de capital documentada que se mantém nos documentos seguintes (conversões de dívida em recuperação judicial) | 17 |
| mesmo preço bruto nos dois meses | 23 |
| nível do negócio (patrimônio pequeno, como Multiplus, Comgás, Padtec e LPS) | 52 |
| casos examinados (cisão do Éxito na GPA, TELB3 ilíquida com negociação real, aumento de capital da Marisa em homologação, PN da Recrusul) | 4 |

As regras de "mudança documentada" foram ajustadas sobre casos reais: o grupamento de 20 para 1 da João Fortes, o de 125 para 1 da PDG e a conversão em etapas da Oi.

**Rodado de novo sobre a v12.3** ([resumo_v12_3.json](../didatico_v12_3_20261018/capitalizacao/resumo_v12_3.json)): ficam 5 saltos com reversão. Quatro estão em linhas restritas; o quinto é o aumento de capital em homologação da Marisa (09/2024), fora do conjunto mercado.

**Limitações:**
- Enjoei e Livetech trazem a quantidade em milhares nos primeiros documentos, antes de entrarem na base. Como não há volta no período, não foram corrigidas.
- A PDG tem quantidades reais, mas preços de centavos. A escolha do pesquisador mantém essas linhas na principal, com o cenário `sem_preco_abaixo_1`.
- Os bytes do parquet corrigido mudam a cada gravação; o conteúdo é reproduzível, e a conferência é feita pelo conteúdo.

## 2. k das janelas da série B3 (`event_corrections.provider_return_from_series`)

**A opção:** papéis da série B3 suplementar (`<ticker>.B3`) são o próprio provedor, e suas janelas corrigidas não têm retorno original. Com a opção, k passa a ser tirado da própria série entre as duas pontas da janela, quando as duas estão no mesmo segmento de ajuste. O teste está em `tests/test_market_signals_events.py`.

**Efeito na v12.3: nenhum.** As 45 janelas corrigidas e não suspensas de papéis .B3 atravessam todas uma quebra de segmento da própria série. A série quebra justamente no evento que a correção documental reconstrói; em 19 delas falta a barra de uma das pontas, porque a série termina. O momento dessas linhas já era nulo pela regra do mesmo segmento.

A opção fica ligada; a trava mostra zero efeito. Uma ponte (o momento composto dos trechos de cada segmento com o retorno corrigido da janela) fica como possível melhoria, para 25 momentos.

## 3. Trava contra a v12.2 ([comparar_formacao_v12_3.py](comparar_formacao_v12_3.py), [trava_formacao_v12_3.json](trava_formacao_v12_3.json))

- Os retornos são idênticos.
- Só muda o `market_value`: 120 linhas da formação, 14 delas nulas.
- Todas as mudanças estão em meses da tabela de correções, com o valor da capitalização v12.3.
- Nenhum sinal de mercado muda.

## 4. Variantes de limiar da reconstrução pela B3 (item 2.5 do plano; escolha metodológica)

Em `variantes/limiar_3pp` e `variantes/limiar_10pp`, a formação é refeita com 3 pp e 10 pp no lugar dos 5 pp. Elas servem só de sensibilidade: entram como variantes da [estimação v12.3](../estimacao_v12_3_20261018/estimar_v12_3.py).

| Limiar | Linhas com sinal diferente da principal | Meses de beta pela B3 | Principal |
|---|---:|---:|---:|
| 3 pp | 1.138 | 7.824 | 5.949 |
| 10 pp | 579 | 5.038 | 5.949 |

## Como rodar (da raiz)

```
python data/research/ff3_capitalizacao_v12_3_20261018/corrigir.py
python data/audits/didatico_v12_3_20261018/capitalizacao/detectar.py
python data/audits/didatico_v12_3_20261018/capitalizacao/detectar.py data/research/ff3_capitalizacao_v12_3_20261018/capitalizacao_documental_contemporanea.parquet data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet _v12_3
python data/audits/didatico_v12_3_20261018/capitalizacao/classificar.py
python data/audits/formacao_v12_3_20261018/preparar_formacao_v12_3.py
cd data/audits/formacao_v12_3_20261018 && python -m marketdata formation formacao_v12_3.json && cd -
python data/audits/formacao_v12_3_20261018/comparar_formacao_v12_3.py
python data/audits/formacao_v12_3_20261018/preparar_formacao_v12_3.py 3     (e 10; depois a formação em variantes/limiar_<n>pp e
python data/audits/formacao_v12_3_20261018/comparar_formacao_v12_3.py data/audits/formacao_v12_3_20261018/variantes/limiar_<n>pp/resultado)
```

A formação leva cerca de 30 segundos. Use `MKL_THREADING_LAYER=sequential` no ambiente, como nas outras rodadas.
