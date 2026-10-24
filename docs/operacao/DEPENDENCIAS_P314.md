# Dependências do projeto no P314

O ambiente de referência é o Anaconda **P314** (`C:/Users/hcarr/anaconda3/envs/P314/python.exe`, Python 3.14.9), no Windows.
- As dependências do projeto (execução, testes, Yahoo e coletores) e as transitivas delas estão fixadas em [requirements.lock](../../requirements.lock), gerado por [scripts/gerar_lock.py](../../scripts/gerar_lock.py).
- Os outros pacotes do P314, que o projeto não usa, ficam fora do lock.
- O retrato de um P314 em bom estado (conferido depois do reparo do pyarrow) está em [ambiente_P314/conda_list.txt](ambiente_P314/conda_list.txt) e [ambiente_P314/pip_freeze.txt](ambiente_P314/pip_freeze.txt). Serve de referência para comparar o ambiente depois de uma atualização.

## Versões atuais

| Pacote | Versão | Origem |
|---|---|---|
| polars (+ polars-runtime-32) | 2.0.0 | conda-forge |
| duckdb | 2.0.0 | pip (o conda-forge não tem a série 2; o pacote do Conda foi removido) |
| pandas | 3.1.0 | conda-forge |
| numpy | 2.5.4 | conda-forge |
| pyarrow | 26.0.0 | pip (o conda-forge não tem o pacote Python 26, só o `libarrow` 26) |
| pydantic | 2.14.1 | conda-forge |
| streamlit | 1.66.1 | pip |
| plotly | 7.1.0 | pip |
| pillow | 13.0.0 | conda-forge |
| python-dateutil | 3.0.0 | conda-forge |
| websockets | 17.3 | pip |
| soupsieve | 3.0.4 | pip |
| yfinance | 1.7.0 | pip (versão exata exigida pelo adaptador Yahoo) |
| httpx 0.28.1, openpyxl 3.1.5, psutil 7.2.2, pyyaml 6.0.3, requests 2.34.2, pytest 9.1.1 | | |

`pyproject.toml` exige as versões atuais das dependências diretas como mínimo e aceita as séries atuais: DuckDB e Polars `<3`, PyArrow `<27`. O Streamlit 1.66 recusa o pyarrow 25.

O código funciona com o DuckDB 1.5 e com o 2.0: as consultas que viram Polars ou Arrow usam `con.sql(sql, params=...)` com [marketdata/utils/duckdb_results.py](../../marketdata/utils/duckdb_results.py), e os `fetchone()` usam `con.execute(...).fetchone()`.

## Nome do projeto e o pacote homônimo do PyPI

Existe no PyPI um pacote **sem relação** com o projeto, `marketData`, de outro autor (github.com/bhajian/market-data). Ele traz uma pasta `market/` (cliente HTTP de uma API de cotações). O nome normalizado dele, `marketdata`, era o nome de distribuição do projeto.

Uma atualização em massa (por exemplo, `pip install -U` sobre a lista de `pip list --outdated`) já trocou duas vezes a instalação editável do projeto por esse pacote:
- fora da pasta do projeto, `import marketdata` falhava;
- as tarefas em segundo plano da interface morriam como "interrompidas".

Por isso, a distribuição do projeto agora se chama `marketdata-mestrado` (`pyproject.toml`). O pacote importado e o comando continuam `marketdata`.

**Para não repetir:** numa atualização em massa, exclua `marketdata`, `marketData` e `marketdata-mestrado` da lista. O projeto é o próprio código desta pasta e não se atualiza pelo PyPI.

**Se o `marketData` aparecer em `pip list`:**

```powershell
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
& $py -m pip uninstall -y marketData
& $py -m pip install -e . --no-deps
```

## Reparo do pyarrow

**Sintoma:** `import pyarrow` falha com `ImportError: DLL load failed while importing lib: Não foi possível encontrar o procedimento especificado`. A interface, o Polars com Arrow, o pandas com Parquet e as exportações dependem dele. O `abrir_interface.cmd` testa `pyarrow.parquet` antes de abrir a interface e indica esta seção quando o import falha.

**Causa:** o pyarrow do pip foi instalado por cima do pyarrow do Conda sem remover o pacote do Conda. Depois, um `conda update --all` que atualizou o `pylance` (que depende de pyarrow) regravou o pyarrow do Conda. A pasta `site-packages/pyarrow` ficou com os módulos de uma versão e as DLLs da outra, e o Windows carrega primeiro as DLLs da própria pasta.

**Regra:** antes de o pip substituir um pacote que veio do Conda, remova o do Conda com `conda remove --force` (só esse pacote). O pyarrow e o DuckDB são só do pip.

**Reparo:**

