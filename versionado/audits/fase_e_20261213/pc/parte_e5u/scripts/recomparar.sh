#!/bin/bash
E=/c/motor_execucoes/fase_e_20261214/e5u
for i in $(seq 1 1440); do [ -f /c/motor_execucoes/pesado.lock ] || break; sleep 30; done
echo "trava livre $(date -Is)"
cd /c/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5u/scripts
ROT=e5u bash rodar.sh e5u_comparar C:/motor_execucoes/ff3_pacote_v2_25_e5p C:/motor_execucoes/ff3_pacote_v2_25_e5u C:/motor_execucoes/fase_e_20261214/e5u/saidas
echo "comparar rc=$? $(date -Is)"
