# -*- coding: utf-8 -*-
"""Confere no texto (textos/*.txt) a proporção de direitos por ação de cada evento dos corrigir (e de quem for pedido)."""
import re
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
E10 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos"
OUT = Path(__file__).resolve().parent
EV = pl.read_parquet(OUT / "v1_eventos.parquet")
P = pl.read_csv(E10 / "tabelas/proporcoes_avisos.csv", infer_schema_length=0).with_columns(pl.col("data_ex").str.to_date())
dec = sys.argv[1] if len(sys.argv) > 1 else "corrigir"
EV = EV.filter(pl.col("decisao") == dec)


def norm(t):
    return re.sub(r"\s+", " ", t)


def fmts(x):
    out = set()
    for v in (x, x * 100):
        for k in range(1, 13):
            s = f"{v:.{k}f}"
            s2 = s.rstrip("0").rstrip(".") if "." in s else s
            for z in (s, s2):
                if len(z.replace(".", "").lstrip("0")) >= 2:
                    out.add(z.replace(".", ","))
                    if "," not in z and "." not in z:
                        pass
    return out


rows = []
for e in EV.iter_rows(named=True):
    pr = P.filter((pl.col("company_id") == e["company_id"]) & (pl.col("data_ex") == e["data_ex"]))
    if not pr.height:
        rows.append({**{k: e[k] for k in ("company_id", "formation_date", "data_ex", "direito_e10")}, "achou": "SEM_LINHA_PROPORCAO"})
        continue
    r = pr.row(0, named=True)
    docs = [d for d in (r["documento"] or "").split(";") if d.strip()]
    txt = ""
    for d in docs:
        tp = (ROOT / d.strip()).with_suffix(".txt")
        tp = E10 / "textos" / tp.name
        if tp.exists():
            txt += "\n" + tp.read_text("utf8", errors="replace")
    t = norm(txt)
    prop = float(r["direitos_por_acao"]) if r["direitos_por_acao"] else None
    hits = []
    if prop:
        for f in sorted(fmts(prop), key=len, reverse=True):
            i = t.find(f)
            if i >= 0:
                # evita casar só um prefixo de número maior
                j = i + len(f)
                if j < len(t) and t[j].isdigit():
                    continue
                if i > 0 and (t[i - 1].isdigit()):
                    continue
                hits.append((f, t[max(0, i - 220): j + 160]))
                break
    # contexto de 'mesma espécie' / outra classe
    esp = [m.start() for m in re.finditer(r"(mesma esp[ée]cie|ordin[áa]rias e preferenciais|preferenciais e ordin[áa]rias|na propor[çc][ãa]o)", t, re.I)][:3]
    rows.append({**{k: e[k] for k in ("company_id", "formation_date", "data_ex", "direito_e10")}, "prop": prop, "status": r["status"],
                 "metodo": r["metodo"], "objeto": r["objeto"], "docs": "; ".join(Path(d).name for d in docs), "txt_len": len(t),
                 "achou": hits[0][0] if hits else None, "contexto": hits[0][1] if hits else None,
                 "especie": " || ".join(t[max(0, k - 150): k + 200] for k in esp), "outros_valores": r["outros_valores"]})
X = pl.DataFrame(rows, infer_schema_length=None)
X.write_parquet(OUT / f"v2_textos_{dec}.parquet")
for x in X.iter_rows(named=True):
    print("=" * 100)
    print(x["company_id"], x["formation_date"], x["data_ex"], x["direito_e10"], "prop", x.get("prop"), x.get("status"), "|", x.get("metodo"), "| obj", x.get("objeto"))
    print("docs:", x.get("docs"), "len", x.get("txt_len"), "| achou:", x.get("achou"))
    print("CTX:", x.get("contexto"))
    if x.get("outros_valores"):
        print("OUTROS:", x.get("outros_valores"))
    print("ESP:", (x.get("especie") or "")[:700])
