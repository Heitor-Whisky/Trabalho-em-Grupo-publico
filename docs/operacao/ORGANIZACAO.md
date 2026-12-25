# Mapa do projeto

| Pasta/arquivo | Responsabilidade | Regra |
|---|---|---|
| `COMECE_AQUI.md` | Entrada para o pesquisador | Aponta à entrega vigente |
| `ENTREGA_FINAL/ATUAL` | Consulta da entrega vigente (caminhos em `ENTREGA_FINAL/catalogo.json`) | Links, sem duplicar bases |
| `marketdata/` e `ui/` | Código produtivo e interface (`ui/app.py` e `ui/navigation.py`: entrada e registro das páginas; `ui/app_pages/`: páginas; `ui/components/`: cartões, seletores de arquivo, links e status das tarefas; `ui/utils/`: leituras cacheadas, rótulos e tabelas; tema em `.streamlit/config.toml`) | Manter caminhos do pacote |
| `tests/` | Testes automatizados | Executar isoladamente, sem dados reais novos |
| `config/`, `config.yaml`, `examples/` | Configuração genérica, exemplos e configurações das bases didáticas | Pesquisa usa receitas externas próprias |
| `docs/` | Contratos e índices temáticos | Índice em [docs/README.md](../README.md) |
| `scripts/` | Utilitários do projeto ([lista](../../scripts/README.md)) | Os scripts da cadeia de cada versão ficam em `versionado/audits` e `versionado/research` |
| `versionado/` | O que o git guarda (antes em `data/`, forçado com `git add -f`): dado curado, insumos, âncora v17, provas | Mesma estrutura de `data/`; [regra](VERSIONADO.md) |
| `data/` | Só local, fora do git inteiro: saídas, catálogo vivo, releases, downloads | Código acha cada arquivo por `marketdata.utils.paths.localizar` |
| `data/raw`, `data/generations`, `data/current.json` | Fontes e geração operacional | Ponteiro define a geração ativa |
| `versionado/research` | Insumos compartilhados da pesquisa | Não apagar por idade; [índice](../../versionado/research/README.md) |
| `versionado/exports` | Painel e base da entrega | Bases canônicas com manifestos; [índice](../../versionado/exports/README.md) |
| `versionado/audits` | Uma pasta por etapa: regras curadas, registros, conferências, cadeia da base viva e âncora v17 | [Índice](../../versionado/audits/README.md) |
| `data/work/ativo` | Rascunhos e trabalhos temporários | Um diretório identificado por tarefa |
| `.git`, `.github`, `.streamlit`, `.vscode`, `*.egg-info` | Versionamento, CI, tema e integração do ambiente | Não tratar como lixo |
| Excel na raiz | `PAINEL_FUNDAMENTOS_MESTRADO_v17.xlsx` (fora do git, refeito pelo exportador) e `BASE_ESTUDO_MESTRADO_v17.xlsx` (âncora v17). As planilhas e manifestos v14.1 a v16.2 saíram do master em 12/12/2026 (tag `arquivo-pre-reorganizacao`); no computador podem existir cópias fora do git | Caminhos assinados em receitas; acesso amigável pela entrega |

O ambiente Python é o Anaconda P314 ([dependências](DEPENDENCIAS_P314.md)).

## Execuções pesadas

- **Gravação em fluxo.** O contrato de dependências grava a saída à medida que a produz, e a reintegração agenda as companhias pelo tamanho. A reintegração e a integração rodam com 4 processos (`memory_budget_gb` 12, `memory_factor` 2,0).
- **Regeneração.** Nesta máquina, 2 processos (`REGEN_WORKERS=2`, o padrão de `versionado/audits/v15_20261024/rodar_v15.sh`). Mais de 4 já fez o vigia de memória interromper o `current` reapresentado.
- **Trilha por referência.** Com contratos `lineage_mode: "reference"` (`data/audits/desempenho_20261003/contratos/`), a trilha fica cerca de 8 vezes menor. A trilha completa precisa das partições da integração, que o recorte de cópia não guarda ([retenção](RETENCAO.md)).
- **Fora do OneDrive, só de passagem.** Rodadas pesadas gravam em `C:\motor_execucoes\<rodada>`, porque o OneDrive, mesmo pausado, bloqueia e relê os arquivos recém-gravados. Essa pasta é temporária. Ao fim da rodada:
  1. copie para a pasta da rodada no projeto as saídas finais e os registros, com o recorte da [retenção](RETENCAO.md);
  2. confira a cópia pelo sha256, como em `versionado/audits/v15_20261024/copiar_para_o_projeto.py`;
  3. aponte as configurações e as entregas para o projeto;
  4. apague a pasta temporária.

  Nada que uma entrega lê pode ficar só em `C:\motor_execucoes`.

