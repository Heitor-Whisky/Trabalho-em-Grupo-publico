# Manutenção e organização

Cada pasta registra uma intervenção; os relatórios anteriores não foram substituídos. Exclusões não são cópias de segurança: um hash identifica o arquivo, mas não recupera seus bytes.

- `consolidacao_20260926`: [RELATORIO_CONSOLIDACAO](consolidacao_20260926/RELATORIO_CONSOLIDACAO.md)
- `limpeza_20260926`: [RELATORIO_LIMPEZA](limpeza_20260926/RELATORIO_LIMPEZA.md)
- `organizacao_20260918`: [RELATORIO_ORGANIZACAO](organizacao_20260918/RELATORIO_ORGANIZACAO.md)
- `organizacao_projeto_20260926`: Execução registrada; consultar inventários e scripts
- `limpeza_20261001`: limpeza geral, ~86 GB. [LEIA_ME](limpeza_20261001/LEIA_ME.md)
- `limpeza_20261002`: rodadas superadas da v10c e pilotos da v10d, ~22 GB. [LEIA_ME](limpeza_20261002/LEIA_ME.md)
- `limpeza_20261002b`: linhagem duplicada e etapas intermediárias da v10d, linhagem do run v10b, Excel v10b/v10c e temporários, 19,8 GB. [LEIA_ME](limpeza_20261002b/LEIA_ME.md)
- `limpeza_20261003`: rodada descartada, linhagem duplicada, etapas intermediárias e piloto da v10f; linhagem e partições das rodadas da v10d; temporários; 48,9 GB. [LEIA_ME](limpeza_20261003/LEIA_ME.md)
- `limpeza_20261003b`: variantes de teste da amostra de desempenho (base, base_repeticao, novo1, novo1b, novo2 e novo2b), 28,3 GB; fica a PIT completa de validação. [LEIA_ME](limpeza_20261003b/LEIA_ME.md)
- `limpeza_20261004`: área temporária `C:\motor_execucoes` (rodadas v10g, piloto e PIT completa de validação), depois de trazer as saídas finais da v10g para o projeto, 36,2 GB. [LEIA_ME](limpeza_20261004/LEIA_ME.md)
- `limpeza_20261004b`: painel longo e partições das rodadas v10f, saídas das travas, pastas do exportador do Excel, caches da COTAHIST, `__pycache__` de `data/` e rascunho da sessão; cerca de 35 GB. [LEIA_ME](limpeza_20261004b/LEIA_ME.md)
- `limpeza_20261005`: painel longo e partições de integração das rodadas v10g (fica a partição PIT lida pelo E07), pasta do exportador do Excel, `__pycache__` e `.pytest_cache`, rascunho da sessão; 11,6 GB. [LEIA_ME](limpeza_20261005/LEIA_ME.md)
- `limpeza_20261014`: rodadas contábeis da v11 superadas pela v11.2 (partições de integração e reintegradas do PIT e do reapresentado, painel longo do reapresentado; ficam o painel longo do PIT, as lacunas e o ICPC 09); 11,1 GB. [LEIA_ME](limpeza_20261014/LEIA_ME.md)
- `staging_v11_20261004` e `staging_v11_2_20261005`: remoção dos stagings das rodadas contábeis v11 e v11.2 em `C:\motor_execucoes`, depois da cópia conferida por sha256. [v11](staging_v11_20261004/LEIA_ME.md), [v11.2](staging_v11_2_20261005/LEIA_ME.md)
- `limpeza_20261016`: limpeza profunda antes da v12 (partições da rodada v11.2, rodadas superadas e demais grupos aprovados), 14,1 GB em 19.111 arquivos, sem erros. [LEIA_ME](limpeza_20261016/LEIA_ME.md)
- `staging_desempenho_20261016`: staging da revisão de desempenho e qualidade, 8.388 arquivos e 27,8 GB. [LEIA_ME](staging_desempenho_20261016/LEIA_ME.md)
- `staging_v12_20261017`: staging da rodada contábil v12, depois da cópia conferida para `data/audits/v12_20261016`, 6.044 arquivos e 28,4 GB. [LEIA_ME](staging_v12_20261017/LEIA_ME.md)

Organização corrente: [relatório](organizacao_projeto_20260926/RELATORIO_ORGANIZACAO.md).
