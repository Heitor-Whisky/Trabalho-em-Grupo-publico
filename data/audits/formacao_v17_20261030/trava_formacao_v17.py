"""Trava da formação v17 contra a v16.2, pela trava-mestra (marketdata/validation/delivery_lock.py): toda linha e toda célula alterada tem causa por
célula, lida fora das duas entregas, dentro de um limite de magnitude.

Executar da raiz, depois da formação v17 e das variantes: python data/audits/formacao_v17_20261030/trava_formacao_v17.py
Uma configuração por tabela em trava/ (painel_formacao, demonstracoes_anteriores, retornos_formacao, selecao_instrumentos.csv, correcoes_retorno.csv e o
painel das variantes limiar_3pp e limiar_10pp), cada uma com a saída em trava/<tabela>/trava_mestra*.csv. Causas, na ordem em que se aplicam:
- contabil: a célula (company_id, reference_date, coluna) difere entre painel_fundamentos da v16.2 e da v17 (kind diff). Só nas tabelas com reference_date;
- demonstracao_diferente: a formação passou a usar outra demonstração. A lista sai das duas formações, mas só entra companhia de allowed_changes do
  release-panel v17: a regra da v16 ("só numa companhia com mudança no painel contábil"), e a magnitude fica livre nessas linhas;
- capitalizacao: as 77 linhas de correcoes_capitalizacao_v17.csv, coluna market_value;
- sucessao: as formações dos 5 sucessores, nas colunas que não vêm do painel. A lista sai do calendário e dos pares, não da formação;
- retorno: as 7 janelas de correcoes_retorno_v17_novas.csv, nas colunas que não vêm do painel, e os sinais (momento, beta, ajustados) das formações cuja
  janela de 61 meses alcança cada uma (a curadoria mede o momento em momento_afetado.csv; o beta tem a mesma propagação);
- retorno_proveniencia: nas janelas de correcoes_retorno_v17.parquet, as colunas de arquivo e sha256 da correção, que passam a citar o arquivo da v17;
- regra: as células que mudam entre a formação v16.2 e a variante so_chaves (mesmos insumos da v16.2, só as chaves novas): single_window_factor,
  event_dates_strict e benchmark_asof_days, medidas célula a célula.
Colunas novas declaradas: as de painel_fundamentos, lidas dos dois painéis, e as das chaves novas (NEW_COLUMNS). Limites: LIMITS. Um valor acima do limite
só passa com exceção nominal em excecoes_formacao_v17.csv, com o motivo, escrita depois da leitura de trava_mestra_celulas.csv.
calendario.parquet tem de ser igual, e candidatos_liquidez.parquet igual fora dos sucessores: as duas não têm chave de célula.
Saídas nesta pasta: trava_formacao_v17.json e linhas_alteradas_formacao_v17.csv (a trava da base lê trava/<tabela>/trava_mestra_celulas.csv).
"""
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import formation_dates
from marketdata.utils.files import compute_file_sha256
from marketdata.validation.delivery_lock import run

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v16_2_20261030/resultado"
B = O / "resultado"
OUT = O / "trava"
CAUSES = OUT / "causas"
KEEP = O / "variantes/so_chaves/resultado"
PANEL_A = ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet"
PANEL_B = ROOT / "data/exports/v17_20261030/painel_fundamentos.parquet"
RELEASE = ROOT / "data/audits/v17_20261030/painel/release_panel_v17.json"
CAPITALIZATION = ROOT / "data/research/ff3_capitalizacao_v17_20261030/correcoes_capitalizacao_v17.csv"
RETURNS = O / "correcoes_retorno_v17_novas.csv"
CORRECTIONS = O / "correcoes_retorno_v17.parquet"
PAIRS = ROOT / "data/audits/v17_20261030/curadoria/sucessoes/linhas_previstas_fase4.json"
LABELS = {"a": "v16.2", "b": "v17"}
KEY = ["company_id", "formation_date"]
PKEY = ["company_id", "reference_date"]
TOLERANCE = {"relative": 1e-12, "absolute": 1e-14}
WINDOW_MONTHS = 61  # the betas reach 60 months back from the month before the formation
SIGNALS = ["mom_12_1", "mom_start_date", "mom_end_date", "mom_adjustment", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months",
           "beta_months_replaced", "beta_months_excluded", "beta_months_predecessor", "beta_months_previous_selection", "signal_adjusted", "ret_capm_3m", "ret_ff3_3m",
           "factor_status_3m"]
