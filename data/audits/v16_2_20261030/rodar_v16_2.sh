#!/bin/sh
# Rodada contábil v16.2: PIT, reapresentado e ICPC 09 da v16 com a política de escopo v16.2 (7 entradas restritas à DRE estendidas aos fluxos e a entrada nova da Raia 1T16), em C:/motor_execucoes/v16_2_20261030
# (fora do OneDrive). O molde é o rodar_v15.sh (as três rodadas, com repetição quando o vigia de memória interrompe). Lance da raiz, com a
# máquina acordada:
#   sh data/audits/v16_2_20261030/rodar_v16_2.sh > data/audits/v16_2_20261030/rodar_v16_2.log 2>&1
# Uma rodada já concluída é retomada pelos checkpoints do motor (mesma configuração). Processos: REGEN_WORKERS (2 nesta máquina).
cd "$(dirname "$0")/../../.." || exit 1
ROOT="$(pwd)"; C="$ROOT/data/audits/v16_2_20261030/configs"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
OUT="C:/motor_execucoes/v16_2_20261030"; LOG="$OUT/memoria.log"; mkdir -p "$OUT"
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

for run in pit restated icpc09; do
  etapa "${run}_regeneracao" "$PY" "$L" regenerar "$C/run_${run}_v16_2.json" --workers $W --piso 4 --log "$LOG"
  if [ "$run" != icpc09 ]; then
    etapa "${run}_reintegracao" "$PY" "$L" reintegrar "$C/reintegrar_${run}_v16_2.json" --workers 4 --piso 2 --log "$LOG"
    rm -rf "$OUT/$run/lacunas"
    etapa "${run}_lacunas" "$PY" -m marketdata audit-gaps "$C/lacunas_${run}_v16_2.json" "$OUT/$run/lacunas"
  fi
done
rm -rf "$OUT/pit/lacunas_final"
etapa "pit_lacunas_final" "$PY" -m marketdata audit-gaps "$C/lacunas_pit_v16_2_final.json" "$OUT/pit/lacunas_final"
echo "== rodada completa fim $(date +%H:%M:%S)"
