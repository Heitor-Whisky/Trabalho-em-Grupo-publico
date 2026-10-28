# Base v15.4 (28/10/2026)

A v15.4 responde à validação independente da v15.3, de 27/10/2026 (`data/audits/auditoria_independente_v15_3_20261027/RELATORIO_VALIDACAO_V15_3.md`). A validação considerou a base apta para o estudo e achou um só ponto: a descrição da versão do documento da observação estava errada em quatro linhas.

A v15.4 corrige essa descrição e harmoniza o dicionário, os LEIA_ME, o guia de uso e a planilha. **Os dados são os da v15.3:**

- nenhuma linha, valor, marca, cenário, regra ou limite de winsorização muda;
- a estimação da [v15.3](../../audits/estimacao_v15_3_20261027/LEIA_ME.md) vale para a v15.4;
- a [v15.3](../mestrado_didatico_v15_3_20261027/LEIA_ME_BASE_DIDATICA_V15_3.md) fica intacta, sem nenhum arquivo editado.

| Amostra | v15.3 | **v15.4** |
|---|---:|---:|
| Básico (linhas / companhias) | 11.762 / 351 | **11.762 / 351** |
| Ampliado | 11.496 | **11.496** |
| Mercado | 9.501 | **9.501** |
| Linhas com `revisao_conhecida_nao_usada` | 347 | **347** |

- **Insumos:** os da v15.3. O painel contábil é o da v15.1; a [formação](../../audits/formacao_v15_3_20261027/LEIA_ME.md) e as marcas são as da v15.3.
- **Configuração:** [prepare_didactic_panel_v15_4.json](../../../examples/prepare_didactic_panel_v15_4.json), que herda da v15.3. Ela só troca textos do dicionário e o texto de um cenário.
- **Scripts:** [didatico_v15_4_20261028](../../audits/didatico_v15_4_20261028/LEIA_ME.md).
- **Planilha:** [BASE_ESTUDO_MESTRADO_v15_4.xlsx](../../../BASE_ESTUDO_MESTRADO_v15_4.xlsx).

## 1. A versão do documento da observação

### A regra do motor

O painel contábil tem **uma observação por companhia e referência** ([quarterly_research.py, `observations`](../../../marketdata/services/quarterly_research.py)). A versão dessa observação é a entregue primeiro entre as que ficam depois da seleção de versões da v15.1 ([version_selection.py](../../../marketdata/sources/cvm/version_selection.py)), que tira as versões substituídas até a primeira formação depois da sua entrega.

Em cada data, a formação escolhe a observação de referência mais recente já conhecida ([formation_panel.py, `select_statements`](../../../marketdata/services/formation_panel.py)). Daí decorrem dois casos:

- **A referência é nova na formação** (o caso geral). O documento da observação é a versão mais recente entregue até a data.
- **A referência se repete.** A companhia não entregou o período seguinte a tempo, e a mesma referência volta a ser a observação na formação seguinte. A versão continua a da primeira formação, mesmo que uma revisão tenha sido entregue entre as duas.

Trata-se da mesma convenção do primeiro divulgado que vale para os trimestres anteriores do TTM. Antes, a convenção estava descrita só para esses trimestres.

### Os quatro casos da base

Na formação v15.3 (18.618 linhas), 12 linhas têm uma versão posterior do documento da observação entregue até a data. Quatro delas estão na base: são exatamente as quatro da validação. Todas seguem o padrão da referência repetida:

| Companhia | Formação | Documento usado (1ª formação) | Versão posterior entregue | Período seguinte, 1ª entrega | Contas das regressoras na versão posterior | Conjuntos |
|---|---|---|---|---|---|---|
| Tecnosolo (011207) | 30/06/2012 | DFP 2011 v1 (31/03/2012) | v2, 09/04/2012 | ITR 1T12, 28/03/2013 | Lucro 1,15 → 6,94 mi; ativo 198,7 → 185,3 mi; PL 83,9 → 70,5 mi | básico, ampliado |
| Blue Tech (012319) | 31/03/2018 | ITR 3T17 v1 (31/12/2017) | v2, 21/02/2018 | DFP 2017, 05/04/2018 | Iguais | básico |
| Marisa (022055) | 30/06/2024 | DFP 2023 v1 (31/03/2024) | v2, 22/04/2024 | ITR 1T24, 09/09/2024 | Lucro −503 → −521 mi; PL 13,6 → 0,47 mi; FCO 283 → 338 mi; ativo 2.499 → 2.454 mi; receita −0,6% | básico, ampliado, mercado |
| Grupo Toky (025461) | 30/06/2026 | DFP 2025 v1 (31/03/2026) | v2, 01/06/2026 | ITR 1T26, 24/08/2026 | Iguais | básico, ampliado, mercado |

