#!/bin/bash
# depois da revisão da E5y: E5z sobre o controle (para separar o efeito dos falsos positivos da ligada) e a segunda consulta sobre a ligada e o controle
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5z; cd $B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5z/scripts
for i in $(seq 1 1440); do [ -f $B/fase_e_20261214/e5y2/log_e5y_revisao_e5y2.txt ] && grep -q "\[conferir\] fim" $B/fase_e_20261214/e5y2/log_e5y_revisao_e5y2.txt && break; sleep 30; done
mkdir -p $E/saidas_controle $E/saidas2 $E/saidas2_controle
ROT=e5z_c bash rodar.sh e5z_consulta $B/ff3_pacote_v2_25_e5y2_controle $E/saidas_controle; echo "c1 $?"
ROT=e5z bash rodar.sh e5z_consulta2 $B/ff3_pacote_v2_25_e5y2 $E/saidas2; echo "l2 $?"
ROT=e5z_c bash rodar.sh e5z_consulta2 $B/ff3_pacote_v2_25_e5y2_controle $E/saidas2_controle; echo "c2 $?"
echo "fim $(date -Is)"
