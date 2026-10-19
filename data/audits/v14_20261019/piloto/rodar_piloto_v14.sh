#!/usr/bin/env bash
# Piloto da v14 nas companhias afetadas (preparar_v14.py piloto), em sequência (uma rodada por vez, 2 processos cada). Da raiz:
#   bash data/audits/v14_20261019/piloto/rodar_piloto_v14.sh > data/audits/v14_20261019/piloto/rodar_piloto_v14.log 2>&1
# A0: código de antes (git archive 5aef424 marketdata em C:/motor_execucoes/v14_codigo_base, posto antes no sys.path) e insumos da v12;
# A: código novo com os insumos da v13 (chaves novas desligadas): deve ser idêntico a A0;
# B: insumos e chaves da v14. Configurações: data/audits/v14_20261019/configs/run_{pit,restated}_piloto_{A0,A,B}.json.
set -euo pipefail
export MKL_THREADING_LAYER=sequential PYTHONUTF8=1
CFG=data/audits/v14_20261019/configs
OLD=C:/motor_execucoes/v14_codigo_base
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
