"""Trava da formação v13 contra a v12.4: só podem mudar as colunas do painel contábil nas companhias com mudança documentada e os sinais de
mercado dos papéis com barra mensal comprovada só pela B3.

Executar da raiz, depois da formação v13: python data/audits/formacao_v13_20261018/comparar_formacao_v13.py
Compara painel_formacao.parquet e retornos_formacao.parquet de resultado/ com os da v12.4 (data/audits/formacao_v12_4_20261018/resultado):
- retornos: idênticos (mesmas pontas, preços, status e fontes);
- painel: as mesmas linhas e colunas; cada coluna diferente é
  - sinal de mercado (momento, betas, retornos ajustados, factor_status_3m e marcas de ajuste), só em papéis com algum pregão de fim de mês
    sem volume positivo no Yahoo e com negócio na B3 (signal_b3_trades); ou
  - a identificação da política de comparabilidade, em todas as linhas (allowed_columns do release); ou
  - qualquer outra coluna, só nas companhias com mudança documentada no painel v13 (allowed_changes de release_panel_v13.json).
Qualquer outra diferença faz o script falhar. Saídas: trava_formacao_v13.json e sinais_alterados_v13.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v12_4_20261018/resultado"
B = O / "resultado"
RELEASE = ROOT / "data/audits/v13_20261018/painel/release_panel_v13.json"
CFG = O / "formacao_v13.json"
KEY = ["company_id", "formation_date"]
POLICY = {"comparability_policy", "comparability_policy_version", "comparability_policy_sha256"}
SIGNALS = {"mom_12_1", "mom_start_date", "mom_end_date", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months", "ret_capm_3m",
           "ret_ff3_3m", "factor_status_3m", "mom_adjustment", "beta_months_replaced", "beta_months_excluded", "signal_adjusted", "beta_months_predecessor"}


def differs(x, y, dtype):
    d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
    if dtype in (pl.Float64, pl.Float32):
        d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
    return d


def b3_only_symbols():
    """Symbols with a session where the provider volume is not positive and the B3 records a trade (the bars signal_b3_trades adds)."""
    cfg = json.loads(CFG.read_text("utf8"))
    at = lambda p: (O / p).resolve()
    trades = pl.read_parquet(at(cfg["inputs"]["liquidity_volumes"]), columns=["provider_symbol", "date", "quantity"]).filter(pl.col("quantity") > 0)
    prices = pl.read_parquet(at(cfg["inputs"]["prices"]), columns=["provider_symbol", "date", "volume"])
    t = trades.select("provider_symbol", pl.col("date").cast(prices.schema["date"]))
    return set(prices.filter(~(pl.col("volume") > 0).fill_null(False)).join(t, on=["provider_symbol", "date"], how="semi")["provider_symbol"].unique().to_list())


def main():
    ra, rb = pl.read_parquet(A / "retornos_formacao.parquet"), pl.read_parquet(B / "retornos_formacao.parquet")
    same_returns = ra.equals(rb)
    pa, pb = pl.read_parquet(A / "painel_formacao.parquet"), pl.read_parquet(B / "painel_formacao.parquet")
    if set(pa.columns) != set(pb.columns) or pa.height != pb.height:
        raise SystemExit(f"colunas ou linhas diferentes: {set(pa.columns) ^ set(pb.columns)}, {pa.height} x {pb.height}")
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    symbols = b3_only_symbols()
    j = pa.join(pb, on=KEY, how="inner", suffix="__b")
    rows, bad = [], {}
    for c in [c for c in pa.columns if c not in KEY]:
        hit = j.filter(differs(pl.col(c), pl.col(c + "__b"), pa.schema[c]))
        if not hit.height:
            continue
        if c in POLICY:
            outside = hit.head(0)  # the comparability policy B v13 identifies every row (allowed_columns of the release)
        elif c in SIGNALS:
            outside = hit.filter(~pl.col("provider_symbol").is_in(list(symbols)) & ~pl.col("company_id").is_in(list(allowed)))
        else:
            outside = hit.filter(~pl.col("company_id").is_in(list(allowed)))
        rows.append({"coluna": c, "celulas": hit.height, "companhias": hit["company_id"].n_unique(), "fora_do_permitido": outside.height})
        if outside.height:
            bad[c] = outside.select(KEY + ["provider_symbol"]).head(5).rows()
    sig = j.filter(pl.any_horizontal([differs(pl.col(c), pl.col(c + "__b"), pa.schema[c]) for c in ["mom_12_1", "beta_capm", "beta_months"]]))
    sig.select(KEY + ["provider_symbol", "mom_12_1", "mom_12_1__b", "beta_capm", "beta_capm__b", "beta_months", "beta_months__b", "mom_adjustment",
                      "mom_adjustment__b"]).sort(KEY).write_csv(O / "sinais_alterados_v13.csv")
    result = {"linhas": pb.height, "retornos_identicos": same_returns, "colunas_alteradas": rows, "fora_do_permitido": bad,
              "sinais": {"linhas_alteradas": sig.height,
                         "momento_que_deixa_de_ser_nulo": sig.filter(pl.col("mom_12_1").is_null() & pl.col("mom_12_1__b").is_not_null()).height,
                         "momento_que_passa_a_nulo": sig.filter(pl.col("mom_12_1").is_not_null() & pl.col("mom_12_1__b").is_null()).height,
                         "beta_que_deixa_de_ser_nulo": sig.filter(pl.col("beta_capm").is_null() & pl.col("beta_capm__b").is_not_null()).height,
                         "beta_que_passa_a_nulo": sig.filter(pl.col("beta_capm").is_not_null() & pl.col("beta_capm__b").is_null()).height},
              "papeis_com_barra_so_na_b3": len(symbols), "companhias_documentadas": len(allowed),
              "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A / "painel_formacao.parquet", B / "painel_formacao.parquet", RELEASE]},
              "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_formacao_v13.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if bad or not same_returns:
        raise SystemExit("diferença fora do permitido")


if __name__ == "__main__":
    main()
