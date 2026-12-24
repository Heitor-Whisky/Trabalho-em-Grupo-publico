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

**Como os textos entram.** O bloco `base` entra no passo das decisões da cadeia, que confere o dicionário entrada por entrada. O bloco `painel` entra na publicação, com `atualizar publicar --textos`. O roteiro da rodada6 já aponta para o arquivo ([ATUALIZACAO.md](../../operacao/ATUALIZACAO.md)).

## O que fica pendente até a base sair

| O que | Número na Base 4.0 | De onde sai |
| --- | --- | --- |
| Linhas e companhias da amostra principal | <!--n:linhas-->pendente<!--/n--> linhas e <!--n:companhias-->pendente<!--/n--> companhias (na 3.0, 11.704 e 353) | Base |
| Conjuntos básico, ampliado, opcional, mercado e mercado anterior | <!--n:conjunto_basico-->pendente<!--/n-->, <!--n:conjunto_ampliado-->pendente<!--/n-->, <!--n:conjunto_opcional-->pendente<!--/n-->, <!--n:conjunto_mercado-->pendente<!--/n--> e <!--n:conjunto_mercado_anterior-->pendente<!--/n--> linhas (na 3.0, 11.704, 11.434, 11.366, 9.458 e 9.460) | Base |
| Último pregão do mercado | <!--n:ultimo_pregao-->pendente<!--/n--> | Mercado estendido |
| Fim da última janela, do CDI e dos fatores do NEFIN nas janelas da base | <!--n:ultima_saida-->pendente<!--/n-->, <!--n:cdi_ate-->pendente<!--/n--> e <!--n:fatores_ate-->pendente<!--/n--> | Base |
| Janelas no Yahoo, na B3 e em outra fonte (documento, sucessão ou saída da bolsa) | <!--n:janelas_yahoo-->pendente<!--/n-->, <!--n:janelas_b3-->pendente<!--/n--> e <!--n:janelas_documento-->pendente<!--/n--> (na 3.0, 9.364, 2.222 e 118) | Base |
| Janelas sem rótulo de segunda fonte | <!--n:janelas_sem_rotulo-->pendente<!--/n--> | Base |
| Valores de mercado que mudaram contra a 3.0 | <!--n:valores_de_mercado-->pendente<!--/n--> linhas, <!--n:valores_de_mercado_5-->pendente<!--/n--> delas em mais de 5% | Comparação das duas bases |
| Desses, os que a lista da capitalização não explica | <!--n:valores_de_mercado_sem_motivo-->pendente<!--/n--> | `diferencas_vigente.csv` da capitalização |
| Células do painel que mudaram contra a 3.0 | <!--n:celulas_pit-->pendente<!--/n--> na visão da época e <!--n:celulas_restated-->pendente<!--/n--> na reapresentada; <!--n:celulas_sem_causa-->pendente<!--/n--> sem causa | `atualizar atribuir rodada6` |
| EBITDA de doze meses que vale o divulgado | <!--n:ebitda_divulgado-->pendente<!--/n--> linhas do painel | `ebitda_ttm__source` |
| Capex de doze meses com obra de concessão | <!--n:capex_com_obra-->pendente<!--/n--> linhas do painel | `capex_ttm__concession_works` |
| Balanços com risco sacado em coluna própria | <!--n:risco_sacado-->pendente<!--/n--> linhas do painel | `supplier_finance_short` e `supplier_finance_long` |
| Efeito nas hipóteses do estudo | pendente, à mão | Nova estimação, se houver |
| Parecer da auditoria independente | pendente, à mão | [auditoria_base40_20261224](../../../versionado/audits/auditoria_base40_20261224/LEIA_ME.md) |

### Como preencher

[documentar_base.py](../../../scripts/documentar_base.py) mede os números, escreve cada um no lugar marcado destes documentos e gera `RESUMO_CONTRA_A_3_0.md`: linhas e companhias que entraram e saíram, valores por variável, valor de mercado por motivo, marcas e células do painel por regra.

```powershell
python -m marketdata conferir --esperar scripts/documentar_base.py --nova data/live/bases/viva_20270104_rodada6 --anterior data/live/bases/viva_20261125_rodada5 --auditadas `
    --atribuicao C:/motor_execucoes/vivo_rodada6/atribuicao_rodada5 --capitalizacao C:/motor_execucoes/capitalizacao_rodada6 `
    --mercado C:/motor_execucoes/mercado_rodada6 --painel <release>/painel_fundamentos.parquet --saida C:/motor_execucoes/documentacao_rodada6
```

Sem `--gravar`, os documentos preenchidos ficam na pasta de saída, para leitura. Com ele, vão para esta pasta, e só se a base for mesmo a 4.0. O número sem insumo volta a ser `pendente`, com o que faltou em `numeros.json`.

**O que foi provado em 24/12/2026.** Com a Base 3.0 contra a v17, os dados reais que existem: as contagens da tabela batem com os dois manifestos, as 73 linhas que saíram e os 167 valores de mercado que mudaram são os da [errata da v17](../../../versionado/audits/errata_v17_20261224/LEIA_ME.md), e nas outras variáveis só faltam 13 diferenças menores que uma parte em um milhão, que a comparação não conta.

**O que não foi provado**, porque só a rodada6 gera, e tem só teste sintético: as células por regra, o motivo dos valores de mercado, as colunas novas da base e do painel, o último pregão e os motivos das linhas que saem.

### À mão, quando a base sair

- Tirar o aviso de rascunho do começo e pôr a situação da 4.0 na tabela das versões.
- Trocar "deve" por "é" nos três documentos e ligar o resumo neste índice.
- Rever o que [MUDANCAS.md](MUDANCAS.md) mediu na v17 contra o número da base.
