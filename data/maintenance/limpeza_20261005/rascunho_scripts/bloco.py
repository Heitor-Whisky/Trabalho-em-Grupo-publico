"""Verificação independente E17a: recálculo em bloco das 73 janelas pela convenção documental.
Insumos brutos: COTAHIST à vista v11 (pontas por ISIN do Yahoo), coletas brutas da B3 (eventos_acoes / eventos_dinheiro),
proporções documentadas do coletor (decisoes.csv), retorno do Yahoo da formação v11 sem correções.
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
TEMA = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes"
OUT = Path(sys.argv[1])
FORM = ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
COLS = ["eventos_b3_20261002", "eventos_b3_recuperadas_20261003", "eventos_b3_v11_20261004", "eventos_b3_fictor_v11_20261004"]
KEY = ["company_id", "formation_date"]

dec = pl.read_csv(TEMA / "decisoes.csv", infer_schema_length=0)
form = pl.read_parquet(FORM).with_columns(pl.col("formation_date").cast(pl.String))
w = dec.select("id", *KEY, "ticker", "provider_symbol", "proporcao_documentada", "decisao", "diferenca_pp", "retorno_b3_ligado",
               "retorno_yahoo").join(
    form.select(*KEY, pl.col("provider_symbol").alias("ps_form"), "entry", "exit", "return_yahoo_adj", "entry_close", "exit_close",
                "entry_traded", "exit_traded", "return_status"), on=KEY, how="left")
assert w.height == 74 and w["ps_form"].null_count() == 0
assert (w["ps_form"] == w["provider_symbol"]).all()

syms = w["provider_symbol"].unique().to_list()
y = pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol").is_in(syms)).collect()
isin_y = y.group_by("provider_symbol").agg(pl.col("isin").unique())

anos = range(2012, 2027)
cot = pl.concat([pl.scan_parquet(VISTA / f"COTAHIST_VISTA_{a}.parquet").select(
    "date", "ticker", "isin", "bdi_code", "share_spec", "close_raw", "close_per_unit", "quote_factor", "quantity", "volume", "trades_count",
    "dist_number").collect() for a in anos])
cal = sorted(set(cot["date"].to_list()))


def next_day(d):
    for c in cal:
        if c > d:
            return c
    raise ValueError(d)


def br_date(s):
    d, m, a = s.split("/")
    return f"{a}-{m}-{d}"


def num(s):
    return float(str(s).replace(".", "").replace(",", ".")) if "," in str(s) else float(s)


ea = pl.concat([pl.read_parquet(ROOT / "data/research" / c / "eventos_acoes.parquet") for c in COLS if
                pl.read_parquet(ROOT / "data/research" / c / "eventos_acoes.parquet").height]).unique()
ed_parts = []
for c in COLS:
    x = pl.read_parquet(ROOT / "data/research" / c / "eventos_dinheiro.parquet")
    ed_parts.append(x.with_columns(pl.lit(c).alias("_col")))
ed = pl.concat(ed_parts)
em = pl.concat([pl.read_parquet(ROOT / "data/research" / c / "emissores.parquet").select("code", "company_id") for c in COLS]).unique()

tri = {(a, b): c for a, b, c in pl.read_csv(ROOT / "data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv", infer_schema_length=0).filter(
    pl.col("grupo") == "acoes").select("company_id", "formation_date", "predecessor_ticker").rows()}
CLASSE = {"3": "ON", "4": "PN", "5": "PNA", "6": "PNB"}
out = []
for r in w.iter_rows(named=True):
    rec = dict(id=r["id"], company_id=r["company_id"], formation_date=r["formation_date"], ticker=r["ticker"],
               provider_symbol=r["provider_symbol"], entry=str(r["entry"]), exit=str(r["exit"]), decisao_coletor=r["decisao"],
               ret_yahoo=r["return_yahoo_adj"], ret_yahoo_dec=float(r["retorno_yahoo"]))
    if r["decisao"] == "remetida_E17c":
        out.append(rec)
        continue
    isins = isin_y.filter(pl.col("provider_symbol") == r["provider_symbol"])["isin"].to_list()[0]
    isins = [i for i in isins if i]
    e0, e1 = str(r["entry"]), str(r["exit"])
    p = cot.filter(pl.col("isin").is_in(isins) & pl.col("date").is_in([e0, e1]))
    if p.height != 2:
        # ISIN mudou com o código: tenta o código atual e o antecessor da triagem
        pred = tri.get((r["company_id"], r["formation_date"]))
        p = cot.filter(pl.col("ticker").is_in([r["ticker"], pred or r["ticker"]]) & pl.col("date").is_in([e0, e1]))
    rec["isin_yahoo"] = ";".join(isins)
    rec["n_pontas"] = p.height
    if p.height != 2:
        rec["erro"] = f"pontas: {p.height}"
        out.append(rec)
        continue
    a = p.filter(pl.col("date") == e0).row(0, named=True)
    b = p.filter(pl.col("date") == e1).row(0, named=True)
    rec.update(tk_entry=a["ticker"], tk_exit=b["ticker"], isin_entry=a["isin"], isin_exit=b["isin"], P0=a["close_per_unit"], P1=b["close_per_unit"],
               P0_raw=a["close_raw"], P1_raw=b["close_raw"], qf0=a["quote_factor"], qf1=b["quote_factor"],
               vol0=a["volume"], vol1=b["volume"], q0=a["quantity"], q1=b["quantity"], bdi0=a["bdi_code"], bdi1=b["bdi_code"],
               yahoo_close_entry=r["entry_close"], yahoo_close_exit=r["exit_close"])
    # eventos documentados (proporção do coletor; data = ex)
    docev = []
    if r["proporcao_documentada"]:
        for part in r["proporcao_documentada"].split(";"):
            d, v = part.strip().split(":")
            docev.append((d.strip(), num(v.strip()), "doc"))
    # eventos registrados pela B3 (isin do papel, ex na janela)
    isin_now = set([a["isin"], b["isin"]] + isins)
    b3ev = []
    for e in ea.filter(pl.col("isinCode").is_in(list(isin_now)) & pl.col("label").is_in(["BONIFICACAO", "DESDOBRAMENTO", "GRUPAMENTO"])).iter_rows(named=True):
        if e["assetIssued"] and e["assetIssued"] != e["isinCode"]:
            continue
        com = br_date(e["lastDatePrior"])
        if e0 <= com < e1:
            f = num(e["factor"])
            ratio = f if e["label"] == "GRUPAMENTO" else 1 + f / 100
            b3ev.append((next_day(com), ratio, "b3:" + e["label"]))
    eventos = sorted(docev + b3ev)
    rec["eventos"] = "; ".join(f"{d} {v:.11f} {s}" for d, v, s in eventos)
    # proventos em dinheiro da B3 (bruto), código do emissor, classe
    codes = set(em.filter(pl.col("company_id") == r["company_id"])["code"].to_list()) | {a["ticker"][:4], b["ticker"][:4], r["ticker"][:4]}
    classe = CLASSE[r["ticker"][4:]]
    cands = ed.filter(pl.col("code").is_in(list(codes)) & (pl.col("typeStock") == classe))
    prov = []
    for x in cands.iter_rows(named=True):
        com = br_date(x["lastDatePriorEx"])
        if e0 <= com < e1:
            prov.append(dict(com=com, ex=next_day(com), v=num(x["valueCash"]) / num(x["quotedPerShares"] or "1"), tipo=x["corporateAction"],
                             aprov=x["dateApproval"], col=x["_col"], code=x["code"]))
    # deduplicação: idêntico entre coletas conta uma vez; repetição dentro da mesma coleta fica como variante
    def chave(z):
        return (z["com"], z["v"], z["tipo"], z["aprov"])
    uniq = {}
    for z in prov:
        uniq.setdefault(chave(z), []).append(z)
    prov_u = [v[0] for v in uniq.values()]
    prov_all_within = []
    for k, v in uniq.items():
        cols = {}
        for z in v:
            cols.setdefault((z["code"], z["col"]), []).append(z)
        prov_all_within += max(cols.values(), key=len)
    rec["proventos_b3"] = "; ".join(f"ex {z['ex']} {z['tipo']} {z['v']:.9f}" for z in sorted(prov_u, key=lambda z: z["ex"]))
    rec["n_prov_u"] = len(prov_u)
    rec["n_prov_rep"] = len(prov_all_within)

    def ligar(provs, eventos):
        tot = math.prod(v for _, v, _ in eventos) if eventos else 1.0
        caixa = 0.0
        for z in provs:
            acc = math.prod([v for d, v, _ in eventos if d < z["ex"]]) if eventos else 1.0
            caixa += z["v"] * acc
        return (rec["P1"] * tot + caixa) / rec["P0"] - 1, caixa, tot

    ret_u, caixa_u, tot = ligar(prov_u, eventos)
    ret_r, caixa_r, _ = ligar(prov_all_within, eventos)
    ret_sem_doc = ligar(prov_u, [e for e in eventos if e[2] != "doc"])[0]
    rec.update(acoes_acum=tot, caixa_u=caixa_u, caixa_rep=caixa_r, ret_doc=ret_u, ret_doc_rep=ret_r, ret_sem_evento_doc=ret_sem_doc,
               dif_pp=100 * (ret_u - r["return_yahoo_adj"]), dif_rep_pp=100 * (ret_r - r["return_yahoo_adj"]),
               dif_coletor_pp=float(r["diferenca_pp"]), ret_coletor=float(r["retorno_b3_ligado"]))
    out.append(rec)

df = pl.DataFrame(out, infer_schema_length=None)
df.write_csv(OUT / "bloco.csv")
print(df.select("id", "ticker", "formation_date", "tk_entry", "P0", "P1", "vol0", "vol1", "acoes_acum", "caixa_u", "caixa_rep", "ret_yahoo", "ret_doc",
                "dif_pp", "dif_rep_pp", "dif_coletor_pp", "decisao_coletor").to_pandas().to_string())
