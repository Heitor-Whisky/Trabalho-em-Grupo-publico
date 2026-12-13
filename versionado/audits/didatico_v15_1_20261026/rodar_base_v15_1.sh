#!/bin/sh
# Cadeia da base didática v15.1, na ordem, parando no primeiro erro. Lance da raiz, depois do release-panel v15.1 e da formação v15.1:
#   sh data/audits/didatico_v15_1_20261026/rodar_base_v15_1.sh
# O selo da entrega (selar_entrega_v15_1.py) é o último passo: nada escreve na entrega depois dele. Não edite marketdata/ durante a cadeia.
cd "$(dirname "$0")/../../.." || exit 1
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
D="data/audits/didatico_v15_1_20261026"; E="data/audits/estimacao_v15_1_20261026"; B="data/exports/mestrado_didatico_v15_1_20261026"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
unset PYTHONPATH

passo() {  # passo <log> <comando...>: para a cadeia se o comando falhar
  log=$1; shift
  echo "== $log $(date +%H:%M:%S)"
  if ! "$@" > "$log" 2>&1; then echo "== falhou: $log"; tail -20 "$log"; exit 1; fi
}

for f in data/exports/v15_1_20261026/painel_fundamentos.parquet data/audits/v15_1_20261026/painel/release_panel_v15_1.json \
         data/audits/formacao_v15_1_20261026/resultado/painel_formacao.parquet data/audits/v15_1_20261026/pit/reintegrado/analytical_long.parquet \
         data/audits/formacao_v15_1_20261026/variantes/limiar_3pp/resultado/painel_formacao.parquet; do
  [ -f "$f" ] || { echo "== insumo ausente: $f"; exit 1; }
done
[ -e "$B" ] && { echo "== a entrega $B já existe (a preparação não reescreve): afaste-a antes"; exit 1; }

passo "$D/metadados_v15_1.log" "$PY" "$D/preparar_metadados_v15_1.py"
passo "$D/marcas_v15_1.log" "$PY" "$D/montar_marcas_v15_1.py"
passo "$D/equivalencia_escopo_b3_v15_1.log" "$PY" "$D/equivalencia_escopo_b3_v15_1.py"
passo "$D/config_v15_1.log" "$PY" "$D/gerar_config_v15_1.py"
passo "$D/prepare_estimation_v15_1.log" "$PY" -m marketdata prepare-estimation examples/prepare_didactic_panel_v15_1.json
passo "$D/rastreabilidade_v15_1.log" "$PY" "$D/rastreabilidade_documental_v15_1.py"
passo "$D/trava_v15_1.log" "$PY" "$D/trava_v15_1.py"
passo "$D/cobertura_v15_1.log" "$PY" "$D/cobertura_v15_1.py"
passo "$D/recontagem_v15_1.log" "$PY" "$D/recontar_lacunas_v15_1.py"
passo "$E/v15_1_estimar.log" "$PY" "$E/estimar_v15_1.py" "$B" "$E/v15_1"
passo "$E/v15_1_mesma_amostra.log" "$PY" data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py "$B" "$E/v15_1_mesma_amostra"
passo "$D/gretl_v15_1.log.txt" "$PY" "$D/gerar_abrir_no_gretl_v15_1.py"
passo "$D/montar_gerador_excel_v15_1.log" "$PY" "$D/montar_gerador_excel_v15_1.py"
passo "$D/excel_v15_1.log" "$PY" "$D/gerar_excel_estudo_v15_1.py"
passo "$D/selo_v15_1.log" "$PY" "$D/selar_entrega_v15_1.py"
echo "== cadeia completa $(date +%H:%M:%S)"
