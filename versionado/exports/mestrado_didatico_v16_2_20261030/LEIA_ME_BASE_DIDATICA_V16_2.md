# Base v16.2 (30/10/2026)

A v16.2 é a v16.1 com a **rodada contábil refeita inteira pela política de escopo v16.2** (decisão do pesquisador de 30/10/2026).

**O que muda.** A v16.1 estendeu aos fluxos 12 das 21 entradas antigas de equivalência individual restritas à DRE. A v16.2 estende mais 7, por outro critério: nenhum documento do ano comparativo publicou consolidado nas demonstrações de fluxo, então o comparativo consolidado não apresentado é o próprio individual. O ITR 1T16 da Raia Drogasil, que não tinha entrada, ganha uma, com a mesma evidência.

Painel, formação, base e estimação foram refeitos sobre essa rodada. A especificação principal continua a da v15.5: desde 2012 e t agrupado por companhia e data.

A [v16.1](../mestrado_didatico_v16_1_20261029/LEIA_ME_BASE_DIDATICA_V16_1.md) e o painel v16.1 ficam intactos, sem nenhum arquivo editado.

| Amostra | v16.1 | **v16.2** | **v16.2 desde 2012 (principal)** |
|---|---:|---:|---:|
| Básico (linhas / companhias) | 11.762 / 352 | **11.762 / 352** | **11.756 / 351** |
| Ampliado | 11.498 | **11.500** | **11.494** |
| Mercado | 9.508 | **9.510** | **9.510** |

**Arquivos da versão:**

