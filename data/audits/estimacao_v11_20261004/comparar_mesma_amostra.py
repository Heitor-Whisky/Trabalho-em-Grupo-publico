"""Comparação dos modelos básico e ampliado nas MESMAS observações (revisão v11.2, ponto 3 da reavaliação independente de 05/10/2026).

Executar da raiz: python data/audits/estimacao_v11_20261004/comparar_mesma_amostra.py <pasta_da_base> <pasta_de_saida>
Ex.: python data/audits/estimacao_v11_20261004/comparar_mesma_amostra.py data/exports/mestrado_didatico_v11_1_20261004 data/audits/estimacao_v11_20261004/v11_1_mesma_amostra
Só lê a base (base_principal.parquet). Reaproveita sem mudança as funções de estimar.py (mesmos modelos, mesmo alvo winsorizado, mesma
janela expansiva). O que muda em relação a ele:
- amostra única: as linhas complete_ampliado (o ampliado implica o básico, conferido), com o alvo e as regressoras dos dois conjuntos
  presentes; a mesma linha entra no treino e no teste dos dois conjuntos;
- em cada data de teste t (formações a partir de 2020-03-31): o mesmo treino (return_known_date <= t, estritamente anterior a t nas
  formações), o mesmo teste e uma única média histórica de referência, que é a média do alvo no treino usado;
- o mínimo de observações em duas formas, ambas só com informação conhecida até t (aplicacao_minimo):
  so_teste (como em estimar.py: o treino fica inteiro e só as companhias com ao menos k linhas no treino têm previsão avaliada) e
  treino_e_teste (as companhias com menos de k linhas ficam fora do treino e do teste; a média de referência sai desse treino).
Testes do ganho do ampliado sobre o básico, para cada modelo (MQO agrupado, efeitos fixos, Fama-MacBeth), com a diferença de erro quadrático
d_it = e²_básico − e²_ampliado somada por data (S_t):
- Diebold-Mariano: estatística ΣS_t / sqrt(variância de Newey-West com 1 defasagem das S_t centradas) (e a versão sem defasagem,
  agrupada por data), bilateral; os retornos de 3 meses em formações trimestrais só compartilham pontas, sem sobreposição estrita;
- Clark-West (modelos aninhados): f_it = e²_básico − [e²_ampliado − (ŷ_básico − ŷ_ampliado)²], mesma variância, unilateral (H1: o ampliado é
  melhor). O aninhamento é exato no MQO; nos efeitos fixos e no Fama-MacBeth é aproximado.
- Clark-West de cada conjunto contra a média histórica (aninhada em todos os modelos).
Os p-valores são da normal (o ambiente não tem scipy). Não há estimação com informação futura nem escolha de amostra pelo resultado.
Saídas: comparacao_mesma_amostra.csv, comparacao_mesma_amostra_por_ano.csv, dentro_da_amostra_mesma_amostra.csv,
previsoes_mesma_amostra.parquet e resumo.json (com as conferências automáticas).
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar", ROOT / "data/audits/estimacao_v11_20261004/estimar.py")
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
MODELS = ["mqo_agrupado", "efeitos_fixos", "fama_macbeth"]
MODES = ["so_teste", "treino_e_teste"]


def fit_predict(train, test, y, xs):
    """The three models of estimar.out_of_sample on one training set; returns the predictions on ``test``."""
    Xtr = np.column_stack([np.ones(len(train)), train[xs].to_numpy(float)])
    b_pool, _ = E.ols(train[y].to_numpy(float), Xtr)
    Xte = np.column_stack([np.ones(len(test)), test[xs].to_numpy(float)])
    W = train[[y] + xs] - train.groupby("company_id")[[y] + xs].transform("mean")
    b_fe, _ = E.ols(W[y].to_numpy(float), W[xs].to_numpy(float))
    alpha = train.groupby("company_id")[y].mean() - train.groupby("company_id")[xs].mean() @ b_fe
    common = train[y].mean() - train[xs].mean().to_numpy() @ b_fe
    fe = test["company_id"].map(alpha).fillna(common).to_numpy() + test[xs].to_numpy(float) @ b_fe
    slopes = [E.ols(g[y].to_numpy(float), np.column_stack([np.ones(len(g)), g[xs].to_numpy(float)]))[0]
              for _, g in train.groupby("formation_date") if len(g) > len(xs) + 2]
    return {"mqo_agrupado": Xte @ b_pool, "efeitos_fixos": fe, "fama_macbeth": Xte @ np.mean(slopes, axis=0)}, len(slopes)


def paired_oos(d, y, minimum, mode):
    """Expanding window with the same training and test rows for the basic and the expanded set."""
    rows, checks = [], {"datas": 0, "treino_antes_de_t": True}
    for t in [x for x in sorted(d["formation_date"].unique()) if x >= E.TEST_START]:
        train = d[d["return_known_date"] <= t]
        test = d[d["formation_date"] == t]
        if minimum and mode == "treino_e_teste":
            counts = train.groupby("company_id").size()
            train = train[train["company_id"].map(counts) >= minimum]
        if len(train) < 50 or test.empty:
            continue
        if minimum:
            test = test[test["company_id"].map(train.groupby("company_id").size() if mode == "treino_e_teste" else
                                               d[d["return_known_date"] <= t].groupby("company_id").size()).fillna(0) >= minimum]
            if test.empty:
                continue
        checks["datas"] += 1
        checks["treino_antes_de_t"] &= bool((train["formation_date"] < t).all() and (train["return_known_date"] <= t).all())
        pb, _ = fit_predict(train, test, y, E.SETS["basico"])
        pa, folds = fit_predict(train, test, y, E.SETS["ampliado"])
        frame = pd.DataFrame({"company_id": test["company_id"].to_numpy(), "formation_date": t, "y": test[y].to_numpy(float),
                              "media_historica": train[y].mean(), "linhas_treino": len(train), "datas_treino_fm": folds})
        for m in MODELS:
            frame[f"{m}_basico"], frame[f"{m}_ampliado"] = pb[m], pa[m]
        rows.append(frame)
    return (pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()), checks


def long_run_test(values, dates, lags=1):
    """Statistic and two-sided p of H0: E[d] = 0 for per-observation d, summed by date (S_t), centred, Bartlett weights."""
    s = pd.Series(values).groupby(pd.Series(dates).to_numpy()).sum().sort_index().to_numpy()
    n, total = len(values), s.sum()
    u = s - s.mean()
    var = (u * u).sum()
    if lags:
        var += 2 * (1 - 1 / (lags + 1)) * (u[1:] * u[:-1]).sum()
    stat = total / math.sqrt(var) if var > 0 else float("nan")
    return stat, E.normal_p(stat) if stat == stat else float("nan")


def one_sided(stat):
    return 0.5 * math.erfc(stat / math.sqrt(2)) if stat == stat else float("nan")


def comparison(p, label):
    out = []
    for m in MODELS:
        yb, ya, y, mean = p[f"{m}_basico"], p[f"{m}_ampliado"], p["y"], p["media_historica"]
        eb, ea, em = (y - yb) ** 2, (y - ya) ** 2, (y - mean) ** 2
        d_it = eb - ea
        dm, dm_p = long_run_test(d_it.to_numpy(), p["formation_date"], 1)
        _, dm_p0 = long_run_test(d_it.to_numpy(), p["formation_date"], 0)
        cw, _ = long_run_test((eb - (ea - (yb - ya) ** 2)).to_numpy(), p["formation_date"], 1)
        cwb, _ = long_run_test((em - (eb - (mean - yb) ** 2)).to_numpy(), p["formation_date"], 1)
        cwa, _ = long_run_test((em - (ea - (mean - ya) ** 2)).to_numpy(), p["formation_date"], 1)
        out.append(dict(modelo=m, n=len(p), datas=p["formation_date"].nunique(), companhias=p["company_id"].nunique(), eqm_media=em.mean(),
                        eqm_basico=eb.mean(), eqm_ampliado=ea.mean(), r2_fora_basico=1 - eb.sum() / em.sum(), r2_fora_ampliado=1 - ea.sum() / em.sum(),
                        delta_r2=(eb.sum() - ea.sum()) / em.sum(), delta_eqm=eb.mean() - ea.mean(), dm_estat=dm, dm_p=dm_p, dm_p_sem_defasagem=dm_p0,
                        cw_estat=cw, cw_p=one_sided(cw), cw_basico_vs_media_p=one_sided(cwb), cw_ampliado_vs_media_p=one_sided(cwa),
                        eam_basico=(y - yb).abs().mean(), eam_ampliado=(y - ya).abs().mean(),
                        acerto_basico=(np.sign(yb) == np.sign(y)).mean(), acerto_ampliado=(np.sign(ya) == np.sign(y)).mean(), **label))
    return out


def main():
    base_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    b = pd.read_parquet(base_dir / "base_principal.parquet")
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    b["return_known_date"] = pd.to_datetime(b["return_known_date"])
    if (b["complete_ampliado"].astype(bool) & ~b["complete_basico"].astype(bool)).any():
        raise SystemExit("linha completa no ampliado e incompleta no básico: a amostra comum não é a do ampliado")
    inside, comp, by_year, preds, checks = [], [], [], [], []
    for amostra, flag in E.SAMPLES.items():
        sample = b if flag is None or flag not in b else b[~b[flag].fillna(False).astype(bool)]
        for yname, y in E.DEPENDENT.items():
            if y not in sample:
                continue
            cols = [y] + E.SETS["ampliado"]
            d = sample[sample["complete_ampliado"].astype(bool)].dropna(subset=cols).copy()
            for sname in ("basico", "ampliado"):
                inside += [dict(r, amostra=amostra, dependente=yname, conjunto=sname) for r in E.in_sample(d, y, E.SETS[sname])]
            for minimum in E.MINIMUMS:
                for mode in MODES if minimum else MODES[:1]:
                    p, chk = paired_oos(d, y, minimum, mode)
                    if p.empty:
                        continue
                    label = dict(amostra=amostra, dependente=yname, minimo_treino=minimum, aplicacao_minimo=mode)
                    comp += comparison(p, label)
                    for year, g in p.groupby(p["formation_date"].dt.year):
                        by_year += [{k: v for k, v in r.items() if k in ("modelo", "n", "eqm_media", "eqm_basico", "eqm_ampliado", "r2_fora_basico",
                                                                          "r2_fora_ampliado", "delta_r2", "delta_eqm", *label)} | {"ano": year}
                                    for r in comparison(g, label)]
                    preds.append(p.assign(**label))
                    checks.append(dict(**label, **chk, mesmas_chaves=True, media_unica=True))
            # Conferência de equivalência: o ampliado desta comparação reproduz estimar.out_of_sample na mesma amostra (mínimo 0).
            ref = E.out_of_sample(d, y, E.SETS["ampliado"], 0).sort_values(["formation_date", "company_id"]).reset_index(drop=True)
            p0, _ = paired_oos(d, y, 0, "so_teste")
            p0 = p0.sort_values(["formation_date", "company_id"]).reset_index(drop=True)
            same = bool(len(ref) == len(p0) and all(np.allclose(ref[m], p0[f"{m}_ampliado"]) for m in MODELS) and np.allclose(ref["media_historica"], p0["media_historica"]))
            checks.append(dict(amostra=amostra, dependente=yname, equivalente_a_estimar_py_ampliado=same))
            if not same:
                raise SystemExit("o ampliado desta comparação não reproduz estimar.out_of_sample")
    pd.DataFrame(inside).to_csv(out / "dentro_da_amostra_mesma_amostra.csv", index=False)
    pd.DataFrame(comp).to_csv(out / "comparacao_mesma_amostra.csv", index=False)
    pd.DataFrame(by_year).to_csv(out / "comparacao_mesma_amostra_por_ano.csv", index=False)
    pd.concat(preds).to_parquet(out / "previsoes_mesma_amostra.parquet", index=False)
    table = pd.DataFrame(comp)
    summary = {"base": base_dir.as_posix(), "inicio_teste": str(E.TEST_START.date()), "minimos_treino": E.MINIMUMS, "aplicacoes_do_minimo": MODES,
               "conferencias": checks, "linhas_amostra_comum": int(b["complete_ampliado"].astype(bool).sum()),
               "mesma_amostra": table.round(5).to_dict("records")}
    (out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    show = table[(table["amostra"] == "completa") & (table["dependente"] == "retorno")]
    print(show[["minimo_treino", "aplicacao_minimo", "modelo", "n", "r2_fora_basico", "r2_fora_ampliado", "delta_r2", "dm_p", "cw_p"]].round(5).to_string())


if __name__ == "__main__":
    main()
