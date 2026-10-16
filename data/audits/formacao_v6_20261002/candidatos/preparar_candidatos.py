"""Candidatos de instrumento por classe (ON, PN, Unit) para as 277 companhias, a partir da planilha de referência.

Executar da raiz:
  python data/audits/formacao_v6_20261002/candidatos/preparar_candidatos.py propose
      -> candidatos_brutos.csv, descartados.csv, sucessores_propostos.csv (renomeações já presentes na planilha)
         e renomeacoes_propostas.csv (tickers negociados em 2025 sem série no Yahoo: candidatos por busca de ISIN
         e de nome no Yahoo, para validação manual na coluna `validated`). Esta é a única etapa com rede.
  python data/audits/formacao_v6_20261002/candidatos/preparar_candidatos.py apply
      -> lê renomeacoes_validadas.csv (linhas com validated == sim), mescla linhagens e grava candidatos.csv e resumo.json.
"""
import json
import sys
import time
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.services.instrument_candidates import apply_lineages, attach_ids, normalize_candidates, propose_successors

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SHEET = ROOT / "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx"
PANEL = ROOT / "data/exports/v10d_20261001/painel_fundamentos.parquet"
SOURCES = ROOT / "data/research/precos_yahoo_20261002/fontes.csv"


def yahoo_search(query):
    import requests
    r = requests.get("https://query2.finance.yahoo.com/v1/finance/search", params={"q": query, "quotesCount": 6, "newsCount": 0},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    return [(q.get("symbol"), q.get("longname") or q.get("shortname") or "", q.get("exchange")) for q in r.json().get("quotes", [])]


def propose():
    sheet = pl.from_pandas(pd.read_excel(SHEET, sheet_name="Tickers", dtype=str))
    companies = set(pl.read_parquet(PANEL, columns=["company_id"])["company_id"].unique().to_list())
    candidates, discarded = normalize_candidates(sheet, companies)
    candidates.write_csv(O / "candidatos_brutos.csv"); discarded.write_csv(O / "descartados.csv")
    propose_successors(candidates).write_csv(O / "sucessores_propostos.csv")
    observed = set(pl.read_csv(SOURCES).filter(pl.col("status") == "observed")["provider_symbol"].to_list())
    requested = set(pl.read_csv(SOURCES)["provider_symbol"].to_list())
    # Tickers requested before, absent from Yahoo, and traded in 2025: likely renamed or delisted.
    missing = candidates.filter(pl.col("provider_symbol").is_in(sorted(requested - observed)) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= pl.date(2025, 1, 1))))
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
                         "new_ticker": plain[:-3] if plain.endswith(".SA") else None, "new_isin": None,
                         "validated": "sim" if suggested else "", "still_listed": "sim" if symbol else "", "note": ""})
        print(c["ticker"], "->", [(h[1], h[2][:30]) for h in sao] or "sem candidato", flush=True)
    pl.DataFrame(rows, infer_schema_length=None).write_csv(O / "renomeacoes_propostas.csv")
    print(json.dumps({"candidatos": candidates.height, "descartados": discarded.height, "tickers_sem_yahoo_negociados_2025": missing.height,
                      "linhas_propostas": len(rows)}, ensure_ascii=False))


def apply():
    candidates = pl.read_csv(O / "candidatos_brutos.csv", try_parse_dates=True).with_columns(
        pl.col("valid_from").cast(pl.Date), pl.col("valid_to").cast(pl.Date), pl.col("predecessor_ticker").cast(pl.String))
    validated = pl.read_csv(O / "renomeacoes_validadas.csv", infer_schema_length=0).filter(pl.col("validated").str.to_lowercase() == "sim")
    merged = attach_ids(apply_lineages(candidates, validated))
    merged.write_csv(O / "candidatos.csv")
    summary = {"candidatos": merged.height, "companhias": merged["company_id"].n_unique(), "linhagens": int(merged["predecessor_ticker"].is_not_null().sum()),
               "por_classe": merged.group_by("share_class").len().sort("share_class").to_dicts(),
               "fim_aberto": int(merged["valid_to"].is_null().sum()), "censurados_a_esquerda": int(merged["left_censored"].sum()),
               "renomeacoes_validadas": validated.select("company_id", "old_ticker", "new_ticker").to_dicts()}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "renomeacoes_validadas"}, ensure_ascii=False))


if __name__ == "__main__":
    {"propose": propose, "apply": apply}[sys.argv[1]]()
