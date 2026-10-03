#!/bin/sh
# Uso (da raiz): sh data/audits/v10f_20261002/reintegrar_e_lacunas.sh <pit|restated> <escopo>
# Só reintegração (1 processo, vigia com piso de 2 GB) e diagnóstico de lacunas, a partir de uma regeneração pronta.
set -e
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"; C=data/audits/v10f_20261002; L=data/audits/v10d_20261001/executar_limitado.py
name=$1; scope=$2
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
echo "== reintegração $(date)"
"$PY" $L reintegrar $C/reintegrar_${name}_${scope}.json --workers 1 --piso 2
"$PY" -c "import json;json.dump({'partitions':'${name}_${scope}/reintegrado/partitions','documents':'documents_v10f.parquet'},open('$C/lacunas_${name}_${scope}.json','w'),indent=2)"
echo "== lacunas $(date)"
rm -rf $C/${name}_${scope}/lacunas
"$PY" -m marketdata audit-gaps $C/lacunas_${name}_${scope}.json $C/${name}_${scope}/lacunas
echo "== fim $(date)"