As contas são as das regressoras no período da referência: ativo total, PL, receita, lucro líquido e FCO, nos escopos individual e consolidado. O valor consolidado aparece quando existe. Os detalhes estão em:

- [documento_observacao_versao_anterior_v15_4.csv](../../audits/didatico_v15_4_20261028/documento_observacao_versao_anterior_v15_4.csv), com as 12 linhas da formação;
- [documento_observacao_contas_v15_4.csv](../../audits/didatico_v15_4_20261028/documento_observacao_contas_v15_4.csv), com as contas que mudam.

As quatro linhas já tinham a marca `revisao_conhecida_nao_usada` e entram no cenário `sem_revisao_conhecida_nao_usada`.

### O que a marca alcança

Das 347 linhas com a marca:

- **343** a têm por trimestres anteriores do TTM: um trimestre vem de uma versão que já tinha revisão entregue antes da formação.
- **4** a têm pelo próprio documento da observação, quando a referência se repete.

Nenhuma linha tem as duas causas. A partição sai do cruzamento de [revisoes_conhecidas_por_linha_v15_2.csv](../../audits/didatico_v15_2_20261026/revisoes_conhecidas_por_linha_v15_2.csv) com o documento da observação.

## 2. Escolha metodológica ou erro comprovado

Os critérios de erro comprovado são os da v15.1 e da v15.2. É erro quando:

- a versão foi substituída antes de qualquer formação a ver como a mais recente;
- o trimestre não fecha com o próprio acumulado do documento, e a versão seguinte o corrige com o mesmo acumulado;
- a escala está trocada, com valores cerca de 1000 vezes fora.

Esses erros já saem do painel. Uma revisão que muda o acumulado sem uma dessas provas é uma reapresentação. Nesse caso, ficar com o primeiro divulgado ou usar a última versão é escolha metodológica, porque as duas opções só usam informação conhecida na data.

| Caso | Classe | Por quê |
|---|---|---|
| Tecnosolo 30/06/2012 | Escolha metodológica (reapresentação) | A DFP 2011 v2 muda o lucro do exercício e o PL, inclusive o PL comparativo de 2010. É revisão do acumulado, sem prova no próprio documento de que a v1 estava errada. |
| Marisa 30/06/2024 | Escolha metodológica (reapresentação) | A DFP 2023 v2 muda lucro, PL, FCO e ativo, e também os comparativos consolidados de 2022. O mesmo vale. |
| Blue Tech 31/03/2018 | Sem diferença nas regressoras | A ITR 3T17 v2 tem as mesmas contas das regressoras. A escolha da versão não muda nenhum valor da linha. |
| Grupo Toky 30/06/2026 | Sem diferença nas regressoras | A DFP 2025 v2 também. |

Nenhum dos quatro casos é erro comprovado: nenhum tem escala trocada e nenhum foi tirado pela regra do trimestre que não fecha. As 8 linhas da formação que ficam fora da base têm a mesma classificação, 4 reapresentações e 4 sem diferença. Por isso **nenhum valor foi substituído**. Impor a última versão disponível em todas as formações exigiria uma decisão metodológica separada. Ela mudaria a regra das observações do painel, e a rodada contábil teria de ser refeita.

O peso da convenção, medido na estimação v15.3, que vale para a v15.4, pela amostra `sem_revisao_conhecida_nao_usada` contra a completa:

- **t por companhia:** em 228 especificações, a maior mudança de t é 0,49. Dois coeficientes cruzam 5% e nenhum coeficiente significativo troca de sinal.
- **t duplo:** em 152 especificações (só os modelos em painel), a maior mudança de t é 0,42. Nenhum coeficiente cruza 5%.

## 3. Materiais harmonizados

