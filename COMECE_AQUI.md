# Comece aqui

## Quero consultar os dados do mestrado

Abra [ENTREGA_FINAL/ATUAL](ENTREGA_FINAL/ATUAL/LEIA_ME.md). A entrega vigente é **PAINEL_FUNDAMENTOS_MESTRADO_v5.xlsx**; é uma candidata para avaliação, com hipóteses e limitações documentadas. A versão atual não é a antiga pasta `painel_candidato_v5` da extração de setembro.

- [Abrir Excel v5](PAINEL_FUNDAMENTOS_MESTRADO_v5.xlsx)
- [Painel canônico em Parquet](data/audits/flexibilidade_fundamentos_B_20260926/painel_fundamentos.parquet)
- [Conclusões e limitações](data/audits/flexibilidade_fundamentos_B_20260926/RELATORIO_FLEXIBILIZACAO.md)

## Quero usar o programa para outra extração

Consulte [o guia do extrator](docs/EXTRACTOR_GUIDE.md) e [instalação/uso técnico](README.md). No Windows, `abrir_interface.cmd` continua disponível. A pesquisa não é requisito para usar o extrator.

## Quero compreender como chegamos à base

Consulte [o histórico da pesquisa](docs/pesquisa/LEIA_ME.md), [o catálogo de auditorias](data/audits/README.md) e [o índice geral da documentação](docs/README.md).

## Quero trabalhar no código ou manter os arquivos

Consulte [o mapa do projeto](docs/operacao/ORGANIZACAO.md), [scripts](scripts/README.md), [exemplos](examples/README.md) e [regras de retenção](docs/operacao/RETENCAO.md).

Não execute scripts de rodadas antigas como se fossem a rotina atual. Não combine variantes de EBITDA, dívida ou ROIC silenciosamente. Não apague `.test_runs/round11_env`, apesar do nome: contém o ambiente validado.

Organização registrada em [RELATORIO_ORGANIZACAO.md](data/maintenance/organizacao_projeto_20260926/RELATORIO_ORGANIZACAO.md). Nenhuma base ou fórmula foi recalculada nesta organização.
