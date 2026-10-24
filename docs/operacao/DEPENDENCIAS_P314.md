# Dependências do projeto no P314

## Atenção: nome do projeto coincide com um pacote do PyPI (24/10/2026)

O projeto é instalado em modo editável com o nome de distribuição `marketdata`. Existe no PyPI um pacote **sem relação**, `marketData`, de outro autor (github.com/bhajian/market-data), cujo nome normalizado é o mesmo.

**O que aconteceu em 24/10:** uma atualização em massa (por exemplo, `pip install -U` sobre a lista de `pip list --outdated`) instalou o `marketData` 0.2.0 no lugar do projeto.
- A instalação editável sumiu, junto com a pasta `market/` que ele traz.
- Fora da pasta do projeto, `import marketdata` falhava.
- As tarefas em segundo plano da interface morriam como "interrompidas".

**Correção:**

```powershell
& $py -m pip uninstall -y marketData
& $py -m pip install -e . --no-deps
```

**Para não repetir:** ao atualizar em massa, exclua `marketdata` da lista. A atualização não é necessária: o projeto é o próprio código desta pasta.

Registro e estado anterior: [data/maintenance/pyarrow_20261024](../../data/maintenance/pyarrow_20261024/LEIA_ME.md).

## Reparo do pyarrow (24/10/2026)

**Sintoma:** `import pyarrow` falhava com `ImportError: DLL load failed while importing lib: Não foi possível encontrar o procedimento especificado`. A interface, o Polars com Arrow, o pandas com Parquet e as exportações dependem dele.

**Causa:**
- Na atualização de 23/10, o pyarrow 26.0.0 foi instalado pelo pip por cima do pyarrow 25 do Conda, sem remover o pacote do Conda (o DuckDB foi removido; o pyarrow não).
- Em 24/10, às 08:28, um `conda update --all` reinstalou o pyarrow 25 do Conda (puxado pela atualização do `pylance` 11 → 13, que depende de pyarrow). A pasta `pyarrow/` ficou com os módulos do 25 e as DLLs do 26, e o Windows carregava as DLLs incompatíveis.

**Correção:**
- `conda remove -n P314 --force pyarrow pyarrow-core` (só esses dois; o `pylance` e o `libarrow` do Conda ficaram);
- `pip uninstall pyarrow` dos restos e `pip install --no-deps pyarrow==26.0.0`.

O pyarrow agora é só do pip, como o DuckDB. O conda-forge ainda não tem o pyarrow 26 (só o `libarrow` 26), e o projeto exige `pyarrow>=26` (o Streamlit 1.66 recusa o 25). Registro, estado anterior e conferência em [data/maintenance/pyarrow_20261024](../../data/maintenance/pyarrow_20261024/LEIA_ME.md).

**Se voltar a acontecer** (por exemplo, depois de um `conda update --all` que atualize o `pylance`):

```powershell
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
conda remove -n P314 --force -y pyarrow pyarrow-core
& $py -m pip uninstall -y pyarrow
& $py -m pip install --no-deps pyarrow==26.0.0
& $py data/maintenance/pyarrow_20261024/conferir_pyarrow.py
& $py -m pip check
```

O `abrir_interface.cmd` passou a testar `pyarrow.parquet` antes de abrir a interface e indica esta seção quando o import falha.

## Atualização de 23/10/2026

Todas as dependências do projeto passaram às últimas versões estáveis. Pela regra do ambiente, a instalação foi pelo Conda (conda-forge) quando a versão estava lá, e pelo pip quando não estava. O registro completo, com o estado anterior para reverter e as conferências, está em [data/maintenance/dependencias_20261023](../../data/maintenance/dependencias_20261023/LEIA_ME.md).

| Pacote | Antes | Agora | Origem |
|---|---|---|---|
| polars (+ polars-runtime-32) | 1.44.2 | **2.0.0** | conda-forge |
| duckdb | 1.5.5 | **2.0.0** | pip (o conda-forge só tem até 1.5.6; o pacote do Conda foi removido) |
| pandas | 3.0.6 | 3.1.0 | conda-forge |
| numpy | 2.5.3 | 2.5.4 | conda-forge |
| pyarrow | 25.0.1 | **26.0.0** | pip |
| pydantic (+ core) | 2.13.5 | 2.14.1 | pip |
| streamlit | 1.64.0 | 1.66.1 | pip |
| pillow | 12.3.0 | **13.0.0** | conda-forge |
| python-dateutil | 2.9.0 | **3.0.0** | conda-forge |
| websockets | 16.1.1 | **17.3** | pip |
| soupsieve | 2.8.3 | **3.0.4** | pip |
| demais transitivas | | última | conda-forge ou pip |

Ficaram como estavam, por já serem as últimas: plotly 7.1.0, yfinance 1.7.0, httpx 0.28.1, openpyxl 3.1.5, psutil 7.2.2, pyyaml 6.0.3, requests 2.34.2 e pytest 9.1.1.

`pyproject.toml`:
- passou a exigir as versões novas como mínimo;
- aceita as séries novas: DuckDB e Polars `<3`, PyArrow `<27`.

`requirements.lock` tem 65 pacotes (saíram `httptools` e `toml`, que nada mais exige).

