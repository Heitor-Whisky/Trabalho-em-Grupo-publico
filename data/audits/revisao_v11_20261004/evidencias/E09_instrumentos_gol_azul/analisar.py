"""E09: cadeias de instrumentos da GOL (GOLL4 -> GOLL54) e da Azul (AZUL4 -> AZUL54 -> AZUL53 -> AZUL3) pela COTAHIST.

Executar da raiz do projeto:
  python data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul/analisar.py
Só lê: a COTAHIST à vista da v11 (data/research/cotahist_vista_v11_20261004, com pl.scan_parquet e filtro por ticker),
o calendário da formação v9, as respostas da B3 já guardadas (eventos_b3_recuperadas_20261003) e as linhas da v9
(observacoes_auditadas, filtradas por companhia). Grava só nesta pasta: tabelas CSV/parquet de apoio.

Convenções reproduzidas da formação v9 (conferidas em validacao_metodo.csv):
- janela de liquidez: [year_before(f), f - 1 dia], pregões do calendario.parquet; presença = pregões com negócio / pregões;
- política de BDI das recuperadas (v2): 02, 05, 06, 07, 08 e 58;
- retorno: fechamento do primeiro pregão após f até o fechamento do primeiro pregão em ou após a formação seguinte.
Preço por ação = close_raw / quote_factor; valor por ação original da cadeia = preço x ações atuais por ação original.
"""
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
COTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
CAL = ROOT / "data/audits/formacao_v9_20261003/resultado/calendario.parquet"
EVT = ROOT / "data/research/eventos_b3_recuperadas_20261003"
OBS = ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
BDI_V2 = ["02", "05", "06", "07", "08", "58"]
FONTES = {r["arquivo"].split("/")[-1]: r for r in json.loads((O / "fontes.json").read_text("utf8"))}

