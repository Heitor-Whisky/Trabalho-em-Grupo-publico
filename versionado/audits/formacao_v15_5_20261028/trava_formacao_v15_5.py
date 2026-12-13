"""Trava da formação v15.5 contra a formação v15.3 (painel) e a v15.1 (demais saídas): só mudam o momento, o beta e o que deriva deles.

Executar da raiz, depois da formação v15.5: python data/audits/formacao_v15_5_20261028/trava_formacao_v15_5.py
painel_formacao.parquet contra o da formação v15.3 (a v15.1 com o valor de mercado da capitalização v15.3): as mesmas chaves, colunas e
tipos; cada coluna fora de SIGNAL_COLUMNS célula a célula igual (nulos iguais; números com tolerância relativa de 1e-12 e absoluta de
1e-14, o ruído do mínimo quadrado: o beta_ff3_smb da PDTC3 30/06/2020, −3,2e-5, muda 4e-16 entre duas rodadas). Nas colunas
de SIGNAL_COLUMNS, lista as linhas que mudam, com o motivo provável (sucessão da companhia em sucessoes_liquidez_v12_1.csv, momento
encadeado, ou outro). As demais saídas da formação (retornos, demonstrações anteriores, seleção, candidatos, calendário, correções)
contra as da formação v15.1: tabelas iguais célula a célula, depois de ordenadas (por_data.csv sai em outra ordem de linhas a cada
rodada). Falha com qualquer outra diferença.
Saídas nesta pasta: trava_formacao_v15_5.json e linhas_alteradas_formacao_v15_5.csv.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
NEW = O / "resultado"
V153 = ROOT / "data/audits/formacao_v15_3_20261027/resultado/painel_formacao.parquet"
V151 = ROOT / "data/audits/formacao_v15_1_20261026/resultado"
SUCCESSIONS = ROOT / "data/audits/formacao_v12_1_20261017/sucessoes_liquidez_v12_1.csv"
KEY = ["company_id", "formation_date"]
SIGNAL_COLUMNS = {"mom_12_1", "mom_start_date", "mom_end_date", "mom_adjustment", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml",
                  "beta_months", "beta_months_replaced", "beta_months_excluded", "beta_months_predecessor", "beta_months_previous_selection",
                  "signal_adjusted", "ret_capm_3m", "ret_ff3_3m"}
OTHER_OUTPUTS = ["retornos_formacao.parquet", "demonstracoes_anteriores.parquet", "candidatos_liquidez.parquet", "calendario.parquet",
                 "selecao_instrumentos.csv", "correcoes_retorno.csv", "instrumentos_sem_yahoo.csv", "por_data.csv"]


def read(p):
    return pl.read_csv(p, infer_schema_length=0) if p.suffix == ".csv" else pl.read_parquet(p)


def diff_mask(a, b):
    """Cells of two aligned series that differ (nulls equal, floats within 1e-12 relative plus 1e-14 absolute, inf equal to inf)."""
    if a.dtype in (pl.Float64, pl.Float32):
        same = (a.is_null() & b.is_null()) | (a == b).fill_null(False) | (a.is_nan() & b.is_nan()).fill_null(False) | \
               ((a - b).abs() <= 1e-12 * (a.abs() + b.abs()) + 1e-14).fill_null(False)
        return ~same
    if a.dtype.is_nested():
        a, b = (s.map_elements(repr, return_dtype=pl.String, skip_nulls=False) for s in (a, b))
    return ~((a == b).fill_null(False) | (a.is_null() & b.is_null()))


def compare_tables(a, b, allowed=frozenset(), keys=None):
    out = {"linhas": {"antes": a.height, "v15_5": b.height}, "colunas_iguais": a.columns == b.columns, "tipos_iguais": a.schema == b.schema}
    if not (out["colunas_iguais"] and a.height == b.height):
        out["ok"] = False
        return out, None
    if keys:
        a, b = a.sort(keys), b.sort(keys)
        out["chaves_iguais"] = a.select(keys).equals(b.select(keys))
    else:  # no key: the same rows in any order
        a, b = a.sort(a.columns), b.sort(b.columns)
    changed, masks = {}, {}
    for c in a.columns:
        m = diff_mask(a[c], b[c])
        if m.any():
            changed[c] = int(m.sum())
            masks[c] = m
    out["celulas_diferentes"] = changed
    out["fora_do_permitido"] = sorted(set(changed) - set(allowed))
    out["ok"] = out["tipos_iguais"] and out.get("chaves_iguais", True) and not out["fora_do_permitido"]
    return out, (a, b, masks)


def main():
    a, b = read(V153), read(NEW / "painel_formacao.parquet")
    res = {"painel_formacao.parquet": None}
    panel, aligned = compare_tables(a, b, SIGNAL_COLUMNS, KEY)
    res["painel_formacao.parquet"] = panel
    rows = pl.DataFrame()
    if aligned is not None:
        a, b, masks = aligned
        any_change = pl.Series([False] * a.height)
        for m in masks.values():
            any_change = any_change | m
        succ = read(SUCCESSIONS)
        succ_symbols = set(succ["provider_symbol"].to_list())
        rows = a.filter(any_change).select(KEY + ["provider_symbol"]).with_columns(
            pl.Series("colunas", [", ".join(sorted(c for c, m in masks.items() if m[i])) for i in range(a.height) if any_change[i]]))
        changed = b.filter(any_change)
        before = a.filter(any_change)
        rows = rows.with_columns(
            pl.col("provider_symbol").is_in(sorted(succ_symbols)).alias("sucessao"),
            pl.Series("mom_adjustment_v15_3", before["mom_adjustment"] if "mom_adjustment" in before.columns else [None] * before.height),
            pl.Series("mom_adjustment_v15_5", changed["mom_adjustment"] if "mom_adjustment" in changed.columns else [None] * changed.height),
            pl.Series("beta_months_v15_3", before["beta_months"]), pl.Series("beta_months_v15_5", changed["beta_months"]),
            pl.Series("beta_capm_v15_3", before["beta_capm"]), pl.Series("beta_capm_v15_5", changed["beta_capm"]),
            pl.Series("mom_12_1_v15_3", before["mom_12_1"]), pl.Series("mom_12_1_v15_5", changed["mom_12_1"]))
        rows = rows.with_columns(pl.when(pl.col("sucessao")).then(pl.lit("sucessao_mes_unico"))
                                 .when((pl.col("mom_adjustment_v15_3") == "segmentos_encadeados") | (pl.col("mom_adjustment_v15_5") == "segmentos_encadeados"))
                                 .then(pl.lit("momento_encadeado")).otherwise(pl.lit("outro")).alias("motivo"))
        rows.write_csv(O / "linhas_alteradas_formacao_v15_5.csv")
        panel["linhas_alteradas"] = rows.height
        panel["linhas_por_motivo"] = dict(sorted(rows["motivo"].value_counts().iter_rows()))
        panel["companhias_alteradas"] = rows["company_id"].n_unique()
        panel["beta_months_acima_de_60"] = int(b.filter(pl.col("beta_months") > 60).height)
        panel["ok"] = panel["ok"] and panel["linhas_por_motivo"].get("outro", 0) == 0 and panel["beta_months_acima_de_60"] == 0
    for name in OTHER_OUTPUTS:
        if not (V151 / name).exists() and not (NEW / name).exists():
            continue
        if not (V151 / name).exists() or not (NEW / name).exists():
            res[name] = {"ok": False, "ausente": True}
            continue
        if compute_file_sha256(V151 / name) == compute_file_sha256(NEW / name):
            res[name] = {"ok": True, "identico_byte_a_byte": True}
            continue
        res[name], _ = compare_tables(read(V151 / name), read(NEW / name))
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict))
    res["code_sha256"] = compute_file_sha256(Path(__file__))
    (O / "trava_formacao_v15_5.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a formação v15.5 difere além do momento e do beta (trava_formacao_v15_5.json)")


if __name__ == "__main__":
    main()
