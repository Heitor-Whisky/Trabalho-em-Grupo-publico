#!/bin/sh
# Piloto da v16.2: PIT das 4 companhias das entradas estendidas e da nova, regeneração e reintegração em C:/motor_execucoes/v16_2_piloto. Lance da raiz:
#   sh data/audits/v16_2_20261030/rodar_piloto_v16_2.sh > data/audits/v16_2_20261030/rodar_piloto_v16_2.log 2>&1
# Depois: python data/audits/v16_2_20261030/piloto_v16_2.py conferir (células contra o PIT reintegrado da v16.1).
cd "$(dirname "$0")/../../.." || exit 1
ROOT="$(pwd)"; C="$ROOT/data/audits/v16_2_20261030/configs"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
OUT="${PILOTO:-C:/motor_execucoes/v16_2_piloto}"; LOG="$OUT/memoria.log"; mkdir -p "$OUT"
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0 PYTHONUTF8=1
unset PYTHONPATH
echo "== regeneração $(date +%H:%M:%S)"
"$PY" "$L" regenerar "$C/run_pit_piloto_v16_2.json" --workers 2 --piso 4 --log "$LOG" > "$OUT/regeneracao.log" 2>&1 || { echo "== regeneração falhou"; tail -25 "$OUT/regeneracao.log"; exit 1; }
echo "== reintegração $(date +%H:%M:%S)"
"$PY" "$L" reintegrar "$C/reintegrar_pit_piloto_v16_2.json" --workers 2 --piso 2 --log "$LOG" > "$OUT/reintegracao.log" 2>&1 || { echo "== reintegração falhou"; tail -25 "$OUT/reintegracao.log"; exit 1; }
echo "== piloto completo $(date +%H:%M:%S)"
