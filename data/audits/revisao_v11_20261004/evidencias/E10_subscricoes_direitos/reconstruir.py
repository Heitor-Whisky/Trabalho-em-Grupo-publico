# -*- coding: utf-8 -*-
"""E10: janelas da formação v9 com subscrição e reconstrução pelo preço OBSERVADO do direito.

Executar da raiz do projeto (somente leitura dos insumos; grava só em tabelas/ desta pasta):
    python data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/reconstruir.py

Universo de eventos (união, por companhia x formação x dia ex):
  (a) quebra da série B3 do papel (277 e recuperadas) com marca ex contendo S, qualquer motivo, em (entrada, saída];
  (b) registro SUBSCRICAO / PRIORIDADE SUBS / SUBS C/ RENUNC do suplemento B3 (respostas já coletadas, sha256 conferido
      contra o manifesto) cujo primeiro pregão do ISIN depois da data com cai em (entrada, saída];
  (c) início de sequência de marca ex S na COTAHIST (via série) em (entrada, saída];
  (d) GOL 31/03/2025 (troca GOLL4 -> GOLL54 e direito GOLL2 em 12/06/2025; a série GOLL4.B3 termina em 11/06/2025).
Direito: COTAHIST à vista v11, mesma raiz de 4 letras, especificação DIR, primeiro pregão em [ex - 3, ex + 30] dias.
  Objeto do direito pela especificação (ORD/PRE/P/A/P/B/UNT/DEB/BNS) ou, se vazia, pelo ISIN (10º-11º caracteres).
Proporção: percentual do registro B3 / 100 = direitos por ação antiga (1 direito = 1 ação nova; conferido em
  diagnostico_unidade_direito.csv). Valor = fechamento do direito no último pregão do direito ATÉ a saída da janela.
Reconstrução: entrada = fechamento bruto (série B3, por ação) na entrada; saída = N x fechamento bruto + proventos
  (B3, por ação detida) + direitos x preço observado; N acumula as razões registradas (desdobramento etc.).
Portão (regra iii do E04): um tick do direito x proporção / fechamento da véspera <= p95 do |retorno anormal| diário
  (log do papel - log do ^BVSP) nos 250 pregões anteriores ao dia ex.
Saídas: tabelas/eventos_reconstrucao.(csv|parquet), tabelas/janelas_reconstrucao.(csv|parquet),
        tabelas/diagnostico_unidade_direito.csv, tabelas/subscricoes_b3_supplement.csv, tabelas/direitos_barras.parquet.
"""
import datetime as dt
import glob
import hashlib
import json
import math
import os
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
TAB = PASTA / "tabelas"
TAB.mkdir(exist_ok=True)
RET = ROOT / "data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet"
PAINEL = ROOT / "data/audits/formacao_v9_20261003/resultado/painel_formacao.parquet"
AUDIT = ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
ALERTAS = ROOT / "data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet"
SERIES = {"277": ROOT / "data/research/serie_b3_20261002/series_b3.parquet",
          "recuperadas": ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"}
EVENTOS = [ROOT / "data/research/eventos_b3_20261002", ROOT / "data/research/eventos_b3_recuperadas_20261003"]
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
YAHOO = ROOT / "data/research/precos_yahoo_20261003/precos.parquet"
RETORNO_SO = {"instrument_or_return_unavailable", "invalid_prices_or_dates", "endpoint_not_observed"}
LABELS = {"SUBSCRICAO", "PRIORIDADE SUBS", "SUBS C/ RENUNC"}
TOL_MANTER = 0.01  # 1 pp: mesma tolerância da categoria "concordante" do cruzamento Yahoo x B3
GOL = ("BR_CVM_019569", dt.date(2025, 3, 31))
AVISOS = {}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def classe_isin(isin):
    """Classe pelo ISIN da ação: OR, PR, PA, PB, UNT (M1 ou 'UNT'); outro código = título não acionário (debênture etc.)."""
    isin = isin or ""
    c = isin[9:11]
    if c == "M1" or "UNT" in isin[6:9]:
        return "UNT"
    return c if c in ("OR", "PR", "PA", "PB") else "NAO_ACAO"


def proporcoes_avisos():
    """Proporções lidas nos avisos (tabelas/proporcoes_avisos.csv, montada por documentos.py e revisada à mão)."""
    f = TAB / "proporcoes_avisos.csv"
    if not f.exists():
        return {}
    t = pl.read_csv(f, try_parse_dates=True, infer_schema_length=0).with_columns(pl.col("data_ex").str.to_date())
    t = t.filter(pl.col("status") == "confirmado")
    return {(r["company_id"], r["data_ex"]): r for r in t.iter_rows(named=True)}


def objeto_direito(spec, isin):
    tok = (spec or "").replace("*", " ").split()
    w = tok[1] if len(tok) > 1 else ""
    m = {"ORD": "OR", "PRE": "PR", "P/A": "PA", "PA": "PA", "P/B": "PB", "PB": "PB", "PRB": "PB", "UNT": "UNT", "DEB": "DEB",
         "BNS": "BNS"}
    if w in m:
        return m[w]
    if w.startswith("D") and w[1:].isdigit():
        return "DEB"
    c = (isin or "")[9:11]
    return {"OR": "OR", "PR": "PR", "PA": "PA", "PB": "PB"}.get(c, "indefinido")


# ---------------------------------------------------------------- janelas
def janelas():
    r = pl.read_parquet(RET).filter(pl.col("provider_symbol").is_not_null())
    p = pl.scan_parquet(PAINEL).select("company_id", "formation_date", "name", "ticker", "isin", "share_class").collect()
    a = (pl.scan_parquet(AUDIT).select("company_id", "formation_date", "included_main", "primary_exclusion", "exclusion_reasons",
                                        "return_cross_check").collect().with_columns(pl.col("formation_date").cast(pl.Date)))
    w = r.join(p, on=["company_id", "formation_date"], how="left").join(a, on=["company_id", "formation_date"], how="left")
    so = pl.col("exclusion_reasons").list.eval(pl.element().is_in(list(RETORNO_SO))).list.all()
    return w.with_columns(
        pl.col("provider_symbol").str.replace(r"\.(SA|B3)$", "").alias("tk"),
        (pl.col("provider_symbol").str.replace(r"\.(SA|B3)$", "") + ".B3").alias("b3sym"),
        (~pl.col("included_main") & so).fill_null(False).alias("excluida_so_por_retorno"),
        pl.col("exclusion_reasons").list.join("; ").alias("exclusion_reasons"))


def series(simbolos):
    cols = ["provider_symbol", "date", "close", "close_raw", "volume", "financial_volume", "trades", "isin", "dist_number", "source_ticker",
            "cash_per_share", "share_ratio", "cash_event", "ratio_event", "events", "ex_marks", "break_reason", "adjustment_segment",
            "log_gross", "bdi_code"]
    fr = []
    for g, f in SERIES.items():
        lf = pl.scan_parquet(f)
        have = lf.collect_schema().names()
        sel = [c if c in have else pl.lit(None, pl.Utf8).alias(c) for c in cols]
        fr.append(lf.filter(pl.col("provider_symbol").is_in(simbolos)).select(sel).with_columns(pl.lit(g).alias("grupo_serie")).collect())
    s = pl.concat(fr, how="vertical_relaxed").sort("provider_symbol", "date")
    dup = s.group_by("provider_symbol").agg(pl.col("grupo_serie").n_unique()).filter(pl.col("grupo_serie") > 1)
    if dup.height:
        raise SystemExit(f"série em dois grupos: {dup}")
    return s.with_columns(pl.col("ex_marks").fill_null(""), pl.col("close").shift(1).over("provider_symbol").alias("close_prev"))


def subscricoes_b3():
    rows = []
    for d in EVENTOS:
        files = json.loads((d / "manifest.json").read_text("utf8"))["files"]
        for f in sorted(glob.glob(str(d / "respostas" / "supplement_*.json"))):
            if os.path.getsize(f) == 0:
                continue
            nome = Path(f).name
            dig = sha256(f)
            if files.get(nome) not in (None, dig):
                raise SystemExit(f"{nome}: sha256 difere do manifesto")
            for comp in json.loads(Path(f).read_text("utf8")):
                for s in comp.get("subscriptions") or []:
                    per = s["tradingPeriod"].split(" a ") if s.get("tradingPeriod") else [None, None]
                    data = lambda x: dt.datetime.strptime(x, "%d/%m/%Y").date() if x else None  # noqa: E731
                    num = lambda x: float(x.replace(".", "").replace(",", "."))  # noqa: E731
                    rows.append({"codigo": comp["code"], "arquivo_b3": str(Path(f).relative_to(ROOT)).replace("\\", "/"),
                                 "arquivo_b3_sha256": dig, "isin_base": s["isinCode"], "isin_emitido": s["assetIssued"],
                                 "label": s["label"], "percentual": num(s["percentage"]), "preco_subscricao": num(s["priceUnit"]),
                                 "negociacao_inicio": data(per[0]), "negociacao_fim": data(per[1]),
                                 "data_subscricao": data(s.get("subscriptionDate")), "aprovado_em": data(s.get("approvedOn")),
                                 "data_com": data(s["lastDatePrior"])})
    return pl.DataFrame(rows).unique().sort("codigo", "data_com", "isin_base", "isin_emitido")


def cotahist_raizes(raizes, extra=()):
    lf = pl.scan_parquet(str(COTAHIST / "*.parquet")).filter(pl.col("ticker").str.slice(0, 4).is_in(raizes) | pl.col("ticker").is_in(list(extra)))
    cols = ["date", "ticker", "bdi_code", "share_spec", "isin", "open", "high", "low", "average", "close_raw", "quote_factor", "close_per_unit",
            "quantity", "trades_count", "volume", "dist_number", "source_file", "source_line", "source_sha256"]
    return lf.select(cols).collect().with_columns(pl.col("date").str.to_date())


def bvsp():
    y = (pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol") == "^BVSP").select("date", "adjusted_close").collect().sort("date")
         .with_columns((pl.col("adjusted_close") / pl.col("adjusted_close").shift(1)).log().alias("lr_mkt")))
    return y.select("date", "lr_mkt")


def yahoo_barras(simbolos):
    return (pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol").is_in(simbolos))
            .select("provider_symbol", "date", "close", "adjusted_close").collect().sort("provider_symbol", "date")
            .with_columns(pl.col("adjusted_close").shift(1).over("provider_symbol").alias("ya_prev"),
                          pl.col("close").shift(1).over("provider_symbol").alias("yc_prev")))


# ---------------------------------------------------------------- eventos
def quebra_so_s(row):
    """Quebra que só a subscrição explica (sem cisão, sem evento em ações sem razão, sem provento sem valor)."""
    m = row["ex_marks"] or ""
    if row["break_reason"] != "spinoff_or_subscription" or "S" not in m or "C" in m:
        return False
    if any(x in m for x in "DJR") and not row["cash_event"]:
        return False
    if any(x in m for x in "BG") and not row["ratio_event"]:
        return False
    return True


def main():
    w = janelas()
    syms = sorted(set(w["b3sym"].to_list()))
    s = series(syms)
    sub = subscricoes_b3()
    sub.write_csv(TAB / "subscricoes_b3_supplement.csv")
    sub = sub.filter(pl.col("label").is_in(list(LABELS)))
    mkt = bvsp()
    global AVISOS
    AVISOS = proporcoes_avisos()
    s = s.join(mkt, on="date", how="left").with_columns((pl.col("log_gross") - pl.col("lr_mkt")).alias("lr_anormal"))

    win = w.select("company_id", "formation_date", "b3sym", "entry", "exit")
    sw = s.join(win, left_on="provider_symbol", right_on="b3sym", how="inner").filter(
        (pl.col("date") > pl.col("entry")) & (pl.col("date") <= pl.col("exit")))
    # (a) quebras com S
    ea = sw.filter(pl.col("break_reason").is_not_null() & pl.col("ex_marks").str.contains("S")).select(
        "company_id", "formation_date", pl.col("date").alias("data_ex")).with_columns(pl.lit("a").alias("origem"))
    # (c) início de sequência de marca S
    s_run = s.with_columns(pl.col("ex_marks").str.contains("S").alias("_s")).with_columns(
        (pl.col("_s") & ~pl.col("_s").shift(1).over("provider_symbol").fill_null(False)).alias("_ini"))
    ec = (s_run.filter("_ini").select("provider_symbol", "date").join(win, left_on="provider_symbol", right_on="b3sym")
          .filter((pl.col("date") > pl.col("entry")) & (pl.col("date") <= pl.col("exit")))
          .select("company_id", "formation_date", pl.col("date").alias("data_ex")).with_columns(pl.lit("c").alias("origem")))
    # (b) registros da B3: primeiro pregão do ISIN depois da data com
    eb_rows = []
    isins = sw.select("company_id", "formation_date", "provider_symbol", "isin").unique()
    cand = isins.join(sub, left_on="isin", right_on="isin_base", how="inner")
    for r in cand.iter_rows(named=True):
        nxt = s.filter((pl.col("provider_symbol") == r["provider_symbol"]) & (pl.col("isin") == r["isin"]) & (pl.col("date") > r["data_com"]))
        if nxt.is_empty():
            continue
        d = nxt["date"].min()
        ww = win.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"])).row(0, named=True)
        if ww["entry"] < d <= ww["exit"]:
            eb_rows.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "data_ex": d, "origem": "b"})
    eb = pl.DataFrame(eb_rows, schema={"company_id": pl.Utf8, "formation_date": pl.Date, "data_ex": pl.Date, "origem": pl.Utf8})
    ed = pl.DataFrame([{"company_id": GOL[0], "formation_date": GOL[1], "data_ex": dt.date(2025, 6, 12), "origem": "d"}])
    ev = (pl.concat([ea, eb, ec, ed]).group_by("company_id", "formation_date", "data_ex")
          .agg(pl.col("origem").unique().sort().str.join("")).sort("company_id", "formation_date", "data_ex"))
    # marca S que reaparece sem mudança do número de distribuição (só origem c) não é dia ex: fica registrada e sai
    desc = ev.filter(pl.col("origem") == "c")
    desc.with_columns(pl.lit("marca S sem mudança do número de distribuição e sem registro B3: continuação da marca de um dia ex anterior, não é dia ex")
                      .alias("motivo")).write_csv(TAB / "eventos_descartados.csv")
    ev = ev.filter(pl.col("origem") != "c")

    # Barras COTAHIST: raízes de todos os papéis com evento + GOLL54
    ev = ev.join(w.select("company_id", "formation_date", "b3sym", "tk"), on=["company_id", "formation_date"], how="left")
    bar_ex = s.select(pl.col("provider_symbol").alias("b3sym"), pl.col("date").alias("data_ex"), "source_ticker", "isin", "close_prev",
                      "ex_marks", "break_reason", "cash_event", "ratio_event", "share_ratio", "cash_per_share", "events", "dist_number",
                      "grupo_serie", pl.col("close").alias("close_ex"))
    ev = ev.join(bar_ex, on=["b3sym", "data_ex"], how="left")
    # GOL: o dia ex não está na série GOLL4.B3
    gol_prev = s.filter((pl.col("provider_symbol") == "GOLL4.B3") & (pl.col("date") <= dt.date(2025, 6, 11))).tail(1).row(0, named=True)
    ev = ev.with_columns(
        pl.when(pl.col("origem") == "d").then(pl.lit("GOLL4")).otherwise(pl.col("source_ticker")).alias("source_ticker"),
        pl.when(pl.col("origem") == "d").then(pl.lit(gol_prev["isin"])).otherwise(pl.col("isin")).alias("isin"),
        pl.when(pl.col("origem") == "d").then(pl.lit(gol_prev["close"])).otherwise(pl.col("close_prev")).alias("close_prev"),
        pl.when(pl.col("origem") == "d").then(pl.lit("S")).otherwise(pl.col("ex_marks")).alias("ex_marks"),
        pl.when(pl.col("origem") == "d").then(pl.lit("lineage_exchange_fora_da_serie")).otherwise(pl.col("break_reason")).alias("break_reason"),
        pl.when(pl.col("origem") == "d").then(pl.lit("277")).otherwise(pl.col("grupo_serie")).alias("grupo_serie"))
    raizes = sorted(set(ev["source_ticker"].str.slice(0, 4).drop_nulls().to_list()))
    c = cotahist_raizes(raizes, extra=["GOLL54"])
    dirs = c.filter(pl.col("share_spec").str.starts_with("DIR") | pl.col("share_spec").str.contains("REC")).with_columns(
        pl.struct("share_spec", "isin").map_elements(lambda x: objeto_direito(x["share_spec"], x["isin"]), return_dtype=pl.Utf8).alias("objeto"))
    dirs.write_parquet(TAB / "direitos_barras.parquet")
    emis = (dirs.filter(pl.col("share_spec").str.starts_with("DIR")).sort("date")
            .group_by("ticker", "isin").agg(pl.col("date").min().alias("d0"), pl.col("date").max().alias("d1"), pl.len().alias("pregoes"),
                                            pl.col("trades_count").sum().alias("negocios"), pl.col("share_spec").first().alias("spec"),
                                            pl.col("objeto").first().alias("objeto"), pl.col("quote_factor").first().alias("fator_cotacao")))
    acoes = c.filter(~pl.col("share_spec").str.starts_with("DIR") & ~pl.col("share_spec").str.contains("REC"))

    # p95 do |retorno anormal| nos 250 pregões antes do dia ex (sem dias com evento ou quebra)
    def ruido(b3sym, d):
        x = s.filter((pl.col("provider_symbol") == b3sym) & (pl.col("date") < d) & pl.col("break_reason").is_null()
                     & (pl.col("events").is_null() | (pl.col("events") == "")) & pl.col("lr_anormal").is_not_null()).tail(250)
        return (float(x["lr_anormal"].abs().quantile(0.95)) if x.height >= 60 else None), x.height

    ysyms = sorted(set(w.filter(pl.col("provider_symbol").str.ends_with(".SA"))["provider_symbol"].to_list()))
    yb = yahoo_barras(ysyms)
    wmap = {(r["company_id"], r["formation_date"]): r for r in w.iter_rows(named=True)}

    erows = []
    for e in ev.iter_rows(named=True):
        wr = wmap[(e["company_id"], e["formation_date"])]
        te, raiz = e["data_ex"], (e["source_ticker"] or e["tk"])[:4]
        cls = classe_isin(e["isin"])
        info = {k: e[k] for k in ["company_id", "formation_date", "data_ex", "origem", "b3sym", "source_ticker", "isin", "close_prev",
                                  "close_ex", "ex_marks", "break_reason", "cash_event", "ratio_event", "share_ratio", "cash_per_share",
                                  "events", "grupo_serie"]}
        info.update({"name": wr["name"], "provider_symbol": wr["provider_symbol"], "entry": wr["entry"], "exit": wr["exit"],
                     "classe_acao": cls, "quebra_so_subscricao": (e["origem"] == "d") or (e["break_reason"] is not None and quebra_so_s(e))})
        # registros B3 do evento: mesmo ISIN e primeiro pregão depois da data com = dia ex
        regs = []
        for b in sub.filter((pl.col("isin_base") == e["isin"]) & (pl.col("data_com") < te) & (pl.col("data_com") >= te - dt.timedelta(days=60))).iter_rows(named=True):
            nxt = acoes.filter((pl.col("isin") == e["isin"]) & (pl.col("date") > b["data_com"])).sort("date")["date"].first()
            if e["origem"] == "d" or nxt == te:
                regs.append(b)
        info["b3_registros"] = len(regs)
        info["b3_labels"] = "; ".join(sorted({b["label"] for b in regs}))
        cands = emis.filter((pl.col("ticker").str.slice(0, 4) == raiz) & (pl.col("d0") >= te - dt.timedelta(days=3))
                            & (pl.col("d0") <= te + dt.timedelta(days=30))).sort("d0")
        info["direitos_emissoes"] = "; ".join(f"{x['ticker']}({x['isin']},{x['spec'].strip()},{x['objeto']},{x['d0']}..{x['d1']},{x['pregoes']}p)"
                                              for x in cands.iter_rows(named=True))
        # objetos esperados: pelos registros B3 (classe emitida) ou, sem registro, a mesma classe da ação
        av = AVISOS.get((e["company_id"], te))
        if regs:
            alvos = [(classe_isin(b["isin_emitido"]), b["percentual"] / 100.0, b) for b in regs if b["label"] != "PRIORIDADE SUBS"]
            prioridade = any(b["label"] == "PRIORIDADE SUBS" for b in regs)
        elif av is not None:
            alvos = [(av["objeto"], float(av["direitos_por_acao"]), None)]
            prioridade = False
        else:
            alvos = [(cls, None, None)]
            prioridade = False
        info["prioridade_sem_direito_negociavel"] = prioridade and not alvos
        info["proporcao_fonte"] = "registro_b3" if regs and alvos else ("aviso" if av is not None else None)
        info["aviso_documento"] = av["documento"] if av is not None else None
        info["aviso_trecho"] = av["trecho"] if av is not None else None
        info["aviso_data"] = av["data_entrega"] if av is not None else None
        partes, ok, motivo = [], True, []
        info["objeto_nao_acionario"] = any(obj == "NAO_ACAO" for obj, _, _ in alvos)
        info["objeto_por_fallback"] = False
        for obj, prop, b in alvos:
            if obj == "NAO_ACAO":
                motivo.append("direito a título não acionário (debênture ou bônus)")
                partes.append({"objeto": obj, "prop": prop, "b3": b})
                continue
            if av is not None and av.get("direito_ticker"):
                m = cands.filter(pl.col("ticker") == av["direito_ticker"])
            else:
                m = cands.filter(pl.col("objeto") == obj)
                if m.is_empty() and obj == "UNT":
                    m = cands.filter((pl.col("objeto") == "indefinido") & (pl.col("isin").str.slice(9, 2) == "M1"))
                if m.is_empty() and cands.filter(pl.col("objeto") == "indefinido").height:
                    m = cands.filter(pl.col("objeto") == "indefinido")
                    info["objeto_por_fallback"] = True
                    motivo.append("objeto do direito indefinido na COTAHIST (ISIN M1, especificação vazia): exige aviso")
            if m.height > 1:  # emissões com o mesmo objeto: prefere a de mais negócios e registra as outras
                m = m.sort("negocios", descending=True)
            if m.is_empty():
                ok = False
                motivo.append(f"sem direito {obj} negociado")
                partes.append({"objeto": obj, "prop": prop, "b3": b})
                continue
            x = m.row(0, named=True)
            barras = dirs.filter((pl.col("isin") == x["isin"]) & (pl.col("date") <= wr["exit"])).sort("date")
            p = {"objeto": obj, "prop": prop, "b3": b, "direito_ticker": x["ticker"], "direito_isin": x["isin"], "direito_spec": x["spec"].strip(),
                 "direito_d0": x["d0"], "direito_d1": x["d1"], "direito_pregoes_total": x["pregoes"], "direito_negocios_total": x["negocios"],
                 "outras_emissoes_mesmo_objeto": "; ".join(f"{y['ticker']}({y['isin']},{y['negocios']} neg.)" for y in m.iter_rows(named=True)
                                                          if y["isin"] != x["isin"])}
            if barras.is_empty():
                ok = False
                motivo.append(f"{x['ticker']} só negocia depois da saída")
            else:
                lb = barras.row(-1, named=True)
                p.update({"direito_data_preco": lb["date"], "direito_preco_unit": lb["close_per_unit"], "direito_fator_cotacao": lb["quote_factor"],
                          "direito_pregoes_ate_saida": barras.height, "direito_negocios_ate_saida": int(barras["trades_count"].sum()),
                          "direito_quantidade_ate_saida": int(barras["quantity"].sum()), "direito_volume_ate_saida": float(barras["volume"].sum()),
                          "direito_fonte": f"{lb['source_file']}:{lb['source_line']} (sha256 {lb['source_sha256'][:16]})",
                          "direito_preco_primeiro_pregao": barras.row(0, named=True)["close_per_unit"],
                          "tick_unit": 0.01 / lb["quote_factor"]})
                if lb["date"] < x["d1"] and lb["date"] < wr["exit"]:
                    pass
            partes.append(p)
            if prop is None:
                ok = False
                motivo.append("proporção sem registro B3 (exige aviso)")
        info["direito_observado"] = all("direito_preco_unit" in p for p in partes) and bool(partes) and not info["prioridade_sem_direito_negociavel"]
        info["proporcao_conhecida"] = all(p.get("prop") is not None for p in partes) and bool(partes)
        info["motivo"] = "; ".join(motivo)
        # campos achatados (primeira parte; as demais em 'partes')
        p0 = partes[0] if partes else {}
        b0 = p0.get("b3") or {}
        for k in ["direito_ticker", "direito_isin", "direito_spec", "direito_d0", "direito_d1", "direito_pregoes_total", "direito_negocios_total",
                  "direito_data_preco", "direito_preco_unit", "direito_fator_cotacao", "direito_pregoes_ate_saida", "direito_negocios_ate_saida",
                  "direito_quantidade_ate_saida", "direito_volume_ate_saida", "direito_fonte", "direito_preco_primeiro_pregao", "tick_unit",
                  "outras_emissoes_mesmo_objeto"]:
            info[k] = p0.get(k)
        info["objeto_esperado"] = p0.get("objeto")
        info["n_partes"] = len(partes)
        info["percentual_usado"] = sum(p["prop"] * 100 for p in partes if p.get("prop") is not None) if info["proporcao_conhecida"] else (b0.get("percentual"))
        info["b3_preco_subscricao"] = b0.get("preco_subscricao")
        info["b3_isin_emitido"] = "; ".join(p["b3"]["isin_emitido"] for p in partes if p.get("b3"))
        info["b3_data_com"] = b0.get("data_com")
        info["b3_aprovado_em"] = b0.get("aprovado_em")
        info["b3_negociacao_inicio"] = b0.get("negociacao_inicio")
        info["b3_negociacao_fim"] = b0.get("negociacao_fim")
        info["b3_arquivo"] = b0.get("arquivo_b3")
        info["b3_arquivo_sha256"] = b0.get("arquivo_b3_sha256")
        # valor por ação antiga e portão
        if info["direito_observado"] and info["proporcao_conhecida"]:
            info["valor_direitos_por_acao"] = sum(p["direito_preco_unit"] * p["prop"] for p in partes)
            info["tick_x_prop_sobre_vespera"] = sum(p["tick_unit"] * p["prop"] for p in partes) / e["close_prev"] if e["close_prev"] else None
        else:
            info["valor_direitos_por_acao"] = None
            info["tick_x_prop_sobre_vespera"] = (p0["tick_unit"] * p0["prop"] / e["close_prev"]) if (p0.get("tick_unit") and p0.get("prop") and e["close_prev"]) else None
        sym_noise = "GOLL4.B3" if e["origem"] == "d" else e["b3sym"]
        info["ruido_p95"], info["ruido_n"] = ruido(sym_noise, te)
        info["portao_tick"] = (info["tick_x_prop_sobre_vespera"] is not None and info["ruido_p95"] is not None
                               and info["tick_x_prop_sobre_vespera"] <= info["ruido_p95"])
        info["direito_em_preco_minimo"] = (p0.get("direito_preco_unit") is not None and p0.get("tick_unit") is not None
                                           and abs(p0["direito_preco_unit"] - p0["tick_unit"]) < 1e-12)
        # Yahoo no dia ex: o retorno ajustado confere com o bruto da COTAHIST (sem ajuste) ou embute um fator (teórico)?
        info["yahoo_tratamento"], info["yahoo_log_fator_ex"] = None, None
        if wr["provider_symbol"].endswith(".SA") and e["origem"] != "d":
            yy = yb.filter((pl.col("provider_symbol") == wr["provider_symbol"]) & (pl.col("date") == te))
            if not yy.is_empty() and e["close_prev"]:
                y = yy.row(0, named=True)
                g_b3 = e["close_ex"] * e["share_ratio"] / (e["close_prev"] - e["cash_per_share"])
                lg = math.log((y["adjusted_close"] / y["ya_prev"]) / g_b3)
                info["yahoo_log_fator_ex"] = lg
                info["yahoo_tratamento"] = "yahoo_sem_ajuste" if abs(lg) <= 0.002 else "yahoo_fator_teorico"
            else:
                info["yahoo_tratamento"] = "yahoo_sem_barra_no_dia_ex"
        info["partes_json"] = json.dumps([{k: (str(v) if isinstance(v, (dt.date,)) else v) for k, v in p.items() if k != "b3"}
                                          | ({"b3_percentual": p["b3"]["percentual"], "b3_isin_emitido": p["b3"]["isin_emitido"],
                                              "b3_label": p["b3"]["label"]} if p.get("b3") else {}) for p in partes], ensure_ascii=False)
        erows.append(info)
    E = pl.DataFrame(erows, infer_schema_length=None).sort("company_id", "formation_date", "data_ex")

    # diagnóstico da unidade do direito: preço do direito no 1º pregão x (preço da ação - preço de subscrição)
    diag = []
    for r in E.filter(pl.col("direito_observado") & pl.col("proporcao_conhecida") & (pl.col("n_partes") == 1)).iter_rows(named=True):
        d0 = r["direito_d0"]
        pa = acoes.filter((pl.col("ticker") == r["source_ticker"]) & (pl.col("date") == d0))
        if pa.is_empty() or r["b3_preco_subscricao"] is None:
            continue
        pobj = pa["close_per_unit"][0]
        itm = pobj - r["b3_preco_subscricao"]
        diag.append({"company_id": r["company_id"], "ticker": r["source_ticker"], "data_ex": r["data_ex"], "direito": r["direito_ticker"],
                     "primeiro_pregao_direito": d0, "preco_acao": pobj, "preco_subscricao": r["b3_preco_subscricao"],
                     "preco_direito": r["direito_preco_primeiro_pregao"], "acao_menos_subscricao": itm,
                     "razao_direito_sobre_intrinseco": (r["direito_preco_primeiro_pregao"] / itm) if itm > 0 else None,
                     "percentual_b3": r["percentual_usado"]})
    D = pl.DataFrame(diag, infer_schema_length=None)
    D.write_csv(TAB / "diagnostico_unidade_direito.csv")

    # ------------------------------------------------------------ janelas
    jrows = []
    gol54 = acoes.filter(pl.col("ticker") == "GOLL54")
    for (cid, fd), grp in E.group_by(["company_id", "formation_date"], maintain_order=True):
        wr = wmap[(cid, fd)]
        b = s.filter((pl.col("provider_symbol") == wr["b3sym"]) & (pl.col("date") <= wr["exit"]))
        pe = b.filter(pl.col("date") <= wr["entry"]).tail(1)
        inwin = b.filter((pl.col("date") > wr["entry"]) & (pl.col("date") <= wr["exit"]))
        ev_by_date = {r["data_ex"]: r for r in grp.iter_rows(named=True)}
        is_gol = (cid, fd) == GOL
        N, cash, rights, outras, prov_txt, razoes_txt = 1.0, 0.0, 0.0, [], [], []
        for r in inwin.iter_rows(named=True):
            if r["cash_per_share"]:
                cash += N * r["cash_per_share"]
                prov_txt.append(f"{r['date']}: {r['cash_per_share']:.6g}")
            if r["break_reason"] is not None and not (("S" in r["ex_marks"]) and quebra_so_s(r)):
                outras.append(f"{r['date']} {r['break_reason']} ({r['ex_marks']})")
            if r["date"] in ev_by_date:
                x = ev_by_date[r["date"]]
                if x["valor_direitos_por_acao"] is not None:
                    rights += N * x["valor_direitos_por_acao"]
            if r["share_ratio"] and r["share_ratio"] != 1.0:
                razoes_txt.append(f"{r['date']}: x{r['share_ratio']:.6g}")
                N *= r["share_ratio"]
        # eventos fora das barras (GOL) ou com dia ex sem barra
        for d, x in ev_by_date.items():
            if inwin.filter(pl.col("date") == d).is_empty() and x["valor_direitos_por_acao"] is not None:
                rights += N * x["valor_direitos_por_acao"]
        if is_gol:
            px = gol54.filter(pl.col("date") <= wr["exit"]).sort("date").tail(1)
            p_exit, d_exit, vol_exit, bdi_exit = px["close_per_unit"][0], px["date"][0], float(px["volume"][0]), px["bdi_code"][0]
            fonte_saida = "COTAHIST GOLL54 (fator de cotação 1.000; GOLL4 -> GOLL54 1:1, B3 OC 005/2025-VPE, E09)"
        else:
            px = b.filter(pl.col("date") <= wr["exit"]).tail(1)
            p_exit, d_exit, vol_exit, bdi_exit = px["close"][0], px["date"][0], (float(px["financial_volume"][0]) if px["date"][0] == wr["exit"] else 0.0), px["bdi_code"][0]
            fonte_saida = f"série {wr['b3sym']} ({grp['grupo_serie'][0]})"
        p_entry, d_entry = pe["close"][0], pe["date"][0]
        vol_entry = float(pe["financial_volume"][0]) if d_entry == wr["entry"] else 0.0
        all_ok = all(grp["direito_observado"]) and all(grp["proporcao_conhecida"])
        exit_adj = N * p_exit + cash + rights
        r_rec = exit_adj / p_entry - 1 if all_ok else None
        r_sem_dir = (N * p_exit + cash) / p_entry - 1
        jrows.append({
            "company_id": cid, "formation_date": fd, "name": wr["name"], "ticker": wr["ticker"], "provider_symbol": wr["provider_symbol"],
            "entry": wr["entry"], "exit": wr["exit"], "entry_price_source_v9": wr["entry_price_source"], "return_status_v9": wr["return_status"],
            "return_v9": wr["return_yahoo_adj"], "included_main_v9": wr["included_main"], "primary_exclusion_v9": wr["primary_exclusion"],
            "exclusion_reasons_v9": wr["exclusion_reasons"], "excluida_so_por_retorno": wr["excluida_so_por_retorno"],
            "return_cross_check_v9": wr["return_cross_check"], "n_eventos": grp.height, "datas_ex": "; ".join(str(d) for d in grp["data_ex"]),
            "origens": "; ".join(grp["origem"]), "entry_close_bruto": p_entry, "entry_close_data": d_entry, "exit_close_bruto": p_exit,
            "exit_close_data": d_exit, "acoes_por_acao_inicial": N, "proventos_por_acao": cash, "proventos_detalhe": "; ".join(prov_txt),
            "razoes_detalhe": "; ".join(razoes_txt), "valor_direitos": rights if all_ok else None,
            "entry_adjusted": p_entry, "exit_adjusted": exit_adj if all_ok else None, "retorno_reconstruido": r_rec,
            "retorno_sem_direito": r_sem_dir, "entry_volume": vol_entry, "exit_volume": vol_exit, "bdi_saida": bdi_exit,
            "fonte_precos": fonte_saida, "outras_quebras": "; ".join(outras), "todas_quebras_so_subscricao": not outras,
            "direito_observado_todos": all(grp["direito_observado"]), "proporcao_conhecida_todos": all(grp["proporcao_conhecida"]),
            "portao_tick_todos": all(grp["portao_tick"]),
            "yahoo_tratamento": "; ".join(sorted({t for t in grp["yahoo_tratamento"].to_list() if t})) or None,
            "banda_um_tick_pp": (sum((x["tick_unit"] or 0) * ((x["percentual_usado"] or 0) / 100) for x in grp.iter_rows(named=True)) / p_entry * 100),
        })
    J = pl.DataFrame(jrows, infer_schema_length=None).sort("company_id", "formation_date")
    E.write_parquet(TAB / "eventos_reconstrucao.parquet")
    E.drop("partes_json").write_csv(TAB / "eventos_reconstrucao.csv")
    J.write_parquet(TAB / "janelas_reconstrucao.parquet")
    J.write_csv(TAB / "janelas_reconstrucao.csv")
    print(E.height, "eventos;", J.height, "janelas")
    print(E.group_by("origem").len().sort("len", descending=True))


if __name__ == "__main__":
    main()
