# Base v15.3 (27/10/2026)

A v15.3 responde à auditoria da base v15.2 de 27/10/2026. A auditoria conferiu as identidades, a winsorização, as marcas, o CSV do Gretl e a planilha. Ela achou dois pontos:

- **Escala do valor de mercado:** 8 linhas de 6 companhias tinham o valor de mercado cerca de 1000 vezes abaixo (ou 100 vezes acima) do correto.
- **Inferência:** os t publicados agrupam só por companhia, mas os retornos de um mesmo trimestre andam juntos.

A v15.3 corrige a escala e acrescenta os t agrupados por data e por companhia e data. **Nenhuma linha, regra, filtro ou coluna muda.** A [v15.2](../mestrado_didatico_v15_2_20261026/LEIA_ME_BASE_DIDATICA_V15_2.md) fica intacta, sem nenhum arquivo editado.

- **Capitalização:** a [v15.3](../../research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md), que é a da v15 com a quantidade de ações corrigida por potência de 10 em 11 companhias (127 meses).
- **Formação:** a [v15.3](../../audits/formacao_v15_3_20261027/LEIA_ME.md), que é a da v15.1 com só o valor de mercado trocado (39 linhas de 11 companhias). O painel contábil continua o da [v15.1](../v15_1_20261026/manifest.json).
- **Configuração:** [prepare_didactic_panel_v15_3.json](../../../examples/prepare_didactic_panel_v15_3.json), que herda da v15.2.
- **Scripts:** [didatico_v15_3_20261027](../../audits/didatico_v15_3_20261027/LEIA_ME.md). A estimação está em [estimacao_v15_3_20261027](../../audits/estimacao_v15_3_20261027/LEIA_ME.md).
- **Critérios mantidos:** todos os da v15.2.

| Amostra | v15.2 | **v15.3** |
|---|---:|---:|
| Básico (linhas / companhias) | 11.762 / 351 | **11.762 / 351** |
| Ampliado | 11.496 | **11.496** |
| Mercado | 9.501 | **9.501** |
| Linhas com `capitalizacao_corrigida` | 10 | **18** |
| Quebras de escala do valor de mercado (portão de qualidade) | 7 | **0** |

## 1. Escala do valor de mercado

**A causa.** O FF3 só sabe se um ITR ou DFP está em unidades ou em milhares comparando-o com o FRE da companhia. Antes do primeiro FRE (marca `sem_fre_para_comparar`), ele assumia unidades. Nas companhias listadas por volta de 2020 e 2021, os primeiros ITR estavam em milhares, e a quantidade de ações ficou 1000 vezes abaixo até o primeiro FRE. Na Automob, um documento trouxe a quantidade 100 vezes acima por seis meses, e depois ela voltou ao nível anterior. A regra da correção (salto e volta, nível até a quebra) e o que ficou de fora estão no [LEIA_ME da capitalização v15.3](../../research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md).

**As 8 linhas da base.** Todas estão no conjunto ampliado e fora do conjunto mercado, porque nenhuma tem beta (listagem recente, sem histórico de retornos).

| Companhia | Formação | Valor de mercado v15.2 → v15.3 (R$ milhões) | B/M v15.2 → v15.3 |
|---|---|---:|---:|
| Allpark (024953) | 31/03/2021 | 1,5 → 1.501,7 | 457,5 → 0,457 |
| Lojas Quero Quero (025038) | 31/03/2021 | 2,9 → 2.869,3 | 167,1 → 0,167 |
| D1000 (025046) | 31/03/2021 | 0,4 → 449,3 | 1.860,8 → 1,861 |
| Allied (025330) | 31/12/2021 | 1,6 → 1.584,5 | 961,6 → 0,962 |
| Allied (025330) | 31/03/2022 | 1,3 → 1.333,7 | 1.133,4 → 1,133 |
| Terra Santa (026000) | 31/03/2022 | 2,5 → 2.501,9 | 278,2 → 0,278 |
| Automob (027707) | 31/12/2025 | 47.168,1 → 471,7 | 0,044 → 4,398 |
| Automob (027707) | 31/03/2026 | 48.873,0 → 488,7 | 0,041 → 4,131 |

O `ln_me` muda pelo logaritmo do mesmo fator (+6,91 nas seis linhas multiplicadas por 1000, −4,61 nas duas da Automob), e a marca `capitalizacao_corrigida` passa a valer nessas linhas.