- **Painel contábil v16.2:** 19.229 observações de 429 companhias.
  - Parquet em `data/exports/v16_2_20261030`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16_2.xlsx`, fora do git e refeito pelo exportador.
  - Política, rodada e comparador em [v16_2_20261030](../../audits/v16_2_20261030/LEIA_ME.md).
- **Formação:** a [v16.2](../../audits/formacao_v16_2_20261030/LEIA_ME.md).
- **Configuração:** [prepare_didactic_panel_v16_2.json](../../../examples/prepare_didactic_panel_v16_2.json), achatada a partir da v16.1.
- **Scripts da base:** [didatico_v16_2_20261030](../../audits/didatico_v16_2_20261030/LEIA_ME.md).
- **Estimação e análises:** [estimacao_v16_2_20261030](../../audits/estimacao_v16_2_20261030/LEIA_ME.md), com a configuração em [estimate_v16_2.json](../../../examples/estimate_v16_2.json).
- **Planilha:** [BASE_ESTUDO_MESTRADO_v16_2.xlsx](../../../BASE_ESTUDO_MESTRADO_v16_2.xlsx).
- **Cadeia inteira:** `python scripts/rodar_entrega.py data/audits/didatico_v16_2_20261030/cadeia_v16_2.json`.

## 1. O que mudou nos dados

**As 8 entradas:**

| Companhia | Documentos | Mudança |
|---|---|---|
| Raia Drogasil | ITR 2T16 e 3T16 | estendidas |
| Raia Drogasil | ITR 1T16 | **nova** (consolidação desde 01/10/2015, aquisição da 4Bio) |
| Locamerica | ITR 2T17, ITR 3T17 e DFP 2017 | estendidas |
| Bemobi | DFP 2020 | estendida |
| Boa Safra | DFP 2022 | estendida |

**No painel.** Contra a v16.1, 98 células do PIT e 74 do reapresentado mudam, todas nessas 4 companhias e com a mesma causa. Nenhuma observação entra ou sai. No PIT, 71 passam de NA para valor. As outras 27 são da Raia em 2016-03-31: a entrada nova troca a rota do TTM, e os valores mudam por arredondamento (no máximo 2 mil, ou 0,002%; o lucro total TTM vai de 359.590 para 359.589 mil).

**Na base.** As linhas são as mesmas da v16.1. Voltam ao ampliado, ao opcional e ao mercado 2 linhas da Raia Drogasil:

| Formação | Demonstração | FCO TTM | FCO/ativo | Crescimento da receita |
|---|---|---:|---:|---:|
| 30/06/2016 | ITR 1T16 | 410.305 mil | 9,19% | 27,84% |
| 31/12/2016 | ITR 3T16 | 538.617 mil | 11,13% | 27,33% |

Mudam também os limites de winsorização dessas datas e as colunas de histórico da companhia. Nas outras 3 companhias, a extensão só preenche no painel as comparações do FCO com o ano anterior, e a base não muda.

**O que não muda:**

- **TIM (DFP 2022) e Sendas (DFP 2019)** não foram estendidas. Na TIM, os ITR de 2021 publicam os dois escopos e as subcontas do DFC diferem em até 1,1 bilhão (FiberCo); na Sendas, não há documento de 2018 no acervo. O NA fica como ausência justificada.
- **Locamerica nas formações de 30/09/2017 e 31/12/2017** continua fora do ampliado e do mercado. O FCO TTM é NA por outro mecanismo: `scope_transition_blocked` no acumulado do ano anterior. A entrada estendida não alcança esse caso.
- **Raia Drogasil 2012 e Mater Dei 2T22** continuam fora do básico. O acumulado corrente consolidado é muito diferente do individual, então o NA é o valor certo.
- **Alertas de comparabilidade e correções de valor:** os da v16.
- **Dicionário:** nenhuma variável muda.

## 2. Resultados

A especificação principal é a da v15.5: desde 2012, retorno de 3 meses, winsorização 1/99 e variante base. O t principal é o duplo nos modelos em painel e o de Newey-West no Fama-MacBeth, com o p pela t de Student. A tabela completa está em [analises/tabela_principal.csv](../../audits/estimacao_v16_2_20261030/v16_2/analises/tabela_principal.csv).

| Conjunto | Regressora | MQO com efeito de data | Efeitos fixos | Fama-MacBeth |
|---|---|---:|---:|---:|
| Básico | ROA | **3,18** | −0,60 | **2,95** |
| Ampliado | ROA | **3,63** | 0,23 | **2,92** |
| Ampliado | FCO/ativo | 2,02 (p = 0,048) | 0,70 | 1,21 |
| Mercado | ROA | **2,12** | 1,49 | 1,47 |
| Mercado | Momento 12-1 | **2,96** | 1,85 | **3,04** |
| Mercado | ln do valor de mercado | −1,22 | **−3,87** | **−2,55** |
| Mercado | Book-to-market | 1,14 | 1,16 | **−2,40** |

Os valores em negrito são significativos a 5% pela t de Student.

**Leitura: a mesma da v16.1.**

- Nenhum coeficiente da tabela cruza 5%; o FCO/ativo do ampliado no MQO fica na fronteira, como na v16.1 (p de 0,0483 para 0,0484).
- O maior desvio de t principal na tabela é 0,018.
- Os 14 coeficientes significativos são os mesmos.
- O R² incremental do MQO é 0,27, 0,37 e 0,63 ponto percentual no básico, no ampliado e no mercado.

**Wild cluster bootstrap por data** (pesos de Webb, 999 réplicas, semente 20261028):

- **MQO:** p menor que 5% para o ROA nos três conjuntos (o do mercado em 0,039), para o FCO/ativo do ampliado (0,037) e para o momento (0,001).
- **Efeitos fixos:** p menor que 5% para o ln do ativo no básico e no ampliado, para o ln do valor de mercado (0,001) e para o ROA no mercado (0,046); o momento fica em 0,056.

**Driscoll-Kraay:** para o ROA do mercado no MQO, o t é 2,12, 2,35 e 2,41 com L = 0, 1 e 3.

**Magnitude econômica (MQO).** Efeito de 1 desvio-padrão dentro da data no retorno trimestral:

| Regressora | Conjunto | Efeito de 1 dp |
|---|---|---:|
| ROA | Básico | 1,36 pp |
| ROA | Ampliado | 1,26 pp |
| Momento 12-1 | Mercado | 1,28 pp |
| ln do valor de mercado | Mercado | −1,59 pp |

**Fora da amostra** (teste de 2020 em diante, 26 datas):

- O R² é negativo em todos os conjuntos e modelos da especificação principal, e o Clark-West não rejeita: o maior t é 0,97.
- O IC de Spearman médio por data chega a 0,110.
- A carteira long-short só é significativa no MQO do mercado: 5,2 pp por trimestre, com t = 3,40.
- Na grade inteira, 83 de 2.412 especificações têm R² positivo, como na v16.1; o maior é +0,0048 e a mediana, −0,0072.

## 3. Comparação com a v16.1

Os detalhes estão em [comparacao_resultados_v16_2_v16_1.json](../../audits/didatico_v16_2_20261030/comparacao_resultados_v16_2_v16_1.json).

**Grade inteira.** As 5.268 especificações dentro da amostra são as mesmas nas duas versões:

- **Mudança de t:** no máximo 0,034 com o t por companhia e 0,022 com o duplo.
- **Coeficiente:** muda no máximo 0,017.
- **Observações:** no máximo 2 a mais.
- **Cruzam 5%:** 1 coeficiente só com o t por companhia, o PL/ativo dos efeitos fixos numa amostra de robustez (t de −1,954 para −1,967); nenhum com o duplo.
- **Sinal:** nenhum coeficiente significativo troca de sinal.

**Efeito só da v16.2.** Comparando a amostra completa da v16.2 com a da v16.1, em 1.164 especificações, o coeficiente muda no máximo 0,016 e o t duplo, no máximo 0,022.

**Fora da amostra.** Nas 2.412 especificações, o R² fora muda no máximo 0,00016.

## Validações

- **Comparador do painel** ([comparacao_v16_2_v16_1.json](../../audits/v16_2_20261030/comparacao_v16_2_v16_1.json)): contra a v16.1, nenhuma célula fica sem causa. A única causa é `escopo_estendido_v16_2`.
  - **PIT:** 98 células de 4 companhias.
  - **Reapresentado:** 74 células de 4 companhias.
  - **ICPC 09:** só mudam as duas colunas da política de escopo.
- **Release:** passou na primeira tentativa. As lacunas internas vão de 28.138 para 28.127, sem nenhuma nova. As 9 contagens por causa que sobem são lacunas que trocam de causa, explicadas no [LEIA_ME do painel](../../audits/v16_2_20261030/LEIA_ME.md).
- **Formação** ([trava_formacao_v16_2.json](../../audits/formacao_v16_2_20261030/trava_formacao_v16_2.json)): são as mesmas 18.629 linhas.
  - As células mudam só nas linhas com célula alterada no painel.
  - Retornos, calendário, candidatos e seleção de instrumentos passam na trava.
  - Vale também para as variantes de limiar.
- **Base** ([trava_v16_2.json](../../audits/didatico_v16_2_20261030/trava_v16_2.json)): contra a v16.1, as linhas são as mesmas, e as 174 células diferentes têm causa lida fora da base:
  - 44 contábeis, todas da Raia Drogasil;
  - 75 de limites por data;
  - 55 de histórico da companhia.

  Nenhuma coluna é nova, e o dicionário não muda.
- **Gretl** ([gretl_v16_2.json](../../audits/didatico_v16_2_20261030/gretl_v16_2.json)): as contagens no `gretlcli` são iguais às da base.
- **Selo** ([selo_v16_2.json](../../audits/didatico_v16_2_20261030/selo_v16_2.json)): conferem byte a byte a base, a formação, a estimação e o painel v16.2, além da base e do painel v16.1 e da capitalização v15.3.

## Limitações que permanecem

As limitações estão na aba Limitações da planilha:

- **Sobrevivência.**
- **Conjunto mercado:** é uma subamostra mais saudável.
- **PL negativo:** domina as caudas.
- **Pouca variação interna:** ln do ativo e ln do valor de mercado variam pouco dentro da empresa.
- **Teste curto:** 26 datas fora da amostra.
- **Bloco mecânico dos comparativos zerados:** onde não há entrada de equivalência na política de escopo, ele ainda torna o valor NA. É o caso da TIM, da Sendas e dos casos sem entrada.

## Como rodar (da raiz, ambiente P314)

```
python scripts/rodar_entrega.py data/audits/didatico_v16_2_20261030/cadeia_v16_2.json --desde copia
python scripts/rodar_entrega.py data/audits/didatico_v16_2_20261030/cadeia_v16_2.json --desde selo
```

- **Primeiro comando:** refaz tudo depois da rodada contábil, que leva cerca de 2 horas e meia e roda em `C:/motor_execucoes`. Para refazer também a política e a rodada, rode sem `--desde`. A preparação, o release e a estimação recusam uma saída existente.
- **Segundo comando:** sela de novo, depois de escrever este LEIA_ME.
