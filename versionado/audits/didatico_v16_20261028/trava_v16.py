"""Trava da base v16 contra a v15.5: cada linha nova ou retirada e cada célula alterada tem uma causa lida fora da base.

Executar da raiz, depois da base v16: python data/audits/didatico_v16_20261028/trava_v16.py
Causas, na ordem (as linhas de cada uma vêm de fora da base, para a trava não se confirmar sozinha):
- rumo: as linhas da Rumo Logística (BR_CVM_023450), todas novas; a coluna new_v16 é nova;
- correcao_valor: as chaves das correções novas (correcoes_valor_v16.csv: Padtec 2016-12-31, RJ Capital 2013-03-31), pela formação;
- selecao_previa: as linhas da formação v16 com beta alterado pela correção 5 (linhas_alteradas_formacao_v16.csv, causa
  selecao_previa_da_antecessora); mudam nelas as colunas de beta e de retorno ajustado por fatores;
- contabil: as linhas cuja demonstração (company_id, reference_date) mudou na formação ou nas demonstrações anteriores
  (linhas_alteradas_formacao_v16.csv, causas contabil e demonstracao_diferente), nos metadados de linhagem (metadados_v16 contra
  metadados_v15_1, qualquer coluna) ou no catálogo da regra B3; mudam nelas todas as colunas menos as de mercado (MARKET_PREFIXES);
  uma linha dessas companhias pode entrar ou sair da base;
- limites_por_data: as cópias winsorizadas (_winsor, _winsor_w25) nas datas de formação com linha de alguma causa (a população dos
  limites mudou);
- historico_da_companhia: COMPANY_COLUMNS nas companhias com linha de alguma causa;
- renumeracao: estimation_id e firm_id, numerações sequenciais que se deslocam com a companhia nova;
- proveniencia_serie_b3: source_entry/exit_snapshot e source_entry/exit_chart_sha256 passam do arquivo da série B3 v15 ao v16 (o v15 mais
  a RUMO3.B3, conferido pela trava da formação, serie_b3), sem mudança de preço ou retorno.
factor_status_3m segue o beta e conta como coluna de selecao_previa.
Confere ainda os limites de winsorização (só nas datas das causas), o dicionário (new_v16 novo, beta_capm reescrito), os cenários
(sem_novas_v16 novo; contagens) e o Gretl contra a própria base v16 (as máscaras de NA da exportação, pelo código da trava da v15.5).
Saídas nesta pasta: trava_v16.json e celulas_alteradas_v16.csv. Falha com qualquer outra diferença.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

from _v16 import O, ROOT, RUMO, load

T = load("data/audits/didatico_v15_5_20261028/trava_v15_5.py")
A = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
B = ROOT / "data/exports/mestrado_didatico_v16_20261028"
FORMATION_ROWS = ROOT / "data/audits/formacao_v16_20261028/linhas_alteradas_formacao_v16.csv"
LINEAGE_A = ROOT / "data/audits/didatico_v15_1_20261026/metadados_v15_1.parquet"
LINEAGE_B = O / "metadados_v16.parquet"
B3_A = ROOT / "data/audits/didatico_v15_1_20261026/equivalencia_escopo_b3.csv"
B3_B = O / "equivalencia_escopo_b3.csv"
CORRECTIONS = O / "correcoes_valor_v16.csv"
FK = ["company_id", "_fd"]
PK = ["company_id", "reference_date"]
MARKET_PREFIXES = ("return_", "excess_", "ret_", "benchmark_", "risk_free", "mom_", "beta_", "market_value", "ln_me", "entry_", "exit_",
                   "factor_", "alt_", "source_entry", "source_exit")
SIGNAL_PREFIXES = ("beta_", "ret_capm_", "ret_ff3_")
COMPANY_COLUMNS = {"company_rows_main", "company_rows_common","prior_eligible_formations", "company_observations", "company_periods"}
RENUMBERED = {"estimation_id", "firm_id"}
DICTIONARY_CHANGES = {"beta_capm"}
POLICY_COLUMNS = {"scope_policy_version", "scope_policy_sha256"}
SIGNAL_EXTRA = {"factor_status_3m"}  # follows the beta ("sem_beta" -> "ok" in the successors)
# provenance of the B3 total-return series: the v16 file is the v15 one plus RUMO3.B3 (checked by the formation lock, serie_b3)
B3_PROVENANCE = {"source_entry_snapshot", "source_exit_snapshot", "source_entry_chart_sha256", "source_exit_chart_sha256"}
FORMATION_LOCK = ROOT / "data/audits/formacao_v16_20261028/trava_formacao_v16.json"


def statements_changed():
    """(company_id, reference_date) with a cause outside the base: formation tables, lineage metadata and the B3 catalog."""
    f = pl.read_csv(FORMATION_ROWS, infer_schema_length=0)
    # scope_policy_version/sha256 change in every row of the v16 panel (new scope policy); a statement counts as changed only with
    # some other column changed, otherwise the cause would cover every row
    f = f.with_columns(pl.col("colunas").str.split(", ").list.set_difference(pl.lit(sorted(POLICY_COLUMNS))).list.len().alias("_outras"))
    acc = f.filter(pl.col("causas").str.contains("contabil|demonstracao_diferente")
                   & ((pl.col("_outras") > 0) | pl.col("causas").str.contains("demonstracao_diferente")))
    keys = set(acc.select(PK).iter_rows())
    a = pl.read_parquet(LINEAGE_A).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    b = pl.read_parquet(LINEAGE_B).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    k = PK + ["variable"]
    j = a.join(b, on=k, how="full", suffix="__b", coalesce=True)
    cols = [c for c in a.columns if c not in k]
    lineage = j.filter(pl.any_horizontal([T.diff(j[c], j[c + "__b"]) for c in cols]) if cols else pl.lit(False))
    keys |= set(lineage.select(PK).iter_rows())
    b3a, b3b = (pl.read_csv(p, infer_schema_length=0).select(k) for p in (B3_A, B3_B))
    b3 = pl.concat([b3a.join(b3b, on=k, how="anti"), b3b.join(b3a, on=k, how="anti")])
    keys |= set(b3.select(PK).iter_rows())
    signal = f.filter((pl.col("tabela") == "painel_formacao.parquet") & pl.col("causas").str.contains("selecao_previa_da_antecessora"))
    return keys, set(signal.select("company_id", "formation_date").iter_rows()), {"linhagem": lineage.select(PK).unique().height, "b3": b3.height,
                                                                                 "formacao": acc.select(PK).unique().height}


def main():
    a = pl.read_parquet(A / "base_principal.parquet").with_columns(T.day("formation_date").alias("_fd"), T.day("reference_date").alias("_rd"))
    b = pl.read_parquet(B / "base_principal.parquet").with_columns(T.day("formation_date").alias("_fd"), T.day("reference_date").alias("_rd"))
    statements, signal_rows, counts = statements_changed()
    corr = pl.read_csv(CORRECTIONS, infer_schema_length=0)
    corr_rows = set(corr.filter(pl.col("evidence").str.contains("conferências v16")).select("company_id", "formation_date").iter_rows())
    res = {"base_principal.parquet": {"linhas": {"v15_5": a.height, "v16": b.height}, "companhias": {"v15_5": a["company_id"].n_unique(),
                                      "v16": b["company_id"].n_unique()}, "chaves_com_causa_fora_da_base": counts}}
    base = res["base_principal.parquet"]
    extra_cols = [c for c in b.columns if c not in a.columns]
    base["colunas_novas"], base["colunas_retiradas"] = extra_cols, [c for c in a.columns if c not in b.columns]
    member = lambda keys, a, b: pl.struct(a, b).map_elements(lambda s: (s[a], s[b]) in keys, return_dtype=pl.Boolean)
    only_b, only_a = b.join(a, on=FK, how="anti"), a.join(b, on=FK, how="anti")
    accounting_companies = {c for c, _ in statements}
    base["linhas_novas"] = {"rumo": only_b.filter(pl.col("company_id") == RUMO).height, "outras": only_b.filter(pl.col("company_id") != RUMO).height}
    base["linhas_retiradas"] = only_a.height
    bad_rows = (only_b.filter((pl.col("company_id") != RUMO) & ~pl.col("company_id").is_in(sorted(accounting_companies))).select(FK).rows()
                + only_a.filter(~pl.col("company_id").is_in(sorted(accounting_companies))).select(FK).rows())
    base["linhas_fora_das_causas"] = [f"{c}|{d}" for c, d in bad_rows[:20]]
    a2 = a.join(b.select(FK), on=FK, how="semi").sort(FK)
    b2 = b.join(a.select(FK), on=FK, how="semi").sort(FK).select(a2.columns)
    a2 = a2.with_columns(member(statements, "company_id", "_rd").alias("_contabil"), member(signal_rows, "company_id", "_fd").alias("_sinal"),
                         member(corr_rows, "company_id", "_fd").alias("_correcao"))
    cause_rows = a2.filter(pl.col("_contabil") | pl.col("_sinal") | pl.col("_correcao"))
    cause_dates = set(cause_rows["_fd"].to_list()) | set(only_b["_fd"].to_list()) | set(only_a["_fd"].to_list())
    cause_companies = set(cause_rows["company_id"].to_list()) | set(only_b["company_id"].to_list()) | set(only_a["company_id"].to_list())
    series = json.loads(FORMATION_LOCK.read_text("utf8"))["serie_b3"]
    if not series["ok"]:
        sys.exit("a série B3 da formação v16 não é a da v15 mais a RUMO3.B3 (trava_formacao_v16.json)")
    old_b3, new_b3 = pl.col("v15_5"), pl.col("v16")
    b3_pair = ((old_b3.str.ends_with("series_b3_formacao_v15.parquet") & new_b3.str.ends_with("series_b3_formacao_v16.parquet"))
               | ((old_b3 == series["sha256"]["v15"]) & (new_b3 == series["sha256"]["v16"]))).fill_null(False)
    changed, outside, cells = {}, {}, []
    for c in [c for c in a2.columns if c not in ("_fd", "_rd", "_contabil", "_sinal", "_correcao")]:
        m = T.diff(a2[c], b2[c])
        if not m.any():
            continue
        changed[c] = int(m.sum())
        text = lambda s: s.list.eval(pl.element().cast(pl.String)).list.join("|") if isinstance(s.dtype, pl.List) else s.cast(pl.String)  # list columns (e.g. reasons) as text
        rows = a2.filter(m).with_columns(pl.Series("v16", text(b2[c].filter(m))), text(a2[c].filter(m)).alias("v15_5"))
        market = c.startswith(MARKET_PREFIXES) and not c.endswith(("_admissible", "_known_at_signal", "_mixed_scope", "_routes", "_cutoff_mark",
                                                                       "_components_consistent", "_available_from"))
        winsor = "_winsor" in c
        if c in RENUMBERED:
            ok, cause = pl.lit(True), "renumeracao"
        elif c in B3_PROVENANCE:
            ok, cause = b3_pair, "proveniencia_serie_b3"
        elif c in COMPANY_COLUMNS:
            ok, cause = pl.col("company_id").is_in(sorted(cause_companies)), "historico_da_companhia"
        elif (c.startswith(SIGNAL_PREFIXES) or c in SIGNAL_EXTRA) and not winsor:
            ok, cause = pl.col("_sinal"), "selecao_previa"
        elif winsor:
            own = pl.col("_sinal") if c.startswith(SIGNAL_PREFIXES) else (pl.col("_contabil") | pl.col("_correcao")) if not market else pl.lit(False)
            ok, cause = own | pl.col("_fd").is_in(sorted(cause_dates)), "limites_por_data"
        elif market:
            ok, cause = pl.lit(False), "outra"
        else:
            ok, cause = pl.col("_contabil") | pl.col("_correcao"), "contabil_ou_correcao"
        bad = rows.filter(~ok)
        if bad.height:
            outside[c] = [f"{r[0]}|{r[1]}" for r in bad.select(FK).head(10).rows()]
        cells.append(rows.select("company_id", "_fd", pl.lit(c).alias("coluna"), pl.lit(cause).alias("causa"), "v15_5", "v16"))
    base["celulas_diferentes"] = changed
    base["fora_das_causas"] = outside
    base["linhas_com_causa"] = {"contabil": int(a2["_contabil"].sum()), "selecao_previa": int(a2["_sinal"].sum()), "correcao_valor": int(a2["_correcao"].sum())}
    base["conjuntos"] = {s: {"v15_5": int(a[s].sum()), "v16": int(b[s].sum()), "v16_rumo": int(b.filter(pl.col("company_id") == RUMO)[s].sum())}
                         for s in ("complete_basico", "complete_ampliado", "complete_opcional", "complete_mercado")}
    base["ok"] = (a.schema == {k: v for k, v in b.schema.items() if k not in extra_cols} and extra_cols == ["new_v16"] and not base["colunas_retiradas"]
                  and not bad_rows and not outside)
    if cells:
        pl.concat(cells).rename({"_fd": "formation_date"}).write_csv(O / "celulas_alteradas_v16.csv")
    for name in ("limites_winsorizacao.parquet", "limites_winsorizacao_w25.parquet"):
        la, lb = pl.read_parquet(A / name).with_columns(T.day("signal_date")), pl.read_parquet(B / name).with_columns(T.day("signal_date"))
        k = ["variable", "signal_date", "scope", "population"]
        j = la.join(lb, on=k, suffix="__b", how="inner")
        m = pl.any_horizontal([T.diff(j[c], j[c + "__b"]) for c in ("lower", "upper")]).fill_null(False) if j.height else pl.lit(False)
        ch = j.filter(m)
        res[name] = {"linhas": {"v15_5": la.height, "v16": lb.height}, "alterados": ch.height,
                     "fora_das_causas": ch.filter(~pl.col("signal_date").is_in(sorted(cause_dates))).height, "chaves_iguais": la.height == lb.height == j.height}
        res[name]["ok"] = res[name]["chaves_iguais"] and res[name]["fora_das_causas"] == 0
    da, db = (pl.read_csv(p / "dicionario.csv", infer_schema_length=0) for p in (A, B))
    j = da.join(db, on="variable", suffix="__b")
    alt = j.filter(pl.any_horizontal([pl.col(c).fill_null("") != pl.col(c + "__b").fill_null("") for c in ("definition", "formula", "unit", "limitation", "gretl_name")]))
    res["dicionario"] = {"alteradas": sorted(alt["variable"].to_list()), "retiradas": sorted(set(da["variable"]) - set(db["variable"])),
                         "novas": sorted(set(db["variable"]) - set(da["variable"]))}
    res["dicionario"]["ok"] = (set(res["dicionario"]["alteradas"]) <= DICTIONARY_CHANGES | {"beta_capm_winsor", "beta_capm_winsor_w25"}
                               and not res["dicionario"]["retiradas"] and set(res["dicionario"]["novas"]) <= {"new_v16"})
    sa, sb = (pl.read_csv(p / "sensibilidade.csv", infer_schema_length=0) for p in (A, B))
    col = sa.columns[0]
    s = sa.join(sb, on=col, suffix="__b", how="full", coalesce=True)
    res["cenarios"] = {"contagens_alteradas": {r[col]: [r["observations"], r["observations__b"]] for r in s.iter_rows(named=True)
                                               if r["observations"] != r["observations__b"]},
                       "novos": sorted(set(sb[col]) - set(sa[col])), "retirados": sorted(set(sa[col]) - set(sb[col]))}
    res["cenarios"]["ok"] = set(res["cenarios"]["novos"]) <= {"sem_novas_v16"} and not res["cenarios"]["retirados"]
    res["gretl"] = gretl()
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict) and "ok" in v)
    res["code_sha256"] = compute_file_sha256(Path(__file__))
    (O / "trava_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str)[:6000])
    if not res["tudo_ok"]:
        sys.exit("a v16 difere da v15.5 além das causas (trava_v16.json)")


def gretl():
    """base_gretl.csv against base_principal.parquet of v16, with the export's NA masks (the check of the v15.5 lock)."""
    import numpy as np
    cfg = json.loads((B / "config_used.json").read_text("utf8"))
    g = pl.read_csv(B / "base_gretl.csv", infer_schema_length=0)
    bb = pl.read_parquet(B / "base_principal.parquet")
    aliases = {k: v for k, v in cfg["gretl_export"]["columns"].items() if k in bb.columns and v in g.columns}
    masked = {f["name"]: ~bb[f["name"] + "_admissible"].fill_null(False) for f in cfg["features"]
              if f["name"] in aliases and f["name"] + "_admissible" in bb.columns}
    for column, feature in (cfg["gretl_export"].get("source_columns_as_na") or {}).items():
        masked[column] = ~bb[feature + "_known_at_signal"].fill_null(False)
    mismatch = {}
    for col_b, col_g in aliases.items():
        x, y = bb[col_b], g[col_g]
        if x.dtype == pl.Boolean:
            x = x.cast(pl.Int64)
        if x.dtype.is_temporal():
            x, y = x.cast(pl.String).str.slice(0, 10), y.str.slice(0, 10)
        if x.dtype.is_numeric():
            xf, yf = x.cast(pl.Float64), y.cast(pl.Float64, strict=False)
            if col_b in masked:
                xf = pl.Series(np.where(masked[col_b].to_numpy(), np.nan, xf.to_numpy())).fill_nan(None)
            bad = ((xf - yf).abs() > 1e-6 * (1 + xf.abs())).fill_null(False) | (xf.is_null() != yf.is_null())
        else:
            bad = (x.cast(pl.String).fill_null("") != y.fill_null("")) & ~(x.is_null() & (y.is_null() | (y == "")))
        if bad.any():
            mismatch[col_g] = int(bad.sum())
    return {"linhas": {"base": bb.height, "gretl": g.height}, "colunas_conferidas": len(aliases), "diferentes_da_base": mismatch,
            "ok": g.height == bb.height and not mismatch}


if __name__ == "__main__":
    main()
