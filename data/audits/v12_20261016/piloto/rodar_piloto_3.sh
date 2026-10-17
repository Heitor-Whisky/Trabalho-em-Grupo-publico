#!/usr/bin/env bash
# Terceira passagem do piloto (depois da regra do operando também na estimativa do D&A, research_indicators e estimated_ebitda):
# A, B e B2 em PIT e no reapresentado (B2 do reapresentado entra agora, conforme a revisão); A0 fica da primeira passagem.
# Executar da raiz: bash data/audits/v12_20261016/piloto/rodar_piloto_3.sh > data/audits/v12_20261016/piloto/rodar_piloto_3.log 2>&1
set -euo pipefail
export MKL_THREADING_LAYER=sequential PYTHONUTF8=1
CFG=data/audits/v12_20261016/configs
roda() {  # rótulo, semente, configuração, [direto]
  echo "[$(date -Iseconds)] início $1"
  if [ "${4:-}" = "direto" ]; then
    PYTHONHASHSEED=$2 python -c "import sys; from marketdata.services.derived_regeneration import regenerate; regenerate(sys.argv[1])" "$3"
  else
    PYTHONHASHSEED=$2 python -m marketdata regenerate-derived "$3"
  fi
  echo "[$(date -Iseconds)] fim $1"
}
roda pit_A 0 $CFG/run_pit_piloto_A.json
roda pit_B 0 $CFG/run_pit_piloto_B.json
roda pit_B2 12345 $CFG/run_pit_piloto_B2.json direto
roda restated_A 0 $CFG/run_restated_piloto_A.json
roda restated_B 0 $CFG/run_restated_piloto_B.json
roda restated_B2 12345 $CFG/run_restated_piloto_B2.json direto
echo "[$(date -Iseconds)] piloto concluído"
