# Base v15.5 (28/10/2026)

A v15.5 executa as correções e as melhorias da revisão geral do projeto de 28/10/2026. Ela também adota as três decisões metodológicas do pesquisador:

- **Período principal:** desde 2012.
- **t principal:** agrupado por companhia e data.
- **Versão contábil:** a convenção do primeiro divulgado, mantida.

A [v15.4](../mestrado_didatico_v15_4_20261028/LEIA_ME_BASE_DIDATICA_V15_4.md) fica intacta, sem nenhum arquivo editado.

| Amostra | v15.4 | **v15.5** | **v15.5 desde 2012 (principal)** |
|---|---:|---:|---:|
| Básico (linhas / companhias) | 11.762 / 351 | **11.762 / 351** | **11.756 / 350** |
| Ampliado | 11.496 | **11.490** | **11.484** |
| Mercado | 9.501 | **9.498** | **9.498** |

**Arquivos da versão:**

- **Formação:** a [v15.5](../../audits/formacao_v15_5_20261028/LEIA_ME.md), refeita com o código corrigido e a capitalização v15.3. O painel contábil continua o da v15.1.
- **Configuração:** [prepare_didactic_panel_v15_5.json](../../../examples/prepare_didactic_panel_v15_5.json). Ela é **achatada**: é a v15.4 resolvida, sem `extends`, e passa a ser a raiz das versões seguintes. O campo `flattened_from` registra os 14 níveis de onde veio.
- **Scripts:** [didatico_v15_5_20261028](../../audits/didatico_v15_5_20261028/LEIA_ME.md).
- **Estimação e análises:** [estimacao_v15_5_20261028](../../audits/estimacao_v15_5_20261028/LEIA_ME.md).
- **Planilha:** [BASE_ESTUDO_MESTRADO_v15_5.xlsx](../../../BASE_ESTUDO_MESTRADO_v15_5.xlsx).
- **Cadeia inteira:** `python scripts/rodar_entrega.py data/audits/didatico_v15_5_20261028/cadeia_v15_5.json`.

## 1. O que mudou nos dados

**Beta das sucessões (erro de código).** Na emenda da série do beta por data de sucessão (`splice_successions`), o sucessor que já negociava antes da sucessão ficava com o próprio mês que atravessa a data ao lado do mês do antecessor. O mês da sucessão contava duas vezes, com um retorno que ligava o pregão esparso de antes da sucessão ao de depois.

- **Correção:** a chave `market_signals.signal_successions_single_month`.
- **Alcance:** 28 linhas da formação e da base, de 2 companhias. São 8 da Eletropaulo (ELPL3, de 31/12/2017 a 30/09/2019) e 20 da CBD (PCAR3, de 30/06/2020 a 31/03/2025); 23 delas estão no conjunto mercado.
- **Efeito:** o beta muda em até 0,376 (PCAR3 em 30/09/2023: de 1,26 para 1,63), e por ele mudam os retornos ajustados por CAPM e FF3 das mesmas linhas.
- **Antes da correção:** a ELPL3 de 31/12/2017 tinha 61 meses, com máximo de 60. As demais linhas tinham um mês a mais do que o devido, sem passar de 60.
- **Mesmas datas, outras linhas:** os limites de winsorização do beta e dos retornos CAPM e FF3 são por data. Por isso as cópias winsorizadas mudam também em outras linhas dessas datas.

**Crescimento da receita com período irregular (erro de dados).** Seis linhas do ampliado comparavam períodos de tamanhos diferentes:

| Companhia | Formação | Meses: atual × comparativo | Crescimento |
|---|---|---|---:|
| Azevedo e Travassos | 30/06/2020 | 1 × 12 | −96,4% |
| Gafisa | 31/03/2018 | 1 × 12 | −33,5% |
| Cosan Logística | 31/03/2018 | 1 × 12 | +18,6% |
| Schulz | 31/03/2019 | 11 × 12 | +37,8% |
| Ourofino | 31/03/2016 | 12 × 9 | +63,1% |
| Jalles Machado | 30/06/2022 | 12 × sem comparativo | +33,5% |

