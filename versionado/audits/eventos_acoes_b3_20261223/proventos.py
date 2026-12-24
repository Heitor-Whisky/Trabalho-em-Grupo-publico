"""O provento que cai no mesmo dia de um evento em ações é por ação antiga ou nova? A prova é o montante pago, do quadro 3.5 do FRE.

    python versionado/audits/eventos_acoes_b3_20261223/proventos.py <pasta das séries canônicas> <pasta dos zips do FRE (dados abertos)>

O motor lê todo provento por ação antiga. Para cada linha de ``eventos.csv`` com provento no dia: montante da espécie dividido pelo valor por ação dá a quantidade de ações que
recebeu. Se ela é a de antes do evento (quadro 17.3), menos até 7% de ações em tesouraria, a base é ``antiga``; se é a de depois, ``nova``. Quando as duas servem, ou nenhuma, a linha
fica ``sem prova``, e nada muda. Grava ``proventos_no_dia.csv``."""
import sys
import zipfile
from datetime import timedelta
from itertools import combinations
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import montar  # noqa: E402

TREASURY, OVER, PAID_WITHIN = 0.07, 0.002, 300


def amounts(folder):
    """Montantes pagos por espécie (quadro 3.5), uma linha por companhia, espécie, data de pagamento e valor."""
    rows = []
    for path in sorted(Path(folder).glob("fre_cia_aberta_*.zip")):
        year = path.stem[-4:]
        with zipfile.ZipFile(path) as z:
            t = montar._csv(z, f"fre_cia_aberta_distribuicao_dividendos_classe_acao_{year}.csv")
            documents = montar._csv(z, f"fre_cia_aberta_{year}.csv").select("CD_CVM", "ID_DOC").unique("ID_DOC")
        if t is not None:
            rows.append(t.join(documents, left_on="ID_Documento", right_on="ID_DOC").select(
                ("BR_CVM_" + pl.col("CD_CVM").str.zfill(6)).alias("company_id"), pl.when(pl.col("Especie_Acao").str.starts_with("Ord")).then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("share"),
                pl.col("Data_Pagamento_Dividendo").str.to_date(strict=False).alias("paid_on"), pl.col("Montante").cast(pl.Float64, strict=False).alias("amount"), pl.col("ID_Documento").alias("document")))
    t = pl.concat(rows).filter(pl.col("paid_on").is_not_null() & (pl.col("amount") > 0))
    return t.group_by("company_id", "share", "paid_on", "amount").agg(pl.col("document").cast(pl.Int64).min())


def payments(rows):
    """(montante, datas, documento) de cada pagamento, e dos pares que são um provento só: duas metades quase iguais em datas diferentes, ou dois valores no mesmo dia."""
    out = [(r["amount"], str(r["paid_on"]), r["document"]) for r in rows]
    for a, b in combinations(rows, 2):
        if a["paid_on"] == b["paid_on"] or abs(a["amount"] / b["amount"] - 1) < 0.001:
            out.append((a["amount"] + b["amount"], " e ".join(sorted({str(a["paid_on"]), str(b["paid_on"])})), a["document"]))
    return out


def basis(amount, cash, before, ratio):
    """``antiga``, ``nova`` ou None, pela quantidade de ações que ``amount`` a ``cash`` por ação paga."""
    paid = amount / cash
    old, new = (1 - TREASURY <= paid / n <= 1 + OVER for n in (before, before * ratio))
    return None if old == new else "antiga" if old else "nova"


def table(series, events, fre, paid):
    s = series.select("provider_symbol", "date", "cash_per_share", pl.col("close").shift(1).over("provider_symbol", order_by="date").alias("previous"))
    e = events.filter((pl.col("kind") == "stock") & (pl.col("value") != "0")).with_columns(pl.col("ex").str.to_date().alias("date")).join(s, on=["provider_symbol", "date"]).filter(pl.col("cash_per_share") > 0)
    rows = []
    for r in e.sort("company_id", "provider_symbol", "date").iter_rows(named=True):
        value, cash = float(r["value"]), r["cash_per_share"]
        ratio = value if r["action"] == "GRUPAMENTO" else 1 + value / 100
        share = "ON" if r["share_type"].startswith("ON") else "PN" if r["share_type"].startswith("PN") else None
        near = fre.filter((pl.col("company_id") == r["company_id"]) & pl.col("share").eq_missing(pl.lit(share)) & pl.col("approved_on").is_between(r["date"] - timedelta(120), r["date"] + timedelta(3))
                          & ((pl.col("ratio") / ratio - 1).abs() < 0.02))
        found = []
        for before in near["shares_before"].unique().sort().to_list():
            for amount, dates, document in payments(paid.filter((pl.col("company_id") == r["company_id"]) & pl.col("share").eq_missing(pl.lit(share)) & pl.col("paid_on").is_between(r["date"], r["date"] + timedelta(PAID_WITHIN))).sort("paid_on", "amount").to_dicts()):
                if which := basis(amount, cash, before, ratio):
                    found.append((which, f"FRE {document}, quadro 3.5: R$ {amount:.2f} pagos em {dates}, ou {amount / cash:.0f} ações; {before:.0f} antes do evento e {before * ratio:.0f} depois"))
        answer = {w for w, _ in found}
        clear = len(answer) == 1
        rows.append({"company_id": r["company_id"], "ticker": r["provider_symbol"].split(".")[0], "data_com": r["com_date"], "razao": round(ratio, 8), "provento_por_acao": cash,
                     "peso_pontos": round(100 * cash * abs(ratio - 1) / r["previous"], 2), "base": answer.pop() if clear else "sem prova",
                     "evidencia": found[0][1] if clear else "montantes que servem às duas bases" if found else "nenhum montante do FRE casa com o provento"})
    return pl.DataFrame(rows)


if __name__ == "__main__":
    t = table(pl.read_parquet(Path(sys.argv[1]) / "series_b3.parquet"), pl.read_csv(HERE / "eventos.csv", infer_schema=False), montar.fre_events(sys.argv[2]), amounts(sys.argv[2]))
    t.write_csv(HERE / "proventos_no_dia.csv")
    print(t.group_by("base").len().sort("base").rows(), "com peso de 0,2 ponto ou mais:", t.filter(pl.col("peso_pontos") >= 0.2).group_by("base").len().sort("base").rows())
