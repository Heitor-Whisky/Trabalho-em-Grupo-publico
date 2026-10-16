"""Triagem de saltos de ativo (|dln| >= 0,40 e >= 0,10) nas 32 companhias novas da v11 (contas candidatas v11, conta 1 consolidada)."""
import zipfile
import re
import numpy as np
import pandas as pd
import polars as pl

S = "C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/"
u = pl.read_parquet("data/research/round15/universo_v11.parquet", columns=["company_id", "name", "new_v11"]).filter(pl.col("new_v11"))
ids = u["company_id"].to_list()
nomes = dict(zip(u["company_id"], u["name"]))
c = (pl.scan_parquet("data/audits/v11_20261004/basic_candidate_accounts_v11.parquet")
     .filter(pl.col("company_id").is_in(ids) & (pl.col("account_code") == "1") & pl.col("consolidated"))
     .select(["company_id", "reference_date", "filing_version", "end_date", "analytic_value"]).collect().to_pandas())
c = c[c.end_date == c.reference_date]
c = c.sort_values("filing_version").groupby(["company_id", "reference_date"]).last().reset_index()
c["a"] = c.analytic_value.astype(float)
c["reference_date"] = pd.to_datetime(c.reference_date)
c = c.sort_values(["company_id", "reference_date"])
c["a_prev"] = c.groupby("company_id").a.shift()
c["r_prev"] = c.groupby("company_id").reference_date.shift()
c = c[(c.a > 0) & (c.a_prev > 0) & ((c.reference_date - c.r_prev).dt.days <= 100)]
c["dln"] = np.log(c.a / c.a_prev)
s = c[c.dln.abs() >= 0.40].copy()
s10 = c[(c.dln.abs() >= 0.10)].copy()
print("companhias novas com contas:", c.company_id.nunique(), "| saltos >= 0,40:", len(s), "| >= 0,10:", len(s10))
cur = {("BR_CVM_025011", "2021-09-30"), ("BR_CVM_026620", "2022-03-31"), ("BR_CVM_026620", "2024-12-31")}
# indice IPE
anos = sorted({d.year for d in s.reference_date})
ipe = []
for a in anos:
    z = zipfile.ZipFile(f"data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes/ipe_cia_aberta_{a}.zip")
    d = pd.read_csv(z.open(z.namelist()[0]), sep=";", encoding="latin1", dtype=str)
    d["cid"] = "BR_CVM_" + d.Codigo_CVM.str.zfill(6)
    ipe.append(d[d.cid.isin(ids)])
ipe = pd.concat(ipe)
ipe["Data_Entrega"] = pd.to_datetime(ipe.Data_Entrega, errors="coerce")
kw = re.compile(r"(?:aquisi|incorpora|combina|cis[aã]o|fus[aã]o|conclus|conclu[ií]|consuma|fechamento|closing|aliena|reorganiza)", re.I)
for j in s.sort_values("dln", key=abs, ascending=False).itertuples():
    tag = "CURADO" if (j.company_id, j.reference_date.date().isoformat()) in cur else ""
    print(f"## {j.company_id} {nomes[j.company_id][:38]} {j.r_prev.date()}->{j.reference_date.date()} {j.a_prev/1e6:,.1f}->{j.a/1e6:,.1f} dln={j.dln:.3f} {tag}")
    x = ipe[(ipe.cid == j.company_id) & ipe.Categoria.fillna("").str.contains("Fato Relevante|Comunicado") &
            (ipe.Data_Entrega > j.r_prev - pd.Timedelta(days=60)) & (ipe.Data_Entrega <= j.reference_date + pd.Timedelta(days=10))]
    x = x[x.Assunto.fillna("").str.contains(kw)]
    for e in x.sort_values("Data_Entrega").itertuples():
        print("     ", e.Data_Entrega.date(), str(e.Categoria)[:14], str(e.Assunto)[:120])
s.assign(name=s.company_id.map(nomes)).to_csv(S + "triagem_novas.csv", index=False)
