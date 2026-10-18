# Dependências do projeto no P314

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
