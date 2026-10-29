# Base v16 (29/10/2026)

A v16 é a entrega única do plano v16 (fases 1 a 5). A **rodada contábil foi refeita inteira**, com as mudanças abaixo, e o painel contábil passa a ser o v16:

- a Rumo Logística (BR_CVM_023450), antecessora da Rumo S.A., entra no painel;
- entram as correções contábeis conferidas na Fase 1;
- o comparativo consolidado zerado da primeira consolidação deixa de ser lido como zero real.

Formação, base e estimação foram refeitas sobre esse painel. A estimação agora é feita pelo módulo `marketdata/estimation`, com o bootstrap selvagem também nos efeitos fixos. A especificação principal continua a da v15.5: desde 2012 e t agrupado por companhia e data.

A [v15.5](../mestrado_didatico_v15_5_20261028/LEIA_ME_BASE_DIDATICA_V15_5.md) e o painel v15.1 ficam intactos, sem nenhum arquivo editado.

| Amostra | v15.5 | **v16** | **v16 desde 2012 (principal)** |
|---|---:|---:|---:|
| Básico (linhas / companhias) | 11.762 / 351 | **11.762 / 352** | **11.756 / 351** |
| Ampliado | 11.490 | **11.495** | **11.489** |
| Mercado | 9.498 | **9.505** | **9.505** |

**O número de linhas do básico é igual por coincidência:** entram 4 linhas da Rumo Logística e saem 4 linhas de outras companhias (seção 1).

**Arquivos da versão:**

