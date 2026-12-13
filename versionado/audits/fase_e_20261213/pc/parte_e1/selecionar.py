"""E1, passo 2: dos candidatos do índice IPE, os documentos a baixar por janela (a ordem de leitura): fatos relevantes, comunicados, editais e
avisos cujo assunto fala de resultado do leilão, preço, relação de troca, consumação da incorporação, resgate, falência ou liquidação, de 12 meses
antes a 3 meses depois do último pregão; edital de OPA sem assunto entra sempre. Uso: python -I selecionar.py <candidatos_ipe.csv> <saida.csv>"""
import csv
import re
import sys
from datetime import date

FORTE = re.compile(r"resultado|leil[aã]o|conclus|rela[cç][aã]o de troca|pre[cç]o|consuma|efetiva|fechamento da|resgate|fal[eê]ncia|liquida|"
                   r"incorpora[cç][aã]o|edital|OPA|oferta p[uú]blica|cancelamento", re.I)
CATEG = re.compile(r"Fato Relevante|Comunicado|OPA - Edital|Aviso|Assembleia", re.I)


def main(entrada: str, saida: str) -> None:
    out = []
    for r in csv.DictReader(open(entrada, encoding="utf8")):
        u, e = date.fromisoformat(r["ultimo_pregao_b3"]), date.fromisoformat(r["data_entrega"])
        if not (-366 <= (e - u).days <= 95):
            continue
        texto = r["assunto"] + " " + r["tipo"]
        edital = r["categoria"].startswith("OPA - Edital")
        if edital or (CATEG.search(r["categoria"]) and FORTE.search(texto) and not r["categoria"].startswith("Assembleia")) or \
                (r["categoria"].startswith("Assembleia") and re.search(r"protocolo|incorpora", texto, re.I) and (e - u).days >= -200):
            num = re.search(r"numProtocolo=(\d+)", r["link"]).group(1)
            out.append(dict(r, nome=f"{r['data_entrega']}_{re.sub('[^a-z]', '', r['categoria'].lower())[:12]}_{num}"))
    vistos = set()
    unicos = [o for o in out if not (o["link"] in vistos or vistos.add(o["link"]))]
    with open(saida, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(unicos[0].keys()))
        w.writeheader()
        w.writerows(unicos)
    print(len(unicos), "documentos de", len({o["company_id"] for o in unicos}), "janelas")


if __name__ == "__main__":
    main(*sys.argv[1:3])