Regras:

- **Uma rodada por vez:** antes de iniciar, confira que nenhum `python` remanescente está em execução.
- **Lançador com limite:** `versionado/audits/v10d_20261001/executar_limitado.py regenerar|reintegrar <config> --workers <n> --piso <GB livres>`, como em `versionado/audits/v15_20261024/rodar_v15.sh` (regeneração com piso 4, reintegração com 4 processos e piso 2, cada etapa repetida a partir dos pontos de controle se o vigia interromper).
  - O script limita os processos sem invalidar os checkpoints e interrompe a execução se a memória livre cair abaixo do piso.
- **Nada pesado em paralelo:** não leia colunas de linhagem (`calculation_json`) enquanto uma reintegração roda.
- **Não editar `marketdata/` durante uma rodada:** a regeneração confere os hashes do código.
- **Variáveis:** `MKL_THREADING_LAYER=sequential`, `PYTHONUTF8=1` e `PYTHONHASHSEED=0`.
- **Na tomada e com a tampa aberta.** O `executar_limitado.py`:
  - pede ao Windows para não suspender durante a etapa, o que não vale na bateria nem com a tampa fechada;
  - marca no registro de memória os saltos de mais de 5 s como "suspensão detectada";
  - fixa `PYTHONHASHSEED=0`, para a trilha de cálculo não depender da ordem de conjuntos entre execuções. Para `audit-gaps` e outros comandos rodados fora dele, exporte também `PYTHONHASHSEED=0`.
- **Retomada:** apague só os `*.partial.parquet` gerados pela própria execução interrompida e rode de novo; o checkpoint reaproveita o que foi concluído.

## Conferências no PC

Uma conferência roda o motor sobre partições de uma rodada para medir uma regra nova. Em 09/12/2026 três passaram do teto de ~4 GB (M2 4,1 GB; K2 5,3 GB; K3 5,2 GB na 021067 reapresentada) e duas rodaram juntas. A causa estava nos scripts, não no motor: chamavam `apply_contract`, que monta a saída inteira em memória, segurando a partição de entrada e vários contratos no mesmo processo, e liam a linhagem inteira para comparar quatro colunas. Numa partição sintética de 0,78 GB, esse jeito chega a 2,8 GB; o caminho da rodada (`apply_contract_to_parquet`, sem referência à entrada) chega a 1,2 GB, com a mesma saída.

- **Sempre pelo comando:** `python -m marketdata conferir [--esperar] [--teto 4] script.py [argumentos]`. Ele pega a trava de trabalho pesado (`C:\motor_execucoes\pesado.lock`), a mesma de `atualizar rodar`: uma conferência por vez, nunca durante uma rodada, e a rodada não começa durante uma conferência. Ocupado, recusa (código 3); com `--esperar`, espera a vez, e duas conferências pedidas em sequência rodam uma depois da outra.
- **Teto:** a memória da árvore de processos do script é lida 4 vezes por segundo; acima do teto (4 GB, ou `MARKETDATA_TETO_CONFERENCIA_GB`), a árvore é encerrada (código 4) e o pico vai a `C:\motor_execucoes\conferencias.jsonl`. Grave as saídas a cada companhia, para recomeçar de onde parou.
- **O motor como a rodada:** nos scripts, use `marketdata.live.conferencia`:
  - `aplicar_contrato(origem, contrato, destino)` aplica o contrato num processo novo e grava em disco, como `reintegrate_panel`; mesmo resultado que `apply_contract`;
  - `tarefa(modulo, funcao, argumentos)` roda qualquer função importável num processo novo (uma companhia por processo, para a memória voltar ao sistema);
  - `comparar_celulas(a, b)` compara duas saídas lendo só as chaves e as colunas comparadas, nunca `calculation_json`.
- **Não faça:** `apply_contract(frame.clone(), ...)` com a partição guardada numa variável, vários contratos ou companhias no mesmo processo, `pl.read_parquet` de uma partição inteira para comparar poucas colunas.

### Antes e depois de uma rodada

As três conferências de uma rodada estão no pacote (`marketdata/live/conferir_rodada.py`), com a rodada como parâmetro:

