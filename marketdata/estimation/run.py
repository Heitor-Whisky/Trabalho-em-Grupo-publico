"""``python -m marketdata estimate <config.json> [--output <folder>]`` (v16, phase 3): the estimation of a frozen base in one command,
in place of the chain of scripts estimar.py (v11) ... estimar_v15_5.py, comparar_mesma_amostra_v12.py and analises_v15_5.py.

Run with MKL_THREADING_LAYER=sequential (without it numpy's lstsq aborts in this Windows environment; it must be set before numpy loads).
Configuration (paths relative to the configuration file; example: examples/estimate_v16_2.json):
- base: folder of a prepare-estimation delivery (reads base_principal.parquet only); output: folder of the results;
- stages: any of grade, mesma_amostra, analises (default: the three, in this order); analises reads the grid of this run or, without the
  grade stage, the folder in analyses.grid_dir;
- grid: samples (name -> flag column or null; a flag the base does not have stops the run), dependent (name -> column), sets (name ->
  regressors), minimums, test_start, w25 and variants (mesmas_linhas_mercado, bm_com_pl_negativo, convencao_ff3: earlier base, limiares:
  name -> formation panel, ln_bm, limites_no_conjunto); optional keys of v17: top of grid.py;
- same_sample: samples, dependent, pairs, minimums, modes (the sets and test_start of the grid) and, optional (v17), cw_date_mean;
- analyses: main (amostra, winsorizacao, variante, dependente), sets, seed, replicas, fe_bootstrap, raw_return and vif_periods; optional
  keys of v17: top of analyses.py.
Outputs: <output>/grade, <output>/mesma_amostra, <output>/analises and <output>/manifest.json (sha256 of the base, of the configuration
with LF line endings, of the code of the package and of every output). The folder is written as <output>.partial and published at the
end; an existing output is refused.
"""
import json
from pathlib import Path

import pandas as pd

from marketdata.estimation import analyses, same_sample
from marketdata.estimation.core import sample_rows
from marketdata.estimation.grid import Grid
from marketdata.estimation.models import KNOWN_DATE
from marketdata.utils.code_identity import code_identity
from marketdata.utils.files import begin_output, compute_file_sha256, compute_text_sha256, publish_output
from marketdata.utils.paths import localizar

STAGES = ("grade", "mesma_amostra", "analises")
POPULATION_COLUMNS = ["company_id", "formation_date", "formation_eligible", "market_value", "bm", "bm_known_at_signal",
                      "bm_components_consistent", "bm_mixed_scope", "mom_12_1", "beta_capm"]


def load(config_path, output=None):
    config_path = Path(config_path).resolve()
    cfg = json.loads(config_path.read_text("utf8"))
    resolve = lambda p: (config_path.parent / p).resolve()
    cfg["base"] = resolve(cfg["base"])
    cfg["output"] = Path(output).resolve() if output else resolve(cfg["output"])
    variants = cfg["grid"].get("variants") or {}
    if variants.get("convencao_ff3"):
        variants["convencao_ff3"] = resolve(variants["convencao_ff3"])
    variants["limiares"] = {k: resolve(v) for k, v in (variants.get("limiares") or {}).items()}
    if (cfg.get("analyses") or {}).get("grid_dir"):
        cfg["analyses"]["grid_dir"] = resolve(cfg["analyses"]["grid_dir"])
    stages = cfg.get("stages") or list(STAGES)
    if set(stages) - set(STAGES):
        raise ValueError(f"estimate: etapas desconhecidas {sorted(set(stages) - set(STAGES))}")
    if "analises" in stages and "grade" not in stages and not (cfg.get("analyses") or {}).get("grid_dir"):
        raise ValueError("estimate: a etapa analises sem a grade precisa de analyses.grid_dir")
    cfg["stages"] = [s for s in STAGES if s in stages]
    return config_path, cfg


def read_base(folder, known=KNOWN_DATE):
    b = pd.read_parquet(localizar(folder / "base_principal.parquet"))
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    b["return_known_date"] = pd.to_datetime(b["return_known_date"])
    b[known] = pd.to_datetime(b[known])
    return b