# Cadeias: (ticker, isin, classe, primeiro dia na cadeia, último dia na cadeia, ações atuais por ação original)
CHAINS = {
    "BR_CVM_019569": [("GOLL4", "BRGOLLACNPR4", "PN", "2010-01-04", "2025-06-11", 1.0),
                      ("GOLL54", "BRGOLLA01PR5", "PN", "2025-06-12", "2026-03-27", 1.0)],
    "BR_CVM_024112": [("AZUL4", "BRAZULACNPR4", "PN", "2017-04-11", "2025-12-22", 1.0),
                      ("AZUL54", "BRAZULA02PR3", "PN", "2025-12-23", "2026-01-12", 1.0),
                      ("AZUL53", "BRAZULA01OR8", "ON", "2026-01-13", "2026-02-18", 75.0),        # 75 ON por PN
                      ("AZUL53", "BRAZULA01OR8", "ON", "2026-02-19", "2026-04-17", 1.0),         # grupamento 75:1
                      ("AZUL3", "BRAZULACNOR7", "ON", "2026-04-20", None, 1.0 / 150000)],      # grupamento 150.000:1
}
NAME = {"BR_CVM_019569": "GOL LINHAS AEREAS INTELIGENTES S.A.", "BR_CVM_024112": "AZUL S.A."}
RIGHTS = ["GOLL2", "GOLL80", "AZUL11", "AZUL12", "AZUL14", "AZUL16", "AZUL18", "AZUL80", "AZUL97", "AZUL98", "AZUL99"]
FORMATIONS = {"BR_CVM_019569": ["2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31"],
              "BR_CVM_024112": ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30"]}
ALL_FORMATIONS = ["2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def year_before(day):  # marketdata.services.liquidity.year_before
    d = date.fromisoformat(day)
    import calendar as cal
    return d.replace(year=d.year - 1, day=min(d.day, cal.monthrange(d.year - 1, d.month)[1])).isoformat()


def quotes():
    tickers = sorted({t for c in CHAINS.values() for t, *_ in c} | set(RIGHTS))
    lf = pl.scan_parquet(str(COTA / "COTAHIST_VISTA_20*.parquet"))
    q = (lf.filter(pl.col("ticker").is_in(tickers) & (pl.col("date") >= "2024-01-01"))
         .select("date", "ticker", "isin", "bdi_code", "share_spec", "quote_factor", "dist_number", "open", "close_raw",
                 "trades_count", "quantity", "volume", "source_file", "source_line", "source_sha256")
         .with_columns((pl.col("close_raw") / pl.col("quote_factor")).alias("preco_por_acao"))
         .collect().sort("ticker", "date"))
    return q


def instruments():
    lf = pl.scan_parquet(str(COTA / "COTAHIST_VISTA_20*.parquet"))
    return (lf.filter(pl.col("ticker").str.starts_with("GOLL") | pl.col("ticker").str.starts_with("AZUL"))
            .group_by("ticker", "isin", "bdi_code", "share_spec", "quote_factor", "dist_number")
            .agg(pl.col("date").min().alias("primeiro_pregao"), pl.col("date").max().alias("ultimo_pregao"), pl.len().alias("pregoes"))
            .sort("ticker", "primeiro_pregao").collect())


def chain_daily(q, company):
    parts = []
    for t, isin, cls, start, end, factor in CHAINS[company]:
        f = q.filter((pl.col("ticker") == t) & (pl.col("isin") == isin) & (pl.col("date") >= start))
        if end:
            f = f.filter(pl.col("date") <= end)
        parts.append(f.with_columns(pl.lit(cls).alias("classe"), pl.lit(factor).alias("acoes_por_acao_original"),
                                    (pl.col("preco_por_acao") * factor).alias("valor_por_acao_original")))
    return pl.concat(parts).sort("date").with_columns(pl.lit(company).alias("company_id"))


def presence(daily, sessions, f):
    start, end = year_before(f), (date.fromisoformat(f) - timedelta(days=1)).isoformat()
    s = sessions.filter((pl.col("date") >= start) & (pl.col("date") <= end))
    d = daily.filter(pl.col("bdi_code").is_in(BDI_V2) & (pl.col("date") >= start) & (pl.col("date") <= end))
    per_day = d.group_by("date").agg(pl.len().alias("registros"), pl.col("trades_count").sum(), pl.col("volume").sum())
    j = s.join(per_day, on="date", how="left")
    traded = j.filter((pl.col("registros") == 1) & (pl.col("trades_count") > 0)).height
    by_ticker = d.group_by("ticker").agg(pl.len().alias("n")).sort("ticker")
    return {"formation_date": f, "window_start": start, "window_end": end, "expected_sessions": s.height,
            "sessoes_sem_registro": j.filter(pl.col("registros").is_null()).height,
            "sessoes_com_mais_de_um_registro": j.filter(pl.col("registros") > 1).height,
            "traded_sessions": traded, "presence": traded / s.height if s.height else None,
            "liquidity_95": traded / s.height >= 0.95 if s.height else None,
            "mean_daily_volume": float(j["volume"].fill_null(0).mean()),
            "pregoes_bdi58": d.filter(pl.col("bdi_code") == "58").height,
            "pregoes_por_ticker": "; ".join(f"{r['ticker']}={r['n']}" for r in by_ticker.iter_rows(named=True))}


def endpoints(sessions, f):
    nxt = ALL_FORMATIONS[ALL_FORMATIONS.index(f) + 1]
    entry = sessions.filter(pl.col("date") > f)["date"].min()
    exit_ = sessions.filter(pl.col("date") >= nxt)["date"].min()
    return entry, exit_


def window_events(daily, entry, exit_):
    w = daily.filter((pl.col("date") >= entry) & (pl.col("date") <= exit_))
    ev = []
    for col in ("ticker", "isin", "quote_factor", "dist_number", "acoes_por_acao_original", "share_spec", "bdi_code"):
        vals = w[col].unique(maintain_order=True).to_list()
        if len(vals) > 1:
            ev.append(f"{col}: {' -> '.join(map(str, vals))}")
    return w, ev


def main():
    q = quotes()
    q.write_parquet(O / "cotahist_cadeias_e_direitos.parquet")
    inst = instruments()
    inst.write_csv(O / "instrumentos_cotahist.csv")
    sessions = pl.read_parquet(CAL).select(pl.col("date").cast(pl.String))
    cal_max = sessions["date"].max()

    # --- junções da cadeia
    jrows = []
    for company, chain in CHAINS.items():
        daily = chain_daily(q, company)
        daily.write_csv(O / f"cadeia_diaria_{company}.csv")
        for a, b in zip(chain, chain[1:]):
            old = daily.filter((pl.col("ticker") == a[0]) & (pl.col("acoes_por_acao_original") == a[5])).sort("date")
            new = daily.filter((pl.col("ticker") == b[0]) & (pl.col("acoes_por_acao_original") == b[5])).sort("date")
            lo, fn = old.row(-1, named=True), new.row(0, named=True)
            between = sessions.filter((pl.col("date") > lo["date"]) & (pl.col("date") < fn["date"])).height
            import math
            jrows.append({"company_id": company, "de": f"{a[0]} ({a[1]}, {a[2]}, fator de cotação {lo['quote_factor']})",
                          "para": f"{b[0]} ({b[1]}, {b[2]}, fator de cotação {fn['quote_factor']})",
                          "tipo": "troca de código" if a[0] != b[0] else "evento no mesmo código",
                          "ultimo_pregao_antigo": lo["date"], "primeiro_pregao_novo": fn["date"], "pregoes_entre": between,
                          "acoes_novas_por_antiga": b[5] / a[5], "fech_antigo_por_acao": lo["preco_por_acao"],
                          "abertura_nova_por_acao": fn["open"] / fn["quote_factor"], "fech_novo_por_acao": fn["preco_por_acao"],
                          "ln_salto_equivalente_fechamento": math.log(fn["valor_por_acao_original"] / lo["valor_por_acao_original"]),
                          "ln_salto_equivalente_abertura": math.log((fn["open"] / fn["quote_factor"]) * b[5] / lo["valor_por_acao_original"]),
                          "dist_antigo": lo["dist_number"], "dist_novo": fn["dist_number"]})
    pl.DataFrame(jrows).write_csv(O / "juncoes.csv")

    # --- presença e retorno por formação, pela cadeia
    obs = (pl.scan_parquet(OBS).filter(pl.col("company_id").is_in(list(CHAINS)))
           .select("company_id", pl.col("formation_date").cast(pl.Date).cast(pl.String), "ticker", "presence", "traded_sessions",
                   "expected_sessions", "return_raw", "return_status_3m", "primary_exclusion", "statement_age_days",
                   "model_all_known_at_signal", "complete_basico", "signal_date")
           .collect())
    prows, rrows = [], []
    for company in CHAINS:
        daily = chain_daily(q, company)
        for f in FORMATIONS[company]:
            p = presence(daily, sessions, f)
            entry, exit_ = endpoints(sessions, f)
            w, ev = window_events(daily, entry, exit_)
            e = w.filter(pl.col("date") == entry)
            x = w.filter(pl.col("date") == exit_)
            ve = e["valor_por_acao_original"][0] if e.height else None
            vx = x["valor_por_acao_original"][0] if x.height else None
            v9 = obs.filter((pl.col("company_id") == company) & (pl.col("formation_date") == f))
            v9r = v9.row(0, named=True) if v9.height else {}
            prows.append({"company_id": company, **p, "v9_ticker": v9r.get("ticker"), "v9_presence": v9r.get("presence"),
                          "v9_traded": v9r.get("traded_sessions"), "v9_expected": v9r.get("expected_sessions")})
            rrows.append({"company_id": company, "formation_date": f, "entry_date": entry, "exit_date": exit_,
                          "return_known_date": exit_ if exit_ and exit_ <= cal_max else None,
                          "ticker_entrada": e["ticker"][0] if e.height else None, "ticker_saida": x["ticker"][0] if x.height else None,
                          "preco_entrada_por_acao": e["preco_por_acao"][0] if e.height else None,
                          "preco_saida_por_acao": x["preco_por_acao"][0] if x.height else None,
                          "valor_entrada_por_acao_original": ve, "valor_saida_por_acao_original": vx,
                          "retorno_preco_cadeia": (vx / ve - 1) if ve and vx else None,
                          "pregoes_na_janela": w.height, "pregoes_bdi58_na_janela": w.filter(pl.col("bdi_code") == "58").height,
                          "mudancas_na_janela": " | ".join(ev) if ev else "nenhuma",
                          "v9_return_raw": v9r.get("return_raw"), "v9_return_status": v9r.get("return_status_3m"),
                          "v9_primary_exclusion": v9r.get("primary_exclusion"), "v9_statement_age_days": v9r.get("statement_age_days"),
                          "v9_model_all_known_at_signal": v9r.get("model_all_known_at_signal"), "v9_complete_basico": v9r.get("complete_basico")})
    pl.DataFrame(prows).write_csv(O / "presenca_cadeias.csv")
    pl.DataFrame(rrows).write_csv(O / "retornos_cadeias.csv")

    # --- validação do método contra a v9 (linhas observadas de um só código)
    vrows = []
    for company, t, f in [("BR_CVM_024112", "AZUL4", "2025-06-30"), ("BR_CVM_024112", "AZUL4", "2024-09-30"),
                          ("BR_CVM_019569", "GOLL4", "2025-03-31"), ("BR_CVM_019569", "GOLL4", "2024-12-31")]:
        daily = chain_daily(q, company).filter(pl.col("ticker") == t)
        if f < "2025-01-01":
            daily = chain_daily(pl.concat([q, quotes_2023(t)]).unique(["ticker", "date", "isin", "bdi_code"]), company).filter(pl.col("ticker") == t)
        p = presence(daily, sessions, f)
        allf = ["2024-09-30"] + ALL_FORMATIONS
        nxt = allf[allf.index(f) + 1]
        entry = sessions.filter(pl.col("date") > f)["date"].min()
        exit_ = sessions.filter(pl.col("date") >= nxt)["date"].min()
        pe = daily.filter(pl.col("date") == entry)["preco_por_acao"]
        px = daily.filter(pl.col("date") == exit_)["preco_por_acao"]
        v9 = obs.filter((pl.col("company_id") == company) & (pl.col("formation_date") == f)).row(0, named=True)
        vrows.append({"company_id": company, "ticker": t, "formation_date": f, "presenca_recalculada": p["presence"],
                      "pregoes_negociados": p["traded_sessions"], "pregoes_esperados": p["expected_sessions"],
                      "v9_presence": v9["presence"], "v9_traded": v9["traded_sessions"], "v9_expected": v9["expected_sessions"],
                      "entrada": entry, "saida": exit_, "retorno_recalculado": (px[0] / pe[0] - 1) if pe.len() and px.len() else None,
                      "v9_return_raw": v9["return_raw"], "v9_status": v9["return_status_3m"]})
    pl.DataFrame(vrows).write_csv(O / "validacao_metodo.csv")

    # --- direitos e bônus negociados (ingredientes para a regra de subscrições; não usados no retorno aqui)
    r = (q.filter(pl.col("ticker").is_in(RIGHTS))
         .group_by("ticker", "isin", "bdi_code", "share_spec", "quote_factor")
         .agg(pl.col("date").min().alias("primeiro_pregao"), pl.col("date").max().alias("ultimo_pregao"), pl.len().alias("pregoes"),
              pl.col("preco_por_acao").first().alias("fech_primeiro_pregao_por_unidade"),
              pl.col("preco_por_acao").last().alias("fech_ultimo_pregao_por_unidade"))
         .sort("ticker", "primeiro_pregao"))
    r.write_csv(O / "direitos_e_bonus_cotahist.csv")

    # --- eventos da B3 já guardados (proveniência por sha256 do manifesto da coleta)
    man = json.loads((EVT / "manifest.json").read_text("utf8"))["files"]
    prov = []
    for name in ["supplement_AZUL.json", "supplement_GOLL.json", "cash_AZUL_1.json", "cash_GOLL_1.json"]:
        p = EVT / "respostas" / name
        prov.append({"arquivo": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(p), "sha256_manifesto": man.get(name),
                     "confere": sha(p) == man.get(name)})
    sup = json.loads((EVT / "respostas/supplement_AZUL.json").read_text("utf8"))[0]
    ev_rows = [{"code": "AZUL", "tipo": "grupamento", **{k: s.get(k) for k in ("isinCode", "factor", "approvedOn", "lastDatePrior")}}
               for s in sup["stockDividends"]]
    ev_rows += [{"code": "AZUL", "tipo": "subscricao", "isinCode": s["isinCode"], "factor": s["percentage"], "approvedOn": s["approvedOn"],
                 "lastDatePrior": s["lastDatePrior"], "assetIssued": s["assetIssued"], "priceUnit": s["priceUnit"],
                 "tradingPeriod": s["tradingPeriod"], "subscriptionDate": s["subscriptionDate"]} for s in sup["subscriptions"]]
    pl.DataFrame(ev_rows, infer_schema_length=None).write_csv(O / "eventos_b3_azul.csv")
    gol = json.loads((EVT / "respostas/supplement_GOLL.json").read_text("utf8"))[0]
    (O / "proveniencia_eventos_b3.json").write_text(json.dumps(
        {"arquivos": prov, "azul_cashDividends": len(sup["cashDividends"]), "goll_cashDividends": len(gol["cashDividends"]),
         "goll_stockDividends": len(gol["stockDividends"]), "goll_subscriptions": len(gol["subscriptions"]),
         "goll_quotedPerSharSince": gol.get("quotedPerSharSince"), "goll_roundLot": gol.get("roundLot"),
         "azul_quotedPerSharSince": sup.get("quotedPerSharSince")}, ensure_ascii=False, indent=1), encoding="utf8")
    print("ok")


def quotes_2023(t):
    lf = pl.scan_parquet(str(COTA / "COTAHIST_VISTA_2023.parquet"))
    return (lf.filter(pl.col("ticker") == t)
            .select("date", "ticker", "isin", "bdi_code", "share_spec", "quote_factor", "dist_number", "open", "close_raw",
                    "trades_count", "quantity", "volume", "source_file", "source_line", "source_sha256")
            .with_columns((pl.col("close_raw") / pl.col("quote_factor")).alias("preco_por_acao")).collect())


if __name__ == "__main__":
    main()
