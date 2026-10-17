#!/usr/bin/env bash
# Passagem final do piloto (tolerância de 0,5% e Mills, decisões de 17/10; com B2 do reapresentado). Piloto da fase 1 da v12, em sequência (uma rodada por vez, 2 processos cada). Executar da raiz do projeto:
#   bash data/audits/v12_20261016/piloto/rodar_piloto_final.sh > data/audits/v12_20261016/piloto/rodar_piloto_final.log 2>&1
# A0: código de antes (cópia do commit beaf48e em C:/motor_execucoes/v12_codigo_base, posta antes no sys.path) e insumos v11.2;
# A: código novo com os mesmos insumos e chaves desligadas; B: insumos e chaves da v12; B2: B com PYTHONHASHSEED=12345.
# B2 chama marketdata.services.derived_regeneration.regenerate direto: o CLI reexecuta com PYTHONHASHSEED=0 quando a semente
# é outra (marketdata.cli.ensure_research_environment), o que anularia o teste.
# Configurações: data/audits/v12_20261016/configs/run_{pit,restated}_piloto_{A0,A,B,B2}.json (preparar_v12.py piloto).
set -euo pipefail
export MKL_THREADING_LAYER=sequential PYTHONUTF8=1
CFG=data/audits/v12_20261016/configs
OLD=C:/motor_execucoes/v12_codigo_base
roda() {  # rótulo, semente, configuração, [código antigo]
  echo "[$(date -Iseconds)] início $1"
  if [ "${4:-}" = "antigo" ]; then
    PYTHONHASHSEED=$2 python -c "import sys, runpy; sys.path.insert(0, r'$OLD'); runpy.run_module('marketdata', run_name='__main__')" regenerate-derived "$3"
  elif [ "${4:-}" = "direto" ]; then
    PYTHONHASHSEED=$2 python -c "import sys; from marketdata.services.derived_regeneration import regenerate; regenerate(sys.argv[1])" "$3"
  else
    PYTHONHASHSEED=$2 python -m marketdata regenerate-derived "$3"
  fi
  echo "[$(date -Iseconds)] fim $1"
}
roda pit_A0 0 $CFG/run_pit_piloto_A0.json antigo
roda pit_A 0 $CFG/run_pit_piloto_A.json
roda pit_B 0 $CFG/run_pit_piloto_B.json
roda pit_B2 12345 $CFG/run_pit_piloto_B2.json direto
roda restated_A0 0 $CFG/run_restated_piloto_A0.json antigo
roda restated_A 0 $CFG/run_restated_piloto_A.json
roda restated_B 0 $CFG/run_restated_piloto_B.json
roda restated_B2 12345 $CFG/run_restated_piloto_B2.json direto
echo "[$(date -Iseconds)] piloto concluído"
