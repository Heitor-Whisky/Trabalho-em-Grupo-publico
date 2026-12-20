#!/bin/bash
# E5w: espera a trava, prepara worktree e cópias, roda controle e ligada numa só posse da trava, confere a _e5u e compara.
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5w; U=$B/ff3_pacote_v2_25_e5u; C=$B/ff3_pacote_v2_25_e5w_controle; L=$B/ff3_pacote_v2_25_e5w
S=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5w/scripts; REPO=$B/ff3_fonte_20261213/repo_e5w_7fe9
[ -e $C ] || [ -e $L ] && { echo "cópia já existe, paro"; exit 1; }
for i in $(seq 1 1440); do [ -f $B/pesado.lock ] || break; sleep 30; done
echo "trava livre $(date -Is)"
[ -d $REPO ] || git -C $B/wt_fase_e2 worktree add --detach $REPO 7fe9dd5fe56c8af7ce8ae28e5484b4373e0062c4 2>&1 | grep -v "Updating files"
echo "repo: $(git -C $REPO rev-parse HEAD)"
(cd $U && find . -type f -print0 | sort -z | xargs -0 sha256sum) > $E/sha_e5u_antes.txt
cp -r $U $C && cp -r $U $L
for d in $C $L; do (cd $d && sha256sum -c --quiet $E/sha_e5u_antes.txt) && echo "cópia $d: $(wc -l < $E/sha_e5u_antes.txt) OK"; done
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $S/sob_trava_e5w.py > $E/rodar_e5w.log 2> $E/rodar_e5w.err; echo "cadeias rc=$?"; cat $E/tempo_memoria.json
(cd $U && sha256sum -c --quiet $E/sha_e5u_antes.txt) && echo "e5u depois: OK"
for d in $C $L; do echo "$d fora da declaração no e02: $(grep -c ',False$' $d/aberturas/e02_documentos_acoes.csv 2>/dev/null)"; done
cd $S; ROT=e5w bash rodar.sh e5w_comparar $U $C $L $E/saidas; echo "comparar rc=$?"
echo "fim $(date -Is)"
