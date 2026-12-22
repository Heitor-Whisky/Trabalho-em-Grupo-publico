#!/bin/bash
# E5al: texto dos PDFs baixados (dados não confiáveis), com pdftotext, numa pasta fora do download. Uso: extrair.sh <pasta dos PDFs> <pasta texto>
mkdir -p "$2"; for f in "$1"/*.pdf; do pdftotext -enc UTF-8 -layout "$f" "$2/$(basename "$f" .pdf).txt"; done
