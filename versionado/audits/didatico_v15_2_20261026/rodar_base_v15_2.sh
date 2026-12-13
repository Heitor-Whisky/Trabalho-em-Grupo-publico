#!/bin/sh
# Cadeia da base v15.2, na ordem, parando no primeiro erro. Lance da raiz (o painel e a formação são os da v15.1, já prontos):
#   sh data/audits/didatico_v15_2_20261026/rodar_base_v15_2.sh            (tudo)
#   sh data/audits/didatico_v15_2_20261026/rodar_base_v15_2.sh ate_estimacao
#   sh data/audits/didatico_v15_2_20261026/rodar_base_v15_2.sh depois_da_estimacao
# O selo da entrega (selar_entrega_v15_2.py) é o último passo; depois de escrever o LEIA_ME da entrega, rode o selo de novo.
cd "$(dirname "$0")/../../.." || exit 1
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
D="data/audits/didatico_v15_2_20261026"; E="data/audits/estimacao_v15_2_20261026"; B="data/exports/mestrado_didatico_v15_2_20261026"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
unset PYTHONPATH
passo() {  # passo <log> <comando...>: para a cadeia se o comando falhar
  log=$1; shift
  echo "== $log $(date +%H:%M:%S)"
  if ! "$@" > "$log" 2>&1; then echo "== falhou: $log"; tail -20 "$log"; exit 1; fi
}
if [ "$1" != "depois_da_estimacao" ]; then
  [ -e "$B" ] && { echo "== a entrega $B já existe (a preparação não reescreve): afaste-a antes"; exit 1; }
  passo "$D/revisoes_conhecidas_v15_2.log" "$PY" "$D/revisoes_conhecidas_v15_2.py"
  passo "$D/marcas_v15_2.log" "$PY" "$D/montar_marcas_v15_2.py"
  passo "$D/config_v15_2.log" "$PY" "$D/gerar_config_v15_2.py"
  passo "$D/prepare_estimation_v15_2.log" "$PY" -m marketdata prepare-estimation examples/prepare_didactic_panel_v15_2.json
  passo "$D/trava_v15_2.log" "$PY" "$D/trava_v15_2.py"
  passo "$D/gretl_v15_2.log.txt" "$PY" "$D/gerar_abrir_no_gretl_v15_2.py"
  passo "$E/v15_2_estimar.log" "$PY" "$E/estimar_v15_2.py" "$B" "$E/v15_2"
  passo "$E/v15_2_mesma_amostra.log" "$PY" data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py "$B" "$E/v15_2_mesma_amostra"
  [ "$1" = "ate_estimacao" ] && { echo "== até a estimação $(date +%H:%M:%S)"; exit 0; }
fi
passo "$D/comparar_resultados_v15_2_v15_1.log" "$PY" "$D/comparar_resultados_v15_2_v15_1.py"
passo "$D/periodo_e_cobertura_v15_2.log" "$PY" "$D/periodo_e_cobertura_v15_2.py"
passo "$D/montar_gerador_excel_v15_2.log" "$PY" "$D/montar_gerador_excel_v15_2.py"
passo "$D/excel_v15_2.log" "$PY" "$D/gerar_excel_estudo_v15_2.py"
passo "$D/selo_v15_2.log" "$PY" "$D/selar_entrega_v15_2.py"
echo "== cadeia completa $(date +%H:%M:%S)"