| Material | Antes (v15.2 e v15.3) | v15.4 |
|---|---|---|
| Dicionário: `formation_date`, `filing_version` | "O documento da observação é a versão mais recente recebida/entregue até a formação" | É a mais recente na formação em que a referência aparece pela primeira vez. Quando a referência se repete, fica a versão da primeira formação (4 linhas, com os nomes e o CSV) |
| Dicionário: `observation_document` | Sem limitação | A versão segue a convenção do primeiro divulgado por referência |
| Dicionário: `net_income_total_ttm`, `revisao_conhecida_nao_usada` | A convenção descrita só para os trimestres do TTM | A convenção por referência, que vale para os trimestres anteriores e para o documento da observação que se repete; a definição da marca diz as duas causas |
| Cenário `sem_revisao_conhecida_nao_usada` | "usa um trimestre de versão já revisada" | "usa uma versão já revisada, num trimestre anterior do TTM ou no próprio documento da observação" (as mesmas 11.415 linhas) |
| Planilha, aba Critérios | "Revisões contábeis (v15.2)" com a frase absoluta | "Revisões contábeis (v15.2; v15.4)" com a regra por referência e os 4 casos; o período e os erros-padrão como propostas |
| Planilha, aba Dicionário | A limitação de `formation_date` com a frase absoluta | A limitação nova. A aba lista só as colunas da aba Base; as outras 4 entradas corrigidas estão em `dicionario.csv` e `dicionario.parquet` desta entrega |
| [Guia de uso](../../../ENTREGA_FINAL/ATUAL/LEIA_ME.md) e [variantes PIT e reapresentada](../../../docs/pesquisa/VARIANTES_PIT_RESTATED.md) | A frase absoluta, e o período desde 2012 como instrução | A regra por referência e as propostas como propostas |

### Errata dos arquivos preservados

Estes arquivos não foram editados; as correções valem a partir daqui:

| Onde | Dizia | Correção |
|---|---|---|
| [LEIA_ME da v15.2](../mestrado_didatico_v15_2_20261026/LEIA_ME_BASE_DIDATICA_V15_2.md), seção 1, e, por herança, o da v15.3 | "O documento da observação é sempre a versão mais recente entregue à CVM até a data de formação" | Salvo as 4 linhas da referência repetida (seção 1 acima) |
| `revisoes_conhecidas_v15_2.py` (docstring) e `revisoes_conhecidas_v15_2.json` (`convencao`) | A mesma frase | A mesma correção; a contagem de 347 linhas não muda, porque o script já olhava todos os documentos da linhagem, inclusive o da observação |
| Dicionário e planilha da v15.2 e da v15.3 | A mesma frase | O dicionário e a planilha da v15.4 |

## 4. Propostas metodológicas (não aplicadas à base)

As propostas abaixo ficam para a decisão do pesquisador. A base completa e todos os cenários ficam como estão.

**1. Período principal desde 2012.** Recomendado desde a v15.2.

- **O que já existe:** o cenário `sem_formacoes_2011`, a amostra `desde_2012` da estimação e, no Gretl, `smpl ano_2011 == 0 --restrict`.
- **Por quê:** 2011 tem 6 linhas em duas datas, e a winsorização por data não corta extremos com 4 ou 2 linhas. A Pró Metalurgia de 30/06/2011, por exemplo, tem PL/ativo de −12.423%. O recorte sai com 11.756 linhas de 350 companhias.
- **O que muda no texto:** declarar o período como 31/03/2012 a 30/06/2026. A maior mudança de t contra a base completa é 1,48, no MQO do básico, e nenhum coeficiente cruza 5%. O conjunto mercado não tem linhas de 2011.

**2. Erros-padrão agrupados por companhia e por data.** Recomendado desde a v15.3.

- **O que já existe:** as colunas `ep_duplo`, `t_duplo` e `p_duplo` de Cameron, Gelbach e Miller, no MQO com efeito de data e nos efeitos fixos, em [dentro_da_amostra.csv](../../audits/estimacao_v15_3_20261027/v15_3/dentro_da_amostra.csv), além da [tabela das especificações principais](../../audits/didatico_v15_3_20261027/t_agrupamentos_principais_v15_3.csv) e da aba Resultados.
- **Por quê:** os retornos de uma mesma data andam juntos. O t por companhia ignora essa correlação.
- **O que muda no texto:**
  - relatar o t duplo como principal e manter o t por companhia para comparar com as versões anteriores;
  - com o duplo, 634 dos 3.360 coeficientes dos modelos em painel são significativos a 5%, contra 861 com o t por companhia;
  - o ROA no básico e no ampliado e o momento no MQO continuam significativos;
  - o B/M e o FCO/ativo do conjunto mercado no MQO e o momento nos efeitos fixos deixam de ser.

