"""E10 - passo 1: janelas da formação v9 com marca ex de subscrição (S) e os direitos negociados na COTAHIST.

Executar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/levantar_eventos.py

Somente leitura dos insumos; grava apenas em tabelas/ desta pasta.
- Janelas: painel de formação v9 (resultado/) com instrumento escolhido, com o motivo na base v9 (observacoes_auditadas).
- Eventos: quebras das séries B3 (277 e recuperadas) com break_reason = spinoff_or_subscription e marca S em
  (entrada, saída]; mais a GOL 31/03/2025 (troca GOLL4 -> GOLL54 no mesmo pregão em que começa o GOLL2), que não
  aparece como quebra porque a série GOLL4.B3 termina em 11/06/2025.
- Direitos: COTAHIST à vista v11, mesma raiz de 4 letras, especificação DIR. Cada emissão de direito é um ISIN
  (o 7º caractere do ISIN é D e os 10º-11º dão o objeto: OR, PR, PA, PB ou M1 = outro/misto).
  A emissão é ligada ao evento quando o primeiro pregão do direito cai em [dia ex - 3, dia ex + 20] dias corridos.
- Proporção: registros "subscriptions" das respostas GetListedSupplementCompany já coletadas (eventos_b3_*/respostas),
  com sha256 conferido contra os manifestos. Liga-se ao evento pelo ISIN da ação escolhida e pelo pregão:
  o primeiro pregão da ação depois da data com tem de ser o dia ex.
"""
import datetime as dt
import glob
import hashlib
import json
import os
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
OUT = PASTA / "tabelas"
OUT.mkdir(exist_ok=True)
PAINEL = ROOT / "data/audits/formacao_v9_20261003/resultado/painel_formacao.parquet"
AUDIT = ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
QUEBRAS = {"277": ROOT / "data/research/serie_b3_20261002/quebras.csv",
           "recuperadas": ROOT / "data/research/serie_b3_recuperadas_20261003/quebras.csv"}
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
EVENTOS = [ROOT / "data/research/eventos_b3_20261002", ROOT / "data/research/eventos_b3_recuperadas_20261003"]
RETORNO_SO = {"instrument_or_return_unavailable", "invalid_prices_or_dates", "endpoint_not_observed"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def janelas():
    cols = ["company_id", "formation_date", "name", "ticker", "isin", "provider_symbol", "share_class", "entry_3m", "exit_3m",
            "return_status_3m", "return_yahoo_adj_3m", "entry_price_source_3m"]
    p = pl.scan_parquet(PAINEL).select(cols).filter(pl.col("ticker").is_not_null() & pl.col("entry_3m").is_not_null()).collect()
    a = (pl.scan_parquet(AUDIT).select(["company_id", "formation_date", "included_main", "primary_exclusion", "exclusion_reasons",
                                         "return_cross_check"]).collect()
         .with_columns(pl.col("formation_date").cast(pl.Date)))
    w = p.join(a, on=["company_id", "formation_date"], how="left")
    so = pl.col("exclusion_reasons").list.eval(pl.element().is_in(list(RETORNO_SO))).list.all()
    return w.with_columns((~pl.col("included_main") & so).fill_null(False).alias("excluida_so_por_retorno"),
                          pl.col("exclusion_reasons").list.join("; "))


def quebras_s():
    frames = [pl.read_csv(f, infer_schema_length=0).with_columns(pl.lit(g).alias("grupo_serie")) for g, f in QUEBRAS.items()]
    q = pl.concat(frames).filter((pl.col("break_reason") == "spinoff_or_subscription") & pl.col("ex_marks").str.contains("S"))
    return q.with_columns(pl.col("date").str.to_date().alias("data_ex"),
                          pl.col("provider_symbol").str.replace(r"\.B3$", "").alias("ticker_serie"),
                          pl.col("previous_close").cast(pl.Float64).alias("fech_anterior_serie"),
                          pl.col("close").cast(pl.Float64).alias("fech_ex_serie"),
                          pl.col("cash_per_share").cast(pl.Float64).alias("dinheiro_no_dia_ex"))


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
    return pl.DataFrame(rows).unique().sort("codigo", "data_com")


def cotahist(raizes):
    lf = pl.scan_parquet(str(COTAHIST / "*.parquet")).filter(pl.col("ticker").str.slice(0, 4).is_in(raizes))
    cols = ["date", "ticker", "bdi_code", "share_spec", "isin", "open", "high", "low", "close_raw", "quote_factor", "close_per_unit",
            "quantity", "trades_count", "volume", "dist_number", "source_file", "source_line", "source_sha256"]
    return lf.select(cols).collect().with_columns(pl.col("date").str.to_date())


def objeto_direito(isin, spec, isin_acao):
    """Objeto do direito pelo ISIN (10º-11º caracteres) contra a espécie da ação escolhida."""
    cod, cod_acao = isin[9:11], (isin_acao or "")[9:11]
    if "DEB" in (spec or ""):
        return "debenture"
    if cod == "M1":
        return "unit" if cod_acao == "M1" and "UNT" in (spec or "") else "outro_M1"
    return "mesma_especie" if cod == cod_acao else f"outra_especie_{cod}"


def main():
    w = janelas()
    q = quebras_s()
    ev = (w.join(q.select(["ticker_serie", "data_ex", "ex_marks", "fech_anterior_serie", "fech_ex_serie", "dinheiro_no_dia_ex",
                            "grupo_serie", "source_ticker"]), left_on="ticker", right_on="ticker_serie", how="inner")
          .filter((pl.col("data_ex") > pl.col("entry_3m")) & (pl.col("data_ex") <= pl.col("exit_3m")))
          .with_columns(pl.lit("quebra_serie_b3_marca_S").alias("origem")))
    gol = (w.filter((pl.col("company_id") == "BR_CVM_019569") & (pl.col("formation_date") == dt.date(2025, 3, 31)))
           .with_columns(pl.lit(dt.date(2025, 6, 12)).alias("data_ex"), pl.lit("S").alias("ex_marks"),
                         pl.lit(0.79).alias("fech_anterior_serie"), pl.lit(None, pl.Float64).alias("fech_ex_serie"),
                         pl.lit(0.0).alias("dinheiro_no_dia_ex"), pl.lit("277").alias("grupo_serie"),
                         pl.lit("GOLL4").alias("source_ticker"), pl.lit("pedido_tarefa_troca_GOLL4_GOLL54").alias("origem")))
    ev = pl.concat([ev, gol.select(ev.columns)], how="vertical_relaxed").with_columns(pl.col("source_ticker").str.slice(0, 4).alias("raiz"))
    raizes = sorted(set(ev["raiz"].to_list()) | set(ev["ticker"].str.slice(0, 4).to_list()))
    c = cotahist(raizes)
    dirs = c.filter(pl.col("share_spec").str.starts_with("DIR") | pl.col("share_spec").str.starts_with("REC")
                    | (pl.col("bdi_code") == "10"))
    dirs.write_parquet(OUT / "cotahist_direitos_recibos.parquet")
    emis = (dirs.filter(pl.col("share_spec").str.starts_with("DIR"))
            .group_by(["ticker", "isin"]).agg(pl.col("date").min().alias("d0"), pl.col("date").max().alias("d1"), pl.len().alias("pregoes"),
                                              pl.col("trades_count").sum().alias("negocios"), pl.col("quantity").sum().alias("quantidade"),
                                              pl.col("share_spec").first().alias("spec"), pl.col("quote_factor").first().alias("fator_cotacao")))
    acoes = c.filter(~pl.col("share_spec").str.starts_with("DIR") & ~pl.col("share_spec").str.starts_with("REC"))
    sub = subscricoes_b3()
    sub.write_csv(OUT / "subscricoes_b3_supplement.csv")

    rows = []
    for r in ev.iter_rows(named=True):
        raiz, te, src = r["raiz"], r["data_ex"], r["source_ticker"]
        a = acoes.filter((pl.col("ticker") == src) & (pl.col("date") <= te)).sort("date")
        isin_acao = a.filter(pl.col("date") == te)["isin"].first() if not a.filter(pl.col("date") == te).is_empty() else r["isin"]
        if r["origem"].startswith("pedido"):
            isin_acao = a["isin"][-1]
        cand = emis.filter((pl.col("ticker").str.slice(0, 4) == raiz) & (pl.col("d0") >= te - dt.timedelta(days=3))
                           & (pl.col("d0") <= te + dt.timedelta(days=20))).sort("d0")
        cand = cand.with_columns(pl.struct(["isin", "spec"]).map_elements(lambda s: objeto_direito(s["isin"], s["spec"], isin_acao),
                                                                           return_dtype=pl.Utf8).alias("objeto"))
        info = {"isin_acao_dia_ex": isin_acao,
                "direitos_emissoes": "; ".join(f"{x['ticker']}({x['isin']},{x['objeto']},{x['d0']}..{x['d1']},{x['pregoes']}p)"
                                               for x in cand.iter_rows(named=True)),
                "n_emissoes": cand.height}
        same = cand.filter(pl.col("objeto").is_in(["mesma_especie", "unit"]))
        pick = same if not same.is_empty() else cand
        if not pick.is_empty():
            x = pick.row(0, named=True)
            info.update({"direito_ticker": x["ticker"], "direito_isin": x["isin"], "direito_spec": x["spec"], "direito_objeto": x["objeto"],
                         "direito_primeiro_pregao": x["d0"], "direito_ultimo_pregao": x["d1"], "direito_pregoes": x["pregoes"],
                         "direito_negocios": x["negocios"], "direito_quantidade": x["quantidade"], "direito_fator_cotacao": x["fator_cotacao"]})
        # Registro B3: mesmo ISIN e o primeiro pregão da ação depois da data com é o dia ex
        bs = sub.filter((pl.col("codigo") == raiz) & (pl.col("isin_base") == isin_acao)
                        & (pl.col("data_com") < te) & (pl.col("data_com") >= te - dt.timedelta(days=40)))
        ok = []
        for b in bs.iter_rows(named=True):
            nxt = acoes.filter((pl.col("isin") == isin_acao) & (pl.col("date") > b["data_com"])).sort("date")["date"].first()
            if nxt == te:
                ok.append(b)
        info["b3_registros"] = len(ok)
        if ok:
            info.update({"b3_percentual": sum(b["percentual"] for b in ok), "b3_preco_subscricao": ok[0]["preco_subscricao"],
                         "b3_data_com": ok[0]["data_com"], "b3_isin_emitido": "; ".join(b["isin_emitido"] for b in ok),
                         "b3_negociacao_inicio": ok[0]["negociacao_inicio"], "b3_negociacao_fim": ok[0]["negociacao_fim"],
                         "b3_aprovado_em": ok[0]["aprovado_em"], "b3_arquivo": ok[0]["arquivo_b3"], "b3_arquivo_sha256": ok[0]["arquivo_b3_sha256"]})
        rows.append({**r, **info})
    out = pl.DataFrame(rows, infer_schema_length=None).sort("company_id", "formation_date", "data_ex")
    out.write_parquet(OUT / "eventos_janelas.parquet")
    out.write_csv(OUT / "eventos_janelas.csv")
    print(out.height, "linhas janela x evento;", out.select(["company_id", "formation_date"]).unique().height, "janelas")
    print(out.group_by(pl.col("direito_ticker").is_not_null().alias("direito_negociou"), pl.col("direito_objeto"),
                       (pl.col("b3_registros") > 0).alias("b3")).len().sort("len", descending=True))


if __name__ == "__main__":
    main()
