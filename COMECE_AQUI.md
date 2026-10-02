# Comece aqui

## Quero iniciar os exercícios de regressão em painel

**Base atual: [base didática v3 para Gretl](data/exports/mestrado_didatico_v3_sobre_v10b_20261001/base_gretl.csv).** São 5.336 observações de 178 companhias, derivadas do painel v10b. Tem as mesmas regressoras da v2, mas o crescimento da receita agora é medido entre observações. Veja o [LEIA_ME](data/exports/mestrado_didatico_v3_sobre_v10b_20261001/LEIA_ME_BASE_DIDATICA_V3.md). A v2 continua abaixo.

Base anterior: [base didática v2 para Gretl](data/exports/mestrado_didatico_v2_20260927/base_gretl.csv): 4.499 observações de 177 companhias, lucro líquido obrigatório e retorno futuro de três meses. Regressoras recomendadas: ROA, dívida financeira/ativo, log do ativo, crescimento da receita e FCO/ativo médio. A unidade é companhia × trimestre do sinal, com presença anterior de pelo menos 95%. Originais e versões tratadas permanecem identificados.

Leia as [decisões, limitações e contagens da v2](data/exports/mestrado_didatico_v2_20260927/LEIA_ME_BASE_DIDATICA_V2.md) e o [guia de reprodução](docs/pesquisa/BASE_DIDATICA_V2.md). Esta amostra deriva da v9 e não substitui o painel financeiro completo abaixo. A [primeira entrega didática](data/exports/mestrado_didatico_20260926_final/LEIA_ME_BASE_DIDATICA.md) está preservada para comparação.

## Quero consultar os dados do mestrado

**Abra [PAINEL_FUNDAMENTOS_MESTRADO_v10d.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v10d.xlsx) e use a aba Painel.** Receita, EBIT, lucros e FCO são os da v10b. A v10d amplia EBITDA (61%), Capex e FCL (48%), arrendamentos e dívida líquida sem arrendamentos, com as hipóteses rotuladas, e traz crescimentos de EBIT, lucro e FCO; mantém as colunas reapresentadas (`*_restated`) e o ICPC 09 da v10c. Veja o [LEIA_ME da v10d](data/exports/v10d_20261001/LEIA_ME_V10D.md).

A v10a continua disponível: [PAINEL_FUNDAMENTOS_MESTRADO_v10a.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v10a.xlsx). São as mesmas 277 companhias e 14.106 observações da v9, com menos lacunas e nenhuma lacuna interna silenciosa. As lacunas internas das quatro variáveis obrigatórias caíram de 528 para 335 no trimestral e de 991 para 649 no TTM. Cada variável principal tem colunas `__gap` e `__gap_cause`. Há também o crescimento TTM entre observações (`*_ttm_yoy_panel`). Leia o [LEIA_ME da v10a](data/exports/v10a_20260930/LEIA_ME_V10A.md) e as [definições de lacuna](docs/pesquisa/LACUNAS_INTERNAS.md).

A v9, descrita abaixo, continua disponível: **[PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx)**, aba Painel. Há uma única tabela com 277 companhias e 14.106 observações. TTM recuperados, herança individual, indicadores, liquidez e retornos estão incorporados. Não é necessário combinar versões ou outras abas de dados.

Consulte o [diagnóstico e alternativas para as lacunas](data/exports/ttm_integrado_20260926/LEIA_ME_TTM.md), o [Parquet canônico](data/exports/ttm_integrado_20260926/painel_fundamentos.parquet) e a [configuração de exportação](data/exports/ttm_integrado_20260926/exportacao_documentada.json). A v9 incorpora a soma dos quatro trimestres aceitos quando faltava TTM. Os alertas de escopo e disponibilidade temporal permanecem explícitos. Variantes distintas ocupam colunas identificadas na mesma linha.

As versões anteriores permanecem em [Histórico](ENTREGA_FINAL/HISTORICO/LEIA_ME.md). O [atalho da entrega atual](ENTREGA_FINAL/ATUAL/LEIA_ME.md) abre a v9.

## Quero usar o programa para outra extração

Consulte [o guia do extrator](docs/EXTRACTOR_GUIDE.md) e [instalação/uso técnico](README.md). No Windows, `abrir_interface.cmd` continua disponível. A pesquisa não é requisito para usar o extrator.

## Quero compreender como chegamos à base

Consulte [o histórico da pesquisa](docs/pesquisa/LEIA_ME.md), [o catálogo de auditorias](data/audits/README.md) e [o índice geral da documentação](docs/README.md).

## Quero trabalhar no código ou manter os arquivos

Consulte [o mapa do projeto](docs/operacao/ORGANIZACAO.md), [scripts](scripts/README.md), [exemplos](examples/README.md) e [regras de retenção](docs/operacao/RETENCAO.md).

Não execute scripts de rodadas antigas como se fossem a rotina atual. Não combine variantes de EBITDA, dívida ou ROIC silenciosamente. Não apague `.test_runs/round11_env`, apesar do nome: contém o ambiente validado.

Organização registrada em [RELATORIO_ORGANIZACAO.md](data/maintenance/organizacao_projeto_20260926/RELATORIO_ORGANIZACAO.md). Nenhuma base ou fórmula foi recalculada nesta organização.
