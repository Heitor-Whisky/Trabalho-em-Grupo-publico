"""Trava da formação v12.4 contra a v12.3: só podem mudar as pontas negociadas, os sinais de mercado e o valor de mercado das units.

Executar da raiz, depois da formação v12.4: python data/audits/formacao_v12_4_20261018/comparar_formacao_v12_4.py
Compara painel_formacao.parquet e retornos_formacao.parquet de resultado/ com os da v12.3 (data/audits/formacao_v12_3_20261018/resultado):
- retornos: os valores (return_yahoo_adj, pontas, preços, fontes) idênticos; mudam só entry/exit_traded e return_status, e só de
  "observed_without_volume_at_endpoint" para "observed" quando a B3 comprova o negócio na ponta sem volume do Yahoo (endpoint_b3_trades);
- painel: as mesmas colunas e linhas, salvo as novas entry/exit_traded_b3_3m, alt_entry/exit_traded_b3_3m e beta_months_predecessor;
  as colunas iguais, salvo
  - as pontas negociadas e o status (mesma regra, também nas colunas alt_);
  - os sinais de mercado: o momento e as marcas de ajuste só pela regra das janelas encerradas e pelas sucessões (cada linha alterada é
    classificada pela causa: janela_ainda_aberta, sucessao ou ambas); betas, retornos ajustados por fatores e factor_status_3m também
    pela safra nova do NEFIN (decisão do pesquisador), em qualquer linha;
  - market_value só nos meses da tabela de correções da capitalização v12.4 (classes pela unit), igual ao valor da v12.4.
Qualquer outra diferença faz o script falhar. Saídas: trava_formacao_v12_4.json, pontas_b3_v12_4.csv, sinais_alterados_v12_4.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.market_signals import correction_windows
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v12_3_20261018/resultado"
B = O / "resultado"
UNITS = ROOT / "data/research/ff3_capitalizacao_v12_4_20261018/correcoes_capitalizacao_v12_4.csv"
SUCC = ROOT / "data/audits/formacao_v12_1_20261017/sucessoes_liquidez_v12_1.csv"
KEY = ["company_id", "formation_date"]
NEW = {"entry_traded_b3_3m", "exit_traded_b3_3m", "beta_months_predecessor"}
ENDPOINT = {"entry_traded_3m", "exit_traded_3m", "return_status_3m", "alt_entry_traded_3m", "alt_exit_traded_3m", "alt_return_status_3m"}
SIGNALS = {"mom_12_1", "mom_start_date", "mom_end_date", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months", "ret_capm_3m",
           "ret_ff3_3m", "factor_status_3m", "mom_adjustment", "beta_months_replaced", "beta_months_excluded", "signal_adjusted",
           "factor_rf_3m", "factor_mkt_3m", "factor_smb_3m", "factor_hml_3m"}


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def main():
    ra, rb = pl.read_parquet(A / "retornos_formacao.parquet"), pl.read_parquet(B / "retornos_formacao.parquet")
    flags = ["entry_traded", "exit_traded", "return_status", "entry_traded_b3", "exit_traded_b3"]
    same_values = ra.drop([c for c in flags if c in ra.columns]).equals(rb.drop([c for c in flags if c in rb.columns]))
    pa, pb = pl.read_parquet(A / "painel_formacao.parquet"), pl.read_parquet(B / "painel_formacao.parquet")
    new_cols = set(pb.columns) - set(pa.columns)
    if not new_cols <= NEW | {"alt_entry_traded_b3_3m", "alt_exit_traded_b3_3m"} or set(pa.columns) - set(pb.columns) or pa.height != pb.height:
        raise SystemExit(f"colunas ou linhas diferentes das esperadas: {new_cols}")
    j = pa.join(pb, on=KEY, how="inner", suffix="__b")
    changed = {c: j.filter(differs(pl.col(c), pl.col(c + "__b"), pa.schema[c])).height for c in pa.columns if c not in KEY}
    changed = {c: n for c, n in changed.items() if n}
    other = {c: n for c, n in changed.items() if c not in ENDPOINT | SIGNALS | {"market_value"}}
    # endpoints: only observed_without_volume -> observed, with a B3-proven end
    st = j.filter(differs(pl.col("return_status_3m"), pl.col("return_status_3m__b"), pl.String))
    bad_status = st.filter(~((pl.col("return_status_3m") == "observed_without_volume_at_endpoint") & (pl.col("return_status_3m__b") == "observed")
                             & (pl.col("entry_traded_b3_3m") | pl.col("exit_traded_b3_3m"))))
    st.select(KEY + ["ticker", "provider_symbol", "entry_3m", "exit_3m", "entry_traded_3m", "exit_traded_3m", "entry_traded_b3_3m", "exit_traded_b3_3m",
                     "return_yahoo_adj_3m"]).sort(KEY).write_csv(O / "pontas_b3_v12_4.csv")
    # market value: only unit months
    units = pl.read_csv(UNITS, infer_schema_length=0).select("company_id", "ano_mes").with_columns(pl.lit(True).alias("_unit"))
    j = j.with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes")).join(units, on=["company_id", "ano_mes"], how="left")
    mv = j.filter(differs(pl.col("market_value"), pl.col("market_value__b"), pl.Float64))
    bad_mv = mv.filter(pl.col("_unit").is_null() | pl.col("market_value").is_not_null())
    # signals: cause of each changed row
    MOM = [c for c in ["mom_12_1", "mom_start_date", "mom_end_date", "mom_adjustment", "beta_months", "beta_months_replaced", "beta_months_excluded", "signal_adjusted"] if c in changed]
    sig = j.filter(pl.any_horizontal([differs(pl.col(c), pl.col(c + "__b"), pa.schema[c]) for c in MOM] or [pl.lit(False)]))
    factors_only = j.filter(pl.any_horizontal([differs(pl.col(c), pl.col(c + "__b"), pa.schema[c]) for c in SIGNALS if c in changed and c not in MOM] or [pl.lit(False)])).height
    w = correction_windows(pa.filter(pl.col("return_correction_type_3m").is_not_null()) if "return_correction_type_3m" in pa.columns else pa).filter(pl.col("w_material"))
    open_rows = (pa.select(KEY + ["provider_symbol"]).join(w.select("provider_symbol", "w_entry", "w_exit"), on="provider_symbol", how="inner")
                 .filter((pl.col("w_exit") > pl.col("formation_date")) & (pl.col("w_entry") < pl.col("formation_date")))
                 .select(KEY).unique().with_columns(pl.lit(True).alias("_open")))
    succ = pl.read_csv(SUCC, infer_schema_length=0).select("provider_symbol").unique().with_columns(pl.lit(True).alias("_succ"))
    sig = sig.join(open_rows, on=KEY, how="left").join(succ, on="provider_symbol", how="left").with_columns(
        pl.when(pl.col("_open").is_not_null() & pl.col("_succ").is_not_null()).then(pl.lit("ambas"))
        .when(pl.col("_open").is_not_null()).then(pl.lit("janela_ainda_aberta"))
        .when(pl.col("_succ").is_not_null()).then(pl.lit("sucessao")).otherwise(pl.lit("outra")).alias("causa"))
    bad_sig = sig.filter(pl.col("causa") == "outra")
    sig.select(KEY + ["provider_symbol", "causa", "mom_12_1", "mom_12_1__b", "beta_capm", "beta_capm__b", "beta_months", "beta_months__b",
                      "beta_months_predecessor", "beta_months_excluded", "beta_months_excluded__b"]).sort(KEY).write_csv(O / "sinais_alterados_v12_4.csv")
    result = {
        "linhas": pb.height, "retornos_valores_identicos": same_values, "colunas_novas": sorted(new_cols), "colunas_alteradas": changed,
        "colunas_fora_do_permitido": other, "pontas_b3": {"linhas": st.height, "fora_da_regra": bad_status.height,
                                                          "por_companhia": dict(st.group_by("company_id").len().sort("len", descending=True).head(15).iter_rows())},
        "market_value": {"alterado": mv.height, "fora_das_units": bad_mv.height},
        "sinais": {"linhas_alteradas": sig.height, "por_causa": dict(sig.group_by("causa").len().sort("causa").iter_rows()),
                   "momento_nulo_novo": sig.filter(pl.col("mom_12_1").is_not_null() & pl.col("mom_12_1__b").is_null()).height,
                   "momento_que_deixa_de_ser_nulo": sig.filter(pl.col("mom_12_1").is_null() & pl.col("mom_12_1__b").is_not_null()).height,
                   "beta_nulo_novo": sig.filter(pl.col("beta_capm").is_not_null() & pl.col("beta_capm__b").is_null()).height,
                   "beta_que_deixa_de_ser_nulo": sig.filter(pl.col("beta_capm").is_null() & pl.col("beta_capm__b").is_not_null()).height,
                   "fora_das_causas": bad_sig.height,
                   "linhas_com_beta_ou_retorno_ajustado_alterado_incluindo_safra_nefin": factors_only},
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "painel_formacao.parquet", B / "painel_formacao.parquet", UNITS]},
        "code_sha256": compute_file_sha256(Path(__file__)),
    }
    (O / "trava_formacao_v12_4.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if other or not same_values or bad_status.height or bad_mv.height or bad_sig.height:
        raise SystemExit("diferença fora do permitido")


if __name__ == "__main__":
    main()
