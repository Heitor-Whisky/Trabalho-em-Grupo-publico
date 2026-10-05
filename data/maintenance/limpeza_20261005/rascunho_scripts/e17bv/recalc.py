"""Recálculo independente das 30 janelas do E17b (verificador). Não usa os scripts nem as colunas numéricas do coletor.

Eventos: lidos por mim nos documentos (texto extraído de novo com pdftotext a partir dos PDFs em fontes/, sha256 conferido).
Preços: COTAHIST à vista v11 (fechamento bruto, quantidade), Yahoo v11 (close, adjusted_close), formação v11 sem correções.
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
COT = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
YAH = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
FORM = ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet"
DEC = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/decisoes.csv"

D = date.fromisoformat
# (id, ticker, eventos): evento = (ex, 'cash', valor por ação na data com) ou (ex, 'stock', fator de ações)
EV = {
    "E17b-01": [("2014-03-21", "cash", 0.09833), ("2014-03-25", "stock", 5.0)],
    "E17b-02": [("2017-05-05", "cash", 0.05071921), ("2017-06-23", "cash", 0.12330)],
    "E17b-03": [("2017-12-20", "cash", 0.12230)],
    "E17b-04": [("2018-06-28", "cash", 0.11475)],
    "E17b-05": [("2018-12-17", "cash", 0.11651)],
    "E17b-06": [("2019-05-06", "cash", 0.188598680)],
    "E17b-07": [("2019-07-29", "cash", 0.03777)],
    "E17b-08": [("2019-12-17", "cash", 0.07227)],
    "E17b-09": [("2020-04-28", "cash", 0.13), ("2020-05-04", "stock", 3.0)],
    "E17b-10": [("2020-11-20", "cash", 6.4876594827), ("2020-11-26", "stock", 3.0)],
    "E17b-11": [("2020-12-21", "cash", 0.17477)],
    "E17b-12": [("2021-04-19", "cash", 0.099688300)],
    "E17b-13": [("2021-07-23", "cash", 0.0932)],
    "E17b-14": [("2021-12-22", "cash", 0.107239)],
    "E17b-15": [("2022-04-19", "cash", 0.08720190)],
    "E17b-16": [("2022-07-20", "cash", 0.089195)],
    "E17b-17": [("2022-12-22", "cash", 0.175034)],
    "E17b-18": [("2023-07-21", "cash", 0.241669)],
    "E17b-19": [("2023-12-21", "cash", 0.231861)],
    "E17b-20": [("2024-04-23", "cash", 0.13207637)],
    "E17b-21": [("2024-04-02", "stock", 1.05), ("2024-06-18", "cash", 0.23)],
    "E17b-22": [("2024-07-23", "cash", 0.245881)],
    "E17b-23": [("2024-12-20", "cash", 0.272669)],
    "E17b-24": [("2025-04-30", "cash", 0.20268361310), ("2025-05-08", "stock", 1.10)],
    "E17b-25": [("2025-07-07", "cash", 0.340245)],
    "E17b-26": [("2025-11-27", "cash", 0.14023106424), ("2025-11-28", "stock", 1.10)],
    "E17b-27": [("2025-12-17", "cash", 0.369259)],
    "E17b-28": [("2025-11-10", "cash", 0.05215774063), ("2025-12-16", "cash", 0.18238868899), ("2025-12-18", "stock", 1.01)],
    "E17b-29": [("2026-01-06", "stock", 1.30), ("2026-03-24", "cash", 0.07576250819)],
    "E17b-30": [("2026-07-17", "cash", 0.251577)],
}


def main():
    dec = pl.read_csv(DEC, infer_schema_length=0).select("id", "company_id", "formation_date", "ticker", "provider_symbol")
    form = pl.read_parquet(FORM).filter(pl.col("horizon_months") == 3)
    yahoo = pl.scan_parquet(YAH)
    cot_years = {}
    rows = []
    for r in dec.iter_rows(named=True):
        f = form.filter(pl.col("company_id") == r["company_id"], pl.col("formation_date") == D(r["formation_date"]))
        assert f.height == 1, r["id"]
        f = f.row(0, named=True)
        entry, exit_ = f["entry"], f["exit"]
        sym = f["provider_symbol"]
        tk = sym.replace(".SA", "")
        years = range(entry.year - (1 if entry.month == 1 else 0), exit_.year + 1)
        c = pl.concat([cot_years.setdefault(y, pl.read_parquet(COT / f"COTAHIST_VISTA_{y}.parquet",
                       columns=["date", "bdi_code", "market_type_code", "ticker", "share_spec", "dist_number", "close_raw", "quantity", "source_line", "source_file"]))
                       .filter(pl.col("ticker") == tk) for y in years])
        c = c.filter(pl.col("bdi_code") == "02", pl.col("market_type_code") == "010").with_columns(pl.col("date").str.to_date()).sort("date")
        assert not c["date"].is_duplicated().any()
        c = c.with_columns(prev_dist=pl.col("dist_number").shift(1), prev_close=pl.col("close_raw").shift(1), prev_date=pl.col("date").shift(1))
        ce = c.filter(pl.col("date") == entry).row(0, named=True)
        cx = c.filter(pl.col("date") == exit_).row(0, named=True)
        inwin = c.filter(pl.col("date") > entry, pl.col("date") <= exit_)
        dist_changes = inwin.filter(pl.col("dist_number") != pl.col("prev_dist"))
        evs = [(D(e), k, v) for e, k, v in EV[r["id"]]]
        ev_dates = {e for e, _, _ in evs}
        # Every COTAHIST distribution change in the window must be a documented event, and every event date must be one.
        undocumented = [str(d) for d in dist_changes["date"].to_list() if d not in ev_dates]
        not_in_cot = [str(e) for e in ev_dates if e not in set(dist_changes["date"].to_list())]
        # Documental (no reinvestment) and reinvested-at-ex.
        shares, cash, reinv_mult, ev_detail = 1.0, 0.0, 1.0, []
        y = yahoo.filter(pl.col("provider_symbol") == sym).select("date", "close", "adjusted_close", "volume").collect().sort("date")
        y = y.with_columns(rr=pl.col("adjusted_close") / pl.col("close")).with_columns(f=pl.col("rr").shift(1) / pl.col("rr"))
        for e, kind, v in sorted(evs):
            bar = c.filter(pl.col("date") == e).row(0, named=True)
            yb = y.filter(pl.col("date") == e)
            yf = yb["f"][0] if yb.height else None
            if kind == "stock":
                shares *= v
                ev_detail.append(dict(ex=str(e), tipo="acoes", fator=v, com=str(bar["prev_date"]), spec=bar["share_spec"], dist=f"{bar['prev_dist']}->{bar['dist_number']}",
                                      queda_bruta=bar["close_raw"] / bar["prev_close"]))
            else:
                cash += v * shares
                reinv_mult *= 1 + v / bar["prev_close"]
                dy = bar["prev_close"] * (1 - yf) if yf is not None else None
                ev_detail.append(dict(ex=str(e), tipo="dinheiro", valor=v, acoes=shares, com=str(bar["prev_date"]), spec=bar["share_spec"],
                                      dist=f"{bar['prev_dist']}->{bar['dist_number']}", pre_ex=bar["prev_close"], yahoo_D_bruto=dy,
                                      yahoo_dif_rel=(dy - v) / bar["prev_close"] if dy is not None else None))
        doc = (cx["close_raw"] * shares + cash) / ce["close_raw"] - 1
        reinv = cx["close_raw"] * shares * reinv_mult / ce["close_raw"] - 1
        # Yahoo factors in the window (adjusted/close ratio changes) vs documented cash events.
        yw = y.filter(pl.col("date") > entry, pl.col("date") <= exit_)
        yfac = [str(d) for d, ff in zip(yw["date"], yw["f"]) if ff is not None and abs(ff - 1) > 1e-6]
        cash_dates = sorted(str(e) for e, k, _ in evs if k == "cash" and entry < e <= exit_)
        # Yahoo return recomputed from the price file; endpoints k = COTAHIST/Yahoo against the documented stock factors.
        ye = y.filter(pl.col("date") == entry).row(0, named=True)
        yx = y.filter(pl.col("date") == exit_).row(0, named=True)
        yret = yx["adjusted_close"] / ye["adjusted_close"] - 1
        k_e, k_x = ce["close_raw"] / ye["close"], cx["close_raw"] / yx["close"]
        k_expected_ratio = shares  # k_entry / k_exit should equal the product of stock factors inside the window
        # All bars in window: k normalised by stock factors after each date, deviation from the window median.
        kk = c.filter(pl.col("date") >= entry, pl.col("date") <= exit_).join(y.select("date", "close"), on="date", how="inner")
        kk = kk.with_columns(k=pl.col("close_raw") / pl.col("close"))
        stock = [(e, v) for e, kd, v in evs if kd == "stock"]
        kk = kk.with_columns(kn=pl.col("k") / pl.Series([float(__import__("math").prod([v for e, v in stock if e > d])) for d in kk["date"]]))
        med = kk["kn"].median()
        kk = kk.with_columns(dev=(pl.col("kn") / med).log().abs())
        worst = kk.sort("dev", descending=True).head(3).select("date", "close_raw", "close", "k", "dev").to_dicts()
        rows.append(dict(id=r["id"], company_id=r["company_id"], formation_date=r["formation_date"], ticker=tk, provider_symbol=sym,
                         entry=str(entry), exit=str(exit_), entrada_close=ce["close_raw"], entrada_qtd=ce["quantity"], entrada_linha=ce["source_line"],
                         entrada_arquivo=ce["source_file"], saida_close=cx["close_raw"], saida_qtd=cx["quantity"], saida_linha=cx["source_line"],
                         saida_arquivo=cx["source_file"], acoes=shares, caixa=cash, ret_doc=doc, ret_reinv=reinv, ret_yahoo_form=f["return_yahoo_adj"],
                         ret_yahoo_precos=yret, status=f["return_status"], dif_pp=(doc - f["return_yahoo_adj"]) * 100,
                         dif_reinv_pp=(reinv - f["return_yahoo_adj"]) * 100, mudancas_dist=[str(d) for d in dist_changes["date"].to_list()],
                         mudanca_sem_documento=undocumented, evento_sem_mudanca=not_in_cot, fatores_yahoo=yfac, proventos_doc=cash_dates,
                         k_entrada=k_e, k_saida=k_x, k_razao_vs_eventos=(k_e / k_x) / k_expected_ratio, max_desvio_k_log=kk["dev"].max(),
                         piores_k=worst, eventos=ev_detail))
    (OUT / "recalc.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    t = pl.DataFrame([{k: v for k, v in x.items() if not isinstance(v, (list, dict))} for x in rows])
    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260)
    print(t.select("id", "ticker", "entry", "exit", "entrada_close", "entrada_qtd", "saida_close", "saida_qtd", "acoes", "caixa", "ret_doc", "ret_yahoo_form",
                   "ret_yahoo_precos", "dif_pp", "dif_reinv_pp", "k_razao_vs_eventos", "max_desvio_k_log"))
    for x in rows:
        flag = []
        if x["mudanca_sem_documento"] or x["evento_sem_mudanca"]:
            flag.append(f"dist: sem doc {x['mudanca_sem_documento']} evento sem mudança {x['evento_sem_mudanca']}")
        if x["fatores_yahoo"] != x["proventos_doc"]:
            flag.append(f"fatores Yahoo {x['fatores_yahoo']} x proventos {x['proventos_doc']}")
        ev = "; ".join(f"{e['ex']} {e['tipo']} {e.get('valor', e.get('fator'))} com {e['com']} [{e['spec']} {e['dist']}]"
                       + (f" YahooD {e['yahoo_D_bruto']:.6f} dif {e['yahoo_dif_rel']:.1e}" if e.get('yahoo_D_bruto') is not None else "")
                       + (f" Yahoo sem barra no ex" if e['tipo'] == 'dinheiro' and e.get('yahoo_D_bruto') is None else "") for e in x["eventos"])
        print(x["id"], x["ticker"], "|", ev, "|", " || ".join(flag) if flag else "ok")


if __name__ == "__main__":
    main()
