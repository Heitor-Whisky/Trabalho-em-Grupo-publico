# `versionado/` e `data/`: o que o git guarda e o que fica só na máquina

Decisão 1 do plano de implementação de 12/12/2026 ([PLANO_IMPLEMENTACAO_20261212.md](../pesquisa/PLANO_IMPLEMENTACAO_20261212.md), tarefa C2), aplicada em 13/12/2026.

## A regra

- **`versionado/`** guarda o que está no git: dado curado e registros (regras do motor vivo em `versionado/live`, registro de curadoria em `versionado/conhecimento`), insumos que o motor e os testes leem, a âncora v17 e as provas e conferências citadas pelas regras.
- **`data/`** é só local e fica fora do git inteiro (`/data/` no `.gitignore`, sem exceção e sem `git add -f`): saídas de rodada, catálogo vivo (`data/live/catalogo_live.json`), releases (`data/live/<rótulo>`), downloads e arquivos grandes.
- As duas raízes têm a **mesma estrutura de pastas**: o arquivo que era `data/audits/x/y.csv` e estava no git é hoje `versionado/audits/x/y.csv`.

Por arquivo, não por pasta: 56 das 112 pastas que tinham arquivos no git são mistas no PC (medido em 13/12/2026), com arquivos no git e arquivos só da máquina lado a lado. A v17 é um exemplo: `painel_fundamentos.parquet` está no git e foi para `versionado/exports/v17_20261030`, enquanto `painel_reapresentado.parquet` continua em `data/exports/v17_20261030`.

## Como o código acha um arquivo

`marketdata.utils.paths`:

- `localizar(caminho, raiz)`: para `data/x` ou `versionado/x` (relativo à raiz ou absoluto dentro dela), devolve o de `versionado/` se existe, senão o de `data/`. Absoluto fora da raiz (o staging em `C:/motor_execucoes`) volta como veio. Numa pasta mista, localize o arquivo, não a pasta.
- `localizar_texto` e `localizar_textos`: o mesmo para caminhos gravados como texto em configurações, recibos e manifestos (as configurações da v17 citam `...\data\...`, e a v17 não muda).
- `buscar(raiz, "data/x", padrão)`: `glob` nas duas raízes (as safras de fontes: as antigas no git, as baixadas em `data/`).

Leem por essas funções: o preparo da rodada (configurações da v17), a cadeia da base (`marketdata/cadeia_base/config.py`, caminhos relativos da configuração), `Release.path` (catálogo e recibos), a estimação e o estudo (base didática), a capitalização (caminhos relativos), as safras de fontes e a interface (catálogo da entrega e seletores).

## Insumo de pasta datada: pelo nome

Desde 13/12/2026 (tarefa C4 do plano), o código do pacote não escreve o caminho de uma pasta datada (`versionado/audits/v17_20261030/...`). Ele pede o insumo pelo nome a `marketdata.utils.insumos.insumo`, que lê `config/insumos.json`, e passa o caminho por `localizar` como antes. Mudar uma pasta de lugar é mudar uma linha do registro. `tests/test_sem_pasta_datada.py` reprova a constante de caminho com diretório datado no pacote; docstring, comentário e texto de evidência (com espaço) ficam de fora. O registro está fora do fecho de imports da rodada.

## O que muda para quem trabalha

- Regra curada nova, registro ou prova que deve ficar no git: grave em `versionado/` e faça `git add` normal.
- Saída de rodada, release, download: `data/` (ou `C:/motor_execucoes`). Nada gerado vai para `versionado/`.
- Saídas antigas que ainda estão no git (rodadas passadas em `versionado/audits`) saem do git pela frente do Drive (tarefa C2/C6 do plano), com índice sha256, depois de trocar quem as lê.
- A vigia da cadeia da base trata `versionado/` como dado, igual a `data/`.

## No PC

Depois do `git pull` deste commit, o git apaga cada arquivo rastreado de `data/` e o grava em `versionado/`; o que não é rastreado fica onde estava. Pull só fora de rodada pesada. Conferência depois: `conferir_leitura.py` e `conferir_kit.py` (agora em `versionado/audits/instrumento_20261031/`).
