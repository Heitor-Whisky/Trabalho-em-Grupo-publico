"""B10: as janelas da v17 que já estão na B3 pela fórmula antiga do dia-ex, contra as séries canônicas (marketdata.cadeia_base.retornos.build).

Grava, na pasta de saída, janelas_formula_antiga.csv, janelas_sem_comparacao.csv e contagem.json. Só lê; a contagem que vale é a de configurar-retornos.
Uso: python contar_formula.py <series_b3.parquet> <pasta de saída>
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from marketdata.cadeia_base import retornos  # noqa: E402
from marketdata.services.formation_panel import load_return_corrections  # noqa: E402

FORMATION = ROOT / "versionado/audits/formacao_v17_20261030"


def main(series: Path, out: Path) -> None:
    text = lambda p: pl.read_csv(ROOT / p, infer_schema=False)
    bars = retornos.load_bars([series], text("versionado/live/parcelas_b3/parcelas_iguais.csv"))
    r = retornos.build(pl.read_parquet(FORMATION / "resultado/retornos_formacao.parquet"), load_return_corrections(FORMATION / "correcoes_retorno_v17.parquet"),
                       text("versionado/live/deslistagem/registro_deslistagem.csv"), bars)
    old = r["formula_antiga"].with_columns((pl.col("return_b3") - pl.col("return_yahoo_adj")).alias("diferenca"))
    out.mkdir(parents=True, exist_ok=True)
    old.write_csv(out / "janelas_formula_antiga.csv")
    r["sem_comparacao"].write_csv(out / "janelas_sem_comparacao.csv")
    count = lambda f, *c: {" / ".join(k): n for *k, n in f.group_by(c).len().sort(c).iter_rows()}
    found = {"correcoes_novas": count(r["delta"], "correction_type"), "ficam_no_yahoo_com_marca": r["yahoo"].height,
             "suspensoes_substituidas": r["substituidas"].height, "sem_comparacao": count(r["sem_comparacao"], "causa"), "formula_antiga": count(old, "grupo", "causa"),
             "formula_antiga_acima_de": {str(x): old.filter(pl.col("diferenca").abs() > x).height for x in (0.001, 0.005, 0.01, 0.05)}}
    (out / "contagem.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps(found, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
