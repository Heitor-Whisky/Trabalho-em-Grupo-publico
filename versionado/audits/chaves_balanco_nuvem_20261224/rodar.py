"""python rodar.py <estado> <pit|restated> <todas|companhias por vírgula> <processos> [pasta]: estado A = as três etapas; os outros só a current, com a legacy e a basic de A."""
from comum import *
import polars as pl
from concurrent.futures import ProcessPoolExecutor
from marketdata.services import derived_regeneration as R
from marketdata.services.analytical_export import integrate_analytical
from marketdata.services.bounded_pool import run_bounded
def main():
    e, v, quais, n = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); s = SUF[v]
    base = Path(sys.argv[5]) if len(sys.argv) > 5 else OUT
    pasta = base / f"{e}_{v}"; cf = pasta / "configs"; cf.mkdir(parents=True, exist_ok=True)
    run = {k: tr(x) for k, x in json.loads((AN / f"configs/run_{v}_v17.json").read_text("utf8")).items()}
    comp = sorted(pl.read_parquet(run["selection"])["company_id"].to_list()) if quais == "todas" else sorted(quais.split(","))
    sel = pasta / "selecao.parquet"; pl.DataFrame({"company_id": comp}).write_parquet(sel)
    run |= {"output": str(pasta / "reg"), "selection": str(sel), "workers": n}
    run["integration"] = {k: tr(x) for k, x in run["integration"].items()} | {"workers": min(n, 3), "memory_budget_gb": 10}
    for st in run["stages"]:
        cfg = {k: tr(x) for k, x in json.loads(Path(tr(st["config"])).read_text("utf8")).items()}
        st["accounts"] = tr(st["accounts"])
        if st["name"] == "current":
            cfg["dictionary"] = str(OUT / f"dic_{e}.json"); st["accounts"] = str(OUT / f"current_{e}{s}.parquet")
        d = cf / f"{st['name']}.json"; d.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), "utf8"); st["config"] = str(d)
    rc = cf / "run.json"; rc.write_text(json.dumps(run, ensure_ascii=False, indent=1), "utf8")
    if e == "A": R.regenerate(rc); return
    A = base / f"A_{v}" / "reg"; st = next(x for x in run["stages"] if x["name"] == "current")
    cfg = json.loads((A / "current_config.json").read_text("utf8")) | {"dictionary": str(OUT / f"dic_{e}.json"), "output": str(pasta / "reg/current")}
    reg = pasta / "reg"; (reg / "current/companies").mkdir(parents=True, exist_ok=True)
    ac = reg / "current_config.json"; ac.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), "utf8")
    todo = [(c, reg / "current/companies" / f"{c}.parquet") for c in comp if not (reg / "current/companies" / f"{c}.parquet").exists()]
    todo, _, _ = R._schedule({}, "current", st["accounts"], todo)
    tasks = [(st["engine"], ac, st["accounts"], run["documents"], c, str(d), "x", str(A / "legacy/companies" / f"{c}.parquet")) for c, d in todo]
    with ProcessPoolExecutor(max_workers=n) as ex:
        for i, (_, (c, r)) in enumerate(run_bounded(ex, R._company_partition, tasks), 1):
            if i % 20 == 0 or i == len(tasks): print(e, v, i, "/", len(tasks), c, r["seconds"], r["process_peak_gb"], flush=True)
    full = {}
    for nome, orig in (("current", reg / "current/companies"), ("basic", A / "basic/companies")):
        full[nome] = reg / f"{nome}_full.parquet"
        pl.concat([pl.scan_parquet(orig / f"{c}.parquet") for c in comp], how="diagonal_relaxed").sink_parquet(full[nome], compression="zstd", row_group_size=2048, data_page_size=2**20)
    ig = run["integration"]
    print(integrate_analytical(full["current"], {"round7": full["basic"]}, reg / "analytical_long.parquet", reg / "analytical_wide.parquet", ig["dependency_contract"], workers=ig["workers"],
        executor=ProcessPoolExecutor, memory_budget_gb=ig["memory_budget_gb"], memory_factor=2.0, company_sources={"current": reg / "current/companies", "round7": A / "basic/companies"})["rows"])
    for f in full.values(): f.unlink()
if __name__ == "__main__":
    import multiprocessing; multiprocessing.set_start_method("spawn")  # com fork o polars trava; no Windows já é spawn
    main()
