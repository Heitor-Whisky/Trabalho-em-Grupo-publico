cd C:/motor_execucoes/wt_e9l_codigo
export E9K_CODIGO=C:/motor_execucoes/wt_e9l_codigo PYTHONPATH=C:/motor_execucoes/wt_e9l_codigo PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE PYTHONHASHSEED=0 POLARS_MAX_THREADS=4 MARKETDATA_ROOT="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo" MARKETDATA_CONFIG="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/config.yaml"
E=C:/motor_execucoes/fase_e_20261214/e9l; S=C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e9l/scripts; CT=C:/motor_execucoes/fase_e_20261214/e9j/controles_70cc903/account_controls_reviewed_v12.parquet
PY=C:/Users/hcarr/anaconda3/envs/P314/python.exe
for v in pit restated; do for e in C D; do for l in 0 1 2; do
  n=${e}_${v}_l${l}
  echo "$(date +%H:%M:%S) inicio $n" >> $E/log_rodadas.txt
  $PY -m marketdata conferir --esperar --teto 4 $S/e9l_2_regenerar.py $e $v $CT $E/companhias_e9l.txt $l 3 $E/estados > $E/log_reg_$n.txt 2>&1
  echo "$(date +%H:%M:%S) fim regeneracao $n: $(tail -1 $E/log_reg_$n.txt)" >> $E/log_rodadas.txt
  $PY -m marketdata conferir --esperar --teto 4 $S/e9l_4_integrar.py $E/estados/$n/regeneracao $E/integracao/$n > $E/log_int_$n.txt 2>&1
  echo "$(date +%H:%M:%S) fim integracao $n: $(tail -1 $E/log_int_$n.txt)" >> $E/log_rodadas.txt
done; done; done
