# O que mudou contra a base anterior

Gerado por `scripts/documentar_base.py`. As regras estão em [REGRAS.md](REGRAS.md).

Só o painel: 19.545 linhas e 430 companhias. Amostra, retornos, valores da base, valor de mercado e marcas: pendente, até a base sair.

## Células do painel, por tipo de mudança

| Mudança | Visão da época | Visão reapresentada |
| --- | --- | --- |
| Célula que a anterior não tinha | 40.386 | 43.754 |
| Vazia, passou a ter valor | 9.002 | 13.950 |
| Tinha valor, ficou vazia | 2.860 | 2.557 |
| Valor mudou | 49.842 | 50.779 |
| Valor igual, mudou só a situação | 2.543 | 2.847 |

## Células do painel, por regra

| Causa | Células, visão da época | Companhias, visão da época | Células, reapresentada | Companhias, reapresentada |
| --- | --- | --- | --- | --- |
| `risco_sacado_20261223` | 38.994 | 430 | 42.288 | 430 |
| `divida_outras_obrigacoes_20261223` | 13.108 | 38 | 13.422 | 38 |
| `divida_pela_nota_20261224` | 10.577 | 30 | 10.657 | 30 |
| `caixa_pela_dfc_20261223` | 9.367 | 48 | 9.016 | 44 |
| `minoritarios_no_operacional_20261225` | 4.955 | 9 | 3.757 | 9 |
| `minoritarios_na_descontinuada_20261224` | 4.294 | 13 | 3.543 | 13 |
| `erros_de_conta_20261224` | 3.042 | 74 | 3.486 | 56 |
| `linha_do_documento_mais_recente_20261224` | 492 | 79 | 5.642 | 215 |
| `janelas_fora_do_catalogo_20261225` | 1.822 | 113 | 2.851 | 115 |
| `depreciacao_zerada_20261225` | 2.527 | 37 | 2.108 | 27 |
| `colunas_de_outro_periodo_20261224` | 1.896 | 28 | 1.937 | 24 |
| `divisao_do_lucro_complemento_20261225` | 1.814 | 120 | 1.749 | 110 |
| `capex_obra_concessao_20261209b` | 1.580 | 14 | 1.804 | 14 |
| `documento_novo` | 1.319 | 8 | 1.593 | 8 |
| `depreciacao_sinal_e_omitida_20261225` | 1.339 | 22 | 1.489 | 22 |
| `trimestre_isolado_20261225` | 1.099 | 53 | 1.300 | 31 |
| `divisao_do_lucro_20261225` | 1.154 | 118 | 1.155 | 93 |
| `sinal_trocado_20261224` | 880 | 19 | 758 | 12 |
| `veiculo_20261213b` | 662 | 10 | 775 | 9 |
| `zero_comparativo_20261214` | 201 | 15 | 968 | 23 |
| `lucro_dos_controladores_20261224` | 364 | 23 | 370 | 22 |
| `rota_dre_20261208` | 374 | 36 | 332 | 30 |
| `versao1_rad` | 454 | 18 | 158 | 28 |
| `rota_dre_acordo_20261225` | 160 | 60 | 414 | 68 |
| `total_contra_socios_20261225` | 243 | 5 | 313 | 5 |
| `juiz_ebitda_divulgado_20261208` | 298 | 55 | 233 | 47 |
| `comparativo_copiado_20261214` | 105 | 7 | 310 | 6 |
| `leitura_de_pessoa_20261225` | 56 | 5 | 69 | 4 |
| `divida_pelas_filhas_20261223` | 55 | 3 | 21 | 1 |
| `data_prova_escala_20261224` | 64 | 1 | 0 | 0 |
| `controladores_com_o_total_20261224` | 26 | 7 | 26 | 6 |
| `conflito_rotas_desempate_20261213` | 0 | 0 | 47 | 9 |
| `schlosser_trimestres_20261225` | 22 | 1 | 24 | 1 |
| `versao_substituida_20261209` | 25 | 7 | 0 | 0 |
| `conflito_rotas_20261208` | 2 | 1 | 22 | 4 |
| `dva_contradiz_20261211` | 16 | 1 | 8 | 1 |
| `quebras_receita_20261130` | 9 | 3 | 1 | 1 |
| `lucro_da_individual_20261225` | 2 | 1 | 7 | 1 |
| `primeiro_trimestre` | 0 | 0 | 2 | 1 |
| `total_da_individual_20261225` | 0 | 0 | 0 | 0 |
| `sem_causa` | 1.236 | 124 | 1.232 | 105 |

Cada célula conta uma vez, na primeira regra que a explica; a regra com zero não foi a primeira em nenhuma. A regra que cria uma coluna conta as células dela, também as vazias. `sem_causa` é a célula em que o programa não achou a marca de uma regra.
