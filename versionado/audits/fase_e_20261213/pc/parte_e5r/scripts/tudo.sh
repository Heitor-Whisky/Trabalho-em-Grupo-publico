B=C:/motor_execucoes; E=$B/fase_e_20261214/e5r; N=$B/ff3_pacote_v2_25_e5r; R=$B/ff3_pacote_v2_25_r3; SHA=$B/fase_e_20261214/e5i/r3/sha_r3_antes.txt
[ -e $N ] && { echo "ja existe $N"; exit 1; }
cp -r $R $N || exit 1
echo "copia: $(cd $N && sha256sum -c $SHA 2>&1 | grep -c ': OK$') de 188 OK $(date -Is)"
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $E/sob_trava_e5r.py > $E/rodar_e5r.log 2> $E/rodar_e5r.err; echo "cadeia rc=$? $(date -Is)"
echo "r3 depois: $(cd $R && sha256sum -c $SHA 2>&1 | grep -c ': OK$') de 188 OK"; cat $E/tempo_memoria.json
