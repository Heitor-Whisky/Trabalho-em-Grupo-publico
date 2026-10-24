# Mapa do projeto

| Pasta/arquivo | Responsabilidade | Regra |
|---|---|---|
| `COMECE_AQUI.md` | Entrada para o pesquisador | Aponta à entrega vigente |
| `ENTREGA_FINAL/ATUAL` | Consulta e reprodução da entrega vigente (painel v14.1 e base v14.1; caminhos em `ENTREGA_FINAL/catalogo.json`) | Links, sem duplicar bases |
| `ENTREGA_FINAL/HISTORICO` | Comparadores e histórico | Não confundir com a versão atual |
| `marketdata/` e `ui/` | Código produtivo e interface (`ui/app.py` e `ui/navigation.py`: entrada e registro das páginas; `ui/app_pages/`: páginas; `ui/components/`: cartões, seletores de arquivo, links e status das tarefas; `ui/utils/`: leituras cacheadas, rótulos e tabelas; tema em `.streamlit/config.toml`) | Manter caminhos do pacote |
| `tests/` | Testes automatizados | Executar isoladamente, sem dados reais novos |
| `config/`, `config.yaml`, `examples/` | Configuração genérica e exemplos | Pesquisa usa receitas externas próprias |
| `docs/` | Contratos e índices temáticos | Catálogo identifica relatórios históricos |
| `scripts/` | Utilitários e scripts de rodadas | Consultar catálogo antes de executar |
| `data/raw`, `data/generations`, `data/current.json` | Fontes e geração operacional | Ponteiro define a geração ativa |
| `data/research` | Rodadas da pesquisa e insumos compartilhados | Não apagar por idade |
| `data/exports` | Entregas operacionais e derivados | Bases canônicas com manifestos |
| `data/audits` | Evidências, correções e candidatas; uma pasta por release e etapa (`v14_1_20261019`, `formacao_v14_1_20261019`, `didatico_v14_1_20261019`, `estimacao_v14_1_20261019`, `auditoria_independente_v14_20261019`, `v14_20261019`, `formacao_v14_20261019`, `didatico_v14_20261019`, `estimacao_v14_20261019`, `avaliacao_gaps_v13_20261019`, `v13_20261018`, `formacao_v13_20261018`, `didatico_v13_20261018`, `estimacao_v13_20261018`, `v12_20261016`, `formacao_v12_3_20261018`, `didatico_v12_3_20261018`, `estimacao_v12_3_20261018` e as anteriores) com configurações, rodadas e travas | [Índice](../../data/audits/README.md) distingue entrega atual e histórico |
| `data/maintenance` | Limpezas, mudanças de localização, inventários | Registro de cada manutenção |
| `data/work/ativo` | Novos rascunhos e trabalhos temporários | Um diretório identificado por tarefa |
| `data/work/arquivo` | Rascunhos e auxiliares retirados da raiz | Não é rotina produtiva nem checkpoint atual |
| `.test_runs/round11_env` | Ambiente Python antigo | Removido em 16/10/2026 ([registro](../../data/maintenance/limpeza_20261016/LEIA_ME.md)); o ambiente é o Anaconda P314 |
| `.git`, `.Rprofile`, `.vscode`, `*.egg-info` | Versionamento e integração do ambiente | Não tratar como lixo |
| Excel e referências na raiz | Caminhos históricos/salvos em receitas | Mantidos; acesso amigável pela entrega |

## Execuções pesadas

**Desde 03/10/2026** ([desempenho_20261003](../../data/audits/desempenho_20261003/LEIA_ME.md)):
- **Gravação em fluxo.** O contrato de dependências grava a saída à medida que a produz, e a reintegração agenda as companhias pelo tamanho. O pico por companhia caiu de cerca de 12 GB para cerca de 3,6 GB, e a reintegração e a integração rodam com 4 processos (`memory_budget_gb` 12, `memory_factor` 2,0).
- **Regeneração.** Usa no máximo 4 processos: com 6, o vigia interrompeu o `current` reapresentado.
- **Trilha por referência.** Com contratos `lineage_mode: "reference"`, a trilha fica cerca de 8 vezes menor. Preserve as partições da integração junto com o painel reintegrado ([retenção](RETENCAO.md)).
- **Fora do OneDrive, só de passagem.** Rodadas pesadas gravam em `C:\motor_execucoes\<rodada>`, porque o OneDrive, mesmo pausado, bloqueia e relê os arquivos recém-gravados. Essa pasta é temporária. Ao fim da rodada:
  1. copie para a pasta da rodada no projeto as saídas finais e os registros, com o recorte da [retenção](RETENCAO.md);
  2. confira a cópia pelo sha256, como em `data/audits/v10g_20261003/conferir_copia.py`;
  3. aponte `locais.json` e as entregas para o projeto;
  4. apague a pasta temporária, registrando a limpeza em `data/maintenance`.
  Nada que uma entrega lê pode ficar só em `C:\motor_execucoes`.

