"""Eventos em ações que a B3 não devolve mais (desdobramento, grupamento e bonificação), com a razão lida em documento da companhia.

    python versionado/audits/eventos_acoes_b3_20261223/montar.py <pasta das séries canônicas> <pasta dos zips do FRE (dados abertos)> [--gravar]

A série canônica quebra (``unrecorded_stock_event``) quando a COTAHIST marca bonificação ou grupamento e nenhuma coleta traz a razão. Para cada quebra, nesta ordem:

1. o documento já lido no projeto para a FF3 (``eventos_coletados_v25.csv`` e ``eventos_inferidos_documentados_v29.csv``: razão, protocolo do RAD, sha256 e trecho);
2. o quadro 17.3 do FRE (desdobramentos, grupamentos e bonificações, com a quantidade antes e depois): a aprovação mais recente da companhia, de 120 dias antes a 3 dias depois do
   dia ex, se a razão que ela dá é a que o preço comporta. A razão é a das quantidades da espécie e só vale se todos os FREs que a trazem concordam. Desdobramento e grupamento
   pedem razão redonda, com até 2 ações de diferença: mais do que isso, a quantidade mudou também por cancelamento ou aumento (na Odontoprev em 04/2022 as
   quantidades dão 6,9963%, e a tesouraria mostra cancelamento junto com a bonificação). A bonificação que distribui um total de ações não dá razão redonda: vale a das quantidades se a ON e a PN têm a mesma.

Marca que sobra de evento anterior (o documento lido diz que a quantidade não muda naquele dia) entra com valor 0, para a série não quebrar à toa. Janela que a v17 suspendeu porque a
ação recebeu também outra espécie fica de fora. Ação resgatável distribuída e resgatada no ato por um valor em dinheiro entra como dinheiro.

O dia ex é sempre o da marca da COTAHIST, e a data com, o pregão anterior da bolsa. O que não passa fica em ``sem_documento.csv``, com a causa, e a série segue quebrada ali.
``--gravar`` acrescenta as linhas novas à tabela viva; rodar de novo não repete linha.
Saídas nesta pasta: ``eventos.csv`` (formato de ``versionado/live/eventos_documentados/eventos_documentados.csv``) e ``sem_documento.csv``."""
import io
import math
import re
import sys
import zipfile
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
SOURCES = Path("versionado/audits/ff3_fonte_20261213/fontes_cadeia/ff3_v2_24/fontes")
READ = SOURCES / "recuperacoes_v25/eventos/eventos_coletados_v25.csv"
INFERRED = SOURCES / "recuperacoes_v29/eventos_inferidos/eventos_inferidos_documentados_v29.csv"
LIVE = Path("versionado/live/eventos_documentados/eventos_documentados.csv")
DECISIONS = Path("versionado/audits/v17_20261030/curadoria/retornos/decisoes.csv")
REDEEMED = re.compile(r"resgatada (?:imediatamente|de imediato) por R\$ ([\d,]+) cada")
KEY = ["kind", "provider_symbol", "action", "com_date"]
COLUMNS = ["kind", "company_id", "code", "provider_symbol", "share_type", "action", "com_date", "value", "approved_on", "source_id", "location", "note", "ex", "ln_ex"]
KINDS = {"composto": "DESDOBRAMENTO", "grupamento": "GRUPAMENTO", "desdobramento": "DESDOBRAMENTO", "bonificacao": "BONIFICACAO", "Grupamento": "GRUPAMENTO", "Desdobramento": "DESDOBRAMENTO",
         "Bonificação": "BONIFICACAO"}
JUMP = 0.25          # |ln| máximo do dia ex depois da razão, na prova pelo FRE
FLOOR = 1.0          # |ln| do dia ex acima do qual o preço de antes não serve
BEFORE, AFTER = 120, 3
SAME = 1e-4
ROUNDING = 2         # ações: mais do que isso, a quantidade mudou também por cancelamento ou aumento


