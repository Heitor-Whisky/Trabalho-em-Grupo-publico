cd C:/motor_execucoes/wt_e9l_codigo
export PYTHONPATH=C:/motor_execucoes/wt_e9l_codigo PYTHONUTF8=1 POLARS_MAX_THREADS=4
E=C:/motor_execucoes/fase_e_20261214/e9l; S=C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e9l/scripts; PY=C:/Users/hcarr/anaconda3/envs/P314/python.exe
until grep -q "fim integracao D_restated_l2" $E/log_rodadas.txt; do sleep 20; done
for v in pit restated; do
  $PY -m marketdata conferir --esperar --teto 4 $S/e9l_3_comparar.py $E $v > $E/log_comparar_$v.txt 2>&1
  echo "$(date +%H:%M:%S) comparar $v: $(tail -1 $E/log_comparar_$v.txt)" >> $E/log_rodadas.txt
  $PY -m marketdata conferir --esperar --teto 4 $S/e9l_5_na.py $E $v > $E/log_na_$v.txt 2>&1
  echo "$(date +%H:%M:%S) na $v: $(tail -1 $E/log_na_$v.txt)" >> $E/log_rodadas.txt
done
