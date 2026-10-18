#!/usr/bin/env bash
# Piloto da v13 nas 40 companhias afetadas (preparar_v13.py piloto), em sequência (uma rodada por vez, 2 processos cada). Da raiz:
#   bash data/audits/v13_20261018/piloto/rodar_piloto_v13.sh > data/audits/v13_20261018/piloto/rodar_piloto_v13.log 2>&1
# A0: código de antes (git archive a721174 marketdata em C:/motor_execucoes/v13_codigo_base, posto antes no sys.path) e insumos da v12;
# A: código novo (54fb7e4) com os insumos da v12 (a chave method_invariant_cash_flow_totals desligada): deve ser idêntico a A0;
# B: insumos e chaves da v13. Configurações: data/audits/v13_20261018/configs/run_{pit,restated}_piloto_{A0,A,B}.json.
set -euo pipefail
export MKL_THREADING_LAYER=sequential PYTHONUTF8=1
CFG=data/audits/v13_20261018/configs
OLD=C:/motor_execucoes/v13_codigo_base
roda() {  # rótulo, configuração, [antigo]
  echo "[$(date -Iseconds)] início $1"
  if [ "${3:-}" = "antigo" ]; then
    PYTHONHASHSEED=0 python -c "import sys, runpy; sys.path.insert(0, r'$OLD'); runpy.run_module('marketdata', run_name='__main__')" regenerate-derived "$2"
  else
    PYTHONHASHSEED=0 python -m marketdata regenerate-derived "$2"
  fi
  echo "[$(date -Iseconds)] fim $1"
}
roda pit_A0 $CFG/run_pit_piloto_A0.json antigo
roda pit_A $CFG/run_pit_piloto_A.json
roda pit_B $CFG/run_pit_piloto_B.json
roda restated_A $CFG/run_restated_piloto_A.json
roda restated_B $CFG/run_restated_piloto_B.json
echo "[$(date -Iseconds)] piloto concluído"
