"""E9n, passo 3 (python -I, só biblioteca padrão): para alguns documentos, as datas de fim (DT_FIM_EXERC) e o número de linhas do BPA e BPP
consolidados em cada cópia de zip, e o ativo total por data; também os documentos da companhia na data de referência pedida.
Uso: python -I e9n_3_versoes.py <saida.json> CD_CVM:ANO:DT_REFER ..."""
import csv, io, json, sys, zipfile
from pathlib import Path
RAIZ = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw")
PASTAS = [Path("C:/motor_execucoes/ff3_espelhos/round3_raw"), RAIZ / "cvm/itr", RAIZ / "cvm/dfp"] + sorted((RAIZ / "safras").glob("*/itr")) + sorted((RAIZ / "safras").glob("*/dfp"))
res = []
for alvo in sys.argv[2:]:
    cd, ano, ref = alvo.split(":")
    for p in PASTAS:
        for z in sorted(p.glob(f"*_cia_aberta_{ano}.zip")):
            with zipfile.ZipFile(z) as f:
                nomes = f.namelist()
                idx = [dict(r) for r in csv.DictReader(io.TextIOWrapper(f.open(f"{z.stem}.csv"), encoding="latin-1"), delimiter=";")
                       if r["CD_CVM"].lstrip("0") == cd and r["DT_REFER"] == ref] if f"{z.stem}.csv" in nomes else []
                conta = {}
                for n in nomes:
                    if "_BPA_con_" not in n and "_BPP_con_" not in n:
                        continue
                    for r in csv.DictReader(io.TextIOWrapper(f.open(n), encoding="latin-1"), delimiter=";"):
                        if r["CD_CVM"].lstrip("0") == cd and r["DT_REFER"] == ref:
                            k = f"v{r['VERSAO']} {r['DT_FIM_EXERC']} {r['ORDEM_EXERC']}"
                            c = conta.setdefault(k, {"linhas": 0, "ativo_total": None, "pl": None})
                            c["linhas"] += 1
                            if n.startswith(z.stem.split("_cia")[0]) and "_BPA_" in n and r["CD_CONTA"] == "1":
                                c["ativo_total"] = r["VL_CONTA"]
                            if "_BPP_" in n and r["CD_CONTA"] == "2.03":
                                c["pl"] = r["VL_CONTA"]
            if idx or conta:
                res.append({"alvo": alvo, "zip": str(z), "indice": [{k: d.get(k) for k in ("VERSAO", "ID_DOC", "DT_RECEB")} for d in idx], "blocos": conta})
Path(sys.argv[1]).write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
for r in res:
    print(r["alvo"], r["zip"][-60:], r["indice"]); [print("   ", k, v) for k, v in sorted(r["blocos"].items())]
