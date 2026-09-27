# Comece aqui

## Quero iniciar os exercícios de regressão em painel

Use a [base didática principal](data/exports/mestrado_didatico_20260926_final/base_principal.csv): 4.509 observações de 177 companhias, retorno futuro de três meses e quatro regressoras. A unidade é companhia × trimestre do sinal de divulgação. A seleção exige presença anterior de pelo menos 95% nos pregões; os valores originais e as transformações identificadas permanecem na mesma tabela.

Leia as [decisões, limitações e contagens](data/exports/mestrado_didatico_20260926_final/LEIA_ME_BASE_DIDATICA.md) e o [guia de reprodução](docs/pesquisa/BASE_DIDATICA.md). Esta amostra de estimação deriva da v9 e não substitui o painel financeiro completo abaixo.

## Quero consultar os dados do mestrado

**Abra [PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx) e use a aba Painel.** Há uma única tabela com 277 companhias e 14.106 observações. TTM recuperados, herança individual, indicadores, liquidez e retornos estão incorporados. Não é necessário combinar versões ou outras abas de dados.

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
