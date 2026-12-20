# E5u: prepara a cópia da _e5p e as 10 DFP na cópia de fontes, confere a troca de FONTES, roda a cadeia sob a trava e compara.
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5u; N=$B/ff3_pacote_v2_25_e5u; R=$B/ff3_pacote_v2_25_e5p; S=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc
F=$B/fontes_e5u_20261220/fontes; DL=$B/dfp_rad_e5t_20261220; REPO=$B/ff3_fonte_20261213/repo_e5u_d853; PYB=C:/Users/hcarr/anaconda3/python.exe
[ -e $N ] && { echo "ja existe $N"; exit 1; }
[ -d $REPO ] || git -C $B/wt_fase_e2 worktree add --detach $REPO d8533d7 || exit 1
echo "repo: $(git -C $REPO rev-parse HEAD)"
# 10 DFP: nome que o glob do e02 aceita, <TICKER>_<data>_DFP_<ID_DOC>.zip, com a data da entrega (a cadeia usa a do indice_versoes_cvm, que tem as 10)
mkdir -p $F/recuperacoes_e5u/docs
tail -n +2 $S/parte_e5t_dfp_10/scripts/lista.csv | while IFS=, read id tipo m entrega cid ref ver || [ -n "$id" ]; do cp $DL/$id.zip "$F/recuperacoes_e5u/docs/CVM${cid: -6}_${entrega}_DFP_${id}.zip" || exit 1; done
(cd $F/recuperacoes_e5u/docs && sha256sum *.zip) > $E/sha_dfp_na_copia.txt; cat $E/sha_dfp_na_copia.txt
echo "fontes da copia fora a pasta nova: $(cd $F && sha256sum -c $E/sha_fontes_origem.txt 2>/dev/null | grep -c ': OK$') OK de $(wc -l < $E/sha_fontes_origem.txt)"
(cd $R && find . -type f -print0 | sort -z | xargs -0 sha256sum) > $E/sha_e5p_antes.txt; T=$(wc -l < $E/sha_e5p_antes.txt)
cp -r $R $N || exit 1
echo "copia e5p: $(cd $N && sha256sum -c $E/sha_e5p_antes.txt 2>/dev/null | grep -c ': OK$') de $T OK"
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
$PYB $S/parte_e5u/scripts/verificar_fontes.py $REPO $S/parte_e5u/scripts/v2_25_pacote_pc_e5u.json || exit 1
$PYB $S/parte_e5u/scripts/sob_trava_e5u.py > $E/rodar_e5u.log 2> $E/rodar_e5u.err; rc=$?; echo "cadeia rc=$rc"; cat $E/tempo_memoria.json; [ $rc = 0 ] || { tail -30 $E/rodar_e5u.err; exit $rc; }
echo "e5p depois: $(cd $R && sha256sum -c $E/sha_e5p_antes.txt 2>/dev/null | grep -c ': OK$') de $T OK"
echo "aberturas das 10 DFP no e02:"; grep -c "recuperacoes_e5u" $N/aberturas/e02_documentos_acoes.csv; grep "recuperacoes_e5u" $N/aberturas/e02_documentos_acoes.csv | head -3
echo "fora da declaracao no e02: $(grep -c ',False$' $N/aberturas/e02_documentos_acoes.csv)"
ROT=e5u bash $S/parte_e5u/scripts/rodar.sh e5u_comparar $R $N $E/saidas; echo "comparar rc=$?"