def breaks(series):
    """Uma linha por ISIN e dia ex: a quebra por evento em ações sem registro, com o fechamento anterior e o do dia."""
    s = series.sort("provider_symbol", "date").with_columns(*[pl.col(c).shift(1).over("provider_symbol").alias(n) for c, n in (("close", "before"), ("isin", "isin_before"))])
    days = series.select("date").unique().sort("date").with_columns(pl.col("date").shift(1).alias("com_date"))
    s = s.join(days, on="date", how="left")
    b = s.filter(pl.col("break_reason") == "unrecorded_stock_event").with_columns(pl.col("source_ticker").alias("ticker"))
    return b.unique(["isin_before", "date"], keep="first", maintain_order=True).select(
        "company_id", "provider_symbol", "ticker", "share_type", "com_date", "date", "ex_marks", "before", "close", "cash_per_share").sort("company_id", "date", "provider_symbol")


def _csv(archive, name):
    if name not in archive.namelist():
        return None
    return pl.read_csv(io.BytesIO(archive.read(name).decode("latin1").encode("utf8")), separator=";", infer_schema_length=0, quote_char=None)


def fre_events(folder):
    """Quadro 17.3 dos FREs dos dados abertos, uma linha por documento, evento e espécie (ON ou PN), com a razão das quantidades."""
    rows, documents = [], []
    for path in sorted(Path(folder).glob("fre_cia_aberta_*.zip")):
        year = path.stem[-4:]
        with zipfile.ZipFile(path) as z:
            documents.append(_csv(z, f"fre_cia_aberta_{year}.csv").select("CD_CVM", "ID_DOC", "DT_RECEB", "VERSAO"))
            t = _csv(z, f"fre_cia_aberta_capital_social_desdobramento_{year}.csv")
            rows += [] if t is None else [t]
    t = pl.concat(rows, how="diagonal").join(pl.concat(documents).unique("ID_DOC"), left_on="ID_Documento", right_on="ID_DOC", how="inner")
    out = []
    for share, word in (("ON", "Ordinarias"), ("PN", "Preferenciais")):
        a, d = (pl.col(f"Quantidade_Acoes_{word}_{w}_Aprovacao").cast(pl.Float64, strict=False) for w in ("Antes", "Depois"))
        out.append(t.select(("BR_CVM_" + pl.col("CD_CVM").str.zfill(6)).alias("company_id"), pl.lit(share).alias("share"), pl.col("Data_Aprovacao").str.to_date(strict=False).alias("approved_on"),
                            pl.col("Tipo_Evento").alias("kind"), pl.col("ID_Documento").alias("document"), pl.col("DT_RECEB").alias("received"), a.alias("shares_before"), d.alias("shares_after")))
    return pl.concat(out).filter(pl.col("approved_on").is_not_null() & (pl.col("shares_before") > 0) & (pl.col("shares_after") > 0)).with_columns(
        (pl.col("shares_after") / pl.col("shares_before")).alias("ratio")).filter((pl.col("ratio") - 1).abs() > SAME)


def simple(before, after):
    """A razão redonda (1 para n, n para 1, uma nova a cada n até 40, bonificação em múltiplo de 0,5%) que leva ``before`` a ``after`` com até 2 ações de diferença, ou None."""
    ratio = after / before
    near = [round(ratio)] if ratio > 1.5 else []
    near += [1 / round(1 / ratio)] if ratio < 0.75 else []
    if ratio > 1:
        near += [1 + round((ratio - 1) * 200) / 200] + ([1 + 1 / round(1 / (ratio - 1))] if 1 <= round(1 / (ratio - 1)) <= 40 else [])
    near = [n for n in near if n > 0 and n != 1 and abs(after - before * n) <= ROUNDING]
    return min(near, key=lambda n: abs(after - before * n)) if near else None


def ex_day(b, ratio):
    """ln do retorno do dia ex com a razão e o provento que a série já tem."""
    return math.log((b["close"] * ratio + (b["cash_per_share"] or 0)) / b["before"])


