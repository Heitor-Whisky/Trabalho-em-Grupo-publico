# Auditorias e correções

Cada pasta registra uma etapa de uma versão: configurações, rodadas, travas e decisões. Painel contábil, formação e base didática têm o mesmo número de versão. Os caminhos canônicos da entrega estão no [catálogo](../../ENTREGA_FINAL/catalogo.json).

## Entrega vigente: v15

| Pasta | Conteúdo |
|---|---|
| `v15_20261024` | Rodada contábil do painel v15 (PIT, reapresentado e ICPC 09, com as versões originais do RAD): insumos e configurações (`preparar_v15.py`, `configs/`), lançador (`rodar_v15.sh`), cópia conferida por sha256 (`copiar_para_o_projeto.py`), comparador v15 × v14.1 (`comparar_v15_v14_1.py`, `causas_v15.py`), explicação de escala (`escala/`), curadoria `c2/` ([LEIA_ME](v15_20261024/c2/LEIA_ME.md)), piloto e configuração do release do painel (`painel/`) |
| `formacao_v15_20261024` | Formação v15 sobre o painel v15 (`preparar_formacao_v15.py`, [formacao_v15.json](formacao_v15_20261024/formacao_v15.json), `resultado/`) |
| `didatico_v15_20261025` | Base v15: metadados, marcas, gerador da configuração (`gerar_config_v15.py`), trava contra a v14.1, histórico por companhia, Gretl e gerador da planilha de leitura. [LEIA_ME](didatico_v15_20261025/LEIA_ME.md) |
| `estimacao_v15_20261025` | Estimação da base v15 e comparação na mesma amostra (`estimar_v15.py`). [LEIA_ME](estimacao_v15_20261025/LEIA_ME.md) |

Não há auditoria independente da v15; a última é a da v14.1 (abaixo).

## Entrega anterior preservada: v14.1

As pastas da v14.1 continuam no projeto como histórico e porque os scripts da v15 partem dos scripts e das saídas delas.

| Pasta | Conteúdo |
|---|---|
| `v14_1_20261019` | Rodada contábil do painel v14.1, só o que a v15 lê: PIT reintegrado, lacunas finais e ICPC 09 (lado A do comparador e das causas dos metadados), configurações de rodada (modelos da v15) e configuração do release. [LEIA_ME](v14_1_20261019/LEIA_ME.md) |
| `formacao_v14_1_20261019` | Configuração da formação v14.1 (de onde a da v15 parte). [LEIA_ME](formacao_v14_1_20261019/LEIA_ME.md) |
| `didatico_v14_1_20261019` | Base v14.1: metadados, marcas, gerador da configuração (`gerar_config_v14_1.py`), trava contra a v14, Gretl e gerador da planilha de leitura |
| `estimacao_v14_1_20261019` | Estimação da base v14.1 (`estimar_v14_1.py`, que a v15 importa, e os resultados da grade principal, comparados no LEIA_ME da base v15) |
| `auditoria_independente_v14_1_20261019` | Auditoria independente da v14.1 e do cenário conjunto. [Relatório](auditoria_independente_v14_1_20261019/RELATORIO_AUDITORIA_V14_1.md) |

## Ferramentas vigentes em pastas antigas

- `v10d_20261001/executar_limitado.py`: lançador das etapas pesadas, com limite de processos e vigia de memória ([execuções pesadas](../../docs/operacao/ORGANIZACAO.md#execuções-pesadas)).
- `desempenho_20261003/contratos/`: contratos de dependências com trilha por referência ([retenção](../../docs/operacao/RETENCAO.md)).
- `v12_20261016/copiar_para_o_projeto.py`: recorte da cópia das rodadas, importado pela cópia da v15.

As outras pastas de rodadas antigas que continuam existindo guardam só o que a cadeia da v15 lê (configurações, dicionários, políticas, catálogos e contas que as configurações apontam); não são entregas, e antes de mover ou apagar uma delas é preciso procurar o nome dela nas configurações e nos scripts da cadeia vigente (as pastas da v15 e da v14.1 acima) e nos manifestos.
