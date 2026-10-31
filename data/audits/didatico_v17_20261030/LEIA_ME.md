# Scripts da base v17 (30/10/2026)

Relatório: [LEIA_ME da base](../../exports/mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md). Plano: [PLANO_V17.md](../../../docs/pesquisa/PLANO_V17.md).

**Cadeia inteira:** `python scripts/rodar_entrega.py data/audits/didatico_v17_20261030/cadeia_v17.json`. `--desde copia` refaz tudo menos a política e a rodada contábil, que leva cerca de 2 horas e 50 minutos.

| Script | O que faz | Saídas |
|---|---|---|
| `_v17.py` | Caminhos da versão e carga de scripts anteriores como módulo | — |
| `gerar_correcoes_valor_v17.py` | As correções da v16 mais as do FCO em três níveis e as duas de giro | `correcoes_valor_v17.csv`, `correcoes_valor_v17_antes_ponte.csv`, `niveis_fco_v17.csv` |
| `gerar_alertas_comparabilidade_v17.py` | Alertas da v16 mais os da curadoria | `alertas_comparabilidade_v17.csv` |
| `preparar_metadados_v17.py`, `revisoes_conhecidas_v17.py` | Linhagem e revisões conhecidas sobre a formação v17 | `metadados_v17.parquet`, `revisoes_conhecidas_v17.json` |
| `montar_marcas_v17.py` | Marcas por linha, com as cinco novas | `marcas_v17.csv` |
| `equivalencia_escopo_b3_v17.py` | Regra B3 sobre o painel v17 | `equivalencia_escopo_b3.csv` |
| `gerar_config_v17.py` | As duas configurações da base, com o GPA em `replaced_rows` | `examples/prepare_didactic_panel_v17*.json` |
| `gerar_excecoes_base_v17.py` | Exceções de magnitude, só com origem lida na formação | `excecoes_base_v17.csv` |
| `trava_v17.py` | Trava-mestra contra a v16.2 e Gretl contra a base | `trava_v17.json`, `celulas_alteradas_v17.csv`, `trava/` |
| `gerar_abrir_no_gretl_v17.py` | Gretl com a amostra principal ativa | `gretl_v17.json`, `abrir_no_gretl_v17.inp` |
| `comparar_resultados_v17_v16_2.py` | Estimação v17 contra a v16.2 | `comparacao_resultados_v17_v16_2.json`, `t_agrupamentos_principais_v17.csv` |
| `gerar_excel_estudo_v17.py` | A planilha, derivada do gerador da v16.2 e depois editada à mão (aba Hipóteses e rótulos). O script da derivação foi removido em 31/10/2026, porque refazê-la apagaria essas edições; ele está no histórico do git | `BASE_ESTUDO_MESTRADO_v17.xlsx` |
| `selar_entrega_v17.py` | Confere byte a byte base, formação, estimação, painel, capitalização e as preservadas | `selo_v17.json` |

## O que a trava pegou

- **Mapa de colunas:** 4 células sem causa, que eram lacunas do mapa: `return_source`, `revenue_growth_small_base` e `revenue_growth_prior_base_assets_pct`. Jalles Machado 2022-06 é a regra do período irregular.
- **Ordem das causas:** `linhagem_v17` admitia todo o B/M, porque `equity_controlling` não existia na v16.2. `pl_controladores` passou para antes dela, e as 6.321 células do B/M respondem à causa real.
- **Limites de winsorização:** 25 pares variável-data acima de 10%, em `excecoes_limites_v17.csv`, cada motivo conferido contra a linha que mudou o extremo. A primeira versão dos motivos estava imprecisa em três variáveis e foi corrigida.
- **Cenários acima da tolerância:** `com_maturacao_4` (+23), `sem_quebra_comparabilidade` (−27) e os mínimos de observações no conjunto comum, com motivo escrito.

**Conferência da correção do FCO:** a RJ Capital 2013-03-31 é uma correção `na` da v16 pelo mesmo motivo que a guarda nova do motor passou a tratar, e o painel v17 já vem nulo. `check_panel` aceita esse caso e continua reprovando valor documentado sobre valor que mudou.

**Depois de escrever o LEIA_ME da base, rode o selo de novo.**