A marca `revenue_growth_period_irregular` era só alerta. Com a chave `features.revenue_growth_pct.inconsistent_flags`, o valor deixa de ser admissível:

- fica NA na cópia winsorizada;
- as linhas saem do ampliado (11.496 → 11.490) e, as três que estavam nele, do mercado (9.501 → 9.498);
- as linhas continuam no básico e na base;
- os limites do crescimento nas cinco datas delas deixam de usá-las.

**Escala do valor de mercado nas variantes de limiar.** A estimação v15.3 lia as variantes de 3 e de 10 pp da formação v15.1, que não tinham a correção de escala da capitalização v15.3 (39 linhas da formação). As variantes da v15.5 têm a correção e o beta corrigido ([conferencia_variantes_v15_5.json](../../audits/formacao_v15_5_20261028/conferencia_variantes_v15_5.json)).

**Gretl.** As colunas brutas exportadas ao lado das regressoras (`cfo_ttm`, `net_income_total_ttm`, `assets_average`, `revenue_ttm`) ficam NA onde a regressora não é conhecida na data (chave `gretl_export.source_columns_as_na`). Isso alcança uma célula: o `cfo_ttm` da BR_CVM_020036 em 31/03/2023, disponível só em 15/05/2023.

**Dicionário:**

- `ret_capm_pct`: o fim dos fatores do NEFIN é 08/09/2026, e não 03/07/2026.
- `return_future_pct`: o preço da linha vem do Yahoo na maioria e da COTAHIST, de reconstrução documental, de OPA ou de sucessão nas demais, cerca de 20% das linhas.
- `revenue_growth_pct`: o 31/03 de exercício não civil tem 9 ou 12 meses.
- `revenue_growth_period_irregular`: agora a linha sai dos conjuntos.
- `beta_capm`: registra o mês único das sucessões.
- Saem três entradas sem coluna correspondente.

**Colinearidade.** O `colinearidade.csv` agora traz um VIF por conjunto, nas linhas completas de cada um, em nível, dentro da data e dentro da companhia, sem as dependentes CAPM e FF3, que entravam antes.

## 2. Decisões adotadas: a especificação principal

| Decisão | O que significa |
|---|---|
| **Período principal desde 2012** | A tabela principal usa a amostra `desde_2012`, de 31/03/2012 a 30/06/2026. 2011 tem 6 linhas, a winsorização por data não corta com 4 ou 2 linhas e uma linha de 2011, a Pró Metalurgia, leva o VIF do ampliado de 1,9 para 10,9. A base completa fica como robustez |
| **t agrupado por companhia e data** | Nos modelos em painel, o t principal é o duplo de Cameron, Gelbach e Miller. No Fama-MacBeth, é o de Newey-West com 1 defasagem. O valor-p vem da t de Student com G − 1 graus de liberdade (cerca de 57 datas: valor crítico 2,00). O t por companhia fica como comparação com as versões anteriores |
| **Primeiro divulgado** | Mantida (LEIA_ME da v15.4). O efeito é medido pelo cenário `sem_revisao_conhecida_nao_usada` |

**Tabela principal.** Os números abaixo são para retorno de 3 meses, winsorização 1/99, variante base e desde 2012. O t mostrado é o principal; a tabela completa está em [analises_v15_5/tabela_principal.csv](../../audits/estimacao_v15_5_20261028/analises_v15_5/tabela_principal.csv).

| Conjunto | Regressora | MQO com efeito de data | Efeitos fixos | Fama-MacBeth |
|---|---|---:|---:|---:|
| Básico | ROA | **3,18** | −0,59 | **2,95** |
| Ampliado | ROA | **3,64** | 0,24 | **2,94** |
| Ampliado | FCO/ativo | 2,00 (p = 0,050) | 0,68 | 1,21 |
| Mercado | ROA | **2,11** | 1,49 | 1,43 |
| Mercado | Momento 12-1 | **2,96** | 1,84 | **2,97** |
| Mercado | ln do valor de mercado | −1,21 | **−3,88** | **−2,54** |
| Mercado | Book-to-market | 1,14 | 1,17 | **−2,37** |

