import importlib.util, sys
from pathlib import Path
import polars as pl
ROOT = Path.cwd(); S = Path(sys.argv[1])
v11 = pl.read_parquet(ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet")
parts = [v11]
for t in ["E17b_quebras_proventos", "E17c_subscricoes_auditoria", "E19_sucessoes_codigos"]:
    c = pl.read_csv(ROOT / f"data/audits/revisao_v11_1_20261004/evidencias/{t}/correcoes.csv", infer_schema_length=0)
    parts.append(c.with_columns(*[pl.col(k).str.to_date() if k in ("formation_date", "entry", "exit") else pl.col(k).cast(pl.Float64).cast(t2) if t2 == pl.Int64
                                  else pl.col(k).cast(t2) for k, t2 in v11.schema.items()]).select(v11.columns))
pl.concat(parts).write_parquet(S / "correcoes_prov.parquet")
spec = importlib.util.spec_from_file_location("a111", ROOT / "data/audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.FORMATION = S / "formacao_teste/resultado"; m.CORRECTIONS = S / "correcoes_prov.parquet"; m.O = S / "alertas_prov"; m.O.mkdir(exist_ok=True)
m.main()
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_width_chars(220)
print(pl.read_csv(m.O / "janelas_para_revisao_v11_1.csv"))
