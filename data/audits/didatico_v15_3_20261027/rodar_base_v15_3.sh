#!/bin/sh
# Cadeia da base v15.3, na ordem, parando no primeiro erro. Lance da raiz (o painel contábil e os retornos são os da v15.1, já prontos):
#   sh data/audits/didatico_v15_3_20261027/rodar_base_v15_3.sh            (tudo)
#   sh data/audits/didatico_v15_3_20261027/rodar_base_v15_3.sh ate_estimacao
#   sh data/audits/didatico_v15_3_20261027/rodar_base_v15_3.sh depois_da_estimacao
#   sh data/audits/didatico_v15_3_20261027/rodar_base_v15_3.sh desde_a_estimacao   (a entrega já preparada e travada: da estimação ao selo)
# A capitalização v15.3 já vem no repositório: o corrigir.py é idempotente (confere que recalcula o mesmo conteúdo e não grava nada).
# O selo da entrega (selar_entrega_v15_3.py) é o último passo; depois de escrever o LEIA_ME da entrega, rode o selo de novo.
cd "$(dirname "$0")/../../.." || exit 1
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
C="data/research/ff3_capitalizacao_v15_3_20261027"; F="data/audits/formacao_v15_3_20261027"
D="data/audits/didatico_v15_3_20261027"; E="data/audits/estimacao_v15_3_20261027"; B="data/exports/mestrado_didatico_v15_3_20261027"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
unset PYTHONPATH
passo() {  # passo <log> <comando...>: para a cadeia se o comando falhar
  log=$1; shift
  echo "== $log $(date +%H:%M:%S)"
  if ! "$@" > "$log" 2>&1; then echo "== falhou: $log"; tail -20 "$log"; exit 1; fi
}
if [ "$1" != "depois_da_estimacao" ] && [ "$1" != "desde_a_estimacao" ]; then
  [ -e "$B" ] && { echo "== a entrega $B já existe (a preparação não reescreve): afaste-a antes"; exit 1; }
  passo "$C/corrigir.log" "$PY" "$C/corrigir.py"
  passo "$F/formacao_v15_3.log" "$PY" "$F/formacao_v15_3.py"
  passo "$D/marcas_v15_3.log" "$PY" "$D/montar_marcas_v15_3.py"
  passo "$D/config_v15_3.log" "$PY" "$D/gerar_config_v15_3.py"
  passo "$D/prepare_estimation_v15_3.log" "$PY" -m marketdata prepare-estimation examples/prepare_didactic_panel_v15_3.json
  passo "$D/trava_v15_3.log" "$PY" "$D/trava_v15_3.py"
  passo "$D/gretl_v15_3.log.txt" "$PY" "$D/gerar_abrir_no_gretl_v15_3.py"
fi
if [ "$1" != "depois_da_estimacao" ]; then
  passo "$E/v15_3_estimar.log" "$PY" "$E/estimar_v15_3.py" "$B" "$E/v15_3"
  passo "$E/v15_3_mesma_amostra.log" "$PY" data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py "$B" "$E/v15_3_mesma_amostra"
  [ "$1" = "ate_estimacao" ] && { echo "== até a estimação $(date +%H:%M:%S)"; exit 0; }
fi
passo "$D/comparar_resultados_v15_3_v15_2.log" "$PY" "$D/comparar_resultados_v15_3_v15_2.py"
passo "$D/montar_gerador_excel_v15_3.log" "$PY" "$D/montar_gerador_excel_v15_3.py"
passo "$D/excel_v15_3.log" "$PY" "$D/gerar_excel_estudo_v15_3.py"
passo "$D/selo_v15_3.log" "$PY" "$D/selar_entrega_v15_3.py"
echo "== cadeia completa $(date +%H:%M:%S)"
