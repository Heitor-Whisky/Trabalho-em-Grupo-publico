"""E1: busca no índice IPE por código CVM ou nome, num intervalo de datas de entrega, com assunto e protocolo. Só lê o índice.
Uso: python -I ipe_busca.py <pasta_ipe> <de> <ate> <codigo_ou_nome> [regex_assunto]"""
import csv
import io
import re
import sys
import zipfile
from pathlib import Path


def main(pasta, de, ate, quem, rx=""):
    alvo = re.compile(rx, re.I) if rx else None
    for ano in range(int(de[:4]), int(ate[:4]) + 1):
        p = Path(pasta) / f"ipe_cia_aberta_{ano}.zip"
        if not p.exists():
            continue
        z = zipfile.ZipFile(p)
        for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1"), delimiter=";"):
            if not (de <= r["Data_Entrega"] <= ate):
                continue
            if not (r["Codigo_CVM"].lstrip("0") == quem.lstrip("0") or (not quem.isdigit() and quem.lower() in r["Nome_Companhia"].lower())):
                continue
            texto = r["Categoria"] + " " + r["Tipo"] + " " + r["Assunto"]
            if alvo and not alvo.search(texto):
                continue
            prot = re.search(r"numProtocolo=(\d+)&numSequencia=(\d+)&numVersao=(\d+)", r["Link_Download"])
            print(r["Codigo_CVM"], r["Data_Entrega"], r["Nome_Companhia"][:25], "|", r["Categoria"][:20], "|", r["Assunto"][:100], "|",
                  "&".join(prot.groups()) if prot else r["Link_Download"])


if __name__ == "__main__":
    main(*sys.argv[1:])
