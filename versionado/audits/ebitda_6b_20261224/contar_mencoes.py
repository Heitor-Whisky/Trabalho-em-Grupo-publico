"""Quantos dos PDFs da lista falam em EBITDA (ou LAJIDA), pelo texto do pdftotext -tsv. Só conta: não lê valor nenhum.

Uso: python -I contar_mencoes.py --lista <documentos_dezembro.csv> --textos <textos_ebitda_6b.zip> --downloads <downloads.csv> [--avulsos <pasta de .tsv>]
"""
import argparse
import csv
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path

SIGLA = re.compile(rb"ebitda|lajida", re.I)


def tabela(caminho):
    with open(caminho, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def paginas(texto):
    """Páginas com a sigla (coluna page_num do -tsv); None quando o PDF não tem camada de texto."""
    linhas = [x.split(b"\t", 11) for x in texto.split(b"\n")[1:]]
    palavras = [x for x in linhas if len(x) == 12 and not x[11].startswith(b"###")]
    return len({x[1] for x in palavras if SIGLA.search(x[11])}) if palavras else None


def main():
    p = argparse.ArgumentParser()
    for n in ("lista", "textos", "downloads"):
        p.add_argument("--" + n, required=True)
    p.add_argument("--avulsos")
    args = p.parse_args()
    conta = {}
    with zipfile.ZipFile(args.textos) as z:
        for i in z.infolist():
            if i.filename.endswith(".tsv"):
                conta[Path(i.filename).stem] = paginas(z.read(i))
    for f in Path(args.avulsos).glob("*.tsv") if args.avulsos else []:
        conta[f.stem] = paginas(f.read_bytes())
    arquivo = {x["link"]: x["sha256"][:24] for x in tabela(args.downloads) if x["status"] == "ok"}
    fontes, exercicios, sem_texto = defaultdict(lambda: defaultdict(int)), defaultdict(int), defaultdict(bool)
    na_base = set()
    for x in tabela(args.lista):
        chave, r = (x["company_id"], x["reference_date"]), fontes[x["fonte"]]
        nome = arquivo.get(x["link"])
        n = conta.get(nome) if nome else None
        r["pdfs"] += 1
        r["sem_arquivo"] += nome is None
        r["sem_camada_de_texto"] += nome is not None and n is None
        r["com_mencao"] += bool(n)
        r["paginas_com_mencao"] += n or 0
        exercicios[chave] += n or 0
        sem_texto[chave] |= n is None
        if x["na_base"] == "true":
            na_base.add(chave)
    com = {k for k, n in exercicios.items() if n}
    duvida = {k for k in exercicios if k not in com and sem_texto[k]}
    print(json.dumps({"por_fonte": fontes, "exercicios": len(exercicios), "com_mencao": len(com), "com_mencao_na_amostra": len(com & na_base),
                      "sem_mencao": len(exercicios) - len(com) - len(duvida), "nao_da_para_saber_sem_texto": len(duvida)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
