"""Trava da formação v16 contra a formação v15.5: só entram as linhas da Rumo Logística e mudam as células com causa.

Executar da raiz, depois da formação v16: python data/audits/formacao_v16_20261028/trava_formacao_v16.py
painel_formacao.parquet e demonstracoes_anteriores.parquet contra os da v15.5, pela chave (company_id, formation_date):
- linhas só na v16: todas da Rumo Logística (BR_CVM_023450); nenhuma linha só na v15.5;
- colunas do painel contábil (as de painel_fundamentos): a célula pode mudar só onde a mesma célula do painel contábil muda entre a v15.1
  e a v16 na demonstração usada pela formação (company_id, reference_date): causa "contabil" (comparativos zerados, correções do motor);
- colunas de SIGNAL_COLUMNS (momento, beta e retornos ajustados por fatores) e factor_status_3m (que segue o beta: "sem_beta" -> "ok"):
  só nas sucessoras da correção 5 (signal_previous_selection_predecessors: Ambev, IMC, AES Tietê e Rumo S.A.): causa
  "selecao_previa_da_antecessora";
- uma formação que passa a usar outra demonstração (reference_date diferente) só numa companhia com mudança no painel contábil: causa
  "demonstracao_diferente", e então todas as colunas da linha podem mudar.
Tolerância numérica de 1e-12 relativa e 1e-14 absoluta (a da trava da v15.5); no painel contábil, a do release (1e-9 relativa).
As demais saídas contra as da v15.5, sem as linhas da Rumo Logística: iguais (selecao_instrumentos.csv pode mudar só nas linhas de
demonstracao_diferente; em retornos_formacao.parquet, a proveniência da série de retorno total da B3 (entry/exit_snapshot e
entry/exit_chart_sha256) passa do arquivo v15 ao v16 só se o v16 for o v15 mais a RUMO3.B3, conferido aqui, e com os sha256 dos dois); calendario.parquet pode mudar só de 01/04/2015 a 10/03/2017 (a série RUMO3.B3) e por_data.csv só nas datas com
formação da Rumo Logística. As variantes de limiar (3 e 10 pp) contra as da v15.5, pelas mesmas causas do painel. Falha com qualquer
outra diferença.
Saídas nesta pasta: trava_formacao_v16.json e linhas_alteradas_formacao_v16.csv (as linhas alteradas das duas tabelas com chave, com a
tabela, as causas e as colunas; a trava da base lê as causas daqui).
"""
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
NEW = O / "resultado"
OLD = ROOT / "data/audits/formacao_v15_5_20261028/resultado"
PANEL_A = ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"
PANEL_B = ROOT / "data/exports/v16_20261028/painel_fundamentos.parquet"
_spec = importlib.util.spec_from_file_location("trava_v15_5", ROOT / "data/audits/formacao_v15_5_20261028/trava_formacao_v15_5.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)
RUMO = "BR_CVM_023450"
SUCCESSORS = {"BR_CVM_023264", "BR_CVM_023574", "BR_CVM_018970", "BR_CVM_017450"}
KEY = ["company_id", "formation_date"]
PKEY = ["company_id", "reference_date"]
RUMO3_WINDOW = ("2015-04-01", "2017-03-10")
VARIANTS = ("limiar_3pp", "limiar_10pp")
# factor_status_3m follows the beta: "sem_beta" -> "ok" where the successor's beta now exists (correction 5)
SIGNAL = set(T.SIGNAL_COLUMNS) | {"factor_status_3m"}
# B3 total-return series: v16 file = the v15 file plus RUMO3.B3; the returns only change their provenance (file name and sha256)
SERIES_OLD = ROOT / "data/research/serie_b3_v15_20261024/series_b3_formacao_v15.parquet"
SERIES_NEW = O / "series_b3_formacao_v16.parquet"
PROVENANCE = {"entry": ("entry_snapshot", "entry_chart_sha256"), "exit": ("exit_snapshot", "exit_chart_sha256")}


def series_b3():
    """The v16 B3 series without RUMO3.B3 equals the v15 one (same schema, same rows)."""
    a, b = pl.read_parquet(SERIES_OLD), pl.read_parquet(SERIES_NEW)
    added = sorted(set(b["provider_symbol"].unique()) - set(a["provider_symbol"].unique()))
    same = a.schema == b.schema and b.filter(~pl.col("provider_symbol").is_in(added)).sort(a.columns).equals(a.sort(a.columns))
    return {"simbolos_novos": added, "igual_sem_os_novos": same, "sha256": {"v15": compute_file_sha256(SERIES_OLD), "v16": compute_file_sha256(SERIES_NEW)},
            "ok": same and added == ["RUMO3.B3"]}


def b3_provenance(a, b, series):
    """v16 returns with the B3 series provenance put back to the v15 one, only where the old cell names the v15 file with its sha256 and
    the new one the v16 file with its sha256; the comparison then checks every other cell (the prices and returns) as usual."""
    old = a.select(KEY + [c for p in PROVENANCE.values() for c in p]).rename({c: c + "__a" for p in PROVENANCE.values() for c in p})
    j = b.join(old, on=KEY, how="left")
    conds = {s: (pl.col(snap + "__a").str.ends_with(SERIES_OLD.name) & pl.col(snap).str.ends_with(SERIES_NEW.name)
                 & (pl.col(sha + "__a") == series["sha256"]["v15"]) & (pl.col(sha) == series["sha256"]["v16"])).fill_null(False)
             for s, (snap, sha) in PROVENANCE.items()}
    n = j.filter(pl.any_horizontal(list(conds.values()))).height
    j = j.with_columns([pl.when(conds[s]).then(pl.col(c + "__a")).otherwise(pl.col(c)).alias(c) for s, p in PROVENANCE.items() for c in p])
    return j.select(b.columns), n


def norm(df):
    return df.with_columns([pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("reference_date", "formation_date", "date") if c in df.columns])


def panel_changes():
    """{column: {(company_id, reference_date)}} of the accounting panel cells that differ between v15.1 and v16 (release tolerance)."""
    a, b = norm(pl.read_parquet(PANEL_A)), norm(pl.read_parquet(PANEL_B))
    j = a.join(b, on=PKEY, suffix="__b")
    out = {}
    for c in [c for c in a.columns if c in b.columns and c not in PKEY]:
        x, y = pl.col(c), pl.col(c + "__b")
        if a.schema[c].is_float():
            diff = (x.is_null() != y.is_null()) | ((x - y).abs() > 1e-9 * pl.max_horizontal(x.abs(), y.abs(), pl.lit(1.0)))
        elif a.schema[c].is_nested():
            diff = x.ne_missing(y)
        else:
            diff = x.cast(pl.String).ne_missing(y.cast(pl.String))
        keys = set(j.filter(diff.fill_null(False)).select(PKEY).iter_rows())
        if keys:
            out[c] = keys
    return out, set(a.columns) - set(PKEY), {k[0] for v in out.values() for k in v}


def keyed(name, changed, panel_columns, panel_companies, old=None, new=None):
    """A formation table keyed by (company_id, formation_date): rows only in v16 must be Rumo Logística; every changed cell needs a cause."""
    a, b = norm(T.read((old or OLD) / name)), norm(T.read((new or NEW) / name))
    res = {"linhas": {"v15_5": a.height, "v16": b.height}, "colunas_iguais": a.columns == b.columns, "tipos_iguais": a.schema == b.schema}
    only_b, only_a = b.join(a, on=KEY, how="anti"), a.join(b, on=KEY, how="anti")
    res["linhas_so_na_v16"] = only_b.height
    res["linhas_so_na_v16_fora_da_rumo"] = only_b.filter(pl.col("company_id") != RUMO).height
    res["linhas_so_na_v15_5"] = only_a.height
    res["formacoes_da_rumo"] = sorted(only_b.filter(pl.col("company_id") == RUMO)["formation_date"].to_list())
    if not res["colunas_iguais"]:
        res["ok"] = False
        return res, pl.DataFrame()
    b = b.join(a.select(KEY), on=KEY, how="semi").sort(KEY)
    a = a.sort(KEY)
    ref_changed = (a["reference_date"] != b["reference_date"]).fill_null(True) & ~(a["reference_date"].is_null() & b["reference_date"].is_null())
    ids, refs = a["company_id"].to_list(), a["reference_date"].to_list()
    cells = []
    for c in a.columns:
        if c in KEY:
            continue
        m = T.diff_mask(a[c], b[c])
        if not m.any():
            continue
        for i in m.arg_true().to_list():
            if ref_changed[i]:
                cause = "demonstracao_diferente" if ids[i] in panel_companies else "outra"
            elif c in panel_columns:
                cause = "contabil" if (ids[i], refs[i]) in changed.get(c, ()) else "outra"
            elif c in SIGNAL:
                cause = "selecao_previa_da_antecessora" if ids[i] in SUCCESSORS else "outra"
            else:
                cause = "outra"
            cells.append((ids[i], a["formation_date"][i], refs[i], c, cause))
    d = pl.DataFrame(cells, schema=["company_id", "formation_date", "reference_date", "coluna", "causa"], orient="row")
    res["celulas_por_causa"] = dict(Counter(d["causa"].to_list())) if d.height else {}
    res["celulas_por_coluna"] = dict(Counter(d["coluna"].to_list()).most_common(40)) if d.height else {}
    res["outras"] = d.filter(pl.col("causa") == "outra").head(30).rows() if d.height else []
    res["ok"] = (res["tipos_iguais"] and not res["linhas_so_na_v16_fora_da_rumo"] and not res["linhas_so_na_v15_5"]
                 and not res["celulas_por_causa"].get("outra"))
    return res, d


def without_rumo(name, allowed_keys=frozenset(), series=None):
    a, b = norm(T.read(OLD / name)), norm(T.read(NEW / name))
    if compute_file_sha256(OLD / name) == compute_file_sha256(NEW / name):
        return {"ok": True, "identico_byte_a_byte": True}
    res = {"linhas_rumo_na_v16": b.filter(pl.col("company_id") == RUMO).height if "company_id" in b.columns else 0}
    if "company_id" in b.columns:
        b = b.filter(pl.col("company_id") != RUMO)
    if series is not None:
        if not series["ok"]:
            return res | {"serie_b3": series, "ok": False}
        b, res["linhas_com_proveniencia_da_serie_b3_v16"] = b3_provenance(a, b, series)
    if allowed_keys and "formation_date" in a.columns:
        drop = pl.DataFrame(sorted(allowed_keys), schema=KEY, orient="row")
        a, b = a.join(drop, on=KEY, how="anti"), b.join(drop, on=KEY, how="anti")
        res["linhas_de_demonstracao_diferente_fora_da_comparacao"] = len(allowed_keys)
    out, _ = T.compare_tables(a, b)
    return res | out


def by_date(name, column, allowed):
    """calendario.parquet / por_data.csv: rows outside ``allowed`` dates must be equal."""
    a, b = norm(T.read(OLD / name)), norm(T.read(NEW / name))
    a_out, b_out = a.filter(~allowed(pl.col(column))), b.filter(~allowed(pl.col(column)))
    out, _ = T.compare_tables(a_out, b_out)
    return out | {"linhas_nas_datas_permitidas": {"v15_5": a.height - a_out.height, "v16": b.height - b_out.height},
                  "linhas": {"v15_5": a.height, "v16": b.height}}


def main():
    changed, panel_columns, panel_companies = panel_changes()
    res, frames = {}, []
    for name in ("painel_formacao.parquet", "demonstracoes_anteriores.parquet"):
        res[name], d = keyed(name, changed, panel_columns, panel_companies)
        frames.append(d.with_columns(pl.lit(name).alias("tabela")))
    cells = pl.concat([f for f in frames if f.height]) if any(f.height for f in frames) else pl.DataFrame()
    rows = pl.DataFrame()
    if cells.height:
        every = (cells.group_by(["tabela"] + KEY + ["reference_date"])
                 .agg(pl.col("causa").unique().sort().str.join("+").alias("causas"), pl.col("coluna").unique().sort().str.join(", ").alias("colunas"))
                 .sort("tabela", *KEY))
        every.write_csv(O / "linhas_alteradas_formacao_v16.csv")  # both keyed tables (the base reads demonstracoes_anteriores as fallback)
        rows = every.filter(pl.col("tabela") == "painel_formacao.parquet")
        res["painel_formacao.parquet"]["linhas_alteradas"] = rows.height
        res["painel_formacao.parquet"]["linhas_por_causa"] = dict(sorted(Counter(rows["causas"].to_list()).items()))
        res["painel_formacao.parquet"]["companhias_alteradas"] = rows["company_id"].n_unique()
    different = set(cells.filter(pl.col("causa") == "demonstracao_diferente").select(KEY).iter_rows()) if cells.height else set()
    res["serie_b3"] = series_b3()
    res["retornos_formacao.parquet"] = without_rumo("retornos_formacao.parquet", series=res["serie_b3"])
    for name in ("candidatos_liquidez.parquet", "correcoes_retorno.csv", "instrumentos_sem_yahoo.csv"):
        res[name] = without_rumo(name)
    res["selecao_instrumentos.csv"] = without_rumo("selecao_instrumentos.csv", frozenset(different))
    res["calendario.parquet"] = by_date("calendario.parquet", "date", lambda c: c.is_between(pl.lit(RUMO3_WINDOW[0]), pl.lit(RUMO3_WINDOW[1])))
    rumo_dates = res["painel_formacao.parquet"]["formacoes_da_rumo"]
    res["por_data.csv"] = by_date("por_data.csv", "formation_date", lambda c: c.is_in(rumo_dates))
    for variant in VARIANTS:  # the threshold variants (gerar_variantes_v16.py) against the v15.5 ones, by the same causes
        res[f"variantes/{variant}"], _ = keyed("painel_formacao.parquet", changed, panel_columns, panel_companies,
                                               OLD.parent / "variantes" / variant / "resultado", O / "variantes" / variant / "resultado")
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict))
    res["code_sha256"] = compute_file_sha256(Path(__file__))
    (O / "trava_formacao_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: (v if not isinstance(v, dict) else {x: y for x, y in v.items() if x != "outras"}) for k, v in res.items()},
                     ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a formação v16 difere além das linhas da Rumo Logística e das causas (trava_formacao_v16.json)")


if __name__ == "__main__":
    main()
