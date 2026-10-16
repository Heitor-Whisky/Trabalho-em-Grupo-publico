#!/bin/sh
# Uso: sh executar_um.sh <nome> <politica>. Regeneração, reintegração e lacunas de uma configuração do piloto.
set -e
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"; R=data/audits/v10b_20260930; name=$1
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
echo "== $name regeneração $(date)"
"$PY" -m marketdata regenerate-derived $R/run_$name.json --policy $2 --scope-policy data/audits/heranca_escopo_final_B_20260926/scope_policy.json
echo "== $name reintegração $(date)"
"$PY" -m marketdata.services.reintegrate_panel $R/reintegrar_$name.json
echo "== $name lacunas $(date)"
"$PY" -m marketdata audit-gaps $R/lacunas_$name.json $R/$name/lacunas
echo "== fim $(date)"
