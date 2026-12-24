# Base 4.0: documentação que acompanha a base

**Rascunho de 24/12/2026. A Base 4.0 ainda não existe:** ela não fecha antes do pregão de 04/01/2027, porque a janela da formação de 30/09/2026 só sai no primeiro pregão a partir de 31/12. O que só se sabe com a base pronta está marcado **pendente**, sem número. O roteiro da rodada é [FASE_F_RODADA_INTEIRA.md](../FASE_F_RODADA_INTEIRA.md).

| Documento | O que responde |
| --- | --- |
| [REGRAS.md](REGRAS.md) | Que regra vale, quem decidiu, onde ela está ligada |
| [MUDANCAS.md](MUDANCAS.md) | O que muda da v17 para a rodada5 (Base 3.0) e desta para a 4.0 |
| [LIMITES.md](LIMITES.md) | O que a base não sabe, não corrige ou só marca |
| [textos_base_4_0.json](../../../versionado/live/dicionario_base/textos_base_4_0.json) | Os textos do dicionário que mudam ou faltam |

## Que base é esta

A Base 4.0 sai de uma rodada inteira nova: a FF3 2.25, a capitalização da base inteira, o motor contábil com todas as regras de dezembro e os retornos refeitos. A numeração é Base X.Y: o X sobe quando muda regra, o Y quando só entram documentos ([versoes_base.json](../../../versionado/live/versoes_base.json)).

| Número | Release | Situação |
| --- | --- | --- |
| 1.0 | v17 | Âncora, congelada em 30/10/2026. Não muda |
| 2.0 | rodada4_base | 07/12/2026 |
| 3.0 | rodada5_base | 12/12/2026, a vigente |
| 4.0 | rodada6_base | Pendente |

## Dicionário das variáveis

São dois dicionários, e nenhum se escreve à mão: o do painel e o da base saem com a rodada.

- **Painel.** Herda o da release anterior e recebe as colunas que as regras criam, pelo campo `dicionario` de cada arquivo de [regras_release](../../../versionado/live/regras_release/LEIA_ME.md). Seis colunas novas não tinham entrada, e a publicação pararia. Elas estão agora em três arquivos: [risco sacado](../../../versionado/live/regras_release/dicionario_risco_sacado_20261223.csv), [origem do EBITDA](../../../versionado/live/regras_release/dicionario_juiz_ebitda_20261208.csv) e [obra de concessão](../../../versionado/live/regras_release/dicionario_capex_obra_concessao_20261209.csv).
- **Base.** Os textos vêm da configuração da base, que a cadeia copia da anterior. Por isso a 4.0 sairia com textos da v17 que já não a descrevem: o retorno "do Yahoo na maioria", o momento sem a série da B3, o valor de mercado da FF3 2.23. Os textos certos estão em [textos_base_4_0.json](../../../versionado/live/dicionario_base/textos_base_4_0.json), que também corrige três erros antigos da v17 (`target_date`, `exit_date` e `statement_age_days`).

**Falta ligar os textos.** Nenhum passo da cadeia lê o arquivo. O bloco `base.acrescenta` vai para a chave `dictionary` da configuração da base, e `base.substitui` tem a forma da chave `dictionary_overrides`, que o preparo já aceita. O bloco `painel.substitui` não tem caminho hoje, porque o suplemento do painel recusa variável repetida.

## O que fica pendente até a base sair

| O que | De onde sai |
| --- | --- |
| Linhas e companhias da amostra principal e de cada conjunto (`complete_*`) | `dicionario`, `sensibilidade` e manifesto da base; na 3.0 são 11.704 linhas e 353 companhias |
| Último pregão, fim do CDI e dos fatores do NEFIN (usado em `ret_capm_pct` e `ret_ff3_pct`) | Montagem do mercado estendido |
| Quantas linhas leva cada marca | Base pronta, `marcas.csv` |
| Quantas janelas ficam no Yahoo, na B3 e no documento, e quantas sem segunda fonte | `entry_price_source_3m` e `return_cross_check` |
| Quantas células do painel cada regra mudou contra a 3.0 | `atualizar atribuir rodada6` |
| Quantos valores de mercado mudaram, e por quê | `diferencas_vigente.csv` da capitalização |
| Células preenchidas pelo EBITDA divulgado e pela obra de concessão | `ebitda_ttm__source` e `capex_ttm__concession_works` |
| Efeito nas hipóteses do estudo | Nova estimação, se houver |
| Parecer da auditoria independente | [auditoria_base40_20261224](../../../versionado/audits/auditoria_base40_20261224/LEIA_ME.md) |

Quando a base sair, este arquivo recebe os números, os três documentos passam de "deve" a "é", e o texto de [ln_me](REGRAS.md#valor-de-mercado) e dos fatores ganha a data final de cada fonte.
