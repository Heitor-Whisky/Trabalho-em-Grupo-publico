#!/bin/bash
# E5z: espera a E5y terminar (linha "fim" no tudo.log), escolhe a ligada da E5y se a cadeia passou, senão a _e5w, e roda a consulta pelo conferir (espera a trava).
B=C:/motor_execucoes; Y=$B/fase_e_20261214/e5y2/tudo.log
for i in $(seq 1 2880); do grep -q "^fim " $Y 2>/dev/null && break; sleep 30; done
if grep -q "cadeias rc=0" $Y; then P=$B/ff3_pacote_v2_25_e5y2; else P=$B/ff3_pacote_v2_25_e5w; fi
echo "pacote: $P ($(date -Is))"
cd $B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5z/scripts; ROT=e5z bash rodar.sh e5z_consulta $P $B/fase_e_20261214/e5z/saidas; echo "consulta rc=$? $(date -Is)"
