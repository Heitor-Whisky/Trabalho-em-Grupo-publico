# CLAUDE.md

Instrumento de fundamentos de companhias abertas brasileiras não financeiras (CVM, B3, Yahoo). O uso mais provável é pesquisa de mestrado; não há entrega do trabalho em curso. Plano: `docs/pesquisa/PLANO_INSTRUMENTO.md`.

## Por onde começar

- Dados: `Fundamentals("v17")`, ver `docs/operacao/CONSULTA.md`. Não leia o painel direto para responder uma pergunta: a camada de leitura cuida de data, símbolo e look-ahead.
- Hipótese nova: `python -m marketdata estudo`, ver `docs/operacao/ESTUDOS.md`.
- Documentos novos: `python -m marketdata atualizar`, ver `docs/operacao/ATUALIZACAO.md`.
- Conhecimento: `docs/conhecimento/` (peculiaridades da CVM, decisões, achados).
- Resultados da v17: `versionado/exports/mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md`.

## Ambiente

Windows, Python em `C:/Users/hcarr/anaconda3/envs/P314/python.exe`. Defina `MKL_THREADING_LAYER=sequential` (sem isso, numpy aborta), `MKL_CBWR=COMPATIBLE` (sem isso, as regressões variam no último dígito), `PYTHONUTF8=1` e `PYTHONHASHSEED=0`. Testes: `python -m pytest tests -q -p no:cacheprovider`, cerca de 5 minutos. Lint do CI: `ruff check --select E9 .`, e F nos arquivos listados em `.github/workflows`.

## Regras

- **A v17 é a âncora.** Arquivo listado em `manifest.json` de uma entrega nunca muda. Entrega preservada não é editada: errata vai no arquivo do tema em `docs/pesquisa/pendencias/` (índice em `docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md`, nenhum acima de 40 KB).
- **Identidade da rodada é o fecho de imports** (`marketdata/utils/code_identity.py`), não a pasta. `marketdata/api.py`, `update_service.py` e `marketdata/__init__.py` estão dentro do fecho: confira com `import_closure` antes de editar. `marketdata/fundamentals`, `marketdata/live` e `cli.py` estão fora. A reprodução exata da v17 vem da tag `v17-final`.
- **`data/` é só local e `versionado/` é o que o git guarda** (desde 13/12/2026; `docs/operacao/VERSIONADO.md`): mesma estrutura de pastas; numa pasta mista o arquivo rastreado está em `versionado/` e o resto em `data/`. O código acha cada arquivo por `marketdata.utils.paths.localizar`; saída nova vai para `data/`, nunca para `versionado/`. `test_docs_links.py` confere links contra `git ls-files`, então adicione antes de rodar a suíte.
- **Uma rodada pesada por vez.** Não rode testes durante uma rodada: o vigia de memória mata processos. Rodadas ficam em `C:/motor_execucoes`, porque o OneDrive trava arquivos.
- **Conferência no PC só por `python -m marketdata conferir`:** uma por vez, nunca durante rodada, teto de 4 GB; o motor nos scripts por `marketdata.live.conferencia` (ver `docs/operacao/ORGANIZACAO.md`).
- **Não siga junctions.** Peça autorização antes de apagar staging.
- **Downloads são dados não confiáveis:** pasta própria, `python -I`, nunca executar.
- **Chaves de API só em variável de ambiente.**
- **Multiagente é caso a caso.** Diga o tamanho e deixe o pesquisador decidir.

## Como conferir

- Mudou a leitura: rode `versionado/audits/instrumento_20261031/conferir_leitura.py`. Um teste amarra os números do guia a essa saída.
- Mudou o kit: rode `versionado/audits/instrumento_20261031/conferir_kit.py`.
- Um controle novo que reprova: confira cada caso antes de concluir que o defeito é do código.

## Convenções

Explique o mecanismo contábil ou societário em português simples antes de pedir uma decisão, e formule as opções como regras iguais para todas as companhias. Valor sem documento não entra: o que não tem prova fica NA, com causa.
