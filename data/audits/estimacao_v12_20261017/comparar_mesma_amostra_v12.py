"""Básico × ampliado × mercado nas MESMAS observações da base v12 (plano v12, fase 5, item 4).

Executar da raiz: python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v12_20261017 data/audits/estimacao_v12_20261017/v12_mesma_amostra
Reaproveita sem mudança as funções de data/audits/estimacao_v11_20261004/comparar_mesma_amostra.py (fit_predict, long_run_test, os testes
de Diebold-Mariano e Clark-West, a média histórica do mesmo treino e as duas aplicações do mínimo) e os conjuntos e dependentes de
estimar_v12.py. Amostra comum: as linhas complete_mercado (o mercado implica o ampliado e o básico, conferido), com o alvo e as regressoras
dos três conjuntos presentes. Pares comparados, cada um com o mesmo treino e o mesmo teste: básico × ampliado (como na v11.2) e
ampliado × mercado (o ganho das regressoras de mercado). Amostras: completa, sem as novas da v11 e sem as novas da v12.
Saídas: comparacao_mesma_amostra.csv (coluna par), comparacao_mesma_amostra_por_ano.csv, previsoes_mesma_amostra.parquet e resumo.json.
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("estimar_v12", HERE / "estimar_v12.py")
V12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V12)
E = V12.E
spec = importlib.util.spec_from_file_location("comparar", ROOT / "data/audits/estimacao_v11_20261004/comparar_mesma_amostra.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
C.E = E  # the comparison module reads SETS, DEPENDENT and SAMPLES of the v12 estimation
PAIRS = [("basico", "ampliado"), ("ampliado", "mercado")]


def paired(d, y, minimum, mode, small, large):
    """C.paired_oos with any pair of nested sets (the original compares basico and ampliado)."""
    sets = dict(E.SETS)
    E.SETS = {**sets, "basico": sets[small], "ampliado": sets[large]}
    try:
        return C.paired_oos(d, y, minimum, mode)
    finally:
        E.SETS = sets


def main():
    base_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    b = pd.read_parquet(base_dir / "base_principal.parquet")
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    b["return_known_date"] = pd.to_datetime(b["return_known_date"])
    nested = b["complete_mercado"].astype(bool) & ~(b["complete_ampliado"].astype(bool) & b["complete_basico"].astype(bool))
    if nested.any():
        raise SystemExit("linha completa no mercado e incompleta no ampliado ou no básico")
    comp, by_year, preds, checks = [], [], [], []
    for amostra, flag in E.SAMPLES.items():
        sample = b if flag is None or flag not in b else b[~b[flag].fillna(False).astype(bool)]
        for yname, y in E.DEPENDENT.items():
            if y not in sample:
                continue
            d = sample[sample["complete_mercado"].astype(bool)].dropna(subset=[y] + E.SETS["mercado"]).copy()
            for small, large in PAIRS:
                for minimum in E.MINIMUMS:
                    for mode in C.MODES if minimum else C.MODES[:1]:
                        p, chk = paired(d, y, minimum, mode, small, large)
                        if p.empty:
                            continue
                        label = dict(amostra=amostra, dependente=yname, par=f"{small}_x_{large}", minimo_treino=minimum, aplicacao_minimo=mode)
                        comp += C.comparison(p, label)
                        for year, g in p.groupby(p["formation_date"].dt.year):
                            by_year += [{k: v for k, v in r.items() if k in ("modelo", "n", "eqm_media", "eqm_basico", "eqm_ampliado", "r2_fora_basico",
                                                                              "r2_fora_ampliado", "delta_r2", "delta_eqm", *label)} | {"ano": year}
                                        for r in C.comparison(g, label)]
                        preds.append(p.assign(**label))
                        checks.append(dict(**label, **chk))
    table = pd.DataFrame(comp).rename(columns=lambda c: c.replace("basico", "menor").replace("ampliado", "maior") if c not in ("par",) else c)
    table.to_csv(out / "comparacao_mesma_amostra.csv", index=False)
    pd.DataFrame(by_year).rename(columns=lambda c: c.replace("basico", "menor").replace("ampliado", "maior")).to_csv(out / "comparacao_mesma_amostra_por_ano.csv", index=False)
    pd.concat(preds).to_parquet(out / "previsoes_mesma_amostra.parquet", index=False)
    summary = {"base": base_dir.as_posix(), "inicio_teste": str(E.TEST_START.date()), "pares": [f"{a}_x_{b_}" for a, b_ in PAIRS],
               "nota": "colunas *_menor e *_maior: o primeiro e o segundo conjunto do par", "conferencias": checks,
               "linhas_amostra_comum": int(b["complete_mercado"].astype(bool).sum()), "mesma_amostra": table.round(5).to_dict("records")}
    (out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    show = table[(table["amostra"] == "completa") & (table["minimo_treino"] == 0)]
    print(show[["dependente", "par", "modelo", "n", "r2_fora_menor", "r2_fora_maior", "delta_r2", "dm_p", "cw_p"]].round(5).to_string())


if __name__ == "__main__":
    main()
