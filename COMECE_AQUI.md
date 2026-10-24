# Comece aqui

## Quero iniciar os exercícios de regressão em painel

**Base atual: [base v14.1 para Gretl](data/exports/mestrado_didatico_v14_1_20261019/base_gretl.csv)** ([LEIA_ME da v14.1](data/exports/mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md)).
- **v14.1 (19/10/2026):** 11.124 observações de 346 companhias (ampliado 10.891, mercado 9.002), a v14 consolidada depois da [auditoria independente](data/audits/auditoria_independente_v14_20261019/RELATORIO_AUDITORIA_V14.md):
  - FCO da Sinqia de 03/2022 pela regra uniforme do documento posterior da mesma referência (disponível em 18/03/2022), capitalização por units marcada (52 linhas; Alupar ~10% abaixo do valor das classes) e redação correta da liquidez (90% **e** 182 dias);
  - cenário conjunto dos critérios anteriores como entrega própria: [9.399 observações de 320 companhias](data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019), estimado com os próprios limites; a escolha da amostra do texto é do pesquisador;
  - estimação em [estimacao_v14_1](data/audits/estimacao_v14_1_20261019); planilha [BASE_ESTUDO_MESTRADO_v14_1.xlsx](BASE_ESTUDO_MESTRADO_v14_1.xlsx).

A v15 está em preparação e vai substituir a v14.1.

## Quero usar a interface ou rodar etapas da pesquisa

Abra `abrir_interface.cmd`. A página inicial, **Entrega atual**, lê o catálogo da entrega e resume a base (observações, empresas, período), o painel, as planilhas e a última auditoria. No grupo **Pesquisa**: em **Explorar base e painel** você filtra e exporta recortes (inclusive da base dos critérios anteriores); em **Resultados do estudo** escolhe a amostra (principal ou critérios anteriores) e vê estimação, comparação básico × ampliado, cenários, funil e a comparação com os critérios anteriores; em **Tarefas em segundo plano** roda a base didática, a formação, a auditoria de lacunas, o portão de qualidade, a estimação e a comparação básico × ampliado na mesma amostra, com log ao vivo e cancelamento. Os grupos **Ferramentas da pesquisa**, **Extrator de dados** e **Dados locais** vêm depois. O tema claro ou escuro segue o do sistema. Pela linha de comando: `python -m marketdata formation|prepare-estimation|release-panel|staging-copy|staging-remove ...`.

## Quero consultar os dados do mestrado

**Painel atual: v14.1** ([registro da rodada](data/audits/v14_1_20261019/LEIA_ME.md); Parquet em `data/exports/v14_1_20261019`). São 19.211 observações de 428 companhias. Excel: [PAINEL_FUNDAMENTOS_MESTRADO_v14_1.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v14_1.xlsx), aba Painel. O atalho `ENTREGA_FINAL/ATUAL/ABRIR_EXCEL.cmd` abre esse Excel e a planilha da base; como ler as colunas está na [entrega atual](ENTREGA_FINAL/ATUAL/LEIA_ME.md).

## Quero usar o programa para outra extração

Consulte [o guia do extrator](docs/EXTRACTOR_GUIDE.md) e [instalação/uso técnico](README.md). No Windows, `abrir_interface.cmd` continua disponível. A pesquisa não é requisito para usar o extrator.

## Quero compreender o método da base

Consulte [o método da pesquisa](docs/pesquisa/LEIA_ME.md), [o índice da documentação](docs/README.md) e [as pastas de auditoria](data/audits/README.md).

## Quero trabalhar no código ou manter os arquivos

Consulte [o mapa do projeto](docs/operacao/ORGANIZACAO.md), [scripts](scripts/README.md), [exemplos](examples/README.md), [regras de retenção](docs/operacao/RETENCAO.md) e [dependências do P314](docs/operacao/DEPENDENCIAS_P314.md).

Não execute scripts de rodadas antigas como se fossem a rotina atual. Não combine variantes de EBITDA, dívida ou ROIC silenciosamente. O ambiente Python é o P314 (`C:/Users/hcarr/anaconda3/envs/P314/python.exe`).
