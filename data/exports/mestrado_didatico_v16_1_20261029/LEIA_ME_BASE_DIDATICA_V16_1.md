# Base v16.1 (29/10/2026)

A v16.1 é a v16 com a **rodada contábil refeita inteira pela política de escopo v16.1** (decisão do pesquisador de 29/10/2026).

**O que muda.** Na v16, o bloco mecânico dos comparativos zerados da primeira consolidação tornou NA valores que usavam um comparativo consolidado zerado. Em 12 documentos havia uma entrada antiga de equivalência individual, lida no PDF, mas restrita à DRE. São documentos de primeira consolidação com o acumulado corrente igual nos dois escopos. A v16.1 estende essas entradas aos fluxos (DFC, DVA e DRA) das mesmas janelas, e os valores voltam. Os saldos continuam com a correção 7 da v16.

Painel, formação, base e estimação foram refeitos sobre essa rodada. A especificação principal continua a da v15.5: desde 2012 e t agrupado por companhia e data.

A [v16](../mestrado_didatico_v16_20261028/LEIA_ME_BASE_DIDATICA_V16.md) e o painel v16 ficam intactos, sem nenhum arquivo editado.

| Amostra | v16 | **v16.1** | **v16.1 desde 2012 (principal)** |
|---|---:|---:|---:|
| Básico (linhas / companhias) | 11.762 / 352 | **11.762 / 352** | **11.756 / 351** |
| Ampliado | 11.495 | **11.498** | **11.492** |
| Mercado | 9.505 | **9.508** | **9.508** |

**Arquivos da versão:**

