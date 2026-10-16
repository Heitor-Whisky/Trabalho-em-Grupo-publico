import importlib.util, sys
from pathlib import Path
import polars as pl
ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("a111", ROOT / "data/audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.FORMATION = ROOT / "data/audits/formacao_v11_20261004/resultado"
m.CORRECTIONS = ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet"
m.O = Path(sys.argv[1])
m.main()
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_width_chars(220)
print(pl.read_csv(m.O / "janelas_refeitas_v11_1.csv").filter(pl.col("rotulo_v9_herdado") != pl.col("rotulo_refeito")))
print(pl.read_csv(m.O / "rotulos_por_decisao_v11_1.csv"))
