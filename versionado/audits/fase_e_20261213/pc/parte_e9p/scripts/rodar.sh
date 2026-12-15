E=C:/motor_execucoes/fase_e_20261214/e9p; S=C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e9p/scripts; PY=C:/Users/hcarr/anaconda3/envs/P314/python.exe
export PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE PYTHONHASHSEED=0 POLARS_MAX_THREADS=4 MARKETDATA_ROOT="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo" MARKETDATA_CONFIG="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/config.yaml"
grep -q "fim controles A: \[conferir\] fim: código 0" $E/log_rodadas.txt || { echo "controles A sem código 0" >> $E/log_rodadas.txt; exit 1; }
if [ ! -f $E/controles_B/account_controls_reviewed_v12.parquet ]; then
cd C:/motor_execucoes/wt_e9p_depois; export PYTHONPATH=C:/motor_execucoes/wt_e9p_depois
echo "$(date +%H:%M:%S) inicio controles B" >> $E/log_rodadas.txt
$PY -m marketdata conferir --esperar --teto 4 $S/e9p_1b_controles_B.py C:/motor_execucoes/wt_e9p_depois $E/controles_A/account_controls_reviewed_v12.parquet $E/linhas_liberadas.json $E/controles_B > $E/log_controles_B.txt 2>&1
echo "$(date +%H:%M:%S) fim controles B: $(tail -1 $E/log_controles_B.txt)" >> $E/log_rodadas.txt
grep -q "código 0" <(tail -1 $E/log_controles_B.txt) || exit 1
fi
for v in pit restated; do for e in A B Bp; do for l in 0 1; do
  n=${e}_${v}_l${l}
  [ -f $E/integracao/$n/integration_partitions/.feito ] && continue
  if [ $e = A ]; then W=C:/motor_execucoes/wt_e9p_antes; CT=$E/controles_A/account_controls_reviewed_v12.parquet; else W=C:/motor_execucoes/wt_e9p_depois; CT=$E/controles_B/account_controls_reviewed_v12.parquet; fi
  cd $W; export PYTHONPATH=$W E9K_CODIGO=$W
  echo "$(date +%H:%M:%S) inicio $n" >> $E/log_rodadas.txt
  $PY -m marketdata conferir --esperar --teto 4 $S/e9p_2_regenerar.py $e $v $CT $E/companhias_e9p.txt $l 2 $E/estados > $E/log_reg_$n.txt 2>&1
  echo "$(date +%H:%M:%S) fim regeneracao $n: $(tail -1 $E/log_reg_$n.txt)" >> $E/log_rodadas.txt
  $PY -m marketdata conferir --esperar --teto 4 $S/e9p_4_integrar.py $E/estados/$n/regeneracao $E/integracao/$n > $E/log_int_$n.txt 2>&1
  echo "$(date +%H:%M:%S) fim integracao $n: $(tail -1 $E/log_int_$n.txt)" >> $E/log_rodadas.txt
  grep -q "código 0" <(tail -1 $E/log_int_$n.txt) && touch $E/integracao/$n/integration_partitions/.feito
done; done; done
echo "$(date +%H:%M:%S) fim das regeneracoes" >> $E/log_rodadas.txt
