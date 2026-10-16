# Confere correcoes.csv do E17c com apply_return_corrections(strict=True) sobre a formacao v11 sem correcoes (so leitura).
import json, sys
from pathlib import Path
import polars as pl
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections

EV = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E17c_subscricoes_auditoria"
R0 = ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet"
V11 = ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet"
KEY = ["company_id", "formation_date"]

ret = pl.read_parquet(R0)
ret = ret.with_columns(pl.col("formation_date").cast(pl.Date)) if ret["formation_date"].dtype != pl.Date else ret
c = load_return_corrections(EV / "correcoes.csv")
print("linhas", c.height, c.group_by("correction_type").len().sort("correction_type").rows())
print(c.schema)
out = apply_return_corrections(ret, c, strict=True)
k = c.select(KEY)
hit = out.join(k, on=KEY, how="inner").select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "return_original", "return_status",
                                                     "return_correction_type", "entry_traded", "exit_traded", "technical_available", "entry_price_source"])
print(hit.to_pandas().to_string())
# demais janelas inalteradas
a = out.join(k, on=KEY, how="anti").select(KEY + ["return_yahoo_adj", "return_status"])
b = ret.join(k, on=KEY, how="anti").select(KEY + ["return_yahoo_adj", "return_status"])
j = a.join(b, on=KEY, suffix="_0")
diff = j.filter(~((pl.col("return_yahoo_adj") == pl.col("return_yahoo_adj_0")) | (pl.col("return_yahoo_adj").is_null() & pl.col("return_yahoo_adj_0").is_null()))
                | (pl.col("return_status") != pl.col("return_status_0")))
print("demais", a.height, b.height, "alteradas", diff.height)
# retorno documental = proposto
doc = c.filter(pl.col("correction_type") == "documental").select(KEY + [pl.col("return").cast(pl.Float64).alias("_p"), "entry_adjusted", "exit_adjusted"])
chk = out.join(doc, on=KEY).select(KEY + ["return_yahoo_adj", "_p", (pl.col("return_yahoo_adj") - pl.col("_p")).abs().alias("dif"),
                                          (pl.col("exit_adjusted") / pl.col("entry_adjusted") - 1 - pl.col("_p")).abs().alias("dif_razao")])
print(chk)
# junto com as 307 da v11
v11 = pl.read_parquet(V11)
print("v11", v11.height, v11.schema)
cc = c.select(list(v11.columns)).with_columns([pl.col(n).cast(t, strict=False) for n, t in v11.schema.items()])
both = pl.concat([v11, cc])
print("dup", both.select(KEY).is_duplicated().sum())
out2 = apply_return_corrections(ret, both, strict=True)
print("aplicadas juntas", out2.filter(pl.col("return_correction_type").is_not_null()).height)
# return_original == Yahoo
orig = out.join(k, on=KEY).join(ret.select(KEY + [pl.col("return_yahoo_adj").alias("_y0")]), on=KEY).select(KEY + ["return_original", "_y0"])
print("return_original==Yahoo", bool(((orig["return_original"] - orig["_y0"]).abs() <= 1e-15).all()))