def from_fre(b, fre):
    """(razão, aprovação, tipo, documentos) do único evento do FRE que explica a quebra, ou a causa de não haver."""
    share = "ON" if b["share_type"].startswith("ON") else "PN" if b["share_type"].startswith("PN") else None
    if share is None:
        return "unit: o FRE dá a quantidade por espécie, não por unit"
    near = fre.filter(pl.col("company_id") == b["company_id"]).with_columns((pl.lit(b["date"]) - pl.col("approved_on")).dt.total_days().alias("days")).filter(
        pl.col("days").is_between(-AFTER, BEFORE))
    other, near = near.filter(pl.col("share") != share), near.filter(pl.col("share") == share)
    if near.is_empty():
        return "nenhum evento da espécie no quadro 17.3 do FRE de 120 dias antes a 3 depois"
    near = near.filter(pl.col("approved_on") == pl.col("approved_on").max())
    fits = near.filter(pl.Series([abs(ex_day(b, r)) <= JUMP for r in near["ratio"]], dtype=pl.Boolean))
    if fits.is_empty():
        return "a razão do FRE não explica o preço do dia ex: " + ", ".join(f"{r:.6g}" for r in sorted(set(near["ratio"])))
    ratios = {simple(*q) for q in fits.select("shares_before", "shares_after").iter_rows()}
    if None in ratios and set(fits["kind"]) == {"Bonificação"} and fits["ratio"].max() / fits["ratio"].min() - 1 <= SAME:
        same = other.filter((pl.col("approved_on") == fits["approved_on"][0]) & ((pl.col("ratio") / fits["ratio"][0] - 1).abs() <= SAME / 20))
        ratios = {fits.sort("received", "document")["ratio"][0]} if same.height else ratios
    if len(ratios) > 1 or None in ratios:
        return "a razão das quantidades do FRE não é exata ou muda entre documentos: " + ", ".join(f"{r:.6g}" for r in sorted(set(fits["ratio"])))
    first = fits.sort("received", "document").row(0, named=True)
    return {"ratio": ratios.pop(), "approved_on": first["approved_on"], "kind": KINDS[first["kind"]], "first": first, "documents": fits["document"].n_unique()}


def read_documents():
    """Os eventos com documento lido, uma linha por código e dia ex, nas colunas da coleta v25."""
    read = pl.read_csv(READ, infer_schema_length=0)
    later = pl.read_csv(INFERRED, infer_schema_length=0).filter(pl.col("razao_documentada").is_not_null() & pl.col("tipo_evento").str.starts_with("grupamento"))
    later = later.select("ticker", pl.col("data").alias("data_marca_cotahist"), pl.lit("grupamento").alias("tipo_evento"), pl.col("razao_documentada").alias("razao_novas_por_antiga"),
                         pl.lit(None, pl.String).alias("data_aprovacao"), pl.col("documento_data_entrega"), pl.col("documento_tipo"), pl.col("documento_titulo"), "url", "sha256")
    return pl.concat([read, later.join(read, on=["ticker", "data_marca_cotahist"], how="anti")], how="diagonal")


def protocol(r):
    return "p" + r["url"].split("numProtocolo=")[1].split("&")[0] if "numProtocolo=" in r["url"] else r["documento_tipo"]


def evidence(r):
    return f"documento sha256 {r['sha256']}; trecho na coleta da FF3 (v25 ou v29)"