Os valores em negrito são significativos a 5% pela t de Student.

**Leitura dos resultados:**

- O ROA está associado ao retorno futuro na seção cruzada: é significativo no MQO e no Fama-MacBeth, no básico e no ampliado. Não aparece nos efeitos fixos, porque a relação vem das diferenças entre empresas, não da variação de cada uma ao longo do tempo.
- O momento é significativo no conjunto mercado.
- O ln do valor de mercado nos efeitos fixos capta reversão à média: ln do ativo e ln do valor de mercado variam pouco dentro da empresa (aba Limitações).
- O B/M troca de sinal entre o MQO e o Fama-MacBeth e não é robusto.
- Dos 38 coeficientes em painel da tabela, 7 são significativos a 5% com o t duplo, contra 11 com o t por companhia.

**R².** O R² do MQO com efeito de data é quase todo das dummies de data. O que as regressoras acrescentam é de 0,27 ponto percentual no básico, 0,37 no ampliado e 0,63 no mercado (`r2_incremental`). O R² dos efeitos fixos é within.

**Inferência robusta (MQO, desde 2012):**

- **Wild cluster bootstrap por data** (pesos de Webb, 999 réplicas): p menor que 5% para o ROA nos três conjuntos, para o FCO/ativo do ampliado (0,041) e para o momento. O B/M fica em 0,571.
- **Driscoll-Kraay:** o t cresce com as defasagens (ROA do mercado: 2,11, 2,34 e 2,39 com L = 0, 1 e 3). Os escores por data são negativamente autocorrelados, e o agrupamento simples por data é conservador.

**Magnitude econômica (MQO).** Um desvio-padrão dentro da data vale, no retorno trimestral, que tem desvio-padrão de 22,7 pp dentro da data:

| Regressora | Conjunto | Efeito de 1 dp |
|---|---|---:|
| ROA | Básico | 1,36 pp |
| ROA | Ampliado | 1,27 pp |
| Momento 12-1 | Mercado | 1,28 pp |
| ln do valor de mercado | Mercado | −1,57 pp |

**Fora da amostra** (teste de 2020 em diante, 26 datas, desde 2012, mínimo de treino 0):

- O R² é negativo em todos os conjuntos e modelos, e Clark-West não rejeita: o maior t é 0,97.
- O IC de Spearman médio por data é positivo: de 0,035 a 0,110, com t de 1,6 a 3,2. A exceção são os efeitos fixos do mercado, com 0,008. O maior é o do Fama-MacBeth no básico, 0,110 (t = 3,24).
- A carteira long-short do quintil 5 menos o quintil 1 da previsão só é significativa no MQO do mercado: 5,2 pp por trimestre, com t = 3,36 pelo alvo winsorizado e 2,52 pelo retorno bruto.

A leitura: há alguma ordenação das empresas na data, mas nenhuma previsão do nível do retorno sobre a média histórica.

Na grade inteira, 76 de 2.304 especificações têm R² positivo; o maior é +0,0047 e a mediana, −0,0073. Apresente os resultados como achados do estudo. A grade de especificações é robustez (curva de especificação), não base para escolher modelos pela significância.

## 3. Reprodução contra a v15.3

([comparacao_resultados_v15_5_v15_3.json](../../audits/didatico_v15_5_20261028/comparacao_resultados_v15_5_v15_3.json))

- **Básico:** nenhuma das correções o toca, com o retorno bruto e o excesso sobre o Ibovespa, fora da variante que usa as linhas do mercado. Ele reproduz a v15.3 em 342 especificações: maior diferença de t de 1,3e-10, o mesmo n.
- **Resto da grade:**
  - maior mudança de t: 0,15 com o t por companhia e 0,19 com o duplo;
  - cruzam 5%: 5 coeficientes com o t por companhia e 2 com o duplo, todos com t entre 1,93 e 1,98;
  - nenhum coeficiente significativo troca de sinal.

## 4. Melhorias do projeto (sem efeito nos dados)

