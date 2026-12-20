B=C:/motor_execucoes; E=$B/fase_e_20261214/e5p; N=$B/ff3_pacote_v2_25_e5p; SHA=$B/fase_e_20261214/e5i/r3/sha_r3_antes.txt
cp -r $B/ff3_pacote_v2_25_r3 $N || exit 1
(cd $N && sha256sum -c $SHA 2>&1 | grep -vc ': OK$'); echo "copia conferida (nao OK acima) $(date -Is)"
export PYTHONHASHSEED=0 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $E/sob_trava_e5p.py > $E/rodar_e5p.log 2> $E/rodar_e5p.err; rc=$?
echo "cadeia rc=$rc $(date -Is)"; [ $rc = 0 ] || { tail -15 $E/rodar_e5p.err; exit 1; }
bash $E/medir.sh > $E/medir.log 2>&1; cat $E/medir.log; cat $E/tempo_memoria.json
