"""Marcas por linha da base v14 (inputs.row_flags): as da v12.4, mais três da avaliação dos gaps.

Executar da raiz, depois da formação v14 e da cópia da rodada v14: python data/audits/didatico_v14_20261019/montar_marcas_v14.py
As marcas da v12.4 (data/audits/didatico_v12_4_20261018/marcas_v12_4.csv) não mudam. Acrescenta, por linha da formação v14:
- historico_menor_que_um_ano: o papel escolhido tem menos de 365 dias de listagem na data de formação (occurrence_start, o início efetivo
  da formação) e passou pela regra de 6 meses da v14 (minimum_history_days); a regra da v13 exigia um ano;
- ativo_anterior_individual: o ativo médio da demonstração da linha usa o saldo individual do ano anterior (hipótese
  prior_year_balance_individual_scope do painel v14);
- contexto_restrito_superado: o lucro, o ROA ou o FCO da demonstração usam uma rota que uma linha restrita do mesmo período bloqueava
  na v13 (hipótese restricted_context_superseded).
As duas últimas vêm da trilha PIT v14 (data/audits/v14_20261019/pit/reintegrado/analytical_long.parquet), lida só nessas variáveis.
Saídas: marcas_v14.csv e resumo_marcas_v14.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V124 = ROOT / "data/audits/didatico_v12_4_20261018/marcas_v12_4.csv"
FORMATION = ROOT / "data/audits/formacao_v14_20261019/resultado/painel_formacao.parquet"
PIT = ROOT / "data/audits/v14_20261019/pit/reintegrado/analytical_long.parquet"
KEY = ["company_id", "formation_date"]


def main():
    marks = pl.read_csv(V124, infer_schema_length=0)
    f = pl.read_parquet(FORMATION, columns=KEY + ["reference_date", "occurrence_start", "selection_status"]).with_columns(
        pl.col("formation_date").cast(pl.Date), pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    f = f.with_columns(((pl.col("formation_date") - pl.col("occurrence_start").str.to_date()).dt.total_days() < 365)
                       .fill_null(False).__and__(pl.col("selection_status") == "selected").alias("historico_menor_que_um_ano"))
    lin = (pl.scan_parquet(PIT).filter(pl.col("variable").is_in(["assets_average", "roa_ttm", "net_income_total_ttm", "cfo_ttm", "cfo_assets_ttm"]))
           .select("company_id", "reference_date", "variable", "calculation_warnings").collect())
    has = lambda w: pl.col("calculation_warnings").list.contains(w)
    flags = lin.group_by("company_id", "reference_date").agg(
        (has("prior_year_balance_individual_scope") & (pl.col("variable") == "assets_average")).any().alias("ativo_anterior_individual"),
        has("restricted_context_superseded").any().alias("contexto_restrito_superado"))
    f = f.join(flags, on=["company_id", "reference_date"], how="left").with_columns(
        pl.col("ativo_anterior_individual").fill_null(False), pl.col("contexto_restrito_superado").fill_null(False))
    new = f.select(KEY + ["historico_menor_que_um_ano", "ativo_anterior_individual", "contexto_restrito_superado"]).with_columns(
        pl.col("formation_date").cast(pl.String), *[pl.col(c).cast(pl.String).str.to_lowercase() for c in
                                                     ["historico_menor_que_um_ano", "ativo_anterior_individual", "contexto_restrito_superado"]])
    out = marks.join(new, on=KEY, how="left").with_columns(
        *[pl.col(c).fill_null("false") for c in ["historico_menor_que_um_ano", "ativo_anterior_individual", "contexto_restrito_superado"]])
    if out.height != marks.height:
        raise SystemExit("marcas: número de linhas mudou")
    out.write_csv(O / "marcas_v14.csv")
    summary = {"linhas": out.height, **{c: int((out[c] == "true").sum()) for c in ["historico_menor_que_um_ano", "ativo_anterior_individual",
                                                                                  "contexto_restrito_superado"]},
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [V124, FORMATION]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "resumo_marcas_v14.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
