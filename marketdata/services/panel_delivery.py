"""Assemble one wide panel from a reintegrated run; no formulas here.

Non-analytical columns (identity, liquidity, returns) are carried from the
previous delivery for the same (company, reference_date) keys; analytical
columns come from the run. Temporal, scope and per-cell gap flags are added.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.gap_diagnostics import panel_flags

KEY = ["company_id", "reference_date"]


def build_panel(previous_panel, run_directory, gap_cells):
    """Return (panel, temporal_detail). ``previous_panel`` fixes the key universe."""
    run = Path(run_directory)
    old = pl.read_parquet(previous_panel) if not isinstance(previous_panel, pl.DataFrame) else previous_panel
    wide = pl.read_parquet(run / "analytical_wide.parquet")
    variables = [c for c in wide.columns if c not in KEY]
    frozen = [c for c in old.columns if c not in variables and c not in _derived_columns(old)]
    for label, left, right in [("painel anterior sem observação no run", old, wide), ("run com observação fora do painel anterior", wide, old)]:
        extra = left.select(KEY).join(right.select(KEY), on=KEY, how="anti")
        if extra.height:
            raise ValueError(f"Chaves não coincidem: {extra.height} linhas ({label})")
    panel = old.select(frozen).join(wide, on=KEY, how="inner", validate="1:1")
    values = pl.scan_parquet(run / "analytical_long.parquet").select(
        KEY + ["variable", "value", "result_available_from", "result_known_at_observation_cutoff", "knowledge_date",
               "accepted_series_source_scopes"]).collect()
    late = values.filter((pl.col("result_known_at_observation_cutoff") == False) & pl.col("value").is_not_null())
    late_summary = late.group_by(KEY).agg(pl.col("variable").sort().alias("variables_known_later"),
                                          pl.col("result_available_from").max().alias("last_component_available_from"))
    panel = panel.join(late_summary, on=KEY, how="left", validate="1:1").with_columns(
        pl.col("variables_known_later").fill_null(pl.lit([], dtype=pl.List(pl.String))),
        pl.col("last_component_available_from").is_not_null().alias("has_values_known_after_cutoff"))
    scopes = pl.col("accepted_series_source_scopes")
    mixed = values.filter(pl.col("value").is_not_null() & scopes.list.contains("False") & scopes.list.contains("True"))
    panel = panel.join(mixed.group_by(KEY).agg(pl.col("variable").sort().alias("variables_mixed_scope")), on=KEY,
                       how="left", validate="1:1").with_columns(pl.col("variables_mixed_scope").is_not_null().alias("has_mixed_scope_rolling_values"))
    # A value first available after the next observation's own cutoff is
    # later than the next row's information: flag it for return studies.
    panel = panel.sort(KEY).with_columns(pl.col("knowledge_date").shift(-1).over("company_id").alias("_next_knowledge"))
    panel = panel.with_columns((pl.col("last_component_available_from").is_not_null() & pl.col("_next_knowledge").is_not_null()
                                & (pl.col("last_component_available_from") > pl.col("_next_knowledge"))).alias(
        "knowledge_date_after_next_observation")).drop("_next_knowledge")
    flags = panel_flags(gap_cells)
    flag_columns = [c for c in flags.columns if c not in KEY]
    panel = panel.join(flags, on=KEY, how="left", validate="1:1").with_columns(pl.col("core_internal_gap_count").fill_null(0))
    ordered = [c for c in old.columns if c in panel.columns] + [c for c in panel.columns if c not in old.columns and c not in flag_columns] + flag_columns
    return panel.select(ordered).sort(KEY), late


def _derived_columns(frame):
    """Columns recomputed here, never carried from the previous delivery."""
    names = {"variables_known_later", "last_component_available_from", "has_values_known_after_cutoff",
             "variables_mixed_scope", "has_mixed_scope_rolling_values", "knowledge_date_after_next_observation",
             "core_internal_gap_count", "core_internal_gap_variables"}
    return {c for c in frame.columns if c in names or "__" in c and c.rsplit("__", 1)[1] in {"gap", "gap_cause", "gap_operand", "route_class"}}


def write_delivery(panel, output, name="painel_fundamentos"):
    from marketdata.services.analytical_export import export_bytes
    from marketdata.utils.files import compute_file_sha256
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    panel.write_parquet(output / f"{name}.parquet", compression="zstd")
    (output / f"{name}.csv").write_bytes(export_bytes(panel, "csv"))
    return {p.name: compute_file_sha256(p) for p in [output / f"{name}.parquet", output / f"{name}.csv"]}


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous_panel", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("gap_cells", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    panel, late = build_panel(args.previous_panel, args.run, pl.read_parquet(args.gap_cells))
    hashes = write_delivery(panel, args.output)
    late.write_parquet(args.output / "disponibilidade_temporal.parquet")
    print(json.dumps({"rows": panel.height, "companies": panel["company_id"].n_unique(), "columns": panel.width, "files": hashes}))


if __name__ == "__main__":
    main()
