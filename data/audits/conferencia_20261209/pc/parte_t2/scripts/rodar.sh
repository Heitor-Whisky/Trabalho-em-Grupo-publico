#!/bin/bash
# uso: rodar.sh passo [passo...]: cada passo pelo conferir --esperar --teto 4, em sequência
export MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE PYTHONUTF8=1 PYTHONHASHSEED=0 POLARS_MAX_THREADS=4
PY=C:/Users/hcarr/anaconda3/envs/P314/python.exe
B=C:/motor_execucoes/conferencia_t2_20261211
cd $B/codigo || exit 1
for p in "$@"; do
  echo "== $p $(date -Is)"
  $PY -m marketdata conferir --esperar --teto 4 $B/scripts/$p.py > $B/saida/log_$p.txt 2>&1
  rc=$?; echo "rc=$rc $(date -Is)"; tail -30 $B/saida/log_$p.txt
  [ $rc -ne 0 ] && exit $rc
done