```bash
python -m marketdata conferir scripts/conferir_rodada.py inicial rodada6 --pc --sha256 --saida <arquivo.json>        # antes: insumos, regras, bloqueios, disco
python -m marketdata conferir scripts/conferir_rodada.py leitura rodada6 --release rodada6 --saida <arquivo.json>    # depois: a leitura contra o painel
python -m marketdata conferir scripts/conferir_rodada.py catalogo rodada6 --release rodada6 --saida <arquivo.json>   # depois: indicadores e múltiplos
```

- **O que é de cada rodada** (datas, listas de insumos, amostra, omissões conhecidas) fica em `config/conferencias/<rodada>.json`. Uma rodada nova ganha o seu arquivo; o código não muda. `--release` aceita o nome do release ou o caminho absoluto da pasta com `release.json`; sem ele, vale o da configuração (na rodada6, `rodada6_base`).
- **Saída:** 0 passou; 1 reprovou ou tem item pendente (na inicial com `--pc`, também item que não deu para conferir); 2 faltou configuração, release ou insumo, e nada foi conferido.
- **Nada passa em branco:** parte que não comparou nenhum par reprova e sai em `sem_conferencia`. Release sem base de formação só passa se estiver em `releases_sem_base`, e o relatório diz que os múltiplos ficaram sem conferir.
- **Os comandos antigos continuam:** `scripts/conferir_fase_f.py` chama a inicial da rodada6, com a mesma saída. A publicação ainda chama os dois scripts de `versionado/audits/instrumento_20261031`; a troca espera a Base 4.0 ([pendência](../pesquisa/pendencias/rodada_e_publicacao.md)).

## Retenção no repositório (reorganização de 12/12/2026)

Regra igual para toda pasta de `data/` (desde 13/12/2026, o que fica no git está em `versionado/`, ver [VERSIONADO.md](VERSIONADO.md)): fica no master o que for (1) dado curado ou registro que as regras citam, (2) insumo que o motor, a leitura, as conferências, o CI ou o preparo da base leem, (3) a âncora v17, ou (4) a release vigente e a anterior imediata. O resto sai do master, sem reescrever o histórico: continua no git e na tag `arquivo-pre-reorganizacao` ([lista do que saiu](PASTAS_ARQUIVADAS.txt); para ler, `git show arquivo-pre-reorganizacao:<caminho>`). Uma pasta que fica só porque um leitor antigo ainda a cita sai quando o leitor mudar. Antes de tirar uma pasta, procure o nome dela no código, nas configurações da rodada vigente, no `base_rodada.json` da base vigente e no CI; o mapa do computador de 12/12/2026 fez essa busca para todas.

## Por que os dados assinados não são movidos

Manifestos, configurações, exportações e checkpoints contêm caminhos e hashes. Movê-los indiscriminadamente poderia invalidar a retomada ou quebrar a linhagem. A organização desses dados é feita por catálogos e entradas claras; não por cópias, links simbólicos ou reescrita de manifestos.

Novos trabalhos devem usar `data/work/ativo/<data>_<assunto>/`. Novas entregas usam pastas versionadas e um catálogo atualizado; dados e código não devem ser copiados para a raiz por conveniência.

Uma versão tem um número só para o painel contábil, a formação e a base didática (por exemplo, painel, formação e base v15). Exceções: a v15.2 é só da base, sobre o painel e a formação da v15.1, que não mudaram; a v15.3 é da base, da formação (só o valor de mercado) e da capitalização, sobre o painel da v15.1; a v15.4 é só da base (texto do dicionário e documentação), com os dados e a estimação da v15.3, conferidos pela trava; a v15.5 é da formação (refeita com o código corrigido), da base e da estimação, sobre o painel da v15.1. A v16 volta à regra: painel, formação e base v16; a v16.1 e a v16.2 também (painel, formação e base refeitos com a política de escopo de cada uma). Desde a v15.5: a configuração da base é achatada (sem `extends`), a cadeia roda por `scripts/rodar_entrega.py` com um JSON por entrega, os insumos da preparação da base entram no git (`scripts/verificar_clone.py` diz o que um clone refaz) e os `previsoes*.parquet` da estimação ficam fora do git, com o sha256 no manifesto da estimação. As pastas seguem `<etapa>_v<versão>_<data>`, com a data de cada etapa: `versionado/audits/v15_20261024` (rodada contábil), `formacao_v15_20261024`, `didatico_v15_20261025` e `estimacao_v15_20261025` (e, quando houver, `auditoria_independente_v<versão>_<data>`); em `versionado/exports`, `v15_20261024` (painel) e `mestrado_didatico_v15_20261025` (base).
