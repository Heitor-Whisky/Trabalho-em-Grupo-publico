# Base 4.0: o que muda em relação à v17 e à rodada5

A v17 não muda. Os números abaixo foram **medidos na v17** (ou na base citada), antes da rodada: dizem o tamanho do problema que a regra corrige, e não quantas linhas da Base 4.0 mudaram. Essa conta sai do `atualizar atribuir`, que dá a causa de cada célula. A do painel, publicado em 26/12/2026, está em [RESUMO_CONTRA_A_3_0.md](RESUMO_CONTRA_A_3_0.md); a da base entra lá quando ela sair ([como](LEIA_ME.md#como-preencher)). A regra por trás de cada linha está em [REGRAS.md](REGRAS.md).

## Da v17 (1.0) à rodada5 (3.0): já publicado

| Mudança | Versão |
| --- | --- |
| Documentos novos: a base passa a ter linhas de formação que a v17 não tinha, com a marca `curadoria_pendente` | 2.0 |
| Valor de mercado de 22 linhas da errata da v17 corrigido, e a capitalização única ([errata](../pendencias/v17_errata_e_antigos.md)) | 2.0 |
| D&A da DFC por rótulo ([medição](../../../versionado/audits/ebitda_dfc_20261129/LEIA_ME.md)) e receita que muda de apresentação no meio do ano ([medição](../../../versionado/audits/receita_apresentacao_20261129/prova_extremos.md)) | 2.0 |
| Marcas `capitalizacao_viva_corrigida`, `ttm_perimetro_misto`, `exercicio_nao_civil` e `ttm_quebra_apresentacao` | 2.0 |
| A coluna `ticker` sai do painel e a `v10d_ticker`, da base. O símbolo se pede à leitura ([CONSULTA.md](../../operacao/CONSULTA.md)) | 2.0 |
| Rota única da DRE, conflito de rotas, companhia-veículo, acumulado contraditado, versão substituída, DVA que contradiz | 3.0 |

Tamanho da base principal: 11.768 linhas e 352 companhias na v17; 11.771 e 353 na 2.0; 11.704 e 353 na 3.0; <!--n:linhas-->pendente<!--/n--> e <!--n:companhias-->pendente<!--/n--> na 4.0.

## Da rodada5 (3.0) à Base 4.0

### Retornos, momento e betas

| O que muda | Tamanho, medido na v17 |
| --- | --- |
| A janela passa do Yahoo à B3 quando a série está completa ([medição](../../../versionado/audits/yahoo_b3_completa_20261224/LEIA_ME.md)) | 9.189 de 9.395 janelas do Yahoo. A diferença passa de 1 ponto em 115 e fica entre 0,1 e 1 em 691 |
| Fórmula do dia ex nas janelas que já eram da B3 ([medição](../../../versionado/audits/b10_formula_dia_ex_20261223/LEIA_ME.md)) | 106 janelas mudam mais de 0,1 ponto, 99 delas na base principal |
| Momento e betas pela B3 ([medição](../../../versionado/audits/sinais_b3_20261224/LEIA_ME.md)) | 565 momentos mudam mais de 1 ponto; 176 vazios ganham valor |
| Última janela de quem saiu da bolsa ([registro](../../../versionado/live/deslistagem/LEIA_ME.md)) | 60 linhas no registro |
| Direitos de subscrição e ações de outra companhia ([tabela](../../../versionado/live/direitos_subscricao/LEIA_ME.md)) | 15 janelas: 10 corrigidas e 5 suspensas |
| Proventos iguais que a v17 contou uma vez só ([medição](../../../versionado/audits/parcelas_b3_20261223/LEIA_ME.md)) | 18 janelas, de 0,3 a 9,5 pontos |

### Demonstrações

| O que muda | Tamanho |
| --- | --- |
| `debt_assets_pct` sem arrendamento ([detalhe](../pendencias/estresse_retornos_cadastro.md)) | 723 linhas da v17 mudam mais de 5 pontos |
| Empréstimo que estava em "Outras obrigações" ([medição](../../../versionado/audits/divida_outras_obrigacoes_20261223/LEIA_ME.md)) | 485 linhas da v17, de 26 companhias |
| Caixa pela DFC, com a nota ([medição](../../../versionado/audits/caixa_divida_20261223/LEIA_ME.md)) | 525 linhas da v17, de 45 companhias |
| Risco sacado em coluna própria, no painel ([medição](../../../versionado/audits/risco_sacado_20261223/LEIA_ME.md)) | 1.110 linhas da v17, de 74 companhias; no painel da 4.0, <!--n:risco_sacado-->1.348<!--/n-->, de <!--n:risco_sacado_companhias-->85<!--/n--> |
| Comparativo copiado de outra data ([detalhe](../pendencias/contas_e_versoes.md)) | Errata da rodada5: 115 células da época e 386 reapresentadas |
| Mesma linha contada mais de uma vez ([medição](../../../versionado/audits/linha_repetida_20261224/LEIA_ME.md)) | Na v17, 187 células da época e 3.661 reapresentadas |
| Versão 1 do RAD | Células do painel, na época e na reapresentada: <!--n:celulas_versao1_pit-->454<!--/n--> e <!--n:celulas_versao1_restated-->158<!--/n--> |
| Comparativo zerado que o próprio período desmente | Idem: <!--n:celulas_zero_pit-->201<!--/n--> e <!--n:celulas_zero_restated-->968<!--/n--> |
| Obra de concessão no capex | Idem: <!--n:celulas_obra_pit-->1.580<!--/n--> e <!--n:celulas_obra_restated-->1.804<!--/n--> |
| EBITDA divulgado, que também decide qual D&A vale | Idem: <!--n:celulas_ebitda_pit-->298<!--/n--> e <!--n:celulas_ebitda_restated-->233<!--/n--> |

As correções de documento de 24 a 26/12/2026 (sinal trocado, divisão do lucro, minoritários, colunas de outro período, depreciação zerada e outras) estão, uma a uma, no [resumo](RESUMO_CONTRA_A_3_0.md) e em [REGRAS.md](REGRAS.md).

Cada chave do motor foi provada sozinha na nuvem: só muda o que devia ([prova](../../../versionado/audits/chaves_balanco_nuvem_20261224/LEIA_ME.md)).

### Valor de mercado

A 4.0 é a primeira base com a capitalização refeita em todos os meses, sobre a FF3 2.25. `market_value`, `ln_me`, `bm`, `ln_bm` e `bm_pl_total` podem mudar em qualquer data. Mudam <!--n:valores_de_mercado-->pendente<!--/n--> linhas da base, <!--n:valores_de_mercado_5-->pendente<!--/n--> delas em mais de 5%.

### Colunas novas

| Coluna | Tabela |
| --- | --- |
| `gross_debt_without_leases`, `situacao_emissor_fca_na_data`, `situacao_registro_fca_na_data`, `nome_fca_na_data` | Base |
| `capitalizacao_prova_posterior`, `retorno_yahoo_sem_serie_b3` | Base, marcas |
| `supplier_finance_short`, `supplier_finance_long` | Painel |
| `ebitda_ttm__source`, `ebitda_estimated_ttm__source` | Painel |
| `capex_ttm__concession_works`, `capex_quarter__concession_works` | Painel |

`gross_debt_without_leases` já existia no painel. `financial_debt_identified` continua na base, mas deixa de ser o numerador de `debt_assets_pct`.

## Cuidados para quem compara as versões

- **`beta_months_replaced` e `sinal_mercado_ajustado` mudam de sentido.** Na v17, o mês da B3 era exceção. Na 4.0, é a regra: a contagem sobe e a marca deixa de incluí-lo.
- **`debt_assets_pct` muda de definição.** A diferença entre as versões não é revisão de dado.
- **As marcas antigas de capitalização** dizem que correção a linha teve na versão delas, e não que o valor de hoje veio dali.
- **A winsorização é por data.** Uma linha que muda pode mover o limite da data e, com ele, a cópia winsorizada de linhas que não mudaram.
