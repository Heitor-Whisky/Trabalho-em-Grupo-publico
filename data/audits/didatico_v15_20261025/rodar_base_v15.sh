#!/bin/sh
# Cadeia da base didática v15, na ordem, parando no primeiro erro. Lance da raiz, depois da cópia da rodada contábil v15, do
# release-panel v15 (data/exports/v15_20261024, data/audits/v15_20261024/painel/release_panel_v15.json) e da formação v15
# (data/audits/formacao_v15_20261024/resultado):
#   sh data/audits/didatico_v15_20261025/rodar_base_v15.sh
# Cada passo grava o seu log nesta pasta (ou na da estimação). Não edite marketdata/ durante a rodada.
cd "$(dirname "$0")/../../.." || exit 1
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
D="data/audits/didatico_v15_20261025"; E="data/audits/estimacao_v15_20261025"; B="data/exports/mestrado_didatico_v15_20261025"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
unset PYTHONPATH

passo() {  # passo <log> <comando...>: para a cadeia se o comando falhar
  log=$1; shift
  echo "== $log $(date +%H:%M:%S)"
  if ! "$@" > "$log" 2>&1; then echo "== falhou: $log"; tail -20 "$log"; exit 1; fi
}

for f in data/exports/v15_20261024/painel_fundamentos.parquet data/audits/v15_20261024/painel/release_panel_v15.json \
         data/audits/formacao_v15_20261024/resultado/painel_formacao.parquet data/audits/formacao_v15_20261024/resultado/retornos_formacao.parquet \
         data/audits/formacao_v15_20261024/resultado/demonstracoes_anteriores.parquet data/audits/v15_20261024/pit/reintegrado/analytical_long.parquet; do
  [ -f "$f" ] || { echo "== insumo ausente: $f"; exit 1; }
done

passo "$D/metadados_v15.log" "$PY" "$D/preparar_metadados_v15.py"
passo "$D/marcas_v15.log" "$PY" "$D/montar_marcas_v15.py"
passo "$D/equivalencia_escopo_b3.log" "$PY" "$D/equivalencia_escopo_b3.py"
passo "$D/config_v15.log" "$PY" "$D/gerar_config_v15.py"
passo "$D/prepare_estimation_v15.log" "$PY" -m marketdata prepare-estimation examples/prepare_didactic_panel_v15.json
passo "$D/historico_v15.log" "$PY" "$D/historico_v15.py"
passo "$D/trava_v15.log" "$PY" "$D/trava_v15.py"
passo "$E/v15_estimar.log" "$PY" "$E/estimar_v15.py" "$B" "$E/v15"
passo "$E/v15_mesma_amostra.log" "$PY" data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py "$B" "$E/v15_mesma_amostra"
passo "$D/gretl_v15.log" "$PY" "$D/gerar_abrir_no_gretl_v15.py"
passo "$D/montar_gerador_excel_v15.log" "$PY" "$D/montar_gerador_excel_v15.py"
passo "$D/excel_v15.log" "$PY" "$D/gerar_excel_estudo_v15.py"
echo "== cadeia completa $(date +%H:%M:%S)"
