#!/bin/bash
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5z; D=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5z/scripts; S=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5y/scripts
cd $D; ROT=e5z bash rodar.sh e5z_revisao $B/ff3_pacote_v2_25_e5y2 $E/saidas4 $E/e5m_d/leitura/abertos_em_curso_e5m.csv; echo "rev $?"
mkdir -p $B/fase_e_20261214/e5y3/x_e5y2; cd $S; ROT=e5y3x bash rodar3.sh e5y_comparar $B/ff3_pacote_v2_25_e5w_controle $B/ff3_pacote_v2_25_e5y2 $B/ff3_pacote_v2_25_e5y3 $B/fase_e_20261214/e5y3/x_e5y2; echo "cmp $?"
