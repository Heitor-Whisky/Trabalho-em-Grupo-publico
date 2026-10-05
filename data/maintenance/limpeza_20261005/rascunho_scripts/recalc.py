"""Recálculo independente das bandeiras do E13b (verificador). Não importa o montador. Grava só no rascunho."""
import sys
sys.dont_write_bytecode = True
import glob, json
from pathlib import Path
import numpy as np
import pandas as pd
import polars as pl

RAIZ = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
P = RAIZ / "data/audits/revisao_v11_20261004/evidencias/E13b_eventos_comparabilidade_ampliacao"
E13 = RAIZ / "data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade"
OUT = Path(__file__).resolve().parent

ev = pd.read_csv(P / "eventos_comparabilidade.csv", dtype=str)
ape = pd.read_csv(P / "alertas_por_evento.csv", dtype=str)
alc = pd.read_csv(P / "alertas_comparabilidade.csv", dtype=str)
FICTOR = "BR_CVM_015423"

# ---------- painel v11a + observações v9 ----------
pan = (pl.scan_parquet(RAIZ / "data/audits/formacao_v11_20261004/resultado_v11a/painel_formacao.parquet")
       .select(["company_id", "formation_date", "reference_date", "ticker"]).collect().to_pandas())
obs = (pl.scan_parquet(RAIZ / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet")
       .select(["company_id", "formation_date", "revenue_growth_months", "revenue_growth_expected_months", "included_main"])
       .collect().to_pandas())
for d in (pan, obs):
    d["formation_date"] = pd.to_datetime(d["formation_date"])
pan["reference_date"] = pd.to_datetime(pan["reference_date"])
pan = pan.merge(obs, on=["company_id", "formation_date"], how="left")
pan["origem"] = "painel_formacao_v11a"

# ---------- companhias novas: projeção independente ----------
u = pd.read_parquet(RAIZ / "data/research/round15/universo_v11.parquet", columns=["company_id", "new_v11"])
novas = sorted(u[u.new_v11].company_id) + [FICTOR]
cand = pd.read_csv(RAIZ / "data/audits/formacao_v11_20261004/candidatos/candidatos_novas_base.csv", dtype=str)
mapa = {c: sorted(set(g.ticker) | set(g.predecessor_ticker.dropna())) for c, g in cand.groupby("company_id") if c in novas}
mapa[FICTOR] = ["ATOM3"]
tick = sorted({t for ts in mapa.values() for t in ts} | {"IFCM3"})
fs = sorted(glob.glob(str(RAIZ / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_*.parquet")))
cot = (pl.concat([pl.scan_parquet(f).select(["date", "ticker", "bdi_code"]) for f in fs], how="vertical_relaxed")
       .filter(pl.col("ticker").is_in(tick) & (pl.col("bdi_code") == "02")).select(["ticker", "date"]).unique().collect().to_pandas())
cot["date"] = pd.to_datetime(cot["date"])
docs = (pl.scan_parquet(RAIZ / "data/audits/v11_20261004/documents_v11.parquet").filter(pl.col("company_id").is_in(novas))
        .select(["company_id", "reference_date", "filing_version", "filing_date", "document_type"]).collect().to_pandas())
docs["reference_date"] = pd.to_datetime(docs["reference_date"]); docs["filing_date"] = pd.to_datetime(docs["filing_date"])
docs.to_csv(OUT / "docs_novas.csv", index=False)
dmin = docs.groupby(["company_id", "reference_date"], as_index=False)["filing_date"].min()
quarters = pd.date_range("2011-06-30", "2026-06-30", freq="QE")
proj = []
for cid, ts in mapa.items():
    dt = cot.loc[cot.ticker.isin(ts), "date"]
    if dt.empty:
        continue
    ini, fim = dt.min(), dt.max()
    if cid == FICTOR:
        ini, fim = max(ini, pd.Timestamp("2020-06-30")), min(fim, pd.Timestamp("2024-12-10"))
    g = dmin[dmin.company_id == cid]
    for f in quarters:
        if not (ini <= f < fim):
            continue
        k = g[g.filing_date <= f]
        if k.empty:
            continue
        ref = k.reference_date.max()
        if (f - ref).days > 200:
            continue
        proj.append(dict(company_id=cid, formation_date=f, reference_date=ref, origem="v11_projecao"))
proj = pd.DataFrame(proj)
proj = proj[~proj.set_index(["company_id", "formation_date"]).index.isin(pan.set_index(["company_id", "formation_date"]).index)]

# meses do acumulado da 3.01 nas novas (independente: start/end do ÚLTIMO exercício)
acc = (pl.scan_parquet(RAIZ / "data/audits/v11_20261004/basic_candidate_accounts_v11.parquet")
       .filter(pl.col("company_id").is_in(novas) & pl.col("account_code").is_in(["1", "3.01"]) & pl.col("consolidated"))
       .select(["company_id", "reference_date", "filing_version", "account_code", "exercise_order", "start_date", "end_date", "analytic_value"])
       .collect().to_pandas())
acc.to_parquet(OUT / "acc_novas.parquet")
r = acc[(acc.account_code == "3.01") & (acc.exercise_order == "ÚLTIMO") & (acc.end_date == acc.reference_date)].copy()
r["meses"] = ((pd.to_datetime(r.end_date) - pd.to_datetime(r.start_date)).dt.days / 30.44).round()
mm = r.groupby(["company_id", "reference_date"])["meses"].agg(["max", "min"]).reset_index()
mm["reference_date"] = pd.to_datetime(mm["reference_date"])
proj = proj.merge(mm.rename(columns={"max": "revenue_growth_months", "min": "meses_min"}), on=["company_id", "reference_date"], how="left")
painel = pd.concat([pan, proj], ignore_index=True)

# ---------- contábil v10g (para o teste de reapresentação nas linhas de crescimento) ----------
cids = sorted(set(ev.company_id))
v = (pl.scan_parquet(RAIZ / "data/exports/v10g_20261003/painel_fundamentos.parquet").filter(pl.col("company_id").is_in(cids))
     .select(["company_id", "reference_date", "assets", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]).collect().to_pandas())
v["reference_date"] = pd.to_datetime(v["reference_date"])
# novas: receita do acumulado (última versão)
a2 = acc.sort_values("filing_version").groupby(["company_id", "reference_date", "account_code", "exercise_order", "start_date", "end_date"], dropna=False).last().reset_index()
lin = []
for (cid, ref), g in a2.groupby(["company_id", "reference_date"]):
    a = g[(g.account_code == "1") & (g.end_date == ref)]["analytic_value"]
    cur = g[(g.account_code == "3.01") & (g.exercise_order == "ÚLTIMO") & (g.end_date == ref)].sort_values("start_date")["analytic_value"]
    comp = g[(g.account_code == "3.01") & (g.exercise_order == "PENÚLTIMO")].sort_values("start_date")
    comp = comp[pd.to_datetime(comp.end_date) == pd.Timestamp(ref) - pd.DateOffset(years=1)]["analytic_value"]
    lin.append(dict(company_id=cid, reference_date=pd.Timestamp(ref), assets=float(a.iloc[0]) if len(a) else np.nan,
                    revenue_ytd_same_doc=float(cur.iloc[0]) if len(cur) else np.nan,
                    revenue_ytd_same_doc_prior_year=float(comp.iloc[0]) if len(comp) else np.nan))
v = pd.concat([v[~v.company_id.isin(novas)], pd.DataFrame(lin)], ignore_index=True)
v.to_csv(OUT / "contabil_eventos.csv", index=False)

def meses(row):
    for c in ("revenue_growth_months", "revenue_growth_expected_months"):
        x = row.get(c)
        if pd.notna(x) and x > 0:
            return float(x), c
    return float(row["reference_date"].month), "mes_da_referencia"

def flags(ref, m, d, trat, cid):
    ini_atual = ref + pd.Timedelta(days=1) - pd.DateOffset(months=int(round(m)))
    ini_comp = ini_atual - pd.DateOffset(years=1)
    c = ini_comp < d <= ref
    n = (ref - pd.DateOffset(years=1)) < d <= ref
    nota = ""
    if c and trat == "reorganizacao_com_predecessora":
        c, nota = False, "pred"
    elif c and trat == "cisao_com_reapresentacao":
        g = v[v.company_id == cid].set_index("reference_date")
        k = ref - pd.DateOffset(years=1)
        comp = g.loc[ref, "revenue_ytd_same_doc_prior_year"] if ref in g.index else np.nan
        orig = g.loc[k, "revenue_ytd_same_doc"] if k in g.index else np.nan
        if k >= d:
            c, nota = False, "cisao_k>=d"
        elif pd.notna(comp) and pd.notna(orig) and orig and abs(comp / orig - 1) > 0.02:
            c, nota = False, f"cisao_reapresentado {comp/orig:.3f}"
        else:
            nota = "cisao_igual"
    return c, n, ini_comp, nota

rows = []
for _, e in ev.iterrows():
    if e.quebra_contabil_material != "True":
        continue
    d = pd.Timestamp(e.data_evento_economico)
    p = painel[painel.company_id == e.company_id]
    for _, row in p.iterrows():
        m, fonte_m = meses(row)
        c, n, ini_comp, nota = flags(row.reference_date, m, d, e.tratamento_contabil, e.company_id)
        rows.append(dict(evento_id=e.evento_id, company_id=e.company_id, formation_date=row.formation_date, reference_date=row.reference_date,
                         meses=m, fonte_meses=fonte_m, meses_min=row.get("meses_min"), cresc=c, nivel=n, ini_comp=ini_comp, nota=nota,
                         origem=row.origem, included=row.get("included_main"), d=d))
R = pd.DataFrame(rows)
R.to_csv(OUT / "recalc_todas_linhas.csv", index=False)
mine = R[R.cresc | R.nivel].copy()
mine["fd"] = mine.formation_date.dt.strftime("%Y-%m-%d")
ape["k"] = ape.evento_id + "|" + ape.company_id + "|" + ape.formation_date
mine["k"] = mine.evento_id + "|" + mine.company_id + "|" + mine.fd
so_meu = sorted(set(mine.k) - set(ape.k)); so_deles = sorted(set(ape.k) - set(mine.k))
print("pares evento x linha: meus", len(mine), "deles", len(ape), "só meus", so_meu[:50], "só deles", so_deles[:50])
mg = mine.merge(ape[["k", "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "reference_date"]], on="k", how="inner")
dif = mg[(mg.cresc.astype(str) != mg.quebra_comparabilidade_crescimento) | (mg.nivel.astype(str) != mg.quebra_comparabilidade_nivel)
         | (mg.reference_date_x.dt.strftime("%Y-%m-%d") != mg.reference_date_y)]
print("diferenças de bandeira/referência:", len(dif)); print(dif[["k", "cresc", "nivel", "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel"]].to_string())
print("linhas que dependem do fallback de meses:", mine[mine.fonte_meses != "revenue_growth_months"][["k", "fonte_meses", "meses", "cresc", "nivel"]].to_string())
print("projeção: meses max != min:", mine[(mine.origem == "v11_projecao") & mine.meses_min.notna() & (mine.meses != mine.meses_min)][["k"]].to_string())
# agregação por linha
ag = mine.groupby(["company_id", "fd"]).agg(c=("cresc", "any"), n=("nivel", "any"), d=("d", "max"), ids=("evento_id", lambda s: "; ".join(s)), origem=("origem", "first"), inc=("included", "first")).reset_index()
e13 = pd.read_csv(E13 / "alertas_comparabilidade.csv", dtype=str)
ver = json.load(open(E13 / "verificacao.json", encoding="utf-8"))
ex = set(zip(e13.company_id, e13.formation_date)) | {(x["company_id"], x["formation_date"]) for x in ver["alertas_corrigidos"]}
ag["existe"] = [(a, b) in ex for a, b in zip(ag.company_id, ag.fd)]
print("linhas agregadas:", len(ag), "sobre existentes:", ag.existe.sum(), ag[ag.existe].to_string())
nov = ag[~ag.existe]
alc_k = set(zip(alc.company_id, alc.formation_date)); my_k = set(zip(nov.company_id, nov.fd))
print("alertas novos meus", len(nov), "deles", len(alc), "só meus", sorted(my_k - alc_k), "só deles", sorted(alc_k - my_k))
m2 = nov.merge(alc, left_on=["company_id", "fd"], right_on=["company_id", "formation_date"])
d2 = m2[(m2.c.astype(str) != m2.quebra_comparabilidade_crescimento) | (m2.n.astype(str) != m2.quebra_comparabilidade_nivel)
        | (m2.d.dt.strftime("%Y-%m-%d") != m2.data_evento_economico)]
print("dif agregadas:", len(d2), d2[["company_id", "fd", "c", "n", "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "d", "data_evento_economico"]].to_string())
print("contagens: C", int(nov.c.sum()), "N", int(nov.n.sum()), "proj", int((nov.origem == "v11_projecao").sum()), "v11a", int((nov.origem != "v11_projecao").sum()),
      "incl", int(nov[nov.origem != "v11_projecao"].inc.fillna(False).astype(bool).sum()))
print("conhecimento > formação:", (pd.to_datetime(alc.data_conhecimento_evento) > pd.to_datetime(alc.formation_date)).sum())
print("projeção total linhas", len(proj), "companhias", proj.company_id.nunique())
cf = cot[cot.ticker == "IFCM3"].date
print("IFCM3 primeiro pregão", cf.min() if len(cf) else None)
