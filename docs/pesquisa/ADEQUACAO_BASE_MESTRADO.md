# Desenho da base de estimação

**Objetivo do trabalho:** avaliar se indicadores contábeis adicionais ao lucro e ao patrimônio líquido melhoram a explicação e a
previsão dos retornos futuros das ações de empresas brasileiras não financeiras, e se o ganho permanece em períodos posteriores.

Este documento explica por que a base didática tem a forma que tem. Os parâmetros vigentes estão na configuração da base
(`examples/prepare_didactic_panel_v14_1.json`, que a base v15 clona) e o código em `marketdata/services/estimation_preparation.py`.

## 1. Histórico de cada companhia

- **Regra:** não há mínimo de observações na amostra principal. Contar observações até o fim do período usa informação futura e
  favorece quem sobreviveu, o que distorceria a comparação fora da amostra.
- **Maturação**, só com o passado: a companhia entra numa data depois de ter 4 formações anteriores elegíveis
  (`maturity_basis = formation_eligible`). Ela fica nos cenários `com_maturacao_4` e `com_maturacao_4_sem_antecessora`. A sucessora
  conta as formações da antecessora declarada (`maturity_predecessors`).
- **Mínimos de observações:** os cenários de 20, 16 e 8 linhas por companhia contam a amostra final inteira (ex post) e servem só
  como sensibilidade. A contagem ex ante, conhecida na formação, vai para a base como `prior_eligible_formations`.
- O universo não exige anos mínimos de ITR e DFP ([universo](UNIVERSO.md)).

## 2. Observações trimestrais comparáveis

- **Formação:** no último dia de março, junho, setembro e dezembro (`formation_date`), igual para todas as companhias.
- **Informação:** em cada data, a demonstração mais recente recebida pela CVM até aquele dia, com todas as variáveis conhecidas até
  ali e idade máxima de 200 dias desde a referência (`maximum_statement_age_days`). A defasagem entre o fim do trimestre contábil e
  o uso da informação fica coerente com os prazos da CVM.
- **Retorno:** de uma data de formação até a seguinte (`horizon_mode = next_formation_date`, 3 meses). As janelas são contíguas, sem
  sobreposição, e as duas pontas precisam ter negócio (`require_endpoints_observed`).
- **Preços:** o preço ajustado diário do Yahoo e, para os papéis sem série no Yahoo (quase todos de empresas que saíram da bolsa), a
  série de retorno total da B3 (COTAHIST e proventos da B3). Eventos sem valor conhecido interrompem a série, sem imputação. O
  cenário `sem_retornos_b3` retira as linhas da série B3.
- **Retorno de deslistagem:** o retorno da última janela de uma empresa que deixa de negociar no meio dela não é imputado.

## 3. Informação disponível no momento da análise

- Uma regressora conta como conhecida quando todos os componentes estavam disponíveis até a data de formação
  (`feature_knowledge = available_by_signal`), qualquer que seja a marca no corte da própria demonstração. Assim, um valor adiado
  (`deferred_knowledge`) entra se ficou disponível antes da formação. A base exclui o que só ficou conhecido depois
  (`feature_not_known_at_signal`).
- O crescimento em base única não entra no modelo, porque vem da série reapresentada, publicada depois.
- Campos complementares, como o ativo de doze meses antes, entram nas dependências e têm a disponibilidade conferida.
- **Limite:** os dados abertos da CVM guardam só a versão sobrevivente de cada documento. O PIT é a versão disponível na data de
  recebimento registrada; as versões anteriores baixadas do RAD entram na v15 ([variantes](VARIANTES_PIT_RESTATED.md)).

## 4. Conjuntos de indicadores

| Conjunto | Variáveis |
|---|---|
| Básico | ROA (lucro líquido total TTM / ativo médio), PL/ativo, log do ativo |
| Ampliado | Básico + FCO/ativo + crescimento da receita + dívida financeira/ativo |
| Opcional | Ampliado + caixa/ativo + giro do ativo (receita TTM / ativo médio) |
| Mercado | Ampliado + log do valor de mercado + book-to-market + momento + beta CAPM |

- A amostra principal exige as variáveis do básico. As colunas `complete_<conjunto>` marcam as linhas completas de cada conjunto,
  sobre as quais os modelos são comparados; o cenário `ampliado_obrigatorio` exige todas as variáveis.
- **Controles comuns:** macrossetor (`sector_groups`, sobre o setor CVM) e efeito de data.
- **Dependentes alternativas:** retorno em excesso ao Ibovespa e ao CDI, retornos ajustados por CAPM e Fama-French 3 (fatores do
  NEFIN) e o retorno do papel mais negociado como sensibilidade à regra de classe.
- O patrimônio negativo é mantido no PL/ativo. O B/M fica nulo com patrimônio menor ou igual a zero (cenário `bm_com_pl_negativo`).

## 5. Definições consistentes

**Crescimento da receita:**
- **Principal:** o crescimento acumulado no ano do mesmo documento (`revenue_ytd_yoy_same_doc`): período atual e comparativo do
  mesmo arquivo, portanto na mesma base contábil por construção.
- **Robustez:** o TTM no corte (cenário `crescimento_ttm_no_corte`).
- **Fora do modelo:** o crescimento entre observações, que mistura bases quando o ano anterior foi reapresentado sem ponte.
- **Ressalva:** no 1º trimestre a janela acumulada é de três meses, mais volátil. A winsorização por data e o efeito de data absorvem
  isso.
- Só é calculado com comparativo positivo; bases muito pequenas recebem alerta (`revenue_growth_period`).

**Zero e ausência:**
- A dívida zero vem de valor reportado (rota `reported_financial_debt_parents`). Componentes ausentes deixam o valor nulo.
- Prejuízos, FCO negativo e PL negativo são preservados.
- Razões só com denominador positivo (`positive_denominators`: ativo e ativo médio).
- Regressoras cujos componentes misturam consolidado e individual ficam fora (`exclude_mixed_scope_features`).

## 6. Comparação justa e temporal

- **Winsorização** 1% e 99% por data de formação, no corte transversal das companhias elegíveis naquela data, sem depender do
  retorno futuro (`population = formation_eligible`). As colunas originais ficam ao lado das winsorizadas. A winsorização
  2,5%/97,5% é a robustez (sufixo `_w25`).
- **Divisão temporal:** construção até 31/12/2019 e teste a partir de 2020 (coluna `split`). A data de formação e
  `return_known_date` permitem também a janela crescente: estimar até t e prever t+1, usando em t só linhas com retorno conhecido
  até a formação de t.
- **Filtros só com informação passada:** liquidez medida antes da formação, regras de duplicidade e checagens de disponibilidade.