**O que muda também fora delas.** Os limites de winsorização do B/M são por data e calculados sobre toda a população elegível da formação, que inclui linhas fora da base. Nas 5 datas com linha da formação alterada (31/03/2021, 31/12/2021, 31/03/2022, 31/12/2025 e 31/03/2026), o limite do B/M muda. Por isso mudam também:

- o `bm_winsor` de 22 linhas, 11 delas no conjunto mercado;
- o `bm_winsor_w25` de 37 linhas, 25 delas no conjunto mercado.

Nenhuma outra variável, data ou limite muda.

**A checagem nova.** O portão de qualidade ganhou a checagem `escala_valor_mercado`. Ela procura, entre formações vizinhas da companhia, valor de mercado que mude cerca de 100 ou 1000 vezes além do retorno da janela entre elas. Na v15.2 ela acha 7 quebras, e na v15.3 nenhuma. O `abrir_no_gretl.inp` conta, por trimestre civil, as variações de `ln_me` acima de 30 vezes além do retorno: eram 8 na v15.2, 7 delas erros de escala. A que fica na v15.3 é um aumento de capital em recuperação judicial, não escala.

## 2. Efeito nos resultados

([comparacao_resultados_v15_3_v15_2.json](../../audits/didatico_v15_3_20261027/comparacao_resultados_v15_3_v15_2.json))

- **Básico e ampliado: iguais aos da v15.2.**
  - São 2.052 especificações dentro da amostra, 1.368 fora e 180 pares na mesma amostra. A maior diferença de t é 1,3e-10, e o número de observações é o mesmo.
  - A exceção é a amostra `sem_capitalizacao_corrigida`, que perde as 8 linhas: passa de 11.752 para 11.744 no básico.
- **Conjunto mercado: muda pouco, só pelo `bm_winsor`.**
  - A maior mudança de t é 0,29, no B/M do Fama-MacBeth com winsorização 2,5/97,5 (retorno: −2,05 → −2,25).
  - Nas especificações principais (retorno, 1/99, variante base), o B/M fica com t de 2,17 no MQO com efeito de data, 1,93 nos efeitos fixos e −2,37 no Fama-MacBeth (era −2,48).
  - Um coeficiente cruza 5% em toda a grade: `ln_assets` no MQO do conjunto mercado, amostra `sem_sinal_mercado_ajustado`, excesso sobre o Ibovespa (t de 1,969 para 1,960). Nenhum coeficiente significativo troca de sinal.
- **Fora da amostra:** 82 das 2.304 especificações têm R² positivo (eram 83). O maior continua +0,0047, e a mediana −0,0073. A leitura da v15.2 não muda: não há capacidade preditiva relevante sobre a média histórica.

## 3. Agrupamento dos erros-padrão

A estimação acrescenta, em cada coeficiente do MQO com efeito de data e dos efeitos fixos de companhia e data, dois erros-padrão:

- **por data** (`ep_data`, `t_data`, `p_data`);
- **por companhia e por data** (`ep_duplo`, `t_duplo`, `p_duplo`), de Cameron, Gelbach e Miller (2011).

O coeficiente e o t por companhia continuam os de antes. A definição e os testes estão no [LEIA_ME da estimação](../../audits/estimacao_v15_3_20261027/LEIA_ME.md). O Fama-MacBeth, que já trata a correlação entre companhias na data, não ganha colunas novas.

Na grade inteira, os coeficientes significativos a 5% são:

| Agrupamento | Coeficientes significativos a 5% |
|---|---:|
| Por companhia (o de antes) | 861 de 3.360 |
| Por data | 772 |
| Por companhia e data | 634 |

Com o agrupamento duplo, 227 deixam de ser significativos e nenhum passa a ser. O t duplo é, na mediana, 0,83 do t por companhia. A variância dupla foi positiva em todos os coeficientes.

Nas especificações principais (retorno, amostra completa, 1/99, variante base; [tabela completa](../../audits/didatico_v15_3_20261027/t_agrupamentos_principais_v15_3.csv)):

| Conjunto e modelo | Regressora | t por companhia | t por data | t duplo |
|---|---|---:|---:|---:|
| Básico, MQO | ROA | 4,85 | 3,11 | 3,18 |
| Ampliado, MQO | ROA | 3,52 | 3,35 | 3,33 |
| Ampliado, MQO | FCO/ativo | 2,71 | 2,03 | 1,98 |
| Mercado, MQO | ROA | 2,67 | 2,07 | 2,10 |
| Mercado, MQO | FCO/ativo | 2,22 | 1,90 | 1,86 |
| Mercado, MQO | B/M | 2,17 | 0,93 | 1,14 |
| Mercado, MQO | momento | 4,18 | 3,10 | 2,97 |
| Mercado, efeitos fixos | momento | 2,56 | 2,00 | 1,85 |
| Mercado, efeitos fixos | ln_me | −5,43 | −3,99 | −3,88 |

