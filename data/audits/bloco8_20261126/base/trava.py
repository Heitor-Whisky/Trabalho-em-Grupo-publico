"""Bloco 8, etapa 8.6: a trava da base viva em três passos, pela trava-mestra (marketdata/validation/delivery_lock.py). Cada linha nova ou retirada e
cada célula alterada de base_principal tem causa lida fora das bases, dentro de um limite de magnitude; as cópias winsorizadas são recalculadas, os
limites por data pedem causa na data e as colunas de histórico são recontadas.
- 1: base v17 -> rodada 1 (formação A, linhagem viva). Causas: as células da formação A que diferem da v17 (a trava da formação, 8.5, aprovou essa
  diferença só com causas da lista), em classes: brisanet (026085 e 027693), proveniencia (caminho e sha do arquivo de cada ponta) e ruido_regressao
  (a formação não é reprodutível bit a bit desde a v16, fase 2: diferença relativa até 1e-9), no painel e nos retornos da formação, até 30/06/2026;
  a Brisanet por linha (toda coluna das linhas da 026085 e da 027693: o símbolo do BRIT3 muda também os insumos lidos por símbolo); painel_bloco7_1
  ((companhia, coluna) em mudancas_vs_v17); e a linhagem (metadados da v17 contra os vivos). Linhas: só as da Brisanet. Exceções nominais: o limite do
  beta em 31/12/2025 (BOUND_EXCEPTIONS) e os cenários de deslistagem (SCENARIO_EXCEPTIONS, defeito em decisão).
- 2: rodada 1 -> rodada 2 (camadas da trilha e regra D1 na configuração). Causas: as marcas e o catálogo B3 (v17 contra os vivos) e as linhas cujo
  período de crescimento muda com os documentos do release vivo (a função da preparação, revenue_growth_period, com os dois arquivos de documentos).
  Colunas novas: capitalizacao_viva_corrigida e curadoria_pendente; cenário novo: sem_curadoria_pendente.
- 3: rodada 2 -> rodada 3 (formação B e datas do corte). Causa: as células da formação B que diferem da A (fim dos dados e proveniência, 8.5).
Executar da raiz, depois das três rodadas: python data/audits/bloco8_20261126/base/trava.py
Depois, observacoes_auditadas (o arquivo que o release publica como formation_rows, lido pelos múltiplos em qualquer data e pela população da winsorização do
kit), linhas até 30/06/2026, v17 contra a rodada 3: fora da Brisanet, toda célula alterada tem de ser uma célula da formação já classificada (audited_rows).
Saídas: trava/<passo>/ (trava_<passo>.json, a configuração, e as tabelas da trava-mestra), trava/causas/ e trava.json (resumo, com as linhas de 30/09/2026
de observacoes_auditadas da rodada 3). Falha com qualquer checagem que não passe.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.services import estimation_preparation as ep
from marketdata.validation.delivery_lock import run

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
OUT = O / "trava"
CAUSES = OUT / "causas"
RUNS = Path("C:/motor_execucoes/bloco8_base")
FORMATIONS = Path("C:/motor_execucoes/bloco8_formacao_2")
V17_BASE = ROOT / "data/exports/mestrado_didatico_v17_20261030"
V17_FORMATION = ROOT / "data/audits/formacao_v17_20261030/resultado/painel_formacao.parquet"
D17 = ROOT / "data/audits/didatico_v17_20261030"
LAYERS = ROOT / "data/research/base_viva_bloco8_20261126"
V16_DOCUMENTS = ROOT / "data/audits/v16_20261028/documents_v16.parquet"
LIVE_DOCUMENTS = ROOT / "data/live/bloco8_1/documentos.parquet"
CHANGES = ROOT / "data/live/bloco7_1/mudancas_vs_v17.parquet"
LAST_V17 = "2026-06-30"
# Bound of beta_capm on 2025-12-31 (lower, 0.01367 -> 0.01582): the date gains the row of the 027693 (Brisanet, D1), 226 -> 227 betas, and the 1% quantile
# moves inside a sparse tail near zero.
BOUND_EXCEPTIONS = {"1": [{"variable": "beta_capm", "signal_date": "2025-12-31",
                           "reason": "a data ganha a linha da 027693 (Brisanet pela regra D1): 226 -> 227 betas, e o quantil de 1% anda numa cauda esparsa perto de zero"}]}
# Defect found here, waiting for the researcher (quality_flags.delisting_rows, inside the import closure): the delisting scenario takes the first window
# without a return after the company's last main row, without looking at the horizon, so each 30/09/2026 row (horizon_not_matured) enters as a delisting.
DELISTING = "a janela de 30/09/2026 de cada companhia, ainda sem retorno (horizon_not_matured), entra como deslistagem: defeito de quality_flags.delisting_rows, em decisão"
SCENARIO_EXCEPTIONS = {"1": {"deslistagem_menos_30": DELISTING, "deslistagem_menos_100": DELISTING}}
KEY = ["company_id", "formation_date"]
PK = ["company_id", "reference_date"]
BRISANET = ["BR_CVM_026085", "BR_CVM_027693"]
PROVENANCE = ("_snapshot", "_chart_sha256")  # a change of price source is not provenance: it changes the series read
SOURCE_COLUMNS = {"source_entry_snapshot": "entry_snapshot", "source_exit_snapshot": "exit_snapshot", "source_entry_chart_sha256": "entry_chart_sha256",
                  "source_exit_chart_sha256": "exit_chart_sha256"}
NOISE = 1e-9
TOLERANCE = {"relative": 1e-12, "absolute": 1e-14}
LIVE_MARKS = ["capitalizacao_viva_corrigida", "curadoria_pendente"]
SCENARIO_TOLERANCE = {"observations": 15, "companies": 2}


def v17_lock():
    """trava_v17.py as a module, for its column map (base column -> formation or panel variables)."""
    sys.path.insert(0, str(D17))
    spec = importlib.util.spec_from_file_location("trava_v17__bloco8", D17 / "trava_v17.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def column_map(cfg: dict, columns: list) -> dict:
    origin = v17_lock().column_map(cfg, columns)
    return {c: [s for s in v if s != "__variavel_nova__"] for c, v in origin.items()}


def day(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in frame.columns if c.endswith("_date"))


def formation_cells(folder_a: Path, folder_b: Path, last: str = None) -> pl.DataFrame:
    """Long frame (tabela, company_id, formation_date, coluna, classe) of the cells of the formation panel and returns that differ between two
    formations, in the rows of both (up to ``last``), compared exactly: the regression noise is below the lock's tolerance in the formation
    (fractions) and above it in the base (percent points). Classes, the causes of the formation lock of 8.5: brisanet, painel_bloco7_1 ((company,
    column) listed in mudancas_vs_v17 of bloco7_1), proveniencia (path and sha of the file of each endpoint), ruido_regressao (relative difference up
    to NOISE); the rest is ``outra`` and admits nothing."""
    changes = pl.read_parquet(CHANGES).select("company_id", "coluna").unique().with_columns(pl.lit(True).alias("@painel"))
    frames = []
    for table in ("painel_formacao.parquet", "retornos_formacao.parquet"):
        fa, fb = day(pl.read_parquet(folder_a / table)), day(pl.read_parquet(folder_b / table))
        if last:
            fa, fb = fa.filter(pl.col("formation_date") <= last), fb.filter(pl.col("formation_date") <= last)
        columns = [c for c in fa.columns if c in fb.columns and c not in KEY]
        j = fa.rename({c: c + "@a" for c in columns}).join(fb.rename({c: c + "@b" for c in columns}), on=KEY, how="inner")
        for c in columns:
            x, y = pl.col(c + "@a"), pl.col(c + "@b")
            numeric = fa.schema[c].is_numeric() and fb.schema[c].is_numeric()
            if numeric:
                u, v = x.cast(pl.Float64), y.cast(pl.Float64)
                differs = ~((u.is_null() & v.is_null()) | (u.is_nan() & v.is_nan()).fill_null(False) | (u == v).fill_null(False))
                rel = (u - v).abs() / pl.max_horizontal(u.abs(), v.abs())
            else:
                differs = (x.cast(pl.List(pl.String)).list.join("|") if isinstance(fa.schema[c], pl.List) else x.cast(pl.String)).ne_missing(
                    y.cast(pl.List(pl.String)).list.join("|") if isinstance(fb.schema[c], pl.List) else y.cast(pl.String))
                rel = pl.lit(None, pl.Float64)
            d = j.filter(differs)
            if d.height:
                frames.append(d.select(pl.lit(table).alias("tabela"), *KEY, pl.lit(c).alias("coluna"), rel.alias("rel")))
    provenance = pl.any_horizontal([pl.col("coluna").str.ends_with(s) for s in PROVENANCE])
    return (pl.concat(frames).join(changes, on=["company_id", "coluna"], how="left").with_columns(
        pl.when(pl.col("company_id").is_in(BRISANET)).then(pl.lit("brisanet")).when(pl.col("@painel").fill_null(False)).then(pl.lit("painel_bloco7_1"))
        .when(provenance).then(pl.lit("proveniencia")).when((pl.col("rel") <= NOISE).fill_null(False)).then(pl.lit("ruido_regressao"))
        .otherwise(pl.lit("outra")).alias("classe")).drop("rel", "@painel"))


def write(frame: pl.DataFrame, name: str) -> Path:
    path = CAUSES / name
    frame.unique().sort(frame.columns).write_csv(path)
    return path


def growth_rows(run_dir: Path) -> Path:
    """Rows whose compared revenue period changes with the documents of the live release: the preparation's function with each documents file."""
    cfg = json.loads((run_dir / "base.json").read_text("utf8"))
    panel = pl.read_parquet(cfg["inputs"]["panel"]).to_pandas()
    spec = cfg["revenue_growth_period"]
    gs = {**ep.GROWTH_DEFAULTS, **spec}
    lineage = pl.read_parquet(cfg["inputs"]["lineage"]).filter(pl.col("variable").is_in([gs["current"], gs["growth"]])).to_pandas()
    out = []
    for path in (V16_DOCUMENTS, LIVE_DOCUMENTS):
        docs = pl.read_parquet(path).select("document_key", "company_id", "document_type", "reference_date", "economic_starts", "economic_ends").to_pandas()
        out.append(ep.revenue_growth_period(panel, docs, lineage, spec)[0])
    old, new = out
    columns = [c for c in ep.GROWTH_COLUMNS if c in old.columns]
    same = [(old[c] == new[c]) | (old[c].isna() & new[c].isna()) for c in columns]  # NaN on both sides is equal
    changed = ~pd.concat(same, axis=1).all(axis=1)
    keys = new.loc[changed.to_numpy(), KEY].copy()
    keys["formation_date"] = keys.formation_date.astype(str).str.slice(0, 10)
    return write(pl.from_pandas(keys, schema_overrides={c: pl.String for c in KEY}), "crescimento_documentos.csv")