**Até 02/10/2026:**
- **Espaço e simultaneidade.** Uma rodada completa (regeneração, reintegração e lacunas das 277 companhias) ocupava 19–21 GB em disco. Em 02/10/2026, duas rodadas simultâneas travaram a máquina.
- **Pico de memória.** O contrato processava uma observação por vez ([medição](../../data/audits/contrato_por_observacao_20261002/LEIA_ME.md)), mas cada processo de reintegração passava de 11 GB nas maiores companhias, por isso a reintegração usava 1 processo ([teste](../../data/audits/teste_2_processos_20261002/LEIA_ME.md)).

Regras:

- **Uma rodada por vez:** antes de iniciar, confira que nenhum `python` remanescente está em execução.
- **Reintegração com limite:** use `data/audits/v10d_20261001/executar_limitado.py reintegrar <config> --workers <n> --piso 2`.
  - O script limita os processos sem invalidar os checkpoints e interrompe a execução se a memória livre cair abaixo do piso.
  - **Com o código anterior a 03/10/2026, 2 processos não cabiam nesta máquina** ([registro](../../data/audits/teste_2_processos_20261002/LEIA_ME.md)). Com a gravação em fluxo, 4 processos ficaram com pelo menos 7,8 GB livres.
- **Nada pesado em paralelo:** não leia colunas de linhagem (`calculation_json`) enquanto uma reintegração roda.
- **Acompanhamento:** `data/audits/desempenho_20261003/progresso.py <variante> --arquivo PROGRESSO.md --seguir 10` mantém um arquivo de situação que pode ficar aberto no editor.
- **Não editar `marketdata/` durante uma rodada:** a regeneração confere os hashes do código.
- **Exportar `MKL_THREADING_LAYER=sequential`.**
- **Na tomada e com a tampa aberta.** Nas rodadas da v10f, a máquina entrou em standby 1 s depois de passar para a bateria, e 176 min se perderam no meio das rodadas ([medição](../../data/audits/desempenho_20261003/LEIA_ME.md)). Desde 03/10/2026, o `executar_limitado.py`:
  - pede ao Windows para não suspender durante a etapa, o que não vale na bateria nem com a tampa fechada;
  - marca no registro de memória os saltos de mais de 5 s como "suspensão detectada";
  - fixa `PYTHONHASHSEED=0`, para a trilha de cálculo não depender da ordem de conjuntos entre execuções. Para `audit-gaps` e outros comandos rodados fora dele, exporte também `PYTHONHASHSEED=0`.
- **Retomada:** apague só os `*.partial.parquet` gerados pela própria execução interrompida e rode de novo; o checkpoint reaproveita o que foi concluído.

## Arquivamento físico realizado

`scratch`, `backups`, `build`, `.tmp` e os três diretórios `PAINEL_FUNDAMENTOS_MESTRADO_v*_export` foram movidos, quando presentes, para `data/work/arquivo/20260926`. Nomes finais: `rascunhos_legados` (antigo scratch), `copias_anteriores` (backups), `compilacoes_anteriores` (build), `temporarios_legados` (.tmp) e `exportadores/v3`, `v4`, `v5`.

Os arquivos foram movidos sem alteração de conteúdo, com hashes de origem/destino. Alguns scripts arquivados usavam o local original como raiz ou apontavam a execuções antigas. São registros históricos, não comandos ativos: não executá-los sem revisar os caminhos e a receita. O código produtivo e os scripts de `scripts/` não foram relocados. Mapeamento completo em [movimentações](../../data/maintenance/organizacao_projeto_20260926/movimentacoes.csv).

## Por que os dados assinados não foram movidos

Manifestos, configurações, exportações e checkpoints contêm caminhos e hashes. Movê-los indiscriminadamente poderia invalidar a retomada ou quebrar a linhagem. A organização desses dados é feita por catálogos e entradas claras; não por cópias, links simbólicos ou reescrita de manifestos históricos.

Novos trabalhos devem usar `data/work/ativo/<data>_<assunto>/`. Novas entregas usam pastas versionadas e um catálogo atualizado; dados e código não devem ser copiados para a raiz por conveniência.
