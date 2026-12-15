"""E9m, passo 1 (python -I, só biblioteca padrão; zips da CVM são dados não confiáveis, só leitura de CSV):
todas as linhas da companhia 003174 (CD_CVM 3174) nos BPA e BPP, consolidado e individual, com fim de exercício de 2009 a 2012,
contas 1, 1.01.01, 2.01.04, 2.02.01, 2.03, 2.03.09, em todos os ITR e DFP de 2010 a 2012 de todas as cópias de zip no PC, com a data de entrega
(DT_RECEB do índice). Uso: python -I e9m_1_zips.py <saida.csv>"""
import csv, hashlib, io, sys, zipfile
from pathlib import Path
RAIZ = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw")
PASTAS = [Path("C:/motor_execucoes/ff3_espelhos/round3_raw"), RAIZ / "cvm/itr", RAIZ / "cvm/dfp"] + sorted((RAIZ / "safras").glob("*/itr")) + sorted((RAIZ / "safras").glob("*/dfp"))
CONTAS = {"1", "1.01.01", "2.01.04", "2.02.01", "2.03", "2.03.09"}
out, vistos = [], set()
for p in PASTAS:
    for z in sorted(p.glob("*_cia_aberta_201[0-2].zip")):
        h = hashlib.sha256(z.read_bytes()).hexdigest()
        if h in vistos:
            continue
        vistos.add(h)
        with zipfile.ZipFile(z) as f:
            nomes = f.namelist()
            idx = {}
            if f"{z.stem}.csv" in nomes:
                for r in csv.DictReader(io.TextIOWrapper(f.open(f"{z.stem}.csv"), encoding="latin-1"), delimiter=";"):
                    if r["CD_CVM"].lstrip("0") == "3174":
                        idx[(r["DT_REFER"], r["VERSAO"])] = (r.get("ID_DOC"), r.get("DT_RECEB"), r.get("CATEG_DOC"))
            for n in nomes:
                if not any(t in n for t in ("_BPA_", "_BPP_")):
                    continue
                for r in csv.DictReader(io.TextIOWrapper(f.open(n), encoding="latin-1"), delimiter=";"):
                    if r["CD_CVM"].lstrip("0") != "3174" or r["CD_CONTA"] not in CONTAS or r["DT_FIM_EXERC"][:4] not in ("2009", "2010", "2011", "2012"):
                        continue
                    i = idx.get((r["DT_REFER"], r["VERSAO"]), (None, None, None))
                    out.append({"zip": z.name, "zip_sha256": h[:16], "arquivo": n, "escopo": "consolidado" if "_con_" in n else "individual", "DT_REFER": r["DT_REFER"],
                                "VERSAO": r["VERSAO"], "ID_DOC": i[0], "DT_RECEB": i[1], "ORDEM_EXERC": r["ORDEM_EXERC"], "DT_FIM_EXERC": r["DT_FIM_EXERC"],
                                "CD_CONTA": r["CD_CONTA"], "DS_CONTA": r["DS_CONTA"], "VL_CONTA": r["VL_CONTA"], "ESCALA_MOEDA": r["ESCALA_MOEDA"], "DENOM_CIA": r["DENOM_CIA"]})
with open(sys.argv[1], "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len(out), "linhas de", len(vistos), "zips distintos")
