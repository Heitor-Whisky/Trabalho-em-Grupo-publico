"""Trava da formação v12.3 contra a v12.2: só o valor de mercado corrigido e os sinais das janelas da série B3 podem mudar.

Executar da raiz, depois da formação v12.3: python data/audits/formacao_v12_3_20261018/comparar_formacao_v12_3.py [pasta_resultado]
Compara painel_formacao.parquet e retornos_formacao.parquet de resultado/ (ou da pasta indicada, como as variantes de limiar) com os da
v12.2 (data/audits/formacao_v12_2_20261017/resultado):
- retornos_formacao: idênticos;
- painel_formacao: mesmas linhas, chaves e colunas; as colunas idênticas, salvo
  - market_value, só nas linhas cujo mês difere entre as capitalizações v12.2 e v12.3 (data/research/ff3_capitalizacao_v12_3_20261018), e
    igual ao da v12.3;
  - os sinais de mercado (momento, betas, retornos ajustados por fatores) só de papéis da série B3 suplementar (provider_symbol .B3), cujo
    k das janelas corrigidas passa a vir da própria série (provider_return_from_series), na pasta principal; nas variantes de limiar, os
    sinais de qualquer papel podem mudar (é o objetivo da variante).
Qualquer outra diferença faz o script falhar.
Saídas (na pasta comparada): trava_formacao_v12_3.json, sinais_alterados_v12_3.csv e valor_mercado_alterado_v12_3.csv.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v12_2_20261017/resultado"
B = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else O / "resultado"
OUT = B.parent
VARIANT = B != O / "resultado"
CAP2 = ROOT / "data/research/ff3_capitalizacao_v12_2_20261017/capitalizacao_documental_contemporanea.parquet"
CAP3 = ROOT / "data/research/ff3_capitalizacao_v12_3_20261018/capitalizacao_documental_contemporanea.parquet"
KEY = ["company_id", "formation_date"]
SIGNALS = ["mom_12_1", "mom_start_date", "mom_end_date", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months", "ret_capm_3m",
           "ret_ff3_3m", "factor_status_3m", "mom_adjustment", "beta_months_replaced", "beta_months_excluded", "signal_adjusted"]


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def main():
    ra, rb = pl.read_parquet(A / "retornos_formacao.parquet"), pl.read_parquet(B / "retornos_formacao.parquet")
    drop = ["entry_snapshot", "exit_snapshot", "entry_chart_sha256", "exit_chart_sha256"]
    returns_equal = ra.drop(drop, strict=False).equals(rb.drop(drop, strict=False))
    pa, pb = pl.read_parquet(A / "painel_formacao.parquet"), pl.read_parquet(B / "painel_formacao.parquet")
    if pa.columns != pb.columns or pa.height != pb.height:
        raise SystemExit("colunas ou linhas diferentes das esperadas")
    j = pa.join(pb, on=KEY, how="inner", suffix="__b")
    if j.height != pa.height:
        raise SystemExit("chaves diferentes")
    changed = {c: j.filter(differs(pl.col(c), pl.col(c + "__b"), pa.schema[c])).height for c in pa.columns if c not in KEY}
    changed = {c: n for c, n in changed.items() if n}
    other = {c: n for c, n in changed.items() if c not in SIGNALS and c != "market_value"}
    m = lambda p, name: pl.read_parquet(p).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", pl.col("me_documental").alias(name))
    caps = m(CAP2, "me2").join(m(CAP3, "me3"), on=["company_id", "ano_mes"], how="full", coalesce=True)
    moved = caps.filter(differs(pl.col("me2"), pl.col("me3"), pl.Float64)).select("company_id", "ano_mes", "me3")
    j = j.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(moved, on=["company_id", "ano_mes"], how="left")
    mv = j.filter(differs(pl.col("market_value"), pl.col("market_value__b"), pa.schema["market_value"]))
    bad_mv = mv.filter(pl.col("ano_mes").is_null() | differs(pl.col("market_value__b"), pl.col("me3"), pl.Float64) & pl.col("me3").is_not_null()
                       | (pl.col("me3").is_null() & pl.col("market_value__b").is_not_null()))
    bad_mv = bad_mv.join(moved.select("company_id", "ano_mes"), on=["company_id", "ano_mes"], how="anti") if bad_mv.height else bad_mv
    sig = j.filter(pl.any_horizontal([differs(pl.col(c), pl.col(c + "__b"), pa.schema[c]) for c in SIGNALS if c in changed] or [pl.lit(False)]))
    bad_sig = sig.filter(~pl.col("provider_symbol").str.ends_with(".B3")) if not VARIANT else sig.head(0)
    sig.select(KEY + ["provider_symbol", "mom_12_1", "mom_12_1__b", "mom_adjustment", "mom_adjustment__b", "beta_capm", "beta_capm__b", "beta_months_excluded",
                      "beta_months_excluded__b", "beta_months_replaced", "beta_months_replaced__b"]).sort(KEY).write_csv(OUT / "sinais_alterados_v12_3.csv")
    mv.select(KEY + ["provider_symbol", "market_value", "market_value__b", pl.col("complete_ff3").alias("complete_ff3") if "complete_ff3" in mv.columns else pl.lit(None).alias("complete_ff3")]
              ).sort(KEY).write_csv(OUT / "valor_mercado_alterado_v12_3.csv")
    adj = pb.filter(pl.col("provider_symbol").is_not_null())
    result = {
        "pasta": str(B.relative_to(ROOT)), "variante": VARIANT, "linhas": pb.height, "retornos_identicos": returns_equal, "colunas_alteradas": changed,
        "colunas_fora_do_permitido": other, "market_value_alterado": mv.height, "market_value_nulo_novo": mv.filter(pl.col("market_value__b").is_null()).height,
        "market_value_fora_da_capitalizacao": bad_mv.height, "linhas_com_sinal_alterado": sig.height, "companhias_com_sinal_alterado": sig["company_id"].n_unique(),
        "sinal_alterado_fora_da_serie_b3": bad_sig.height,
        "momento_que_fica_nulo": j.filter(pl.col("mom_12_1").is_not_null() & pl.col("mom_12_1__b").is_null()).height,
        "momento_que_deixa_de_ser_nulo": j.filter(pl.col("mom_12_1").is_null() & pl.col("mom_12_1__b").is_not_null()).height,
        "mom_adjustment": dict(adj.group_by("mom_adjustment").len().sort("mom_adjustment").iter_rows()),
        "meses_de_beta_substituidos_pela_b3": int(adj["beta_months_replaced"].fill_null(0).sum()),
        "meses_de_beta_excluidos": int(adj["beta_months_excluded"].fill_null(0).sum()),
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "painel_formacao.parquet", A / "retornos_formacao.parquet",
                                                                             B / "painel_formacao.parquet", B / "retornos_formacao.parquet", CAP2, CAP3]},
        "code_sha256": compute_file_sha256(Path(__file__)),
    }
    (OUT / "trava_formacao_v12_3.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if other or not returns_equal or bad_mv.height or bad_sig.height:
        raise SystemExit(f"diferença fora do permitido: {other}; retornos idênticos: {returns_equal}; market_value: {bad_mv.height}; sinais: {bad_sig.height}")


if __name__ == "__main__":
    main()
