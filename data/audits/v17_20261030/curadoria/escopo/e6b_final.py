"""Casos 1 a 3 e 6: simulação com a versão mais recente conhecida no corte do primeiro consumidor e só as demonstrações necessárias; confere regressões em toda a janela.
Uso: python e6b_final.py caso [caso ...]. Saída: simf_<caso>.json."""
from sim import *

# caso: company, [(ref, version id or None, statements)], evidence date, [(pen doc, statements)], first consumer ref, last ref to look at
DFC = ("DFC_MI", "DFC_MD")
F = {
    "altona": ("BR_CVM_005380", [("72701",), ("73391",)], "2018-07-27", []),
    "locamerica": ("BR_CVM_022691", [("65995",), ("64636",)], "2017-07-24", [("73882", ("DRE", "DFC_MI", "DVA", "DRA"))]),
    "locamerica_sem73882": ("BR_CVM_022691", [("65995",), ("64636",)], "2017-07-24", []),
    "mills": ("BR_CVM_022012", [("81207",), ("83063",)], "2019-08-13", []),
    "boa_safra": ("BR_CVM_025704", [("113253",), ("115318",)], "2022-08-15", []),
    "ccx": ("BR_CVM_020184", [("15591",), ("17525",)], "2012-08-13", []),
    "ccx_fy": ("BR_CVM_020184", [("15591",)], "2012-08-13", []),
    "sabesp": ("BR_CVM_014443", [("124536",), ("126363",), ("130075",)], "2023-11-09", []),
    "sabesp_fy": ("BR_CVM_014443", [("124536",)], "2023-11-09", []),
    "petz": ("BR_CVM_025089", [("102758",), ("103714",), ("107409",)], "2021-11-08", []),
    "petz_fy": ("BR_CVM_025089", [("102758",)], "2021-11-08", []),
    "smiles": ("BR_CVM_023140", [("34321",), ("36761",), ("40011",)], "2014-10-30", []),
    "smiles_fy": ("BR_CVM_023140", [("34321",)], "2014-10-30", []),
    "telebras": ("BR_CVM_011258", [("24826",), ("27702",)], "2013-08-14", []),
    "tres_tentos": ("BR_CVM_025950", [("111851",), ("114335",)], "2022-08-11", []),
    "altona_fy": ("BR_CVM_005380", [("72701",)], "2018-07-27", []),
    "mills_fy": ("BR_CVM_022012", [("81207",)], "2019-08-13", []),
    "boa_safra_fy": ("BR_CVM_025704", [("113253",)], "2022-08-15", []),
    "tres_tentos_fy": ("BR_CVM_025950", [("111851",)], "2022-08-11", []),
    "telebras_fy": ("BR_CVM_011258", [("24826",)], "2013-08-14", []),
    "meliuz": ("BR_CVM_025232", [("96796",)], "2020-11-16", []),
}
TAIL = 8
for name in sys.argv[1:]:
    c, ult, ev, pen = F[name]
    rows, docs = load(c)
    K = {d["document_id"]: d for d in docs}
    ents = [entry(c, K[u[0]]["document_key"], flow_windows(rows, u[0], "ÚLTIMO", DFC), ev) for u in ult]
    for doc, sts in pen:
        ents.append(entry(c, K[doc]["document_key"], flow_windows(rows, doc, "PENÚLTIMO", sts), K[doc]["filing_date"]))
    last = max(K[u[0]]["reference_date"] for u in ult)
    refs = sorted({d["reference_date"] for d in docs if d["reference_date"] > last})[:TAIL]
    print("=====", name, [(e["document_key"].split("|", 1)[1], [(w["start_date"], w["end_date"], w["statements"]) for w in e["restricted_windows"]]) for e in ents])
    a, b = compare(rows, docs, ents, refs)
    for ref in refs:
        for v in VARS:
            if a[ref][v] is not None and a[ref][v] != b[ref][v]:
                print("   ALTERA", ref, v, a[ref][v], "->", b[ref][v], b[ref][v + "|r"])
    (OUT / f"simf_{name}.json").write_text(json.dumps({"entradas": ents, "antes": a, "depois": b}, ensure_ascii=False, indent=1, default=str), encoding="utf8")