# market columns the panel also carries: they come from the instrument selection and the windows, not from the accounts
MARKET_IN_PANEL = ["ticker", "provider_symbol", "isin", "instrument_id", "selection_reason", "selection_status", "full_history", "liquidity_95", "occurrence_start",
                   "traded_sessions", "covered_sessions", "expected_sessions", "mean_daily_volume", "return_status_3m", "technical_available_3m", "return_yahoo_adj_3m",
                   "entry_adjusted_3m", "exit_adjusted_3m"]
NEW_COLUMNS = {"painel_formacao.parquet": ["market_value_reference", "mom_12_1_compound", "mom_compound_mark", "return_to_last_trade_3m", "last_trade_date_3m",
                                           "benchmark_filled_3m"],
               "retornos_formacao.parquet": ["return_to_last_trade", "last_trade_date", "benchmark_filled"]}
# max_relative_change: |b - a| / max(|a|, |b|); 2 é o máximo possível (troca de sinal), para as linhas de outra demonstração
LIMITS = {"contabil": 1.0, "demonstracao_diferente": 2.0, "capitalizacao": 0.95, "sucessao": 0.6, "retorno": 0.8, "regra": 1.0}
EXCEPTIONS = O / "excecoes_formacao_v17.csv"  # causa, company_id, formation_date, coluna, motivo (gerar_excecoes_formacao_v17.py, depois de ler as células)
TABLES = [("painel_formacao", "painel_formacao.parquet", A, B), ("demonstracoes_anteriores", "demonstracoes_anteriores.parquet", A, B),
          ("retornos_formacao", "retornos_formacao.parquet", A, B), ("selecao_instrumentos", "selecao_instrumentos.csv", A, B),
          ("correcoes_retorno", "correcoes_retorno.csv", A, B)]
for variant in ("limiar_3pp", "limiar_10pp"):
    TABLES.append((variant, "painel_formacao.parquet", A.parent / "variantes" / variant / "resultado", O / "variantes" / variant / "resultado"))


def read(path):
    return pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)


def day(frame, columns=("formation_date",)):
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in columns if c in frame.columns)


def add_months(d, months):
    y, m = divmod(d.year * 12 + d.month - 1 + months, 12)
    return date(y, m + 1, min(d.day, 28))


def successors():
    return [p["company_id"] for p in json.loads(PAIRS.read_text("utf8"))["signal_previous_selection_predecessors"]]


def key_list(rows, name):
    """A keyed list of the causes folder: a cause never reads a delivery, and the file records what the lock used."""
    path = CAUSES / name
    frame = rows.unique().sort(rows.columns)
    frame.write_csv(path)
    return path, frame


def statement_changes(allowed):
    """Rows that use another statement or exist on one side only, for the companies with a documented change of the panel."""
    a, b = (day(read(p).select(KEY + ["reference_date"]), ["formation_date", "reference_date"]) for p in (A / "painel_formacao.parquet", B / "painel_formacao.parquet"))
    moved = a.join(b, on=KEY, suffix="_b").filter(pl.col("reference_date").ne_missing(pl.col("reference_date_b"))).select(KEY)
    moved = moved.filter(pl.col("company_id").is_in(sorted(allowed)))
    new, old = b.join(a, on=KEY, how="anti").select(KEY), a.join(b, on=KEY, how="anti").select(KEY)
    return (key_list(moved, "demonstracao_diferente.csv")[0], key_list(new.filter(pl.col("company_id").is_in(sorted(allowed))), "linhas_novas.csv")[0],
            key_list(old.filter(pl.col("company_id").is_in(sorted(allowed))), "linhas_retiradas.csv")[0])


def calendar_rows():
    return [str(d) for d in formation_dates(date(2011, 6, 30), date(2026, 6, 30))]


def succession_rows():
    return key_list(pl.DataFrame({"company_id": successors()}).join(pl.DataFrame({"formation_date": calendar_rows()}), how="cross"), "sucessao.csv")[0]


