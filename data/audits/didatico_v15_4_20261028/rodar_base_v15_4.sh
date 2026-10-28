#!/bin/sh
# Cadeia da base v15.4, na ordem, parando no primeiro erro. Lance da raiz (painel, formação, capitalização, marcas e estimação: os da v15.3,
# já prontos; a v15.4 muda só o texto do dicionário e de um cenário, e a trava confere a igualdade dos dados):
#   sh data/audits/didatico_v15_4_20261028/rodar_base_v15_4.sh
# O selo da entrega (selar_entrega_v15_4.py) é o último passo; depois de escrever o LEIA_ME da entrega, rode o selo de novo.
cd "$(dirname "$0")/../../.." || exit 1
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
D="data/audits/didatico_v15_4_20261028"; B="data/exports/mestrado_didatico_v15_4_20261028"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
unset PYTHONPATH
passo() {  # passo <log> <comando...>: para a cadeia se o comando falhar
  log=$1; shift
  echo "== $log $(date +%H:%M:%S)"
  if ! "$@" > "$log" 2>&1; then echo "== falhou: $log"; tail -20 "$log"; exit 1; fi
}
[ -e "$B" ] && { echo "== a entrega $B já existe (a preparação não reescreve): afaste-a antes"; exit 1; }
passo "$D/versoes_documento_observacao_v15_4.log" "$PY" "$D/versoes_documento_observacao_v15_4.py"
passo "$D/config_v15_4.log" "$PY" "$D/gerar_config_v15_4.py"
passo "$D/prepare_estimation_v15_4.log" "$PY" -m marketdata prepare-estimation examples/prepare_didactic_panel_v15_4.json
passo "$D/trava_v15_4.log" "$PY" "$D/trava_v15_4.py"
passo "$D/gretl_v15_4.log.txt" "$PY" "$D/gerar_abrir_no_gretl_v15_4.py"
passo "$D/montar_gerador_excel_v15_4.log" "$PY" "$D/montar_gerador_excel_v15_4.py"
passo "$D/excel_v15_4.log" "$PY" "$D/gerar_excel_estudo_v15_4.py"
passo "$D/conferir_planilha_v15_4.log" "$PY" "$D/conferir_planilha_v15_4.py"
passo "$D/selo_v15_4.log" "$PY" "$D/selar_entrega_v15_4.py"
echo "== cadeia completa $(date +%H:%M:%S)"
