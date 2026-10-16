"""Base didática v4: metadados de linhagem das regressoras sobre o painel v10d.

Executar da raiz: python data/audits/didatico_v4_20261002/preparar_metadados.py
Depois: python -m marketdata prepare-estimation examples/prepare_didactic_panel_v4_on_v10d.json

O prepare-estimation lê um único arquivo de linhagem. As variáveis do motor vêm da linhagem PIT
da v10d; o crescimento em base única (<var>_ttm_yoy_single_basis) foi montado na entrega da v10d
e não tem linhagem própria. A regra de disponibilidade dele, linha a linha:
- valor igual (|dif| <= 1e-6, a mesma tolerância da entrega v10d) ao crescimento no corte
  (<var>_ttm_yoy, PIT): copia a linhagem PIT desse crescimento, porque o mesmo número já era
  conhecido no sinal;
- caso contrário: copia a linhagem reapresentada de <var>_ttm_yoy e define "conhecido no corte"
  como data de disponibilidade <= data do sinal da observação PIT (no modo reapresentado não há
  corte de observação, e a coluna vem nula).
Gera metadados_v10d.parquet (entrada do prepare-estimation), origem_metadados.parquet e resumo.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CONFIG = ROOT / "examples/prepare_didactic_panel_v4_on_v10d.json"
PANEL = ROOT / "data/exports/v10d_20261001/painel_fundamentos.parquet"
PIT = ROOT / "data/audits/v10d_20261001/pit_completo/reintegrado/analytical_long.parquet"
RESTATED = ROOT / "data/audits/v10d_20261001/restated_completo/reintegrado/analytical_long.parquet"
KEY = ["company_id", "reference_date"]
COLUMNS = KEY + ["variable", "value", "result_available_from", "result_known_at_observation_cutoff", "accepted_series_source_scopes",
                 "unit", "consolidated", "source_consolidated", "component_documents", "calculation_route", "reasons"]
SUFFIX, TOL = "_ttm_yoy_single_basis", 1e-6


def dependencies(feature):
    return [feature["source"]] + ([feature["denominator"]] if "denominator" in feature else []) + feature.get("dependencies", [])


def main():
    cfg = json.loads(CONFIG.read_text("utf8"))
    features = cfg["features"] + [f for _, patch in cfg["sensitivity_scenarios"] for f in patch.get("features", [])]
    needed = list(dict.fromkeys(v for f in features for v in dependencies(f)))
    derived = [v for v in needed if v.endswith(SUFFIX)]
    engine = [v for v in needed if not v.endswith(SUFFIX)]
    growth = [v[: -len(SUFFIX)] for v in derived]
    pit_names = engine + [g + "_ttm_yoy" for g in growth]
    # Uma leitura pesada por vez, filtrada por variável e em streaming.
    pit = pl.scan_parquet(PIT).filter(pl.col("variable").is_in(pit_names)).select(COLUMNS).collect(engine="streaming")
    restated = pl.scan_parquet(RESTATED).filter(pl.col("variable").is_in([g + "_ttm_yoy" for g in growth])).select(COLUMNS).collect(engine="streaming")
    panel = pl.read_parquet(PANEL, columns=KEY + ["knowledge_date"] + [c for g in growth for c in (g + SUFFIX, g + SUFFIX + "__basis", g + "_ttm_yoy")])
    rows, origin, summary = [pit.filter(pl.col("variable").is_in(engine))], [], {}
    for g in growth:
        sb, at_cutoff = g + SUFFIX, g + "_ttm_yoy"
        frame = panel.filter(pl.col(sb).is_not_null()).with_columns(
            (pl.col(at_cutoff).is_not_null() & ((pl.col(sb) - pl.col(at_cutoff)).abs() <= TOL)).alias("_equal"))
        from_pit = frame.filter("_equal").select(KEY + [sb]).join(
            pit.filter(pl.col("variable") == at_cutoff).drop("variable", "value"), on=KEY, how="left", validate="1:1")
        from_restated = frame.filter(~pl.col("_equal")).select(KEY + ["knowledge_date", sb]).join(
            restated.filter(pl.col("variable") == at_cutoff).rename({"value": "_restated_value"}).drop("variable"), on=KEY, how="left", validate="1:1")
        if from_pit["result_available_from"].null_count() or from_restated["result_available_from"].null_count():
            raise ValueError(f"{sb}: valor sem linhagem de origem")
        if from_restated.filter((pl.col("_restated_value") - pl.col(sb)).abs() > 1e-12).height:
            raise ValueError(f"{sb}: valor diverge da linhagem reapresentada")
        from_restated = from_restated.with_columns(
            (pl.col("result_available_from").str.slice(0, 10) <= pl.col("knowledge_date").str.slice(0, 10)).alias("result_known_at_observation_cutoff"))
        for part, source in [(from_pit, "linhagem_pit_no_corte"), (from_restated, "linhagem_reapresentada")]:
            meta = part.with_columns(pl.lit(sb).alias("variable"), pl.col(sb).alias("value")).select(COLUMNS)
            rows.append(meta)
            origin.append(meta.select(KEY + ["variable", "result_available_from", "result_known_at_observation_cutoff"]).with_columns(pl.lit(source).alias("origem")))
        known_restated = int(from_restated["result_known_at_observation_cutoff"].sum())
        summary[sb] = {"valores": frame.height, "igual_ao_crescimento_no_corte": from_pit.height,
                       "reapresentado_diferente_ou_sem_valor_no_corte": from_restated.height,
                       "reapresentado_com_crescimento_no_corte_diferente": int(frame.filter(~pl.col("_equal"))[at_cutoff].is_not_null().sum()),
                       "reapresentado_conhecido_no_sinal": known_restated}
    meta = pl.concat(rows, how="vertical")
    if meta.select(KEY + ["variable"]).is_duplicated().any():
        raise ValueError("Chave duplicada nos metadados")
    meta.write_parquet(O / "metadados_v10d.parquet", compression="zstd")
    pl.concat(origin).write_parquet(O / "origem_metadados.parquet", compression="zstd")
    (O / "resumo.json").write_text(json.dumps({"variaveis_do_motor": engine, "crescimentos_base_unica": summary, "tolerancia": TOL,
                                               "linhas": meta.height}, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1), meta.height)


if __name__ == "__main__":
    main()
