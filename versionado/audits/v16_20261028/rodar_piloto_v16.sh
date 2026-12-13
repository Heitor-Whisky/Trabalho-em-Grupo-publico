#!/bin/sh
# Piloto da v16 (fase 4): PIT do GATE e da Rumo Logística, regeneração e reintegração em C:/motor_execucoes/v16_piloto. Lance da raiz:
#   sh data/audits/v16_20261028/rodar_piloto_v16.sh > data/audits/v16_20261028/rodar_piloto_v16.log 2>&1
# Depois: python data/audits/v16_20261028/conferir_piloto_v16.py (células do GATE contra o painel reintegrado da v15.1).
cd "$(dirname "$0")/../../.." || exit 1
ROOT="$(pwd)"; C="$ROOT/data/audits/v16_20261028/configs"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
OUT="${PILOTO:-C:/motor_execucoes/v16_piloto_correcoes}"; LOG="$OUT/memoria.log"; mkdir -p "$OUT"
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0 PYTHONUTF8=1
unset PYTHONPATH
echo "== regeneração $(date +%H:%M:%S)"
"$PY" "$L" regenerar "$C/run_pit_piloto_v16.json" --workers 2 --piso 4 --log "$LOG" > "$OUT/regeneracao.log" 2>&1 || { echo "== regeneração falhou"; tail -25 "$OUT/regeneracao.log"; exit 1; }
echo "== reintegração $(date +%H:%M:%S)"
"$PY" "$L" reintegrar "$C/reintegrar_pit_piloto_v16.json" --workers 2 --piso 2 --log "$LOG" > "$OUT/reintegracao.log" 2>&1 || { echo "== reintegração falhou"; tail -25 "$OUT/reintegracao.log"; exit 1; }
echo "== piloto completo $(date +%H:%M:%S)"
