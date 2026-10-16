"""Etapa 2: recálculo independente por janela (COTAHIST, eventos B3, série B3)."""
import json, os, re, datetime as dt
import pandas as pd
import pyarrow.dataset as ds

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
R = os.path.join(ROOT, "data", "research")
E = os.path.join(ROOT, r"data\audits\revisao_v11_20261004\evidencias\E03b_pendencias_proventos")
SCR = os.path.dirname(__file__)

dec = pd.read_csv(os.path.join(E, "decisoes.csv"), dtype={"formation_date": str})
cor = pd.read_csv(os.path.join(E, "correcoes.csv"), dtype={"formation_date": str})
auto = pd.read_csv(os.path.join(E, "autoconferencia.csv"), dtype={"formation_date": str})

ev_d = pd.concat([pd.read_parquet(os.path.join(R, "eventos_b3_20261002", "eventos_dinheiro.parquet")).assign(src="b3"),
                  pd.read_parquet(os.path.join(R, "eventos_b3_recuperadas_20261003", "eventos_dinheiro.parquet")).assign(src="rec")])
ev_a = pd.concat([pd.read_parquet(os.path.join(R, "eventos_b3_20261002", "eventos_acoes.parquet")).assign(src="b3"),
                  pd.read_parquet(os.path.join(R, "eventos_b3_recuperadas_20261003", "eventos_acoes.parquet")).assign(src="rec")])
for c in ["lastDatePriorEx", "dateApproval"]:
    ev_d[c + "_d"] = pd.to_datetime(ev_d[c], format="%d/%m/%Y", errors="coerce")
ev_a["lastDatePrior_d"] = pd.to_datetime(ev_a["lastDatePrior"], format="%d/%m/%Y", errors="coerce")
num = lambda s: float(str(s).replace(".", "").replace(",", ".")) if pd.notna(s) and str(s).strip() != "" else None

SER = {"b3": os.path.join(R, "serie_b3_20261002", "series_b3.parquet"),
       "rec": os.path.join(R, "serie_b3_recuperadas_20261003", "series_b3.parquet")}


def cotahist(tickers, d0, d1):
    out = []
    for y in range(d0.year, d1.year + 1):
        f = os.path.join(R, "cotahist_vista_v11_20261004", "anos", f"COTAHIST_VISTA_{y}.parquet")
        t = ds.dataset(f).to_table(
            columns=["date", "ticker", "bdi_code", "share_spec", "close_raw", "close_per_unit", "quote_factor", "quantity", "volume",
                     "dist_number", "isin", "source_line", "trades_count"],
            filter=ds.field("ticker").isin(tickers) & (ds.field("date") >= str(d0)) & (ds.field("date") <= str(d1))).to_pandas()
        out.append(t)
    return pd.concat(out).sort_values(["ticker", "date"]).reset_index(drop=True)


def serie(ticker, d0, d1):
    for k, f in SER.items():
        t = ds.dataset(f).to_table(filter=(ds.field("ticker") == ticker) & (ds.field("date") >= d0) & (ds.field("date") <= d1)).to_pandas()
        if len(t):
            return k, t.sort_values("date").reset_index(drop=True)
    return None, None


def parse_aviso(s):
    res = []
    if pd.isna(s):
        return res
    for part in str(s).split(" | "):
        m = re.match(r"(\d{4}-\d{2}-\d{2}): R\$ ([\d\.,]+)", part)
        if m:
            res.append((m.group(1), float(m.group(2).replace(".", "").replace(",", "."))))
    return res


def parse_acoes(s):
    res = []
    if pd.isna(s):
        return res
    for part in str(s).split(" | "):
        m = re.match(r"(\d{4}-\d{2}-\d{2}): ([\d\.,]+) ação\(ões\) (.+?) por ação", part)
        if m:
            res.append((m.group(1), float(m.group(2).replace(".", "").replace(",", ".")), m.group(3)))
    return res


