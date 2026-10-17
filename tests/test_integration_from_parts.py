"""v12 integration from per-company stage files: each company's frame equals its slice of the integrated long frame."""
import polars as pl

from marketdata.services.analytical_export import _company_frame


def _stage(tmp_path, name, rows):
    folder = tmp_path / name / "companies"
    folder.mkdir(parents=True)
    frame = pl.DataFrame(rows)
    for company, part in frame.group_by("company_id", maintain_order=True):
        part.write_parquet(folder / f"{company[0]}.parquet")
    full = tmp_path / name / "full.parquet"
    pl.concat([pl.read_parquet(p) for p in sorted(folder.glob("*.parquet"))], how="diagonal_relaxed").write_parquet(full)
    return folder, full


def test_company_frame_matches_the_combined_slice(tmp_path):
    current = [dict(company_id=c, reference_date=d, variable=v, value=float(i), only_some=("x" if c == "B" else None))
               for i, (c, d, v) in enumerate((c, d, v) for c in "ABC" for d in ("2020-03-31", "2020-06-30") for v in ("roa", "assets"))]
    for r in current:
        if r["company_id"] != "B":
            r.pop("only_some")
    previous = [dict(company_id=c, reference_date="2020-03-31", variable=v, value=1.0, legacy_note="n") for c in "AC" for v in ("roa", "ebitda")]
    cur_dir, cur_full = _stage(tmp_path, "current", [r for r in current if r["company_id"] != "B"])
    b = pl.DataFrame([r for r in current if r["company_id"] == "B"])
    b.write_parquet(cur_dir / "B.parquet")
    cur_full_frame = pl.concat([pl.read_parquet(p) for p in sorted(cur_dir.glob("*.parquet"))], how="diagonal_relaxed")
    cur_full_frame.write_parquet(cur_full)
    old_dir, old_full = _stage(tmp_path, "basic", previous)
    rename = {"roa": "round7__roa", "ebitda": "ebitda"}
    main = pl.scan_parquet(cur_full).with_columns(pl.lit("current").alias("integration_source"))
    old = pl.scan_parquet(old_full).with_columns(pl.col("variable").alias("original_variable"), pl.col("variable").replace_strict(rename).alias("variable"),
                                                 pl.lit("round7").alias("integration_source"), pl.lit("preserved_legacy").alias("definition_kind"),
                                                 pl.concat_str(pl.lit("round7:"), pl.col("variable")).alias("definition_id"))
    combined = pl.concat([main, old], how="diagonal_relaxed")
    schema = dict(combined.collect_schema())
    sources = {"current": str(cur_dir), "round7": str(old_dir)}
    for company in "ABC":
        expected = combined.filter(pl.col("company_id") == company).collect()
        got = _company_frame(sources, company, {"round7": rename}, schema)
        assert got.equals(expected), company
