"""Comparador da rodada contábil v13 contra a v12: cada célula diferente do painel largo reintegrado com a causa lida das trilhas.

Executar da raiz, depois de rodar_v13.sh e fora de qualquer rodada pesada:
    python data/audits/v13_20261018/comparar_v13_v12.py [pit|restated ...] [--b <pasta da rodada v13>]
A: painel v12 (data/audits/v12_20261016/<rodada>/reintegrado, a cópia conferida da rodada de 17/10). B: painel v13
(C:/motor_execucoes/v13_20261018/<rodada>/reintegrado, ou a cópia do projeto com --b). Causas de causas_v13.py, as mesmas do piloto
(controles_v9, metadados_v5, waiver, waiver_rota_exposta, waiver_adiada, invariancia_dfc, derivada, ano_anterior) e politica para as
colunas de identificação das políticas. As trilhas são lidas uma companhia por vez, com um vigia que interrompe o script com menos de
4 GB livres (a lição dos 19 GB do comparador da v12). "outra" tem de ser zero.
Saídas nesta pasta: comparacao_v13_v12.json e diferencas_v13_v12_<rodada>.csv.
"""
import argparse
import importlib.util
import json
import os
import threading
from pathlib import Path

import polars as pl
import psutil

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("causas_v13", HERE / "causas_v13.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
A_ROOT = ROOT / "data/audits/v12_20261016"
FLOOR_GB = 4.0
MODEL = ["net_income_total_ttm", "roa_ttm", "assets_average", "assets", "equity", "cfo_ttm", "cfo_assets_ttm", "revenue_ytd_yoy_same_doc",
         "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "asset_turnover_ttm"]


def watchdog():
    while True:
        if psutil.virtual_memory().available / 2**30 < FLOOR_GB:
            print(f"memória livre abaixo de {FLOOR_GB} GB: interrompendo", flush=True)
            os._exit(3)
        threading.Event().wait(1.0)


def compare(run, b_root, refs):
    a_dir, b_dir = A_ROOT / run / "reintegrado", b_root / run / "reintegrado"
    a, b = pl.read_parquet(a_dir / "analytical_wide.parquet"), pl.read_parquet(b_dir / "analytical_wide.parquet")
    only_a, only_b = a.join(b, on=C.KEYS, how="anti").height, b.join(a, on=C.KEYS, how="anti").height
    d = C.classify(C.differences(a, b), a_dir / "analytical_long.parquet", b_dir / "analytical_long.parquet", refs)
    d.sort("company_id", "reference_date", "variable").write_csv(HERE / f"diferencas_v13_v12_{run}.csv")
    v = d.filter(pl.col("causa") != "politica")
    model = v.filter(pl.col("variable").is_in(MODEL))
    return {"linhas_A": a.height, "linhas_B": b.height, "observacoes_so_em_A": only_a, "observacoes_so_em_B": only_b,
            "celulas_de_politica": d.height - v.height, "celulas_de_variavel": v.height,
            "por_sentido": dict(v.group_by("sentido").len().sort("sentido").iter_rows()),
            "por_causa": dict(v.group_by("causa").len().sort("len", descending=True).iter_rows()),
            "variaveis_dos_modelos": {f"{x}|{s}": n for x, s, n in model.group_by("variable", "sentido").len().sort("variable", "sentido").iter_rows()},
            "companhias": v["company_id"].n_unique(), "outra": v.filter(pl.col("causa") == "outra").height,
            "outras": v.filter(pl.col("causa") == "outra").head(30).to_dicts()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*", default=["pit", "restated"])
    ap.add_argument("--b", default="C:/motor_execucoes/v13_20261018")
    args = ap.parse_args()
    threading.Thread(target=watchdog, daemon=True).start()
    refs = C.references()
    out = HERE / "comparacao_v13_v12.json"
    record = json.loads(out.read_text("utf8")) if out.exists() else {}
    for run in args.runs:
        record[run] = compare(run, Path(args.b), refs)
        out.write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf8")
        print(run, json.dumps({k: v for k, v in record[run].items() if k != "outras"}, ensure_ascii=False, indent=1, default=str), flush=True)
    if any(record[r]["outra"] for r in args.runs):
        raise SystemExit("diferença sem causa")


if __name__ == "__main__":
    main()
