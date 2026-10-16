"""Candidatos de instrumento das 58 companhias recuperadas na round14 (etapa 7c da base v9), pela regra das 277.

Executar da raiz:
  python data/audits/formacao_v9_20261003/candidatos/preparar_candidatos_v9.py base
      -> candidatos_brutos_58.csv, descartados_58.csv, sucessores_propostos_58.csv (com a evidência mecânica de cada par),
         renomeacoes_validadas_58.csv e candidatos_recuperadas_base.csv (sem fonte de preço).
  python data/audits/formacao_v9_20261003/candidatos/preparar_candidatos_v9.py final
      -> depois da coleta do Yahoo (data/research/precos_yahoo_20261003) e das séries da B3 das recuperadas
         (data/research/serie_b3_recuperadas_20261003): candidatos.csv (os 500 da v8, intactos, mais as recuperadas),
         series_b3_sem_yahoo.parquet (os símbolos da v8, intactos, mais os das recuperadas) e resumo.json.

Regra das 277 (data/audits/formacao_v6_20261002/candidatos/preparar_candidatos.py e formacao_v8 preparar_candidatos_v8.py):
- normalize_candidates sobre a aba Tickers com as janelas de negociação; para as recuperadas, as janelas revisadas da
  round14 (BDI 02, 05, 06, 07, 08 e 58 do mesmo ticker e ISIN), com a mesma cobertura (2011-01-03 a 2025-12-30) e tolerância;
- sucessões da própria aba: propose_successors (mesma companhia e classe, até 10 dias corridos), aceitas como na v6.
  A evidência mecânica (pregões entre o último negócio do antigo e o primeiro do novo, salto de preço, CNPJ) fica
  registrada; o salto de preço na junção não recusa a linhagem: como nas 277, a série da B3 abre um segmento novo quando
  |ln| > 0,3 (data/research/serie_b3_20261002/construir.py, JUNCTION);
- fonte de preço: Yahoo quando o símbolo .SA tem barras; senão a série <ticker>.B3 (preparar_candidatos_v8.py:28-33).
Particularidade: a Contax (BR_CVM_019100) volta a negociar como CTAX3 em 2025 depois de LIQO3. Essa janela fica como
candidato separado, fora da fusão CTAX3 -> LIQO3, que de outro modo a apagaria.
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.services.instrument_candidates import apply_lineages, attach_ids, normalize_candidates, propose_successors
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SHEET = ROOT / "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx"
ROUND14 = ROOT / "data/research/round14"
QUOTES_58 = ROOT / "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"
QUOTES_V8 = ROOT / "data/research/cotahist_b3_20261002/cotacoes.parquet"
V8 = ROOT / "data/audits/formacao_v8_20261002/candidatos"
YAHOO_V7 = ROOT / "data/research/precos_yahoo_20261003/precos.parquet"
SERIES_58 = ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"
RECOVERED = "recovered_round14_boundary_review"
SPLIT_OUT = [("BR_CVM_019100", "CTAX3", "2025-06-05")]  # windows kept outside a lineage merge (see the docstring)


def ids58():
    sel = pl.read_parquet(ROUND14 / "selecao_335.parquet")
    return sorted(sel.filter(pl.col("reasons").list.contains(RECOVERED))["company_id"].to_list())


def revised_sheet(ids):
    """The Tickers tab restricted to the 58, one row per revised window, with the window as first/last session."""
    sheet = pl.from_pandas(pd.read_excel(SHEET, sheet_name="Tickers", dtype=str))
    sheet = sheet.with_columns(("BR_CVM_" + pl.col("codigo_cvm").str.zfill(6)).alias("company_id"),
                               pl.col("ticker").str.strip_chars().str.to_uppercase(), pl.col("isin").str.strip_chars().str.to_uppercase())
    meta = sheet.filter(pl.col("company_id").is_in(ids)).group_by("company_id", "ticker", "isin", maintain_order=True).first()
    windows = pl.read_parquet(ROUND14 / "intervalos_revisados.parquet").filter(pl.col("company_id").is_in(ids))
    rev = windows.join(meta.drop("primeiro_pregao", "ultimo_pregao"), on=["company_id", "ticker", "isin"], how="left")
    if rev["codigo_cvm"].null_count():
        raise ValueError("janela revisada sem linha na aba Tickers")
    return rev.with_columns(pl.col("start").cast(pl.String).alias("primeiro_pregao"), pl.col("end").cast(pl.String).alias("ultimo_pregao")), windows


def evidence(pairs, sheet):
    """Mechanical evidence for each proposed succession, from the COTAHIST quotes (BDI 02/05/06/07/08/58)."""
    q = pl.read_parquet(QUOTES_58, columns=["ticker", "isin", "date", "close_per_unit"])
    sessions = sorted(set(pl.read_parquet(QUOTES_V8, columns=["date"])["date"].unique().to_list()) | set(q["date"].unique().to_list()))
    index = {d: i for i, d in enumerate(sessions)}
    cnpj = {(r["company_id"], r["ticker"]): r["cnpj_digits"] for r in sheet.select("company_id", "ticker", "cnpj_digits").unique().iter_rows(named=True)}
    rows = []
    for p in pairs.iter_rows(named=True):
        old = q.filter((pl.col("ticker") == p["old_ticker"]) & (pl.col("isin") == p["old_isin"])).sort("date")
        new = q.filter((pl.col("ticker") == p["new_ticker"]) & (pl.col("isin") == p["new_isin"])).sort("date")
        start = new["date"][0]
        before = old.filter(pl.col("date") < start)
        last_old = before.row(-1, named=True) if before.height else None
        first_new = new.row(0, named=True)
        jump = math.log(first_new["close_per_unit"] / last_old["close_per_unit"]) if last_old and last_old["close_per_unit"] and first_new["close_per_unit"] else None
        rows.append({**p, "old_last_trade": last_old["date"] if last_old else None, "new_first_trade": start,
                     "sessions_between": index[start] - index[last_old["date"]] if last_old else None,
                     "log_jump": round(jump, 4) if jump is not None else None,
                     "old_trades_after_new_start": old.filter(pl.col("date") >= start).height,
                     "same_cnpj_in_sheet": cnpj.get((p["company_id"], p["old_ticker"])) == cnpj.get((p["company_id"], p["new_ticker"])),
                     "junction_break_expected": jump is not None and abs(jump) > 0.3})
    return pl.DataFrame(rows, infer_schema_length=None)


def base():
    ids = ids58()
    rev, windows = revised_sheet(ids)
    candidates, discarded = normalize_candidates(rev, set(ids))
    candidates.write_csv(O / "candidatos_brutos_58.csv")
    discarded.write_csv(O / "descartados_58.csv")
    pairs = propose_successors(candidates)
    ev = evidence(pairs, rev)
    ev.write_csv(O / "sucessores_propostos_58.csv")
    # Same acceptance as the 277's sheet successions (v6 renomeacoes_validadas.csv, method planilha_sucessao: all accepted).
    validated = ev.select("company_id", "old_ticker", "new_ticker", "new_isin",
                          (pl.col("new_ticker") + ".SA").alias("provider_symbol"),
                          pl.when(pl.col("new_open")).then(pl.lit("sim")).otherwise(pl.lit("nao")).alias("still_listed"),
                          pl.lit("planilha_sucessao").alias("method"), pl.lit("sim").alias("validated"),
                          pl.format("{} sessões entre os negócios; ln do salto {}; mesmo CNPJ na aba: {}", "sessions_between", "log_jump",
                                    "same_cnpj_in_sheet").alias("note"))
    validated.write_csv(O / "renomeacoes_validadas_58.csv")
    keep = pl.concat([candidates.filter((pl.col("company_id") == c) & (pl.col("ticker") == t) & (pl.col("valid_from") == pl.lit(d).str.to_date()))
                      for c, t, d in SPLIT_OUT])
    if keep.height != len(SPLIT_OUT):
        raise ValueError("janela a separar não encontrada")
    rest = candidates.join(keep.select("company_id", "ticker", "valid_from"), on=["company_id", "ticker", "valid_from"], how="anti")
    merged = attach_ids(pl.concat([apply_lineages(rest, validated), keep]).sort(["company_id", "ticker", "valid_from"]))
    v8 = pl.read_csv(V8 / "candidatos.csv", infer_schema_length=0)
    for column in ["company_id", "ticker", "provider_symbol"]:
        if set(merged[column].to_list()) & set(v8[column].to_list()):
            raise ValueError(f"{column} das recuperadas já existe nos candidatos da v8")
    if merged.select("company_id", "ticker", "valid_from").is_duplicated().any():
        raise ValueError("intervalo de candidato repetido")
    merged.write_csv(O / "candidatos_recuperadas_base.csv")
    summary = {"companhias": merged["company_id"].n_unique(), "candidatos": merged.height, "brutos": candidates.height,
               "descartados": discarded.select("company_id", "ticker", "isin", "discard_reason").to_dicts(),
               "sucessoes": ev.height, "sucessoes_com_quebra_de_juncao": ev.filter(pl.col("junction_break_expected")).select("company_id", "old_ticker", "new_ticker", "log_jump").to_dicts(),
               "linhagens": int(merged["predecessor_ticker"].is_not_null().sum()), "fim_aberto": int(merged["valid_to"].is_null().sum()),
               "censurados_a_esquerda": int(merged["left_censored"].sum()),
               "companhias_sem_candidato": sorted(set(ids) - set(merged["company_id"].to_list())),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                          [SHEET, ROUND14 / "selecao_335.parquet", ROUND14 / "intervalos_revisados.parquet", QUOTES_58, V8 / "candidatos.csv",
                           ROOT / "marketdata/services/instrument_candidates.py"]}}
    (O / "resumo_base.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


def yahoo_search(query):
    """The v6 search (formacao_v6_20261002/candidatos/preparar_candidatos.py), unchanged."""
    import requests
    r = requests.get("https://query2.finance.yahoo.com/v1/finance/search", params={"q": query, "quotesCount": 6, "newsCount": 0},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    return [(q.get("symbol"), q.get("longname") or q.get("shortname") or "", q.get("exchange")) for q in r.json().get("quotes", [])]


def renames():
    """v6 rule: candidates traded in 2025 without a Yahoo series are searched on Yahoo by ISIN, then by name; an ISIN match
    on a B3 share symbol is suggested. As in v6 (where the researcher validated the suggestions), only ISIN matches are
    accepted here; name matches are recorded for the researcher in renomeacoes_propostas_58.csv."""
    import time
    candidates = pl.read_csv(O / "candidatos_recuperadas_base.csv", try_parse_dates=True)
    sources = pl.read_csv(YAHOO_V7.parent / "fontes.csv", infer_schema_length=0)
    observed = set(sources.filter(pl.col("status") == "observed")["provider_symbol"].to_list())
    missing = candidates.filter(~pl.col("provider_symbol").is_in(sorted(observed)) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= pl.date(2025, 1, 1))))
    rows = []
    for c in missing.sort("company_id", "ticker").iter_rows(named=True):
        hits = [("isin", *h) for h in yahoo_search(c["isin"])]
        if not any(h[3] == "SAO" for h in hits):
            hits += [("nome", *h) for h in yahoo_search(c["issuer_name"] or c["ticker"])]
        time.sleep(0.4)
        sao = [h for h in hits if h[3] == "SAO"]
        for method, symbol, name, exchange in sao or [(None, None, None, None)]:
            plain = symbol or ""
            suggested = method == "isin" and plain.endswith(".SA") and not plain.endswith(("32.SA", "33.SA", "34.SA", "35.SA", "F.SA"))
            rows.append({"company_id": c["company_id"], "old_ticker": c["ticker"], "old_isin": c["isin"], "share_class": c["share_class"],
                         "issuer_name": c["issuer_name"], "last_b3_session": str(c["valid_to"]) if c["valid_to"] else "listado em 2025-12-30",
                         "method": method, "candidate_symbol": symbol, "candidate_name": name,
                         "new_ticker": plain[:-3] if plain.endswith(".SA") else None, "validated": "sim" if suggested else "nao",
                         "observed_in_yahoo": symbol in observed if symbol else False})
        print(c["ticker"], "->", [(h[0], h[1], h[2][:30]) for h in sao] or "sem candidato", flush=True)
    proposals = pl.DataFrame(rows, infer_schema_length=None)
    proposals.write_csv(O / "renomeacoes_propostas_58.csv")
    print(json.dumps({"sem_serie_negociados_2025": missing.height, "propostas": proposals.height,
                      "aceitas_por_isin": proposals.filter(pl.col("validated") == "sim").select("old_ticker", "candidate_symbol").to_dicts()}, ensure_ascii=False))


SUPPLEMENTARY_COLUMNS = ["provider_symbol", "date", "source_ticker", "isin", "close", "adjusted_close", "volume", "financial_volume", "trades",
                         "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason", "adjustment_segment", "price_source"]


def final():
    """Price source of the recovered candidates by the v8 rule, appended to the v8 files (whose bytes stay first and unchanged)."""
    accepted = pl.read_csv(O / "renomeacoes_propostas_58.csv", infer_schema_length=0).filter(pl.col("validated") == "sim")
    if accepted.height:
        raise ValueError("renomeação aceita pelo Yahoo: refazer os candidatos de base com ela antes do passo final")
    base_rows = pl.read_csv(O / "candidatos_recuperadas_base.csv", infer_schema_length=0)
    v8_path = V8 / "candidatos.csv"
    v8 = pl.read_csv(v8_path, infer_schema_length=0)
    yahoo = set(pl.read_parquet(YAHOO_V7, columns=["provider_symbol"])["provider_symbol"].unique().to_list())
    series = pl.read_parquet(SERIES_58)
    b3 = set(series["provider_symbol"].unique().to_list())
    b3_symbol = pl.col("ticker") + ".B3"
    use_b3 = ~pl.col("provider_symbol").is_in(sorted(yahoo)) & b3_symbol.is_in(sorted(b3))
    new = base_rows.with_columns(
        pl.when(use_b3).then(pl.lit("b3_cotahist_total_return")).when(pl.col("provider_symbol").is_in(sorted(yahoo)))
        .then(pl.lit("yahoo_chart_adjusted_close")).alias("price_source"),
        pl.when(use_b3).then(b3_symbol).otherwise(pl.col("provider_symbol")).alias("provider_symbol")).select(v8.columns)
    for column in ["instrument_id", "provider_symbol", "company_id"]:
        if set(new[column].to_list()) & set(v8[column].to_list()):
            raise ValueError(f"{column} repetido entre a v8 e as recuperadas")
    v8_bytes = v8_path.read_bytes()
    target = O / "candidatos.csv"
    tail = new.write_csv(include_header=False)
    target.write_bytes(v8_bytes + (b"" if v8_bytes.endswith(b"\n") else b"\n") + tail.encode("utf8"))
    if compute_file_sha256(target) == compute_file_sha256(v8_path) or target.read_bytes()[:len(v8_bytes)] != v8_bytes:
        raise ValueError("candidatos da v8 alterados")
    from marketdata.services.formation_panel import load_candidates
    loaded = load_candidates(target)
    if loaded.height != v8.height + new.height:
        raise ValueError("load_candidates não leu todas as linhas")
    supplementary_v8 = pl.read_parquet(V8 / "series_b3_sem_yahoo.parquet")
    used = sorted(new.filter(pl.col("price_source") == "b3_cotahist_total_return")["provider_symbol"].unique().to_list())
    added = series.filter(pl.col("provider_symbol").is_in(used)).select(SUPPLEMENTARY_COLUMNS).cast(supplementary_v8.schema)
    if set(added["provider_symbol"].to_list()) & (set(supplementary_v8["provider_symbol"].to_list()) | yahoo):
        raise ValueError("símbolo suplementar repetido ou também no Yahoo")
    supplementary = pl.concat([supplementary_v8, added], how="vertical")
    if not supplementary.head(supplementary_v8.height).equals(supplementary_v8):
        raise ValueError("séries suplementares da v8 alteradas")
    supplementary.write_parquet(O / "series_b3_sem_yahoo.parquet", compression="zstd")
    sem = new.filter(pl.col("price_source").is_null())
    first = pl.read_parquet(YAHOO_V7).filter(pl.col("volume") > 0).group_by("provider_symbol").agg(pl.col("date").min().alias("yahoo_primeira_barra"))
    late = (new.filter(pl.col("price_source") == "yahoo_chart_adjusted_close").join(first, on="provider_symbol", how="left")
            .with_columns(pl.col("valid_from").str.to_date()).filter(pl.col("yahoo_primeira_barra") > pl.col("valid_from") + pl.duration(days=30)))
    summary = {"candidatos_v8": v8.height, "candidatos_recuperadas": new.height, "companhias_recuperadas": new["company_id"].n_unique(),
               "recuperadas_por_fonte": new.group_by("price_source").len().sort("price_source").to_dicts(),
               "simbolos_b3": len(used), "barras_b3_novas": added.height,
               "quebras_b3_novas": added.filter(pl.col("break_reason").is_not_null()).group_by("break_reason").len().sort("break_reason").to_dicts(),
               "sem_nenhuma_serie": sem.select("company_id", "ticker").to_dicts(),
               "yahoo_comeca_mais_de_30_dias_depois_da_validade": late.select("company_id", "ticker", "valid_from", "yahoo_primeira_barra").to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                          [v8_path, V8 / "series_b3_sem_yahoo.parquet", O / "candidatos_recuperadas_base.csv", YAHOO_V7, SERIES_58]},
               "outputs": {p.name: compute_file_sha256(p) for p in [target, O / "series_b3_sem_yahoo.parquet"]}}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "outputs")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    {"base": base, "renomeacoes": renames, "final": final}[sys.argv[1]]()
