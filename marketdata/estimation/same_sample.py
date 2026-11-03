"""Nested sets on the SAME observations (v16, phase 3): main of comparar_mesma_amostra_v12.py (and, through it, the functions of
comparar_mesma_amostra.py of v11). Common sample: the complete_<largest set> rows with the target and every regressor present; each pair
(smaller, larger) has the same training, test and historical mean; the minimum applies to the test only (so_teste) or also to the
training (treino_e_teste). Table columns *_menor and *_maior: the first and the second set of the pair. The largest set is
grid.market_set (default mercado; v17).
"""
import pandas as pd

from marketdata.estimation.core import all_regressors, complete_column, sample_rows
from marketdata.estimation.models import KNOWN_DATE, comparison, paired_oos

BY_YEAR = ("modelo", "n", "eqm_media", "eqm_basico", "eqm_ampliado", "r2_fora_basico", "r2_fora_ampliado", "delta_r2", "delta_eqm")


def rename(c):
    return c.replace("basico", "menor").replace("ampliado", "maior")


def execute(b, cfg, sets, test_start, grid=None):
    """``cfg``: samples, dependent, pairs, minimums, modes and, optional, cw_date_mean (v17) and cw_so_aninhados (Clark-West between the sets only for a nested pair, NA otherwise). ``grid``: the configuration of the grid, for
    market_set, complete_columns, model_sets and known_date_column. Returns (table, by_year, predictions, summary)."""
    grid = grid or {}
    market, columns, model_sets = grid.get("market_set", "mercado"), grid.get("complete_columns"), grid.get("model_sets") or {}
    known, cw_date_mean = grid.get("known_date_column", KNOWN_DATE), cfg.get("cw_date_mean", False)
    only_nested = cfg.get("cw_so_aninhados", False)  # off reproduces v17, whose ampliado_x_mercado pair is not nested (mercado has no ln_assets): see PENDENCIAS_PROXIMA_VERSAO.md
    common = complete_column(market, columns)
    largest = cfg["pairs"][-1][1]
    if largest != market:
        raise ValueError(f"mesma amostra: o último par termina no conjunto {market} (a amostra comum é a {common})")
    smaller = [complete_column(s, columns) for pair in cfg["pairs"] for s in pair if s != market]
    nested = b[common].astype(bool) & ~pd.concat([b[c].astype(bool) for c in smaller], axis=1).all(axis=1)
    if nested.any():
        raise SystemExit(f"linha completa em {common} e incompleta em algum dos conjuntos menores: {sorted(set(smaller))}")
    test_start = pd.Timestamp(test_start)
    comp, by_year, preds, checks = [], [], [], []
    modes = cfg["modes"]
    for amostra, flag in cfg["samples"].items():
        sample = sample_rows(b, flag)
        for yname, y in cfg["dependent"].items():
            if y not in sample:
                continue
            d = sample[sample[common].astype(bool)].dropna(subset=[y] + all_regressors(sets[market], model_sets.get(market))).copy()
            for small, large in cfg["pairs"]:
                for minimum in cfg["minimums"]:
                    for mode in modes if minimum else modes[:1]:
                        p, chk = paired_oos(d, y, minimum, mode, sets[small], sets[large], test_start, known, model_sets.get(small), model_sets.get(large))
                        if p.empty:
                            continue
                        label = dict(amostra=amostra, dependente=yname, par=f"{small}_x_{large}", minimo_treino=minimum, aplicacao_minimo=mode)
                        rows = comparison(p, label, cw_date_mean)
                        if only_nested:  # Clark-West between the two sets corrects the larger model's noise only when the smaller one is inside it; against the mean it stays valid
                            nested_pair = set(all_regressors(sets[small], model_sets.get(small))) <= set(all_regressors(sets[large], model_sets.get(large)))
                            for row in rows:
                                row["aninhado"] = nested_pair
                                if not nested_pair:
                                    row["cw_estat"] = row["cw_p"] = float("nan")
                        comp += rows
                        for year, g in p.groupby(p["formation_date"].dt.year):
                            by_year += [{k: v for k, v in r.items() if k in (*BY_YEAR, *label)} | {"ano": year} for r in comparison(g, label, cw_date_mean)]
                        preds.append(p.assign(**label))
                        checks.append(dict(**label, **chk))
    table = pd.DataFrame(comp).rename(columns=lambda c: rename(c) if c not in ("par",) else c)
    summary = {"inicio_teste": str(test_start.date()), "pares": [f"{a}_x_{b_}" for a, b_ in cfg["pairs"]],
               "nota": "colunas *_menor e *_maior: o primeiro e o segundo conjunto do par", "conferencias": checks,
               "linhas_amostra_comum": int(b[common].astype(bool).sum()), "mesma_amostra": table.round(5).to_dict("records")}
    return table, pd.DataFrame(by_year).rename(columns=rename), pd.concat(preds), summary
