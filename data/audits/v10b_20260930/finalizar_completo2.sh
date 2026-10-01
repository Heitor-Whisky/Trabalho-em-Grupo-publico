#!/bin/sh
# Retoma a reintegração (checkpoints), diagnostica lacunas, gera reclassificações R1/R2 e roda a trava final.
set -e
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"; B=data/audits/v10b_20260930
export PYTHONIOENCODING=utf-8 MKL_THREADING_LAYER=sequential
echo "== reintegração $(date)"
"$PY" -m marketdata.services.reintegrate_panel $B/reintegrar_completo2.json
echo "== lacunas (sem reclassificação) $(date)"
rm -rf $B/completo2/lacunas
"$PY" -m marketdata audit-gaps $B/lacunas_completo2.json $B/completo2/lacunas
echo "== reclassificações $(date)"
"$PY" $B/gerar_reclassificacoes.py data/audits/v10a_20260929/completo/lacunas_final/celulas.parquet $B/completo2/lacunas/celulas.parquet $B/reclassificacoes.csv
"$PY" -c "import json;p='$B/lacunas_completo2.json';c=json.load(open(p,encoding='utf8'));c['reclassifications']='reclassificacoes.csv';json.dump(c,open('$B/lacunas_completo2_final.json','w',encoding='utf8'),indent=2)"
echo "== lacunas final $(date)"
"$PY" -m marketdata audit-gaps $B/lacunas_completo2_final.json $B/completo2/lacunas_final
echo "== comparação $(date)"
"$PY" $B/comparar.py data/audits/v10a_20260929/completo/reintegrado/partitions $B/completo2/reintegrado/partitions $B/completo2/comparacao_v10a.json
echo "== fim $(date)"
