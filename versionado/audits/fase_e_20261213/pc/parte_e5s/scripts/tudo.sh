B=C:/motor_execucoes; E=$B/fase_e_20261214/e5s; N=$B/ff3_pacote_v2_25_e5s; R=$B/ff3_pacote_v2_25_e5p; S=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc
[ -e $N ] && { echo "ja existe $N"; exit 1; }
(cd $R && find . -type f -print0 | sort -z | xargs -0 sha256sum) > $E/sha_e5p_antes.txt; T=$(wc -l < $E/sha_e5p_antes.txt)
cp -r $R $N || exit 1
echo "copia: $(cd $N && sha256sum -c $E/sha_e5p_antes.txt 2>/dev/null | grep -c ': OK$') de $T OK"
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $E/sob_trava_e5s.py > $E/rodar_e5s.log 2> $E/rodar_e5s.err; rc=$?; echo "cadeia rc=$rc"; cat $E/tempo_memoria.json; [ $rc = 0 ] || exit $rc
echo "e5p depois: $(cd $R && sha256sum -c $E/sha_e5p_antes.txt 2>/dev/null | grep -c ': OK$') de $T OK"
echo "arquivos da e5s diferentes da e5p:"; (cd $N && sha256sum -c $E/sha_e5p_antes.txt 2>/dev/null | grep -v ': OK$')
grep -i conversoes_curadas $N/aberturas/e04_capitalizacao.csv
ROT=e5s bash $S/parte_e5s/scripts/rodar.sh e5s_comparar $R $N $E/saidas; echo "comparar rc=$?"
ROT=e5s bash $S/parte_e5s/scripts/rodar.sh e5s_simulacao $E/saidas/linhas_que_mudam.csv $S/parte_e5o_conversoes/saidas/simulacao_linhas_que_mudam.csv $B; echo "simulacao rc=$?"