def read_population(folder, rule, equity="equity_total"):
    """The formation-eligible rows of a delivery, for grid.limits_population (v17), refusing a base whose config_used.json does not winsorize
    by the rule core.winsor_on_population repeats."""
    if rule != "formation_eligible":
        raise ValueError(f"grid.limits_population desconhecida: {rule}")
    used = json.loads(localizar(folder / "config_used.json").read_text("utf8"))
    w = used.get("winsorization") or {}
    if not (w.get("population") == rule and list(w.get("quantiles", [])) == [0.01, 0.99] and w.get("admissible_only") and w.get("na_inadmissible")
            and used.get("exclude_mixed_scope_features")):
        raise ValueError("grid.limits_population: a base não foi winsorizada pela regra de core.winsor_on_population")
    p = pd.read_parquet(localizar(folder / "observacoes_auditadas.parquet"), columns=POPULATION_COLUMNS + [equity])
    p["formation_date"] = pd.to_datetime(p["formation_date"])
    return p[p["formation_eligible"].fillna(False).astype(bool)].copy()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf8")


def execute(config_path, output=None):
    config_path, cfg = load(config_path, output)
    final = cfg["output"]
    if (final / "manifest.json").exists():
        raise ValueError(f"A saída já existe: {final}; escolha outra pasta")
    out = begin_output(final)
    grid_cfg, summary = cfg["grid"], {}
    b = read_base(cfg["base"], grid_cfg.get("known_date_column", KNOWN_DATE))
    for samples in [grid_cfg["samples"]] + ([cfg["same_sample"]["samples"]] if "mesma_amostra" in cfg["stages"] else []):
        for flag in samples.values():
            sample_rows(b.head(0), flag)  # a missing flag stops here, not in the middle of the grid
    population = read_population(cfg["base"], grid_cfg["limits_population"], grid_cfg.get("equity_column", "equity_total")) if grid_cfg.get("limits_population") else None
    base_label = {"base": cfg["base"].as_posix()}
    if "grade" in cfg["stages"]:
        grid = Grid(grid_cfg, population)
        result = grid.execute(b)
        grid.write(out / "grade")
        write_json(out / "grade" / "resumo.json", base_label | result)
        summary["grade"] = {k: v for k, v in result.items() if k != "fora_da_amostra"}
        print("grade feita", flush=True)
    if "mesma_amostra" in cfg["stages"]:
        folder = out / "mesma_amostra"
        folder.mkdir(parents=True, exist_ok=True)
        table, by_year, preds, result = same_sample.execute(b, cfg["same_sample"], grid_cfg["sets"], grid_cfg["test_start"], grid_cfg)
        table.to_csv(folder / "comparacao_mesma_amostra.csv", index=False)
        by_year.to_csv(folder / "comparacao_mesma_amostra_por_ano.csv", index=False)
        preds.to_parquet(folder / "previsoes_mesma_amostra.parquet", index=False)
        write_json(folder / "resumo.json", base_label | result)
        summary["mesma_amostra"] = {"pares": result["pares"], "linhas_amostra_comum": result["linhas_amostra_comum"]}
        print("mesma amostra feita", flush=True)
    if "analises" in cfg["stages"]:
        grid_dir = out / "grade" if "grade" in cfg["stages"] else cfg["analyses"]["grid_dir"]
        result = analyses.execute(b, grid_dir, out / "analises", cfg["analyses"], grid_cfg["sets"], grid_cfg["dependent"], grid_cfg["samples"], grid_cfg)
        write_json(out / "analises" / "analises.json", result)
        summary["analises"] = result
    outputs = {p.relative_to(out).as_posix(): compute_file_sha256(p) for p in sorted(out.rglob("*")) if p.is_file()}
    manifest = {"config": config_path.as_posix(), "configuration_sha256": compute_text_sha256(config_path), "configuration_sha256_line_endings": "lf",
                "base": {cfg["base"].as_posix(): compute_file_sha256(localizar(cfg["base"] / "base_principal.parquet"))}, "stages": cfg["stages"],
                **({"population_sha256": compute_file_sha256(localizar(cfg["base"] / "observacoes_auditadas.parquet"))} if population is not None else {}),
                "outputs": outputs, "summary": summary, "code_identity": code_identity("marketdata.estimation.run")}
    write_json(out / "manifest.json", manifest)
    publish_output(out, final)
    return manifest
