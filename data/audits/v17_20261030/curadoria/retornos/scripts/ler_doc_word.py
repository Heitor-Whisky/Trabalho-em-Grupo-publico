"""Le texto de um .doc binario (dado nao confiavel) como bytes, sem abrir no Word. Uso: python -I -X utf8 ler_doc_word.py arquivo"""
import re, sys
b = open(sys.argv[1], "rb").read()
t = b.decode("cp1252", "ignore")
u = b.decode("utf-16-le", "ignore")
pick = max((t, u), key=lambda s: len(re.findall(r"[a-zA-ZÀ-ú]{4,} ", s)))
for m in re.findall(r"[0-9A-Za-zÀ-ú ,.;:()%$/\-–º°ª\"“”]{40,}", pick):
    print(m)