- **Painel contábil v16.1:** 19.229 observações de 429 companhias.
  - Parquet em `data/exports/v16_1_20261029`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16_1.xlsx`, fora do git e refeito pelo exportador.
  - Política, rodada e comparador em [v16_1_20261029](../../audits/v16_1_20261029/LEIA_ME.md).
- **Formação:** a [v16.1](../../audits/formacao_v16_1_20261029/LEIA_ME.md).
- **Configuração:** [prepare_didactic_panel_v16_1.json](../../../examples/prepare_didactic_panel_v16_1.json), achatada a partir da v16.
- **Scripts da base:** [didatico_v16_1_20261029](../../audits/didatico_v16_1_20261029/LEIA_ME.md).
- **Estimação e análises:** [estimacao_v16_1_20261029](../../audits/estimacao_v16_1_20261029/LEIA_ME.md), com a configuração em [estimate_v16_1.json](../../../examples/estimate_v16_1.json).
- **Planilha:** [BASE_ESTUDO_MESTRADO_v16_1.xlsx](../../../BASE_ESTUDO_MESTRADO_v16_1.xlsx).
- **Cadeia inteira:** `python scripts/rodar_entrega.py data/audits/didatico_v16_1_20261029/cadeia_v16_1.json`.

## 1. O que mudou nos dados

**As 12 entradas estendidas**, todas de primeira consolidação. O documento anterior é só individual, e a primeira controlada é posterior ao período comparativo:

| Companhia | Documentos |
|---|---|
| Unipar | DFP 2016 v4 |
| Sabesp | ITR 1T24 e 2T24 |
| EMAE | ITR 2T11 e 3T11 |
| Priner | DFP 2016 |
| TIM S.A. | DFP 2020 e ITR 1T23 |
| Petz (Pet Center) | ITR 3T21 e DFP 2021 |
| Méliuz | ITR 3T20 e DFP 2020 |

**No painel.** Contra a v16, 100 células do PIT e 192 do reapresentado passam de NA para valor, todas nessas 7 companhias. São o fluxo de caixa operacional (TTM, crescimento, mesmo documento do ano anterior, FCO/ativo) e o que depende dele (capex TTM e dívida líquida sobre EBITDA estimado). Nenhuma observação entra ou sai.

Exemplo: o FCO TTM da Sabesp volta a 5.856.466 mil no 1T24 e 6.511.369 mil no 2T24. A v15.5 trazia valores inflados pelo comparativo zerado (6.252 mi no 1T24), e a v16 trazia NA.

**Na base.** As linhas são as mesmas da v16. Voltam ao ampliado, ao opcional e ao mercado as 3 linhas que a v16 tinha tirado por falta do FCO TTM:

| Companhia | Formação | FCO TTM |
|---|---|---|
| Sabesp | 30/06/2024 | 5.856.466 mil (1T24) |
| Sabesp | 30/09/2024 | 6.511.369 mil (2T24) |
| TIM S.A. | 30/06/2023 | 10.284.830 mil (1T23) |

Mudam também os limites de winsorização dessas datas e as colunas de histórico dessas companhias.

**O que não muda:**

- **Raia Drogasil 2012 e Mater Dei 2T22** continuam fora do básico. O acumulado corrente consolidado é muito diferente do individual, então o NA é o valor certo.
- **As outras 9 entradas antigas restritas à DRE** têm o acumulado corrente diferente nos dois escopos e ficam como estão: Raia 2016, Locamerica 2017, TIM DFP 2022, Sendas DFP 2019, Bemobi DFP 2020 e Boa Safra DFP 2022 ([PENDENCIAS](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md)).
- **Alertas de comparabilidade e correções de valor:** os da v16.

**Errata da v16.** No dicionário da v16, o texto de `beta_capm` cita a Méliuz entre as sucessoras da correção 5; a sucessora é a IMC (International Meal Company). A v16.1 corrige o texto.

## 2. Resultados

A especificação principal é a da v15.5: desde 2012, retorno de 3 meses, winsorização 1/99 e variante base. O t principal é o duplo nos modelos em painel e o de Newey-West no Fama-MacBeth, com o p pela t de Student. A tabela completa está em [analises/tabela_principal.csv](../../audits/estimacao_v16_1_20261029/v16_1/analises/tabela_principal.csv).

| Conjunto | Regressora | MQO com efeito de data | Efeitos fixos | Fama-MacBeth |
|---|---|---:|---:|---:|
| Básico | ROA | **3,18** | −0,60 | **2,95** |
| Ampliado | ROA | **3,63** | 0,23 | **2,92** |
| Ampliado | FCO/ativo | 2,02 (p = 0,048) | 0,70 | 1,21 |
| Mercado | ROA | **2,12** | 1,49 | 1,47 |
| Mercado | Momento 12-1 | **2,97** | 1,86 | **3,03** |
| Mercado | ln do valor de mercado | −1,20 | **−3,86** | **−2,55** |
| Mercado | Book-to-market | 1,15 | 1,17 | **−2,39** |

Os valores em negrito são significativos a 5% pela t de Student.

**Leitura: a mesma da v16.**

- Nenhum coeficiente da tabela cruza 5%; o FCO/ativo do ampliado no MQO fica na fronteira, como na v16 (p de 0,0486 para 0,0483).
- O maior desvio de t principal na tabela é 0,012.
- Os 14 coeficientes significativos são os mesmos.
- O R² incremental do MQO é 0,27, 0,37 e 0,63 ponto percentual no básico, no ampliado e no mercado.

**Wild cluster bootstrap por data** (pesos de Webb, 999 réplicas, semente 20261028):

- **MQO:** p menor que 5% para o ROA nos três conjuntos (o do mercado em 0,039), para o FCO/ativo do ampliado (0,037) e para o momento (0,001).
- **Efeitos fixos:** p menor que 5% para o ln do ativo no básico e no ampliado, para o ln do valor de mercado (0,001) e para o ROA no mercado (0,046); o momento fica em 0,055.

**Driscoll-Kraay:** para o ROA do mercado no MQO, o t é 2,11, 2,35 e 2,40 com L = 0, 1 e 3.

**Magnitude econômica (MQO).** Efeito de 1 desvio-padrão dentro da data no retorno trimestral:

| Regressora | Conjunto | Efeito de 1 dp |
|---|---|---:|
| ROA | Básico | 1,36 pp |
| ROA | Ampliado | 1,26 pp |
| Momento 12-1 | Mercado | 1,28 pp |
| ln do valor de mercado | Mercado | −1,56 pp |

**Fora da amostra** (teste de 2020 em diante, 26 datas):

- O R² é negativo em todos os conjuntos e modelos da especificação principal, e o Clark-West não rejeita: o maior t é 0,97.
- O IC de Spearman médio por data chega a 0,110.
- A carteira long-short só é significativa no MQO do mercado: 5,2 pp por trimestre, com t = 3,41.
- Na grade inteira, 83 de 2.412 especificações têm R² positivo (80 na v16); o maior é +0,0048 e a mediana, −0,0072.

## 3. Comparação com a v16

Os detalhes estão em [comparacao_resultados_v16_1_v16.json](../../audits/didatico_v16_1_20261029/comparacao_resultados_v16_1_v16.json).

**Grade inteira.** As 5.268 especificações dentro da amostra são as mesmas nas duas versões:

- **Mudança de t:** no máximo 0,026 com o t por companhia e 0,014 com o duplo.
- **Coeficiente:** muda no máximo 0,013.
- **Observações:** no máximo 3 a mais.
- **Cruzam 5%:** 1 coeficiente por critério, o PL/ativo dos efeitos fixos em amostras de robustez (t de −1,961 para −1,954 e de −1,960 para −1,955).
- **Sinal:** nenhum coeficiente significativo troca de sinal.

**Efeito só da extensão.** Comparando a amostra completa da v16.1 com a da v16, em 1.164 especificações, o coeficiente muda no máximo 0,010 e o t duplo, no máximo 0,014.

**Fora da amostra.** Nas 2.412 especificações, o R² fora muda no máximo 0,00014.

## Validações

- **Comparador do painel** ([comparacao_v16_1_v16.json](../../audits/v16_1_20261029/comparacao_v16_1_v16.json)): contra a v16, nenhuma célula fica sem causa. A única causa é `escopo_estendido_v16_1`.
  - **PIT:** 100 células de 7 companhias.
  - **Reapresentado:** 192 células de 7 companhias.
  - **ICPC 09:** só mudam as duas colunas da política de escopo.
- **Release:** passou na primeira tentativa. As lacunas internas vão de 28.145 para 28.138, sem nenhuma nova.
- **Formação** ([trava_formacao_v16_1.json](../../audits/formacao_v16_1_20261029/trava_formacao_v16_1.json)): são as mesmas 18.629 linhas.
  - As células mudam só nas linhas com célula alterada no painel.
  - Retornos, calendário, candidatos e seleção de instrumentos são idênticos.
  - Vale também para as variantes de limiar.
- **Base** ([trava_v16_1.json](../../audits/didatico_v16_1_20261029/trava_v16_1.json)): contra a v16, as linhas são as mesmas, e as 175 células diferentes têm causa lida fora da base:
  - 30 contábeis;
  - 66 de limites por data;
  - 79 de histórico da companhia.

  Nenhuma coluna é nova. No dicionário muda só `beta_capm`, pela errata.
- **Gretl** ([gretl_v16_1.json](../../audits/didatico_v16_1_20261029/gretl_v16_1.json)): as contagens no `gretlcli` são iguais às da base.
- **Selo** ([selo_v16_1.json](../../audits/didatico_v16_1_20261029/selo_v16_1.json)): conferem byte a byte a base, a formação, a estimação e o painel v16.1, além da base e do painel v16 e da capitalização v15.3.

## Limitações que permanecem

As limitações estão na aba Limitações da planilha:

- **Sobrevivência.**
- **Conjunto mercado:** é uma subamostra mais saudável.
- **PL negativo:** domina as caudas.
- **Pouca variação interna:** ln do ativo e ln do valor de mercado variam pouco dentro da empresa.
- **Teste curto:** 26 datas fora da amostra.
- **Bloco mecânico dos comparativos zerados:** onde não há entrada de equivalência na política de escopo, ele ainda torna o valor NA. É o caso das 9 entradas restritas à DRE com acumulado diferente e dos casos sem entrada.

## Como rodar (da raiz, ambiente P314)

```
python scripts/rodar_entrega.py data/audits/didatico_v16_1_20261029/cadeia_v16_1.json --desde copia
python scripts/rodar_entrega.py data/audits/didatico_v16_1_20261029/cadeia_v16_1.json --desde selo
```

- **Primeiro comando:** refaz tudo depois da rodada contábil, que leva cerca de 3 horas e roda em `C:/motor_execucoes`. Para refazer também a política e a rodada, rode sem `--desde`. A preparação, o release e a estimação recusam uma saída existente.
- **Segundo comando:** sela de novo, depois de escrever este LEIA_ME.
