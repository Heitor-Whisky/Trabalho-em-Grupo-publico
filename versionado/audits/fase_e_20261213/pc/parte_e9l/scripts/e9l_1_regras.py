"""E9l, passo 1: as regras MECHANICAL_ZERO_ que não são do zero desmentido (_CONTRADICTED_), nas regras curadas do master (49c129a) e nos
controles do estado C da E9k (account_controls refeitos, sha256 19c0a0dc...). Conta regras, documentos e companhias por prefixo; as companhias
com linha marcada nos controles formam, somadas às 33 da E9i, o conjunto da E9l.
Uso: python e9l_1_regras.py <worktree 49c129a> <controles> <e9h_linhas.csv da E9i> <saida>"""
import hashlib, json, re, subprocess, sys
from collections import defaultdict
from pathlib import Path
import polars as pl
c = pl.col
wt, controles, e9i, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
assert subprocess.run(["git", "-C", str(wt), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.startswith("49c129a")
sha = hashlib.sha256(controles.read_bytes()).hexdigest(); assert sha.startswith("19c0a0dc"), sha
prefixo = lambda rid: re.match(r"(MECHANICAL_[A-Z_]+?_)(?=\d|[0-9a-f]{6})", rid).group(1) if re.match(r"(MECHANICAL_[A-Z_]+?_)(?=\d)", rid) else rid.rsplit("_", 2)[0] + "_"
regras = json.loads((wt / "versionado/live/regras_curadas.json").read_text("utf8"))["rules"]
cat = defaultdict(lambda: {"regras": 0, "documentos": set(), "companhias": set()})
for r in regras:
    rid = r["rule_id"]
    if not rid.startswith("MECHANICAL_"):
        continue
    p = prefixo(rid); m = r["match"]
    cat[p]["regras"] += 1; cat[p]["documentos"].add(f"{m['document_id']}|{m['filing_version']}"); cat[p]["companhias"].add(m["company_id"])
res = {"commit": "49c129a", "controles_sha256": sha,
       "regras_curadas": {p: {"regras": v["regras"], "documentos": len(v["documentos"]), "companhias": len(v["companhias"])} for p, v in sorted(cat.items())}}
ct = (pl.scan_parquet(controles).filter(c("treatment_timeline").str.contains("MECHANICAL_ZERO_"))
      .select("canonical_id", "company_id", "treatment_timeline").collect())
linhas = []
for x in ct.iter_rows(named=True):
    ids = set()
    for passo in json.loads(x["treatment_timeline"]):
        ids.update(i for i in (passo.get("applied_rule_ids") or []) if str(i).startswith("MECHANICAL_ZERO_"))
    for i in sorted(ids):
        linhas.append({"canonical_id": x["canonical_id"], "company_id": x["company_id"], "rule_id": i, "prefixo": prefixo(i)})
lc = pl.DataFrame(linhas)
lc.write_csv(saida / "linhas_marcadas_por_prefixo.csv")
res["controles"] = {p: {"linhas": n, "regras": r_, "companhias": k} for p, n, r_, k in
                    lc.group_by("prefixo").agg(pl.len(), c("rule_id").n_unique(), c("company_id").n_unique()).sort("prefixo").iter_rows()}
antigas = lc.filter(~c("prefixo").str.contains("CONTRADICTED"))
comp_e9i = set(pl.read_csv(e9i, infer_schema_length=0)["company_id"].unique().to_list())
comp_antigas = set(antigas["company_id"].unique().to_list())
conjunto = sorted(comp_e9i | comp_antigas)
res["prefixos_antigos"] = sorted(antigas["prefixo"].unique().to_list())
res["companhias"] = {"e9i": len(comp_e9i), "com_marca_antiga": len(comp_antigas), "com_marca_antiga_fora_da_e9i": len(comp_antigas - comp_e9i), "conjunto_e9l": len(conjunto)}
res["por_companhia_prefixo"] = {f"{a}|{b}": n for a, b, n in antigas.group_by("company_id", "prefixo").len().sort("company_id", "prefixo").iter_rows()}
(saida / "companhias_e9l.txt").write_text(",".join(conjunto), "utf8")
(saida / "regras_antigas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
print(json.dumps({k: v for k, v in res.items() if k != "por_companhia_prefixo"}, ensure_ascii=False, indent=1))