def events(series, fre, read, decisions):
    """(eventos, sem_documento) das quebras de ``series``."""
    found, missing = [], []
    suspended = {(r["company_id"], r["data_barra"]) for r in decisions.filter(pl.col("decisao") == "suspender").iter_rows(named=True)}
    read = {(r["ticker"], r["data_marca_cotahist"]): r for r in read.iter_rows(named=True)}
    for b in breaks(series).iter_rows(named=True):
        r = read.get((b["ticker"], str(b["date"])))
        base = {"kind": "stock", "company_id": b["company_id"], "code": b["ticker"][:4], "provider_symbol": b["provider_symbol"], "share_type": b["share_type"]}
        if (b["company_id"], str(b["date"])) in suspended:
            missing.append({**b, "cause": "a v17 suspendeu a janela: a ação recebeu também outra espécie, e uma razão só não a descreve"})
            continue
        if r and r["tipo_evento"] == "outro" and r["razao_novas_por_antiga"] == "1" and not r["ativo_distribuido"]:
            found.append({**base, "action": "DESDOBRAMENTO", "com_date": str(b["com_date"]), "value": "0", "approved_on": r["documento_data_entrega"].split(" ")[0],
                          "source_id": protocol(r), "location": f"{r['documento_titulo'] or r['documento_tipo']}, entregue em {r['documento_data_entrega']}: a quantidade de ações não muda no dia ex",
                          "note": f"marca que sobra de evento anterior; {evidence(r)}", "ex": str(b["date"]), "ln_ex": round(ex_day(b, 1), 4)})
            continue
        redeemed = REDEEMED.search(r["ativo_distribuido"] or "") if r else None
        if redeemed:
            value = redeemed.group(1).replace(",", ".")
            row = {**base, "com_date": str(b["com_date"]), "approved_on": r["data_aprovacao"], "source_id": protocol(r), "note": evidence(r), "ex": str(b["date"]),
                   "ln_ex": round(ex_day({**b, "cash_per_share": (b["cash_per_share"] or 0) + float(value)}, 1), 4)}
            text = f"{r['documento_titulo'] or r['documento_tipo']}, entregue em {r['documento_data_entrega']}: bonificação de 1 ação preferencial resgatável por ação, resgatada de imediato"
            found += [{**row, "action": "DESDOBRAMENTO", "value": "0", "location": text + "; a quantidade de ações da espécie não muda"},
                      {**row, "kind": "cash", "action": "REST CAP DIN", "value": value, "location": text + f" por R$ {redeemed.group(1)}, pago em dinheiro"}]
            continue
        if r and r["tipo_evento"] in KINDS and r["razao_novas_por_antiga"] and abs(float(r["razao_novas_por_antiga"]) - 1) > SAME:
            ratio, action = float(r["razao_novas_por_antiga"]), KINDS[r["tipo_evento"]]
            approved = r["data_aprovacao"] or r["documento_data_entrega"]
            source = protocol(r)
            location = f"{r['documento_titulo'] or r['documento_tipo']}, entregue em {r['documento_data_entrega']}: razão de {ratio:.10g} ação nova por antiga"
            note = evidence(r)
        elif r and r["razao_novas_por_antiga"] == "1":
            missing.append({**b, "cause": f"documento lido: a ação recebe outro papel, não ações da própria espécie ({r['ativo_distribuido'] or r['tipo_evento']})"})
            continue
        else:
            f = from_fre(b, fre)
            if isinstance(f, str):
                missing.append({**b, "cause": f})
                continue
            ratio, action, approved, source = f["ratio"], f["kind"], str(f["approved_on"]), "fre" + f["first"]["document"]
            location = (f"FRE, quadro 17.3, aprovação de {f['approved_on']}: de {f['first']['shares_before']:.0f} para {f['first']['shares_after']:.0f} ações {b['share_type'][:2]}, "
                        f"razão de {ratio:.10g}; {f['documents']} FRE(s) com a mesma razão")
            note = f"dia ex pela marca E{b['ex_marks']} da COTAHIST de {b['date']}"
        if abs(ex_day(b, ratio)) > FLOOR:
            missing.append({**b, "cause": f"razão documentada {ratio:.10g}, mas o preço de antes estava no mínimo da bolsa e não mede o retorno do dia"})
            continue
        action = "GRUPAMENTO" if ratio < 1 else "DESDOBRAMENTO" if action == "GRUPAMENTO" else action
        value = ratio if ratio < 1 else 100 * (ratio - 1)
        found.append({**base, "action": action, "com_date": str(b["com_date"]), "value": f"{value:.12g}", "approved_on": approved, "source_id": source, "location": location, "note": note,
                      "ex": str(b["date"]), "ln_ex": round(ex_day(b, ratio), 4)})
    return pl.DataFrame(found, schema=dict.fromkeys(COLUMNS, pl.String) | {"ln_ex": pl.Float64}), pl.DataFrame(missing, infer_schema_length=None)


if __name__ == "__main__":
    series = pl.read_parquet(Path(sys.argv[1]) / "series_b3.parquet")
    found, missing = events(series, fre_events(sys.argv[2]), read_documents(), pl.read_csv(DECISIONS, infer_schema_length=0))
    found.write_csv(HERE / "eventos.csv")
    missing.write_csv(HERE / "sem_documento.csv")
    print({"eventos": found.height, "pelo FRE": found["source_id"].str.starts_with("fre").sum(), "sem documento": missing.height})
    print(missing.group_by(pl.col("cause").str.split(":").list.first()).len().sort("len", descending=True).rows())
    if "--gravar" in sys.argv:
        live = pl.read_csv(LIVE, infer_schema=False)
        new = found.select(pl.col(live.columns).cast(pl.String)).join(live, on=KEY, how="anti")
        with LIVE.open("a", encoding="utf8", newline="") as f:
            f.write(new.write_csv(include_header=False))
        print({"linhas acrescentadas": new.height})
