# -*- coding: utf-8 -*-
"""Dados da amostra de 'manter': recálculo, texto da proporção (busca flexível), tratamento robusto do Yahoo."""
import datetime as dt
import json
import re
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
E10 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos"
SP = Path(__file__).resolve().parent
R = pl.read_csv(E10 / "reconstrucoes.csv", infer_schema_length=0).with_columns(pl.col("formation_date").str.to_date())
W = pl.read_parquet(SP / "v1_janelas.parquet")
EV = pl.read_parquet(SP / "v1_eventos.parquet")
Y4 = pl.read_parquet(SP / "v4_yahoo.parquet")
P = pl.read_csv(E10 / "tabelas/proporcoes_avisos.csv", infer_schema_length=0).with_columns(pl.col("data_ex").str.to_date())
SEL = [("TASA4", "2015-06-30"), ("JFEN3", "2024-03-31"), ("PMAM3", "2024-03-31"), ("PMAM3", "2024-06-30"), ("PMAM3", "2025-03-31"), ("PMAM3", "2025-12-31"),
       ("AZEV3", "2026-03-31"), ("RCSL4", "2015-12-31"), ("MNPR3", "2012-06-30"), ("GFSA3", "2026-03-31"), ("PDGR3", "2025-03-31"), ("PDGR3", "2025-06-30"),
       ("PDGR3", "2026-06-30"), ("VIVR3", "2018-06-30"), ("VIVR3", "2018-09-30"), ("VIVR3", "2024-03-31"), ("VIVR3", "2025-09-30"), ("VIVR3", "2025-12-31"),
       ("AMER3", "2024-03-31"), ("NEXP3", "2018-03-31"), ("RNEW3", "2020-12-31"), ("RNEW3", "2024-12-31"),
       ("GFSA3", "2016-12-31"), ("SEQL3", "2024-03-31"), ("TOKY3", "2024-09-30"), ("DXCO3", "2011-12-31"), ("ABEV3", "2014-03-31"), ("CSMG3", "2016-03-31"),
       ("KEPL3", "2014-06-30"), ("COCE5", "2025-06-30"), ("COCE5", "2024-09-30"), ("CGRA4", "2026-03-31"), ("ETER3", "2020-12-31"), ("JFEN3", "2025-06-30"),
       ("LUPA3", "2020-12-31"), ("RNEW3", "2022-06-30"), ("TASA4", "2015-03-31"), ("MULT3", "2016-12-31"), ("AMER3", "2019-06-30"), ("FLRY3", "2022-09-30"),
       ("INEP4", "2018-09-30")]


def flex(t, prop):
    for v in (prop, prop * 100):
        s = f"{v:.10f}".replace(".", "").lstrip("0")[:6]
        m = re.search(r"[\s\.,]?".join(s), t)
        if m:
            return t[max(0, m.start() - 160): m.end() + 120]
    return None


rows = []
for tk, fd in SEL:
    r = R.filter((pl.col("ticker") == tk) & (pl.col("formation_date") == dt.date.fromisoformat(fd)))
    assert r.height == 1, (tk, fd)
    r = r.row(0, named=True)
    k = (r["company_id"], r["formation_date"])
    w = W.filter((pl.col("company_id") == k[0]) & (pl.col("formation_date") == k[1])).row(0, named=True)
    evs = EV.filter((pl.col("company_id") == k[0]) & (pl.col("formation_date") == k[1])).to_dicts()
    ys = Y4.filter((pl.col("company_id") == k[0]) & (pl.col("formation_date") == k[1])).to_dicts()
    ev_out = []
    for e in evs:
        pr = P.filter((pl.col("company_id") == k[0]) & (pl.col("data_ex") == e["data_ex"]))
        ctx = None
        if pr.height and pr["direitos_por_acao"][0]:
            t = ""
            for d in (pr["documento"][0] or "").split(";"):
                d = d.strip()
                if d:
                    p = E10 / "textos" / (Path(d).stem + ".txt")
                    if p.exists():
                        t += " " + p.read_text("utf8", errors="replace")
            t = re.sub(r"\s+", " ", t)
            ctx = flex(t, float(pr["direitos_por_acao"][0])) if t else None
        ev_out.append({k2: (str(v) if isinstance(v, (dt.date,)) else v) for k2, v in e.items() if k2 in (
            "data_ex", "direito_e10", "dir_spec", "dir_data", "dir_close", "dir_qf_ult", "dir_negocios_ate_saida", "prop_aviso", "prop_status", "no_piso",
            "banda_pp", "tick_prop_vespera", "ruido_p95", "portao_ok", "yahoo_trat")} | {"texto": ctx})
    rows.append({"ticker": tk, "company_id": k[0], "formation_date": fd, "decisao": r["decisao"], "ramo": r["ramo"], "return_v9": float(r["return_v9"]) if r["return_v9"] else None,
                 "e10_rec": float(r["retorno_reconstruido"]) if r["retorno_reconstruido"] else None, "r_rec": w["r_rec"], "r_sem": w["r_sem"],
                 "inc": r["included_main_v9"], "so": r["excluida_so_por_retorno"], "falhas": r["condicoes_falhas"], "univ": w["univ_dir"], "outras": w["outras_quebras"],
                 "yahoo_robusto": [(str(y["data_ex"]), y["trat_robusto"], y["lg_m1p1"], y["v9_menos_b3sem"]) for y in ys], "eventos": ev_out,
                 "ps11": w["ps11"], "st11": w["st11"], "entry": str(w["entry"]), "exit": str(w["exit"])})
(SP / "v7_amostra.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str), "utf8")
for x in rows:
    print("==", x["ticker"], x["formation_date"], x["ramo"][:28], "v9", x["return_v9"], "rec", x["e10_rec"], x["r_rec"], "sem", x["r_sem"], "inc", x["inc"], "|", x["falhas"])
    print("   univ:", x["univ"], "| outras:", x["outras"], "| yahoo:", x["yahoo_robusto"])
    for e in x["eventos"]:
        print("   ev", e["data_ex"], e["direito_e10"], e["dir_spec"], e["dir_data"], e["dir_close"], "prop", e["prop_aviso"], e["prop_status"], "piso", e["no_piso"], "bd", e["banda_pp"], "port", e["portao_ok"])
        print("      txt:", (e["texto"] or "")[:260])
