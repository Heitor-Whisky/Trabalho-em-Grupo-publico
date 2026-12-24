"""B10: as janelas da v17 que já estão na B3 e que o passo dos retornos novos refaz pela fórmula do dia-ex decidida em B4.

Monta as correções com o código da cadeia (marketdata.cadeia_base.retornos.build), aplica as refeitas com o código da formação
(formation_panel.apply_return_corrections) e separa a causa de cada diferença: a fórmula, ou um provento que a série da v17 não tinha.
A causa sai da própria série canônica: com os mesmos fechamentos e proventos na fórmula antiga, o retorno tem de ser o da v17.
Grava janelas_refeitas.csv, janelas_sem_conta.csv e resumo.json. Só lê.
Uso: python refazer.py <series_b3.parquet> <pasta de saída>
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from marketdata.cadeia_base import retornos  # noqa: E402
from marketdata.cadeia_base.comum import KEY  # noqa: E402
from marketdata.services.formation_panel import B3_SOURCE, PRIMARY_SOURCE, apply_return_corrections, load_return_corrections  # noqa: E402

FORMATION = ROOT / "versionado/audits/formacao_v17_20261030"
SAME = 1e-6


def old_formula(windows: pl.DataFrame, bars: pl.DataFrame) -> pl.DataFrame:
    """KEY, ``na_formula_antiga`` (o retorno dos fechamentos e proventos da série canônica por P / (P anterior × razão − D)) e os dias-ex da janela."""
    before = pl.col("close").shift(1).over("provider_symbol")
    b = bars.sort("provider_symbol", "date").with_columns(before.alias("_p"))
    b = b.with_columns((pl.col("close") * pl.col("share_ratio") / (pl.col("_p") - pl.col("cash_per_share"))).alias("_g"),
                       (pl.col("cash_per_share") / pl.col("_p")).alias("_d"))
    j = windows.with_columns(pl.col("provider_symbol").str.replace(r"\.SA$", ".B3").alias("_s")).select(*KEY, "_s", "entry", "exit").join(
        b, left_on="_s", right_on="provider_symbol", how="inner").filter((pl.col("date") > pl.col("entry")) & (pl.col("date") <= pl.col("exit")))
    paid = pl.col("_d") > 0
    return j.group_by(KEY).agg((pl.col("_g").product() - 1).alias("na_formula_antiga"),
                               pl.format("{}: provento {}%, pregão {}%", "date", (pl.col("_d") * 100).round(2), ((pl.col("close") * pl.col("share_ratio") / pl.col("_p") - 1) * 100).round(2))
                               .filter(paid).sort_by(pl.col("date").filter(paid)).str.join("; ").alias("dias_ex"))


def main(series: Path, out: Path) -> None:
    text = lambda p: pl.read_csv(ROOT / p, infer_schema=False)
    bars = retornos.load_bars([series], text("versionado/live/parcelas_b3/parcelas_iguais.csv"))
    windows = pl.read_parquet(FORMATION / "resultado/retornos_formacao.parquet").filter(pl.col("horizon_months") == 3)
    r = retornos.build(windows, load_return_corrections(FORMATION / "correcoes_retorno_v17.parquet"), text("versionado/live/deslistagem/registro_deslistagem.csv"), bars)
    again = r["refeitas"]
    was = windows.select(*KEY, pl.col("return_yahoo_adj").alias("na_v17"), pl.col("return_original").alias("no_yahoo"), "return_correction_type")
    t = (again.select(*KEY, "provider_symbol", "entry", "exit", pl.col("return").alias("refeito")).join(was, on=KEY).join(old_formula(again, bars), on=KEY, how="left")
         .with_columns((pl.col("refeito") - pl.col("na_v17")).alias("diferenca"), (pl.col("na_formula_antiga") - pl.col("na_v17")).abs().alias("_resto"))
         .with_columns(pl.when(pl.col("_resto") <= SAME).then(pl.lit("formula")).otherwise(pl.lit("provento_ou_preco")).alias("causa"))
         .drop("_resto").sort(pl.col("diferenca").abs(), descending=True))

    # a formação aplica as refeitas sobre o retorno do provedor: a corrigida na v17 volta antes ao original dela
    corrected = pl.col("return_correction_type") == "b3_series"
    raw = windows.join(again.select(KEY), on=KEY, how="semi")
    raw = raw.with_columns(*[pl.when(corrected).then(pl.col(n + "_original")).otherwise(pl.col(n)).alias(n) for n in ("entry_adjusted", "exit_adjusted")],
                           pl.when(corrected).then(pl.col("return_original")).otherwise(pl.col("return_yahoo_adj")).alias("return_yahoo_adj"),
                           *[pl.when(corrected).then(pl.lit(PRIMARY_SOURCE)).otherwise(pl.col(n)).alias(n) for n in ("entry_price_source", "exit_price_source")])
    raw = raw.drop([n for n in raw.columns if n.startswith("return_correction") or n.endswith("_original") or n in ("return_suspension", "return_to_last_trade", "last_trade_date")])
    done = apply_return_corrections(raw, again).select(*KEY, "return_yahoo_adj", "entry_price_source").join(t.select(*KEY, "refeito"), on=KEY)
    applied = done.filter(((pl.col("return_yahoo_adj") - pl.col("refeito")).abs() <= 1e-12) & (pl.col("entry_price_source") == B3_SOURCE)).height

    out.mkdir(parents=True, exist_ok=True)
    t.write_csv(out / "janelas_refeitas.csv")
    r["formula_antiga"].write_csv(out / "janelas_sem_conta.csv")
    size = pl.col("diferenca").abs()
    found = {"refeitas": t.height, "aplicadas_pela_formacao": applied, "por_causa": dict(t.group_by("causa").len().sort("causa").iter_rows()),
             "corrigidas_antes": t.filter(pl.col("return_correction_type") == "b3_series").height,
             "acima_de": {str(x): t.filter(size > x).height for x in (0.001, 0.005, 0.01, 0.05)}, "sobem": t.filter(pl.col("diferenca") > 0).height,
             "sem_conta": dict(r["formula_antiga"].group_by("causa").len().iter_rows())}
    (out / "resumo.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps(found, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
