"""Trava da base v12.3 contra a v12.2: o núcleo (linhas, retornos, fundamentos, sinais de mercado, marcas anteriores) não muda.

Executar da raiz, depois da base v12.3: python data/audits/didatico_v12_3_20261018/trava_v12_3.py
Compara base_principal das duas entregas na chave company_id, formation_date. Exige:
- as mesmas 9.317 linhas;
- toda coluna da v12.2 idêntica, salvo:
  - capitalização (market_value, ln_me e seus metadados): só nas linhas cujo mês de formação está na tabela de correções da v12.3
    (data/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv);
  - B/M (bm e metadados): nessas linhas e nas de patrimônio <= 0 (B/M nulo, positive_numerator); as cópias winsorizadas (bm_winsor,
    bm_winsor_w25) em qualquer linha, porque os limites de cada data mudam com a população nova;
  - complete_mercado: só pelas duas causas acima (nunca passa de falso a verdadeiro sem um ln_me ou bm que passou a existir);
  - sector e macro_sector: só nas companhias de sector_periods (setor_predominancia/periodos_setor.json);
  - a identificação do arquivo de origem (source_entry/exit_snapshot);
- colunas novas: capitalizacao_direitos_economicos, capitalizacao_corrigida, capitalizacao_restrita e evento_societario_sem_alerta.
Qualquer outra diferença faz o script falhar. Saídas: trava_v12_3.json e trava_v12_3_diferencas.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v12_2_20261017"
B = ROOT / "data/exports/mestrado_didatico_v12_3_20261018"
FIXES = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv"
PERIODS = O / "setor_predominancia/periodos_setor.json"
KEY = ["company_id", "formation_date"]
NEW = {"capitalizacao_direitos_economicos", "capitalizacao_corrigida", "capitalizacao_restrita", "evento_societario_sem_alerta"}
CAP = ("market_value", "ln_me")
BM = ("bm",)
WINSOR = {"bm_winsor", "bm_winsor_w25"}
SECTOR = {"sector", "macro_sector"}
SOURCE = {"source_entry_snapshot", "source_exit_snapshot"}


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def main():
    a, b = pl.read_parquet(A / "base_principal.parquet"), pl.read_parquet(B / "base_principal.parquet")
    if set(b.columns) - set(a.columns) != NEW or set(a.columns) - set(b.columns):
        raise SystemExit(f"colunas diferentes das esperadas: {set(b.columns) ^ set(a.columns)}")
    if a.height != b.height or a.join(b, on=KEY, how="anti").height:
        raise SystemExit("linhas diferentes")
    fixed = pl.read_csv(FIXES, infer_schema_length=0).select("company_id", "ano_mes").unique().with_columns(pl.lit(True).alias("_fixed"))
    sector_cos = {p["company_id"] for p in json.loads(PERIODS.read_text("utf8"))["sector_periods"]}
    j = a.join(b, on=KEY, suffix="__b").with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
    j = j.join(fixed, on=["company_id", "ano_mes"], how="left").with_columns(pl.col("_fixed").fill_null(False))
    equity = pl.col("bm") * pl.col("market_value")  # v12.2 equity of the line (bm = equity / market value)
    j = j.with_columns(((equity <= 0) & pl.col("bm").is_not_null()).alias("_pl_nonpos"))
    rows, bad = [], []
    for c in [c for c in a.columns if c not in KEY]:
        hit = j.filter(differs(pl.col(c), pl.col(c + "__b"), a.schema[c]))
        if not hit.height:
            continue
        allowed, cause = None, "outra"
        if c in WINSOR:
            cause, allowed = "limites_bm_por_data", pl.lit(True)
        elif c.startswith(CAP):
            cause, allowed = "capitalizacao_v12_3", pl.col("_fixed")
        elif c.startswith(BM):
            cause, allowed = "bm_pl_nao_positivo_ou_capitalizacao", pl.col("_fixed") | pl.col("_pl_nonpos")
        elif c == "complete_mercado":
            cause, allowed = "conjunto_mercado", pl.col("_fixed") | pl.col("_pl_nonpos")
        elif c in SECTOR:
            cause, allowed = "setor_por_predominancia", pl.col("company_id").is_in(sector_cos)
        elif c in SOURCE:
            cause, allowed = "insumo_formacao_v12_3", pl.lit(True)
        outside = hit.filter(~allowed).height if allowed is not None else hit.height
        if outside:
            bad.append(c)
        rows.append({"column": c, "cause": cause if not outside else "outra", "celulas": hit.height, "fora_do_permitido": outside})
    table = pl.DataFrame(rows)
    table.write_csv(O / "trava_v12_3_diferencas.csv")
    became_true = j.filter(~pl.col("complete_mercado") & pl.col("complete_mercado__b")).height
    sec = j.filter(differs(pl.col("sector"), pl.col("sector__b"), pl.String)).group_by("company_id", "sector", "sector__b", "macro_sector__b").len().sort("company_id")
    summary = {"linhas": b.height, "companhias": b["company_id"].n_unique(),
               "celulas_por_causa": dict(table.group_by("cause").agg(pl.col("celulas").sum()).sort("cause").iter_rows()),
               "colunas_por_causa": {c: table.filter(pl.col("cause") == c)["column"].to_list() for c in table["cause"].unique().sort().to_list()},
               "outra": bad, "complete_mercado": {"v12_2": int(a["complete_mercado"].sum()), "v12_3": int(b["complete_mercado"].sum()),
                                                  "passa_a_verdadeiro": became_true},
               "linhas_pl_nao_positivo": int(j["_pl_nonpos"].sum()), "linhas_com_capitalizacao_corrigida": int(j["_fixed"].sum()),
               "market_value_nulo_novo": j.filter(pl.col("market_value").is_not_null() & pl.col("market_value__b").is_null()).height,
               "capitalizacao_direitos_economicos": int(b["capitalizacao_direitos_economicos"].sum()), "capitalizacao_corrigida": int(b["capitalizacao_corrigida"].sum()),
               "setor_alterado": sec.with_columns(pl.col("len").alias("linhas")).drop("len").to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "base_principal.parquet", B / "base_principal.parquet", FIXES, PERIODS]},
               "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_v12_3.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "colunas_por_causa")}, ensure_ascii=False, indent=1, default=str))
    if bad or became_true:
        raise SystemExit(f"diferença fora do permitido: {bad}; complete_mercado que passa a verdadeiro: {became_true}")


if __name__ == "__main__":
    main()
