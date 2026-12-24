# Pesquisa: método

## Documentos desta pasta

- [Desenho da base de estimação](ADEQUACAO_BASE_MESTRADO.md): objetivo do trabalho, datas comuns de formação, informação disponível
  na data, conjuntos de indicadores, crescimento do mesmo documento, winsorização por data e divisão temporal.
- [Universo de companhias](UNIVERSO.md): referência externa, regra de inclusão, exclusões e antecessoras.
- [Variantes point-in-time e reapresentada](VARIANTES_PIT_RESTATED.md) e os crescimentos que não misturam bases.
- [Lacunas internas](LACUNAS_INTERNAS.md): estados das células, vocabulário fechado de causas, rotas de recuperação e trava de
  liberação.
- [Consistência das séries e rota de trimestres aceitos](consistencia_das_series.md).
- [Herança de escopo individual](heranca_de_escopo.md).
- [Plano da v17](PLANO_V17.md): a entrega única que consolida a revisão geral e a auditoria independente da v16.2 e depois congela a base.
- [Errata da v17](ERRATA_V17.md): a lista única dos valores errados da âncora, com o tamanho por variável.
- [Documentação da Base 4.0](base_4_0/LEIA_ME.md): regras, mudanças em relação à v17 e à rodada5, limites e dicionário. Rascunho até a base sair.
- [Pendências e decisões abertas](PENDENCIAS_PROXIMA_VERSAO.md): a ordem da retomada e o índice dos temas; o conteúdo fica em
  [pendencias/](pendencias/), um arquivo por tema (DRE, liquidez, quantidade, capitalização, EBITDA, retornos, publicação, errata da v17).

## Contratos vigentes e variantes

- [Políticas A/B](../COMPARABILITY_POLICIES.md), [evidência documental](../DOCUMENTARY_EVIDENCE.md) e [base contábil](../ACCOUNTING_BASIS.md).
- [Trimestres e TTM](../QUARTERLY_RESEARCH.md), [rotas TTM/D&A](../TTM_AND_DDA_ROUTES.md) e [recuperação](../RECOVERY_ROUTES.md).
- [Indicadores avançados](../ADVANCED_RESEARCH.md), [convenções](../RESEARCH_CONVENTIONS.md), [contrato analítico integrado](../INTEGRATED_ANALYTICAL_CONTRACT.md).
- [Cenário flexível, tolerância de escala e EBITDA estimado](../FLEXIBLE_FUNDAMENTALS.md).
- [Controles contábeis](../ACCOUNTING_CONTROLS.md), [atribuição de lucro](../INCOME_ATTRIBUTION_CONTROLS.md), [continuidade](../FUNDAMENTAL_CONTINUITY.md).

## Onde estão os dados

- [Rodadas de extração e preparação](../../versionado/research/README.md).
- [Extração operacional do mestrado](../../versionado/exports/README.md).
- [Auditorias e rodadas de cada versão](../../versionado/audits/README.md).
- [Entrega vigente](../../ENTREGA_FINAL/ATUAL/LEIA_ME.md).

## Regras de uso

- **Número de versão:** painel contábil, formação e base didática de uma mesma entrega têm o mesmo número (por exemplo, painel,
  formação e base v15.1; a base v15.2 usa o painel e a formação da v15.1, e a v15.3 usa o painel da v15.1 e a formação v15.3,
  que só troca o valor de mercado; a v15.4 tem os dados da v15.3, com o dicionário corrigido; a v15.5 refaz a formação com o beta das
  sucessões corrigido e adota a especificação principal: desde 2012, t agrupado por companhia e data; a v16 refaz painel,
  formação e base, com a Rumo Logística e as correções do motor).
- A seleção de companhias é congelada; ausências de indicador, escopo ou retorno não significam exclusão de companhia.
- Variantes estimadas não substituem variantes validadas; decisões metodológicas são externas ao extrator.
- Para reproduzir uma entrega, use os scripts e as configurações da pasta de rodada dela, não scripts de versões anteriores.
