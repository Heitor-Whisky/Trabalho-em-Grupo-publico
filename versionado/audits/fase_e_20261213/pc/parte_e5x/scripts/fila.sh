#!/bin/bash
for i in $(seq 1 1440); do [ -f /c/motor_execucoes/pesado.lock ] || break; sleep 30; done
cd /c/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5x/scripts
ROT=controle bash rodar.sh e5x_consulta C:/motor_execucoes/ff3_pacote_v2_25_e5w_controle C:/motor_execucoes/fase_e_20261214/e5x/saidas; echo "rc=$?"
