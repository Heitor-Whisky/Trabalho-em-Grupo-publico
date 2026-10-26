# Comece aqui

## Quero iniciar os exercícios de regressão em painel

**Base atual: [base v15 para Gretl](data/exports/mestrado_didatico_v15_20261025/base_gretl.csv)** ([LEIA_ME da v15](data/exports/mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md)).
- **v15 (25/10/2026):** 11.744 observações de 351 companhias (ampliado 11.458, mercado 9.443), a revisão das lacunas internas da v14.1:
  - versões originais dos documentos reapresentados recuperadas do RAD, regras mal aplicadas corrigidas, regras B adotadas por decisão do pesquisador (B5 desligada) e curadoria documental e de proventos; contra a v14.1, entram 636 linhas e saem 16, cada uma com a causa;
  - sem o cenário conjunto dos critérios anteriores (decisão do pesquisador); a v14.1 fica preservada no [histórico](ENTREGA_FINAL/HISTORICO/LEIA_ME.md);
  - estimação em [estimacao_v15](data/audits/estimacao_v15_20261025/LEIA_ME.md); planilha [BASE_ESTUDO_MESTRADO_v15.xlsx](BASE_ESTUDO_MESTRADO_v15.xlsx).

## Quero usar a interface ou rodar etapas da pesquisa

Abra `abrir_interface.cmd`. A página inicial, **Entrega atual**, lê o catálogo da entrega e resume a base (observações, empresas, período), o painel, as planilhas e a última auditoria. No grupo **Pesquisa**: em **Explorar base e painel** você filtra e exporta recortes da base e dos painéis; em **Resultados do estudo** vê, na amostra principal, estimação, comparação básico × ampliado, cenários e funil; em **Tarefas em segundo plano** roda a base didática, a formação, a auditoria de lacunas, o portão de qualidade, a estimação e a comparação básico × ampliado na mesma amostra, com log ao vivo e cancelamento. Os grupos **Ferramentas da pesquisa**, **Extrator de dados** e **Dados locais** vêm depois. O tema claro ou escuro segue o do sistema. Pela linha de comando: `python -m marketdata formation|prepare-estimation|release-panel|staging-copy|staging-remove ...`.

## Quero consultar os dados do mestrado

**Painel atual: v15** (descrito no [LEIA_ME da base v15](data/exports/mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md); rodada em `data/audits/v15_20261024`; Parquet em `data/exports/v15_20261024`). São 19.217 observações de 428 companhias. Excel: [PAINEL_FUNDAMENTOS_MESTRADO_v15.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v15.xlsx), aba Painel. O atalho `ENTREGA_FINAL/ATUAL/ABRIR_EXCEL.cmd` abre esse Excel e a planilha da base; como ler as colunas está na [entrega atual](ENTREGA_FINAL/ATUAL/LEIA_ME.md).

## Quero usar o programa para outra extração

Consulte [o guia do extrator](docs/EXTRACTOR_GUIDE.md) e [instalação/uso técnico](README.md). No Windows, `abrir_interface.cmd` continua disponível. A pesquisa não é requisito para usar o extrator.

## Quero compreender o método da base

Consulte [o método da pesquisa](docs/pesquisa/LEIA_ME.md), [o índice da documentação](docs/README.md) e [as pastas de auditoria](data/audits/README.md).

## Quero trabalhar no código ou manter os arquivos

Consulte [o mapa do projeto](docs/operacao/ORGANIZACAO.md), [scripts](scripts/README.md), [exemplos](examples/README.md), [regras de retenção](docs/operacao/RETENCAO.md) e [dependências do P314](docs/operacao/DEPENDENCIAS_P314.md).

Não execute scripts de rodadas antigas como se fossem a rotina atual. Não combine variantes de EBITDA, dívida ou ROIC silenciosamente. O ambiente Python é o P314 (`C:/Users/hcarr/anaconda3/envs/P314/python.exe`).
