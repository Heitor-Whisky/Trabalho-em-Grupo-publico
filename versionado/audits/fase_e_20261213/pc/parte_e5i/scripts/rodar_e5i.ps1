# E5i sobre a r3: a pasta ff3_v2_25 já está fixada no disco e não é devolvida aqui (só depois de perguntar ao tópico da FF3).
$env:PYTHONHASHSEED = "0"; $env:MKL_THREADING_LAYER = "sequential"; $env:MKL_CBWR = "COMPATIBLE"
& "C:/Users/hcarr/anaconda3/python.exe" "C:/motor_execucoes/fase_e_20261214/e5i/r3/sob_trava_e5i.py"
"sob_trava saida $LASTEXITCODE $(Get-Date -Format s)"
"FIM"
