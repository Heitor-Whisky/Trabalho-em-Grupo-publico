"""Controle da trava-mestra: nulo, positivo (v16.1 -> v16.2) e adulterações em cópia temporária. Só lê data/."""
import json, os, shutil, subprocess, sys
from pathlib import Path
import polars as pl
ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
W = Path(os.environ["TEMP"]) / "claude" / "trava_mestra"
A = ROOT / "data/exports/mestrado_didatico_v16_1_20261029"; B = ROOT / "data/exports/mestrado_didatico_v16_2_20261030"
D1 = ROOT / "data/audits/didatico_v16_1_20261029"; D2 = ROOT / "data/audits/didatico_v16_2_20261030"
FORM = ROOT / "data/audits/formacao_v16_2_20261030/linhas_alteradas_formacao_v16_2.csv"
PIT = ROOT / "data/audits/v16_2_20261030/diferencas_v16_2_v16_1_pit.csv"
cfgb = json.loads((B / "config_used.json").read_text("utf8"))
base_cols = pl.read_parquet_schema(B / "base_principal.parquet")
SUFFIX = ("_available_from", "_known_at_signal", "_cutoff_mark", "_routes", "_mixed_scope", "_components_consistent", "_admissible")
origin = {}
for f in cfgb["features"]:
    src = [f["source"]] + ([f["denominator"]] if f.get("denominator") else []) + list(f.get("dependencies") or [])
    src = list(dict.fromkeys(src))
    for c in [f["name"]] + [f["name"] + s for s in SUFFIX]:
        if c in base_cols: origin[c] = src
for c in base_cols:
    if c not in origin and "_winsor" not in c and c not in ("company_rows_main", "company_rows_common", "prior_eligible_formations", "company_id", "formation_date"):
        origin[c] = [c]
feats = {f["name"]: origin.get(f["name"], []) for f in cfgb["features"]}
for name, vs in cfgb["feature_sets"].items():
    origin["complete_" + name] = sorted({o for v in vs for o in feats.get(v, [])})
allv = sorted({o for v in feats.values() for o in v})
origin["escopo_equivalente_b3"] = allv
origin["revenue_growth_prior_base_assets_pct"] = ["revenue_ytd_same_doc_prior_year"]
history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"}, "company_rows_common": {"count": "rows", "where": "complete_" + cfgb["minimum_observation_scenarios"]["common_set"]},
           "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date", "where": "formation_eligible", "predecessors": cfgb["maturity_predecessors"]}}}
winsor = {"suffixes": {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}, "date_column": "signal_date", "source_date_column": "formation_date",
          "max_relative_change": 0.10, "exceptions": []}
scen = {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": {"observations": 5, "companies": 2}, "added": [], "removed": [], "exceptions": {}}
dic = {"file": "dicionario.parquet", "altered": [], "added": [], "removed": []}
table = {"file": "base_principal.parquet", "key": ["company_id", "formation_date"]}
causes = [
 {"name": "pit_v16_2", "source": {"kind": "long", "path": str(PIT), "key": ["company_id", "reference_date"], "column_field": "variable"}, "max_relative_change": 0.05},
 {"name": "formacao_v16_2", "source": {"kind": "list", "path": str(FORM), "key": ["company_id", "formation_date"], "columns_field": "colunas", "where": {"tabela": "painel_formacao.parquet"}}, "max_relative_change": 0.05},
 {"name": "linhagem_v16_2", "source": {"kind": "diff", "a": str(D1 / "metadados_v16_1.parquet"), "b": str(D2 / "metadados_v16_2.parquet"), "key": ["company_id", "reference_date"], "column_field": "variable"}, "max_relative_change": 0.05},
]
def config(name, **kw):
    c = {"labels": {"a": "v16.1", "b": "v16.2"}, "a": str(A), "b": str(B), "output": str(W / name), "table": table, "declared_columns": {"added": [], "removed": [], "type_changes": {}},
         "column_map": origin, "causes": causes, "row_causes": [], "winsorization": winsor, "history": history, "dictionary": dic, "scenarios": scen}
    c.update(kw)
    p = W / f"{name}.json"; p.write_text(json.dumps(c, ensure_ascii=False, indent=1), "utf8"); return p
def lock(p):
    r = subprocess.run([sys.executable, "-m", "marketdata.validation.delivery_lock", str(p)], cwd=ROOT, capture_output=True, text=True, encoding="utf8", errors="replace")
    return r
def show(tag, p):
    r = lock(p)
    print(f"== {tag}: exit {r.returncode}"); print(r.stdout[-700:]); 
    if r.returncode and not r.stdout: print(r.stderr[-1500:])
    return r
what = sys.argv[1] if len(sys.argv) > 1 else "all"
if what in ("all", "nulo"):
    show("nulo", config("nulo", labels={"a": "v16.2", "b": "v16.2-repetida"}, a=str(B), causes=[], null_test=True))
    j = json.loads((W / "nulo/trava_mestra.json").read_text("utf8"))
    print(json.dumps([{k: v for k, v in c.items() if k in ("checagem", "situacao", "total", "celulas_divergentes", "celulas_alteradas", "valores_sem_limite")} for c in j["checagens"]], ensure_ascii=False))
if what in ("all", "positivo"):
    show("positivo", config("positivo"))
    j = json.loads((W / "positivo/trava_mestra.json").read_text("utf8"))
    for c in j["checagens"]:
        print(json.dumps({k: v for k, v in c.items() if k not in ("descricao", "por_coluna", "declaradas")}, ensure_ascii=False)[:1800])
    print(j["causas_sem_celula"], j["fontes_das_causas"])
    mine = pl.read_csv(W / "positivo/trava_mestra_celulas.csv", infer_schema_length=0)
    old = pl.read_csv(D2 / "celulas_alteradas_v16_2.csv", infer_schema_length=0)
    k = ["company_id", "formation_date", "coluna"]
    print("mine", mine.height, "old", old.height, "so mine", mine.join(old, on=k, how="anti").height, "so old", old.join(mine, on=k, how="anti").height)
    m = mine.join(old, on=k); print("valores iguais", ((m["valor_a"].fill_null("") == m["v15_5"].fill_null("")) & (m["valor_b"].fill_null("") == m["v16"].fill_null(""))).sum())
    print(m.group_by("causa_right", "tipo", "causa").len().sort("causa_right", "causa"))
    print(pl.read_csv(W / "positivo/trava_mestra_limites.csv", infer_schema_length=0).select("arquivo", "variable", "signal_date", "coluna", "mudanca", "valor_a", "valor_b", "situacao").head(40))
