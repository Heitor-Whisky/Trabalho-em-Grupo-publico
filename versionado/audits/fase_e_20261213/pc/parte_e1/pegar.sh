#!/bin/bash
# pegar.sh cia nome prot&seq&ver  -> baixa um documento IPE pela regra de baixar.sh
IFS='&' read -r P S V <<< "$3"
U="https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=$P&numSequencia=$S&numVersao=$V"
bash C:/motor_execucoes/wt_fase_e/versionado/audits/fase_e_20261213/pc/parte_e1/baixar.sh "$1" "$2_$P" "$U" | cut -c1-110
