import importlib.util
from pathlib import Path
import polars as pl
p = Path("data/audits/revisao_v11_1_20261004/universo_486_conciliacao/conciliar.py")
spec = importlib.util.spec_from_file_location("conc", p)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
L = m.main()
papel, nomes, janela, ref_cnpj = L["papel"], L["nomes"], L["janela"], L["ref_cnpj"]
razao = L["razao"]
pl.Config.set_tbl_rows(400); pl.Config.set_fmt_str_lengths(55); pl.Config.set_tbl_width_chars(260)
out = []
for r in papel.filter(pl.col("conferencia").is_in(["nome_confirma", "nao_confirmado"])).iter_rows(named=True):
    a, b = r["primeiro"], r["ultimo"]
    curtos = r["nomes_curtos"].split(" | ")
    sc_ref = r["score_nome"]
    best = []
    for cnpj, (ini, fim) in janela.items():
        if cnpj == r["cnpj_ref"]:
            continue
        if ini and ini > b:
            continue
        if fim and fim < a:
            continue
        s = max(m.nome_confere(c, sorted(nomes.get(cnpj, []))) for c in curtos)
        if s >= max(sc_ref, 0.5):
            best.append((s, cnpj, razao.get(cnpj)))
    best.sort(reverse=True)
    if best:
        out.append({"ticker": r["ticker"], "cvm_ref": r["cvm_ref"], "ref": razao.get(r["cnpj_ref"]), "curto": r["nomes_curtos"],
                    "sc_ref": sc_ref, "n_alt": len(best), "alt": "; ".join(f"{s:.2f} {c} {n}" for s, c, n in best[:3]),
                    "periodo": f"{a}..{b}"})
print(len(out))
print(pl.DataFrame(out))