def cause(name: str, source: dict, limit: float = 1.0, absolute=None) -> dict:
    out = {"name": name, "source": source, "max_relative_change": limit, "exceptions": []}
    if absolute is not None:
        out["max_absolute_change"] = absolute
    return out


def base_config(a: Path, b: Path, step: str, causes: list, rows: list, declared: dict, dictionary: dict, scenarios: dict) -> dict:
    cfg = json.loads((b / "config_used.json").read_text("utf8"))
    columns = pl.read_parquet_schema(b / "base_principal.parquet")
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date",
                                                                                "where": "formation_eligible", "predecessors": cfg["maturity_predecessors"]}}}
    labels = {"1": {"a": "v17", "b": "rodada_1"}, "2": {"a": "rodada_1", "b": "rodada_2"}, "3": {"a": "rodada_2", "b": "rodada_3"}}[step]
    return {"labels": labels, "a": str(a), "b": str(b), "output": str(OUT / step), "table": {"file": "base_principal.parquet", "key": KEY}, "tolerance": TOLERANCE,
            "declared_columns": declared, "column_map": column_map(cfg, list(columns)), "causes": causes, "row_causes": rows,
            "winsorization": {"suffixes": {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}, "date_column": "signal_date",
                              "source_date_column": "formation_date", "max_relative_change": 0.10, "exceptions": BOUND_EXCEPTIONS.get(step, [])},
            "history": history, "dictionary": {"file": "dicionario.parquet", **dictionary},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": SCENARIO_TOLERANCE, "exceptions": SCENARIO_EXCEPTIONS.get(step, {}), **scenarios}}


def long(path: Path, where: dict = None) -> dict:
    return {"kind": "long", "path": str(path), "key": KEY, "column_field": "coluna", **({"where": where} if where else {})}


def step_1() -> dict:
    cells = formation_cells(V17_FORMATION.parent, FORMATIONS / "A/resultado", LAST_V17)
    other = cells.filter(pl.col("classe") == "outra")
    path = write(cells, "formacao_v17_A.csv")
    brisanet = pl.concat([day(pl.read_parquet(p, columns=KEY)) for p in (V17_FORMATION, FORMATIONS / "A/resultado/painel_formacao.parquet")]).filter(pl.col("company_id").is_in(BRISANET))
    rows = write(brisanet, "brisanet_linhas.csv")
    cfg = json.loads((RUNS / "1/resultado/config_used.json").read_text("utf8"))
    every = sorted({s for v in column_map(cfg, pl.read_parquet_schema(RUNS / "1/resultado/base_principal.parquet")).values() for s in v})
    causes = [cause("brisanet", {"kind": "keys", "path": str(rows), "key": KEY, "columns": every}, limit=2.0),
              cause("painel_bloco7_1", long(path, {"classe": "painel_bloco7_1"})), cause("proveniencia", long(path, {"classe": "proveniencia"})),
              cause("ruido_regressao", long(path, {"classe": "ruido_regressao"}), limit=NOISE),
              cause("linhagem_viva", {"kind": "diff", "a": str(D17 / "metadados_v17.parquet"), "b": str(LAYERS / "metadados.parquet"), "key": PK, "column_field": "variable"})]
    row_causes = [{"name": "brisanet_nova", "direction": "nova", "source": {"path": str(rows)}}, {"name": "brisanet_retirada", "direction": "retirada", "source": {"path": str(rows)}}]
    cfg = base_config(V17_BASE, RUNS / "1/resultado", "1", causes, row_causes, {"added": [], "removed": [], "type_changes": {}},
                      {"altered": [], "added": [], "removed": []}, {"added": [], "removed": []})
    return cfg, {"celulas_da_formacao_por_classe": dict(sorted(cells.group_by("classe").len().iter_rows())), "outra": other.group_by("tabela", "coluna").len().sort("coluna").rows()}


def step_2() -> dict:
    growth = growth_rows(RUNS / "2")
    causes = [cause("marcas_vivas", {"kind": "diff", "a": str(D17 / "marcas_v17.csv"), "b": str(LAYERS / "marcas.csv"), "key": KEY}),
              cause("escopo_b3_vivo", {"kind": "diff", "a": str(D17 / "equivalencia_escopo_b3.csv"), "b": str(LAYERS / "equivalencia_escopo_b3.csv"), "key": PK, "column_field": "variable"}),
              cause("crescimento_documentos", {"kind": "keys", "path": str(growth), "key": KEY, "columns": ["revenue_ytd_yoy_same_doc"] + ep.GROWTH_COLUMNS}, limit=2.0)]
    cfg = base_config(RUNS / "1/resultado", RUNS / "2/resultado", "2", causes, [], {"added": LIVE_MARKS, "removed": [], "type_changes": {}},
                      {"altered": [], "added": LIVE_MARKS, "removed": []}, {"added": ["sem_curadoria_pendente"], "removed": []})
    return cfg, {"linhas_crescimento_documentos": pl.read_csv(growth, infer_schema_length=0).rows()}


def step_3() -> dict:
    cells = formation_cells(FORMATIONS / "A/resultado", FORMATIONS / "B/resultado")
    path = write(cells, "formacao_A_B.csv")
    cfg = base_config(RUNS / "2/resultado", RUNS / "3/resultado", "3", [cause("formacao_emendada", long(path))], [], {"added": [], "removed": [], "type_changes": {}},
                      {"altered": [], "added": [], "removed": []}, {"added": [], "removed": []})
    return cfg, {"celulas_da_formacao_por_coluna": dict(sorted(cells.group_by("tabela", "coluna").len().select(pl.concat_str("tabela", "coluna", separator=":"), "len").iter_rows()))}


def audited_rows() -> dict:
    """observacoes_auditadas, the file the release publishes as formation_rows (read by multiples on any date, and the kit's winsorization population): its rows up to
    30/06/2026 in v17 and in the live base, cell by cell. Outside the Brisanet, every changed cell has to be a formation cell already classified, v17 -> A (8.5 causes) or
    A -> B (the splice); rows only on one side, only the Brisanet."""
    from marketdata.validation.delivery_lock import _differs
    a = day(pl.read_parquet(V17_BASE / "observacoes_auditadas.parquet"))
    b = day(pl.read_parquet(RUNS / "3/resultado/observacoes_auditadas.parquet")).filter(pl.col("formation_date") <= LAST_V17)
    rows = pl.concat([b.join(a, on=KEY, how="anti").select(KEY), a.join(b, on=KEY, how="anti").select(KEY)])
    columns = [c for c in a.columns if c in b.columns and c not in KEY]
    j = a.rename({c: c + "@a" for c in columns}).join(b.rename({c: c + "@b" for c in columns}), on=KEY, how="inner").filter(~pl.col("company_id").is_in(BRISANET))
    frames = [j.filter(_differs(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c], TOLERANCE)).select(*KEY, pl.lit(SOURCE_COLUMNS.get(c, c)).alias("coluna"))
              for c in columns]
    cells = pl.concat(frames)
    known = pl.concat([pl.read_csv(CAUSES / "formacao_v17_A.csv", infer_schema_length=0).select(*KEY, "coluna", "classe"),
                       pl.read_csv(CAUSES / "formacao_A_B.csv", infer_schema_length=0).select(*KEY, "coluna", pl.lit("emenda").alias("classe"))]).unique(KEY + ["coluna"], keep="first")
    m = cells.join(known, on=KEY + ["coluna"], how="left")
    loose = m.filter(pl.col("classe").is_null() | (pl.col("classe") == "outra"))
    return {"linhas_so_num_lado": rows.height, "linhas_fora_da_brisanet": rows.filter(~pl.col("company_id").is_in(BRISANET)).height, "celulas_fora_da_brisanet": cells.height,
            "por_classe": dict(sorted(m.group_by(pl.col("classe").fill_null("sem_causa")).len().iter_rows())), "sem_causa": loose.group_by("coluna").len().rows(),
            "ok": loose.height == 0 and rows.filter(~pl.col("company_id").is_in(BRISANET)).height == 0}


