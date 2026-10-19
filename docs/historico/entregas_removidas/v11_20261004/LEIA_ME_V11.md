# Painel de fundamentos v11 (04/10/2026)

O painel v11 refaz o [painel v10g](../v10g_20261003/LEIA_ME_V10G.md) numa rodada contábil única, com as correções contábeis da [revisão v11](../../../docs/pesquisa/PLANO_V11.md), e acrescenta 33 companhias:
- as 32 que a aba de referência tinha excluído por histórico ([round15](../../research/round15/montar_universo.py)): 12 por correção da contagem de DFP e 20 pela safra 2025;
- a Atom/Fictor (BR_CVM_015423). O painel traz o histórico inteiro dela; a base didática usa só o regime Atom, de 2020-06-30 a 2024-12-10 (tema E12).

O painel v11 é a entrada da formação v11 e da base didática v11. A tabela de correspondência das versões está em [docs/pesquisa/VERSOES.md](../../../docs/pesquisa/VERSOES.md).

**Tamanho:** 18.572 observações de 368 companhias, com 398 colunas.
- **Novas:** 771 observações das 33 companhias (a maior parte de 2020 em diante).
- **Reapresentado:** 20.017 linhas no painel reapresentado.

## O que muda nas chaves da v10g

A conferência é coluna a coluna, por companhia ([mudancas_vs_v10g.csv](mudancas_vs_v10g.csv); o [entregar.py](entregar.py) falha se aparecer uma companhia sem causa documentada). Resultado: nenhuma mudança inesperada.

| Causa | Companhias | Linhas × colunas | Origem |
|---|---:|---:|---|
| Versão e sha256 da política de escopo | 335 (todas) | 35.602 | política v11 com a lista de ausência documentada do consolidado (E06 a) |
| TIM: escopo individual com ausência documentada do consolidado | 1 | 1.227 | E06 a; ITR e DFP de 2024 e DFP 2025 |
| Rio Paranapanema: idem | 1 | 1.086 | E06 a |
| Tenda: DFP 125703 (1T23 reenviado como DFP) retirado do inventário | 1 | 124 | E06 b; a observação de 31/03/2023 passa a ser o ITR 125713 |
| RNI: economic_starts do DFP 81209 | 1 | 342 | E06 c |
| Regras novas do catálogo documental v3 (controles) | 8 | 953 | E05 (CVC e Padtec) e E07 (lucros nulos) |
| Regras novas de metadados de período do catálogo v3 | 5 | 2.144 | E07 (lucros nulos) |

Na Schulz (E06 c), a correção do economic_starts não muda nenhuma coluna do painel. Ela entra na base didática pelo período comparado do crescimento da receita.

A TIM de 2026 ganha TTM pela rota de quatro trimestres aceitos (`accepted_vintages_continuity_hypothesis`, marcada como dependente de hipótese). Os trimestres de 2025 passam a existir com o escopo individual equivalente. A aquisição da V8.Tech (30/01/2026) entra como alerta de comparabilidade na base didática.

## Lacunas internas

| | Lacunas |
|---|---:|
| v10g | 30.717 |
| v11, das 335 da v10g | 30.464 |
| v11, das 33 novas | 1.342 |
| Sem causa mapeada | 0 |

**Trava contra a v10g** ([trava_vs_v10g.csv](trava_vs_v10g.csv)). Todas as falhas pertencem a classes esperadas:
- 14.022 chaves novas;
- 101 lacunas que viraram internas e 1 valor perdido, todos em companhias novas ou com mudança documentada;
- 94 aumentos de contagem por variável e causa, todos explicados pelas lacunas dessas companhias.

## Como foi feito

- **Insumos** ([data/audits/v11_20261004](../../audits/v11_20261004/preparar_v11.py)):
  - as linhas da v10g ficam primeiro e intactas;
  - as 32 foram extraídas das ZIPs anuais da CVM pelo método do round5, com conferência de 3 companhias da v10g;
  - as linhas de 2011 a 2025 da Fictor são as do round5/canonical. A liberação do round5 é um filtro do canonical, conferido nas companhias de conferência;
  - catálogo documental v3 (E05 e E07), metadados de período v3 (E07), controles pelo efeito das regras novas;
  - inventário de documentos com as correções do E06 ([documentos_corrigidos_v11.csv](../../audits/v11_20261004/documentos_corrigidos_v11.csv));
  - política de escopo v11 ([scope_policy_v11.json](../../audits/v11_20261004/scope_policy_v11.json)).
- **Piloto:** 11 companhias, com 3 de conferência, TIM, GEPA, Tenda, RNI, Schulz, Padtec, Fictor e uma das 32. Nas de conferência, as diferenças contra a v10g ficam só nos campos da política de escopo.
- **Rodada:** PIT, reapresentada (corte em 24/08/2026) e ICPC 09 das 368, de 15:09 a 19:13 de 04/10/2026, em `C:\motor_execucoes` (staging).
  - As saídas finais foram copiadas para [data/audits/v11_20261004](../../audits/v11_20261004/copia_para_o_projeto.json) e conferidas pelo sha256 (1.896 arquivos, 13,2 GB).
  - O staging foi apagado ([data/maintenance/staging_v11_20261004](../../maintenance/staging_v11_20261004/LEIA_ME.md)).
- **Entrega** ([entregar.py](entregar.py)): o procedimento da v10g, com estas diferenças:
  - as colunas de observação de todas as chaves vêm da linhagem da rodada;
  - as chaves novas recebem o nome da seleção v11;
  - as colunas de instrumento, liquidez e retorno ficam nulas nas novas, porque são medidas na formação.

## Arquivos

São os mesmos da v10g, com estas diferenças:
- `comparacao_v10g` e `trava_vs_v10g` substituem `comparacao_v10f` e `trava_vs_v10f`;
- `cobertura_novas_vs_v10g` substitui `cobertura_recuperadas_vs_277`;
- `mudancas_vs_v10g` é tabela nova;
- `empresas_v11.parquet` alimenta a aba Empresas.

Excel: [PAINEL_FUNDAMENTOS_MESTRADO_v11.xlsx](../../../PAINEL_FUNDAMENTOS_MESTRADO_v11.xlsx), aba Painel. Os painéis em Parquet e CSV ficam só na máquina local. O [manifest.json](manifest.json) registra o sha256 de cada arquivo.
