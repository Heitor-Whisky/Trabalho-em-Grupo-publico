"""Simulação independente (verificador E05): v2 x v3 = v2 - supersedes + regras propostas. Só lê o projeto."""
import json, sys
from pathlib import Path
import polars as pl

ROOT = Path(r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo")
sys.path.insert(0, str(ROOT))
from marketdata.services.accounting_controls import AccountingControls, EQUATIONS  # noqa

EV = ROOT / "data/audits/revisao_v11_20261004/evidencias/E05_cvc_padtec"
v2 = json.loads((ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json").read_text(encoding="utf8"))
prop = json.loads((EV / "regras_propostas.json").read_text(encoding="utf8"))
removed = {s["rule_id"] for s in prop["supersedes_rule_ids"]}
assert removed <= {r["rule_id"] for r in v2["rules"]}, "supersedes nao existe no v2"
v3 = {"schema_version": v2["schema_version"], "version": "verif", "rules": [r for r in v2["rules"] if r["rule_id"] not in removed] + prop["rules"]}
print("v2", len(v2["rules"]), "removidas", len(removed), "novas", len(prop["rules"]), "v3", len(v3["rules"]))
# seletores duplicados no v3
from collections import Counter
key = lambda r: json.dumps(r["match"], sort_keys=True, ensure_ascii=False)
dup = [k for k, n in Counter(key(r) for r in v3["rules"]).items() if n > 1]
print("seletores duplicados no v3:", len(dup))

RUN = json.loads((ROOT / "data/audits/v10f_20261002/run_pit_completo2.json").read_text(encoding="utf8"))
basic = next(s for s in RUN["stages"] if s["engine"] == "basic")
cfg = json.loads(Path(basic["config"]).read_text(encoding="utf8"))
policy = {"precision_evidence": cfg.get("precision_evidence", {}),
          "comparison_allowance": json.loads(Path(RUN["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"]}
RELEASED = sorted((ROOT / "data/research/round5/accounting_released").glob("*.parquet")) + [
    ROOT / "data/research/round12/accounting_released/dfp_2010.parquet", ROOT / "data/research/round13/accounting_released/itr_2026.parquet"]
CIDS = ["BR_CVM_023310", "BR_CVM_018414"]
codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1", "1.01", "1.02", "1.01.01", "1.01.02", "3.11.01", "3.11.02"})
frames = []
for p in RELEASED:
    f = pl.scan_parquet(p).filter(pl.col("company_id").is_in(CIDS) & pl.col("account_code").is_in(codes)).collect()
    if f.height:
        frames.append(f)
src = pl.concat(frames, how="diagonal_relaxed")
print("linhas fonte", src.height)
b = AccountingControls(v2, policy).transform(src)
a = AccountingControls(v3, policy).transform(src)


def lastq(df):
    return df.with_columns(pl.col("treatment_timeline").map_elements(lambda t: json.dumps(json.loads(t)[-1], ensure_ascii=False), return_dtype=pl.String).alias("last"))


B = {r["canonical_id"]: r for r in lastq(b["accounts"]).to_dicts()}
A = {r["canonical_id"]: r for r in lastq(a["accounts"]).to_dicts()}
changes = []
for cid, ra in A.items():
    la = json.loads(ra["last"]); lb = json.loads(B[cid]["last"])
    if (la["quality_status"], str(la["analytic_value"])) != (lb["quality_status"], str(lb["analytic_value"])):
        changes.append({"company": ra["company_id"][-6:], "doc": ra["document_id"], "esc": "C" if ra["consolidated"] else "I", "st": ra["statement_type"],
                        "conta": ra["account_code"], "ordem": ra["exercise_order"], "ini": ra["start_date"], "fim": ra["end_date"],
                        "v2": lb["quality_status"], "v2_val": lb["analytic_value"], "v3": la["quality_status"], "v3_val": la["analytic_value"],
                        "v3_rules": ",".join(la["applied_rule_ids"]), "v3_restr": ",".join(la["control_restrictions"]), "avail": la.get("available_date")})
ch = pl.DataFrame(changes)
pl.Config.set_tbl_rows(300); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(30); pl.Config.set_tbl_formatting("ASCII_MARKDOWN")
print("linhas que mudam:", ch.height)
print(ch.group_by(["company", "st", "conta", "v2", "v3"]).len().sort(["company", "conta"]))
# status v3 por companhia
st = pl.DataFrame([{"company": r["company_id"][-6:], "status": json.loads(r["last"])["quality_status"]} for r in A.values()])
print(st.group_by(["company", "status"]).len().sort(["company", "status"]))
stb = pl.DataFrame([{"company": r["company_id"][-6:], "status": json.loads(r["last"])["quality_status"]} for r in B.values()])
print(stb.group_by(["company", "status"]).len().sort(["company", "status"]))
# linhas-alvo das formacoes
T = [("023310", "112557", "C", "3.11", "ÚLTIMO", "2021-01-01"), ("023310", "114651", "C", "3.11", "ÚLTIMO", "2022-01-01"),
     ("023310", "119365", "C", "3.11", "ÚLTIMO", "2022-01-01"), ("023310", "119365", "C", "3.11", "PENÚLTIMO", "2021-01-01"),
     ("023310", "121454", "C", "3.11", "ÚLTIMO", "2022-01-01"), ("023310", "121454", "C", "3.11", "PENÚLTIMO", "2021-01-01"),
     ("023310", "124434", "C", "3.11", "ÚLTIMO", "2022-01-01"), ("018414", "145753", "C", "3.11", "ÚLTIMO", "2024-01-01"),
     ("018414", "145753", "C", "1", "PENÚLTIMO", None), ("018414", "154916", "C", "3.11", "ÚLTIMO", "2025-01-01"), ("018414", "154916", "C", "1", "PENÚLTIMO", None)]
for t in T:
    for r in A.values():
        if (r["company_id"][-6:], r["document_id"], "C" if r["consolidated"] else "I", r["account_code"], r["exercise_order"], r["start_date"]) == t:
            la = json.loads(r["last"]); lb = json.loads(B[r["canonical_id"]]["last"])
            print(t, "v2:", lb["quality_status"], "| v3:", la["quality_status"], la["analytic_value"], la.get("available_date"), la["applied_rule_ids"], la["control_restrictions"], la.get("control_warnings"))
# conflitos
print([k for k in a.keys()])
for k, v in a.items():
    if k != "accounts" and hasattr(v, "height"):
        print(k, v.height)
        if v.height and v.height < 60:
            print(v)

rest = []
for cid, r in A.items():
    la = json.loads(r["last"])
    if la["quality_status"] != "available":
        rest.append({"company": r["company_id"][-6:], "doc": r["document_id"], "esc": "C" if r["consolidated"] else "I", "st": r["statement_type"],
                     "conta": r["account_code"], "ordem": r["exercise_order"], "ini": r["start_date"], "fim": r["end_date"], "status": la["quality_status"][:20]})
rest = pl.DataFrame(rest)
print(rest.group_by(["company", "doc", "fim", "status"]).agg(pl.col("conta").unique().sort().str.join(","), pl.len()).sort(["company", "fim"]))
