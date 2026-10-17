"""Reproduz, sobre os dados da v12, os 56 saltos de ativo pendentes do E13b que alcançam linhas da base.

Executar da raiz: python data/audits/didatico_v12_20261017/comparabilidade/curadoria_saltos/reproduzir_saltos.py
Origem: triagem_saltos_e13b.csv (situacao_e13b = pendente, painel v10g com |Δln| >= 0,40, sem reversão no trimestre seguinte e com
linha incluída da base v9 no alcance) = 56 saltos e 181 linhas distintas (LEIA_ME do E13b, "Pendências da triagem v10g").
Na v12: ativo do painel v12 (painel_fundamentos), alcance pelas regras do E13 (m13.bandeiras, tratamento "aquisicao") sobre a formação
v12, e linhas da base = base_principal da v11.4 (a base vigente; a base v12 ainda não existe). Saída: saltos_v12.csv e linhas_alcance_v12.csv.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EV = ROOT / "data/audits/revisao_v11_20261004/evidencias"
TRIAGEM = EV / "E13b_eventos_comparabilidade_ampliacao/triagem_saltos_e13b.csv"
PAINEL_V12 = ROOT / "data/exports/v12_20261017/painel_fundamentos.parquet"
FORMACAO_V12 = ROOT / "data/audits/formacao_v12_20261017/resultado/painel_formacao.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet"
OBS = ROOT / "data/exports/mestrado_didatico_v11_4_20261016/observacoes_auditadas.parquet"
ALERTAS_V12 = O.parent / "alertas_comparabilidade_v12.csv"


def m13():
    spec = importlib.util.spec_from_file_location("m13", EV / "E13_eventos_comparabilidade/montar_eventos.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    m = m13()
    t = pd.read_csv(TRIAGEM, parse_dates=["ref_anterior", "reference_date"])
    pend = t[t.situacao_e13b == "pendente"]
    assert (pend.painel.str.startswith("v10g")).sum() == 245
    s = pend[~pend.reverte_no_trimestre_seguinte & (pend.n_incluidas_v9_no_alcance > 0)].copy()
    assert len(s) == 56
    v9 = {(c, f) for c, x in zip(s.company_id, s.formacoes_incluidas_v9_no_alcance) for f in x.split("; ")}
    assert len(v9) == 181
    ids = sorted(set(s.company_id))
    a = (pl.scan_parquet(PAINEL_V12).filter(pl.col("company_id").is_in(ids)).select(["company_id", "reference_date", "assets"])
         .collect().to_pandas())
    a["reference_date"] = pd.to_datetime(a.reference_date)
    a = a.set_index(["company_id", "reference_date"])["assets"].astype(float)
    f = (pl.scan_parquet(FORMACAO_V12).filter(pl.col("company_id").is_in(ids)).select(["company_id", "formation_date", "reference_date"])
         .collect().to_pandas())
    o = (pl.scan_parquet(OBS).filter(pl.col("company_id").is_in(ids)).select(["company_id", "formation_date", "revenue_growth_months"])
         .collect().to_pandas())
    b = pl.scan_parquet(BASE).filter(pl.col("company_id").is_in(ids)).select(["company_id", "formation_date", "salto_ativo"]).collect().to_pandas()
    for d in (f, o, b):
        d["formation_date"] = pd.to_datetime(d.formation_date)
    f["reference_date"] = pd.to_datetime(f.reference_date)
    f = f.merge(o, on=["company_id", "formation_date"], how="left").merge(b.assign(na_base_v11_4=True), on=["company_id", "formation_date"], how="left")
    f["na_base_v11_4"] = f.na_base_v11_4.fillna(False).astype(bool)
    fk = set(zip(f.company_id, f.formation_date.dt.date.astype(str)))
    faltam_v9 = sorted(k for k in v9 if k not in fk)
    print("incluídas v9 ausentes da formação v12:", len(faltam_v9), faltam_v9[:5])
    al = pd.read_csv(ALERTAS_V12, dtype=str)
    al_k = set(zip(al.company_id, al.formation_date))
    linhas, out = [], []
    for i, r in enumerate(s.itertuples(), 1):
        sid = f"S{i:02d}"
        a0, a1 = a.get((r.company_id, r.ref_anterior), np.nan), a.get((r.company_id, r.reference_date), np.nan)
        alc = []
        for row in f[f.company_id == r.company_id].itertuples():
            cr, nv, _ = m.bandeiras(row.reference_date, m.meses_crescimento(pd.Series(row._asdict())), r.reference_date, {"trat": "aquisicao"}, None)
            if cr or nv:
                fd = row.formation_date.date().isoformat()
                alc.append(fd)
                linhas.append(dict(salto_id=sid, company_id=r.company_id, formation_date=fd, reference_date=row.reference_date.date().isoformat(),
                                   crescimento=cr, nivel=nv, na_base_v11_4=row.na_base_v11_4,
                                   salto_ativo_v11_4=(bool(row.salto_ativo) if row.na_base_v11_4 else None),
                                   incluida_v9=(r.company_id, fd) in v9, alerta_v12_existente=(r.company_id, fd) in al_k))
        lb = [x for x in linhas if x["salto_id"] == sid and x["na_base_v11_4"]]
        out.append(dict(salto_id=sid, company_id=r.company_id, empresa=r.empresa, ref_anterior=r.ref_anterior.date().isoformat(),
                        reference_date=r.reference_date.date().isoformat(), ativo_anterior_mi_v10g=r.ativo_anterior_mi, ativo_mi_v10g=r.ativo_mi,
                        ativo_anterior_mi_v12=round(a0 / 1e6, 1) if pd.notna(a0) else None, ativo_mi_v12=round(a1 / 1e6, 1) if pd.notna(a1) else None,
                        razao_v12=round(a1 / a0, 4) if a0 and pd.notna(a0) and pd.notna(a1) else None,
                        dln_v12=round(float(np.log(a1 / a0)), 4) if a0 and a0 > 0 and pd.notna(a1) and a1 > 0 else None, dln_v10g=r.dln,
                        n_incluidas_v9=r.n_incluidas_v9_no_alcance, linhas_alcance_formacao_v12=len(alc),
                        n_linhas_base_v11_4=len(lb), formacoes_base_v11_4="; ".join(x["formation_date"] for x in lb),
                        ipe_e13b=r.ipe if isinstance(r.ipe, str) else ""))
    pd.DataFrame(out).to_csv(O / "saltos_v12.csv", index=False, encoding="utf-8")
    L = pd.DataFrame(linhas)
    L.to_csv(O / "linhas_alcance_v12.csv", index=False, encoding="utf-8")
    lb = L[L.na_base_v11_4]
    print(len(out), "saltos;", len(L), "linhas no alcance;", lb[["company_id", "formation_date"]].drop_duplicates().shape[0], "linhas distintas da base v11.4;",
          L[L.incluida_v9][["company_id", "formation_date"]].drop_duplicates().shape[0], "incluídas v9;",
          lb[lb.alerta_v12_existente][["company_id", "formation_date"]].drop_duplicates().shape[0], "da base já com alerta v12")


if __name__ == "__main__":
    main()
