"""Triagem exploratória (scratch) para o E13b."""
import io
import zipfile
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

RAIZ = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
E13 = RAIZ / "data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade"
E08 = RAIZ / "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes"
OUT = Path(__file__).resolve().parent

spec = importlib.util.spec_from_file_location("m13", E13 / "montar_eventos.py")
m13 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m13)

PAINEL = RAIZ / "data/audits/formacao_v11_20261004/resultado_v11a/painel_formacao.parquet"
p = m13.ler_painel(PAINEL, m13.OBS_V9)
print("painel", p.shape, p.included_main.fillna(False).astype(bool).sum())

# IPE
ipes = []
for ano in range(2010, 2027):
    f = E13 / "fontes" / f"ipe_cia_aberta_{ano}.zip"
    if not f.exists():
        f = E08 / f"ipe_cia_aberta_{ano}.zip"
    z = zipfile.ZipFile(f)
    n = [x for x in z.namelist() if x.endswith(".csv")][0]
    d = pd.read_csv(io.BytesIO(z.read(n)), sep=";", encoding="latin1", dtype=str, on_bad_lines="skip")
    d["ano_ipe"] = ano
    ipes.append(d)
ipe = pd.concat(ipes, ignore_index=True)
ipe = ipe[ipe.Categoria.isin(["Fato Relevante", "Comunicado ao Mercado", "Aviso aos Acionistas"])].copy()
ipe["cod"] = ipe.Codigo_CVM.astype(int)
ipe["entrega"] = pd.to_datetime(ipe.Data_Entrega, errors="coerce")
ipe["dref"] = pd.to_datetime(ipe.Data_Referencia, errors="coerce")
txt = (ipe.Tipo.fillna("") + " " + ipe.Especie.fillna("") + " " + ipe.Assunto.fillna("")).str.lower()
KW = ["conclus", "consuma", "fechamento", "closing", "incorpora", "aquisi", "combina", "fusão", "fusao", "cisão", "cisao",
      "reorganiza", "aliena", "venda", "desinvest", "alienação", "compra", "efetiva", "associa", "reestrutura", "permuta",
      "transaç", "transac", "operação", "operacao", "desconsolid", "upi", "joint"]
ipe["kw"] = txt.apply(lambda s: any(k in s for k in KW))
ipe["texto"] = (ipe.Categoria.str[:2] + "|" + ipe.Data_Entrega.fillna("") + "|" + ipe.Assunto.fillna(ipe.Tipo.fillna("")).str[:140]
                + "|" + ipe.Protocolo_Entrega.fillna("") + "|" + ipe.Link_Download.fillna("").str.extract(r"numProtocolo=(\d+)")[0].fillna(""))
ipe.to_pickle(OUT / "ipe_eventuais.pkl")


def alcance(cid, r1):
    g = p[p.company_id == cid]
    linhas, inc = [], []
    for _, row in g.iterrows():
        cresc, nivel, _ = m13.bandeiras(row.reference_date, m13.meses_crescimento(row), r1, {"trat": "aquisicao", "cid": cid}, None)
        if cresc or nivel:
            linhas.append(row.formation_date)
            if bool(row.get("included_main")) and row.get("included_main") == row.get("included_main"):
                inc.append(row.formation_date.date().isoformat())
    return len(linhas), inc


def ipe_janela(cid, r0, r1, folga=20):
    cod = int(cid[-6:])
    x = ipe[(ipe.cod == cod) & (ipe.entrega > r0) & (ipe.entrega <= r1 + pd.Timedelta(days=folga)) & ipe.kw]
    return " || ".join(x.sort_values("entrega").texto.tolist())


# A. v10g
s = pd.read_csv(E13 / "triagem_saltos_ativo.csv", parse_dates=["ref_anterior", "reference_date"])
vv = pl.scan_parquet(m13.V10G).select(["company_id", "reference_date", "assets"]).collect().to_pandas()
vv["reference_date"] = pd.to_datetime(vv["reference_date"])
vv = vv.sort_values(["company_id", "reference_date"])
nomes = p.groupby("company_id")["name"].first()
lin = []
for _, r in s[~s.coberto_por_evento_curado].iterrows():
    g = vv[vv.company_id == r.company_id].set_index("reference_date")["assets"]
    pos = g.index.get_loc(r.reference_date)
    nxt = g.iloc[pos + 1] if pos + 1 < len(g) else np.nan
    rev = bool(pd.notna(nxt) and nxt > 0 and abs(np.log(nxt / g.iloc[pos]) + r.dln) < 0.5 * abs(r.dln) and np.sign(np.log(nxt / g.iloc[pos])) != np.sign(r.dln))
    n, inc = alcance(r.company_id, r.reference_date)
    lin.append(dict(company_id=r.company_id, nome=nomes.get(r.company_id, ""), r0=r.ref_anterior.date(), r1=r.reference_date.date(),
                    ativo0=r.ativo_anterior_mi, ativo1=r.ativo_mi, dln=r.dln, reverte=rev, n_alcance=n, n_inc=len(inc),
                    inc=";".join(inc), ipe=ipe_janela(r.company_id, r.ref_anterior, r.reference_date)))
A = pd.DataFrame(lin)
A.to_csv(OUT / "triagem_v10g.csv", index=False, encoding="utf-8")
print("v10g", len(A), (A.n_inc > 0).sum(), ((A.n_inc > 0) & ~A.reverte).sum(), ((A.n_inc > 0) & ~A.reverte & (A.ipe != "")).sum())

# C. novas
u = pd.read_parquet(RAIZ / "data/research/round15/universo_v11.parquet", columns=["company_id", "name", "new_v11"])
novas = sorted(u[u.new_v11].company_id.tolist()) + ["BR_CVM_015423"]
c = (pl.scan_parquet(m13.CONTAS_V11)
     .filter(pl.col("company_id").is_in(novas) & (pl.col("account_code") == "1") & pl.col("consolidated"))
     .select(["company_id", "reference_date", "filing_version", "end_date", "analytic_value", "document_type"]).collect().to_pandas())
c["analytic_value"] = c["analytic_value"].astype(float)
c = c[c.end_date == c.reference_date].sort_values("filing_version").groupby(["company_id", "reference_date"]).last().reset_index()
c["reference_date"] = pd.to_datetime(c.reference_date)
c = c.sort_values(["company_id", "reference_date"])
c["a0"] = c.groupby("company_id").analytic_value.shift()
c["r0"] = c.groupby("company_id").reference_date.shift()
c = c[(c.analytic_value > 0) & (c.a0 > 0) & ((c.reference_date - c.r0).dt.days <= 100)]
c["dln"] = np.log(c.analytic_value / c.a0)
nm = dict(zip(u.company_id, u.name))
lin = []
for _, r in c[c.dln.abs() >= 0.10].iterrows():
    ip = ipe_janela(r.company_id, r.r0, r.reference_date)
    if abs(r.dln) >= 0.40 or ip:
        lin.append(dict(company_id=r.company_id, nome=nm.get(r.company_id, ""), r0=r.r0.date(), r1=r.reference_date.date(),
                        ativo0=round(r.a0 / 1e6, 1), ativo1=round(r.analytic_value / 1e6, 1), dln=round(r.dln, 4), ipe=ip))
C = pd.DataFrame(lin)
C.to_csv(OUT / "triagem_novas.csv", index=False, encoding="utf-8")
print("novas", len(C), (C.dln.abs() >= 0.4).sum())
