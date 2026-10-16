#!/bin/sh
# Rodada completa de conferência do motor depois das mudanças de desempenho (16/10/2026). Lance da raiz do repositório:
#   sh data/audits/desempenho_20261016/rodada_completa/rodar.sh
# Mesmas etapas e parâmetros da rodada v11.2 (data/audits/v11_2_20261005/rodar_ate_o_fim.sh): PIT, reapresentado e ICPC 09, com o
# lançador data/audits/v10d_20261001/executar_limitado.py (semente de hash fixa, máquina acordada, vigia de memória), 3 processos na
# regeneração (ICPC 09 também; REGEN_WORKERS muda o número, sem efeito nos resultados nem nos pontos de controle) e 4 na reintegração. Se o vigia interromper uma etapa, ela recomeça dos pontos de controle por
# companhia (até 15 tentativas por etapa). Saídas em C:/motor_execucoes/desempenho_20261016. Não edite marketdata/ durante a rodada.
cd "$(dirname "$0")/../../../.." || exit 1
ROOT="$(pwd)"; H="$ROOT/data/audits/desempenho_20261016/rodada_completa"; C="$H/configs"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
OUT="C:/motor_execucoes/desempenho_20261016"; LOG="$OUT/memoria.log"; mkdir -p "$OUT"
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0 PYTHONUTF8=1
W=${REGEN_WORKERS:-3}; echo "== processos na regeneração: $W"
unset PYTHONPATH
POLICY="$ROOT/data/audits/v10a_20260929/policy_B_v10a.json"
SCOPE="$ROOT/data/audits/v11_20261004/scope_policy_v11.json"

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
  etapa "${run}_regeneracao" "$PY" "$L" regenerar "$C/run_${run}.json" --workers $W --piso 4 --log "$LOG" --policy "$POLICY" --scope-policy "$SCOPE"
  if [ "$run" != "icpc09" ]; then
    etapa "${run}_reintegracao" "$PY" "$L" reintegrar "$C/reintegrar_${run}.json" --workers 4 --piso 2 --log "$LOG"
    rm -rf "$OUT/$run/lacunas"
    etapa "${run}_lacunas" "$PY" -m marketdata audit-gaps "$C/lacunas_${run}.json" "$OUT/$run/lacunas"
  fi
done
echo "== rodada completa fim $(date +%H:%M:%S)"
