#!/bin/sh
# Uso (da raiz): sh data/audits/v10d_20261001/executar.sh <pit|restated> <piloto|completo>
# Regeneração, reintegração (contrato v10d) e diagnóstico de lacunas. Não edite marketdata/ durante a execução.
set -e
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"; C=data/audits/v10d_20261001; name=$1; scope=$2
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
echo "== $name $scope regeneração $(date)"
"$PY" -m marketdata regenerate-derived $C/run_${name}_${scope}.json --policy data/audits/v10a_20260929/policy_B_v10a.json --scope-policy data/audits/heranca_escopo_final_B_20260926/scope_policy.json
"$PY" -c "import json;json.dump({'source_partitions':'${name}_${scope}/regeneracao/integration_partitions','output':'${name}_${scope}/reintegrado','contract':'dependency_contract_v10d.json','workers':4},open('$C/reintegrar_${name}_${scope}.json','w'),indent=2)"
echo "== reintegração $(date)"
"$PY" -m marketdata.services.reintegrate_panel $C/reintegrar_${name}_${scope}.json
"$PY" -c "import json;json.dump({'partitions':'${name}_${scope}/reintegrado/partitions','documents':'../v10b_20260930/documents_v10b.parquet'},open('$C/lacunas_${name}_${scope}.json','w'),indent=2)"
echo "== lacunas $(date)"
rm -rf $C/${name}_${scope}/lacunas
"$PY" -m marketdata audit-gaps $C/lacunas_${name}_${scope}.json $C/${name}_${scope}/lacunas
echo "== fim $(date)"
