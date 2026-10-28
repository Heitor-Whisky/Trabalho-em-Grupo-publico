"""Estimation grid (v16, phase 3): main of estimar_v12_3.py, the grid that every delivery from v12.3 to v15.5 ran, with the samples,
sets, dependents, minimums and variant inputs taken from the configuration instead of module constants patched script after script.

Grid (columns amostra, winsorizacao, variante, dependente, conjunto and, out of sample, minimo_treino):
1. main: the base's 1%/99% winsorization, variant "base", every sample of ``samples`` (name -> flag column whose true rows leave the
   sample; null for the full sample);
2. w25: the base's _winsor_w25 copies in place of the _winsor columns, full sample;
3. variants of the full sample (each optional in the configuration):
   - mesmas_linhas_mercado: basico and ampliado on the complete_mercado rows;
   - bm_com_pl_negativo: mercado with B/M = equity / market value also when equity <= 0, winsorized 1%/99% by date on the base rows;
   - convencao_ff3: mercado with ln_me and B/M of the capitalizacao_direitos_economicos rows taken from an earlier base (v12.2, the FF3
     convention), not winsorized again;
   - limiares (name -> formation panel): mercado with momentum and CAPM beta of each formation, winsorized 1%/99% by date on the base
     rows (a missing file is skipped, as in v12.3).
"""
import numpy as np
import pandas as pd

from marketdata.estimation.core import winsor_by_date
from marketdata.estimation.models import in_sample, out_of_sample, scores

KEY = ["company_id", "formation_date"]


def w25(columns):
    return [c + "_w25" if c.endswith("_winsor") else c for c in columns]


def market_complete(b, bm_col, mom_col="mom_pct_winsor", beta_col="beta_capm_winsor"):
    """complete_mercado rebuilt for a variant: complete_ampliado and ln_me, B/M, momentum and beta finite (with the base's columns it
    reproduces complete_mercado exactly, reported in resumo.json)."""
    ok = b["complete_ampliado"].astype(bool) & np.isfinite(b["ln_me"])
    return ok & np.isfinite(b[bm_col]) & np.isfinite(b[mom_col]) & np.isfinite(b[beta_col])


