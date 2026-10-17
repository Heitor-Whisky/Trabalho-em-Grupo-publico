#!/usr/bin/env bash
# Retomada do piloto final depois do travamento do computador em 17/10/2026, durante a rodada restated_B2 (as outras 7 terminaram
# e foram conferidas). Refaz só restated_B2, com 1 processo. Executar da raiz:
#   bash data/audits/v12_20261016/piloto/rodar_piloto_final_b2.sh > data/audits/v12_20261016/piloto/rodar_piloto_final_b2.log 2>&1
set -euo pipefail
export MKL_THREADING_LAYER=sequential PYTHONUTF8=1
echo "[$(date -Iseconds)] início restated_B2"
PYTHONHASHSEED=12345 python -c "import sys; from marketdata.services.derived_regeneration import regenerate; regenerate(sys.argv[1])" data/audits/v12_20261016/configs/run_restated_piloto_B2.json
echo "[$(date -Iseconds)] fim restated_B2"
echo "[$(date -Iseconds)] piloto concluído"
