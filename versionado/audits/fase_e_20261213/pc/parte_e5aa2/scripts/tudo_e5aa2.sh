#!/bin/bash
# E5aa2 (head bdfbef29): copia a saída da _r29d (controle) e roda sob a trava: cadeia --desde e02, conferir e linhas.
B=C:/motor_execucoes; E=$B/fase_e_20261214/e5aa2; U=$B/ff3_pacote_v2_25_r29d; L=$B/ff3_pacote_v2_25_e5aa2; P=$B/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5aa2/scripts
[ -e $L ] && { echo "cópia já existe, paro"; exit 1; }
if (( $(df -BG --output=avail /c | tail -1 | tr -dc 0-9)< 12 )); then echo "PARADA: menos de 12 GB livres"; exit 3; fi
echo "repo: $(git -C $B/repo_e5aa2_bdfb rev-parse HEAD)"
(cd $U && find . -type f -print0 | sort -z | xargs -0 sha256sum) > $E/sha_r29d_antes.txt
cp -r $U $L && (cd $L && sha256sum -c --quiet $E/sha_r29d_antes.txt) && echo "cópia $L: $(wc -l < $E/sha_r29d_antes.txt) OK $(date -Is)"
export PYTHONHASHSEED=0 PYTHONUTF8=1 MKL_THREADING_LAYER=sequential MKL_CBWR=COMPATIBLE
C:/Users/hcarr/anaconda3/python.exe $P/sob_trava_e5aa2.py > $E/rodar.log 2> $E/rodar.err; echo "sob_trava rc=$?"; cat $E/tempo_memoria.json
(cd $U && sha256sum -c --quiet $E/sha_r29d_antes.txt) && echo "_r29d depois: OK"
echo "fora da declaração no e02: $(grep -c ',False$' $L/aberturas/e02_documentos_acoes.csv 2>/dev/null)"
echo "fim $(date -Is)"
