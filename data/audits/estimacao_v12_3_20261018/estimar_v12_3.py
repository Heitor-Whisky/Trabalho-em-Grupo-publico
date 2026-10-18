"""Estimação da base v12.3: os modelos, a janela expansiva e as medidas da v12 (data/audits/estimacao_v12_20261017/estimar_v12.py, que
importa estimar.py da v11 sem mudança de regra), com as dimensões de robustez do plano v12.3 (itens 2.2, 2.3 e 2.5).

Executar da raiz, com MKL_THREADING_LAYER=sequential (sem ele o lstsq do numpy aborta neste ambiente):
    python data/audits/estimacao_v12_3_20261018/estimar_v12_3.py data/exports/mestrado_didatico_v12_3_20261018 data/audits/estimacao_v12_3_20261018/v12_3
Grade (colunas amostra, winsorizacao, variante, dependente, conjunto e, fora da amostra, minimo_treino):
1. principal: winsorização 1%/99% por data (a da base), variante "base", todas as amostras: completa, sem_novas_v11, sem_novas_v12, as duas
   da v12.2 e as da v12.3: sem_preco_abaixo_1 (fechamento bruto de entrada abaixo de R$ 1; escolha do pesquisador de manter os papéis de
   centavos na principal), sem_direitos_economicos e sem_capitalizacao_corrigida;
2. winsorizacao w25: as cópias _winsor_w25 da base (2,5%/97,5% por data) no lugar das _winsor, na amostra completa;
3. variantes da amostra completa, winsorização principal:
   - mesmas_linhas_mercado: os conjuntos basico e ampliado nas linhas complete_mercado (separa o efeito da amostra do das regressoras de
     mercado);
   - bm_com_pl_negativo: o conjunto mercado com B/M = patrimônio / valor de mercado também com patrimônio <= 0 (a regra da v12.2), winsorizado
     1%/99% por data nas linhas da base;
   - convencao_ff3: o conjunto mercado com ln_me e B/M das linhas capitalizacao_direitos_economicos pelo valor de mercado da convenção do FF3
     (ON ao preço da PN, o da base v12.2), sem winsorizar de novo (limite superior do efeito);
   - limiar_3pp, limiar_5pp_recalculado e limiar_10pp: o conjunto mercado com momento e beta CAPM das formações de sensibilidade da
     reconstrução pela B3 (data/audits/formacao_v12_3_20261018/variantes/limiar_<n>pp; a de 5 pp é a principal) winsorizados 1%/99% por
     data nas linhas da base, as três da mesma forma, para que só o limiar mude.
As variantes winsorizam nas linhas da base, não na população elegível da preparação: comparam-se entre si (limiares) ou contra a principal
como sensibilidade. Saídas: dentro_da_amostra.csv, fora_da_amostra.csv, fora_da_amostra_por_ano.csv, previsoes.parquet e resumo.json.
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v12", ROOT / "data/audits/estimacao_v12_20261017/estimar_v12.py")
V12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V12)
E = V12.E
SAMPLES = {**E.SAMPLES, "sem_sinal_mercado_ajustado": "sinal_mercado_ajustado", "sem_capitalizacao_pos_documento": "capitalizacao_pos_documento",
           "sem_preco_abaixo_1": "preco_abaixo_1", "sem_direitos_economicos": "capitalizacao_direitos_economicos",
           "sem_capitalizacao_corrigida": "capitalizacao_corrigida"}
B122 = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
VARIANTS = ROOT / "data/audits/formacao_v12_3_20261018/variantes"
MAIN_FORMATION = ROOT / "data/audits/formacao_v12_3_20261018/resultado/painel_formacao.parquet"
KEY = ["company_id", "formation_date"]


def winsor_by_date(frame, column, q=(0.01, 0.99)):
    g = frame.groupby("formation_date")[column]
    return frame[column].clip(g.transform(lambda s: s.quantile(q[0])), g.transform(lambda s: s.quantile(q[1])))


def w25(columns):
    return [c + "_w25" if c.endswith("_winsor") else c for c in columns]


def run(d, y, xs, label, inside, oos, by_year, preds):
    d = d.dropna(subset=[y] + xs).copy()
    if d.empty:
        return
    inside += [dict(r, **label) for r in E.in_sample(d, y, xs)]
    for minimum in E.MINIMUMS:
        p = E.out_of_sample(d, y, xs, minimum)
        if p.empty:
            continue
        lab = {**label, "minimo_treino": minimum}
        oos += E.scores(p, lab)
        for year, g in p.groupby(p["formation_date"].dt.year):
            by_year += E.scores(g, {**lab, "ano": year})
        preds.append(p.assign(**lab))


def market_complete(b, bm_col, mom_col="mom_pct_winsor", beta_col="beta_capm_winsor"):
    """complete_mercado rebuilt for a variant: complete_ampliado and ln_me, B/M, momentum and beta finite (the base's own rule: with the
    base's columns it reproduces complete_mercado exactly, checked in resumo.json)."""
    ok = b["complete_ampliado"].astype(bool) & np.isfinite(b["ln_me"])
    return ok & np.isfinite(b[bm_col]) & np.isfinite(b[mom_col]) & np.isfinite(b[beta_col])


def main():
    base_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    b = pd.read_parquet(base_dir / "base_principal.parquet")
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    b["return_known_date"] = pd.to_datetime(b["return_known_date"])
    inside, oos, by_year, preds = [], [], [], []
    check = market_complete(b, "bm_winsor")
    mismatch = int((check != b["complete_mercado"].astype(bool)).sum())
    # 1. main grid
    for amostra, flag in SAMPLES.items():
        sample = b if flag is None or flag not in b else b[~b[flag].fillna(False).astype(bool)]
        for yname, y in E.DEPENDENT.items():
            for sname, xs in E.SETS.items():
                d = sample[sample[f"complete_{sname}"].astype(bool)]
                run(d, y, xs, dict(amostra=amostra, winsorizacao="1_99", variante="base", dependente=yname, conjunto=sname), inside, oos, by_year, preds)
    # 2. w25
    for yname, y in E.DEPENDENT.items():
        for sname, xs in E.SETS.items():
            d = b[b[f"complete_{sname}"].astype(bool)]
            run(d, w25([y])[0], w25(xs), dict(amostra="completa", winsorizacao="2_5_97_5", variante="base", dependente=yname, conjunto=sname),
                inside, oos, by_year, preds)
    # 3. variants
    lab = lambda v, yname, sname: dict(amostra="completa", winsorizacao="1_99", variante=v, dependente=yname, conjunto=sname)
    market = E.SETS["mercado"]
    for yname, y in E.DEPENDENT.items():
        for sname in ["basico", "ampliado"]:
            run(b[b["complete_mercado"].astype(bool)], y, E.SETS[sname], lab("mesmas_linhas_mercado", yname, sname), inside, oos, by_year, preds)
    v = b.copy()
    v["bm_neg"] = v["equity_total"] / v["market_value"].where(v["market_value"] > 0)
    v["bm_neg_winsor"] = winsor_by_date(v, "bm_neg")
    v_complete = market_complete(v, "bm_neg_winsor")
    xs_neg = [c if c != "bm_winsor" else "bm_neg_winsor" for c in market]
    old = pd.read_parquet(B122, columns=KEY + ["market_value", "ln_me", "bm_winsor"]).rename(columns={"market_value": "mv_v12_2", "ln_me": "ln_me_v12_2", "bm_winsor": "bm_winsor_v12_2"})
    old["formation_date"] = pd.to_datetime(old["formation_date"])
    c = b.merge(old, on=KEY, how="left", validate="1:1")
    marked = c["capitalizacao_direitos_economicos"].fillna(False).astype(bool)
    c.loc[marked, "ln_me"] = c.loc[marked, "ln_me_v12_2"]
    c.loc[marked, "bm_winsor"] = c.loc[marked, "bm_winsor_v12_2"].where(c.loc[marked, "equity_total"] > 0)  # FF3 convention, B/M rule of v12.3
    thresholds = {}
    for name, path in [("limiar_3pp", VARIANTS / "limiar_3pp/resultado/painel_formacao.parquet"), ("limiar_5pp_recalculado", MAIN_FORMATION),
                       ("limiar_10pp", VARIANTS / "limiar_10pp/resultado/painel_formacao.parquet")]:
        if not path.exists():
            continue
        f = pd.read_parquet(path, columns=KEY + ["mom_12_1", "beta_capm"])
        f["formation_date"] = pd.to_datetime(f["formation_date"])
        t = b.drop(columns=["mom_12_1", "beta_capm"], errors="ignore").merge(f, on=KEY, how="left", validate="1:1")
        t["mom_v"] = winsor_by_date(t.assign(mom_v=100 * t["mom_12_1"]), "mom_v")
        t["beta_v"] = winsor_by_date(t, "beta_capm")
        thresholds[name] = (t, market_complete(t, "bm_winsor", "mom_v", "beta_v"))
    for yname, y in E.DEPENDENT.items():
        run(v[v_complete], y, xs_neg, lab("bm_com_pl_negativo", yname, "mercado"), inside, oos, by_year, preds)
        run(c[c["complete_mercado"].astype(bool)], y, market, lab("convencao_ff3", yname, "mercado"), inside, oos, by_year, preds)
        for name, (t, ok) in thresholds.items():
            xs_t = [{"mom_pct_winsor": "mom_v", "beta_capm_winsor": "beta_v"}.get(x, x) for x in market]
            run(t[ok], y, xs_t, lab(name, yname, "mercado"), inside, oos, by_year, preds)
    pd.DataFrame(inside).to_csv(out / "dentro_da_amostra.csv", index=False)
    pd.DataFrame(oos).to_csv(out / "fora_da_amostra.csv", index=False)
    pd.DataFrame(by_year).to_csv(out / "fora_da_amostra_por_ano.csv", index=False)
    pd.concat(preds).to_parquet(out / "previsoes.parquet", index=False)
    summary = {"base": str(base_dir), "linhas_base": len(b), "inicio_teste": str(E.TEST_START.date()), "minimos_treino": E.MINIMUMS,
               "amostras": SAMPLES, "complete_mercado_reconstruido_difere": mismatch,
               "linhas_mercado": {"base": int(b["complete_mercado"].sum()), "bm_com_pl_negativo": int(v_complete.sum()),
                                  **{k: int(ok.sum()) for k, (_, ok) in thresholds.items()}},
               "linhas_convencao_ff3_alteradas_no_mercado": int((marked & c["complete_mercado"].astype(bool)).sum()),
               "fora_da_amostra": pd.DataFrame(oos).round(4).to_dict("records")}
    (out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "fora_da_amostra"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
