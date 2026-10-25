"""Marcas por linha da base v15 (inputs.row_flags): as da v14.1 (refeitas sobre a formação e o painel v15) e as da capitalização da Azul.

Executar da raiz, depois da formação v15: python data/audits/didatico_v15_20261025/montar_marcas_v15.py
- As marcas da v14.1 saem do mesmo script da v14.1 (data/audits/didatico_v14_1_20261019/montar_marcas_v14_1.py, que chama o da v14),
  lido com a formação e a trilha PIT v15. capitalizacao_unit e capitalizacao_unit_alupar continuam vindo do CSV da v12.4 (UNITS do
  script da v14.1, sem mudança): o CSV v15 não tem as linhas classes_pela_unit.
- Azul (data/research/ff3_capitalizacao_v15_20261024/marcas_pendentes_v15.md): o CSV v15 (correcoes_capitalizacao_v15.csv) complementa
  os da v12.3 e da v12.4. Junção pela companhia e pelo mês do valor de mercado (ano_mes = 7 primeiros caracteres de market_value_date
  da formação), a convenção de capitalizacao_unit. Tipos (TYPES da v12.3):
  - capitalizacao_direitos_economicos (já existe): OU lógico com direitos_economicos_classe (2018-03, ON pela razão de 75);
  - capitalizacao_quantidade_documental (nova): quantidade_documental_fora_do_ff3 (DFP 72141 em 2018-03; atas IPE 1003825/1019989 em
    2026-03); false fora das chaves.
  Trava: as chaves do CSV v15 desses dois tipos acham exatamente as 2 linhas esperadas da formação (Azul 2018-03-31 e 2026-03-31) e
  nenhuma fica sem par.
Saídas: marcas_v15.csv e resumo_marcas_v15.json.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FORMATION = ROOT / "data/audits/formacao_v15_20261024/resultado/painel_formacao.parquet"
PIT = ROOT / "data/audits/v15_20261024/pit/reintegrado/analytical_long.parquet"
CAP_V15 = ROOT / "data/research/ff3_capitalizacao_v15_20261024/correcoes_capitalizacao_v15.csv"
KEY = ["company_id", "formation_date"]
TYPES_V15 = {"capitalizacao_direitos_economicos": ["direitos_economicos_classe"],
             "capitalizacao_quantidade_documental": ["quantidade_documental_fora_do_ff3"]}
EXPECTED = {("BR_CVM_024112", "2018-03-31"), ("BR_CVM_024112", "2026-03-31")}
_spec = importlib.util.spec_from_file_location("marcas_v14_1", ROOT / "data/audits/didatico_v14_1_20261019/montar_marcas_v14_1.py")
M141 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M141)


def main():
    M141.FORMATION, M141.PIT, M141.O = FORMATION, PIT, O
    M141.main()  # writes marcas_v14_1.csv / resumo_marcas_v14_1.json in this folder, from the v15 inputs
    marks = pl.read_csv(O / "marcas_v14_1.csv", infer_schema_length=0)
    inherited = json.loads((O / "resumo_marcas_v14_1.json").read_text("utf8"))
    (O / "marcas_v14_1.csv").unlink()
    (O / "resumo_marcas_v14_1.json").unlink()
    if "capitalizacao_direitos_economicos" not in marks.columns or "capitalizacao_quantidade_documental" in marks.columns:
        raise SystemExit("marcas: coluna de capitalização ausente ou já existente")
    cap = pl.read_csv(CAP_V15, infer_schema_length=0)
    f = pl.read_parquet(FORMATION, columns=KEY + ["market_value_date"]).with_columns(
        pl.col("formation_date").cast(pl.Date).cast(pl.String), pl.col("market_value_date").cast(pl.String).str.slice(0, 7).alias("ano_mes"))
    out, hits, unmatched = marks, {}, []
    for column, types in TYPES_V15.items():
        keys = cap.filter(pl.col("tipo").is_in(types)).select("company_id", "ano_mes").unique()
        unmatched += keys.join(f, on=["company_id", "ano_mes"], how="anti").to_dicts()
        hit = f.join(keys, on=["company_id", "ano_mes"], how="inner").select(KEY).unique().with_columns(pl.lit(True).alias("_v15"))
        hits[column] = hit
        out = out.join(hit, on=KEY, how="left")
        before = out[column] if column in out.columns else None
        out = out.with_columns(pl.when(pl.col("_v15").fill_null(False)).then(pl.lit("true"))
                               .otherwise(pl.col(column) if before is not None else pl.lit("false")).alias(column)).drop("_v15")
    if out.height != marks.height:
        raise SystemExit("marcas: número de linhas mudou")
    found = {tuple(r) for h in hits.values() for r in h.select(KEY).iter_rows()}
    if unmatched or found != EXPECTED:
        raise SystemExit(f"capitalização v15: chaves sem par {unmatched}; linhas achadas {sorted(found)} (esperadas {sorted(EXPECTED)})")
    out.write_csv(O / "marcas_v15.csv")
    old = marks["capitalizacao_direitos_economicos"] == "true"
    summary = {"linhas": out.height, **{c: int((out[c] == "true").sum()) for c in out.columns if c not in KEY},
               "v15_capitalizacao": {c: h.sort(KEY).drop("_v15").to_dicts() for c, h in hits.items()},
               "capitalizacao_direitos_economicos_acrescidas": int(((out["capitalizacao_direitos_economicos"] == "true") & ~old).sum()),
               "v14_1": {k: v for k, v in inherited.items() if k not in ("linhas", "inputs", "code_sha256")},
               "inputs": {**inherited["inputs"], str(CAP_V15.relative_to(ROOT)): compute_file_sha256(CAP_V15)},
               "code_v14_1_sha256": inherited["code_sha256"], "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "resumo_marcas_v15.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "v14_1")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
