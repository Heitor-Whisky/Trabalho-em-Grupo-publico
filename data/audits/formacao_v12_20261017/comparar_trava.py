"""Trava da formação v12 (insumos da v12, painel contábil da v11.2, chaves novas desligadas) contra a formação v11.2.

Executar da raiz, depois de `python -m marketdata.cli formation data/audits/formacao_v12_20261017/formacao_v12_trava.json`:
    python data/audits/formacao_v12_20261017/comparar_trava.py
Compara célula a célula painel_formacao.parquet de resultado_trava com o de data/audits/formacao_v11_2_20261005/resultado.
Toda diferença tem de ser do D1 (Ambev S.A. BR_CVM_023264 e IMC BR_CVM_023574, cujos candidatos começam no próprio ISIN):
- linhas com o instrumento perdido: as formações em que o ticker da sucessora ainda não tem um ano de liquidez;
- occurrence_start e predecessor_ticker: o início da ocorrência passa a ser o do próprio ISIN, sem antecessor;
e nenhuma linha da base v11.4 pode perder o instrumento (nelas só mudam as duas colunas descritivas da linhagem). Falha em qualquer outra diferença. Saída: trava.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/audits/formacao_v11_2_20261005/resultado/painel_formacao.parquet"
B = O / "resultado_trava/painel_formacao.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet"
KEY = ["company_id", "formation_date"]
D1 = {"BR_CVM_023264": "2013-11-11", "BR_CVM_023574": "2015-03-31"}
LINEAGE_ONLY = {"occurrence_start", "predecessor_ticker"}


def main():
    a, b = pl.read_parquet(A), pl.read_parquet(B)
    if a.columns != b.columns or a.height != b.height:
        raise ValueError("colunas ou linhas diferentes")
    j = a.join(b, on=KEY, how="full", suffix="_v12", nulls_equal=True)
    if j.height != a.height:
        raise ValueError("chaves diferentes")
    changed = {}
    for c in a.columns:
        if c in KEY:
            continue
        d = j.filter(~pl.col(c).eq_missing(pl.col(c + "_v12"))).select(KEY)
        if d.height:
            changed[c] = d
    rows = pl.concat(list(changed.values())).unique().sort(KEY)
    other = rows.filter(~pl.col("company_id").is_in(list(D1)))
    if other.height:
        raise ValueError(f"diferença fora do D1: {other.head(5).rows()}")
    lineage_rows = pl.concat([v for k, v in changed.items() if k in LINEAGE_ONLY]).unique()
    instrument_rows = pl.concat([v for k, v in changed.items() if k not in LINEAGE_ONLY]).unique().sort(KEY)
    lost = b.join(instrument_rows, on=KEY).select(KEY + ["return_status_3m", "occurrence_start"])
    if lost.filter(pl.col("return_status_3m") != "no_instrument").height:
        raise ValueError("linha do D1 alterada sem perder o instrumento")
    ok_start = b.join(lineage_rows, on=KEY).with_columns(pl.col("company_id").replace_strict(D1).alias("_start"))
    if ok_start.filter(pl.col("occurrence_start") != pl.col("_start")).height or ok_start["predecessor_ticker"].drop_nulls().len():
        raise ValueError("início da ocorrência do D1 diferente do início do próprio ISIN")
    base = pl.read_parquet(BASE, columns=KEY).with_columns(pl.col("formation_date").cast(pl.Date))
    base_hit = base.join(rows, on=KEY).height
    if base.join(instrument_rows, on=KEY).height:
        raise ValueError("linha da base v11.4 perde o instrumento pelo D1")
    # occurrence_start e predecessor_ticker são descritivos na base (o filtro de janela dentro da ocorrência continua verdadeiro: as
    # linhas da base começam depois do início do próprio ISIN)
    if base.join(rows, on=KEY).join(b.select(KEY + ["occurrence_start"]), on=KEY).filter(
            pl.col("formation_date") < pl.col("occurrence_start").str.to_date()).height:
        raise ValueError("linha da base v11.4 anterior ao início da ocorrência")
    out = {"linhas": a.height, "linhas_alteradas": rows.height, "colunas_alteradas": {k: v.height for k, v in changed.items()},
           "linhas_que_perdem_o_instrumento": [{**r, "formation_date": str(r["formation_date"])} for r in lost.to_dicts()],
           "linhas_so_com_linhagem": lineage_rows.height - instrument_rows.height,
           "linhas_da_base_v11_4_so_com_linhagem": base_hit,
           "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [A, B, BASE]},
           "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in out.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