**Leitura:**

- O ROA no básico e no ampliado e o momento no MQO continuam significativos com o agrupamento duplo.
- O B/M e o FCO/ativo do conjunto mercado no MQO e o momento nos efeitos fixos deixam de ser significativos a 5%.
- A amostra desde 2012 dá os mesmos números no conjunto mercado, que não tem linhas de 2011.

A planilha mostra essa tabela na aba Resultados.

## Validações

- **Trava** ([trava_v15_3.json](../../audits/didatico_v15_3_20261027/trava_v15_3.json)): mesmas 11.762 chaves, sem coluna nova nem retirada, e só mudam as células acima.
  - Nas 8 linhas, cada coluna muda pelo fator exato da potência de 10.
  - Nos 970 limites de winsorização de cada arquivo, mudam só os 5 do B/M nas datas afetadas.
  - No dicionário, mudam só as quatro entradas (`market_value`, `ln_me`, `bm`, `capitalizacao_corrigida`).
  - Nos cenários, muda só `sem_capitalizacao_corrigida`, com 8 linhas a menos.
  - O estado por companhia e data não muda.
  - O CSV do Gretl confere célula a célula com a base.
- **Formação** ([manifesto](../../audits/formacao_v15_3_20261027/resultado/manifest.json)): com a capitalização v15, o valor de mercado recalculado reproduz exatamente o do painel v15.1. Com a v15.3, mudam só as 39 linhas dos meses corrigidos: 37 multiplicadas por 1000 e 2 divididas por 100.
- **Estimação:** antes da grade, o `in_sample` novo reproduz o da v11 (maior diferença relativa 8,3e-15).
- **Gretl** ([gretl_v15_3.json](../../audits/didatico_v15_3_20261027/gretl_v15_3.json)): no `gretlcli`, as contagens da v15.2, as 18 linhas com capitalização corrigida e a contagem de variações de escala são iguais às da base.
- **Selo** ([selo_v15_3.json](../../audits/didatico_v15_3_20261027/selo_v15_3.json)): conferem byte a byte as saídas e os insumos da base, a formação v15.3 e as suas origens, a capitalização v15.3 e os 17 arquivos do painel v15.1. Os arquivos escritos depois do manifesto (Gretl, calendário, este LEIA_ME) têm o sha256 registrado.
- **Planilha:** [BASE_ESTUDO_MESTRADO_v15_3.xlsx](../../../BASE_ESTUDO_MESTRADO_v15_3.xlsx). A escala e o agrupamento estão nas abas Resultados, Qualidade e Limitações. O painel continua em `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx`.

## Limitações que permanecem

- **Quebra para baixo sem volta:** a classe especial da Copel (PNC, 2026-05) fica registrada e não é corrigida. O efeito é de R$ 15.885 num valor de R$ 47 bilhões.
- **Escala indeterminada sem potência de 10 exata:** Allied em 2021-04 e D1000 de 2020-08 a 2020-10 ficam como estão. Nenhum desses meses é de formação da base.
- **Divergências contra a série de capitalização da B3** sem quebra exata (Blue Tech, Viver, Contax, Springer e outras): pedem verificação documental. Não há evidência de erro de escala, e elas ficam fora desta versão.

## Decisões metodológicas propostas

1. **Inferência com o agrupamento duplo** (recomendado). Proposta: relatar o t por companhia e data como principal no MQO com efeito de data e nos efeitos fixos, mantendo o t por companhia para comparar com as versões anteriores. A escolha é do pesquisador.
2. **Período principal desde 2012** (recomendado desde a v15.2). A base completa fica.
3. Itens já abertos: a última versão disponível em cada formação (não recomendada), a B5 e os casos documentais pendentes da v15.

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
sh data/audits/didatico_v15_3_20261027/rodar_base_v15_3.sh
python data/audits/didatico_v15_3_20261027/selar_entrega_v15_3.py
```

O primeiro comando roda a capitalização (idempotente), a formação, as marcas, a configuração, a preparação, a trava, o Gretl, a estimação, as comparações, a planilha e o selo. A preparação recusa uma entrega existente. Para refazer só da estimação em diante, use `desde_a_estimacao`. O segundo comando sela de novo, para registrar o sha256 deste LEIA_ME.
