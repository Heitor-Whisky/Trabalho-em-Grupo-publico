"""E1: confere cada decisão contra a COTAHIST. Para dinheiro, o valor pago contra o fechamento do último pregão (a distância grande aponta
grupamento, desdobramento ou o evento errado); para troca, a relação × o fechamento da incorporadora no último pregão contra o fechamento
da companhia, e se a incorporadora tem pregão nesse dia. Uso: python validar.py <fila.csv> <decisoes.psv>"""
import sys
from pathlib import Path

import polars as pl

RAIZ = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/research")


def cotahist(anos):
    arq = {int(p.stem[-4:]): p for p in sorted((RAIZ / "cotahist_vista_v11_20261004/anos").glob("COTAHIST_VISTA_*.parquet"))}
    arq[2026] = RAIZ / "cotahist_b3_20261207/vista/COTAHIST_VISTA_2026.parquet"
    return pl.concat([pl.read_parquet(arq[a], columns=["date", "ticker", "close_per_unit"]).with_columns(pl.col("date").cast(pl.Utf8))
                      for a in sorted(anos) if a in arq])


def main(fila, decisoes):
    f = pl.read_csv(fila, infer_schema=False).select("company_id", "simbolo_b3", "ultimo_pregao_b3")
    d = pl.read_csv(decisoes, separator="|", infer_schema=False, quote_char=None).join(f, on="company_id", how="left")
    anos = {int(x[:4]) for x in d["ultimo_pregao_b3"]}
    c = cotahist(anos)
    for x in d.iter_rows(named=True):
        tk, dia = x["simbolo_b3"].removesuffix(".B3"), x["ultimo_pregao_b3"]
        g = c.filter((pl.col("ticker") == tk) & (pl.col("date") <= dia)).sort("date")
        fech = g["close_per_unit"][-1] if g.height else None
        ult = g["date"][-1] if g.height else None
        msg = f"{x['company_id']} {tk} último {dia} (cotahist {ult}) fecho {fech} tipo {x['tipo']}"
        if x["tipo"] == "dinheiro" and fech:
            msg += f" | valor {x['valor_dinheiro']} razão {float(x['valor_dinheiro']) / fech:.3f}"
        if x["tipo"] == "troca" and fech:
            acq = (x["simbolo_incorporadora"] or "").removesuffix(".B3")
            a = c.filter((pl.col("ticker") == acq) & (pl.col("date") == dia))
            if a.height:
                v = float(x["relacao_troca"]) * a["close_per_unit"][0] + float(x["valor_dinheiro"] or 0)
                msg += f" | {acq} {a['close_per_unit'][0]} → valor {v:.3f} razão {v / fech:.3f}"
            else:
                msg += f" | {acq} SEM PREGÃO em {dia}"
        print(msg)


if __name__ == "__main__":
    main(*sys.argv[1:])
