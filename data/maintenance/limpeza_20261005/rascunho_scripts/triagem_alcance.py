"""Para cada salto de ativo nao coberto (triagem E13), quantas linhas incluidas da v9 cairiam nas janelas de alerta."""
import pandas as pd
import polars as pl
import numpy as np

B = "data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade/"
S = "C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/"
t = pd.read_csv(B + "triagem_saltos_ativo.csv", parse_dates=["ref_anterior", "reference_date"])
t = t[~t.coberto_por_evento_curado].copy()
ids = sorted(t.company_id.unique())
v = (pl.scan_parquet("data/exports/v10g_20261003/painel_fundamentos.parquet").filter(pl.col("company_id").is_in(ids))
     .select(["company_id", "reference_date", "assets"]).collect().to_pandas())
v["reference_date"] = pd.to_datetime(v.reference_date)
v = v.sort_values(["company_id", "reference_date"])
v["a_next"] = v.groupby("company_id").assets.shift(-1)
v["a_prev"] = v.groupby("company_id").assets.shift(1)
p = (pl.scan_parquet("data/audits/formacao_v11_20261004/resultado_v11a/painel_formacao.parquet").filter(pl.col("company_id").is_in(ids))
     .select(["company_id", "formation_date", "reference_date", "name"]).collect().to_pandas())
o = (pl.scan_parquet("data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet").filter(pl.col("company_id").is_in(ids))
     .select(["company_id", "formation_date", "included_main", "revenue_growth_months"]).collect().to_pandas())
for d in (p, o):
    d["formation_date"] = pd.to_datetime(d.formation_date)
p["reference_date"] = pd.to_datetime(p.reference_date)
p = p.merge(o, on=["company_id", "formation_date"], how="left")
nomes = p.drop_duplicates("company_id").set_index("company_id")["name"].to_dict()

out = []
for _, j in t.iterrows():
    g = v[(v.company_id == j.company_id) & (v.reference_date == j.reference_date)]
    a_next = g.a_next.iloc[0] if len(g) else np.nan
    a_prev = g.a_prev.iloc[0] if len(g) else np.nan
    # artefato: o salto reverte no trimestre seguinte ou e reversao do anterior
    rev_next = pd.notna(a_next) and a_next > 0 and abs(np.log(a_next / (j.ativo_mi * 1e6)) + j.dln) < 0.25
    q = p[(p.company_id == j.company_id) & p.reference_date.notna()]
    d = j.reference_date  # qualquer dia do trimestre do salto gera as mesmas bandeiras (janelas alinhadas a trimestres)
    n_c = n_n = n_inc = 0
    linhas = []
    for _, r in q.iterrows():
        ref = r.reference_date
        mm = int(round(r.revenue_growth_months)) if pd.notna(r.revenue_growth_months) and r.revenue_growth_months > 0 else ref.month
        ini_comp = (ref + pd.Timedelta(days=1)) - pd.DateOffset(months=mm) - pd.DateOffset(years=1)
        # evento em (ref_anterior, reference_date]; usar o fim do trimestre como data representativa
        c = ini_comp < d <= ref
        n = (ref - pd.DateOffset(years=1)) < d <= ref
        if c or n:
            if r.included_main is True or r.included_main == True:
                n_inc += 1
                linhas.append(r.formation_date.date().isoformat())
    out.append(dict(company_id=j.company_id, name=nomes.get(j.company_id, ""), ref_anterior=j.ref_anterior.date(), reference_date=j.reference_date.date(),
                    ativo_anterior_mi=j.ativo_anterior_mi, ativo_mi=j.ativo_mi, dln=j.dln, artefato_reverte=rev_next,
                    linhas_incluidas_no_alcance=n_inc, formacoes_incluidas=";".join(linhas)))
r = pd.DataFrame(out)
r.to_csv(S + "triagem_alcance.csv", index=False)
x = r[(r.linhas_incluidas_no_alcance > 0)]
print("saltos nao cobertos:", len(r), "| com linhas incluidas no alcance:", len(x), "| destes, nao artefato:", int((~x.artefato_reverte).sum()))
print("linhas incluidas no alcance (soma, nao artefato):", int(x[~x.artefato_reverte].linhas_incluidas_no_alcance.sum()))
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 60)
x = x[~x.artefato_reverte].assign(abs=lambda d: d.dln.abs()).sort_values("abs", ascending=False)
print(x.drop(columns=["abs"]).to_string(index=False))
