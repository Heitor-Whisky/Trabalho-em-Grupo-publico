# Especificação da estimação da v17

Escrita em 30/10/2026, **antes de estimar a base v17**, e versionada no git antes da estimação, para fixar o que será lido como resultado. O que estiver fora desta especificação é robustez descritiva.

## O que esta declaração é, e o que não é

Não é um pré-registro de estudo virgem. Os dados já foram vistos e os resultados da v11 à v16.2 estão publicados no próprio projeto. Três consequências precisam constar do texto do trabalho:

1. **As mudanças de especificação da v17 foram feitas depois de ver resultados.** ln(B/M) no lugar de B/M em nível, um só tamanho no conjunto mercado e a retirada do tamanho da leitura dos efeitos fixos vêm da revisão geral de 30/10/2026. Cada uma tem justificativa própria, abaixo, mas nenhuma delas é independente dos resultados anteriores.
2. **As 26 datas fora da amostra (desde 2020) não são um teste virgem.** Foram reportadas da v11 à v16.2, e o período desde 2012 e o `t_duplo` foram adotados com elas à vista.
3. **A escolha das linhas do FCO usa informação posterior.** A substituição pela ponte só usa documentos conhecidos na formação, mas o reapresentado validou em quais linhas ela vale.

O que esta declaração garante é mais estreito: a partir daqui, nenhuma escolha é feita olhando resultado da v17. A estimação da especificação antiga sobre a base v17 serve só para decompor efeito de dados e de especificação, e não pode trocar a especificação principal.

**Registro da fixação.** A família e a regra de leitura foram apresentadas ao pesquisador em 30/10/2026, com prazo de revisão até as 17h. Não houve pedido de alteração, nem revisão item a item: a especificação foi congelada neste texto às 17h01, antes da primeira estimação da v17. A configuração correspondente é `examples/estimate_v17.json`, gerada por `versionado/audits/estimacao_v17_20261030/gerar_config_estimacao_v17.py`.

## Amostra e dependente

- **Período:** formações desde 2012 (`desde_2012`).
- **Conjuntos:** básico, ampliado e mercado, pelas colunas `complete_*`.
- **Dependente da leitura principal:** retorno de 3 meses winsorizado a 1/99 por data.
- **Dependente bruta:** obrigatória ao lado, na mesma tabela. Coeficiente que só é significativo com o retorno winsorizado é relatado como dependente da winsorização.
- **Inferência:** t agrupado por companhia e data nos modelos em painel, Newey-West no Fama-MacBeth, p pela t de Student (decisão de 28/10/2026).

## Família de hipóteses

A disciplina de múltiplos testes vale sobre esta família curta, de **8 testes**, com Holm e Benjamini-Hochberg reportados. Ela é fixada antes de estimar. Cada hipótese é a de que o sinal do coeficiente é diferente de zero.

| # | Hipótese | Conjunto | Modelo |
|---|---|---|---|
| H1 | ROA prevê retorno | ampliado | MQO com efeito de data |
| H2 | ROA prevê retorno | ampliado | Fama-MacBeth |
| H3 | FCO/ativo prevê retorno | ampliado | MQO com efeito de data |
| H4 | FCO/ativo prevê retorno | ampliado | Fama-MacBeth |
| H5 | Momento 12-1 prevê retorno | mercado | MQO com efeito de data |
| H6 | Momento 12-1 prevê retorno | mercado | Fama-MacBeth |
| H7 | ln(B/M) prevê retorno | mercado | MQO com efeito de data |
| H8 | ln(B/M) prevê retorno | mercado | Fama-MacBeth |

**Por que estes.** ROA e FCO/ativo são as hipóteses de fundamentos do trabalho, e o momento e o B/M são os controles clássicos do conjunto mercado. **Por que estes dois modelos.** O MQO com efeito de data e o Fama-MacBeth usam variação entre empresas na data, que é a pergunta de previsão transversal. **O básico fica fora da família** porque o ampliado contém as mesmas regressoras contábeis com mais controles.

**Tamanho fica fora da família.** `ln_me` é controle no conjunto mercado.

## Efeitos fixos

Os efeitos fixos continuam estimados, mas não entram na família, e `ln_me` e `ln_assets` nesses modelos são **marcados como mecânicos e não são lidos**.

**Por quê.** A média da empresa usa o futuro, e `ln_me` é a soma dos retornos passados. Um placebo sem previsibilidade dá −5,97 ± 0,39, contra −5,53 observado na v16.2. Com a média só do passado, o coeficiente vai a −0,09.

Os efeitos fixos são estimados também sem tamanho, nas mesmas linhas, e o estimador com média só do passado é reportado como análise complementar.

## Conjunto mercado

- **Regressoras:** as do ampliado sem `ln_assets`, mais `ln_me`, `ln_bm`, momento e beta.
- **ln(B/M), e não B/M em nível:** o B/M é muito assimétrico, e o ln é a convenção da literatura.
- **Um só tamanho:** `ln_assets` e `ln_me` juntos têm VIF perto de 10 e geravam o sinal espúrio.
- **PL dos controladores** no numerador do B/M: o valor de mercado só cobre a controladora.
- **Robustez obrigatória:** a especificação anterior (B/M em nível, PL total, dois tamanhos).

## Fora da amostra

- Treino por `formation_known_date`: o alvo winsorizado só entra depois que os limites da formação são conhecidos.
- **Leitura principal:** Clark-West e R² transversal (y e previsão centrados na data), além do R² fora da amostra.
- **Long-short:** retorno bruto, declarando que é a melhor de uma família e não tem custos.
- Nenhuma especificação é escolhida pelo desempenho fora da amostra.

## Robustez a reportar, sem entrar na família

- Limites de winsorização refeitos dentro do conjunto.
- Macrossetor × data, com o macrossetor do FCA vigente na formação (`macrossetor_fca_na_data`).
- Cenários por marca: `sem_cfo_ponte`, `sem_ttm_rotas_divergentes`, alertas de comparabilidade, primeira versão ausente, `sem_transicao_ifrs16`.
- GPA 2020-12-31 com +39,27% no lugar de +42,52%.
- Bootstrap selvagem por data e por companhia.
- Driscoll-Kraay.

## Regra de leitura

Um coeficiente só é descrito como resultado do trabalho se, ao mesmo tempo:
1. tiver p ajustado de Benjamini-Hochberg abaixo de 5% na família;
2. mantiver o sinal e a significância a 10% com a dependente bruta;
3. mantiver o sinal na especificação de robustez do conjunto: no mercado, a especificação anterior; no ampliado, os limites de winsorização refeitos dentro do conjunto e macrossetor × data, nas duas.

Holm é reportado ao lado, como critério mais rígido. Coeficiente que falhar em alguma condição é descrito como sensível, com a condição em que falhou.
