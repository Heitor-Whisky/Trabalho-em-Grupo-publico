# one step of the chain: bash passo.sh <name> <args...>; log in this folder, 10 GB limit, exit code kept
P="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"; E="$P/data/audits/base_capunica_20261204/execucao"
V="$P/data/audits/receita_apresentacao_20261129/publicacao_rodada3_20261201/vigiar.py"; PY=C:/Users/hcarr/anaconda3/envs/P314/python.exe
cd "$P"; export MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE PYTHONUTF8=1 PYTHONHASHSEED=0 POLARS_MAX_THREADS=2 PYTHONIOENCODING=utf-8; unset PYTHONPATH
n=$1; shift; echo "== $n start $(date -u +%T) UTC | free disk $(powershell.exe -NoProfile -Command '[math]::Round((Get-PSDrive C).Free/1e9,2)') GB"
$PY -I "$V" ${LIMITE:-10} "$E/$n.log" -- $PY "$@"; c=$?
echo "== $n end $(date -u +%T) UTC | exit $c | free disk $(powershell.exe -NoProfile -Command '[math]::Round((Get-PSDrive C).Free/1e9,2)') GB"; exit $c
