# FF3 2.24 e 2.25: código-fonte e esquema dos insumos (13/12/2026)

Cópia de leitura, para portar a FF3 ao pacote `marketdata` (fase D4). Nada do FF3 foi executado; só leitura e cópia.

Origem: `Trabalho Fama 3 Fatores/ff3_v2_24` e `ff3_v2_25` (pasta do Mestrado no PC, OneDrive), lida em 13/12/2026 ~11:30 UTC.
A 2.25 pode estar em edição: a cópia é o retrato desse momento (os sha256 estão em `arvore.csv`).

## O que está aqui

- `ff3_v2_24/` e `ff3_v2_25/`: todo `.py` de `scripts/` e `camada_dados/scripts/` (com subpastas, inclusive `tests/`),
  com o mesmo caminho relativo à pasta da versão e o sufixo `.txt` (fora do lint e do pytest). 71 `.py` por versão
  (56 de `scripts/`, 15 de `camada_dados/scripts/`). Os bytes são os originais (`versionado/** -text` no `.gitattributes`).
- Configurações e documentação pequenas (< 200 KB): as pastas `scripts/` só tinham `.py` e `.pyc`, então os demais
  arquivos vêm da raiz da versão e da raiz de `camada_dados/`:
  - 2.24: `LEIA_ME.md`, `MUDANCAS_V2_24.md`, `RELATORIO_V2_24.md`, `camada_dados/manifest.json`, `camada_dados/trocas_de_ordem.json`;
  - 2.25: `camada_dados/trocas_de_ordem.json`.
  - Ficaram de fora por tamanho (≥ 200 KB): `ff3_v2_24/manifest.json` e `ff3_v2_25/registro_copia_de_v2_24.json`.
  - Não copiados: listas e regras curadas em `fontes/` (CSV), parquets e zips.
- `arvore.csv`: todos os `.py` das duas versões (pasta inteira, inclusive `fontes/`, `insumos_corte_20261130/restaurados_git_25ca24c4`
  e `pacote_ff3_v3_11`): versão, caminho relativo, linhas, sha256, copiado (sim/não). 259 `.py` por versão.
- `insumos_esquema.json`: cada arquivo de dados (parquet, csv, zip, txt) de `ff3_v2_24/insumos_corte_20261130/`,
  `ff3_v2_24/camada_dados/dados/` e `ff3_v2_24/variantes/contemporanea/dados/` (279 arquivos): caminho relativo à pasta da versão,
  bytes, sha256, e para parquet/csv o esquema (colunas e tipos) e o nº de linhas (polars, leitura preguiçosa; CSV com separador detectado
  na 1ª linha). Para zip, a lista de nomes internos. Nenhum arquivo passou de 500 MB, então todos têm sha256.
  Também `caminhos_declarados_comum_v2_25`: as constantes de caminho de `scripts/comum.py` e `camada_dados/scripts/comum.py` da 2.25,
  avaliadas por leitura estática (ast, sem importar o módulo; critério principal e padrões das variáveis de ambiente), com `existe`.
  Ausentes no PC: `V25_DADOS`..`V28_DADOS` (versões antigas limpas), `RAD_CONFERENCIA`, `RAD_SEM_QUADRO_CONFERIDOS`,
  `MANIFESTO`, `TRAVA`, `EXECUCOES` da 2.25 (ainda não gerados) e `CVM_ZIPS[4]` da camada (`Trabalho em Grupo/data/research/round3/raw`).

## Conferência

Os 71 sha256 de `../ff3_v2_24_20261207/sha256_py_scripts_e_camada.txt` batem um a um com as linhas da 2.24 em `arvore.csv`
(71 iguais, 0 diferentes, 0 faltando): o código da 2.24 não mudou desde 07/12/2026.

Scripts usados (fora do repositório): `C:/motor_execucoes/ff3_fonte_20261213/scripts/ff3_fonte.py` e `ff3_pos.py`.

## Insumos declarados da cadeia da capitalização (2º pedido, 13/12/2026)

- `cadeia_insumos_v2_24.csv`: para as 12 etapas da cadeia no manifest da contemporânea 2.24 (eB1_acervo … e04_capitalizacao)
  e para as 6 etapas do `camada_dados/manifest.json` da 2.24: manifest, etapa, tipo (insumo|saida|codigo), caminho (relativo à pasta
  `CIÊNCIAS E DADOS APLICADA`), sha256 e bytes do manifest, existe_hoje, bytes_hoje, sha256_hoje_igual, copiado_fontes_cadeia.
  18.566 linhas (18.321 insumos distintos). Saídas com caminho relativo foram resolvidas contra a pasta da variante (ou da camada).
  - ~15,3 mil insumos estão só na nuvem do OneDrive (arquivos pequenos de `fontes/`): o sha256 de hoje **não foi conferido**
    (`sha256_hoje_igual` = "não conferido (só na nuvem do OneDrive)"), porque o OneDrive baixava menos de 1 arquivo por segundo.
  - 49 insumos não existem hoje (31 da contemporânea, entre eles os `COTAHIST_A20xx.ZIP` de `Trabalho em Grupo/data/research/round3/raw`; 18 da camada).
  - 3 com sha256 diferente do manifest: `Trabalho em Grupo/marketdata/services/{b3_total_return,estimation_preparation,formation_panel}.py` (eB1_acervo).
- `manifest_contemporanea_v2_24_cadeia.json`: só as entradas dessas 12 etapas do manifest da contemporânea 2.24.
- `fontes_cadeia/<versão>/fontes/...`: insumos da lista em pastas `fontes/` de versão, csv/json/txt/md de até 2 MB:
  224 arquivos, 6,1 MB (142 de `ff3_v2_1/fontes`, 82 de `ff3_v2_24/fontes`). Os demais só estão listados no CSV.
  As 5 cópias do cadastro da CVM (`*cad_cia_aberta.csv`, em `recuperacoes_v210` e `recuperacoes_v213`) ficaram de fora por decisão
  do Heitor (13/12/2026): têm nome, e-mail e telefone dos responsáveis de RI; estão só listadas no CSV, com o sha256.
- A 2.25 não tem manifest da contemporânea (não rodou inteira).
- Script: `C:/motor_execucoes/ff3_fonte_20261213/scripts/ff3_cadeia.py`.
