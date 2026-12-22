cd /c/motor_execucoes/fase_e_20261214/e5at
# espera a _r47 sair do processo antes de pedir a trava, para não pegar a vez entre a cadeia e o conferir dela
while ! grep -q "^FIM" /c/motor_execucoes/ff3_2_25_r47/esperar_e_rodar.log; do sleep 60; done
echo "r47 FIM visto $(date -Is)"
PYTHONHASHSEED=0 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE PYTHONUTF8=1 POLARS_MAX_THREADS=4 C:/Users/hcarr/anaconda3/python.exe sob_trava_e5at.py
echo "sob_trava saída $? $(date -Is)"
