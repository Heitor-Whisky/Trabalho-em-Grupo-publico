# Auditorias e correções

Cada pasta registra uma etapa de uma versão: configurações, rodadas, travas e decisões. Painel contábil, formação e base didática têm o mesmo número de versão. Os caminhos canônicos da entrega estão no [catálogo](../../ENTREGA_FINAL/catalogo.json).

## Entrega vigente: v14.1

| Pasta | Conteúdo |
|---|---|
| `v14_1_20261019` | Rodada contábil do painel v14.1 (PIT e ICPC 09, com a cópia conferida do reapresentado da v14), comparador contra a v14 e configuração do release do painel. [LEIA_ME](v14_1_20261019/LEIA_ME.md) |
| `formacao_v14_1_20261019` | Formação v14.1 sobre o painel v14.1, com as variantes de limiar de 3 e 10 pp. [LEIA_ME](formacao_v14_1_20261019/LEIA_ME.md) |
| `didatico_v14_1_20261019` | Base v14.1: metadados, marcas, gerador da configuração (`gerar_config_v14_1.py`), trava contra a v14, Gretl e gerador da planilha de leitura |
| `estimacao_v14_1_20261019` | Estimação da base v14.1, na mesma amostra e no cenário dos critérios anteriores (`estimar_v14_1.py`, `comparar_v14_1_criterios_anteriores.py`) |
| `auditoria_independente_v14_1_20261019` | Auditoria independente da v14.1 e do cenário conjunto. [Relatório](auditoria_independente_v14_1_20261019/RELATORIO_AUDITORIA_V14_1.md) |

## Em preparação: v15

A v15 vai substituir a v14.1.

| Pasta | Conteúdo |
|---|---|
| `v15_20261024` | Insumos e configurações da rodada contábil (`preparar_v15.py`, `configs/`), lançador (`rodar_v15.sh`), cópia conferida por sha256 (`copiar_para_o_projeto.py`), comparador v15 × v14.1 (`comparar_v15_v14_1.py`, `causas_v15.py`), curadoria `c2/`, piloto e configuração do release do painel (`painel/`) |
| `formacao_v15_20261024` | Configuração e preparação da formação v15 |

## Ferramentas vigentes em pastas antigas

- `v10d_20261001/executar_limitado.py`: lançador das etapas pesadas, com limite de processos e vigia de memória ([execuções pesadas](../../docs/operacao/ORGANIZACAO.md#execuções-pesadas)).
- `desempenho_20261003/contratos/`: contratos de dependências com trilha por referência ([retenção](../../docs/operacao/RETENCAO.md)).
- `v12_20261016/copiar_para_o_projeto.py`: recorte da cópia das rodadas, importado pela cópia da v15.

As outras pastas de rodadas antigas que continuam existindo guardam só o que a cadeia da v15 lê (configurações, dicionários, políticas, catálogos e contas que as configurações apontam); não são entregas, e antes de mover ou apagar uma delas é preciso procurar o nome dela nas configurações e nos scripts da cadeia vigente (as pastas da v14.1 acima) e da v15 e nos manifestos.
