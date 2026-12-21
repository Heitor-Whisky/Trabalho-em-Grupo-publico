#!/bin/bash
# E5y no head 238dcc85 (correção do PR 126): cópias limpas da _e5w, controle e depois ligada numa posse da trava (o controle para na primeira falha), compara e acréscimo.
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5y2; U=$B/ff3_pacote_v2_25_e5w; C=$B/ff3_pacote_v2_25_e5y2_controle; L=$B/ff3_pacote_v2_25_e5y2
S=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5y/scripts; REPO=$B/ff3_fonte_20261213/repo_e5y_238d
[ -e $C ] || [ -e $L ] && { echo "cópia já existe, paro"; exit 1; }
for i in $(seq 1 1440); do [ -f $B/pesado.lock ] || break; sleep 30; done
echo "trava livre $(date -Is)"
[ -d $REPO ] || git -C $B/wt_fase_e2 worktree add --detach $REPO 238dcc85bfcdb087bc56b350f25f8be7994e5506 2>&1 | grep -v "Updating files"
echo "repo: $(git -C $REPO rev-parse HEAD)"
(cd $U && find . -type f -print0 | sort -z | xargs -0 sha256sum) > $E/sha_e5w_antes.txt
cp -r $U $C && cp -r $U $L
for d in $C $L; do (cd $d && sha256sum -c --quiet $E/sha_e5w_antes.txt) && echo "cópia $d: $(wc -l < $E/sha_e5w_antes.txt) OK"; done
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $S/sob_trava_e5y2.py > $E/rodar.log 2> $E/rodar.err; echo "cadeias rc=$?"; cat $E/tempo_memoria.json
(cd $U && sha256sum -c --quiet $E/sha_e5w_antes.txt) && echo "e5w depois: OK"
for d in $C $L; do echo "$d fora da declaração no e02: $(grep -c ',False$' $d/aberturas/e02_documentos_acoes.csv 2>/dev/null)"; done
cd $S; ROT=e5y2 bash rodar2.sh e5y_comparar $B/ff3_pacote_v2_25_e5w_controle $C $L $E/saidas; echo "comparar rc=$?"
ROT=e5y2 bash rodar2.sh e5y_extra $C $L $B/fase_e_20261214/e5x/saidas/m1_documentos.csv $E/saidas; echo "extra rc=$?"
echo "fim $(date -Is)"
