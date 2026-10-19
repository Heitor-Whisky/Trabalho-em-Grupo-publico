"""Trava da formação v14.1 contra a v14: mesmas linhas, colunas, papéis e retornos; só colunas contábeis mudam, nas companhias com
mudança documentada no painel v14.1.

Executar da raiz, depois da formação v14.1: python data/audits/formacao_v14_1_20261019/comparar_formacao_v14_1.py
Compara resultado/painel_formacao.parquet com o da v14 na chave company_id, formation_date. Colunas de mercado, de seleção e de
retorno (as que não vêm do painel contábil) têm de ser idênticas em todas as linhas. Saídas: trava_formacao_v14_1.json e
mudancas_formacao_v14_1.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v14_20261019/resultado/painel_formacao.parquet"
B = O / "resultado/painel_formacao.parquet"
PANEL = ROOT / "data/exports/v14_1_20261019/painel_fundamentos.parquet"
RELEASE = ROOT / "data/audits/v14_1_20261019/painel/release_panel_v14_1.json"
KEY = ["company_id", "formation_date"]


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def main():
    a, b = pl.read_parquet(A), pl.read_parquet(B)
    if a.columns != b.columns or a.height != b.height:
        raise SystemExit(f"colunas ou linhas diferentes: {set(a.columns) ^ set(b.columns)}, {a.height} x {b.height}")
    accounting = set(pl.read_parquet(PANEL, n_rows=0).columns) - set(KEY)
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    j = a.join(b, on=KEY, suffix="__b")
    rows, bad = [], []
    for c in [c for c in a.columns if c not in KEY]:
        hit = j.filter(differs(pl.col(c), pl.col(c + "__b"), a.schema[c])).select(KEY)
        if not hit.height:
            continue
        ok = c in accounting or c.endswith(("__gap", "__gap_cause", "__gap_operand", "__route_class"))
        outside = hit.filter(~pl.col("company_id").is_in(list(allowed))).height if ok else hit.height
        rows.append({"coluna": c, "linhas": hit.height, "companhias": hit["company_id"].n_unique(), "contabil": ok, "fora_do_permitido": outside})
        if outside:
            bad.append(c)
    t = pl.DataFrame(rows, schema={"coluna": pl.String, "linhas": pl.Int64, "companhias": pl.Int64, "contabil": pl.Boolean, "fora_do_permitido": pl.Int64})
    t.write_csv(O / "mudancas_formacao_v14_1.csv")
    result = {"linhas": b.height, "colunas_alteradas": t.height, "colunas_fora_do_permitido": bad,
              "retorno_observado": {"v14": int((a["return_status_3m"] == "observed").sum()), "v14_1": int((b["return_status_3m"] == "observed").sum())},
              "selecionadas": {"v14": int((a["selection_status"] == "selected").sum()), "v14_1": int((b["selection_status"] == "selected").sum())},
              "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A, B, RELEASE]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_formacao_v14_1.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1))
    if bad:
        raise SystemExit("diferença fora do permitido")


if __name__ == "__main__":
    main()
