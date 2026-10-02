# Mapa do projeto

| Pasta/arquivo | Responsabilidade | Regra |
|---|---|---|
| `COMECE_AQUI.md` | Entrada para o pesquisador | Aponta à entrega vigente |
| `ENTREGA_FINAL/ATUAL` | Consulta e reprodução da entrega vigente (v10d) | Links, sem duplicar bases |
| `ENTREGA_FINAL/HISTORICO` | Comparadores e histórico | Não confundir com a versão atual |
| `marketdata/` e `ui/` | Código produtivo e interface | Manter caminhos do pacote |
| `tests/` | Testes automatizados | Executar isoladamente, sem dados reais novos |
| `config/`, `config.yaml`, `examples/` | Configuração genérica e exemplos | Pesquisa usa receitas externas próprias |
| `docs/` | Contratos e índices temáticos | Catálogo identifica relatórios históricos |
| `scripts/` | Utilitários e scripts de rodadas | Consultar catálogo antes de executar |
| `data/raw`, `data/generations`, `data/current.json` | Fontes e geração operacional | Ponteiro define a geração ativa |
| `data/research` | Rodadas da pesquisa e insumos compartilhados | Não apagar por idade |
| `data/exports` | Entregas operacionais e derivados | Bases canônicas com manifestos |
| `data/audits` | Evidências, correções e candidatas; uma pasta por release (`v10a_20260929` … `v10d_20261001`) com configurações, rodadas e travas | [Índice](../../data/audits/README.md) distingue entrega atual e histórico |
| `data/maintenance` | Limpezas, mudanças de localização, inventários | Registro de cada manutenção |
| `data/work/ativo` | Novos rascunhos e trabalhos temporários | Um diretório identificado por tarefa |
| `data/work/arquivo` | Rascunhos e auxiliares retirados da raiz | Não é rotina produtiva nem checkpoint atual |
| `.test_runs/round11_env` | Ambiente Python validado | Preservar apesar do nome |
| `.git`, `.Rprofile`, `.vscode`, `*.egg-info` | Versionamento e integração do ambiente | Não tratar como lixo |
| Excel e referências na raiz | Caminhos históricos/salvos em receitas | Mantidos; acesso amigável pela entrega |

## Execuções pesadas

Uma rodada completa (regeneração, reintegração e lacunas das 277 companhias) ocupa 19–21 GB em disco. Em 02/10/2026, duas rodadas simultâneas travaram a máquina.

O contrato de dependências, aplicado na reintegração e na integração analítica, processa desde 02/10/2026 uma observação por vez ([medição](../../data/audits/contrato_por_observacao_20261002/LEIA_ME.md)). Isso reduziu o pico do cálculo (de 14,9 GB para 7,2 GB na maior companhia), mas o pico de cada processo de reintegração continua em cerca de 14 GB nas maiores companhias, por causa da gravação do Parquet ([teste](../../data/audits/teste_2_processos_20261002/LEIA_ME.md)). Com 1 processo, deixe pelo menos uns 18 GB livres. Regras:

- **Uma rodada por vez:** antes de iniciar, confira que nenhum `python` remanescente está em execução.
- **Reintegração com limite:** use `data/audits/v10d_20261001/executar_limitado.py reintegrar <config> --workers 1 --piso 2`.
  - O script limita os processos sem invalidar os checkpoints e interrompe a execução se a memória livre cair abaixo do piso.
  - **2 processos não cabem nesta máquina** ([registro](../../data/audits/teste_2_processos_20261002/LEIA_ME.md)). O vigia interrompeu as duas tentativas de 02/10/2026 em menos de 1 minuto: com 14 GB livres e com 21,7 GB livres, depois de fechar os outros programas. Na segunda, a memória livre chegou a 0,7 GB.
- **Nada pesado em paralelo:** não leia colunas de linhagem (`calculation_json`) enquanto uma reintegração roda.
- **Não editar `marketdata/` durante uma rodada:** a regeneração confere os hashes do código.
- **Exportar `MKL_THREADING_LAYER=sequential`.**
- **Retomada:** apague só os `*.partial.parquet` gerados pela própria execução interrompida e rode de novo; o checkpoint reaproveita o que foi concluído.

## Arquivamento físico realizado

`scratch`, `backups`, `build`, `.tmp` e os três diretórios `PAINEL_FUNDAMENTOS_MESTRADO_v*_export` foram movidos, quando presentes, para `data/work/arquivo/20260926`. Nomes finais: `rascunhos_legados` (antigo scratch), `copias_anteriores` (backups), `compilacoes_anteriores` (build), `temporarios_legados` (.tmp) e `exportadores/v3`, `v4`, `v5`.

Os arquivos foram movidos sem alteração de conteúdo, com hashes de origem/destino. Alguns scripts arquivados usavam o local original como raiz ou apontavam a execuções antigas. São registros históricos, não comandos ativos: não executá-los sem revisar os caminhos e a receita. O código produtivo e os scripts de `scripts/` não foram relocados. Mapeamento completo em [movimentações](../../data/maintenance/organizacao_projeto_20260926/movimentacoes.csv).

## Por que os dados assinados não foram movidos

Manifestos, configurações, exportações e checkpoints contêm caminhos e hashes. Movê-los indiscriminadamente poderia invalidar a retomada ou quebrar a linhagem. A organização desses dados é feita por catálogos e entradas claras; não por cópias, links simbólicos ou reescrita de manifestos históricos.

Novos trabalhos devem usar `data/work/ativo/<data>_<assunto>/`. Novas entregas usam pastas versionadas e um catálogo atualizado; dados e código não devem ser copiados para a raiz por conveniência.
