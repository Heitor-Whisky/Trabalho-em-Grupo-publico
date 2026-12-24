# Auditorias, conferências e registros

Cada pasta registra uma etapa: configurações, rodadas, travas, conferências e decisões. Desde a reorganização de 12/12/2026 ficam aqui só quatro tipos de pasta: o que o motor vivo, a leitura, as conferências ou o CI leem; os registros e provas que as regras curadas citam; a âncora v17; e a cadeia da base viva. As rodadas e entregas antigas (v5 a v16.2, revisões, auditorias independentes, blocos 6 e 7) saíram do master e estão no histórico do git e na tag `arquivo-pre-reorganizacao` ([lista](../../docs/operacao/PASTAS_ARQUIVADAS.txt); para ler uma: `git show arquivo-pre-reorganizacao:<caminho>`).

A release vigente é a do painel vivo (rodada5 em 12/12/2026), registrada no catálogo do computador (`data/live/catalogo_live.json`, fora do git); a leitura a abre por `Fundamentals("latest")`. A âncora acadêmica é a v17.

## Regras curadas, registros e conferências (dezembro de 2026)

| Pasta | Conteúdo |
|---|---|
| `errata_v17_20261224` | Lista única da errata da v17 e o programa que a monta ([LEIA_ME](errata_v17_20261224/LEIA_ME.md)) |
| `conferencia_20261209` | Conferências no computador (`pc/parte_*`): trava da liquidez, quantidades, tesouraria, dezembro da formação, rodada5 e mapa de dependências |
| `rota_dre_20261208` | Rota única da DRE e controladores |
| `identidade_lucro_20261208` | Lucro, LAIR, IR e descontinuadas TTM da mesma rota ([LEIA_ME](identidade_lucro_20261208/LEIA_ME.md)) |
| `veiculo_20261208` | Estoque de veículo ([LEIA_ME](veiculo_20261208/LEIA_ME.md)) |
| `deslistagem_20261208` | Fila das janelas de deslistagem, com os documentos a baixar ([LEIA_ME](deslistagem_20261208/LEIA_ME.md)) |
| `capitalizacao_faixa_20a50_20261208` | Saltos de capitalização de 20% a 50% ([LEIA_ME](capitalizacao_faixa_20a50_20261208/LEIA_ME.md)) |
| `capitalizacao_base_inteira_20261208` | Camadas v12.3, v12.4 e v15 na base inteira ([LEIA_ME](capitalizacao_base_inteira_20261208/LEIA_ME.md)) |
| `erro_provado_dezembro_20261211` | Linhas de dezembro da formação no registro de erro provado |
| `memoria_conferencias_20261210` | Medição de memória das conferências (comando `conferir`) |
| `curadoria_mes_novo_20261207` | Curadoria do mês novo da capitalização ([LEIA_ME](curadoria_mes_novo_20261207/LEIA_ME.md)) |
| `enjoei_fre_104942_20261207`, `escala_v15_3_documentos_20261207` | Documentos do registro de erro provado com zip e sha256 ([LEIA_ME](escala_v15_3_documentos_20261207/LEIA_ME.md)) |
| `ff3_v2_24_20261207` | Rodada da FF3 2.24 no computador ([LEIA_ME](ff3_v2_24_20261207/LEIA_ME.md)) |
| `receita_ttm_011207_022012_20261205` | Exceções da quebra de receita TTM de 011207 e 022012 |
| `capitalizacao_unica_20261203`, `base_capunica_20261204` | Capitalização única (A, B, C) e a base sobre ela ([LEIA_ME](capitalizacao_unica_20261203/LEIA_ME.md)) |
| `contas_20261130`, `versoes_erro_20261130` | Regras de contas e versões com erro da rodada 2 ([LEIA_ME](contas_20261130/LEIA_ME.md)) |
| `ebitda_divulgado_calibracao_20261129` | EBITDA divulgado, com documento, usado pelo juiz do motor ([LEIA_ME](ebitda_divulgado_calibracao_20261129/LEIA_ME.md)) |
| `capital_2011_2019_20261129` | Quantidade de ações contra o FRE, 2011 a 2019 ([LEIA_ME](capital_2011_2019_20261129/LEIA_ME.md)) |
| `receita_apresentacao_20261129` | Quebras de apresentação da receita |
| `ebitda_dfc_20261128`, `ebitda_dfc_20261129` | Dicionários com a leitura da DFC para o EBITDA ([LEIA_ME](ebitda_dfc_20261129/LEIA_ME.md)) |
| `auditoria_20261128` | Auditoria da v17 e da base viva; curadoria da capitalização ([LEIA_ME](auditoria_20261128/LEIA_ME.md)) |
| `bloco7_20261125` | Registro citado pelas regras da capitalização |