**3. Versão contábil: manter o primeiro divulgado.** Recomendado.

- **A alternativa:** a última versão disponível em cada formação, também conhecida na data.
- **O que exigiria:** mudar a regra das observações do painel e refazer a rodada contábil.
- **O peso medido:** 347 linhas (seção 2), com a maior mudança de t de 0,49 e nenhuma troca de sinal significativa.

**Fora da amostra (sem mudança).** O R² máximo é +0,0047, e 82 de 2.304 especificações têm R² positivo. Esse resultado não mostra capacidade preditiva relevante sobre a média histórica. Apresente os resultados como achados do estudo, sem escolher modelos pela significância ou pelo melhor resultado entre muitas tentativas.

## Validações

- **Trava** ([trava_v15_4.json](../../audits/didatico_v15_4_20261028/trava_v15_4.json)): das 72 saídas da v15.3, todas as tabelas têm as mesmas colunas, tipos, linhas e células.
  - No dicionário, mudam só a definição e a limitação das 5 entradas acima.
  - O `restricoes_gretl.inp` muda só no comentário do cenário, e o portão de qualidade só no caminho da pasta.
  - Na configuração resolvida, mudam só a versão do método, a pasta, a base anterior, a cadeia de `extends`, o dicionário e o texto do cenário. Os insumos são os mesmos arquivos.
- **Documento da observação** ([script](../../audits/didatico_v15_4_20261028/versoes_documento_observacao_v15_4.py)): as linhas da base alcançadas são as 4 da validação, com os mesmos documentos, todas com a marca e todas no padrão da referência repetida.
- **Gretl** ([gretl_v15_4.json](../../audits/didatico_v15_4_20261028/gretl_v15_4.json)): no `gretlcli`, as 23 contagens são iguais às da base. Entre elas:
  - 61 períodos e 351 unidades;
  - 11.215 pares de defasagem;
  - nenhuma defasagem atravessando 2011T4 e nenhum valor em posição vazia;
  - 347 linhas com revisão conhecida.
  
  O `abrir_no_gretl.inp` é o da v15.3, com outro cabeçalho, e o `calendario_gretl.csv` é idêntico.
- **Planilha** ([conferencia_planilha_v15_4.json](../../audits/didatico_v15_4_20261028/conferencia_planilha_v15_4.json)): as mesmas abas. As abas Base, Descritivas, Correlações, Empresas e Resultados são idênticas às da v15.3. Nas outras, mudam só textos e rótulos de versão, com os mesmos números. A exceção são as causas da trava na aba Qualidade, que agora valem para a trava v15.3 → v15.4: zero células.
- **Selo** ([selo_v15_4.json](../../audits/didatico_v15_4_20261028/selo_v15_4.json)): conferem byte a byte:
  - as saídas e os insumos da base v15.4;
  - as 72 saídas da base v15.3, preservadas;
  - a formação e a capitalização v15.3;
  - os 17 arquivos do painel v15.1.

  Os arquivos escritos depois do manifesto (Gretl, calendário e este LEIA_ME) têm o sha256 registrado.
- **Testes:** os da chave `dictionary_overrides` e da cadeia de configuração passam (ver o LEIA_ME dos scripts).

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
sh data/audits/didatico_v15_4_20261028/rodar_base_v15_4.sh
python data/audits/didatico_v15_4_20261028/selar_entrega_v15_4.py
```

O primeiro comando roda tudo, na ordem: o levantamento do documento da observação, a configuração, a preparação, a trava, o Gretl, a planilha e a sua conferência, e o selo. A preparação recusa uma entrega existente. O segundo comando sela de novo, para registrar o sha256 deste LEIA_ME. A estimação não roda de novo, porque os dados são os da v15.3, conferidos pela trava.
