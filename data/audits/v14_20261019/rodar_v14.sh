#!/bin/sh
# Rodada contábil completa da v14: PIT, reapresentado e ICPC 09 das 428 companhias da seleção v12, com os insumos e as chaves da v14
# (preparar_v14.py anexos: configs/run_{pit,restated,icpc09}_v14.json, iguais às do piloto B salvo saída e seleção). Lance da raiz:
#   sh data/audits/v14_20261019/rodar_v14.sh > data/audits/v14_20261019/rodar_v14.log 2>&1
# Mesmas etapas e lançador da rodada de 16/10 (data/audits/desempenho_20261016/rodada_completa/rodar.sh): executar_limitado.py (semente
# de hash fixa, máquina acordada, vigia de memória), REGEN_WORKERS processos na regeneração (padrão 2 nesta máquina) e 4 na
# reintegração; se o vigia interromper uma etapa, ela recomeça dos pontos de controle por companhia (até 15 tentativas). As políticas
# (comparabilidade B v14 e escopo v12) estão nas próprias configurações. Saídas em C:/motor_execucoes/v14_20261019.
# Não edite marketdata/ durante a rodada (a identidade da execução inclui o código) nem este arquivo.
cd "$(dirname "$0")/../../.." || exit 1
ROOT="$(pwd)"; C="$ROOT/data/audits/v14_20261019/configs"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
OUT="C:/motor_execucoes/v14_20261019"; LOG="$OUT/memoria.log"; mkdir -p "$OUT"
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
  etapa "${run}_regeneracao" "$PY" "$L" regenerar "$C/run_${run}_v14.json" --workers $W --piso 4 --log "$LOG"
  if [ "$run" != "icpc09" ]; then
    etapa "${run}_reintegracao" "$PY" "$L" reintegrar "$C/reintegrar_${run}_v14.json" --workers 4 --piso 2 --log "$LOG"
    rm -rf "$OUT/$run/lacunas"
    etapa "${run}_lacunas" "$PY" -m marketdata audit-gaps "$C/lacunas_${run}_v14.json" "$OUT/$run/lacunas"
  fi
done
echo "== rodada completa fim $(date +%H:%M:%S)"
