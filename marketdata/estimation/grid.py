"""Estimation grid (v16, phase 3): main of estimar_v12_3.py, the grid that every delivery from v12.3 to v15.5 ran, with the samples,
sets, dependents, minimums and variant inputs taken from the configuration instead of module constants patched script after script.

Grid (columns amostra, winsorizacao, variante, dependente, conjunto and, out of sample, minimo_treino):
1. main: the base's 1%/99% winsorization, variant "base", every sample of ``samples`` (name -> flag column whose true rows leave the
   sample; null for the full sample);
2. w25: the base's _winsor_w25 copies in place of the _winsor columns, full sample;
3. variants of the full sample (each optional in the configuration):
   - mesmas_linhas_mercado: basico and ampliado on the rows of the set of same_rows_set; without it, of variants_set, or else of market_set. v17 has variants_set = mercado_anterior, so its
     mesmas_linhas_mercado ran on the 9,520 rows of the earlier specification, not on the 9,518 of mercado;
   - bm_com_pl_negativo: mercado with B/M = equity / market value also when equity <= 0, winsorized 1%/99% by date on the base rows;
   - convencao_ff3: mercado with ln_me and B/M of the capitalizacao_direitos_economicos rows taken from an earlier base (v12.2, the FF3
     convention), not winsorized again;
   - limiares (name -> formation panel): mercado with momentum and CAPM beta of each formation, winsorized 1%/99% by date on the base
     rows (a missing file is skipped, as in v12.3);
   - ln_bm (v17; samples): mercado with ln(B/M) in place of B/M, same rows, winsorized 1%/99% by date, in each listed sample;
   - limites_no_conjunto (v17; sets, samples): each listed set with the bounds of its _winsor columns (regressors and target) redone by date
     inside its complete_* rows, in each listed sample;
   - retorno_alternativo (v17; name -> rows [{company_id, formation_date, return_pct}], samples): every set with the listed rows on a documented
     alternative return (extra_row_scenarios.replaced_rows of the preparation), in each listed sample. A row clipped by the base's bounds stays
     inside the same bound, so nothing else moves;
   - macrossetor_data (v17; column, sets, samples): pooled OLS and Fama-MacBeth inside macro-sector × date, each column demeaned in those groups, without the
     out-of-sample block; groups with one row leave;
   - efeitos_fixos_sem_tamanho (v17; size, sets, samples): only the fixed-effects model of each listed set without the size regressors, on the same rows.

Optional keys of v17, all absent by default (the output is then that of v16.2):
- limits_population = "formation_eligible": bm_com_pl_negativo, limiares and ln_bm take their bounds from the formation-eligible rows of the
  base's observacoes_auditadas.parquet, the rule of the preparation, in place of the base rows;
- market_set: the set of the market variants and of the common sample of mesma_amostra (default mercado);
- same_rows_set: the set whose rows mesmas_linhas_mercado uses (absent: the v17 rule above);
- variants_set, variants_bm: the set and the B/M column of bm_com_pl_negativo, convencao_ff3 and limiares, when they are not market_set and bm_winsor. These variants read B/M in
  levels, with the equity of equity_column: under a market set in ln(B/M) they run on the earlier specification (v17);
- complete_columns (set -> column): the rows of a set, when not complete_<set>;
- model_sets (set -> in-sample model -> regressors): a model of the set with its own regressors, on the same rows (mqo_efeito_data,
  efeitos_fixos_companhia_data, fama_macbeth; the out-of-sample model of the same family follows);
- known_date_column: the date column of the training rule, in place of return_known_date;
- equity_column: the equity of bm_com_pl_negativo and convencao_ff3 (default equity_total; v17: equity_controlling, the B/M of the base);
- cross_section_r2: adds r2_transversal, its t and its p to the out-of-sample tables.
A dependent may be a column without winsorization ("bruto": "return_future_pct"): the w25 block keeps it and swaps only the regressors.
"""
import numpy as np
import pandas as pd

