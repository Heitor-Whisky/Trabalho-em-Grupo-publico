#!/bin/bash
# E5y3: PR 127 head eb78f589 (variante D). Só a ligada, de cópia limpa da _e5w; o controle é o _e5y2_controle (a mudança do e02 está toda dentro do bloco da chave).
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5y3; U=$B/ff3_pacote_v2_25_e5w; C=$B/ff3_pacote_v2_25_e5y2_controle; L=$B/ff3_pacote_v2_25_e5y3
S=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5y/scripts; REPO=$B/ff3_fonte_20261213/repo_e5y_eb78
[ -e $L ] && { echo "cópia já existe, paro"; exit 1; }
for i in $(seq 1 1440); do [ -f $B/pesado.lock ] || break; sleep 30; done
echo "trava livre $(date -Is)"
[ -d $REPO ] || git -C $B/wt_fase_e2 worktree add --detach $REPO eb78f589 2>&1 | grep -v "Updating files"
echo "repo: $(git -C $REPO rev-parse HEAD)"
(cd $U && find . -type f -print0 | sort -z | xargs -0 sha256sum) > $E/sha_e5w_antes.txt
cp -r $U $L && (cd $L && sha256sum -c --quiet $E/sha_e5w_antes.txt) && echo "cópia $L: $(wc -l < $E/sha_e5w_antes.txt) OK"
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $S/sob_trava_e5y3.py > $E/rodar.log 2> $E/rodar.err; echo "cadeia rc=$?"; cat $E/tempo_memoria.json
(cd $U && sha256sum -c --quiet $E/sha_e5w_antes.txt) && echo "e5w depois: OK"
echo "$L fora da declaração no e02: $(grep -c ',False$' $L/aberturas/e02_documentos_acoes.csv 2>/dev/null)"
cd $S; ROT=e5y3 bash rodar3.sh e5y_comparar $B/ff3_pacote_v2_25_e5w_controle $C $L $E/saidas; echo "comparar rc=$?"
ROT=e5y3 bash rodar3.sh e5y_revisao $C $L $E/saidas; echo "revisao rc=$?"
echo "fim $(date -Is)"
