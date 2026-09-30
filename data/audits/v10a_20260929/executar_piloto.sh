#!/bin/sh
# Piloto v10a: regeneração com A1 desligado/ligado, reintegração v9 e diagnóstico de lacunas.
set -e
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
R=data/audits/v10a_20260929
export PYTHONIOENCODING=utf-8
for name in piloto_desligado piloto_adiado; do
  echo "== $name regeneração $(date)"
  "$PY" -m marketdata regenerate-derived $R/run_$name.json --policy data/audits/consistencia_series_B_20260926/policy_B.json --scope-policy data/audits/heranca_escopo_final_B_20260926/scope_policy.json
  echo "== $name reintegração $(date)"
  "$PY" -m marketdata.services.reintegrate_panel $R/reintegrar_$name.json
  echo "== $name lacunas $(date)"
  "$PY" -m marketdata audit-gaps $R/lacunas_$name.json $R/$name/lacunas
done
echo "== fim $(date)"
