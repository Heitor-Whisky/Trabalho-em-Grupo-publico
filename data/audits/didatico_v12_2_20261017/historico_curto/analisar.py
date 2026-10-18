"""Históricos curtos na base v12.2 (item 3 da revisão da auditoria independente da v12.1): distribuição, regra e comparação.

Executar da raiz (MKL_THREADING_LAYER=sequential): python data/audits/didatico_v12_2_20261017/historico_curto/analisar.py
Só lê a base v12.2. Regra vigente: a companhia entra numa data depois de 4 formações anteriores elegíveis (maturação, conhecida na
formação); não há mínimo de observações finais, que dependeria do futuro (fim da negociação ou da janela de pesquisa). Esta análise mostra:
1. a distribuição: companhias e linhas por número de observações finais na principal (company_rows_main, ex post) e por formações anteriores
   elegíveis na data (prior_eligible_formations, ex ante);
2. dentro da amostra (estimar.py: MQO com efeito de data, efeitos fixos de companhia e data, Fama-MacBeth; dependente retorno; conjuntos básico e
   ampliado): principal; ex post com 8 e com 20 observações por companhia (sensibilidade descritiva: seleciona pela sobrevivência); ex ante com 8
   e com 16 formações anteriores elegíveis (critério que poderia ser aplicado na data);
3. fora da amostra (out_of_sample de estimar.py, janela expansiva desde 2020-03-31): principal e ex ante com 8 e 16 (o filtro usa só a
   contagem conhecida na formação, no treino e no teste). O mínimo contado no treino conhecido até t (0, 16 e 20) já está em fora_da_amostra.csv
   da estimação.
Saídas nesta pasta: distribuicao.csv, dentro_da_amostra.csv, fora_da_amostra.csv e resultado.json.
"""
import importlib.util
import json
from pathlib import Path

import pandas as pd

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("estimar_v12", ROOT / "data/audits/estimacao_v12_20261017/estimar_v12.py")
V12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V12)
E = V12.E
BASE = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
SAMPLES = {"principal": None, "ex_post_8_obs": ("company_rows_main", 8), "ex_post_20_obs": ("company_rows_main", 20),
           "ex_ante_8_formacoes": ("prior_eligible_formations", 8), "ex_ante_16_formacoes": ("prior_eligible_formations", 16)}
PREDICTIVE = ["principal", "ex_ante_8_formacoes", "ex_ante_16_formacoes"]


def main():
    b = pd.read_parquet(BASE)
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    b["return_known_date"] = pd.to_datetime(b["return_known_date"])
    per = b.groupby("company_id").size()
    buckets = pd.cut(per, [0, 7, 19, 10**6], labels=["menos_de_8", "8_a_19", "20_ou_mais"])
    dist = pd.DataFrame({"companhias": buckets.value_counts().sort_index(), "linhas": per.groupby(buckets, observed=False).sum()}).reset_index(names="observacoes_finais")
    ante = pd.cut(b["prior_eligible_formations"].astype(float), [-1, 7, 15, 10**6], labels=["menos_de_8", "8_a_15", "16_ou_mais"])
    dist_ante = b.groupby(ante, observed=False).agg(linhas=("company_id", "size"), companhias=("company_id", "nunique")).reset_index(names="formacoes_anteriores_na_data")
    pd.concat([dist.assign(medida="ex_post"), dist_ante.assign(medida="ex_ante")]).to_csv(O / "distribuicao.csv", index=False)
    y = E.DEPENDENT["retorno"]
    inside, outside = [], []
    for name, rule in SAMPLES.items():
        s = b if rule is None else b[b[rule[0]].astype(float) >= rule[1]]
        for sname in ["basico", "ampliado"]:
            xs = E.SETS[sname]
            d = s[s[f"complete_{sname}"].astype(bool)].dropna(subset=[y] + xs).copy()
            inside += [dict(r, amostra=name, conjunto=sname) for r in E.in_sample(d, y, xs)]
            if name in PREDICTIVE:
                p = E.out_of_sample(d, y, xs, 0)
                outside += E.scores(p, dict(amostra=name, conjunto=sname, dependente="retorno"))
    ins, oos = pd.DataFrame(inside), pd.DataFrame(outside)
    ins.to_csv(O / "dentro_da_amostra.csv", index=False)
    oos.to_csv(O / "fora_da_amostra.csv", index=False)
    roa = ins[ins.variavel == "roa_pct_winsor"].pivot_table(index=["conjunto", "modelo"], columns="amostra", values="t").round(2)
    nrows = ins[ins.variavel == "roa_pct_winsor"].groupby(["amostra", "conjunto"]).n.first().unstack()
    result = {"companhias": int(per.size), "linhas": int(len(b)), "companhias_menos_de_20_obs": int((per < 20).sum()), "companhias_menos_de_8_obs": int((per < 8).sum()),
              "linhas_de_companhias_com_menos_de_20_obs": int(per[per < 20].sum()), "distribuicao": json.loads(dist.to_json(orient="records")),
              "distribuicao_ex_ante": json.loads(dist_ante.to_json(orient="records")),
              "t_do_roa": {f"{a}|{m}": v for (a, m), v in roa.to_dict(orient="index").items()},
              "linhas_por_amostra": json.loads(nrows.to_json()),
              "fora_da_amostra_r2": {f"{r.amostra}|{r.conjunto}|{r.modelo}": round(r.r2_fora, 5) for r in oos.itertuples()},
              "inputs": {str(BASE.relative_to(ROOT)): compute_file_sha256(BASE)}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(dist, dist_ante, roa, nrows, oos[["amostra", "conjunto", "modelo", "r2_fora", "n"]], sep="\n\n")


if __name__ == "__main__":
    main()