def return_rows():
    """(company, formation): the windows themselves, and the formations whose signals reach them."""
    w = day(read(RETURNS), ["formation_date", "exit"])
    own, reach = w.select(KEY), []
    dates = [date.fromisoformat(d) for d in calendar_rows()]
    for r in w.iter_rows(named=True):
        first, last = date.fromisoformat(r["formation_date"]), add_months(date.fromisoformat(r["exit"]), WINDOW_MONTHS)
        reach += [{"company_id": r["company_id"], "formation_date": str(d)} for d in dates if first <= d <= last]
    return key_list(own, "retorno_janelas.csv")[0], key_list(pl.DataFrame(reach, schema={c: pl.String for c in KEY}), "retorno_sinais.csv")[0]


def rule_cells(name, file):
    """Cells that differ between the v16.2 formation and the variant so_chaves (the same inputs, only the new keys)."""
    x, y = day(read(A / file)), day(read(KEEP / file))
    common = [c for c in x.columns if c in y.columns and c not in KEY]
    j = x.join(y, on=KEY, suffix="@b")
    frames = []
    for c in common:
        p, q = pl.col(c), pl.col(c + "@b")
        if x.schema[c].is_float():
            close = ((p - q).abs() <= TOLERANCE["relative"] * (p.abs() + q.abs()) + TOLERANCE["absolute"]).fill_null(False)
            mask = ~(close | (p.is_null() & q.is_null()) | (p.is_nan() & q.is_nan()).fill_null(False))
        else:
            mask = p.ne_missing(q)
        frames.append(j.filter(mask).select(*KEY, pl.lit(c).alias("coluna")))
    return key_list(pl.concat(frames) if frames else pl.DataFrame(schema={**{k: pl.String for k in KEY}, "coluna": pl.String}), f"regra_{name}.csv")


def exceptions(name):
    if not EXCEPTIONS.exists():
        return []
    rows = pl.read_csv(EXCEPTIONS, infer_schema_length=0).filter(pl.col("causa") == name)
    return [{"key": {"company_id": r["company_id"], "formation_date": r["formation_date"]}, "column": r["coluna"], "reason": r["motivo"]} for r in rows.iter_rows(named=True)]


def cause(name, source, limit=None):
    return {"name": name, "source": source, "max_relative_change": LIMITS[limit or name], "exceptions": exceptions(name)}


def lock(name, file, a_dir, b_dir, sources, panel_new, panel_columns):
    a_cols = read(a_dir / file).columns
    b_cols = read(b_dir / file).columns
    common = [c for c in a_cols if c in b_cols and c not in KEY]
    market = [c for c in common if c not in panel_columns or c in MARKET_IN_PANEL]
    has_reference = "reference_date" in a_cols
    causes = []
    if has_reference:
        causes.append(cause("contabil", {"kind": "diff", "a": str(PANEL_A), "b": str(PANEL_B), "key": PKEY}))
        causes.append(cause("demonstracao_diferente", {"kind": "keys", "path": str(sources["statement"]), "key": KEY, "columns": common}))
    if "market_value" in a_cols:
        causes.append(cause("capitalizacao", {"kind": "keys", "path": str(CAPITALIZATION), "key": KEY, "columns": ["market_value"]}))
    causes.append(cause("sucessao", {"kind": "keys", "path": str(sources["succession"]), "key": KEY, "columns": market}))
    causes.append(cause("retorno_janela", {"kind": "keys", "path": str(sources["windows"]), "key": KEY, "columns": market}, "retorno"))
    causes.append(cause("retorno_sinais", {"kind": "keys", "path": str(sources["signals"]), "key": KEY, "columns": [c for c in SIGNALS if c in common]}, "retorno"))
    provenance = [c for c in common if "snapshot" in c or "chart_sha256" in c]
    if provenance:
        causes.append(cause("retorno_proveniencia", {"kind": "keys", "path": str(CORRECTIONS), "key": KEY, "columns": provenance}, "retorno"))
    if file in sources["rule"]:
        causes.append(cause("regra", {"kind": "long", "path": str(sources["rule"][file]), "key": KEY, "column_field": "coluna"}))
    row_causes = []
    if name == "correcoes_retorno":
        row_causes.append({"name": "retorno_novas", "direction": "nova", "source": {"path": str(RETURNS)}})
    elif file != "correcoes_retorno.csv":
        row_causes += [{"name": "linhas_novas", "direction": "nova", "source": {"path": str(sources["new"])}},
                       {"name": "linhas_retiradas", "direction": "retirada", "source": {"path": str(sources["old"])}}]
    added = sorted(set(b_cols) - set(a_cols))
    declared = [c for c in NEW_COLUMNS.get(file, []) if c in added] + [c for c in added if c in panel_new]
    config = {"labels": LABELS, "a": str(a_dir), "b": str(b_dir), "output": str(OUT / name), "table": {"file": file, "key": KEY}, "tolerance": TOLERANCE,
              "declared_columns": {"added": declared, "removed": [], "type_changes": {}}, "column_map": {c: [c] for c in common}, "causes": causes,
              "row_causes": row_causes, "winsorization": None, "history": None, "dictionary": None, "scenarios": None}
    path = OUT / f"{name}.json"
    path.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf8")
    return run(path)


