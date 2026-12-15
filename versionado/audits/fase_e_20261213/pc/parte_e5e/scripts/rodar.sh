#!/bin/bash
export MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE PYTHONUTF8=1 PYTHONHASHSEED=0 POLARS_MAX_THREADS=4
PY=C:/Users/hcarr/anaconda3/envs/P314/python.exe
E=C:/motor_execucoes/fase_e_20261214/e5e
D=C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5e/scripts
cd C:/motor_execucoes/wt_e5e_codigo || exit 1
p=$1; shift
echo "== $p $(date -Is)" >> $E/log_rodadas.txt
$PY -m marketdata conferir --esperar --teto 4 $D/$p.py "$@" > $E/log_${p}_$(basename "${2:-x}").txt 2>&1
rc=$?; echo "rc=$rc $(date -Is)" >> $E/log_rodadas.txt; grep "conferir\] fim" $E/log_${p}_$(basename "${2:-x}").txt >> $E/log_rodadas.txt; exit $rc
