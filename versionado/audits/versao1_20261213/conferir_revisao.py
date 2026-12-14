"""Conferências pedidas pela revisão independente do PR 89 (14/12/2026), só leitura, sobre a rodada preparada com --versao1.

Uso, com MARKETDATA_ROOT na pasta do projeto, pelo `python -m marketdata conferir`:
    python versionado/audits/versao1_20261213/conferir_revisao.py <rotulo> <rotulo_anterior> <pasta de saída>

Grava na pasta de saída:
- celesc_3t21.json (condição 2): por que a versão 1 do ITR 3T21 da Celesc (002461, documento 110029) não está na lista PIT da rodada anterior.
  A conferência aplica a seleção de versões da v15.1 (substituída antes da primeira formação; trimestre provado errado pela versão seguinte)
  às versões do documento, na lista reapresentada da rodada anterior, com as linhas de resultado liberadas.
- escala_vizinhos.csv e escala_vizinhos.json (condição 4): para cada versão que entrou com a escala da guardada (escala_corrigida no
  preparo.json), o ativo total em reais da versão nova (já com a escala corrigida) e o dos documentos vizinhos da mesma companhia (trimestre
  anterior e seguinte), lidos das versões guardadas. A razão fora de 1/5 a 5 marca o caso.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from marketdata.live import update, versao1
from marketdata.sources.cvm import version_selection as vs
from marketdata.utils.paths import project_root

CELESC = ("BR_CVM_002461", "ITR", "2021-09-30")


def _assets(frame: pl.DataFrame) -> pl.DataFrame:
    """Ativo total do período atual (conta 1, ÚLTIMO, fim na referência), consolidado quando houver, em reais."""
    rows = frame.filter((pl.col("statement_type") == "BPA") & (pl.col("account_code") == "1") & (pl.col("exercise_order") == "ÚLTIMO")
                        & (pl.col("end_date").cast(pl.String).str.slice(0, 10) == pl.col("reference_date").cast(pl.String).str.slice(0, 10)))
    rows = rows.with_columns(pl.col("consolidated").cast(pl.String).str.to_lowercase().eq("true").alias("_con"),
                             pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("reference_date"),
                             pl.col("document_id").cast(pl.String), pl.col("analytic_value").cast(pl.Float64))
    return (rows.sort("_con", descending=True).group_by("document_id", maintain_order=True)
            .agg(pl.col("company_id").first(), pl.col("document_type").first(), pl.col("reference_date").first(), pl.col("_con").first().alias("consolidado"),
                 pl.col("analytic_value").first().alias("ativo")))


def main():
    label, after, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    root = project_root()
    run, earlier = update.Run(label, root), update.Run(after, root)
    receipt = json.loads((run.work / "preparo.json").read_text("utf8"))
    rule = json.loads((root / versao1.RULE).read_text("utf8"))
    released = update.released_paths(root)

    # condição 2: Celesc 3T21
    restated = pl.read_parquet(json.loads(earlier.config("run_restated").read_text("utf8"))["documents"])
    pit = pl.read_parquet(json.loads(earlier.config("run_pit").read_text("utf8"))["documents"], columns=["document_key"])
    company, kind, ref = CELESC
    docs = (restated.filter((pl.col("company_id") == company) & (pl.col("document_type") == kind))
            .select("document_key", "company_id", "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                    pl.col("filing_version").cast(pl.Int64), pl.col("filing_date").cast(pl.String).str.slice(0, 10)))
    versions = docs.filter(pl.col("reference_date") == ref).sort("filing_version")
    stored = versao1.stored_rows(released, [company])
    lines = versao1.income_lines(stored)
    last = max(docs["filing_date"].to_list())
    calendar = vs.formation_calendar(rule["inicio_formacoes"], (date.fromisoformat(last) + timedelta(days=366)).isoformat())
    superseded = vs.superseded_before_first_formation(docs, calendar)
    candidates = versions["document_key"].to_list()[:-1]
    errors = vs.self_evident_quarter_errors(docs, lines, candidates) if candidates else pl.DataFrame()
    celesc = {"versoes": versions.with_columns(pl.col("document_key").is_in(pit["document_key"].implode()).alias("na_pit")).to_dicts(),
              "substituidas_antes_da_formacao": superseded.filter(pl.col("document_key").is_in(candidates)).to_dicts(),
              "trimestre_provado_errado": errors.to_dicts() if errors.height else [],
              "linhas_de_resultado_lidas": lines.filter(pl.col("document_key").is_in(versions["document_key"].implode())).height}
    (out / "celesc_3t21.json").write_text(json.dumps(celesc, ensure_ascii=False, indent=1, default=str), encoding="utf8")

    # condição 4: ativo total das versões com escala corrigida contra os documentos vizinhos
    corrected = {d: o for d, o in receipt["por_versao"].items() if o.get("escala_corrigida")}
    new = pl.concat([pl.read_parquet(p) for p in sorted((run.work / "versao1_liberado" / "accounting_released").glob("*.parquet"))], how="diagonal_relaxed")
    new_assets = _assets(new.filter(pl.col("document_id").cast(pl.String).is_in(sorted(corrected))))
    companies = sorted(new_assets["company_id"].unique().to_list())
    neighbors = _assets(versao1.stored_rows(released, companies).filter(~pl.col("document_id").is_in(sorted(corrected))))
    rows = []
    for r in new_assets.iter_rows(named=True):
        same = neighbors.filter((pl.col("company_id") == r["company_id"]) & (pl.col("consolidado") == r["consolidado"]))
        before = same.filter(pl.col("reference_date") < r["reference_date"]).sort("reference_date").tail(1)
        after_ = same.filter(pl.col("reference_date") > r["reference_date"]).sort("reference_date").head(1)
        row = {"document_id": r["document_id"], "documento": corrected[r["document_id"]]["documento"], "consolidado": r["consolidado"], "ativo_v1": r["ativo"]}
        for name, n in (("anterior", before), ("seguinte", after_)):
            row[f"referencia_{name}"] = n["reference_date"][0] if n.height else None
            row[f"ativo_{name}"] = n["ativo"][0] if n.height else None
            row[f"razao_{name}"] = r["ativo"] / n["ativo"][0] if n.height and n["ativo"][0] and r["ativo"] is not None else None
        ratios = [row[k] for k in ("razao_anterior", "razao_seguinte") if row[k] is not None]
        row["fora_de_1_5_a_5"] = bool(ratios) and any(x < 0.2 or x > 5 for x in ratios)
        row["sem_vizinho"] = not ratios
        rows.append(row)
    frame = pl.DataFrame(rows)
    frame.write_csv(out / "escala_vizinhos.csv")
    summary = {"versoes_com_escala_corrigida": len(corrected), "com_ativo": frame.height, "fora_de_1_5_a_5": frame.filter(pl.col("fora_de_1_5_a_5"))["document_id"].to_list(),
               "sem_vizinho": frame.filter(pl.col("sem_vizinho"))["document_id"].to_list(),
               "sem_ativo": sorted(set(corrected) - set(frame["document_id"].to_list()))}
    (out / "escala_vizinhos.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({"celesc": {k: (len(v) if isinstance(v, list) else v) for k, v in celesc.items()}, "escala": summary}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
