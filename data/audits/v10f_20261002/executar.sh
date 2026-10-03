#!/bin/sh
# Uso (da raiz): sh data/audits/v10f_20261002/executar.sh <pit|restated> <piloto|completo> [workers_regeneracao]
# Uma etapa pesada por vez, com o vigia de memória (executar_limitado.py da v10d).
set -e
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"; C=data/audits/v10f_20261002; L=data/audits/v10d_20261001/executar_limitado.py
name=$1; scope=$2; workers=${3:-4}
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
echo "== $name $scope regeneração $(date)"
"$PY" $L regenerar $C/run_${name}_${scope}.json --workers $workers --piso 4 --policy data/audits/v10a_20260929/policy_B_v10a.json --scope-policy data/audits/heranca_escopo_final_B_20260926/scope_policy.json
"$PY" -c "import json;json.dump({'source_partitions':'${name}_${scope}/regeneracao/integration_partitions','output':'${name}_${scope}/reintegrado','contract':'../v10d_20261001/dependency_contract_v10d.json','workers':4},open('$C/reintegrar_${name}_${scope}.json','w'),indent=2)"
echo "== reintegração $(date)"
"$PY" $L reintegrar $C/reintegrar_${name}_${scope}.json --workers 1 --piso 2
"$PY" -c "import json;json.dump({'partitions':'${name}_${scope}/reintegrado/partitions','documents':'documents_v10f.parquet'},open('$C/lacunas_${name}_${scope}.json','w'),indent=2)"
echo "== lacunas $(date)"
rm -rf $C/${name}_${scope}/lacunas
"$PY" -m marketdata audit-gaps $C/lacunas_${name}_${scope}.json $C/${name}_${scope}/lacunas
echo "== fim $(date)"
