#!/bin/bash
# E5y, segunda tentativa: as cópias já existem (a primeira parou no e02 em 4 s, sem gravar dados); roda as cadeias com rad_conferencia e compara.
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5y; C=$B/ff3_pacote_v2_25_e5y_controle; L=$B/ff3_pacote_v2_25_e5y; U=$B/ff3_pacote_v2_25_e5w
S=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5y/scripts
for d in $C $L; do (cd $d && find dados -type f -print0 | sort -z | xargs -0 sha256sum) | diff -q - <(grep " \./dados/\| dados/" $E/sha_e5w_antes.txt | sed 's# \./dados/# dados/#') > /dev/null && echo "$d: dados iguais à _e5w" || echo "$d: dados DIFEREM"; done
for i in $(seq 1 1440); do [ -f $B/pesado.lock ] || break; sleep 30; done
echo "trava livre $(date -Is)"
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $S/sob_trava_e5y.py > $E/rodar_e5y_2.log 2> $E/rodar_e5y_2.err; echo "cadeias rc=$?"; cat $E/tempo_memoria.json
(cd $U && sha256sum -c --quiet $E/sha_e5w_antes.txt) && echo "e5w depois: OK"
for d in $C $L; do echo "$d fora da declaração no e02: $(grep -c ',False$' $d/aberturas/e02_documentos_acoes.csv 2>/dev/null)"; done
cd $S; ROT=e5y bash rodar.sh e5y_comparar $B/ff3_pacote_v2_25_e5w_controle $C $L $E/saidas; echo "comparar rc=$?"
ROT=e5y bash rodar.sh e5y_extra $C $L $B/fase_e_20261214/e5x/saidas/m1_documentos.csv $E/saidas; echo "extra rc=$?"
echo "fim $(date -Is)"
