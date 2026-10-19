"""Marcas por linha da base v14.1 (inputs.row_flags): as da v14 (refeitas sobre a formação e o painel v14.1) e as da capitalização por units.

Executar da raiz, depois da formação v14.1: python data/audits/didatico_v14_1_20261019/montar_marcas_v14_1.py
- As marcas da v14 saem do mesmo script da v14 (data/audits/didatico_v14_20261019/montar_marcas_v14.py), lido com a formação e a trilha
  PIT v14.1.
- capitalizacao_unit: o valor de mercado da linha vem da regra classes_pela_unit da capitalização do FF3 (v12.4,
  data/research/ff3_capitalizacao_v12_4_20261018/correcoes_capitalizacao_v12_4.csv). No mês do valor de mercado nem a ON nem a PN
  negociam, e cada ação vale o preço da unit dividido pelo número de ações na unit. É uma hipótese econômica (preço igual por ação
  dentro da unit), não um preço observado da classe. Afeta só ln_me e B/M. Companhias: Santos Brasil, Taesa, Alupar e Somos.
- capitalizacao_unit_alupar: o subconjunto da Alupar. O procedimento de origem registra que a ON negocia cerca de 18% acima de unit/3 e
  a PN cerca de 9% abaixo. Com as quantidades do documento, o valor das classes fica cerca de 11% acima do da convenção (ln_me cerca de
  0,10 abaixo, B/M cerca de 11% acima); a coluna razao_classes_alupar do resumo registra a razão por linha.
A identificação confere com a da auditoria independente (capitalizacao_por_unit_caso_a_caso.csv): mesmas 52 chaves na base v14.
Saídas: marcas_v14_1.csv e resumo_marcas_v14_1.json.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FORMATION = ROOT / "data/audits/formacao_v14_1_20261019/resultado/painel_formacao.parquet"
PIT = ROOT / "data/audits/v14_1_20261019/pit/reintegrado/analytical_long.parquet"
UNITS = ROOT / "data/research/ff3_capitalizacao_v12_4_20261018/correcoes_capitalizacao_v12_4.csv"
AUDIT = ROOT / "data/audits/auditoria_independente_v14_20261019/capitalizacao_por_unit_caso_a_caso.csv"
KEY = ["company_id", "formation_date"]
ALUPAR = "BR_CVM_021490"
_spec = importlib.util.spec_from_file_location("marcas_v14", ROOT / "data/audits/didatico_v14_20261019/montar_marcas_v14.py")
M14 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M14)


def main():
    M14.FORMATION, M14.PIT, M14.O = FORMATION, PIT, O
    M14.main()  # writes marcas_v14.csv / resumo_marcas_v14.json in this folder, from the v14.1 inputs
    marks = pl.read_csv(O / "marcas_v14.csv", infer_schema_length=0)
    (O / "marcas_v14.csv").unlink()
    (O / "resumo_marcas_v14.json").unlink()
    units = pl.read_csv(UNITS, infer_schema_length=0).filter(pl.col("tipo") == "classes_pela_unit").with_columns(
        pl.col("q_ON").cast(pl.Float64), pl.col("q_PN").cast(pl.Float64))
    f = pl.read_parquet(FORMATION, columns=KEY + ["market_value_date"]).with_columns(
        pl.col("formation_date").cast(pl.Date).cast(pl.String), pl.col("market_value_date").cast(pl.String).str.slice(0, 7).alias("ano_mes"))
    hit = f.join(units.select("company_id", "ano_mes", "q_ON", "q_PN").unique(["company_id", "ano_mes"]), on=["company_id", "ano_mes"], how="inner")
    hit = hit.with_columns(((1.18 * pl.col("q_ON") + 0.91 * pl.col("q_PN")) / (pl.col("q_ON") + pl.col("q_PN"))).alias("razao_classes_alupar"))
    flags = hit.select(*KEY, pl.lit("true").alias("capitalizacao_unit"),
                       pl.when(pl.col("company_id") == ALUPAR).then(pl.lit("true")).otherwise(pl.lit("false")).alias("capitalizacao_unit_alupar"))
    out = marks.join(flags, on=KEY, how="left").with_columns(pl.col("capitalizacao_unit").fill_null("false"),
                                                             pl.col("capitalizacao_unit_alupar").fill_null("false"))
    if out.height != marks.height:
        raise SystemExit("marcas: número de linhas mudou")
    out.write_csv(O / "marcas_v14_1.csv")
    audit = pl.read_csv(AUDIT, separator=";", infer_schema_length=0).select(KEY)
    alupar = hit.filter(pl.col("company_id") == ALUPAR).select("formation_date", "razao_classes_alupar").sort("formation_date")
    marked = [c for c in out.columns if c not in KEY]
    summary = {"linhas": out.height, **{c: int((out[c] == "true").sum()) for c in marked},
               "unit_por_companhia_na_formacao": dict(hit.group_by("company_id").len().sort("company_id").iter_rows()),
               "auditoria_chaves_na_formacao": audit.join(flags, on=KEY, how="anti").height == 0,
               "razao_classes_alupar": alupar.to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [FORMATION, PIT, UNITS, AUDIT]},
               "code_sha256": compute_file_sha256(Path(__file__))}
    if not summary["auditoria_chaves_na_formacao"]:
        raise SystemExit("chave de units da auditoria sem marca")
    (O / "resumo_marcas_v14_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
