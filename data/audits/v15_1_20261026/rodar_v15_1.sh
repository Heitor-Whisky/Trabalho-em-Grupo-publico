#!/bin/sh
# Rodada contábil da v15.1: PIT e ICPC 09 das 428 companhias com as configurações de preparar_v15_1.py (configs/run_{pit,icpc09}_v15_1.json);
# o reapresentado é o da v15 (as versões do RAD não entram nele). Mesmo lançador e etapas da v15 (data/audits/v15_20261024/rodar_v15.sh).
# Lance da raiz: sh data/audits/v15_1_20261026/rodar_v15_1.sh > data/audits/v15_1_20261026/rodar_v15_1.log 2>&1
# Não edite marketdata/ durante a rodada nem este arquivo. Saídas em C:/motor_execucoes/v15_1_20261026.
cd "$(dirname "$0")/../../.." || exit 1
ROOT="$(pwd)"; C="$ROOT/data/audits/v15_1_20261026/configs"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
OUT="C:/motor_execucoes/v15_1_20261026"; LOG="$OUT/memoria.log"; mkdir -p "$OUT"
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0 PYTHONUTF8=1
W=${REGEN_WORKERS:-2}; echo "== processos na regeneração: $W"
unset PYTHONPATH

etapa() {  # etapa <rótulo> <comando...>: repete até concluir; para se a falha não for do vigia de memória
  label=$1; shift
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
    echo "== $label tentativa $i $(date +%H:%M:%S)"
    "$@" > "$OUT/$label.t$i.log" 2>&1 && { echo "== $label concluída $(date +%H:%M:%S)"; return 0; }
    if ! grep -q "interrompendo" "$OUT/$label.t$i.log"; then echo "== $label falhou sem interrupção de memória $(date +%H:%M:%S)"; tail -20 "$OUT/$label.t$i.log"; exit 1; fi
    sleep 20
  done
  echo "== $label: desisti depois de 15 tentativas"; exit 2
}

etapa pit_regeneracao "$PY" "$L" regenerar "$C/run_pit_v15_1.json" --workers $W --piso 4 --log "$LOG"
etapa pit_reintegracao "$PY" "$L" reintegrar "$C/reintegrar_pit_v15_1.json" --workers 4 --piso 2 --log "$LOG"
rm -rf "$OUT/pit/lacunas"
etapa pit_lacunas "$PY" -m marketdata audit-gaps "$C/lacunas_pit_v15_1.json" "$OUT/pit/lacunas"
etapa icpc09_regeneracao "$PY" "$L" regenerar "$C/run_icpc09_v15_1.json" --workers $W --piso 4 --log "$LOG"
rm -rf "$OUT/pit/lacunas_final"
etapa pit_lacunas_final "$PY" -m marketdata audit-gaps "$C/lacunas_pit_v15_1_final.json" "$OUT/pit/lacunas_final"
echo "== rodada completa fim $(date +%H:%M:%S)"
