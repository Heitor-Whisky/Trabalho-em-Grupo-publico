"""E9j, diagnóstico: por que as linhas do zip não devolvem os controles da rodada5 no documento 110237 v1 (BR_CVM_000701, ITR 3T21).
Refaz o passo de prova de vintage.refreshed_controls só para esse documento e mostra as linhas que diferem.
Uso: python e9j_1b_diagnostico_110237.py <worktree 70cc903> <zip> <saida.csv>"""
import json, sys
from pathlib import Path
import polars as pl
import marketdata
assert Path(marketdata.__file__).resolve().parents[1] == Path('C:/motor_execucoes/wt_e9j_codigo').resolve(), marketdata.__file__  # PYTHONPATH no worktree do 70cc903
from marketdata.live import ingest, vintage
from marketdata.utils.paths import project_root, localizar_texto
c = pl.col
code, z, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
V = Path("C:/motor_execucoes/vivo_rodada5"); controls = V / "insumos/account_controls_reviewed_v12.parquet"; proj = project_root()
rules = vintage.curated_rules(code); ledger = vintage.applied_ledger(controls)
catalog = vintage.release_catalog(proj); catalog = catalog | {"rules": catalog["rules"] + vintage.first_version_rules(controls)}
pit = json.loads((V / "configs/run_pit.json").read_text("utf8"))
basic_config = json.loads(Path(localizar_texto(next(s["config"] for s in pit["stages"] if s["engine"] == "basic"), proj)).read_text("utf8"))
allowance = json.loads(Path(localizar_texto(pit["comparability_policy"], proj)).read_text("utf8"))["comparison_allowance"]
reference = ingest.load_reference(proj, {"BR_CVM_000701"})
frame = ingest.treat(z, "itr", 2021, reference, "2021-01-01", "2021-12-31").filter((c("document_id").cast(pl.String) == "110237") & (c("filing_version").cast(pl.Int64) == 1)).with_columns(c("document_id").cast(pl.String))
old = pl.read_parquet(controls)
v17 = [r for r in catalog["rules"] if r["rule_id"] not in {x["rule_id"] for x in rules}]
cur = ingest.accounting_controls(frame, catalog | {"rules": v17 + rules}, basic_config, allowance)
before = ingest.accounting_controls(frame, catalog | {"rules": v17 + ledger}, basic_config, allowance)
existing = old.filter(c("canonical_id").is_in(cur["canonical_id"].to_list())).sort("canonical_id")
b = before.select(old.columns).cast(old.schema).filter(c("canonical_id").is_in(existing["canonical_id"].to_list())).sort("canonical_id")
d = existing.join(b, on="canonical_id", how="full", coalesce=True, suffix="_zip").filter(
    ~((c("treatment_timeline") == c("treatment_timeline_zip")) & (c("raw_analytic_value") == c("raw_analytic_value_zip")) & (c("raw_quality_status") == c("raw_quality_status_zip"))).fill_null(False))
extra = before.filter(vintage.touched() & ~c("canonical_id").is_in(existing["canonical_id"].to_list()))
print("linhas do doc", frame.height, "nos controles", existing.height, "diferentes", d.height, "tocadas fora do arquivo", extra.height)
j = d.join(frame.select("canonical_id", "statement_type", "account_code", "consolidated", "start_date", "end_date", "exercise_order"), on="canonical_id", how="left")
j.write_csv(saida)
pl.Config.set_tbl_cols(14); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(160)
print(j.head(10))
print(extra.select("canonical_id", "statement_type", "account_code", "treatment_timeline").head(10) if extra.height else "")
