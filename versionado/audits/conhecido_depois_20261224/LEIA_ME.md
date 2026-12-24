# Células que leem um documento entregue depois do demonstrativo (24/12/2026)

Medição sobre a v17, só leitura. Refazer: `python versionado/audits/conhecido_depois_20261224/medir.py PASTA`, com os zips de ITR e DFP dos dados abertos da CVM (`itr_cia_aberta_AAAA.zip` e `dfp_cia_aberta_AAAA.zip`) em PASTA.

## O que acontece

O painel da época mostra, em cada demonstrativo, o que se sabia no dia da entrega dele. Às vezes falta um número nesse dia: a versão original não traz a coluna, ou um documento anterior da companhia ainda não tinha sido entregue. O motor então preenche a célula vazia com o documento que chegou depois e guarda a data verdadeira em `result_available_from`, com `result_known_at_observation_cutoff` falso. Um valor válido já conhecido na entrega nunca é trocado.

## O número

| | Células | Companhias |
| --- | ---: | ---: |
| Marcadas na v17 (`disponibilidade_temporal.parquet`) | 1.862 | 58 |
| O documento tardio é uma primeira entrega atrasada | 738 | 18 |
| É uma reapresentação (versão 2 ou posterior) | 1.116 | 42 |
| A data é de uma versão que os dados abertos não guardam (027650) | 8 | 1 |
| Sem a marca, por defeito do motor | 26 (22 com valor) | 7 (6 com valor) |

O atraso mediano é de 38 dias e o maior, de 829. Uma companhia pode estar em mais de um motivo. O detalhe por demonstrativo, com o documento, está em `demonstrativos.csv`. A coluna `documentos` traz todos os documentos que a companhia entregou naquela data, e não só o que a célula usou.

Na 003190 (Rede Energia), a versão 1 do ITR 3T12 não tem a coluna do período no consolidado. O patrimônio de −289,8 mi vem da versão 2, de 21/11/2014; os +123,2 mi da medição de 13/12 são do individual.

## O que as regras atuais já tratam

- **Leitura com data:** `Fundamentals` com `as_of` e o preparo da base só usam a célula depois da data verdadeira. A leitura cobre também as 26 sem marca, pela tabela `conhecimento_celulas_v17.parquet`.
- **Versão 1 do RAD (`--versao1`):** na rodada6, a versão original entra quando o RAD a tem, e parte das reapresentações deixa de ser usada. Quantas, só a rodada diz.
- **Painel aberto direto:** mostra o número tardio na linha antiga, com a data ao lado. O pesquisador decidiu manter assim (24/12/2026, "Como hoje, com a data ao lado").

## Efeito na base da v17

- Das células do painel, 221 caem em linhas da base: 96 já eram públicas na formação e 125 ainda não (`celulas_da_base.csv`).
- **Nenhuma regressora usa número antes da hora.** Seis valores têm data tardia. Cinco já eram públicos na formação: Cosan 03/2024 (`roa_pct`, `cfo_assets_pct` e `asset_turnover`), BrasilAgro 03/2023 e Sinqia 12/2021 (`cfo_assets_pct`). O sexto, `cfo_assets_pct` da BrasilAgro em 12/2022, saiu em 15/05/2023, depois da formação de 31/03/2023; está marcado como não conhecido e fica fora.

## O defeito das 26 células

`equity_controlling` e as contas derivadas dela saem do patrimônio total por um contrato que não está no modo `accepted_series_complete`. Só esse modo datava o resultado. Sem data, a etapa seguinte assumia a do próprio demonstrativo e a célula dizia que já era conhecida. Lista em `sem_data_no_motor.csv`. Das 26, quatro estão vazias no painel e entram só porque a leitura data as derivadas do patrimônio sem olhar se há valor: `equity_noncontrolling_gate_average` da 014311, 023426 e 024848, e `equity_noncontrolling_gate_prior_year_at_current_cutoff` da 027650.

A correção (`inherit_late_availability`, em `marketdata/services/analytical_contract.py`, também usada nos trimestres aceitos) faz o resultado herdar a data do componente mais tardio. Nenhum valor muda, só a data e a marca. Com as linhas reais da 003190, as quatro células de 2012 passam de 21/12/2012 e 30/04/2013 para 21/11/2014. As outras 18 com valor só se confirmam na rodada: contra a rodada anterior, a mudança esperada é de data e marca, nunca de valor.

A revisão independente do PR 202 achou mais dois caminhos em que a data tardia se perdia, corrigidos junto: a conta da DRE que muda de rota recebia a data da conta irmã (`profit_identity._switch`), e as três rotas do acumulado gravavam a data do demonstrativo mesmo na célula completada depois (`accepted_quarters`). Na v17, 7 demonstrativos (14 células) têm contas da DRE tardias ao lado de irmãs já conhecidas; quantas mudam de rota, só a rodada diz. A mesma revisão passou o código antigo e o novo por 242.788 células: nenhum valor mudou.

## Escala da IGB (006815) em 2011

- **DFP 2010 (6725, de 27/04/2011):** diz unidade com os números em milhares. Ativo de 135.182, patrimônio de −451.696, receita de 268 e prejuízo de 13.398.
- **ITR 1T11 (9734, de 15/06/2011):** repete o ativo e o patrimônio no comparativo, e a própria nota prova a escala dele. A prova da DFP existe desde esse dia, e a regra dela está datada de 26/11/2013.
- **Efeito:** os 12 meses de 03, 06 e 09/2011 misturam reais e milhares. Em 03/2011 a receita sai −191.732 (certo: R$ 76 mil) e o lucro, R$ 116,4 mi (certo: R$ 103,0 mi). Em 06 e 09/2011 a receita certa é −R$ 38 mil e −R$ 41 mil: o acumulado de 2010 é maior que o ano, no próprio documento. A IGB não tem linha na base antes de 30/06/2013.
- **Alcance de uma regra igual para todas** ("vale desde o primeiro documento que prova a escala"): só a DFP 2010 da IGB muda, nas duas versões entregues em 27/04/2011 (6707 v1 e 6725 v2). A contagem no catálogo da v17 cobre as 100.572 regras de escala, em 54 documentos e em todas as demonstrações: nenhuma outra companhia tem prova posterior à entrega ([regras_escala_prova_posterior.csv](regras_escala_prova_posterior.csv)). O pesquisador aprovou em 24/12/2026 ("Sim, desde a primeira prova"); a data nova está em `versionado/live/datas_de_prova.json`, e o preparo a aplica sem mudar o catálogo da v17.
- **Salto do ativo de R$ 128,5 mi (09/2011) para R$ 804,4 mi (12/2011):** é real. Os dois documentos estão em milhares. O aumento vem de clientes de longo prazo (R$ 418,9 mi, com o mesmo valor em receitas a apropriar no passivo) e de imposto diferido (R$ 257,1 mi).