## Cadeia da base viva

| Pasta | Conteúdo |
|---|---|
| `rodada4_20261205` | Cadeia completa de uma rodada inteira e da base viva sobre ela, modelo da cadeia da rodada5 ([LEIA_ME](rodada4_20261205/LEIA_ME.md)) |
| `base_rodada3_20261201` | Base viva sobre o painel da rodada3; a cadeia da capitalização única e a configuração da rodada4 citam ([LEIA_ME](base_rodada3_20261201/LEIA_ME.md)) |
| `bloco8_20261126` | Bloco 8: lido por `marketdata/live/base.py` e `release.py` ([LEIA_ME](bloco8_20261126/LEIA_ME.md)) |
| `atualizacao_20261031`, `instrumento_20261031` | Atualização sob demanda e conferências da leitura e do kit (`conferir_leitura.py`, `conferir_kit.py`) |

## Âncora v17

| Pasta | Conteúdo |
|---|---|
| `v17_20261030` | Painel contábil v17: curadoria, rodada, comparador e release ([LEIA_ME](v17_20261030/LEIA_ME.md)) |
| `formacao_v17_20261030` | Formação v17 ([LEIA_ME](formacao_v17_20261030/LEIA_ME.md)) |
| `didatico_v17_20261030` | Base v17 ([LEIA_ME](didatico_v17_20261030/LEIA_ME.md)) |
| `estimacao_v17_20261030` | Estimação da base v17 ([LEIA_ME](estimacao_v17_20261030/LEIA_ME.md)) |

Os LEIA_ME da v17 não são editados e citam pastas que saíram do master: esses links valem na tag `arquivo-pre-reorganizacao`.

## Pastas antigas que ficam por ora

Ficam porque a rodada5, o preparo da base, o código ou o CI ainda as leem (mapa do computador de 12/12/2026). Saem quando o leitor mudar.

| Pasta | Quem lê |
|---|---|
| `v10d_20261001` | `executar_limitado.py` (lançador das etapas pesadas) e o código do motor |
| `melhorias_20261016` | `marketdata/services/quality_flags.py` e `cli.py` |
| `v11_20261004`, `v15_20261024` | configurações da rodada5 e o código do motor |
| `v16_20261028`, `formacao_v16_20261028` | `marketdata/live/update.py`, `fundamentals/release.py` e `conferir_leitura` |
| `formacao_v12_20261017`, `formacao_v12_1_20261017`, `revisao_v9_20261003`, `revisao_v11_20261004`, `revisao_v11_1_20261004`, `didatico_v12_1_20261017`, `didatico_v12_3_20261018`, `didatico_v15_2_20261026`, `didatico_v15_4_20261028` | `base_rodada.json` da base vigente (insumos do preparo da base) |
| `v10c_20261001`, `v16_2_20261030`, `politicas_ab_20260918`, `flexibilidade_fundamentos_B_20260926` | configurações da rodada5 |
| `formacao_v15_5_20261028` | `tests/test_rumo_v16.py` (CI) |
| `estimacao_v16_2_20261030` | `tests/test_estimation_v17.py` |
