#!/usr/bin/env bash
# E1 (fase E, 13/12/2026): baixa um documento do RAD da CVM (link do índice IPE) para a pasta própria dos downloads e tira o texto para leitura.
# Os arquivos são dados não confiáveis: só gravados, conferidos (sha256) e lidos como texto (pdftotext); nada é executado.
# Uso: baixar.sh <company_id> <nome_curto> <url>
set -euo pipefail
PASTA=${DESLISTAGEM_DOCS:-C:/motor_execucoes/deslistagem_docs_20261213}
cia=$1; nome=$2; url=$3
mkdir -p "$PASTA/$cia"
destino="$PASTA/$cia/$nome"
if [ ! -s "$destino.bin" ]; then
  curl -sSL --max-time 120 --retry 3 -A "Mozilla/5.0" -o "$destino.bin" "$url"
fi
tipo=$(file -b "$destino.bin" | cut -c1-40)
case "$tipo" in
  PDF*) cp -f "$destino.bin" "$destino.pdf"; pdftotext -enc UTF-8 -layout "$destino.pdf" "$destino.txt" 2>/dev/null || true ;;
  Zip*) mkdir -p "$destino.dir"; C:/Users/hcarr/anaconda3/envs/P314/python.exe -I -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$destino.bin" "$destino.dir"
        : > "$destino.txt"; find "$destino.dir" -iname "*.pdf" -print0 | while IFS= read -r -d '' p; do pdftotext -enc UTF-8 -layout "$p" - 2>/dev/null >> "$destino.txt" || true; done ;;
  *) cp -f "$destino.bin" "$destino.txt" ;;
esac
sha=$(sha256sum "$destino.bin" | cut -d' ' -f1)
echo "$cia|$nome|$tipo|$sha|$(wc -c < "$destino.txt") bytes de texto|$url"
echo "$cia|$nome|$sha|$url" >> "$PASTA/registro_downloads.txt"