out = []
for _, d in dec.iterrows():
    ent = dt.date.fromisoformat(d.entry); ex = dt.date.fromisoformat(d.exit)
    tk = auto.loc[auto.id == d.id, "cotahist_ticker"].iloc[0] if (auto.id == d.id).any() else d.ticker
    code = tk[:4]
    tks = [tk]
    acoes = parse_acoes(d.eventos_acoes)
    for a in acoes:
        m = re.search(r"([A-Z]{4}\d{1,2})", a[2])
        if m and m.group(1) != tk:
            tks.append(m.group(1))
    ch = cotahist(tks, ent - dt.timedelta(days=12), ex)
    c = ch[ch.ticker == tk]
    c = c[c.bdi_code == "02"] if (c.bdi_code == "02").any() else c
    win = c[(c.date >= d.entry) & (c.date <= d.exit)]
    pre = c[c.date < d.entry]
    r = {"id": d.id, "ticker": tk, "fd": d.formation_date, "entry": d.entry, "exit": d.exit, "decisao": d.decisao}
    r["bdi"] = sorted(ch[ch.ticker == tk].bdi_code.unique().tolist())
    r["dup_dias"] = int(c.date.duplicated().sum())
    e_row = c[c.date == d.entry]; x_row = c[c.date == d.exit]
    r["P_entry"] = float(e_row.close_per_unit.iloc[0]) if len(e_row) else None
    r["P_exit"] = float(x_row.close_per_unit.iloc[0]) if len(x_row) else None
    r["Q_entry"] = int(e_row.quantity.iloc[0]) if len(e_row) else None
    r["Q_exit"] = int(x_row.quantity.iloc[0]) if len(x_row) else None
    r["qf"] = sorted(c.quote_factor.unique().tolist())
    # marks / dist changes within window (including entry day vs previous)
    cc = c.reset_index(drop=True)
    marks = []
    for i in range(1, len(cc)):
        if cc.date[i] < d.entry or cc.date[i] > d.exit:
            continue
        if cc.dist_number[i] != cc.dist_number[i - 1] or cc["isin"][i] != cc["isin"][i - 1]:
            marks.append({"date": cc.date[i], "spec": cc.share_spec[i], "dist": f"{cc.dist_number[i-1]}->{cc.dist_number[i]}",
                          "prior": float(cc.close_per_unit[i - 1]), "close": float(cc.close_per_unit[i]), "line": int(cc.source_line[i]),
                          "isin": cc["isin"][i]})
    r["marcas"] = marks
    # B3 raw cash events with data-com in [entry-1 pregão .. exit-1]
    evc = ev_d[(ev_d.code == code)]
    evw = evc[(evc.lastDatePriorEx_d >= pd.Timestamp(ent - dt.timedelta(days=12))) & (evc.lastDatePriorEx_d <= pd.Timestamp(ex))]
    r["b3_cash"] = [{"tipo": x.typeStock, "aprov": x.dateApproval, "com": x.lastDatePriorEx, "valor": x.valueCash, "acao": x.corporateAction,
                     "prior": x.closingPricePriorExDate, "src": x.src} for x in evw.itertuples()]
    eva = ev_a[(ev_a.code == code)]
    evaw = eva[(eva.lastDatePrior_d >= pd.Timestamp(ent - dt.timedelta(days=40))) & (eva.lastDatePrior_d <= pd.Timestamp(ex + dt.timedelta(days=5)))]
    r["b3_acoes"] = [{"isin": x.isinCode, "label": x.label, "fator": x.factor, "com": x.lastDatePrior, "aprov": x.approvedOn, "src": x.src} for x in evaw.itertuples()]
    # series
    sk, s = serie(tk, ent - dt.timedelta(days=5), ex)
    r["serie_arquivo"] = sk
    if s is not None:
        s["date"] = s.date.astype(str)
        se = s[s.date == d.entry]; sx = s[s.date == d.exit]
        r["S_entry"] = float(se.adjusted_close.iloc[0]) if len(se) else None
        r["S_exit"] = float(sx.adjusted_close.iloc[0]) if len(sx) else None
        r["S_seg_entry"] = int(se.adjustment_segment.iloc[0]) if len(se) else None
        r["S_seg_exit"] = int(sx.adjustment_segment.iloc[0]) if len(sx) else None
        r["S_vol_entry"] = int(se.volume.iloc[0]) if len(se) else None
        r["S_vol_exit"] = int(sx.volume.iloc[0]) if len(sx) else None
        r["S_close_entry"] = float(se.close.iloc[0]) if len(se) else None
        r["S_close_exit"] = float(sx.close.iloc[0]) if len(sx) else None
        sw = s[(s.date > d.entry) & (s.date <= d.exit)]
        r["S_eventos"] = [{"date": x.date, "cash": x.cash_per_share, "ratio": x.share_ratio, "brk": bool(x.event_break), "reason": x.break_reason,
                           "marks": x.ex_marks, "events": x.events, "seg": int(x.adjustment_segment)} for x in sw.itertuples()
                          if x.cash_event or x.ratio_event or x.event_break or x.distribution_changed or (isinstance(x.break_reason, str))]
        r["S_segs"] = sorted(sw.adjustment_segment.unique().tolist())
        r["S_n"] = len(sw)
        r["S_price_source"] = sorted(s.price_source.unique().tolist())
        r["S_close_eq_cotahist"] = bool(((s.merge(c[["date", "close_per_unit"]], on="date").eval("close - close_per_unit")).abs() < 1e-9).all())
    # independent recomputation
    av = parse_aviso(d.proventos_aviso)
    r["aviso"] = av
    r["acoes"] = acoes
    if r["P_entry"] and r["P_exit"]:
        cdates = cc.date.tolist()
        f_re = 1.0
        detail = []
        for exd, D in av:
            if exd <= d.entry or exd > d.exit:
                detail.append((exd, D, "fora"))
                continue
            i = cdates.index(exd) if exd in cdates else None
            if i is None:
                detail.append((exd, D, "sem pregão")); continue
            Pp = float(cc.close_per_unit[i - 1])
            f_re *= Pp / (Pp - D)
            detail.append((exd, D, Pp))
        r["indep_reinv"] = r["P_exit"] / r["P_entry"] * f_re - 1 if not acoes else None
        r["indep_det"] = detail
        Dsum = sum(D for exd, D in av if d.entry < exd <= d.exit)
        r["Dsum"] = Dsum
        r["indep_sem_reinv"] = (r["P_exit"] + Dsum) / r["P_entry"] - 1
        r["P_outras"] = {}
        for t2 in tks[1:]:
            x2 = ch[(ch.ticker == t2) & (ch.date == d.exit) & (ch.bdi_code == "02")]
            r["P_outras"][t2] = float(x2.close_per_unit.iloc[0]) if len(x2) else None
    cr = cor[(cor.company_id == d.company_id) & (cor.formation_date == d.formation_date)]
    if len(cr):
        cr = cr.iloc[0]
        r["cor"] = {k: (cr[k] if not hasattr(cr[k], "item") else cr[k].item()) for k in
                    ["entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment", "exit_segment", "return",
                     "provider_symbol", "correction_type"]}
    out.append(r)
    print(d.id, tk, "ok", flush=True)

json.dump(out, open(os.path.join(SCR, "etapa2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