- **Portão de qualidade.** Checagens novas, todas aprovadas na v15.5:
  - `disponibilidade_regressoras`: nenhuma regressora usada com disponibilidade depois da data do sinal;
  - `meses_do_beta`: no máximo 60 meses (na v15.4, ela acusa a ELPL3);
  - `winsorizacao_nos_limites`;
  - em `limiares`, presença abaixo de 0,95 só no nível flexível da liquidez.
- **Hash da configuração** com fim de linha LF (`configuration_sha256_line_endings`), como já era o do código. Um clone em Linux ou Mac reproduz o hash.
- **Momento encadeado** com as mesmas regras do momento (`chain_same_bar_rules`): negócios da B3 e início da ocorrência. Nenhuma linha muda.
- **Fins de trimestre** numa só implementação, `marketdata.utils.dates.calendar_quarter_end`. Código morto retirado.
- **Ponto de entrada único:** `scripts/rodar_entrega.py`. A planilha agora tem gerador próprio, `gerar_excel_estudo_v15_5.py`, sem a cadeia de substituições.
- **Clone:** os insumos da preparação desta base (cerca de 53 MB) entram no git. Um clone refaz a base a partir da formação, e `scripts/verificar_clone.py` diz quais camadas são reproduzíveis.
- **Previsões:** os `previsoes*.parquet` deixam de ser versionados; o sha256 fica no [manifesto da estimação](../../audits/estimacao_v15_5_20261028/manifesto_estimacao_v15_5.json).
- **Testes:** 37 novos (a suíte vai de 1.080 para 1.117), entre eles o da emenda das sucessões, o da t de Student e o dos links e ponteiros da documentação, que roda no CI.

## Validações

- **Formação** ([trava_formacao_v15_5.json](../../audits/formacao_v15_5_20261028/trava_formacao_v15_5.json)): contra a formação v15.3, mudam só o beta e os retornos ajustados por fatores das 28 linhas. Retornos, demonstrações anteriores, seleção, candidatos e calendário são idênticos aos da v15.1.
- **Base** ([trava_v15_5.json](../../audits/didatico_v15_5_20261028/trava_v15_5.json)): contra a v15.4, cada célula diferente tem uma das duas causas. Mudam também os limites só do beta e do crescimento, nas datas delas, e o dicionário só nas entradas citadas. O Gretl confere célula a célula com a base.
- **Gretl** ([gretl_v15_5.json](../../audits/didatico_v15_5_20261028/gretl_v15_5.json)): as 23 contagens no `gretlcli` são iguais às da base.
- **Selo** ([selo_v15_5.json](../../audits/didatico_v15_5_20261028/selo_v15_5.json)): conferem byte a byte a base v15.5, os insumos da formação v15.5, as saídas da estimação (as previsões quando existem), a base v15.4, a capitalização v15.3 e o painel v15.1.
- **Testes:** a suíte completa do P314 passa (1.117 testes).

## Limitações que permanecem

As limitações estão na aba Limitações da planilha:

- **Sobrevivência:** o retorno de deslistagem não está na amostra principal.
- **Conjunto mercado:** é uma subamostra mais saudável.
- **PL negativo:** domina as caudas de PL/ativo e de dívida/ativo.
- **Pouca variação interna:** ln do ativo e ln do valor de mercado variam pouco dentro da empresa.
- **Teste curto:** o período fora da amostra tem 26 datas, desde 2020.

As pendências técnicas, que não afetam a base, estão no [PENDENCIAS](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md).

## Como rodar (da raiz, ambiente P314)

```
python scripts/rodar_entrega.py data/audits/didatico_v15_5_20261028/cadeia_v15_5.json
python scripts/rodar_entrega.py data/audits/didatico_v15_5_20261028/cadeia_v15_5.json --desde selo
```

O primeiro comando roda a cadeia inteira: formação, base, Gretl, estimação, análises, planilha e selo. A preparação recusa uma entrega existente. Para refazer só uma parte, use `--desde` e `--ate`. O segundo comando sela de novo, depois de escrever este LEIA_ME.
