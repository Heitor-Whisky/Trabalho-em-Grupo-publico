#!/bin/bash
E=/c/motor_execucoes/fase_e_20261214/e5v; S=/c/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5v/scripts
for i in $(seq 1 1440); do [ -f /c/motor_execucoes/pesado.lock ] || break; sleep 30; done
echo "trava livre $(date -Is)"
cd $S
for r in e5u e5p; do ROT=$r bash rodar.sh e5v_medir C:/motor_execucoes/ff3_pacote_v2_25_$r $r C:/motor_execucoes/fase_e_20261214/e5v/saidas; echo "medir $r rc=$?"; done
[ -f /c/motor_execucoes/pesado.lock ] && { echo "trava voltou, paro antes da leitura"; exit 0; }
echo "== procura 51710 / 57747"
for d in /c/motor_execucoes/fontes_e5u_20261220/fontes /c/motor_execucoes/fre_capital_20261207 /c/motor_execucoes/dfp_rad_e5t_20261220; do find "$d" \( -name "*51710*" -o -name "*57747*" \) 2>/dev/null; done | tee $E/achados.txt
PY=C:/Users/hcarr/anaconda3/envs/P314/python.exe
export PYTHONUTF8=1
$PY -I $S/ler_anexos.py C:/motor_execucoes/dfp_rad_e5t_20261220/53954.zip $E/leitura/dfp_53954 > $E/leitura_53954.txt 2>&1; echo "53954 rc=$?"
echo "fim $(date -Is)"
