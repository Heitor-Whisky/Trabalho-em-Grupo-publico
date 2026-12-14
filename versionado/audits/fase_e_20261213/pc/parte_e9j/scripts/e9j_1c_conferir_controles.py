"""E9j, passo 1c: o que mudou nos controles fora das 2.184 linhas marcadas pelas regras novas.
Uso: python e9j_1c_conferir_controles.py <controles rodada5> <controles novos> <regras_curadas.json do 70cc903> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
old, new = (pl.scan_parquet(sys.argv[i]) for i in (1, 2))
alc = [r["match"]["canonical_id"] for r in json.load(open(sys.argv[3], encoding="utf8"))["rules"] if r["rule_id"].startswith("MECHANICAL_ZERO_CONTRADICTED_")]
saida = Path(sys.argv[4])
so_old = old.join(new, on="canonical_id", how="anti").collect()
so_new = new.join(old, on="canonical_id", how="anti").collect()
both = old.join(new, on="canonical_id", suffix="_n").filter((c("treatment_timeline") != c("treatment_timeline_n")) | (c("raw_analytic_value") != c("raw_analytic_value_n")) | (c("raw_quality_status") != c("raw_quality_status_n"))).collect()
fora_new = so_new.filter(~c("canonical_id").is_in(alc))
fora_both = both.filter(~c("canonical_id").is_in(alc))
# uma linha nova sem marca é neutra quando a linha do tempo só repete o valor e o estado brutos, sem regra, restrição nem aviso
from decimal import Decimal
def classe(r):
    passos = json.loads(r["treatment_timeline"])
    marcas = sum(len(x.get(k) or []) for x in passos for k in ("control_restrictions", "control_warnings", "applied_rule_ids"))
    muda = any((x.get("analytic_value") is None) != (r["raw_analytic_value"] is None) or (x.get("analytic_value") is not None and Decimal(x["analytic_value"]) != r["raw_analytic_value"])
               or x.get("quality_status") != r["raw_quality_status"] for x in passos)
    return marcas > 0 or muda
tl = fora_new.with_columns(pl.Series("marcada", [classe(r) for r in fora_new.iter_rows(named=True)], dtype=pl.Boolean))
res = {"so_na_rodada5": so_old.height, "so_nos_novos": so_new.height, "mudam_nas_duas": both.height,
       "so_nos_novos_fora_do_alcance": fora_new.height, "mudam_nas_duas_fora_do_alcance": fora_both.height,
       "fora_do_alcance_novas_com_marca_ou_valor": tl.filter(c("marcada")).height,
       "fora_do_alcance_novas_neutras": tl.filter(~c("marcada")).height,
       "companhias_fora_do_alcance": sorted(fora_new["company_id"].unique().to_list())}
tl.filter(c("marcada")).write_csv(saida / "controles_fora_do_alcance_com_marca.csv")
fora_both.write_csv(saida / "controles_mudam_fora_do_alcance.csv")
(saida / "controles_fora_do_alcance.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1))
print(tl.filter(c("marcada")).select("company_id", "treatment_timeline").head(5).to_dicts())
