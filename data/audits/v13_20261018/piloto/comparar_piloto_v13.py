"""Comparações do piloto da v13 (rodar_piloto_v13.sh). Executar da raiz: python data/audits/v13_20261018/piloto/comparar_piloto_v13.py

1. A contra A0 (código novo contra o código de a721174, insumos da v12): todas as tabelas Parquet da regeneração do PIT iguais.
2. B contra A, no painel largo da regeneração (PIT e reapresentado): cada célula diferente, com o sentido (NA -> valor, valor -> NA,
   valor alterado) e a causa lida das trilhas (causas_v13.py; "outra" faz o script falhar), em diferencas_B_contra_A_<rodada>.csv; e os
   valores esperados dos casos da revisão (diagnósticos de 18/10,
   reconstruídos por simulação do motor), conferidos no PIT: o valor tem de aparecer em B numa data de referência em que A era NA.
Saída: comparacao_piloto_v13.json.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
EXEC = Path("C:/motor_execucoes/v13_piloto")
_spec = importlib.util.spec_from_file_location("comparar_piloto_v12", ROOT / "data/audits/v12_20261016/piloto/comparar_piloto.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
_spec = importlib.util.spec_from_file_location("causas_v13", HERE.parent / "causas_v13.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
KEYS = ["company_id", "reference_date"]
# (company, variable, expected values, case)
EXPECTED = [
    ("BR_CVM_024953", "cfo_ttm", [298742000, 328876000, 355207000, 418381000, 434541000, 443101000, 418423000, 427565000, 556060000], "Allpark: DFC direto no DFP e indireto nos ITRs"),
    ("BR_CVM_025640", "cfo_ttm", [-225859000, 1416067000, 2721557000], "Auren: DFC direto no DFP consolidado"),
    ("BR_CVM_017329", "cfo_ttm", [4361421000], "Engie 12/2023: operando reapresentado anterior aos usados (waiver)"),
    ("BR_CVM_017892", "net_income_total_ttm", [414819000], "Santos Brasil 12/2023: waiver"),
    ("BR_CVM_020036", "net_income_total_ttm", [56939000], "BrasilAgro 06/2023: sinal do IR/CS no ITR 115809"),
    ("BR_CVM_025496", "net_income_total_ttm", [346102000], "Jalles 03/2022: início das janelas anuais"),
    ("BR_CVM_025780", "net_income_total_ttm", [628092000, 817049000], "PetroRecôncavo 09 e 12/2022: 3.09 marcador zero"),
    ("BR_CVM_021881", "assets_average", [9158523500], "Fleury: equação do balanço pelo código vigente"),
    ("BR_CVM_025763", "assets_average", [939842000], "Vittia: equação do balanço pelo código vigente"),
    ("BR_CVM_024228", "revenue_ytd_yoy_same_doc", [12262939000 / 11249647000 - 1], "Camil 06/2025: fim da janela comparativa do DFP 147180"),
]


def wide(label, run):
    return pl.read_parquet(EXEC / f"{run}_{label}" / "regeneracao" / "analytical_wide.parquet")


def differences(a, b):
    if a.columns != b.columns:
        extra = set(a.columns) ^ set(b.columns)
        raise SystemExit(f"colunas diferentes entre A e B: {sorted(extra)}")
    j = a.join(b, on=KEYS, how="full", suffix="__b", coalesce=True)
    rows = []
    for c in [c for c in a.columns if c not in KEYS]:
        x, y = pl.col(c), pl.col(c + "__b")
        dtype = a.schema[c]
        diff = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
        if dtype in (pl.Float64, pl.Float32):
            diff = diff & ~((x - y).abs() <= 1e-9 * (1 + x.abs())).fill_null(False)
        hit = j.filter(diff).select(KEYS + [pl.col(c).cast(pl.String).alias("a"), pl.col(c + "__b").cast(pl.String).alias("b")])
        if hit.height:
            rows.append(hit.with_columns(pl.lit(c).alias("variable")))
    if not rows:
        return pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "a": pl.String, "b": pl.String, "variable": pl.String, "sentido": pl.String})
    d = pl.concat(rows, how="vertical_relaxed")
    return d.with_columns(pl.when(pl.col("a").is_null()).then(pl.lit("na_para_valor")).when(pl.col("b").is_null()).then(pl.lit("valor_para_na"))
                          .otherwise(pl.lit("valor_alterado")).alias("sentido"))


def expected(a, b):
    out = []
    for company, variable, values, case in EXPECTED:
        j = a.filter(pl.col("company_id") == company).select(KEYS + [variable]).join(
            b.filter(pl.col("company_id") == company).select(KEYS + [variable]), on=KEYS, suffix="_b")
        for v in values:
            hit = j.filter((pl.col(variable + "_b") - v).abs() <= (0.5 if abs(v) > 1 else 1e-6))
            out.append({"caso": case, "company_id": company, "variable": variable, "esperado": v,
                        "datas_B": hit["reference_date"].cast(pl.String).to_list(),
                        "A_nessas_datas": [None if x is None else float(x) for x in hit[variable].to_list()],
                        "ok": bool(hit.height) and hit[variable].is_null().all()})
    return out


REFS = None


def main():
    global REFS
    REFS = C.references()
    result = {"A_contra_A0_pit": P.same_tables(EXEC / "pit_A0" / "regeneracao", EXEC / "pit_A" / "regeneracao")}
    for run in ("pit", "restated"):
        a, b = wide("A", run), wide("B", run)
        d = C.classify(C.differences(a, b), EXEC / f"{run}_A/regeneracao/analytical_long.parquet", EXEC / f"{run}_B/regeneracao/analytical_long.parquet", REFS)
        d.sort("variable", "company_id", "reference_date").write_csv(HERE / f"diferencas_B_contra_A_{run}.csv")
        core = d.filter(pl.col("variable").is_in(["cfo_ttm", "net_income_total_ttm", "roa_ttm", "assets_average", "revenue_ttm", "ebit_ttm",
                                                 "revenue_ytd_yoy_same_doc", "cfo_assets_ttm", "asset_turnover_ttm"]))
        result[run] = {"celulas_diferentes": d.height, "outra": d.filter(pl.col("causa") == "outra").height,
                       "por_causa": dict(d.group_by("causa").len().sort("len", descending=True).iter_rows()),
                       "por_variavel_e_sentido": {f"{v}|{s}": n for v, s, n in d.group_by("variable", "sentido").len().sort("variable", "sentido").iter_rows()},
                       "nucleo_por_companhia": {f"{c}|{v}|{s}": n for c, v, s, n in core.group_by("company_id", "variable", "sentido").len().sort("company_id", "variable", "sentido").iter_rows()}}
        if run == "pit":
            result["esperados"] = expected(a, b)
    (HERE / "comparacao_piloto_v13.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({"A_contra_A0": result["A_contra_A0_pit"]["iguais"], "esperados_ok": [(e["caso"], e["esperado"], e["ok"], e["datas_B"]) for e in result["esperados"]],
                      "pit": {k: result["pit"][k] for k in ("celulas_diferentes", "outra", "por_causa")},
                      "restated": {k: result["restated"][k] for k in ("celulas_diferentes", "outra", "por_causa")}}, ensure_ascii=False, indent=1))
    if result["pit"]["outra"] or result["restated"]["outra"] or not all(e["ok"] for e in result["esperados"]) or not result["A_contra_A0_pit"]["iguais"]:
        raise SystemExit("piloto: diferença sem causa, valor esperado ausente ou A diferente de A0")


if __name__ == "__main__":
    main()