def signals_rows() -> dict:
    """The 30/09/2026 rows of the live base: only in observacoes_auditadas, with the signals and the return pending."""
    o = pl.read_parquet(RUNS / "3/resultado/observacoes_auditadas.parquet")
    d = o.filter(pl.col("formation_date").cast(pl.String).str.starts_with("2026-09-30"))
    signals = [c for c in ("roa_pct", "equity_assets_pct", "ln_assets", "ln_me", "bm", "mom_pct", "beta_capm") if c in d.columns]
    return {"linhas": d.height, "horizon_state": dict(sorted(d.group_by("horizon_state").len().iter_rows())),
            "primary_exclusion": dict(sorted(d.group_by("primary_exclusion").len().iter_rows())),
            "com_sinal": {c: int(d[c].is_not_null().sum()) for c in signals}, "na_base_principal": pl.read_parquet(RUNS / "3/resultado/base_principal.parquet", columns=KEY)
            .filter(pl.col("formation_date").cast(pl.String).str.starts_with("2026-09-30")).height}


def main():
    CAUSES.mkdir(parents=True, exist_ok=True)
    res, ok = {}, True
    for step, build in (("1", step_1), ("2", step_2), ("3", step_3)):
        (OUT / step).mkdir(parents=True, exist_ok=True)
        cfg, extra = build()
        path = OUT / step / f"trava_{step}.json"
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        r = run(path)
        checks = {c["checagem"]: c for c in r["checagens"]}
        cells = pl.read_csv(OUT / step / "trava_mestra_celulas.csv", infer_schema_length=0)
        res[step] = {"rotulos": r["rotulos"], "tudo_ok": r["tudo_ok"], "checagens": {k: v["situacao"] for k, v in checks.items()},
                     "linhas": {k: checks["linhas"][k] for k in ("novas", "retiradas", "sem_causa")},
                     "celulas_por_causa": dict(sorted(cells.group_by(pl.col("causa").fill_null(pl.col("situacao"))).len().iter_rows())),
                     "fora_das_causas": cells.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"])).group_by("coluna", "situacao").len().rows(),
                     "causas_sem_celula": r["causas_sem_celula"], **extra}
        ok &= r["tudo_ok"]
    res["observacoes_auditadas"] = audited_rows()
    ok &= res["observacoes_auditadas"]["ok"]
    res["linhas_30_09_2026"] = signals_rows()
    res["tudo_ok"] = ok
    (O / "trava.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str)[:6000])
    if not ok:
        sys.exit("a base viva difere além das causas (trava.json e trava/<passo>/trava_mestra*.csv)")


if __name__ == "__main__":
    main()
