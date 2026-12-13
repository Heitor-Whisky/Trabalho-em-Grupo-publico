"""Ponte do FCO TTM (D2): regra ttm_bridge sobre a base v16.2 (nao muda dado). Escreve ponte_linhas.parquet."""
import sys
from pathlib import Path
import pandas as pd, polars as pl, numpy as np
ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT))
from marketdata.services import estimation_preparation as ep
HERE = Path(__file__).resolve().parents[1]
cols = ["company_id","formation_date","reference_date","document_type","name","ticker","observation_document","assets","assets_average","cfo_ttm","cfo_assets_pct","cfo_assets_pct_winsor","complete_basico","complete_ampliado","complete_mercado","revenue_ttm" ]
b = pd.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=cols)
pc = ["company_id","reference_date","document_type","cfo_ytd_same_doc","cfo_ytd_same_doc_prior_year","cfo_ttm__route_class","revenue_ytd_same_doc","revenue_ytd_same_doc_prior_year"]
p = pd.read_parquet(ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet", columns=pc)
b["_ref"] = pd.to_datetime(b.reference_date); p["_ref"] = pd.to_datetime(p.reference_date)
d = b.merge(p.drop(columns=["reference_date","document_type"]), on=["company_id","_ref"], how="left", validate="many_to_one")
d["cfo_exercicio_anterior"] = ep.prior_fiscal_year(d, p, "cfo_ytd_same_doc")
d["rev_exercicio_anterior"] = ep.prior_fiscal_year(d, p, "revenue_ytd_same_doc")
rule = dict(target="cfo_ttm", current="cfo_ytd_same_doc", comparative="cfo_ytd_same_doc_prior_year", annual="cfo_exercicio_anterior", assets="assets_average")
d["dif_media"] = ep.ttm_bridge_difference(d, rule)
d["dif_assets"] = ep.ttm_bridge_difference(d, dict(rule, assets="assets"))
d["ponte"] = d.cfo_ytd_same_doc + d.cfo_exercicio_anterior - d.cfo_ytd_same_doc_prior_year
for k in ["dif_media","dif_assets"]:
    for t in [.03,.05,.08,.10]:
        x = d[d[k].abs()>t]
        print(k,t,len(x),x.company_id.nunique(),int(x.complete_ampliado.sum()),int(x.complete_mercado.sum()))
print("linhas com ponte", d.dif_media.notna().sum(), "de", len(d))
d.to_parquet(HERE/"ponte_linhas.parquet")
pd.set_option('display.width',230,'display.max_columns',30,'display.max_rows',100,'display.max_colwidth',28)
x = d[d.dif_media.abs()>.05].sort_values(['company_id','formation_date'])
x=x.assign(fd=x.formation_date.astype(str).str[:10],ref=x.reference_date.astype(str).str[:10],ttm=x.cfo_ttm/1e6,pon=x.ponte/1e6,ytd=x.cfo_ytd_same_doc/1e6,ytdc=x.cfo_ytd_same_doc_prior_year/1e6,fy=x.cfo_exercicio_anterior/1e6,ativo=x.assets_average/1e6,dif=x.dif_media*100)
print(x[['name','ticker','fd','ref','ttm','pon','ytd','ytdc','fy','ativo','dif','cfo_assets_pct','complete_ampliado','complete_mercado']].to_string(float_format=lambda v:f"{v:,.1f}"))
