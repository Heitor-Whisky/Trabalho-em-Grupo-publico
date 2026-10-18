"""Auditoria independente v12.3 - área 2: capitalização (valor de mercado) da base.

Executar da raiz do projeto:
    PYTHONUTF8=1 MKL_THREADING_LAYER=sequential python data/audits/auditoria_independente_v12_3_20261018/auditar_capitalizacao.py
Lê a base v12.3 e a v12.2, as duas cópias do FF3 (v12.2 de origem e v12.3 corrigida), a COTAHIST bruta (só os papéis citados,
via scan com filtro) e o painel contábil v12 (só Odontoprev). Não usa o detector oficial: os sinais são refeitos aqui.
Saídas nesta pasta: cap_sinais_v12_3.csv, cap_sinais_mercado_sem_destino.csv, cap_direitos_economicos.csv, cap_on_sem_preco_outras.csv,
cap_cotahist_conferencia.csv, resultado_capitalizacao.json.
"""
import calendar
import datetime
import hashlib
import json
import math
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/auditoria_independente_v12_3_20261018"
B3 = ROOT / "data/exports/mestrado_didatico_v12_3_20261018/base_principal.parquet"
B2 = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
CAP3 = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/capitalizacao_documental_contemporanea.parquet"
CAP2 = ROOT / "data/research/ff3_capitalizacao_v12_2_20261017/capitalizacao_documental_contemporanea.parquet"
CORR = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv"
CLASS = ROOT / "data/audits/didatico_v12_3_20261018/capitalizacao/classificacao.csv"
COT = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
PANEL = ROOT / "data/exports/v12_20261017/painel_fundamentos.parquet"
CLASSES = ["ON", "PN", "PNA", "PNB", "PNC", "PND"]
GOL, AZUL, TF, ODPV, CMIN, IGUA = "BR_CVM_019569", "BR_CVM_024112", "BR_CVM_025208", "BR_CVM_020125", "BR_CVM_025585", "BR_CVM_008672"
RATIO = {GOL: 35, AZUL: 75, TF: 10}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def base(path):
    cols = ["company_id", "name", "ticker", "formation_date", "market_value", "market_value_date", "assets", "equity_total", "bm",
            "return_future_pct", "entry_adjusted_close", "complete_mercado", "complete_basico"]
    b = pl.read_parquet(path, columns=cols).with_columns(pl.col("formation_date").cast(pl.Date), pl.col("market_value_date").cast(pl.Date))
    return b.sort("company_id", "formation_date").with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes"))


def signals(b):
    """Own detector: residual vs the previous window's return between 3-month neighbours, reverting jumps, level and repeated ME."""
    months = pl.col("formation_date").dt.year() * 12 + pl.col("formation_date").dt.month()
    b = b.with_columns(months.alias("_m"))
    b = b.with_columns([pl.col(c).shift(1).over("company_id").alias(f"_p_{c}") for c in ["_m", "market_value", "return_future_pct", "entry_adjusted_close"]])
    b = b.with_columns(pl.when((pl.col("_m") - pl.col("_p__m")) == 3).then(
        (pl.col("market_value") / pl.col("_p_market_value")).log() - (1 + pl.col("_p_return_future_pct") / 100).log()).alias("res"))
    out = []
    for (cid,), g in b.partition_by("company_id", as_dict=True).items():
        rows = g.to_dicts()
        for i, r in enumerate(rows):
            res = r["res"]
            if res is not None and math.isfinite(res) and abs(res) > 1:
                rev = None
                total = res
                for j in range(i + 1, min(i + 3, len(rows))):
                    s = rows[j]["res"]
                    if s is None or not math.isfinite(s):
                        break
                    total += s
                    if abs(total) < 0.5 and abs(s) > 0.5 and s * res < 0:
                        rev = rows[j]["ano_mes"]
                        break
                out.append(dict(company_id=cid, name=r["name"], ano_mes=r["ano_mes"], sinal="residuo_me", valor=round(res, 3), reverte_em=rev,
                                complete_mercado=r["complete_mercado"], market_value=r["market_value"]))
            if r["market_value"] and r["assets"] and r["market_value"] > 10 * r["assets"]:
                out.append(dict(company_id=cid, name=r["name"], ano_mes=r["ano_mes"], sinal="me_maior_10x_ativo", valor=round(r["market_value"] / r["assets"], 2),
                                reverte_em=None, complete_mercado=r["complete_mercado"], market_value=r["market_value"]))
            if r["bm"] is not None and 0 < r["bm"] < 0.05:
                out.append(dict(company_id=cid, name=r["name"], ano_mes=r["ano_mes"], sinal="bm_menor_0_05", valor=round(r["bm"], 4), reverte_em=None,
                                complete_mercado=r["complete_mercado"], market_value=r["market_value"]))
            if i and r["market_value"] is not None and r["market_value"] == r["_p_market_value"] and r["entry_adjusted_close"] and r["_p_entry_adjusted_close"] \
                    and abs(r["entry_adjusted_close"] / r["_p_entry_adjusted_close"] - 1) > 0.01:
                out.append(dict(company_id=cid, name=r["name"], ano_mes=r["ano_mes"], sinal="me_repetido", valor=None, reverte_em=None,
                                complete_mercado=r["complete_mercado"], market_value=r["market_value"]))
    return pl.DataFrame(out, schema={"company_id": pl.String, "name": pl.String, "ano_mes": pl.String, "sinal": pl.String, "valor": pl.Float64,
                                     "reverte_em": pl.String, "complete_mercado": pl.Boolean, "market_value": pl.Float64})


