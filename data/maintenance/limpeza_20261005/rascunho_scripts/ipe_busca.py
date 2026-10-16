"""Procura no indice IPE (copias da E08) fatos relevantes/comunicados societarios no trimestre de cada salto nao coberto."""
import zipfile
import re
import pandas as pd
import numpy as np

S = "C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/"
E08 = "data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes/ipe_cia_aberta_{}.zip"
r = pd.read_csv(S + "triagem_alcance.csv", parse_dates=["ref_anterior", "reference_date"])
r = r[(r.linhas_incluidas_no_alcance > 0)].copy()
# artefato de dois lados: o salto e a reversao do trimestre anterior
r = r.sort_values(["company_id", "reference_date"])
anos = sorted({d.year for d in r.reference_date} | {d.year for d in r.ref_anterior})
ipe = []
for a in anos:
    try:
        z = zipfile.ZipFile(E08.format(a))
    except FileNotFoundError:
        continue
    d = pd.read_csv(z.open(z.namelist()[0]), sep=";", encoding="latin1", dtype=str)
    d["cid"] = "BR_CVM_" + d.Codigo_CVM.str.zfill(6)
    d = d[d.cid.isin(set(r.company_id))]
    ipe.append(d)
ipe = pd.concat(ipe, ignore_index=True)
ipe["Data_Entrega"] = pd.to_datetime(ipe.Data_Entrega, errors="coerce")
kw = re.compile(r"(aquisi|incorpora|combina|cis[aã]o|fus[aã]o|conclus|conclu[ií]|consuma|fechamento|closing|aliena|venda|controle|reorganiza)", re.I)
cat = ipe.Categoria.fillna("").str.contains("Fato Relevante|Comunicado", regex=True)
linhas = []
for _, j in r.iterrows():
    ini = j.ref_anterior - pd.Timedelta(days=60)
    fim = j.reference_date + pd.Timedelta(days=10)
    x = ipe[(ipe.cid == j.company_id) & cat & (ipe.Data_Entrega > ini) & (ipe.Data_Entrega <= fim)]
    x = x[(x.Assunto.fillna("") + " " + x.Tipo.fillna("") + " " + x.Especie.fillna("")).str.contains(kw)]
    hits = "; ".join(f"{e.Data_Entrega.date()} {str(e.Categoria)[:14]}: {str(e.Assunto)[:110]}" for e in x.sort_values("Data_Entrega").itertuples())
    linhas.append(dict(company_id=j.company_id, name=j["name"], tri=f"{j.ref_anterior.date()}->{j.reference_date.date()}", dln=j.dln,
                       n_inc=j.linhas_incluidas_no_alcance, hits=hits))
o = pd.DataFrame(linhas)
o.to_csv(S + "ipe_busca.csv", index=False)
for e in o.itertuples():
    print(f"## {e.company_id} {str(e.name)[:40]} {e.tri} dln={e.dln} inc={e.n_inc}")
    if e.hits:
        for h in e.hits.split("; ")[:8]:
            print("     ", h)
