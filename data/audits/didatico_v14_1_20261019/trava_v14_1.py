"""Trava da base v14.1 contra a v14: mesmas linhas; as colunas só mudam pelas causas da v14.1.

Executar da raiz, depois da base v14.1: python data/audits/didatico_v14_1_20261019/trava_v14_1.py
Compara base_principal das duas entregas na chave company_id, formation_date. Nenhuma linha entra nem sai (as regras de seleção da
principal não mudam; o FCO só entra no ampliado). Causas permitidas por coluna:
- painel_contabil_v14_1: colunas contábeis e derivadas, só nas companhias com mudança documentada no painel v14.1;
- limites_de_winsorizacao_por_data: cópias winsorizadas, só nas datas de formação com valor alterado;
- conjuntos_e_contagens: complete_* e contagens, só nas companhias documentadas;
- proveniencia_formacao_v14_1: source_* em qualquer linha (arquivos da formação v14.1).
Colunas novas: capitalizacao_unit e capitalizacao_unit_alupar. Saídas: trava_v14_1.json e trava_v14_1_diferencas.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v14_20261019/base_principal.parquet"
B = ROOT / "data/exports/mestrado_didatico_v14_1_20261019/base_principal.parquet"
RELEASE = ROOT / "data/audits/v14_1_20261019/painel/release_panel_v14_1.json"
KEY = ["company_id", "formation_date"]
NEW = {"capitalizacao_unit", "capitalizacao_unit_alupar"}
COUNTS = {"prior_eligible_formations", "company_rows_main", "company_rows_common"}


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def main():
    a, b = (pl.read_parquet(p).with_columns(pl.col("formation_date").cast(pl.Date)) for p in (A, B))
    if set(b.columns) - set(a.columns) != NEW or set(a.columns) - set(b.columns):
        raise SystemExit(f"colunas diferentes das esperadas: {set(a.columns) ^ set(b.columns)}")
    allowed = list(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    new_rows, out_rows = b.join(a, on=KEY, how="anti"), a.join(b, on=KEY, how="anti")
    j = a.join(b, on=KEY, suffix="__b")
    raw = [c for c in a.columns if c not in KEY and "winsor" not in c and not c.startswith("source_") and c not in COUNTS
           and not c.startswith("complete_")]
    changed_raw = j.filter(pl.any_horizontal([differs(pl.col(c), pl.col(c + "__b"), a.schema[c]) for c in raw]))
    dates = changed_raw["formation_date"].unique().to_list()
    table, bad = [], []
    for c in [c for c in a.columns if c not in KEY]:
        hit = j.filter(differs(pl.col(c), pl.col(c + "__b"), a.schema[c]))
        if not hit.height:
            continue
        if c.startswith("source_"):
            cause, ok = "proveniencia_formacao_v14_1", pl.lit(True)
        elif "winsor" in c:
            cause, ok = "limites_de_winsorizacao_por_data", pl.col("formation_date").is_in(dates)
        elif c in COUNTS or c.startswith("complete_"):
            cause, ok = "conjuntos_e_contagens", pl.col("company_id").is_in(allowed)
        else:
            cause, ok = "painel_contabil_v14_1", pl.col("company_id").is_in(allowed)
        outside = hit.filter(~ok).height
        if outside:
            bad.append(c)
        table.append({"coluna": c, "causa": cause if not outside else "outra", "celulas": hit.height,
                      "companhias": hit["company_id"].n_unique(), "fora_do_permitido": outside})
    pl.DataFrame(table, schema={"coluna": pl.String, "causa": pl.String, "celulas": pl.Int64, "companhias": pl.Int64,
                                "fora_do_permitido": pl.Int64}).write_csv(O / "trava_v14_1_diferencas.csv")
    sets = ["complete_basico", "complete_ampliado", "complete_mercado"]
    summary = {"linhas": {"v14": a.height, "v14_1": b.height, "novas": new_rows.height, "que_saem": out_rows.height},
               "companhias": {"v14": a["company_id"].n_unique(), "v14_1": b["company_id"].n_unique()},
               "conjuntos": {k: {"v14": int(a[k].sum()), "v14_1": int(b[k].sum())} for k in sets},
               "linhas_com_valor_bruto_alterado": changed_raw.select(KEY).with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
               "marcas_novas": {c: int(b[c].sum()) for c in sorted(NEW)}, "colunas_fora_do_permitido": bad,
               "novas_por_causa": {}, "linhas_sem_causa": 0,  # mesmo formato da trava v14 (a planilha lê estas chaves)
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A, B, RELEASE]}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_v14_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if bad or new_rows.height or out_rows.height:
        raise SystemExit(f"diferença fora do permitido: colunas {bad}; novas {new_rows.height}; saem {out_rows.height}")


if __name__ == "__main__":
    main()
