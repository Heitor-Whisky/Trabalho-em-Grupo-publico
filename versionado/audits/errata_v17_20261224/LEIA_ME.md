# Lista única da errata da v17 (24/12/2026)

Só registro: nenhum arquivo da v17 muda. A explicação, o tamanho por variável e o que ficou fora estão em [ERRATA_V17.md](../../../docs/pesquisa/ERRATA_V17.md).

| Arquivo | O que tem |
| --- | --- |
| `errata_v17.csv` | A lista: companhia, datas, variável, valor da v17, valor certo, situação, causa e fonte |
| `resumo_por_variavel.csv` | Linhas, companhias, situação e diferença mediana por variável |
| `fora_da_lista.csv` | Contagem do que o programa leu e não listou, com o motivo |
| `montar.py` | Monta os três a partir das auditorias e registros versionados |
| `insumos/base_3_0_contra_v17.csv` | Diferenças entre a base da v17 e a da Base 3.0 (rodada5), que não está no git |
| `insumos/linhas_fora_da_base_3_0.csv` | Linhas da v17 que a Base 3.0 não tem |
| `insumos/ff3_2_25_linhas_da_auditoria.csv` | Quantidade, preço e valor da FF3 2.25 definitiva nas 113 linhas que a auditoria da Base 4.0 e a triagem dos dezembros apontaram |

**Conferência:** o programa compara cada `valor_v17` com `base_principal.parquet` e `painel_fundamentos.parquet` entregues e para na primeira diferença. Só 3.416 células reapresentadas e uma da visão da data não têm coluna ou linha na entrega; estão marcadas em `conferido_na_v17`.

**Quando duas fontes falam do mesmo retorno**, vale nesta ordem: documento (direitos, ações recebidas, proventos), série completa da B3, fórmula do dia ex e parcelas. A outra fonte fica citada e, se der número diferente, a `observacao` diz qual. Na dívida, as parcelas de fontes diferentes se somam. No painel, as medições se encadeiam na ordem em que foram feitas.
