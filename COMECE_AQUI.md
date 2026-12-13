# Comece aqui

Fundamentos de 429 companhias abertas brasileiras não financeiras, de 2011 a 2026-06-30, com a data em que cada número era conhecido.

| Eu quero | Onde |
|---|---|
| Ver os números de uma companhia | `abrir_interface.cmd`, página Ficha da companhia, ou `python -m marketdata consulta ficha WEGE3` |
| Comparar companhias em uma data | Página Triagem, ou `consulta corte` e `consulta multiplos` |
| Levar para o Excel | Botão de download nas duas páginas, ou `consulta planilha WEGE3 --saida wege.xlsx` |
| Usar em Python | [Guia da consulta](docs/operacao/CONSULTA.md) |
| Saber se um indicador existe | [Indicadores](docs/conhecimento/INDICADORES.md), com fórmula e cobertura |
| Testar uma hipótese nova | [Estudos](docs/operacao/ESTUDOS.md), com o exemplo em `examples/estudo_accruals` |
| Saber o que a pesquisa concluiu | [Achados](docs/conhecimento/ACHADOS.md) |
| Entender um número estranho | [Dossiê da companhia](docs/conhecimento/empresas/LEIA_ME.md) e [manual da CVM](docs/conhecimento/MANUAL_CVM.md) |
| Saber por que uma regra é assim | [Decisões](docs/conhecimento/DECISOES.md) |
| Rodar regressões no Gretl | Seção abaixo |

Financeiras ficam fora. Duas bases convivem: a **v17**, âncora acadêmica congelada, que está no git com planilha e manifesto; e a **base viva**, refeita a cada rodada inteira do motor no computador (rodada5 em 12/12/2026, em `versionado/live`), que a leitura abre por `Fundamentals("latest")`. O foco agora é melhorar a base viva; o que está pendente fica em [PENDENCIAS_PROXIMA_VERSAO.md](docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md).

## Quero iniciar os exercícios de regressão em painel

**Base atual: [base v17 para Gretl](versionado/exports/mestrado_didatico_v17_20261030/base_gretl.csv)**, aberta por [abrir_no_gretl.inp](versionado/exports/mestrado_didatico_v17_20261030/abrir_no_gretl.inp). É a âncora acadêmica, congelada (a base viva, em construção, não tem arquivo Gretl no git).
- **v17 (30/10/2026):** [relatório](versionado/exports/mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md), [especificação fixada antes de estimar](docs/pesquisa/ESPECIFICACAO_V17.md) e planilha [BASE_ESTUDO_MESTRADO_v17.xlsx](BASE_ESTUDO_MESTRADO_v17.xlsx).
- **Versões anteriores (v14.1 a v16.2):** saíram do master na reorganização de 12/12/2026; estão no histórico do git e na tag `arquivo-pre-reorganizacao` ([lista](docs/operacao/PASTAS_ARQUIVADAS.txt)). O que cada uma mudou está nos LEIA_ME da v17 e em [PENDENCIAS_PROXIMA_VERSAO.md](docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md).

## Quero usar a interface ou rodar etapas da pesquisa

Abra `abrir_interface.cmd`. A página inicial, **Entrega atual**, lê o catálogo da entrega e resume a base (observações, empresas, período), o painel, as planilhas e a última auditoria. No grupo **Pesquisa**: em **Explorar base e painel** você filtra e exporta recortes da base e dos painéis; em **Resultados do estudo** vê, na amostra principal, estimação, comparação básico × ampliado, cenários e funil; em **Tarefas em segundo plano** roda a base didática, a formação, a auditoria de lacunas, o portão de qualidade, a estimação e a comparação básico × ampliado na mesma amostra, com log ao vivo e cancelamento. Os grupos **Ferramentas da pesquisa**, **Extrator de dados** e **Dados locais** vêm depois. O tema claro ou escuro segue o do sistema. Pela linha de comando: `python -m marketdata formation|prepare-estimation|release-panel|staging-copy|staging-remove ...`.

## Quero consultar os dados do mestrado

**Painel atual: v17**, também o da base v17. A rodada e o comparador contra o v16.2 estão em [versionado/audits/v17_20261030](versionado/audits/v17_20261030/LEIA_ME.md).

- São 19.229 observações de 429 companhias.
- Excel: `PAINEL_FUNDAMENTOS_MESTRADO_v17.xlsx`, aba Painel. Ele fica na raiz e fora do git; refaça-o com o exportador, como está na entrega atual.
- O atalho `ENTREGA_FINAL/ATUAL/ABRIR_EXCEL.cmd` abre esse Excel e a planilha da base.
- Como ler as colunas: na [entrega atual](ENTREGA_FINAL/ATUAL/LEIA_ME.md).

## Quero usar o programa para outra extração

Consulte [o guia do extrator](docs/EXTRACTOR_GUIDE.md) e [instalação/uso técnico](README.md). No Windows, `abrir_interface.cmd` continua disponível. A pesquisa não é requisito para usar o extrator.

## Quero compreender o método da base

Consulte [o método da pesquisa](docs/pesquisa/LEIA_ME.md), [o índice da documentação](docs/README.md) e [as pastas de auditoria](versionado/audits/README.md).

## Quero trabalhar no código ou manter os arquivos

Consulte [o mapa do projeto](docs/operacao/ORGANIZACAO.md), [scripts](scripts/README.md), [exemplos](examples/README.md), [regras de retenção](docs/operacao/RETENCAO.md) e [dependências do P314](docs/operacao/DEPENDENCIAS_P314.md).

Não execute scripts de rodadas antigas como se fossem a rotina atual. Não combine variantes de EBITDA, dívida ou ROIC silenciosamente. O ambiente Python é o P314 (`C:/Users/hcarr/anaconda3/envs/P314/python.exe`).
