#!/bin/sh
# Medição das 9 entradas: PIT das 6 companhias com a política hipotética, em C:/motor_execucoes/medir_9. Lance da raiz do projeto.
H="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(pwd)"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
OUT="C:/motor_execucoes/medir_9"; LOG="$OUT/memoria.log"; mkdir -p "$OUT"
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0 PYTHONUTF8=1
unset PYTHONPATH
echo "== regeneração $(date +%H:%M:%S)"
"$PY" "$L" regenerar "$H/run_pit.json" --workers 2 --piso 4 --log "$LOG" > "$OUT/regeneracao.log" 2>&1 || { echo "== regeneração falhou"; tail -25 "$OUT/regeneracao.log"; exit 1; }
echo "== reintegração $(date +%H:%M:%S)"
"$PY" "$L" reintegrar "$H/reintegrar_pit.json" --workers 2 --piso 2 --log "$LOG" > "$OUT/reintegracao.log" 2>&1 || { echo "== reintegração falhou"; tail -25 "$OUT/reintegracao.log"; exit 1; }
echo "== completo $(date +%H:%M:%S)"
