#!/bin/bash
# extrai PDFs dos pacotes e converte em texto UTF-8 (pdftotext; nada do pacote é executado)
cd /c/motor_execucoes/conferencia_t2_20261211
C:/Users/hcarr/anaconda3/envs/P314/python.exe -I scripts_leitura/extrair_pdfs.py rad rad_txt > /dev/null
for f in rad_txt/*/*.pdf; do t=${f%.pdf}.u8; [ -f "$t" ] || { pdftotext -layout "$f" - 2>/dev/null | iconv -f latin1 -t utf-8 > "$t"; }; done
