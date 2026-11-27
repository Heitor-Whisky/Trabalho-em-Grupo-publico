"""Gabarito do kit de pesquisa (marketdata/fundamentals/study.py) contra a v17.

Executar da raiz, com MKL_THREADING_LAYER=sequential: python data/audits/instrumento_20261031/conferir_kit.py
1. preparação: uma regressora que a base já tem, refeita pelo kit, tem de dar a mesma coluna e a mesma winsorização. asset_turnover fica de fora: a base corrigiu 3 linhas na coluna derivada, o que não
   alcança os operandos de uma fórmula nova, limitação escrita em docs/operacao/ESTUDOS.md;
2. estimação: a família de 8 testes da v17, sem indicador novo, pelo kit, tem de dar os coeficientes de leitura_familia_v17.csv. Mesmos dados e mesma grade: qualquer diferença é do kit.
Saída: conferencia_kit.json. O estudo fica em data/estudos/reproducao_v17, que não é versionado.
Outra base (Bloco 8, a base viva): --base <pasta> --release <release do painel da base> --saida <json> --so-colunas faz só o passo 1 sobre ela; a família
oficial é a da v17 e não vale para outra amostra.
"""
import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

from marketdata.estimation.core import winsor_on_population
from marketdata.estimation.run import POPULATION_COLUMNS
from marketdata.fundamentals import Fundamentals
from marketdata.fundamentals.derived import Indicator
from marketdata.fundamentals.study import SIGNAL, STUDIES, add_indicator, base_treatment, estimate, indicator_rows, new_study, prepare, read_family

O = Path(__file__).resolve().parent
BASE = "data/exports/mestrado_didatico_v17_20261030"
OFFICIAL = "data/audits/estimacao_v17_20261030/leitura_familia_v17.csv"
TOLERANCE = 1e-9
SAME = {"roa_pct": "100 * net_income_total_ttm / assets_average", "cfo_assets_pct": "100 * cfo_ttm / assets_average", "equity_assets_pct": "100 * equity_total / assets"}


def same_column(base_folder=BASE, release="v17"):
    f = Fundamentals(release)
    BASE = base_folder
    base = pd.read_parquet(f"{BASE}/base_principal.parquet")
    wanted = list(dict.fromkeys(POPULATION_COLUMNS + ["reference_date", SIGNAL]))
    audited = pd.read_parquet(f"{BASE}/observacoes_auditadas.parquet", columns=wanted)
    population = audited[audited["formation_eligible"].fillna(False).astype(bool)].copy()
    available, equivalent, flags = base_treatment(f.release.root, Path(BASE))  # flags: the base's inconsistency marks by operand, as prepare passes them
    out = {}
    for column, expression in SAME.items():
        name = "kit_" + column
        rows = indicator_rows(f, Indicator(name, expression), Path(f"{BASE}/observacoes_auditadas.parquet"), available, equivalent, flags).to_pandas()
        b, p = add_indicator(base, name, rows), add_indicator(population, name, rows)
        w = winsor_on_population(b, name, p, flags=name)
        out[column] = {"linhas": len(b), "max_diferenca": float((b[name] - b[column]).abs().max()), "sem_par": int((b[name].isna() != b[column].isna()).sum()),
                       "max_diferenca_winsor": float((w - b[column + "_winsor"]).abs().max()), "sem_par_winsor": int((w.isna() != b[column + "_winsor"].isna()).sum())}
    return out


def family():
    official = pd.read_csv(OFFICIAL)
    name = "reproducao_v17"
    folder = Path(STUDIES) / name
    if folder.exists():
        shutil.rmtree(folder)
    new_study(name)
    hypotheses = []
    for r in official.itertuples():
        h = {"hipotese": r.hipotese, "conjunto": r.conjunto, "modelo": r.modelo, "variavel": r.variavel}
        if r.conjunto == "mercado":
            other = "bm_pl_total_winsor" if r.variavel == "ln_bm_winsor" else r.variavel
            h["robustez"] = [{"variante": "base", "conjunto": "mercado_anterior", "variavel": other}]
        hypotheses.append(h)
    declaration = {"nome": name, "release": "v17", "base": BASE, "configuracao": "examples/estimate_v17.json", "amostra": "desde_2012", "replicas": 19, "indicadores": {}, "conjuntos": {}, "familia": hypotheses}
    (folder / "estudo.json").write_text(json.dumps(declaration, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    (folder / "ESPECIFICACAO.md").write_text("# Reprodução da família da v17 pelo kit\n", encoding="utf8")
    prepare(folder)
    estimate(folder)
    read = read_family(folder)
    joined = official.merge(read, on="hipotese", suffixes=("", "_kit"))
    return {"hipoteses": len(joined), "max_diferenca_coef": float((joined.coef - joined.coef_kit).abs().max()), "max_diferenca_t": float((joined.t - joined.t_kit).abs().max()),
            "max_diferenca_p_bh": float((joined.p_bh - joined.p_bh_kit).abs().max()), "max_diferenca_coef_bruta": float((joined.coef_bruta - joined.coef_bruta_kit).abs().max()),
            "leituras_iguais": int(joined.leitura.eq(joined.leitura_kit).sum()), "leituras_kit": dict(zip(read.hipotese, read.leitura)), "n_iguais": int(joined.n.eq(joined.n_kit).sum())}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--release", default="v17")
    parser.add_argument("--saida", type=Path, default=O / "conferencia_kit.json")
    parser.add_argument("--so-colunas", dest="so_colunas", action="store_true")
    args = parser.parse_args(argv)
    other = (args.base, args.release) != (BASE, "v17")  # the default output stays byte for byte the versioned one
    result = ({"base": args.base, "release": args.release} if other else {}) | {"mesma_coluna": same_column(args.base, args.release)}
    print(json.dumps(result, ensure_ascii=False), flush=True)
    columns = all(x["max_diferenca"] < TOLERANCE and not x["sem_par"] and x["max_diferenca_winsor"] < TOLERANCE and not x["sem_par_winsor"] for x in result["mesma_coluna"].values())
    if args.so_colunas:
        result["tudo_ok"] = columns
    else:
        result["familia"] = family()
        fam = result["familia"]
        result["tudo_ok"] = columns and fam["hipoteses"] == 8 and fam["max_diferenca_coef"] < TOLERANCE and fam["max_diferenca_p_bh"] < TOLERANCE and fam["leituras_iguais"] == 8 and fam["n_iguais"] == 8
    args.saida.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False), flush=True)
    if not result["tudo_ok"]:
        raise SystemExit("o kit não reproduz a v17")


if __name__ == "__main__":
    main()