```powershell
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
conda remove -n P314 --force -y pyarrow pyarrow-core
& $py -m pip uninstall -y pyarrow
& $py -m pip install --no-deps --no-cache-dir pyarrow==26.0.0
& $py scripts/conferir_pyarrow.py
& $py -m pip check
```

O `conda remove` tira só esses dois pacotes; o `pylance`, o `libarrow` e o restante do Conda ficam. [scripts/conferir_pyarrow.py](../../scripts/conferir_pyarrow.py) confere que o pyarrow lê e grava Parquet e calcula, e que Polars, pandas, DuckDB e Streamlit funcionam com ele. Depois, rode a suíte de testes.

Para saber se um `conda update --all` vai reinstalar o pyarrow do Conda, rode antes `conda update -n P314 --all --dry-run` e procure `pyarrow` na transação.

**Pastas `dist-info` órfãs.** Trocas de versão pelo Conda ou pelo pip podem deixar em `site-packages` uma pasta `<pacote>-<versão>.dist-info` antiga só com o arquivo de licença, ao lado da pasta da versão nova. Ela quebra a leitura dos metadados (`importlib.metadata`) e gera `DeprecationWarning` nos testes da interface. Apague a pasta antiga quando a versão nova tem a própria pasta.

## Riscos abertos no ambiente

Fora do projeto, o P314 tem hoje:
- o `PySide6` 6.12 do pip por cima do 6.11.2 do Conda, a mesma sobreposição que quebrou o pyarrow;
- dois conflitos que `pip check` acusa: `py-rattler` 0.28 contra o `conda-rattler-solver` (exige menos que 0.28) e `lance-namespace` 0.13 contra o `pylance` (exige menos que 0.12).

O retrato em `ambiente_P314/` tem as versões do Conda desses pacotes (PySide6 6.11.2, py-rattler 0.27.1, lance-namespace 0.11.1). Nenhum deles é dependência do projeto, mas um `conda update --all` pode esbarrar neles. Corrigir exige a mesma regra do pyarrow: decidir a origem de cada pacote e remover a outra.

## Atualizar as dependências

1. Salve o estado atual: `conda list -n P314 --explicit`, `conda list -n P314` e `pip freeze`.
2. Teste as versões novas fora do P314. Clonar o P314 pelo Conda falha (ClobberError), porque o P314 contém o próprio conda e o mamba. Use um venv fora do OneDrive, com o Python do P314 e as versões novas pelo pip.
3. Rode a suíte no venv e ajuste o código mantendo a compatibilidade com as versões atuais.
4. Compare os resultados com as bibliotecas atuais contra as novas: o piloto do motor contábil, a formação, a base e a estimação da entrega vigente. As diferenças aceitáveis são as de arredondamento de ponto flutuante, dentro da tolerância de 10⁻¹² das travas.
5. Aplique no P314 pelo Conda (conda-forge) quando a versão estiver lá, e pelo pip quando não estiver, seguindo a regra do `conda remove --force` acima.
6. Atualize as faixas de `pyproject.toml`, reinstale o projeto (`pip install -e . --no-deps`) e regenere o lock com `python scripts/gerar_lock.py`.
7. Rode `pip check` e a suíte completa no P314, confira o ambiente contra o lock e apague o venv e as saídas temporárias.

Os comandos de instalação e atualização dentro das faixas declaradas estão no [README](../../README.md#instalação-e-execução).

## Voltar ao estado anterior

O lock e as faixas anteriores à série atual (Polars 1.x, DuckDB 1.5, pyarrow 25) estão no commit `af755db`:

```powershell
git checkout af755db -- requirements.lock
& "$env:USERPROFILE\anaconda3\envs\P314\python.exe" -m pip install -r requirements.lock
```

O `pip install` só serve para os pacotes que vêm do pip. Os que hoje vêm do conda-forge (polars, pandas, numpy, pydantic, pillow, python-dateutil e outros; ver a coluna Origem) voltam pelo Conda, com a versão do lock; não os instale pelo pip por cima do Conda. Reverta as faixas de `pyproject.toml` à mão, mantendo o nome `marketdata-mestrado` (o arquivo daquele commit ainda tem o nome antigo).

## Uso

A configuração local do VS Code indica o P314 como interpretador padrão; uma seleção explícita anterior no editor pode exigir **Python: Select Interpreter**. O `abrir_interface.cmd` usa o P314 quando não há `MARKETDATA_PYTHON` nem `.venv` local.

## MKL

Neste ambiente, o numpy com MKL aborta no `lstsq` (Windows fatal 0xc06d007f, código de saída 127) quando o MKL usa várias threads. Defina `MKL_THREADING_LAYER=sequential` antes da suíte de testes, das estimações (`estimar*.py`, `comparar_mesma_amostra*.py`) e das rodadas; o CI (`.github/workflows/testes.yml`) e as tarefas da interface (`marketdata.services.job_runner`) já a definem.
