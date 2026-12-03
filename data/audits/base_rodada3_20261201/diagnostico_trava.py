"""Diagnóstico, só leitura, das duas reprovações da trava (passo 8) que não são de esquema, para conferir caso a caso antes de escrever exceção nominal:

- limites: os limites w25 de asset_turnover que mudaram mais de 10% (trava/limites_acima_de_10pct.csv). Para cada data, as observações de A e de B da população da
  winsorização (observacoes_auditadas, admissíveis, formation_eligible quando a coluna existe) ordenadas pelo giro do ativo: as mais baixas, o quantil 2,5% recalculado (que
  tem de bater com o limite gravado) e as linhas cujo giro ou admissibilidade mudou entre A e B, com as células classificadas da formação B na linha;
- cenário: as linhas de base_principal cuja marca ttm_rotas_divergentes mudou entre A e B, se estão na amostra do cenário sem_ttm_rotas_divergentes e a diferença das camadas
  (diferencas_camadas.csv) que explica a mudança.

Executar da raiz, depois de trava.py: python data/audits/base_rodada3_20261201/diagnostico_trava.py. Escreve só em trava/diagnostico/ (apagada e refeita a cada execução).
"""
import json
import shutil

import polars as pl

from comum import FORMATION, KEY, LAYERS, O, OLD_BASE, RUN_BASE, write_json

B = RUN_BASE / "resultado"
OUT = O / "trava" / "diagnostico"
VAR, SUFFIX, LIMITS = "asset_turnover", "_winsor_w25", "limites_winsorizacao_w25.parquet"
LO = 0.025
MARK = "ttm_rotas_divergentes"
BOTTOM = 8


def day(c: str) -> pl.Expr:
    return pl.col(c).cast(pl.String).str.slice(0, 10)


def population(folder) -> pl.DataFrame:
    path = folder / "observacoes_auditadas.parquet"
    cols = pl.read_parquet_schema(path)
    date = "signal_date" if "signal_date" in cols else "formation_date"
    want = [c for c in ("company_id", "formation_date", "reference_date", date, VAR, VAR + "_known_at_signal", VAR + "_components_consistent", VAR + "_mixed_scope",
                        "formation_eligible") if c in cols]
    f = pl.read_parquet(path, columns=list(dict.fromkeys(want)))
    ok = pl.col(VAR).cast(pl.Float64).is_finite().fill_null(False)
    for s in ("_known_at_signal", "_components_consistent"):
        if VAR + s in f.columns:
            ok = ok & pl.col(VAR + s).eq(True).fill_null(False)
    if VAR + "_mixed_scope" in f.columns:
        ok = ok & ~pl.col(VAR + "_mixed_scope").eq(True).fill_null(False)
    eligible = pl.col("formation_eligible").eq(True).fill_null(False) if "formation_eligible" in f.columns else pl.lit(True)
    return f.select(pl.col("company_id"), day("formation_date").alias("formation_date"), day(date).alias("signal_date"),
                    day("reference_date").alias("reference_date") if "reference_date" in f.columns else pl.lit(None, pl.String).alias("reference_date"),
                    pl.col(VAR).cast(pl.Float64).alias("valor"), ok.alias("admissivel"), eligible.alias("elegivel"))


def limits_part(cells: pl.DataFrame) -> dict:
    over = pl.read_csv(O / "trava/limites_acima_de_10pct.csv", infer_schema_length=0)
    date_col = "signal_date" if "signal_date" in over.columns else "formation_date"
    over = over.filter(pl.col("variable") == VAR) if "variable" in over.columns else over
    dates = sorted(set(over[date_col].str.slice(0, 10).to_list()))
    pa, pb = population(OLD_BASE), population(B)
    la = pl.read_parquet(OLD_BASE / LIMITS).filter(pl.col("variable") == VAR).with_columns(day("signal_date").alias("signal_date"))
    lb = pl.read_parquet(B / LIMITS).filter(pl.col("variable") == VAR).with_columns(day("signal_date").alias("signal_date"))
    summary, bottoms, changed = [], [], []
    for d in dates:
        row = {"signal_date": d}
        for name, p, lim in (("A", pa, la), ("B", pb, lb)):
            v = p.filter((pl.col("signal_date") == d) & pl.col("admissivel") & pl.col("elegivel")).sort("valor")
            q = v["valor"].to_pandas().quantile(LO) if v.height else None
            stored = lim.filter(pl.col("signal_date") == d)
            row |= {f"n_{name}": v.height, f"quantil_recalculado_{name}": q, f"limite_gravado_{name}": stored["lower"][0] if stored.height else None,
                    f"n_gravado_{name}": stored["n"][0] if stored.height and "n" in stored.columns else None}
            bottoms.append(v.head(BOTTOM).with_columns(pl.lit(name).alias("base"), pl.lit(d).alias("data"), pl.int_range(1, pl.len() + 1).alias("posicao")))
        a = pa.filter(pl.col("signal_date") == d)
        b = pb.filter(pl.col("signal_date") == d)
        j = a.join(b, on=["company_id", "formation_date"], how="full", suffix="_B", coalesce=True)
        diff = j.filter(pl.col("valor").ne_missing(pl.col("valor_B")) | pl.col("admissivel").ne_missing(pl.col("admissivel_B"))
                        | pl.col("elegivel").ne_missing(pl.col("elegivel_B")))
        row["linhas_que_mudaram"] = diff.height
        changed.append(diff.with_columns(pl.lit(d).alias("data")))
        summary.append(row)
    changed = pl.concat(changed, how="diagonal_relaxed") if changed else pl.DataFrame()
    if changed.height and cells.height:
        by_row = (cells.group_by("company_id", "formation_date")
                  .agg(pl.concat_str(pl.col("coluna").fill_null("?"), pl.lit(":"), pl.col("classe").fill_null("?"), pl.lit(":"), pl.col("regra").fill_null("-"))
                       .unique().sort().str.join("; ").alias("celulas_da_formacao")))
        changed = changed.join(by_row, on=["company_id", "formation_date"], how="left")
    bottoms = pl.concat(bottoms, how="diagonal_relaxed")
    pl.DataFrame(summary).write_csv(OUT / "limites_resumo.csv")
    bottoms.write_csv(OUT / "limites_mais_baixos.csv")
    changed.write_csv(OUT / "limites_linhas_que_mudaram.csv")
    return {"datas": summary, "linhas_que_mudaram": changed.height}