def cot(tickers, d0, d1):
    files = [COT / f"COTAHIST_VISTA_{y}.parquet" for y in range(int(d0[:4]), int(d1[:4]) + 1) if (COT / f"COTAHIST_VISTA_{y}.parquet").exists()]
    return (pl.scan_parquet(files).filter(pl.col("ticker").is_in(tickers) & (pl.col("bdi_code") == "02") & (pl.col("date") >= d0) & (pl.col("date") <= d1))
            .select("date", "ticker", "short_name", "isin", "close_per_unit", "quote_factor").collect().sort("ticker", "date"))


def close_on(tickers, date):
    """Last raw close per unit on or before date (within 20 days), per ticker."""
    d0 = (date - datetime.timedelta(days=20)).isoformat()
    c = cot(tickers, d0, date.isoformat())
    return {t: (g.tail(1)["close_per_unit"][0], g.tail(1)["date"][0]) for (t,), g in c.partition_by("ticker", as_dict=True).items()}


def main():
    res = {"inputs": {str(p.relative_to(ROOT)): sha(p) for p in [B3, B2, CAP3, CAP2, CORR, CLASS]}}
    b3, b2 = base(B3), base(B2)
    # units: market_value and assets both in R$ (CSN Mineração 03/2026: ME ~2.7e10 vs assets)
    cm = b3.filter((pl.col("company_id") == CMIN) & (pl.col("ano_mes") == "2026-03")).to_dicts()[0]
    res["unidades_csn_mineracao_2026_03"] = {"market_value": cm["market_value"], "assets": cm["assets"], "equity_total": cm["equity_total"]}

    # ---------- A. own detector on v12.3 and v12.2 market values
    s3, s2 = signals(b3), signals(b2)
    cls = pl.read_csv(CLASS, infer_schema_length=0).select("company_id", "ano_mes", pl.col("sinal").alias("sinal_oficial"), "destino", "motivo")
    cls_one = cls.group_by("company_id", "ano_mes").agg(pl.col("destino").unique().sort().str.join("|"), pl.col("motivo").first())
    s3 = s3.join(cls_one, on=["company_id", "ano_mes"], how="left").sort("company_id", "ano_mes", "sinal")
    s3.write_csv(OUT / "cap_sinais_v12_3.csv")
    summary = lambda s: s.group_by("sinal").agg(pl.len().alias("linhas"), pl.col("complete_mercado").sum().alias("no_mercado")).sort("sinal").to_dicts()
    res["sinais_v12_2_proprio"] = summary(s2)
    res["sinais_v12_3_proprio"] = summary(s3)
    rev3 = s3.filter(pl.col("reverte_em").is_not_null())
    res["saltos_que_revertem_v12_3"] = rev3.select("company_id", "name", "ano_mes", "valor", "reverte_em", "complete_mercado", "market_value").to_dicts()
    res["saltos_que_revertem_v12_2"] = s2.filter(pl.col("reverte_em").is_not_null()).height
    mk = s3.filter(pl.col("complete_mercado"))
    res["sinais_v12_3_no_mercado_linhas"] = mk.select("company_id", "ano_mes").unique().height
    res["sinais_v12_3_no_mercado_companhias"] = mk["company_id"].n_unique()
    res["sinais_v12_3_no_mercado_por_destino_oficial"] = mk.group_by(pl.col("destino").fill_null("sem_destino")).agg(pl.len()).sort("destino").to_dicts()
    nodest = mk.filter(pl.col("destino").is_null())
    nodest.write_csv(OUT / "cap_sinais_mercado_sem_destino.csv")
    res["sinais_v12_3_no_mercado_sem_destino"] = nodest.select("company_id", "name", "ano_mes", "sinal", "valor").to_dicts()
    res["residuo_maior_1_no_mercado"] = mk.filter(pl.col("sinal") == "residuo_me").select("company_id", "name", "ano_mes", "valor", "destino").to_dicts()
    res["me_maior_10x_ativo_no_mercado"] = mk.filter(pl.col("sinal") == "me_maior_10x_ativo").group_by("company_id", "name").agg(
        pl.len().alias("linhas"), pl.col("valor").max().alias("max_me_ativo"), pl.col("destino").first()).sort("company_id").to_dicts()

    # ---------- B. economic-rights ratio (rule 0)
    cols = ["company_id", "ano_mes", "finalidade", "q_ON", "q_PN_total", "p_ON", "me_ON", "preco_mais_liquida", "me_documental"]
    c2 = pl.read_parquet(CAP2, columns=cols).filter(pl.col("finalidade") == "mensal")
    c3 = pl.read_parquet(CAP3, columns=cols).filter(pl.col("finalidade") == "mensal")
    j = c2.join(c3.select("company_id", "ano_mes", pl.col("me_ON").alias("me_ON3"), pl.col("me_documental").alias("me3")), on=["company_id", "ano_mes"])
    j = j.with_columns((pl.col("me_ON") / pl.col("me_ON3")).alias("razao_aplicada"))
    er = j.filter(pl.col("company_id").is_in(list(RATIO))).with_columns(
        (pl.col("razao_aplicada").is_not_null() & pl.col("razao_aplicada").is_not_nan() & ((pl.col("razao_aplicada") - 1).abs() > 1e-9)).alias("corrigido"),
        (pl.col("p_ON").is_null() & (pl.col("q_ON") > 0) & (pl.col("q_PN_total") > 0)).alias("on_sem_preco_com_pn"))
    er.sort("company_id", "ano_mes").write_csv(OUT / "cap_direitos_economicos.csv")
    chk = {}
    for cid, r in RATIO.items():
        g = er.filter(pl.col("company_id") == cid)
        corr = g.filter(pl.col("corrigido"))
        chk[cid] = {"razao_esperada": r, "meses_corrigidos": corr.height,
                    "primeiro": corr["ano_mes"].min(), "ultimo": corr["ano_mes"].max(),
                    "razoes_distintas": sorted({round(x, 6) for x in corr["razao_aplicada"].to_list()}),
                    "corrigidos_com_preco_proprio_ON": corr.filter(pl.col("p_ON").is_not_null()).height,
                    "on_sem_preco_com_pn_nao_corrigidos": g.filter(pl.col("on_sem_preco_com_pn") & ~pl.col("corrigido")).select("ano_mes").to_series().to_list(),
                    "on_avaliada_ao_preco_da_pn_no_v12_2": corr.filter(((pl.col("me_ON") / (pl.col("q_ON") * pl.col("preco_mais_liquida"))) - 1).abs() < 1e-9).height}
    res["direitos_economicos_ff3"] = chk
    tk = cot(["GOLL3", "AZUL3", "TFCO3", "GOLL4", "AZUL4", "TFCO4"], "2010-01-01", "2026-12-31")
    res["cotahist_sessoes_por_papel"] = tk.group_by("ticker").agg(pl.len().alias("sessoes"), pl.col("date").min().alias("primeira"),
                                                                     pl.col("date").max().alias("ultima")).sort("ticker").to_dicts()
    # Gol: the 2016-04 split of ON and the 2018-05 conversion ON->PN (consistency with 35:1)
    gq = c2.filter(pl.col("company_id") == GOL).sort("ano_mes").with_columns(pl.col("q_ON").shift(1).alias("q_ON_ant"), pl.col("q_PN_total").shift(1).alias("q_PN_ant"))
    res["gol_eventos_quantidade"] = gq.filter(pl.col("ano_mes").is_in(["2016-04", "2018-05"])).select(
        "ano_mes", "q_ON_ant", "q_ON", "q_PN_ant", "q_PN_total").with_columns(
        (pl.col("q_ON_ant") / pl.col("q_ON")).alias("razao_on"), ((pl.col("q_ON_ant") - pl.col("q_ON")) / (pl.col("q_PN_total") - pl.col("q_PN_ant"))).alias("on_por_pn_convertida")).to_dicts()
    flagged = pl.read_parquet(B3, columns=["company_id", "formation_date", "capitalizacao_direitos_economicos", "equity_total", "complete_mercado"]).filter(
        pl.col("capitalizacao_direitos_economicos").fill_null(False))
    res["base_linhas_direitos_economicos"] = flagged.group_by("company_id").agg(
        pl.len().alias("linhas"), (pl.col("equity_total") > 0).sum().alias("pl_positivo"), pl.col("complete_mercado").sum().alias("no_mercado")).sort("company_id").to_dicts()
    # other companies whose ON (no own price) is valued at the PN price by the FF3 convention, in base formation months
    other = c3.filter(pl.col("p_ON").is_null() & (pl.col("q_ON") > 0) & (pl.col("q_PN_total") > 0) & ~pl.col("company_id").is_in(list(RATIO)))
    ob = b3.join(other.select("company_id", "ano_mes", (pl.col("me_ON") / pl.col("me_documental")).alias("peso_on_no_me")), on=["company_id", "ano_mes"])
    obs = ob.group_by("company_id", "name").agg(pl.len().alias("linhas"), pl.col("complete_mercado").sum().alias("no_mercado"),
                                                 pl.col("peso_on_no_me").mean().alias("peso_medio_on")).sort("linhas", descending=True)
    obs.write_csv(OUT / "cap_on_sem_preco_outras.csv")
    res["outras_on_sem_preco_convencao_ff3"] = {"companhias": obs.height, "linhas": int(obs["linhas"].sum()), "no_mercado": int(obs["no_mercado"].sum())}

    # ---------- C. COTAHIST spot checks: ME = sum q_class(v12.3 FF3) x raw close on the market_value_date
    full = ["company_id", "ano_mes", "finalidade"] + [f"q_{c}" for c in CLASSES] + [f"p_{c}" for c in CLASSES] + ["me_documental"]
    f3 = pl.read_parquet(CAP3, columns=full).filter(pl.col("finalidade") == "mensal")
    f2 = pl.read_parquet(CAP2, columns=full).filter(pl.col("finalidade") == "mensal")
    cases = [  # company, ano_mes, {class: ticker or (unit ticker logic)}, note
        (CMIN, "2026-02", {"ON": "CMIN3"}, "mês anterior, sem correção"),
        (CMIN, "2026-03", {"ON": "CMIN3"}, "escala ×10 corrigida"),
        (CMIN, "2026-06", {"ON": "CMIN3"}, "mês seguinte, sem correção"),
        (IGUA, "2021-12", {"ON": "IGTI3", "PN": "IGTI11"}, "escala ×10 corrigida (PN pela unit: (IGTI11 − IGTI3)/2)"),
        (IGUA, "2022-03", {"ON": "IGTI3", "PN": "IGTI11"}, "depois da volta"),
        (IGUA, "2022-06", {"ON": "IGTI3", "PN": "IGTI11"}, "PN sem preço próprio no FF3"),
        (IGUA, "2022-09", {"ON": "IGTI3", "PN": "IGTI11"}, "PN sem preço próprio no FF3?"),
        (IGUA, "2022-12", {"ON": "IGTI3", "PN": "IGTI11"}, "IGTI4 já negocia: o FF3 usa o preço próprio da PN"),
        (GOL, "2016-03", {"ON": "GOLL4", "PN": "GOLL4"}, "antes do desdobramento das ON (sem razão)"),
        (GOL, "2016-06", {"ON": "GOLL4", "PN": "GOLL4"}, "razão 1/35"),
        (GOL, "2019-12", {"ON": "GOLL4", "PN": "GOLL4"}, "razão 1/35"),
        (AZUL, "2019-12", {"ON": "AZUL4", "PN": "AZUL4"}, "razão 1/75"),
        (AZUL, "2024-12", {"ON": "AZUL4", "PN": "AZUL4"}, "razão 1/75"),
        (TF, "2022-12", {"ON": "TFCO4", "PN": "TFCO4"}, "razão 1/10"),
        (TF, "2025-12", {"ON": "TFCO4", "PN": "TFCO4"}, "razão 1/10"),
        (ODPV, "2026-03", {"ON": "ODPV3"}, "antes da restrição"),
        (ODPV, "2026-06", {"ON": "SAUD3"}, "restrita (caso examinado)"),
    ]
    b3i = {(r["company_id"], r["ano_mes"]): r for r in b3.to_dicts()}
    b2i = {(r["company_id"], r["ano_mes"]): r for r in b2.to_dicts()}
    rows = []
    for cid, am, tick, note in cases:
        r3, r2 = b3i.get((cid, am)), b2i.get((cid, am))
        q3 = f3.filter((pl.col("company_id") == cid) & (pl.col("ano_mes") == am)).to_dicts()
        q2 = f2.filter((pl.col("company_id") == cid) & (pl.col("ano_mes") == am)).to_dicts()
        if not q3:
            continue
        q3, q2 = q3[0], q2[0]
        y, m = map(int, am.split("-"))
        month_end = datetime.date(y, m, calendar.monthrange(y, m)[1])
        date = (r3 or {}).get("market_value_date") or month_end  # non-formation month: the month end
        px = close_on(sorted(set(tick.values())), date)
        price = {}
        for cl, t in tick.items():
            if t not in px:
                continue
            p = px[t][0]
            if cid == IGUA and cl == "PN":  # unit = 1 ON + 2 PN
                if "IGTI3" in px:
                    p = (px["IGTI11"][0] - px["IGTI3"][0]) / 2
            price[cl] = p
        ratio = RATIO.get(cid, 1) if cid != GOL or am >= "2016-04" else 1
        if cid == AZUL and am >= "2026-01":
            ratio = 1
        me_cot = 0.0
        for cl in ["ON", "PN"]:
            q = q3.get(f"q_{cl}") if cl == "ON" else sum((q3.get(f"q_{c}") or 0) for c in CLASSES if c != "ON")
            if q and cl in price:
                me_cot += q * price[cl] / (ratio if (cl == "ON" and cid in RATIO and ratio != 1) else 1)
        q_on2 = q2.get("q_ON")
        rows.append(dict(company_id=cid, ano_mes=am, nota=note, data_preco=str(date), precos=json.dumps({t: [v[0], str(v[1])] for t, v in px.items()}),
                         q_ON_v12_2=q_on2, q_ON_v12_3=q3.get("q_ON"), q_PN_v12_3=sum((q3.get(f"q_{c}") or 0) for c in CLASSES if c != "ON"),
                         razao_direitos=ratio, me_cotahist=me_cot or None, me_ff3_v12_3=q3.get("me_documental"), me_ff3_v12_2=q2.get("me_documental"),
                         market_value_base_v12_3=(r3 or {}).get("market_value"), market_value_base_v12_2=(r2 or {}).get("market_value"),
                         razao_base_v12_3_cotahist=((r3 or {}).get("market_value") or float("nan")) / me_cot if me_cot else None,
                         assets=(r3 or {}).get("assets"), equity_total=(r3 or {}).get("equity_total")))
    sc = pl.DataFrame(rows, infer_schema_length=None)
    sc.write_csv(OUT / "cap_cotahist_conferencia.csv")
    res["conferencia_cotahist"] = sc.to_dicts()

    # Odontoprev: ticker/ISIN change in COTAHIST and accounting jump in the next statement (evidence of a corporate event)
    od = cot(["ODPV3", "SAUD3"], "2026-04-28", "2026-05-08")
    res["odontoprev_cotahist_troca"] = [dict(r) for r in od.to_dicts()]
    acc = pl.scan_parquet(PANEL).filter(pl.col("company_id") == ODPV).select("reference_date", "knowledge_date", "assets", "equity_total").collect().sort("reference_date").tail(3)
    res["odontoprev_contabil"] = acc.to_dicts()
    odq = f2.filter((pl.col("company_id") == ODPV) & (pl.col("ano_mes") >= "2026-03") & (pl.col("ano_mes") <= "2026-09")).select("ano_mes", "q_ON", "p_ON", "me_documental")
    res["odontoprev_ff3_quantidades"] = odq.to_dicts()
    odb = b3.filter((pl.col("company_id") == ODPV) & (pl.col("ano_mes") == "2026-06")).select("ano_mes", "ticker", "market_value", "assets", "equity_total", "complete_basico", "complete_mercado")
    res["odontoprev_linha_2026_06"] = odb.to_dicts()
    # Veste and Infracommerce: raw price jump (reverse split) timing
    res["veste_preco_bruto"] = cot(["VSTE3"], "2023-01-25", "2023-03-03").select("date", "close_per_unit").filter(
        pl.col("date").is_in(["2023-01-31", "2023-02-01", "2023-02-02", "2023-02-28", "2023-03-01"]) | (pl.col("date") == pl.col("date").max())).to_dicts()
    vc = cot(["VSTE3"], "2023-01-25", "2023-03-31")
    vc = vc.with_columns((pl.col("close_per_unit") / pl.col("close_per_unit").shift(1)).alias("r"))
    res["veste_maior_salto_diario"] = vc.sort("r", descending=True, nulls_last=True).head(1).select("date", "close_per_unit", "r").to_dicts()
    ic = cot(["IFCM3"], "2025-10-15", "2025-12-31").with_columns((pl.col("close_per_unit") / pl.col("close_per_unit").shift(1)).alias("r"))
    res["infracommerce_maior_salto_diario"] = ic.sort("r", descending=True, nulls_last=True).head(1).select("date", "close_per_unit", "r").to_dicts()
    # Enjoei and Livetech (documented 'thousands' limitation): level of ME vs assets in their base rows
    for cid, nm in [("BR_CVM_025259", "enjoei"), ("BR_CVM_025895", "livetech")]:
        g = b3.filter(pl.col("company_id") == cid).select("ano_mes", "market_value", "assets", "complete_mercado").with_columns((pl.col("market_value") / pl.col("assets")).alias("me_ativo"))
        res[f"{nm}_me_ativo"] = {"linhas": g.height, "min": g["me_ativo"].min(), "max": g["me_ativo"].max(), "no_mercado": int(g["complete_mercado"].sum())}
    # ---------- D. classes without own price valued at another class's price (FF3 'estimada_*'), in base rows
    capf = pl.read_parquet(CAP3).filter(pl.col("finalidade") == "mensal")
    est = [f"estimada_{k}" for k in CLASSES if f"estimada_{k}" in capf.columns]
    jb = b3.join(capf.select(["company_id", "ano_mes"] + est), on=["company_id", "ano_mes"], how="left").with_columns(
        pl.any_horizontal([pl.col(e).fill_null(False) for e in est]).alias("_est"))
    by = jb.filter(pl.col("_est")).group_by("company_id", "name").agg(pl.len().alias("linhas"), pl.col("complete_mercado").sum().alias("no_mercado"),
                                                                       *[pl.col(e).sum() for e in est])
    ratios = []
    for r in by.to_dicts():
        g = capf.filter(pl.col("company_id") == r["company_id"])
        out_r = {}
        for k in CLASSES[1:]:
            pk = f"p_{k}"
            if pk in g.columns:
                both = g.filter(pl.col("p_ON").is_not_null() & pl.col(pk).is_not_null() & (pl.col("p_ON") > 0))
                if both.height:
                    out_r[k] = (round(float((both[pk] / both["p_ON"]).median()), 3), both.height)
        ratios.append(dict(company_id=r["company_id"], razao_mediana_preco_classe_sobre_ON=json.dumps(out_r)))
    by = by.join(pl.DataFrame(ratios, schema={"company_id": pl.String, "razao_mediana_preco_classe_sobre_ON": pl.String}), on="company_id", how="left").sort("no_mercado", descending=True)
    by.write_csv(OUT / "cap_classes_preco_emprestado.csv")
    res["classes_preco_emprestado"] = {"companhias": by.height, "linhas": int(by["linhas"].sum()), "no_mercado": int(by["no_mercado"].sum())}
    res["classes_preco_emprestado_detalhe"] = by.select("company_id", "name", "linhas", "no_mercado", "razao_mediana_preco_classe_sobre_ON").to_dicts()
    (OUT / "resultado_capitalizacao.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k not in ("inputs",)}, ensure_ascii=False, indent=1, default=str)[:20000])


if __name__ == "__main__":
    main()