from marketdata.estimation.core import all_regressors, complete_column, sample_rows, winsor_by_date, winsor_on_population
from marketdata.estimation.models import FE, FM, KNOWN_DATE, OLS, in_sample, out_of_sample, scores

KEY = ["company_id", "formation_date"]


def w25(columns):
    return [c + "_w25" if c.endswith("_winsor") else c for c in columns]


def replacing(mapping):
    """The change of a variant to a list of regressors, to apply it also to the lists of grid.model_sets."""
    return lambda columns: [mapping.get(c, c) for c in columns]


def market_complete(b, bm_col, mom_col="mom_pct_winsor", beta_col="beta_capm_winsor"):
    """complete_mercado rebuilt for a variant: complete_ampliado and ln_me, B/M, momentum and beta finite (with the base's columns it
    reproduces complete_mercado exactly, reported in resumo.json)."""
    ok = b["complete_ampliado"].astype(bool) & np.isfinite(b["ln_me"])
    return ok & np.isfinite(b[bm_col]) & np.isfinite(b[mom_col]) & np.isfinite(b[beta_col])


class Grid:
    def __init__(self, cfg, population=None):
        """``population``: the formation-eligible rows, required by limits_population (run.read_population)."""
        if cfg.get("limits_population") and population is None:
            raise ValueError("grid.limits_population precisa das linhas elegíveis da base")
        self.cfg = cfg
        self.population = population
        self.test_start = pd.Timestamp(cfg["test_start"])
        self.inside, self.oos, self.by_year, self.preds = [], [], [], []

    def complete(self, sname):
        return complete_column(sname, self.cfg.get("complete_columns"))

    def by_model(self, sname, swap=list):
        """The regressors of grid.model_sets for set ``sname``, with the change ``swap`` the variant made to the set; None without them."""
        return {m: swap(v) for m, v in ((self.cfg.get("model_sets") or {}).get(sname) or {}).items()} or None

    def winsorized(self, frame, name, flags=None, population=None):
        """``name`` winsorized 1%/99% by date, with the bounds of the rows of ``frame`` or, under limits_population, of ``population``
        (the eligible rows with the variant's column); ``flags``: see winsor_on_population."""
        return winsor_by_date(frame, name) if self.population is None else winsor_on_population(frame, name, population, flags)

    def run(self, d, y, xs, label, swap=list):
        by_model = self.by_model(label["conjunto"], swap)
        d = d.dropna(subset=[y] + all_regressors(xs, by_model)).copy()
        if d.empty:
            return
        cross_section, known = self.cfg.get("cross_section_r2", False), self.cfg.get("known_date_column", KNOWN_DATE)
        self.inside += [dict(r, **label) for r in in_sample(d, y, xs, by_model)]
        for minimum in self.cfg["minimums"]:
            p = out_of_sample(d, y, xs, minimum, self.test_start, known, by_model)
            if p.empty:
                continue
            lab = {**label, "minimo_treino": minimum}
            self.oos += scores(p, lab, cross_section)
            for year, g in p.groupby(p["formation_date"].dt.year):
                self.by_year += scores(g, {**lab, "ano": year}, cross_section)
            self.preds.append(p.assign(**lab))

    def execute(self, b):
        cfg, sets, dependent = self.cfg, self.cfg["sets"], self.cfg["dependent"]
        variants = cfg.get("variants") or {}
        market_set, equity = cfg.get("variants_set") or cfg.get("market_set", "mercado"), cfg.get("equity_column", "equity_total")
        bm_col = cfg.get("variants_bm", "bm_winsor")
        market_rows = self.complete(market_set)
        market_columns = {"complete_ampliado", market_rows, "ln_me", bm_col, "mom_pct_winsor", "beta_capm_winsor"}
        is_market = {"ln_me", bm_col} <= set(sets[market_set])  # a study with no market set names another set here, and its rows are no market rows
        mismatch = (int((market_complete(b, bm_col) != b[market_rows].astype(bool)).sum()) if is_market and market_columns <= set(b.columns)
                    else None)  # the v12.3 check, only with the market columns of the base
        # 1. main grid
        for amostra, flag in cfg["samples"].items():
            sample = sample_rows(b, flag)
            for yname, y in dependent.items():
                for sname, xs in sets.items():
                    d = sample[sample[self.complete(sname)].astype(bool)]
                    self.run(d, y, xs, dict(amostra=amostra, winsorizacao="1_99", variante="base", dependente=yname, conjunto=sname))
        # 2. w25
        if cfg.get("w25"):
            for yname, y in dependent.items():
                for sname, xs in sets.items():
                    d = b[b[self.complete(sname)].astype(bool)]
                    self.run(d, w25([y])[0], w25(xs), dict(amostra="completa", winsorizacao="2_5_97_5", variante="base", dependente=yname, conjunto=sname), w25)
        # 3. variants
        lab = lambda v, yname, sname, amostra="completa": dict(amostra=amostra, winsorizacao="1_99", variante=v, dependente=yname, conjunto=sname)
        market = sets[market_set]
        if variants.get("mesmas_linhas_mercado"):
            for yname, y in dependent.items():
                for sname in ["basico", "ampliado"]:
                    self.run(b[b[self.complete(cfg.get("same_rows_set") or market_set)].astype(bool)], y, sets[sname], lab("mesmas_linhas_mercado", yname, sname))
        counts = {"base": int(b[market_rows].sum())} if is_market else {}
        v = v_complete = c = marked = None
        if variants.get("bm_com_pl_negativo"):
            bm_neg = lambda f: f[equity] / f["market_value"].where(f["market_value"] > 0)
            v = b.copy()
            v["bm_neg"] = bm_neg(v)
            v["bm_neg_winsor"] = self.winsorized(v, "bm_neg", "bm", None if self.population is None else self.population.assign(bm_neg=bm_neg))
            v_complete = market_complete(v, "bm_neg_winsor")
            counts["bm_com_pl_negativo"] = int(v_complete.sum())
        swap_neg = replacing({bm_col: "bm_neg_winsor"})
        xs_neg = swap_neg(market)
        if variants.get("convencao_ff3"):
            old = pd.read_parquet(variants["convencao_ff3"], columns=KEY + ["market_value", "ln_me", "bm_winsor"]).rename(
                columns={"market_value": "mv_v12_2", "ln_me": "ln_me_v12_2", "bm_winsor": "bm_winsor_v12_2"})
            old["formation_date"] = pd.to_datetime(old["formation_date"])
            c = b.merge(old, on=KEY, how="left", validate="1:1")
            marked = c["capitalizacao_direitos_economicos"].fillna(False).astype(bool)
            c.loc[marked, "ln_me"] = c.loc[marked, "ln_me_v12_2"]
            c.loc[marked, bm_col] = c.loc[marked, "bm_winsor_v12_2"].where(c.loc[marked, equity] > 0)  # FF3 convention, B/M rule of v12.3
        thresholds = {}
        for name, path in (variants.get("limiares") or {}).items():
            if not path.exists():
                continue
            f = pd.read_parquet(path, columns=KEY + ["mom_12_1", "beta_capm"])
            f["formation_date"] = pd.to_datetime(f["formation_date"])
            t = b.drop(columns=["mom_12_1", "beta_capm"], errors="ignore").merge(f, on=KEY, how="left", validate="1:1")
            eligible = None  # the eligible rows with the momentum and beta of this formation; finite values there are admissible (conferred on v16.2)
            if self.population is not None:
                eligible = self.population.drop(columns=["mom_12_1", "beta_capm"]).merge(f, on=KEY, how="left", validate="1:1")
                eligible["mom_v"] = 100 * eligible["mom_12_1"]
            t["mom_v"] = self.winsorized(t.assign(mom_v=100 * t["mom_12_1"]), "mom_v", population=eligible)
            t["beta_v"] = self.winsorized(t, "beta_capm", population=eligible)
            thresholds[name] = (t, market_complete(t, bm_col, "mom_v", "beta_v"))
        counts |= {k: int(ok.sum()) for k, (_, ok) in thresholds.items()}
        for yname, y in dependent.items():
            if v is not None:
                self.run(v[v_complete], y, xs_neg, lab("bm_com_pl_negativo", yname, market_set), swap_neg)
            if c is not None:
                self.run(c[c[market_rows].astype(bool)], y, market, lab("convencao_ff3", yname, market_set))
            for name, (t, ok) in thresholds.items():
                swap_t = replacing({"mom_pct_winsor": "mom_v", "beta_capm_winsor": "beta_v"})
                self.run(t[ok], y, swap_t(market), lab(name, yname, market_set), swap_t)
        if variants.get("ln_bm"):
            counts["ln_bm"] = self.ln_bm(b, market, market_set, lab)
        if variants.get("limites_no_conjunto"):
            self.limits_in_set(b, lab)
        if variants.get("macrossetor_data"):
            self.macro_date(b, lab)
        if variants.get("efeitos_fixos_sem_tamanho"):
            self.fe_without_size(b, lab)
        for name, spec in (variants.get("retorno_alternativo") or {}).items():
            self.alternative_return(b, name, spec, lab)
        summary = {"linhas_base": len(b), "inicio_teste": str(self.test_start.date()), "minimos_treino": cfg["minimums"],
                   "amostras": cfg["samples"], "complete_mercado_reconstruido_difere": mismatch, "linhas_mercado": counts}
        if c is not None:
            summary["linhas_convencao_ff3_alteradas_no_mercado"] = int((marked & c[market_rows].astype(bool)).sum())
        if cfg.get("limits_population"):
            summary["limites_das_variantes"] = cfg["limits_population"]
        summary["fora_da_amostra"] = pd.DataFrame(self.oos).round(4).to_dict("records")
        return summary

    def ln_bm(self, b, market, market_set, lab):
        """Variant ln_bm (v17, R2): ln(B/M) only where the base has B/M, so that the set keeps its rows; returns their number."""
        cfg = self.cfg
        if "bm_winsor" not in market:
            raise ValueError(f"variante ln_bm: o conjunto {market_set} não tem bm_winsor")
        ln_bm = lambda f: np.log(f["bm"].where(f["bm"] > 0))
        v = b.assign(ln_bm=ln_bm(b).where(np.isfinite(b["bm_winsor"])))
        v["ln_bm_winsor"] = self.winsorized(v, "ln_bm", "bm", None if self.population is None else self.population.assign(ln_bm=ln_bm))
        ok = market_complete(v, "ln_bm_winsor")
        swap = replacing({"bm_winsor": "ln_bm_winsor"})
        for amostra in cfg["variants"]["ln_bm"]["samples"]:
            rows = sample_rows(v[ok], cfg["samples"][amostra])
            for yname, y in cfg["dependent"].items():
                self.run(rows, y, swap(market), lab("ln_bm", yname, market_set, amostra), swap)
        return int(ok.sum())

    def limits_in_set(self, b, lab):
        """Variant limites_no_conjunto (v17, R5): the bounds of the _winsor columns redone by date inside the rows of each set, then each sample."""
        cfg = self.cfg
        spec = cfg["variants"]["limites_no_conjunto"]
        for sname in spec["sets"]:
            xs = cfg["sets"][sname]
            rows = b[b[self.complete(sname)].astype(bool)].copy()
            for column in all_regressors(xs, self.by_model(sname)) + list(cfg["dependent"].values()):
                if column.endswith("_winsor"):
                    rows[column] = winsor_by_date(rows, column.removesuffix("_winsor"))
            for amostra in spec["samples"]:
                sample = sample_rows(rows, cfg["samples"][amostra])
                for yname, y in cfg["dependent"].items():
                    self.run(sample, y, xs, lab("limites_no_conjunto", yname, sname, amostra))

    def macro_date(self, b, lab):
        """Variant macrossetor_data (v17): OLS and Fama-MacBeth inside macro-sector × date (Frisch-Waugh: the date effects of the models then find a mean of zero)."""
        cfg, spec = self.cfg, self.cfg["variants"]["macrossetor_data"]
        group = [spec["column"], "formation_date"]
        for amostra in spec["samples"]:
            sample = sample_rows(b, cfg["samples"][amostra])
            for sname in spec["sets"]:
                xs = cfg["sets"][sname]
                for yname, y in cfg["dependent"].items():
                    d = sample[sample[self.complete(sname)].astype(bool)].dropna(subset=[y, spec["column"]] + xs)
                    d = d[d.groupby(group)[y].transform("size") > 1].copy()
                    d[[y] + xs] = d[[y] + xs] - d.groupby(group)[[y] + xs].transform("mean")
                    self.inside += [dict(r, **lab("macrossetor_data", yname, sname, amostra)) for r in in_sample(d, y, xs) if r["modelo"] in (OLS, FM)]

    def fe_without_size(self, b, lab):
        """Variant efeitos_fixos_sem_tamanho (v17): the fixed-effects model without size, on the rows of the set with size (ln_me and ln_assets are mechanical there)."""
        cfg, spec = self.cfg, self.cfg["variants"]["efeitos_fixos_sem_tamanho"]
        for amostra in spec["samples"]:
            sample = sample_rows(b, cfg["samples"][amostra])
            for sname in spec["sets"]:
                xs = cfg["sets"][sname]
                by_model = {FE: [x for x in xs if x not in spec["size"]]}
                for yname, y in cfg["dependent"].items():
                    d = sample[sample[self.complete(sname)].astype(bool)].dropna(subset=[y] + xs)
                    self.inside += [dict(r, **lab("efeitos_fixos_sem_tamanho", yname, sname, amostra)) for r in in_sample(d, y, xs, by_model) if r["modelo"] == FE]

    def alternative_return(self, b, name, spec, lab):
        """Variant retorno_alternativo (v17): the listed rows on their alternative return in the raw and winsorized dependents."""
        cfg = self.cfg
        keys = pd.DataFrame(spec["rows"])[KEY + ["return_pct"]].assign(formation_date=lambda f: pd.to_datetime(f["formation_date"]))
        v = b.merge(keys, on=KEY, how="left", validate="1:1")
        hit = v["return_pct"].notna()
        if hit.sum() != len(keys):
            raise ValueError(f"variante retorno_alternativo {name}: {len(keys) - hit.sum()} linha(s) fora da base")
        raw = v["return_future_pct"]
        for column in set(cfg["dependent"].values()):
            if column.endswith("_winsor"):
                upper, lower = v[column].where(v[column] < raw, np.inf), v[column].where(v[column] > raw, -np.inf)
                v.loc[hit, column] = v.loc[hit, "return_pct"].clip(lower[hit], upper[hit])
        v.loc[hit, "return_future_pct"] = v.loc[hit, "return_pct"]
        for amostra in spec["samples"]:
            sample = sample_rows(v, cfg["samples"][amostra])
            for yname, y in cfg["dependent"].items():
                for sname, xs in cfg["sets"].items():
                    self.run(sample[sample[self.complete(sname)].astype(bool)], y, xs, lab(name, yname, sname, amostra))

    def write(self, out):
        out.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(self.inside).to_csv(out / "dentro_da_amostra.csv", index=False)
        pd.DataFrame(self.oos).to_csv(out / "fora_da_amostra.csv", index=False)
        pd.DataFrame(self.by_year).to_csv(out / "fora_da_amostra_por_ano.csv", index=False)
        pd.concat(self.preds).to_parquet(out / "previsoes.parquet", index=False)
