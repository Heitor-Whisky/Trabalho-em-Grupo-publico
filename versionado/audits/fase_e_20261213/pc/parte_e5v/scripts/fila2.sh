#!/bin/bash
E=/c/motor_execucoes/fase_e_20261214/e5v; S=/c/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5v/scripts
for i in $(seq 1 1440); do [ -f /c/motor_execucoes/pesado.lock ] || break; sleep 30; done
echo "trava livre $(date -Is)"
cd $S; ROT=ref bash rodar.sh e5v_refinar C:/motor_execucoes/fase_e_20261214/e5v/saidas; echo "refinar rc=$?"
[ -f /c/motor_execucoes/pesado.lock ] && { echo "trava voltou"; exit 0; }
for PY in C:/Users/hcarr/anaconda3/envs/P314/python.exe C:/Users/hcarr/anaconda3/python.exe; do echo "$PY: $($PY -I -c 'import importlib.util as u; print([m for m in ("pypdf","fitz","pdfplumber","pdfminer") if u.find_spec(m)])' 2>&1)"; done
which pdftotext 2>&1; ls /c/Users/hcarr/anaconda3/Library/bin/pdftotext* 2>&1
cd $E/leitura && unzip -o -q /c/motor_execucoes/dfp_rad_e5t_20261220/53954.zip 020842201512310401.dfp -d dfp_53954_bruto && cd dfp_53954_bruto && unzip -o -q 020842201512310401.dfp -d x && ls -la x && head -c 3000 x/AnexoTexto.xml | tr -s ' \n' ' ' ; echo; grep -o "<[A-Za-z]*>" x/AnexoDocumento.xml | sort | uniq -c | head -30
echo "fim $(date -Is)"
