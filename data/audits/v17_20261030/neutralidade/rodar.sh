#!/bin/sh
# Lock de neutralidade da Fase 1 da v17: reconstrói a v16.2 com o código novo e as chaves desligadas, uma etapa por vez. Lance da raiz:
#   sh data/audits/v17_20261030/neutralidade/rodar.sh > data/audits/v17_20261030/neutralidade/rodar.log 2>&1
# Retomada: DESDE=<passo>. Etapas: base, trava nula e controle positivo; formação; PIT de 10 companhias; estimação inteira. Para na primeira falha.
cd "$(dirname "$0")/../../../.." || exit 1
ROOT="$(pwd)"; N=data/audits/v17_20261030/neutralidade; L="$ROOT/data/audits/v10d_20261001/executar_limitado.py"
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"; OUT="C:/motor_execucoes/v17_neutro"; mkdir -p "$OUT"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential PYTHONHASHSEED=0
unset PYTHONPATH
passo() { nome=$1; shift; if [ -n "$DESDE" ]; then [ "$nome" = "$DESDE" ] && DESDE= || { echo "== pulado: $nome"; return 0; }; fi; echo "== $nome $(date +%H:%M:%S)"; "$@" > "$N/$nome.log" 2>&1 || { echo "== falhou: $nome"; tail -20 "$N/$nome.log" | cut -c1-400; exit 1; }; tail -1 "$N/$nome.log" | cut -c1-500; }
passo preparar "$PY" -B $N/preparar.py
passo base "$PY" -m marketdata prepare-estimation examples/_neutro_base.json
passo trava_nulo "$PY" -m marketdata.validation.delivery_lock $N/trava_nulo.json
passo trava_positivo "$PY" -m marketdata.validation.delivery_lock $N/trava_positivo.json
passo formacao "$PY" -m marketdata formation data/audits/formacao_v16_2_20261030/_neutro_formacao.json
passo comparar_formacao "$PY" -B $N/comparar.py formacao
passo pit_regeneracao "$PY" "$L" regenerar "$ROOT/$N/run_pit_neutro.json" --workers 2 --piso 4 --log "$OUT/memoria.log"
passo pit_reintegracao "$PY" "$L" reintegrar "$ROOT/$N/reintegrar_pit_neutro.json" --workers 2 --piso 2 --log "$OUT/memoria.log"
passo comparar_pit "$PY" -B $N/comparar.py pit
passo estimacao "$PY" -m marketdata estimate examples/estimate_v16_2.json --output "$ROOT/$N/estimacao"
passo comparar_estimacao "$PY" -B $N/comparar.py estimacao
echo "== neutralidade completa $(date +%H:%M:%S)"
