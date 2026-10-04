#!/bin/sh
# Uso (da raiz): sh data/audits/desempenho_20261003/executar_amostra.sh <variante> <base|atual> [workers_regeneracao] [workers_reintegracao] [rodadas...]
# Padrões: 4 processos na regeneração, 1 na reintegração (o limite do lançador; antes de 03/10/2026, 1 fixo), rodadas pit restated icpc09.
# Roda PIT, reapresentado e ICPC 09 na amostra, em todas as etapas, uma etapa pesada por vez, com o lançador
# (semente de hash fixa, máquina acordada, vigia de memória). Lance da raiz do repositório.
# - "atual": código do repositório, executado da raiz (os catálogos de regras citam arquivos por caminho relativo à
#   raiz). Não edite marketdata/ durante a rodada: a regeneração confere os hashes do código no fim.
# - "base": código congelado do commit 1e7d02f, de MOTOR_BASE (worktree esparso no rascunho da sessão), executado de
#   dentro dele, onde ficam cópias dos arquivos de regras citados por caminho relativo. Assim marketdata/ da raiz
#   pode ser editado enquanto a rodada roda. Configurações e insumos são os mesmos (caminhos absolutos).
set -e
ROOT="$(pwd)"; D="$ROOT/data/audits/desempenho_20261003"; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
variant=$1; code=$2; workers=${3:-4}; reint=${4:-1}; shift 2; [ $# -gt 0 ] && shift; [ $# -gt 0 ] && shift
runs=${*:-pit restated icpc09}
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0
if [ "$code" = "base" ]; then export PYTHONPATH="$MOTOR_BASE"; cd "$MOTOR_BASE"; else unset PYTHONPATH; fi
POLICY="$ROOT/data/audits/v10a_20260929/policy_B_v10a.json"
# Política de escopo: a v1 por padrão; a v11 passa a sua com SCOPE_POLICY (data/audits/v11_20261004/scope_policy_v11.json).
SCOPE="${SCOPE_POLICY:-$ROOT/data/audits/heranca_escopo_final_B_20260926/scope_policy.json}"
F=$("$PY" "$D/pastas.py" "$variant")  # pasta da variante (locais.json; padrão: aqui dentro)
LOG="$F/memoria.log"; mkdir -p "$F"
for run in $runs; do
  w=$workers; [ "$run" = "icpc09" ] && w=3
  echo "== $variant $run regeneração $(date +%H:%M:%S)"
  "$PY" "$L" regenerar "$D/configs/run_${run}_${variant}.json" --workers $w --piso 4 --log "$LOG" --policy "$POLICY" --scope-policy "$SCOPE"
  if [ "$run" != "icpc09" ]; then
    echo "== $variant $run reintegração $(date +%H:%M:%S)"
    "$PY" "$L" reintegrar "$D/configs/reintegrar_${run}_${variant}.json" --workers $reint --piso 2 --log "$LOG"
    echo "== $variant $run lacunas $(date +%H:%M:%S)"
    rm -rf "$F/$run/lacunas"
    "$PY" -m marketdata audit-gaps "$D/configs/lacunas_${run}_${variant}.json" "$F/$run/lacunas"
  fi
done
echo "== $variant fim $(date +%H:%M:%S)"
