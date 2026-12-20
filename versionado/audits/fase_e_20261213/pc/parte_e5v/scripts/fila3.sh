#!/bin/bash
E=/c/motor_execucoes/fase_e_20261214/e5v; S=/c/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5v/scripts
for i in $(seq 1 1440); do [ -f /c/motor_execucoes/pesado.lock ] || break; sleep 30; done
echo "trava livre $(date -Is)"
X=/c/motor_execucoes/fontes_e5u_20261220/fontes/recuperacoes_v213/composicao/xml/51710
grep -oE "<(QuantidadeAcao[A-Za-z]*|CodigoEscalaQuantidade|QuantidadeTotalAcaoTesouraria)>[^<]*" $X/020842201509300301__ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml
grep -oE "<(DataReferenciaDocumento|DataEntrega[A-Za-z]*|NumeroVersao[A-Za-z]*|CodigoTipoDocumento|DataRecebimento[A-Za-z]*|NumeroSequencialDocumento)>[^<]*" $X/020842201509300301__Documento.xml | head -12
cd $S; ROT=mg bash rodar.sh e5v_docs_magnesita C:/motor_execucoes/ff3_pacote_v2_25_e5u; echo "rc=$?"; cat $E/log_e5v_docs_magnesita_mg.txt
echo "fim $(date -Is)"
