"""Para os 20 falsos positivos: exercício reapresentado por companhia e ano, e efeito de usá-lo só como operando da ponte (annual_input). Não muda dado; a correção do TTM não é tocada."""
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parents[1]
d = pd.read_csv(HERE / "decisoes.csv")
x = pd.read_parquet(HERE / "ponte_operandos.parquet")
a = pd.read_parquet(HERE / "ponte_linhas.parquet")
fp = d[d.decisao == "dispensar_marca"].assign(ano=lambda v: pd.to_datetime(v.reference_date).dt.year - 1)
t = fp.groupby(["company_id", "ticker", "ano"]).agg(exercicio_painel=("exercicio_anterior", "first"), exercicio_reapresentado=("exercicio_reapresentado", "first"), linhas=("ticker", "size")).reset_index()
t.to_csv(HERE / "exercicios_reapresentados.csv", index=False, encoding="utf-8")
a["ano"] = a._ref.dt.year - 1
b = a.merge(t[["company_id", "ano", "exercicio_reapresentado"]], on=["company_id", "ano"], how="left")
b["fy"] = b.exercicio_reapresentado.fillna(b.cfo_exercicio_anterior)
b["dif2"] = (b.cfo_ttm - (b.cfo_ytd_same_doc + b.fy - b.cfo_ytd_same_doc_prior_year)) / b.assets_average
old = set(zip(a[a.dif_media.abs() > .05].company_id, a[a.dif_media.abs() > .05].formation_date))
new = b[b.dif2.abs() > .05]
ns = set(zip(new.company_id, new.formation_date))
print("linhas >5pp antes", len(old), "depois", len(ns), "saem", len(old - ns), "entram", len(ns - old))
print(new[[k not in old for k in zip(new.company_id, new.formation_date)]][["ticker", "reference_date", "dif_media", "dif2"]].assign(reference_date=lambda v: v.reference_date.astype(str).str[:10]).round(3).to_string(index=False))
print(len(t), t.head(30).assign(exercicio_painel=lambda v: v.exercicio_painel / 1e6, exercicio_reapresentado=lambda v: v.exercicio_reapresentado / 1e6).round(1)[["ticker", "ano", "exercicio_painel", "exercicio_reapresentado", "linhas"]].to_string(index=False))
