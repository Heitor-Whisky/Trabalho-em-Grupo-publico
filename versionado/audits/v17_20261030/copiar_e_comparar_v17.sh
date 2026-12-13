#!/bin/sh
# Cópia conferida e comparador da rodada contábil v17, em sequência, da raiz do projeto: sh data/audits/v17_20261030/copiar_e_comparar_v17.sh
unset PYTHONPATH
export MKL_THREADING_LAYER=sequential PYTHONUTF8=1 PYTHONHASHSEED=0
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe"
H=data/audits/v17_20261030
echo "== copia $(date +%H:%M:%S)"
"$PY" "$H/copiar_para_o_projeto.py" || { echo "== copia falhou"; exit 1; }
echo "== comparador $(date +%H:%M:%S)"
"$PY" "$H/comparar_v17_v16_2.py"
echo "== comparador saiu com $? $(date +%H:%M:%S)"
