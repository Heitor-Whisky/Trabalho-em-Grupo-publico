#!/bin/bash
# uso: e5_grep.sh arquivo.txt [regex]; marca contexto das notas sobre controladas e consolidação
f="$1"; shift
re="${1:-controlad[ao]s?[ ,.;:]|subsidi[aá]ria|constitu[ií]d[ao]|aquisi[cç][aã]o|consolida[cç][aã]o|investida}"
grep -n -i -E "$re" "$f" | grep -v -E "DFs Consolidadas|Controladora  |Atribu[ií]do a|^\s*[0-9]+:\s*[0-9]\.[0-9]" | cut -c1-210