**Código ajustado para o DuckDB 2.0** (compatível também com o 1.x):
- a conexão devolvida por `execute` não tem mais `pl()`, `arrow()` nem `fetchone()` em relações;
- as consultas que viram Polars ou Arrow usam `con.sql(sql, params=...)` (relação, sem cópia extra das linhas), com `marketdata/utils/duckdb_results.py`;
- os `fetchone()` de relação passaram a `con.execute(...).fetchone()`.

**Conferência dos resultados**, com as bibliotecas novas contra as atuais:
- motor contábil (piloto de 28 companhias): 118 tabelas idênticas;
- base v14.1: `base_principal` e `base_gretl` idênticas; nas tabelas auxiliares, diferenças de até 4×10⁻¹⁵ relativos;
- formação v14.1: papéis, seleção e retornos idênticos; betas e retornos ajustados com diferença de até 2×10⁻¹⁴ (arredondamento do mínimo quadrado);
- estimação v14.1: coeficientes, t e R² fora da amostra iguais até 10⁻¹⁰ relativos, com os mesmos nulos.

Suíte completa no P314: 1.032 aprovados, 4 pulados, 14 avisos (eram 54).

## Atualização de 27/09/2026

Atualização: 27/09/2026. Interpretador: `C:\Users\hcarr\anaconda3\envs\P314\python.exe` (Python 3.14.7).

## Resultado

As 13 dependências diretas de execução, testes e Yahoo estão nas últimas versões estáveis consultadas no PyPI nesta data. O projeto passou a aceitar Plotly 7, com mínimo 7.1.0. As demais faixas mínimas foram alinhadas ao ambiente testado. `requirements.lock` registra 66 pacotes, incluindo dependências transitivas e o extra Yahoo.

Nesta execução foram atualizados Plotly 6.9.0 → 7.1.0, beautifulsoup4 4.14.3 → 4.15.0 e curl_cffi 0.15.0 → 0.16.3. As demais versões diretas já estavam atualizadas no P314. yfinance permanece em 1.7.0, versão exigida pelo adaptador e última estável consultada.

Fontes: [Plotly no PyPI](https://pypi.org/project/plotly/), [yfinance no PyPI](https://pypi.org/project/yfinance/). Todas as versões diretas também foram consultadas pela API JSON do PyPI, e o conjunto completo foi resolvido pelo pip.

## Validação

- Suíte completa: **709 aprovados**, 29 avisos, 49,97 segundos.
- Teste de falhas de rede do Yahoo: aprovado.
- Gráficos de candles, volume, média móvel e barras: aprovados via Streamlit AppTest com Plotly 7.1.0. Esta verificação executa os componentes e sua serialização; não substitui inspeção visual no navegador.
- CLI: `python -m marketdata --help` executado com sucesso.
- As 66 versões do lock foram comparadas com as distribuições instaladas no P314.
- Corrigida a leitura UTF-8 do JSON no teste de preservação de resultados, que falhava no Windows quando o caminho incluía acentos.
- Os dois gráficos reutilizáveis usam `width="stretch"`, substituindo o parâmetro obsoleto `use_container_width`.

As evidências locais ficavam em `.test_runs/`: `p314_before_upgrade.txt`, `p314_upgrade_installed.json`, `p314_lock_resolution.json`, `p314_final_tests.log` e `p314_final_tests.xml`, ignorados pelo Git. Saíram na limpeza de 01/10/2026 (listados em `data/maintenance/limpeza_20261001/removidos.parquet`); os resultados ficam descritos neste documento.

## Conflitos do ambiente resolvidos

Após a atualização do projeto, também foram corrigidos os três conflitos preexistentes do P314:

- Instalado `zstandard 0.25.0`, exigido por `conda-libmamba-solver`.
- Instalado `tomli-w 1.2.0`, exigido por `menuinst`.
- Atualizado `httpx2 2.10.0 → 2.13.1`, compatível com `httpcore2 2.13.1` já instalado.

Verificação final: `python -m pip check` retornou **No broken requirements found**. Também passaram a criação de um cliente HTTP sem acesso à rede, a compressão/descompressão com zstandard e a escrita/leitura de TOML. As 66 versões do lock do projeto foram conferidas e permanecem iguais às da suíte de 709 testes aprovada anteriormente; essa suíte não foi repetida após a correção dos pacotes externos.

O plano e o recibo da instalação (`.test_runs/p314_conflicts_plan.json` e `.test_runs/p314_conflicts_installed.json`) também saíram na limpeza de 01/10/2026; os resultados estão acima.

## Uso

Siga os comandos de instalação e atualização no [README](../../README.md#instalação-e-execução). A configuração local do VS Code indica o P314 como interpretador padrão; uma seleção explícita anterior no editor pode exigir **Python: Select Interpreter**. O inicializador já estava configurado para o P314 e foi preservado.

## MKL

Neste ambiente, o numpy com MKL aborta no `lstsq` (Windows fatal 0xc06d007f, código de saída 127) quando o MKL usa várias threads. Defina `MKL_THREADING_LAYER=sequential` antes da suíte de testes, das estimações (`estimar*.py`, `comparar_mesma_amostra*.py`) e das rodadas; o CI (`.github/workflows/testes.yml`) e as tarefas da interface (`marketdata.services.job_runner`) já a definem.
