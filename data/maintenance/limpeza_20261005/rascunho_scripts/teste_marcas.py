import importlib.util, sys
from pathlib import Path
import polars as pl
ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("m", ROOT / "data/audits/revisao_v11_1_20261004/hipoteses/montar_marcas_hipoteses.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.FORMATION = ROOT / "data/audits/formacao_v11_20261004/resultado/painel_formacao.parquet"
m.O = Path(sys.argv[1])
m.main()
marks = pl.read_csv(m.O / "marcas_hipoteses_v11_1.csv").with_columns(pl.col("formation_date").str.to_date())
b = pl.read_parquet("data/exports/mestrado_didatico_v11_20261004/base_principal.parquet", columns=["company_id", "formation_date"]).with_columns(pl.col("formation_date").cast(pl.Date))
j = b.join(marks, on=["company_id", "formation_date"], how="left")
print({c: int(j[c].fill_null(False).sum()) for c in ["individual_presumido", "individual_documentado", "ttm_trimestres_aceitos"]})