class Grid:
    def __init__(self, cfg):
        self.cfg = cfg
        self.test_start = pd.Timestamp(cfg["test_start"])
        self.inside, self.oos, self.by_year, self.preds = [], [], [], []

    def run(self, d, y, xs, label):
        d = d.dropna(subset=[y] + xs).copy()
        if d.empty:
            return
        self.inside += [dict(r, **label) for r in in_sample(d, y, xs)]
        for minimum in self.cfg["minimums"]:
            p = out_of_sample(d, y, xs, minimum, self.test_start)
            if p.empty:
                continue
            lab = {**label, "minimo_treino": minimum}
            self.oos += scores(p, lab)
            for year, g in p.groupby(p["formation_date"].dt.year):
                self.by_year += scores(g, {**lab, "ano": year})
            self.preds.append(p.assign(**lab))

    def execute(self, b):
        cfg, sets, dependent = self.cfg, self.cfg["sets"], self.cfg["dependent"]
        variants = cfg.get("variants") or {}
        market_columns = {"complete_ampliado", "complete_mercado", "ln_me", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor"}
        mismatch = (int((market_complete(b, "bm_winsor") != b["complete_mercado"].astype(bool)).sum()) if market_columns <= set(b.columns)
                    else None)  # the v12.3 check, only with the market columns of the base
        # 1. main grid
        for amostra, flag in cfg["samples"].items():
            sample = b if flag is None or flag not in b else b[~b[flag].fillna(False).astype(bool)]
            for yname, y in dependent.items():
                for sname, xs in sets.items():
                    d = sample[sample[f"complete_{sname}"].astype(bool)]
                    self.run(d, y, xs, dict(amostra=amostra, winsorizacao="1_99", variante="base", dependente=yname, conjunto=sname))
        # 2. w25
        if cfg.get("w25"):
            for yname, y in dependent.items():
                for sname, xs in sets.items():
                    d = b[b[f"complete_{sname}"].astype(bool)]
                    self.run(d, w25([y])[0], w25(xs), dict(amostra="completa", winsorizacao="2_5_97_5", variante="base", dependente=yname, conjunto=sname))
        # 3. variants
        lab = lambda v, yname, sname: dict(amostra="completa", winsorizacao="1_99", variante=v, dependente=yname, conjunto=sname)
        market = sets["mercado"]
        if variants.get("mesmas_linhas_mercado"):
            for yname, y in dependent.items():
                for sname in ["basico", "ampliado"]:
                    self.run(b[b["complete_mercado"].astype(bool)], y, sets[sname], lab("mesmas_linhas_mercado", yname, sname))
        counts = {"base": int(b["complete_mercado"].sum())}
        v = v_complete = c = marked = None
        if variants.get("bm_com_pl_negativo"):
            v = b.copy()
            v["bm_neg"] = v["equity_total"] / v["market_value"].where(v["market_value"] > 0)
            v["bm_neg_winsor"] = winsor_by_date(v, "bm_neg")
            v_complete = market_complete(v, "bm_neg_winsor")
            counts["bm_com_pl_negativo"] = int(v_complete.sum())
        xs_neg = [x if x != "bm_winsor" else "bm_neg_winsor" for x in market]
        if variants.get("convencao_ff3"):
            old = pd.read_parquet(variants["convencao_ff3"], columns=KEY + ["market_value", "ln_me", "bm_winsor"]).rename(
                columns={"market_value": "mv_v12_2", "ln_me": "ln_me_v12_2", "bm_winsor": "bm_winsor_v12_2"})
            old["formation_date"] = pd.to_datetime(old["formation_date"])
            c = b.merge(old, on=KEY, how="left", validate="1:1")
            marked = c["capitalizacao_direitos_economicos"].fillna(False).astype(bool)
            c.loc[marked, "ln_me"] = c.loc[marked, "ln_me_v12_2"]
            c.loc[marked, "bm_winsor"] = c.loc[marked, "bm_winsor_v12_2"].where(c.loc[marked, "equity_total"] > 0)  # FF3 convention, B/M rule of v12.3
        thresholds = {}
        for name, path in (variants.get("limiares") or {}).items():
            if not path.exists():
                continue
            f = pd.read_parquet(path, columns=KEY + ["mom_12_1", "beta_capm"])
            f["formation_date"] = pd.to_datetime(f["formation_date"])
            t = b.drop(columns=["mom_12_1", "beta_capm"], errors="ignore").merge(f, on=KEY, how="left", validate="1:1")
            t["mom_v"] = winsor_by_date(t.assign(mom_v=100 * t["mom_12_1"]), "mom_v")
            t["beta_v"] = winsor_by_date(t, "beta_capm")
            thresholds[name] = (t, market_complete(t, "bm_winsor", "mom_v", "beta_v"))
        counts |= {k: int(ok.sum()) for k, (_, ok) in thresholds.items()}
        for yname, y in dependent.items():
            if v is not None:
                self.run(v[v_complete], y, xs_neg, lab("bm_com_pl_negativo", yname, "mercado"))
            if c is not None:
                self.run(c[c["complete_mercado"].astype(bool)], y, market, lab("convencao_ff3", yname, "mercado"))
            for name, (t, ok) in thresholds.items():
                xs_t = [{"mom_pct_winsor": "mom_v", "beta_capm_winsor": "beta_v"}.get(x, x) for x in market]
                self.run(t[ok], y, xs_t, lab(name, yname, "mercado"))
        summary = {"linhas_base": len(b), "inicio_teste": str(self.test_start.date()), "minimos_treino": cfg["minimums"],
                   "amostras": cfg["samples"], "complete_mercado_reconstruido_difere": mismatch, "linhas_mercado": counts}
        if c is not None:
            summary["linhas_convencao_ff3_alteradas_no_mercado"] = int((marked & c["complete_mercado"].astype(bool)).sum())
        summary["fora_da_amostra"] = pd.DataFrame(self.oos).round(4).to_dict("records")
        return summary

    def write(self, out):
        out.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(self.inside).to_csv(out / "dentro_da_amostra.csv", index=False)
        pd.DataFrame(self.oos).to_csv(out / "fora_da_amostra.csv", index=False)
        pd.DataFrame(self.by_year).to_csv(out / "fora_da_amostra_por_ano.csv", index=False)
        pd.concat(self.preds).to_parquet(out / "previsoes.parquet", index=False)
