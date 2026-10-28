"""Nested sets on the SAME observations (v16, phase 3): main of comparar_mesma_amostra_v12.py (and, through it, the functions of
comparar_mesma_amostra.py of v11). Common sample: the complete_<largest set> rows with the target and every regressor present; each pair
(smaller, larger) has the same training, test and historical mean; the minimum applies to the test only (so_teste) or also to the
training (treino_e_teste). Table columns *_menor and *_maior: the first and the second set of the pair.
"""
import pandas as pd

from marketdata.estimation.models import comparison, paired_oos

BY_YEAR = ("modelo", "n", "eqm_media", "eqm_basico", "eqm_ampliado", "r2_fora_basico", "r2_fora_ampliado", "delta_r2", "delta_eqm")


def rename(c):
    return c.replace("basico", "menor").replace("ampliado", "maior")


def execute(b, cfg, sets, test_start):
    """``cfg``: samples, dependent, pairs, minimums and modes. Returns (table, by_year, predictions, summary)."""
    largest = cfg["pairs"][-1][1]
    if largest != "mercado":
        raise ValueError("mesma amostra: o último par termina no conjunto mercado (a amostra comum é a complete_mercado)")
    nested = b["complete_mercado"].astype(bool) & ~(b["complete_ampliado"].astype(bool) & b["complete_basico"].astype(bool))
    if nested.any():
        raise SystemExit("linha completa no mercado e incompleta no ampliado ou no básico")
    test_start = pd.Timestamp(test_start)
    comp, by_year, preds, checks = [], [], [], []
    modes = cfg["modes"]
    for amostra, flag in cfg["samples"].items():
        sample = b if flag is None or flag not in b else b[~b[flag].fillna(False).astype(bool)]
        for yname, y in cfg["dependent"].items():
            if y not in sample:
                continue
            d = sample[sample["complete_mercado"].astype(bool)].dropna(subset=[y] + sets["mercado"]).copy()
            for small, large in cfg["pairs"]:
                for minimum in cfg["minimums"]:
                    for mode in modes if minimum else modes[:1]:
                        p, chk = paired_oos(d, y, minimum, mode, sets[small], sets[large], test_start)
                        if p.empty:
                            continue
                        label = dict(amostra=amostra, dependente=yname, par=f"{small}_x_{large}", minimo_treino=minimum, aplicacao_minimo=mode)
                        comp += comparison(p, label)
                        for year, g in p.groupby(p["formation_date"].dt.year):
                            by_year += [{k: v for k, v in r.items() if k in (*BY_YEAR, *label)} | {"ano": year} for r in comparison(g, label)]
                        preds.append(p.assign(**label))
                        checks.append(dict(**label, **chk))
    table = pd.DataFrame(comp).rename(columns=lambda c: rename(c) if c not in ("par",) else c)
    summary = {"inicio_teste": str(test_start.date()), "pares": [f"{a}_x_{b_}" for a, b_ in cfg["pairs"]],
               "nota": "colunas *_menor e *_maior: o primeiro e o segundo conjunto do par", "conferencias": checks,
               "linhas_amostra_comum": int(b["complete_mercado"].astype(bool).sum()), "mesma_amostra": table.round(5).to_dict("records")}
    return table, pd.DataFrame(by_year).rename(columns=rename), pd.concat(preds), summary
