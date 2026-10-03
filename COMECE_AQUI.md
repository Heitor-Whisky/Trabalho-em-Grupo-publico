# Comece aqui

## Quero iniciar os exercícios de regressão em painel

**Base atual: [base didática v8 para Gretl](data/exports/mestrado_didatico_v8_20261002/base_gretl.csv).** São 7.380 observações de 230 companhias em 54 datas de formação comuns (fim de cada trimestre, de março de 2013 a junho de 2026), derivadas do painel v10f (com os ITR de 2026). Cada linha usa a demonstração mais recente recebida pela CVM até a data, o papel ON da companhia (PN quando a ON não passa na liquidez, Unit por último) e o retorno dos 3 meses seguintes. Para os papéis sem série no Yahoo (sobretudo de empresas que saíram da bolsa), o retorno vem da série de retorno total da B3, exceto nas janelas com evento sem valor conhecido (`price_source`, 982 linhas). Alternativas: excesso ao Ibovespa, excesso ao CDI e o papel mais negociado. Traz os modelos básico (ROA, PL/ativo, tamanho) e ampliado (+ FCO/ativo, crescimento da receita, dívida/ativo), a amostra comum (`complete_expanded`), a divisão temporal (`split`) e o macrossetor. Veja o [LEIA_ME](data/exports/mestrado_didatico_v8_20261002/LEIA_ME_BASE_DIDATICA_V8.md) e o da [v6](data/exports/mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md), que descreve as regras.

Base anterior: a [v7](data/exports/mestrado_didatico_v7_20261002/LEIA_ME_BASE_DIDATICA_V7.md), sobre o painel v10d e sem os papéis que saíram da bolsa (6.378 observações, 187 companhias).

Base anterior: a [v6](data/exports/mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md), até março de 2026 (6.209 observações).

Base anterior: a [v5](data/exports/mestrado_didatico_v5_datas_comuns_20261002/LEIA_ME_BASE_DIDATICA_V5.md), com o papel escolhido por volume (5.344 observações).

Base anterior: a [v4 sobre a v10d](data/exports/mestrado_didatico_v4_sobre_v10d_20261002/LEIA_ME_BASE_DIDATICA_V4.md), com datas de evento (5.336 observações).

Antes dela, a [v3 sobre a v10b](data/exports/mestrado_didatico_v3_sobre_v10b_20261001/LEIA_ME_BASE_DIDATICA_V3.md).

Bases anteriores: a base didática v2 (4.499 observações de 177 companhias, derivada da v9) e a primeira entrega didática foram aposentadas na limpeza de 01/10/2026. Ficaram a base principal da v2 (`data/exports/mestrado_didatico_v2_20260927/base_principal.parquet`) e os registros de validação. O [guia de reprodução da v2](docs/pesquisa/BASE_DIDATICA_V2.md) e o [registro da limpeza](data/maintenance/limpeza_20261001/LEIA_ME.md) dizem o que foi retirado.

## Quero consultar os dados do mestrado

**Abra [PAINEL_FUNDAMENTOS_MESTRADO_v10f.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v10f.xlsx) e use a aba Painel.** A v10f é a v10d com os ITR de 2026 (14.565 observações; os valores point-in-time até 2025 são idênticos aos da v10d). Veja o [LEIA_ME da v10f](data/exports/v10f_20261002/LEIA_ME_V10F.md).

A [v10d](PAINEL_FUNDAMENTOS_MESTRADO_v10d.xlsx) continua disponível. Receita, EBIT, lucros e FCO são os da v10b. A v10d amplia EBITDA (61%), Capex e FCL (48%), arrendamentos e dívida líquida sem arrendamentos, com as hipóteses rotuladas, e traz crescimentos de EBIT, lucro e FCO; mantém as colunas reapresentadas (`*_restated`) e o ICPC 09 da v10c. Veja o [LEIA_ME da v10d](data/exports/v10d_20261001/LEIA_ME_V10D.md).

A v10a está documentada no [LEIA_ME da v10a](data/exports/v10a_20260930/LEIA_ME_V10A.md); o Excel dela foi aposentado na limpeza de 01/10/2026. São as mesmas 277 companhias e 14.106 observações da v9, com menos lacunas e nenhuma lacuna interna silenciosa. As lacunas internas das quatro variáveis obrigatórias caíram de 528 para 335 no trimestral e de 991 para 649 no TTM. Cada variável principal tem colunas `__gap` e `__gap_cause`. Há também o crescimento TTM entre observações (`*_ttm_yoy_panel`). Leia o [LEIA_ME da v10a](data/exports/v10a_20260930/LEIA_ME_V10A.md) e as [definições de lacuna](docs/pesquisa/LACUNAS_INTERNAS.md).

A v9, descrita abaixo, continua disponível: **[PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx](PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx)**, aba Painel. Há uma única tabela com 277 companhias e 14.106 observações. TTM recuperados, herança individual, indicadores, liquidez e retornos estão incorporados. Não é necessário combinar versões ou outras abas de dados.

Consulte o [diagnóstico e alternativas para as lacunas](data/exports/ttm_integrado_20260926/LEIA_ME_TTM.md), o [Parquet canônico](data/exports/ttm_integrado_20260926/painel_fundamentos.parquet) e a [configuração de exportação](data/exports/ttm_integrado_20260926/exportacao_documentada.json). A v9 incorpora a soma dos quatro trimestres aceitos quando faltava TTM. Os alertas de escopo e disponibilidade temporal permanecem explícitos. Variantes distintas ocupam colunas identificadas na mesma linha.

As versões anteriores permanecem em [Histórico](ENTREGA_FINAL/HISTORICO/LEIA_ME.md). O [atalho da entrega atual](ENTREGA_FINAL/ATUAL/LEIA_ME.md) abre a v10f.

## Quero usar o programa para outra extração

Consulte [o guia do extrator](docs/EXTRACTOR_GUIDE.md) e [instalação/uso técnico](README.md). No Windows, `abrir_interface.cmd` continua disponível. A pesquisa não é requisito para usar o extrator.

## Quero compreender como chegamos à base

Consulte [o histórico da pesquisa](docs/pesquisa/LEIA_ME.md), [o catálogo de auditorias](data/audits/README.md) e [o índice geral da documentação](docs/README.md).

## Quero trabalhar no código ou manter os arquivos

Consulte [o mapa do projeto](docs/operacao/ORGANIZACAO.md), [scripts](scripts/README.md), [exemplos](examples/README.md) e [regras de retenção](docs/operacao/RETENCAO.md).

Não execute scripts de rodadas antigas como se fossem a rotina atual. Não combine variantes de EBITDA, dívida ou ROIC silenciosamente. Não apague `.test_runs/round11_env`, apesar do nome: contém o ambiente validado.

Organização registrada em [RELATORIO_ORGANIZACAO.md](data/maintenance/organizacao_projeto_20260926/RELATORIO_ORGANIZACAO.md). Nenhuma base ou fórmula foi recalculada nesta organização.
