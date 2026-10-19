#!/usr/bin/env bash
# Piloto da v14.1 (preparar_v14_1.py piloto), em sequência (uma rodada por vez, 2 processos cada). Da raiz:
#   bash data/audits/v14_1_20261019/piloto/rodar_piloto_v14_1.sh > data/audits/v14_1_20261019/piloto/rodar_piloto_v14_1.log 2>&1
# A0: código da v14 (git archive b79662a marketdata em C:/motor_execucoes/v14_1_codigo_base, posto antes no sys.path), configuração da v14;
# A: código novo com a configuração da v14 (chave nova desligada): deve ser idêntico a A0;
# B: configuração da v14.1 (deferred_knowledge.same_reference_documents). Só o PIT: o reapresentado não usa o conhecimento adiado.
set -euo pipefail
export MKL_THREADING_LAYER=sequential PYTHONUTF8=1
CFG=data/audits/v14_1_20261019/configs
OLD=C:/motor_execucoes/v14_1_codigo_base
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
echo "[$(date -Iseconds)] piloto concluído"
