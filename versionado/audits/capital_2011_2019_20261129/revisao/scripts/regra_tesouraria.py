"""The researcher's treasury rule (30/11/2026, "data de posicao") against the decision of every row of revisao_36.csv. Local files only; it changes nothing.
Rule: an act that states a dated position; else the document with the most recent position date; without a position date, the document delivered last;
always documents delivered up to the formation. Candidates: the latest ITR/DFP (reference date) and the latest FRE (DataUltimaAlteracao of its treasury row).
When only the FRE lacks a date there are two readings: A (explained to the researcher), the document delivered last; B, the one with a date wins.
Run with -I -X utf8: regra_tesouraria.py. Writes revisao/regra_tesouraria.csv. Rows whose decision rests on an act, or on another split basis, are in ACTS and BASIS."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datas_tesouraria_fre as dates  # noqa: E402

V = Path(__file__).resolve().parents[1]
D = V / "fontes"
REFUSED = {"22960", "69303", "27035", "78706"}
ACTS = {("020346", "2013-12-31"), ("020478", "2014-03-31"), ("020931", "2013-09-30"), ("020931", "2017-03-31"), ("020931", "2018-03-31")}  # the act states what is left
read = lambda p: list(csv.DictReader(p.open(encoding="utf8")))
listed = json.loads((D / "listagem.json").read_text("utf8"))
files = {r["sequencia"]: r for r in json.loads((D / "fontes.json").read_text("utf8"))}
table = {r["sequencia"]: r for r in read(V / "composicao_documentos.csv")}
triage = {(r["company_id"], r["f"]): r for r in read(V / "triagem_vizinhas.csv")}
num = lambda x: float(x) if x not in ("", None) else 0.0
out = []
for r in read(V.parent / "revisao_36.csv"):
    key, code, f = (r["company_id"], r["formacao"]), r["company_id"][-6:], r["formacao"]
    known = [d for d in listed if d["caso"] == code and d["entrega"][:10] <= f]
    fre = max((d for d in known if d["tipo_documento"] == "FRE"), key=lambda d: (d["entrega"], int(d["versao"])), default=None)
    latest = {}
    for d in known:
        if d["tipo_documento"] != "FRE":
            k = (d["referencia"], d["tipo_documento"])
            if k not in latest or (d["entrega"], int(d["versao"])) > (latest[k]["entrega"], int(latest[k]["versao"])):
                latest[k] = d
    st = latest[max(latest)] if latest else None
    item = {"company_id": key[0], "nome": r["nome"], "formacao": f, "na_lista_36": r["na_lista_36"], "mercado": r["complete_mercado"], "veredito": r["veredito"],
            "decidida": sum(num(r[f"certa_tesouraria_{c}"]) for c in ("ON", "PN", "PNA", "PNB")), "em_circulacao": sum(num(r[f"certa_em_circulacao_{c}"]) for c in ("ON", "PN", "PNA", "PNB"))}
    s = None
    if st and st["sequencia"] in table and st["sequencia"] not in REFUSED:
        t = table[st["sequencia"]]
        if t["q_ON_tesouraria"] != "" or t["q_PN_tesouraria"] != "":
            s = (num(t["q_ON_tesouraria"]) + num(t["q_PN_tesouraria"])) * (1000 if t["escala"] == "MIL" else 1)
    elif st and key in triage and triage[key]["s0"] == st["sequencia"] and triage[key]["s0_tes"] != "" and st["sequencia"] not in REFUSED:
        s = num(triage[key]["s0_tes"])
    e, when = None, ""
    if fre and fre["sequencia"] in files:
        t = table[fre["sequencia"]]
        if t["q_ON_tesouraria"] != "" or t["q_PN_tesouraria"] != "":
            e, when = num(t["q_ON_tesouraria"]) + num(t["q_PN_tesouraria"]), max(dates.line(fre["sequencia"]), default="")
    item |= {"itr": st and st["sequencia"], "itr_ref": st and st["referencia"], "itr_entrega": st and st["entrega"][:16], "itr_tes": s,
             "fre": fre and fre["sequencia"], "fre_entrega": fre and fre["entrega"][:16], "fre_data": when, "fre_tes": e}
    if not r["veredito"] or r["veredito"] == "sem_prova": state, a, b = "sem_prova", None, None
    elif (code, f) in ACTS: state, a, b = "ata", None, None
    elif fre and fre["sequencia"] not in files: state, a, b = "fre_nao_baixado", None, None
    elif s is None and e is None: state, a, b = "sem_dado", None, None
    elif s is None or e is None: state, a, b = "um_so", s if e is None else e, s if e is None else e
    elif when: state = "datados"; a = b = e if when > st["referencia"] else s
    else: state, a, b = "fre_sem_data", e if fre["entrega"] > st["entrega"] else s, s
    item |= {"situacao": state, "regra_A": a, "regra_B": b}
    out.append(item)
with (V / "regra_tesouraria.csv").open("w", encoding="utf8", newline="") as stream:
    w = csv.DictWriter(stream, list(out[0]))
    w.writeheader()
    w.writerows(out)
print(len(out), Counter((r["na_lista_36"], r["situacao"]) for r in out))
for label in ("regra_A", "regra_B"):
    L = [r for r in out if r[label] is not None and abs(r[label] - r["decidida"]) > 1000]
    print("==", label, "differs by more than 1,000 shares:", len(L))
    for r in L:
        effect = (r["decidida"] - r[label]) / r["em_circulacao"] if r["em_circulacao"] else 0
        print("  ", "36" if r["na_lista_36"] == "true" else "  ", "M" if r["mercado"] == "true" else "-", r["company_id"][-6:], r["formacao"], r["veredito"], "decided", r["decidida"], "rule", r[label], f"value {effect:+.3%}", "|", r["situacao"],
              "| ITR", r["itr"], r["itr_ref"], r["itr_tes"], (r["itr_entrega"] or "")[:10], "| FRE", r["fre"], r["fre_data"] or "no date", r["fre_tes"], (r["fre_entrega"] or "")[:10])
print("== not compared:", [(r["company_id"][-6:], r["formacao"], r["situacao"]) for r in out if r["situacao"] in ("sem_dado", "fre_nao_baixado", "sem_prova")])
