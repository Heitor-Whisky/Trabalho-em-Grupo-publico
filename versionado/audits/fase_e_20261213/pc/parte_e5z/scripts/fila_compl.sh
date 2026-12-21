#!/bin/bash
# espera a E5y3 terminar (tudo.log com "fim"), depois roda o complemento da E5z e o E5m dos abertos em curso sobre a ligada E5y2 (controle como referência)
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5z; D=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5z/scripts; M=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5m/scripts
until grep -q "^fim " $B/fase_e_20261214/e5y3/tudo.log 2>/dev/null; do sleep 30; done
cd $D; ROT=e5z bash rodar.sh e5z_complemento $B/ff3_pacote_v2_25_e5y2 $E/saidas3; echo "compl $?" >> $E/fila_compl.log
mkdir -p $E/e5m_d/leitura; cp $M/e5m_abertos_em_curso.py $D/e5m_abertos_em_curso_copia.py
ROT=e5z bash rodar.sh e5m_abertos_em_curso_copia $B/ff3_pacote_v2_25_e5y2_controle $B/ff3_pacote_v2_25_e5y2 $E/e5m_d; echo "e5m $?" >> $E/fila_compl.log
echo "fim $(date -Is)" >> $E/fila_compl.log
