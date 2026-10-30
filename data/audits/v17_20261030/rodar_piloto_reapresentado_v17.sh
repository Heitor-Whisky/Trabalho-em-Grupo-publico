#!/bin/sh
# Piloto do reapresentado da v17 (Petz, Locamerica e Armac; risco 2 da curadoria), em C:/motor_execucoes/v17_piloto/restated. Lance da raiz:
#   sh data/audits/v17_20261030/rodar_piloto_reapresentado_v17.sh > data/audits/v17_20261030/rodar_piloto_reapresentado_v17.log 2>&1
cd "$(dirname "$0")/../../.." || exit 1
ROOT="$(pwd)"; C="$ROOT/data/audits/v17_20261030/configs"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
OUT="C:/motor_execucoes/v17_piloto"; LOG="$OUT/memoria.log"
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0 PYTHONUTF8=1
unset PYTHONPATH
echo "== regeneração $(date +%H:%M:%S)"
"$PY" "$L" regenerar "$C/run_restated_piloto_v17.json" --workers 2 --piso 4 --log "$LOG" > "$OUT/restated_regeneracao.log" 2>&1 || { echo "== regeneração falhou"; tail -25 "$OUT/restated_regeneracao.log"; exit 1; }
echo "== reintegração $(date +%H:%M:%S)"
"$PY" "$L" reintegrar "$C/reintegrar_restated_piloto_v17.json" --workers 2 --piso 2 --log "$LOG" > "$OUT/restated_reintegracao.log" 2>&1 || { echo "== reintegração falhou"; tail -25 "$OUT/restated_reintegracao.log"; exit 1; }
echo "== piloto completo $(date +%H:%M:%S)"
