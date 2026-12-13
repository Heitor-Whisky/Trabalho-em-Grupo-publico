"""E1 (fase E, 13/12/2026), passo 1: candidatos a documento da saída da bolsa, pelo índice IPE dos dados abertos da CVM já no PC.

Para cada janela de versionado/audits/deslistagem_20261208/fila_documentos.csv: os documentos IPE da companhia entregues de 24 meses antes a
4 meses depois do último pregão, cujas categoria, tipo, espécie ou assunto falam da saída (OPA, leilão, incorporação, relação de troca, fato
relevante, falência, liquidação, cancelamento de registro, resgate). Só lê os zips (dado não confiável); grava candidatos_ipe.csv.
Uso: python -I candidatos_ipe.py <fila_documentos.csv> <pasta_ipe> <saida.csv>
"""
import csv
import glob
import io
import re
import sys
import zipfile
from datetime import date

CHAVE = re.compile(r"OPA|oferta p[uú]blica|leil[aã]o|incorpora|rela[cç][aã]o de troca|fal[eê]ncia|liquida[cç]|cancelamento d[eo] registro|"
                   r"resgate|fechamento de capital|sa[ií]da do novo mercado|convers[aã]o de registro|laudo|fus[aã]o|combina[cç][aã]o", re.I)


def meses(d: date, n: int) -> date:
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, min(d.day, 28))


def main(fila: str, pasta: str, saida: str) -> None:
    janelas = list(csv.DictReader(open(fila, encoding="utf8")))
    alvo = {str(int(j["company_id"].split("_")[-1])): j for j in janelas}
    out = []
    for caminho in sorted(glob.glob(f"{pasta}/ipe_cia_aberta_*.zip")):
        z = zipfile.ZipFile(caminho)
        for nome in z.namelist():
            for r in csv.DictReader(io.TextIOWrapper(z.open(nome), encoding="latin-1"), delimiter=";"):
                cd = str(int(r["Codigo_CVM"] or 0))
                j = alvo.get(cd)
                if not j:
                    continue
                ult = date.fromisoformat(j["ultimo_pregao_b3"])
                try:
                    ent = date.fromisoformat(r["Data_Entrega"][:10])
                except ValueError:
                    continue
                if not (meses(ult, -24) <= ent <= meses(ult, 4)):
                    continue
                texto = " ".join(r[k] or "" for k in ("Categoria", "Tipo", "Especie", "Assunto"))
                if not (CHAVE.search(texto) or r["Categoria"].startswith("Fato Relevante")):
                    continue
                out.append({"company_id": j["company_id"], "simbolo_b3": j["simbolo_b3"], "ultimo_pregao_b3": j["ultimo_pregao_b3"],
                            "data_entrega": r["Data_Entrega"][:10], "data_referencia": r["Data_Referencia"][:10], "categoria": r["Categoria"],
                            "tipo": r["Tipo"], "especie": r["Especie"], "assunto": (r["Assunto"] or "").replace("\n", " ")[:300],
                            "versao": r["Versao"], "protocolo": r["Protocolo_Entrega"], "link": r["Link_Download"], "zip": caminho})
    out.sort(key=lambda x: (x["company_id"], x["data_entrega"]))
    with open(saida, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    vistos = {o["company_id"] for o in out}
    print(len(out), "candidatos;", len(vistos), "de", len(janelas), "janelas com algum")
    print("sem candidato:", [j["company_id"] + " " + j["simbolo_b3"] for j in janelas if j["company_id"] not in vistos])


if __name__ == "__main__":
    main(*sys.argv[1:4])
