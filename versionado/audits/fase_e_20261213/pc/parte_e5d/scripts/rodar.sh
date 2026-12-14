#!/bin/bash
# E5d: um passo pelo conferir (teto 4 GB), com python -I pelo lançador. Uso: rodar.sh <script> [args]
p=$1; shift
E=C:/motor_execucoes/fase_e_20261214/e5d
D=C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5d/scripts
PY=C:/Users/hcarr/anaconda3/envs/P314/python.exe
export MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE PYTHONUTF8=1 PYTHONHASHSEED=0 POLARS_MAX_THREADS=4
cd C:/motor_execucoes/wt_e5d_codigo || exit 1
echo "== $p $(date -Is)" >> $E/log_rodadas.txt
$PY -m marketdata conferir --esperar --teto 4 $D/e5d_isolado.py $D/$p.py "$@" > $E/log_$p.txt 2>&1
rc=$?; echo "rc=$rc $(date -Is)" >> $E/log_rodadas.txt; grep "conferir\] fim" $E/log_$p.txt >> $E/log_rodadas.txt; exit $rc