- **Painel contábil v16:** 19.229 observações de 429 companhias.
  - Parquet em `data/exports/v16_20261028`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16.xlsx`, fora do git e refeito pelo exportador.
  - Rodada e comparador em [v16_20261028](../../audits/v16_20261028/LEIA_ME.md).
- **Formação:** a [v16](../../audits/formacao_v16_20261028/LEIA_ME.md).
- **Configuração:** [prepare_didactic_panel_v16.json](../../../examples/prepare_didactic_panel_v16.json), achatada a partir da v15.5.
- **Scripts da base:** [didatico_v16_20261028](../../audits/didatico_v16_20261028/LEIA_ME.md).
- **Estimação e análises:** [estimacao_v16_20261028](../../audits/estimacao_v16_20261028/LEIA_ME.md), com a configuração em [estimate_v16.json](../../../examples/estimate_v16.json).
- **Planilha:** [BASE_ESTUDO_MESTRADO_v16.xlsx](../../../BASE_ESTUDO_MESTRADO_v16.xlsx).
- **Cadeia inteira:** `python scripts/rodar_entrega.py data/audits/didatico_v16_20261028/cadeia_v16.json`.

## 1. O que mudou nos dados

### Rumo Logística (decisão do pesquisador no plano v16)

A Rumo Logística absorveu a ALL em 01/04/2015 e foi incorporada pela Rumo S.A. em 31/12/2016. O papel dela, a RUMO3 de 01/04/2015 a 10/03/2017, estava dentro da série RAIL3.B3 e não pertencia a nenhuma companhia do projeto.

**Linhas e conjuntos:**

- **Painel:** 12 observações, de 2013-12-31 a 2016-09-30.
- **Formação:** 11 linhas.
- **Base:** 4 linhas, de 31/12/2015 a 30/09/2016, todas no ampliado.
  - Nenhuma está no mercado: a companhia não tem capitalização documental do FF3, então o B/M fica nulo.
  - Duas formações ficam de fora porque o retorno não está disponível: 30/09/2015 (preços ou datas inválidos) e 31/12/2016 (o pregão de saída não é observado).

**Alertas de comparabilidade.** As 7 formações de 30/09/2015 a 31/03/2017 têm o alerta. O espelho do evento EVT023 da Cosan Logística coincide com a regra escrita (`event_breaks`). Nas linhas da base, o crescimento da receita vai de 80% a 477%, porque mistura antes e depois da absorção da ALL.

**Cancelamento do registro.** O registro na CVM foi cancelado em 19/12/2016, antes do último pregão. As formações seguintes têm a marca `janela_apos_cancelamento_registro`. Nenhuma delas está na base.

**Emenda do beta da Rumo S.A.** A conversão RUMO3 → RAIL3, de 1 para 1, está documentada no IPE da CVM. O beta da RAIL3 passa a usar os meses da RUMO3 (correção 5 abaixo).

**Cenário:** `sem_novas_v16` (11.758 linhas) é a base sem a Rumo Logística.

### Correções do motor contábil (Fase 1, cada uma atrás de chave nova)

| Correção | O que muda |
|---|---|
| 1. Invariância do DFC pelo escopo efetivo | A conferência dos totais do DFC entre métodos usa o escopo efetivamente usado: 4 escopos individuais herdados, 47 células do PIT (5 delas também com causa mecânica) |
| 3. Janela substituída | A JBS em 2016-03-31: 2 células de capex, que saem da versão substituída |
| 4. ITR 2026 da TIM | Comparativos dos ITR 1T26 e 2T26 na política de escopo, lidos no PDF. A TIM em 30/06/2026 entra no ampliado e no mercado |
| Decisão 1 | Crescimento pelo comparativo individual quando o consolidado vem zerado e o acumulado corrente é igual nos dois escopos (lido no PDF): TIM S.A. de 1T21 a 3T21 e Unicasa 2T13. A TIM entra no ampliado em 30/06, 30/09 e 31/12/2021 |
| 7. Saldo individual do ano anterior | Ver "Comparativos zerados" abaixo |

### Comparativos zerados na primeira consolidação (achado novo da Fase 5)

**O problema.** Quando uma companhia publica o primeiro consolidado, os dados abertos da CVM podem trazer o comparativo consolidado do período anterior todo zerado, enquanto o individual do mesmo documento tem valores. Até a v15.5, o motor lia esse zero como um valor real.

**Exemplo: Sabesp no ITR 1T24.** O FCO TTM somava o FY23 consolidado (4.854 mi) e o 3M24 (1.397 mi) e descontava um 3M23 consolidado igual a zero. O resultado eram 6.252 mi. O 3M23 individual do mesmo ITR é 395 mi, então o TTM ficava cerca de 7% acima. No 2T24, o comparativo omitido era de 1.513 mi, e o TTM ficava cerca de 23% acima.

**Alcance.** A varredura (`varrer_comparativos_zerados_v16.py`) achou 85 documentos de 29 companhias.

**Tratamento:**

- **Catálogo documental v7:** regras `mark_not_reported_window` que anulam esses comparativos, em dois blocos que se rejeitam separadamente.
  - **Conferido no PDF** (causa `curadoria_pdf`): 1.575 regras `REVIEWED_COMPARATIVE_*`, mais 6 entradas da política de escopo (TIM e Unicasa) que recuperam o valor pelo comparativo individual.
  - **Mecânico** (causa `comparativo_zerado_mecanico`): 12.683 regras `MECHANICAL_ZERO_COMPARATIVE_*`, do mesmo padrão e sem leitura do PDF, mais 11 entradas da política de escopo.
- **Correção 7:** o comparativo anulado por essas regras continua acionando a regra da v14 do saldo individual do ano anterior, como o zero acionava. A chave é `prior_year_balance_zero_comparative_rules`, e a marca, `ativo_anterior_individual`.
  - Sem ela, 6 linhas perdiam o ativo médio e saíam da base: Sabesp 2024-03, CSU 2024-03, Locamerica 2018-03, TIM 2023-03, Petz 2022-03 e Mater Dei 2022-03.
  - Com ela, essas 6 linhas ficam com os valores da v15.1.

**O bloco mecânico torna valores nulos, não os corrige.** Onde não há entrada na política de escopo, o valor que usava o zero vira NA. O efeito na base:

- **Saem do básico 4 linhas:**
  - Raia Drogasil em 30/06, 30/09 e 31/12/2012: o TTM do lucro usava o zero, e o ROA fica NA (lacuna interna);
  - Mater Dei em 30/06/2022: sem o zero, uma regressora passa a misturar escopos (`mixed_scope_feature`).
- **Saem do ampliado e do mercado 3 linhas:** Sabesp em 30/06 e 30/09/2024 e TIM em 30/06/2023. O FCO TTM vira NA.

**Rejeitar o bloco mecânico não é uma chave da base.** Ele é parte do catálogo da rodada contábil, e rejeitá-lo exige outra rodada completa (cerca de 3 horas) e uma v16.1.

### Formação e base

**Betas com antecessora de outra companhia (correção 5).** São 59 linhas da base, de 4 companhias, cujo beta passa a emendar a série da antecessora nos meses anteriores à sucessão:

| Companhia | Linhas | Antecessora |
|---|---:|---|
| Ambev (ABEV3) | 18 | Companhia de Bebidas das Américas (AMBV3) |
| International Meal Company Alimentação (MEAL3) | 19 | International Meal Company Holdings (IMCH3) |
| AES Tietê Energia (TIET11) | 3 | AES Tietê S.A. (GETI3, GETI4) |
| Rumo S.A. (RAIL3) | 19 | Rumo Logística (RUMO3) |

Com a emenda, mudam o beta e os retornos ajustados por CAPM e FF3 dessas linhas. Ambev (4 linhas) e IMC (5 linhas) passam a ter beta e entram no conjunto mercado.

**Correções de valor da base** (`correcoes_valor_v16.py`; valor original em `value_corrections`):

- giro do ativo da Padtec em 31/12/2016 (formação 31/03/2017);
- FCO TTM e FCO/ativo da RJ Capital em 31/03/2013 (formação 30/06/2013).

Ambos ficam NA.

**Retiradas da Fase 1, depois de revisão:**

- **BrasilAgro em 03/2023:** não é erro. O ITR v2 reapresentou o comparativo, e a base do FY22 só ficou provada com a DFP v2, em 15/05/2023.
- **RJ Capital:** saiu do motor e entrou como correção de valor da base.

**Contagens dos conjuntos.** Somando tudo, o ampliado vai de 11.490 para 11.495 e o mercado, de 9.498 para 9.505.

## 2. Resultados

A especificação principal é a da v15.5: desde 2012, retorno de 3 meses, winsorização 1/99 e variante base. O t principal é o duplo nos modelos em painel e o de Newey-West no Fama-MacBeth, com o p pela t de Student (58 datas, 57 graus de liberdade). A tabela completa está em [analises/tabela_principal.csv](../../audits/estimacao_v16_20261028/v16/analises/tabela_principal.csv).

| Conjunto | Regressora | MQO com efeito de data | Efeitos fixos | Fama-MacBeth |
|---|---|---:|---:|---:|
| Básico | ROA | **3,18** | −0,60 | **2,95** |
| Ampliado | ROA | **3,63** | 0,23 | **2,93** |
| Ampliado | FCO/ativo | 2,02 (p = 0,049) | 0,70 | 1,21 |
| Mercado | ROA | **2,13** | 1,50 | 1,48 |
| Mercado | Momento 12-1 | **2,96** | 1,85 | **3,03** |
| Mercado | ln do valor de mercado | −1,20 | **−3,87** | **−2,55** |
| Mercado | Book-to-market | 1,15 | 1,16 | **−2,39** |

Os valores em negrito são significativos a 5% pela t de Student.

**FCO/ativo do ampliado no MQO.** Passa de p = 0,0505 (t = 2,00) na v15.5 para p = 0,0486 (t = 2,02). É o único coeficiente da tabela que cruza 5%, e fica na fronteira; não é um achado novo. Por isso não está em negrito.

**Leitura:** a mesma da v15.5.

- O ROA está associado ao retorno futuro na seção cruzada, no MQO e no Fama-MacBeth, no básico e no ampliado. Nos efeitos fixos ele não aparece.
- O momento é significativo no conjunto mercado.
- O ln do valor de mercado nos efeitos fixos capta reversão à média.
- O B/M troca de sinal entre o MQO e o Fama-MacBeth.
- Dos 38 coeficientes em painel da tabela, 8 são significativos a 5% com o t duplo (7 na v15.5) e 11 com o t por companhia.

**R² incremental do MQO:** 0,27 ponto percentual no básico, 0,37 no ampliado e 0,63 no mercado.

**Wild cluster bootstrap por data** (pesos de Webb, 999 réplicas, semente 20261028):

- **MQO:** p menor que 5% para o ROA nos três conjuntos, para o FCO/ativo do ampliado (0,037) e para o momento (0,001). O B/M fica em 0,571.
- **Novo na v16, efeitos fixos de companhia e data**, com o mesmo bootstrap restrito por data:
  - p menor que 5% para o ln do ativo no básico e no ampliado, o ln do valor de mercado no mercado (0,001) e o ROA no mercado (0,045);
  - o momento fica em 0,055.

  O bootstrap agrupa só por data. Por isso o ROA do mercado nos efeitos fixos passa a 5% no bootstrap (t por data de 2,03), mas não pelo t duplo (1,50), que também agrupa por companhia.

**Driscoll-Kraay:** como na v15.5, o t cresce com as defasagens. Para o ROA do mercado, é 2,12, 2,36 e 2,41 com L = 0, 1 e 3.

**Magnitude econômica (MQO).** Efeito de um desvio-padrão dentro da data no retorno trimestral:

| Regressora | Conjunto | Efeito de 1 dp |
|---|---|---:|
| ROA | Básico | 1,36 pp |
| ROA | Ampliado | 1,26 pp |
| Momento 12-1 | Mercado | 1,28 pp |
| ln do valor de mercado | Mercado | −1,57 pp |

**Fora da amostra** (teste de 2020 em diante, 26 datas, desde 2012, mínimo de treino 0):

- O R² é negativo em todos os conjuntos e modelos, e Clark-West não rejeita: o maior t é 0,97.
- O IC de Spearman médio por data vai de 0,035 a 0,110, com a exceção dos efeitos fixos do mercado (0,006).
- A carteira long-short só é significativa no MQO do mercado: 5,2 pp por trimestre, com t = 3,40.
- Na grade inteira, 80 de 2.412 especificações têm R² positivo; o maior é +0,0047 e a mediana, −0,0072.

## 3. Comparação com a v15.5

Os detalhes estão em [comparacao_resultados_v16_v15_5.json](../../audits/didatico_v16_20261028/comparacao_resultados_v16_v15_5.json).

**Grade inteira.** Nenhuma especificação precisa ser idêntica, porque a Rumo entra em todas as amostras e as correções mudam linhas de outras companhias. Nas 5.040 especificações comuns:

- maior mudança de t: 0,35 com o t por companhia e 0,36 com o duplo;
- cruzam 5%: 2 coeficientes por critério de t, todos com t entre 1,94 e 2,09;
- nenhum coeficiente significativo troca de sinal.

**Efeito só das correções.** A amostra `sem_novas_v16` da v16 é comparada com a completa da v15.5, em 228 coeficientes. O coeficiente muda no máximo 0,026 e o t duplo, no máximo 0,19.

## 4. Melhorias do projeto (sem efeito nos dados)

- **Estimação como módulo:** `python -m marketdata estimate examples/estimate_v16.json`. Na Fase 3, o módulo reproduziu a estimação da v15.5 até 1e-9.
- **Higiene da formação (Fase 2):**
  - o símbolo B3 num só lugar;
  - uma só contagem de antecessora;
  - erro explícito para símbolo repetido em `signal_reference_series`.
- **Cadeia de 26 passos:** vai da rodada contábil ao selo, agora com o Excel do painel.

## Validações

- **Comparador do painel** ([comparacao_v16_v15_1.json](../../audits/v16_20261028/comparacao_v16_v15_1.json)): contra a v15.1, as 428 companhias anteriores não têm célula sem causa. As causas são `curadoria_pdf`, `comparativo_zerado_mecanico`, `invariancia_escopo_efetivo` e `janela_substituida`.
  - **PIT:** 1.348 células, de 31 companhias; 1.216 delas têm causa mecânica, sozinha ou com outra.
  - **Reapresentado:** 1.950 células, de 29 companhias.
  - **ICPC 09:** só mudam as duas colunas da política de escopo, que tem outro sha.
- **Formação** ([trava_formacao_v16.json](../../audits/formacao_v16_20261028/trava_formacao_v16.json)): contra a v15.5, as linhas novas são só as da Rumo.
  - As colunas do painel mudam só onde a célula do painel mudou; os sinais, só nos 4 sucessores.
  - A série B3 v16 é a da v15 mais a RUMO3.B3.
  - Vale também para as variantes de limiar.
- **Base** ([trava_v16.json](../../audits/didatico_v16_20261028/trava_v16.json)): contra a v15.5, toda linha nova ou retirada e toda célula diferente têm uma causa lida fora da base. Os limites de winsorização mudam só nas datas das causas. No dicionário mudam só `beta_capm` e a entrada nova `new_v16`.
- **Gretl** ([gretl_v16.json](../../audits/didatico_v16_20261028/gretl_v16.json)): as 23 contagens no `gretlcli` são iguais às da base.
- **Selo** ([selo_v16.json](../../audits/didatico_v16_20261028/selo_v16.json)): conferem byte a byte a base, a formação, a estimação e o painel v16, além da base v15.5, do painel v15.1 e da capitalização v15.3.

## Limitações que permanecem

As limitações estão na aba Limitações da planilha:

- **Sobrevivência.**
- **Conjunto mercado:** é uma subamostra mais saudável.
- **PL negativo:** domina as caudas.
- **Pouca variação interna:** ln do ativo e ln do valor de mercado variam pouco dentro da empresa.
- **Teste curto:** 26 datas fora da amostra.
- **Bloco mecânico dos comparativos zerados:** torna valores NA. Onde o individual do mesmo documento é equivalente ao consolidado, uma entrada na política de escopo recuperaria o valor. É o caso da Sabesp, com 1.395 contra 1.397 mi no 1T24; está no [PENDENCIAS](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md).

## Como rodar (da raiz, ambiente P314)

```
python scripts/rodar_entrega.py data/audits/didatico_v16_20261028/cadeia_v16.json --desde universo
python scripts/rodar_entrega.py data/audits/didatico_v16_20261028/cadeia_v16.json --desde selo
```

- **Primeiro comando:** refaz tudo depois da rodada contábil, que leva cerca de 3 horas e roda em `C:/motor_execucoes`. Para refazer também a rodada, rode sem `--desde`. A preparação e o release recusam uma entrega existente.
- **Segundo comando:** sela de novo, depois de escrever este LEIA_ME.
