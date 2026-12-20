# espera a trava pesada de outro tópico sair (até 12 h) antes de preparar as cópias; a cadeia toma a trava pelo uma_por_vez
L=C:/motor_execucoes/pesado.lock
for i in $(seq 1 360); do [ -e $L ] || break; sleep 120; done
[ -e $L ] && { echo "trava ainda ocupada"; exit 1; }
echo "trava livre $(date -Is)"
bash C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5u/scripts/tudo.sh
echo "fim $(date -Is)"