def plain_checks():
    """The two outputs without a cell key: the calendar is the same, and the liquidity candidates differ only in the successors' rows."""
    out = {}
    a, b = read(A / "calendario.parquet"), read(B / "calendario.parquet")
    out["calendario.parquet"] = {"igual": a.equals(b), "ok": a.equals(b)}
    a, b = read(A / "candidatos_liquidez.parquet"), read(B / "candidatos_liquidez.parquet")
    keep = ~pl.col("company_id").is_in(successors())
    same_columns = [c for c in a.columns if c in b.columns]
    x, y = (f.filter(keep).select(same_columns).sort(same_columns[:7]) for f in (a, b))
    out["candidatos_liquidez.parquet"] = {"colunas_novas": sorted(set(b.columns) - set(a.columns)), "igual_fora_dos_sucessores": x.equals(y), "ok": x.equals(y)}
    return out


def changed_rows(names):
    frames = []
    for name in names:
        cells = pl.read_csv(OUT / name / "trava_mestra_celulas.csv", infer_schema_length=0)
        if cells.height:
            frames.append(cells.group_by(KEY).agg(pl.lit(name).alias("tabela"), pl.col("causa").unique().sort().str.join("+").alias("causas"),
                                                  pl.col("coluna").unique().sort().str.join(", ").alias("colunas")))
    if frames:
        pl.concat(frames).sort("tabela", *KEY).write_csv(O / "linhas_alteradas_formacao_v17.csv")


def main():
    CAUSES.mkdir(parents=True, exist_ok=True)
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    panel_a, panel_b = pl.read_parquet_schema(PANEL_A), pl.read_parquet_schema(PANEL_B)
    panel_new = set(panel_b) - set(panel_a)
    statement, new, old = statement_changes(allowed)
    windows, signals = return_rows()
    sources = {"statement": statement, "new": new, "old": old, "succession": succession_rows(), "windows": windows, "signals": signals,
               "rule": {f: rule_cells(n, f)[0] for n, f in (("painel", "painel_formacao.parquet"), ("retornos", "retornos_formacao.parquet"))}}
    res = {"entradas": {"painel_a": compute_file_sha256(PANEL_A), "painel_b": compute_file_sha256(PANEL_B)}, "tabelas": {}}
    for name, file, a_dir, b_dir in TABLES:
        result = lock(name, file, a_dir, b_dir, sources, panel_new, set(panel_a))
        res["tabelas"][name] = {"tudo_ok": result["tudo_ok"], "execucao": result["execucao"], "causas_sem_celula": result["causas_sem_celula"],
                                "checagens": {c["checagem"]: {k: v for k, v in c.items() if k not in ("checagem", "descricao", "por_coluna", "por_causa", "exemplos_sem_causa", "exemplos")}
                                              for c in result["checagens"]},
                                "por_causa": next((c.get("por_causa") for c in result["checagens"] if c["checagem"] == "celulas"), None),
                                "exemplos_sem_causa": next((c.get("exemplos_sem_causa") for c in result["checagens"] if c["checagem"] == "celulas"), None)}
    res |= plain_checks()
    changed_rows([t[0] for t in TABLES])
    res["tudo_ok"] = all(v["tudo_ok"] for v in res["tabelas"].values()) and all(res[k]["ok"] for k in ("calendario.parquet", "candidatos_liquidez.parquet"))
    res["code_sha256"] = compute_file_sha256(Path(__file__))
    (O / "trava_formacao_v17.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: (v if k != "tabelas" else {n: t["tudo_ok"] for n, t in v.items()}) for k, v in res.items()}, ensure_ascii=False, default=str)[:3000])
    if not res["tudo_ok"]:
        sys.exit("a formação v17 difere além das causas (trava_formacao_v17.json e trava/<tabela>/trava_mestra_celulas.csv)")


if __name__ == "__main__":
    main()