def scenario_part(layers: pl.DataFrame) -> dict:
    def read(folder):
        cols = pl.read_parquet_schema(folder / "base_principal.parquet")
        want = [c for c in ("company_id", "formation_date", "reference_date", MARK, "included_main") if c in cols]
        return pl.read_parquet(folder / "base_principal.parquet", columns=want).with_columns(day("formation_date").alias("formation_date"),
                                                                                             pl.col(MARK).cast(pl.String).str.to_lowercase().alias(MARK))
    a, b = read(OLD_BASE), read(B)
    j = a.join(b, on=["company_id", "formation_date"], how="full", suffix="_B", coalesce=True)
    flip = j.filter(pl.col(MARK).ne_missing(pl.col(MARK + "_B")))
    scen = {}
    for name, folder in (("A", OLD_BASE), ("B", B)):
        s = pl.read_parquet(folder / "sensibilidade.parquet")
        scen[name] = s.filter(pl.col("scenario").cast(pl.String).is_in(["main", "sem_" + MARK])).to_dicts()
    mark_rows = layers.filter(pl.any_horizontal([pl.col(c).cast(pl.String).str.contains(MARK, literal=True).fill_null(False) for c in layers.columns]))
    mark_rows = mark_rows.with_columns(day("formation_date").alias("formation_date")) if "formation_date" in mark_rows.columns else mark_rows
    if "formation_date" in mark_rows.columns:
        flip = flip.join(mark_rows.group_by("company_id", "formation_date").agg(
            pl.concat_str(pl.col("camada"), pl.lit(":"), pl.col("classe").fill_null("?"), pl.lit(":"), pl.col("regra").fill_null("-"), pl.lit(" "),
                          pl.col("antes").fill_null("NA"), pl.lit("->"), pl.col("depois").fill_null("NA")).unique().sort().str.join("; ").alias("diferenca_das_camadas")),
            on=["company_id", "formation_date"], how="left")
    flip.write_csv(OUT / "cenario_marca_mudou.csv")
    mark_rows.write_csv(OUT / "cenario_diferencas_camadas_da_marca.csv")
    counts = {f"{x}->{y}": n for x, y, n in flip.group_by(MARK, MARK + "_B").len().iter_rows()}
    explained = int(flip["diferenca_das_camadas"].is_not_null().sum()) if "diferenca_das_camadas" in flip.columns else None
    return {"linhas_com_marca_mudada": flip.height, "por_sentido": counts, "com_diferenca_das_camadas": explained, "cenarios": scen,
            "diferencas_das_camadas_da_marca": mark_rows.height}


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    cells_path = O / "formacao/celulas_B.csv"
    cells = pl.read_csv(cells_path, infer_schema_length=0) if cells_path.exists() else pl.DataFrame()
    if cells.height:
        cells = cells.with_columns(day("formation_date").alias("formation_date"))
    layers = pl.read_csv(LAYERS / "diferencas_camadas.csv", infer_schema_length=0)
    res = {"formacao_B": str(FORMATION / "B"), "chave": KEY, "limites": limits_part(cells), "cenario": scenario_part(layers)}
    write_json(OUT / "diagnostico.json", res)
    print(json.dumps(res, ensure_ascii=False, default=str)[:8000])


if __name__ == "__main__":
    main()
