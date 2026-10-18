"""Trava da formação v12.2 contra a v12.1: só os sinais de mercado podem mudar.

Executar da raiz, depois da formação v12.2: python data/audits/formacao_v12_2_20261017/comparar_formacao_v12_2.py
Compara painel_formacao.parquet e retornos_formacao.parquet de resultado/ com os da v12.1 (data/audits/formacao_v12_1_20261017/resultado):
- retornos_formacao: idênticos (as correções da janela não mudam);
- painel_formacao: mesmas linhas e chaves; as colunas antigas idênticas, salvo as dos sinais de mercado que dependem da série mensal
  (mom_12_1, betas, beta_months, retornos ajustados e factor_status_3m); colunas novas: mom_adjustment, beta_months_replaced,
  beta_months_excluded e signal_adjusted; market_value só na Copel de 31/03/2026 (capitalização com a dupla contagem corrigida, de
  data/research/ff3_capitalizacao_v12_2_20261017). Qualquer outra diferença faz o script falhar.
Também registra o GPA (PCAR3, cisão de março de 2021, achado 3 da auditoria): momento e beta CAPM das formações de 06/2021 a 03/2026,
lado a lado com a sensibilidade da auditoria (mercado/GPA_erro_conhecido_reintroduzido_sinais.csv).
Saídas: trava_formacao_v12_2.json, sinais_alterados_v12_2.csv (linha a linha, antes e depois) e gpa_v12_2.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v12_1_20261017/resultado"
B = O / "resultado"
AUDIT = ROOT / "data/audits/auditoria_independente_v12_1_20261017/mercado/GPA_erro_conhecido_reintroduzido_sinais.csv"
KEY = ["company_id", "formation_date"]
SIGNALS = ["mom_12_1", "mom_start_date", "mom_end_date", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months", "ret_capm_3m",
           "ret_ff3_3m", "factor_status_3m"]
NEW = ["mom_adjustment", "beta_months_replaced", "beta_months_excluded", "signal_adjusted"]
GPA = "BR_CVM_014826"


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def main():
    ra, rb = pl.read_parquet(A / "retornos_formacao.parquet"), pl.read_parquet(B / "retornos_formacao.parquet")
    returns_equal = ra.drop("entry_snapshot", "exit_snapshot", "entry_chart_sha256", "exit_chart_sha256", strict=False).equals(
        rb.drop("entry_snapshot", "exit_snapshot", "entry_chart_sha256", "exit_chart_sha256", strict=False))
    pa, pb = pl.read_parquet(A / "painel_formacao.parquet"), pl.read_parquet(B / "painel_formacao.parquet")
    if set(pb.columns) - set(pa.columns) != set(NEW) or set(pa.columns) - set(pb.columns) or pa.height != pb.height:
        raise SystemExit("colunas ou linhas diferentes das esperadas")
    j = pa.join(pb, on=KEY, how="inner", suffix="__b")
    if j.height != pa.height:
        raise SystemExit("chaves diferentes")
    changed = {}
    for c in [c for c in pa.columns if c not in KEY]:
        n = j.filter(differs(pl.col(c), pl.col(c + "__b"), pa.schema[c])).height
        if n:
            changed[c] = n
    copel = (pl.col("company_id") == "BR_CVM_014311") & (pl.col("formation_date") == pl.date(2026, 3, 31))
    mv = j.filter(differs(pl.col("market_value"), pl.col("market_value__b"), pa.schema["market_value"]))
    if mv.height and not mv.select(copel.all()).item():
        raise SystemExit(f"market_value alterado fora da Copel 31/03/2026: {mv.select(KEY).to_dicts()}")
    other = {c: n for c, n in changed.items() if c not in SIGNALS and c != "market_value"}
    mom_null_new = j.filter(pl.col("mom_12_1").is_not_null() & pl.col("mom_12_1__b").is_null()).height
    beta_null_new = j.filter(pl.col("beta_capm").is_not_null() & pl.col("beta_capm__b").is_null()).height
    rows = j.filter(pl.any_horizontal([differs(pl.col(c), pl.col(c + "__b"), pa.schema[c]) for c in SIGNALS if c in changed]))
    detail = rows.select(KEY + ["provider_symbol", "mom_12_1", "mom_12_1__b", "mom_adjustment", "beta_capm", "beta_capm__b", "beta_months", "beta_months__b",
                                "beta_months_replaced", "beta_months_excluded", "ret_capm_3m", "ret_capm_3m__b", "ret_ff3_3m", "ret_ff3_3m__b"]).sort(KEY)
    detail.write_csv(O / "sinais_alterados_v12_2.csv")
    gpa = j.filter((pl.col("company_id") == GPA) & (pl.col("formation_date") >= pl.date(2021, 6, 30)) & (pl.col("formation_date") <= pl.date(2026, 3, 31))
                   ).select(KEY + ["provider_symbol", pl.col("mom_12_1").alias("mom_v12_1"), pl.col("mom_12_1__b").alias("mom_v12_2"), "mom_adjustment",
                                   pl.col("beta_capm").alias("beta_capm_v12_1"), pl.col("beta_capm__b").alias("beta_capm_v12_2"),
                                   "beta_months_excluded", "beta_months_replaced"]).sort("formation_date")
    if AUDIT.exists():
        aud = pl.read_csv(AUDIT, try_parse_dates=True)
        cols = [c for c in aud.columns if "beta" in c.lower() and ("sens" in c.lower() or "alt" in c.lower() or "doc" in c.lower())]
        if "formation_date" in aud.columns and cols:
            gpa = gpa.join(aud.select(pl.col("formation_date").cast(pl.Date), *[pl.col(c).alias("auditoria_" + c) for c in cols]), on="formation_date", how="left")
    gpa.write_csv(O / "gpa_v12_2.csv")
    adj = pb.filter(pl.col("provider_symbol").is_not_null())
    result = {
        "linhas": pb.height, "retornos_identicos": returns_equal, "colunas_alteradas": changed, "colunas_fora_dos_sinais_alteradas": other,
        "market_value_alterado": mv.select(KEY + ["market_value", "market_value__b"]).with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
        "linhas_com_sinal_alterado": rows.height, "companhias": rows["company_id"].n_unique(),
        "momento_que_fica_nulo": mom_null_new, "beta_que_fica_nulo": beta_null_new,
        "linhas_com_sinal_ajustado": int(adj["signal_adjusted"].fill_null(False).sum()),
        "mom_adjustment": dict(adj.group_by("mom_adjustment").len().sort("mom_adjustment").iter_rows()),
        "meses_de_beta_substituidos_pela_b3": int(adj["beta_months_replaced"].fill_null(0).sum()),
        "meses_de_beta_excluidos": int(adj["beta_months_excluded"].fill_null(0).sum()),
        "gpa": gpa.with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "painel_formacao.parquet", A / "retornos_formacao.parquet",
                                                                             B / "painel_formacao.parquet", B / "retornos_formacao.parquet"]},
        "code_sha256": compute_file_sha256(Path(__file__)),
    }
    (O / "trava_formacao_v12_2.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("inputs", "gpa")}, ensure_ascii=False, indent=1, default=str))
    print(gpa)
    if other or not returns_equal:
        raise SystemExit(f"diferença fora dos sinais de mercado: {other}; retornos idênticos: {returns_equal}")


if __name__ == "__main__":
    main()
