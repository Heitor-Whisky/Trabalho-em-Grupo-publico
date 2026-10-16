import importlib.util
from pathlib import Path
import polars as pl
p = Path("data/audits/revisao_v11_1_20261004/universo_486_conciliacao/conciliar.py")
spec = importlib.util.spec_from_file_location("conc", p)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
L = m.main()
papel, nomes, janela, razao, atrib = L["papel"], L["nomes"], L["janela"], L["razao"], L["atrib"]
pl.Config.set_tbl_rows(400); pl.Config.set_fmt_str_lengths(55); pl.Config.set_tbl_width_chars(260)
# pré-2018 dos papéis confirmados pelo FCA: nomes curtos e período antes de 2018
pre = (atrib.filter((pl.col("date") < "2018-01-01") & pl.col("cvm_ref").is_not_null())
       .group_by("ticker", "cvm_ref").agg(pl.col("date").min().alias("a"), pl.col("date").max().alias("b"),
                                          pl.col("short_name").unique().sort().str.join(" | ").alias("curtos")))
fc = papel.filter(pl.col("conferencia") == "fca_confirma").select("ticker", "cvm_ref", "cnpj_ref")
pre = pre.join(fc, on=["ticker", "cvm_ref"], how="inner")
print("papeis fca_confirma com pregões antes de 2018:", pre.height)
out = []
for r in pre.iter_rows(named=True):
    curtos = r["curtos"].split(" | ")
    sc_ref = max(m.nome_confere(c, sorted(nomes.get(r["cnpj_ref"], []))) for c in curtos)
    best = []
    for cnpj, (ini, fim) in janela.items():
        if cnpj == r["cnpj_ref"] or (ini and ini > r["b"]) or (fim and fim < r["a"]):
            continue
        s = max(m.nome_confere(c, sorted(nomes.get(cnpj, []))) for c in curtos)
        if s > sc_ref or (s == sc_ref and s >= 0.5 and fim and r["a"] <= fim <= "2018-01-01"):
            best.append((s, cnpj, razao.get(cnpj), fim))
    best.sort(reverse=True)
    if best:
        out.append({"ticker": r["ticker"], "ref": razao.get(r["cnpj_ref"]), "curto": r["curtos"], "sc_ref": round(sc_ref, 2),
                    "n_alt": len(best), "alt": "; ".join(f"{s:.2f} {c} {n} fim={f}" for s, c, n, f in best[:3]), "periodo": f"{r['a']}..{r['b']}"})
print(len(out))
pl.DataFrame(out).write_csv("alt2.csv")
# reuso: papéis com mais de um nome curto
mn = atrib.group_by("ticker").agg(pl.col("short_name").unique().sort().str.join(" | ").alias("curtos"), pl.col("short_name").n_unique().alias("n"), pl.col("cvm_ref").unique().str.join(",").alias("cvms"))
print(mn.filter(pl.col("n") > 1).sort("ticker"))
