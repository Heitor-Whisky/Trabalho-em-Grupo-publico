cd C:/motor_execucoes/wt_e9p_antes
export PYTHONPATH=C:/motor_execucoes/wt_e9p_antes PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE PYTHONHASHSEED=0 POLARS_MAX_THREADS=4 MARKETDATA_ROOT="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo" MARKETDATA_CONFIG="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/config.yaml"
E=C:/motor_execucoes/fase_e_20261214/e9p; P=C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc
echo "$(date +%H:%M:%S) inicio controles A" >> $E/log_rodadas.txt
C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata conferir --esperar --teto 4 $P/parte_e9p/scripts/e9p_1a_controles_A.py C:/motor_execucoes/wt_e9p_antes $P/parte_e9j/zips_documentos.json $E/controles_A > $E/log_controles_A.txt 2>&1
echo "$(date +%H:%M:%S) fim controles A: $(tail -1 $E/log_controles_A.txt)" >> $E/log_rodadas.txt
