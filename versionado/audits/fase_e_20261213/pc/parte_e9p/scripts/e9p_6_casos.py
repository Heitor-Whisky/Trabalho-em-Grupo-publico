"""E9p, passo 6: os casos diretos, nos três estados (A, B, B′) e nas duas visões: 003174 (PL e ativo de 2010-12-31, que entram nas variáveis do ano
anterior da observação de 2011-12-31, e qualquer observação de 2010) e 022187 (ativo de 2011-06-30). Valor, status, motivos, escopo e documentos.
Uso: python e9p_6_casos.py <pasta e9p> <saida.csv>"""
import sys
from pathlib import Path
import polars as pl
c = pl.col
base = Path(sys.argv[1])
CASOS = [("BR_CVM_003174", ["2010-12-31", "2011-12-31"], ["assets", "equity", "equity_total", "assets_prior_year_at_current_cutoff", "equity_total_prior_year_at_current_cutoff",
                                                           "equity_controlling_prior_year_at_current_cutoff", "assets_average", "equity_total_average", "roe_total_ttm", "roa_ttm"]),
         ("BR_CVM_022187", ["2011-06-30", "2012-06-30"], ["assets", "equity", "equity_total", "assets_prior_year_at_current_cutoff", "equity_total_prior_year_at_current_cutoff", "assets_average"])]
def particao(e, v, cia):
    for lote in sorted((base / "estados").glob(f"{e}_{v}_l*")):
        proprias = lote / "regeneracao/integration_partitions"
        pasta = proprias if (lote / "regeneracao/analytical_long.parquet").exists() else base / "integracao" / lote.name / "integration_partitions"
        f = pasta / f"{cia}.parquet"
        if f.exists():
            return f
fr = []
for v in ("pit", "restated"):
    for e in ("A", "B", "Bp"):
        for cia, datas, vars_ in CASOS:
            d = pl.read_parquet(particao(e, v, cia)).filter(c("reference_date").is_in(datas) & c("variable").is_in(vars_))
            fr.append(d.select(pl.lit(v).alias("visao"), pl.lit(e).alias("estado"), "company_id", "reference_date", "variable", "value", "status",
                               c("reasons").list.join(","), "source_consolidated", "scope_reason", c("component_documents").list.join(";")))
t = pl.concat(fr).sort("company_id", "visao", "reference_date", "variable", "estado")
t.write_csv(sys.argv[2])
pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(70)
print(t.select("visao", "estado", "company_id", "reference_date", "variable", "value", "status", "source_consolidated", "component_documents"))
