# Reparo do pyarrow no P314 (24/10/2026)

**Pedido do pesquisador:** "estou tendo um problema com pyarrow, preciso que investigue o problema e resolva". O pesquisador autorizou a troca pela versão do pip.

## Sintoma

```text
import pyarrow
ImportError: DLL load failed while importing lib: Não foi possível encontrar o procedimento especificado.
```

Também `pip check` acusava `pyarrow 25.0.0`, contra `pyarrow>=26` do projeto e `!=25.0.0` do Streamlit 1.66.

## Causa

1. **Atualização de 23/10** ([dependencias_20261023](../dependencias_20261023/LEIA_ME.md)): o pyarrow 26.0.0 foi instalado pelo pip por cima do pyarrow 25 do Conda, sem remover o pacote do Conda. O DuckDB, na mesma atualização, teve o pacote do Conda removido; o pyarrow não. Esse foi o erro que deixou o ambiente vulnerável.
2. **24/10, 08:28:** um `conda update --all` no P314 ([transação](conda_update_all_20261024_0828.txt), 158 pacotes). Ele também atualizou o Python de 3.14.7 para 3.14.9. O `pylance` passou de 11 para 13 e, como depende de pyarrow, o Conda regravou o pyarrow 25 (agora `pyarrow-core ... _cuda`).
3. O resultado foi uma pasta `site-packages/pyarrow` misturada:
   - `lib.cp314-win_amd64.pyd` e os demais módulos vinham do Conda 25;
   - `arrow.dll`, `parquet.dll`, `arrow_compute.dll` e as demais DLLs vinham do wheel 26.

   O Windows carrega primeiro as DLLs da própria pasta, e o `lib` do 25 não achava nelas as funções que esperava.

O conda-forge ainda não tem o pacote Python pyarrow 26, só o `libarrow` 26. Por isso o 26 vem do pip.

## Correção

1. Estado anterior salvo:
   - [P314_antes_conda_explicit.txt](P314_antes_conda_explicit.txt);
   - [P314_antes_conda_list.txt](P314_antes_conda_list.txt);
   - [P314_antes_pip_freeze.txt](P314_antes_pip_freeze.txt).
2. `conda remove -n P314 --force -y pyarrow pyarrow-core`: só esses dois pacotes. O `pylance`, o `libarrow` e o restante do Conda ficaram.
3. `pip uninstall -y pyarrow`, para tirar os restos do wheel 26.
4. `pip install --no-deps --no-cache-dir pyarrow==26.0.0`, para uma instalação limpa.
5. Removidas duas pastas `dist-info` órfãs, só com a licença, deixadas pelo `conda update` ao trocar de versão: `executing-2.2.1` e `fqdn-1.5.1`. As versões novas (2.3.0 e 1.6.0) têm as próprias pastas. As órfãs geravam 126 avisos `DeprecationWarning` de `importlib.metadata` nos testes da interface (o mesmo caso de 23/10).
6. O [abrir_interface.cmd](../../../abrir_interface.cmd) passou a testar `pyarrow.parquet` antes de abrir e indica o reparo quando o import falha.

## Conferência

- [conferir_pyarrow.py](conferir_pyarrow.py) ([saída](conferencia_pyarrow.txt)): pyarrow 26.0.0 lê e grava Parquet e calcula; Polars 2.0, pandas 3.1, DuckDB 2.0 e Streamlit 1.66 funcionam com ele; o `lance` 13 (pacote do ambiente, não do projeto) também importa.
- `pip check`: *No broken requirements found*.
- As 233 distribuições têm metadados válidos.
- As dependências do projeto estão iguais ao [requirements.lock](../../../requirements.lock).
- Suíte completa: **1.044 aprovados, 4 pulados, 14 avisos** ([testes_P314.txt](testes_P314.txt)), no Python 3.14.9.
- A interface abre (`python -m marketdata gui`) e a página Explorar base e painel lê a base em Parquet.
- `conda update -n P314 --all --dry-run`: *All requested packages already installed*. Hoje o Conda não reinstala o pyarrow.

Estado depois: [P314_depois_conda_list.txt](P314_depois_conda_list.txt) e [P314_depois_pip_freeze.txt](P314_depois_pip_freeze.txt).

## Se voltar a acontecer

Um `conda update --all` que traga um `pylance` novo pode reinstalar o pyarrow do Conda. O reparo está em [docs/operacao/DEPENDENCIAS_P314.md › Reparo do pyarrow](../../../docs/operacao/DEPENDENCIAS_P314.md).

## Fora do escopo (não mexido)

Outras 16 bibliotecas do Jupyter, fora do projeto, têm uma pasta `dist-info` antiga do pip ao lado da versão nova do Conda: ipython, ipykernel, jupyterlab, notebook, jupyter-server e outras. Diferente do pyarrow:

- os arquivos instalados são todos da versão do Conda;
- `pip check` não acusa conflito.

Ficaram como estavam.

## Ocorrência posterior: pacote homônimo do PyPI (24/10/2026, 08:57)

Depois do reparo, uma atualização em massa instalou o `marketData` 0.2.0 do PyPI. É um pacote sem relação com o projeto, de outro autor, mas o nome normalizado é igual ao do projeto (`marketdata`), e ele substituiu a instalação editável.
- Sintoma: os 3 testes do `job_runner` falhavam com a tarefa "interrompida", porque o supervisor não importava `marketdata` fora da pasta do projeto.
- Correção:
  - `pip uninstall -y marketData`, que também removeu a pasta `market/` trazida por ele (um cliente HTTP de uma API de cotações; li o código e não vi efeitos ao importar);
  - `pip install -e . --no-deps`.
- Estado antes da correção: [P314_antes_reinstalacao_projeto_pip_freeze.txt](P314_antes_reinstalacao_projeto_pip_freeze.txt).
- Depois: suíte completa com 1.049 aprovados.

Não mexi em nada fora do projeto. Fica registrado:
- o `PySide6` 6.12 do pip está por cima do 6.11.2 do conda, a mesma sobreposição que quebrou o pyarrow;
- `pip check` acusa `py-rattler` 0.28 contra `conda-rattler-solver` (exige menos que 0.28) e `lance-namespace` 0.13 contra `pylance` (exige menos que 0.12).
