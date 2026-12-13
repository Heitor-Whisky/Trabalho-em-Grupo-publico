# Entrega atual — base v17 sobre o painel v17

> **Release viva:** o motor publica rodadas novas do painel e da base em `versionado/live` no computador (rodada5 em 12/12/2026), abertas por `Fundamentals("latest")` ([consulta](../../docs/operacao/CONSULTA.md)). Esta página descreve a âncora v17, a única base com planilha e manifesto no git.

A base vigente é a [v17](../../versionado/exports/mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md), com a planilha [BASE_ESTUDO_MESTRADO_v17.xlsx](../../BASE_ESTUDO_MESTRADO_v17.xlsx). **É a âncora acadêmica: fica congelada, salvo erro novo comprovado.** A base em construção, refeita a cada rodada inteira, é a viva.

O painel contábil v17 tem 19.229 observações de 429 companhias (Parquet em `versionado/exports/v17_20261030`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v17.xlsx`).

**Contagens:**

| Conjunto | Linhas | Desde 2012 (principal) |
|---|---|---|
| Básico | 11.768, de 352 companhias | 11.762, de 351 companhias |
| Ampliado | 11.519 | 11.513 |
| Mercado | 9.518 | 9.518 |

A especificação principal foi fixada antes de estimar em [ESPECIFICACAO_V17.md](../../docs/pesquisa/ESPECIFICACAO_V17.md): desde 2012, t agrupado por companhia e data, família de 8 hipóteses com Benjamini-Hochberg e dependente bruta. Das 8, 5 passam na regra de leitura: ROA (MQO e Fama-MacBeth), momento (os dois) e ln(B/M) no MQO, este com a ressalva de depender da troca de especificação. Fora da amostra, nenhum modelo supera a média.

- **Painel:** [rodada e comparador v17 × v16.2](../../versionado/audits/v17_20261030/LEIA_ME.md). Nenhuma célula sem causa.
- **Estimação e análises:** [estimacao_v17](../../versionado/audits/estimacao_v17_20261030/LEIA_ME.md), pelo módulo (`python -m marketdata estimate examples/estimate_v17.json`).
- **Formação:** a [v17](../../versionado/audits/formacao_v17_20261030/LEIA_ME.md).
- **Cadeia inteira:** `python scripts/rodar_entrega.py versionado/audits/didatico_v17_20261030/cadeia_v17.json`. Use `--desde copia` para refazer tudo menos a política e a rodada contábil.
- **Atalho:** `ABRIR_EXCEL.cmd` abre o Excel do painel v17 e essa planilha.

Não há o cenário conjunto dos critérios anteriores, e a interface mostra só a amostra principal (decisão do pesquisador). As bases v14.1 a v16.2 e as auditorias independentes saíram do master na reorganização de 12/12/2026 e estão na tag `arquivo-pre-reorganizacao`.

## Como usar a base

**Período (decisão do pesquisador de 28/10/2026).** O período principal é desde 2012 (amostra `desde_2012`, cenário `sem_formacoes_2011`; no Gretl, `smpl ano_2011 == 0 --restrict`). 2011 tem 6 observações, a winsorização por data não corta extremos com 4 ou 2 linhas, e uma linha de 2011 sozinha cria a colinearidade entre PL/ativo e dívida/ativo do ampliado (VIF de 10,9 contra 1,9). A base completa fica como robustez.

**Gretl.** Abra a base com `abrir_no_gretl.inp`, a partir da pasta da entrega. Ele acrescenta `calendario_gretl.csv` antes de `setobs`, e o painel fica com os 61 trimestres civis (2011T4 vazio). Sem esse passo, uma defasagem entre 2011T3 e 2012T1 valeria dois trimestres.

**Revisões contábeis.** Cada referência fica com a versão entregue primeiro (convenção do primeiro divulgado), mesmo quando uma revisão já tinha sido entregue antes da formação. Isso vale para os trimestres anteriores do TTM e também para o próprio documento da observação quando a companhia não entregou o período seguinte e a mesma referência se repete (Tecnosolo 30/06/2012, Blue Tech 31/03/2018, Marisa 30/06/2024 e Grupo Toky 30/06/2026). A marca é `revisao_conhecida_nao_usada`, em 347 linhas. É uma escolha metodológica, não um erro comprovado; o efeito é medido pelo cenário `sem_revisao_conhecida_nao_usada`.

**Inferência (decisão do pesquisador de 28/10/2026).** O t principal é o agrupado por companhia e data nos modelos em painel e o de Newey-West no Fama-MacBeth, com o p pela t de Student (G − 1; cerca de 57 datas, valor crítico 2,00): colunas `t_duplo` e `p_duplo_t` de `dentro_da_amostra.csv` e a [tabela principal](../../versionado/audits/estimacao_v16_2_20261030/v16_2/analises/tabela_principal.csv). O t por companhia fica para comparação. Desde 2012, o ROA é significativo no básico e no ampliado (MQO e Fama-MacBeth) e o momento no mercado; o B/M e o FCO/ativo do conjunto mercado no MQO não são. Relate o R² incremental do MQO (0,3 a 0,6 ponto percentual), não o total, que é quase todo das dummies de data.

**Fora da amostra.** O R² fica perto de zero ou negativo (máximo +0,0048; 83 de 2.412 positivos), e o Clark-West não rejeita: não há capacidade preditiva do nível do retorno. O IC de Spearman por data é positivo (até 0,11, t = 3,2), o que indica alguma ordenação das empresas na data. Compare modelos nas mesmas observações e não escolha especificações pela significância.

## Como usar o painel

Cada linha é uma companhia em uma data; não é preciso combinar arquivos nem abas alternativas. O painel traz duas leituras dos mesmos documentos da CVM: os valores point-in-time (o que se sabia na data) e as colunas reapresentadas (`*_restated`), para séries comparáveis e nunca para prever retornos ([variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md)). O lucro da controladora pelo ICPC 09 fica em coluna separada e rotulada.

**Crescimento.** Use `<var>_ttm_yoy_single_basis` (receita, EBIT, lucro total, FCO): nunca compara anos em bases contábeis diferentes. Não divida colunas `*_restated` de anos diferentes por conta própria; o motivo está nas [variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md). Em 2018–2019, confira `growth_standard_adoption_alert`.

**Hipóteses.** Valores recuperados por hipótese trazem o rótulo em coluna própria (`__dda_scope`, `__intangible`, `__extended_items`, `__outside`) e a hipótese na linhagem.

**Lacunas.** Toda lacuna interna das variáveis principais está sinalizada (`__gap`, `__gap_cause`), sem interpolação ([definição e causas](../../docs/pesquisa/LACUNAS_INTERNAS.md)). Antes do uso preditivo, consulte os avisos de disponibilidade posterior ao corte (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`) e de transição de escopo.

**Status.** Esta é a entrega de consulta atual, não uma aprovação de completude econômica ou estatística. Os caminhos canônicos estão no [catálogo](../catalogo.json). O Excel do painel pode ser refeito pela configuração de exportação da pasta: `python -m marketdata.exporting.documented data/exports/v16_2_20261030/exportacao_documentada.json --output <novo_arquivo>.xlsx` (o exportador não sobrescreve a planilha existente na raiz).
