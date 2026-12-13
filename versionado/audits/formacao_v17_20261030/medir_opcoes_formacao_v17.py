"""Medição das duas opções da formação v17 deixadas desligadas: signal_previous_selection_gaps e sibling_windows, cada uma numa formação à parte.

Executar da raiz, depois da formação v17: python data/audits/formacao_v17_20261030/medir_opcoes_formacao_v17.py
Cada opção é ligada sozinha em preparar_formacao_v17.py, sem tocar na configuração da entrega, e o painel resultante é comparado com resultado/ nas colunas de sinal.
Saída: medicao_opcoes_formacao_v17.json, com as células alteradas, as companhias e o que acontece na TIET em 2017.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
SIGNALS = ["beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months", "mom_12_1"]
KEY = ["company_id", "formation_date"]
_spec = importlib.util.spec_from_file_location("preparar_v17", O / "preparar_formacao_v17.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)


def measure(option):
    P.OPCOES_MEDICAO = {k: k == option for k in P.OPCOES_MEDICAO}
    P.main()
    run = subprocess.run([sys.executable, "-m", "marketdata", "formation", str(O / "formacao_v17_medicao.json")], capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(f"{option}: {run.stderr[-800:]}")
    a = pl.read_parquet(O / "resultado/painel_formacao.parquet", columns=KEY + SIGNALS)
    b = pl.read_parquet(O / "resultado_medicao/painel_formacao.parquet", columns=KEY + SIGNALS)
    j = a.join(b, on=KEY, suffix="_b")
    frames = []
    for c in SIGNALS:
        x, y = pl.col(c), pl.col(c + "_b")
        kind = pl.when(x.is_null() & y.is_not_null()).then(pl.lit("na_valor")).when(x.is_not_null() & y.is_null()).then(pl.lit("valor_na")).otherwise(pl.lit("valor_valor"))
        changed = (x.is_null() != y.is_null()) | ((x - y).abs() > 1e-9).fill_null(False)
        frames.append(j.filter(changed).select(*KEY, pl.lit(c).alias("coluna"), kind.alias("tipo"), x.cast(pl.Float64).alias("a"), y.cast(pl.Float64).alias("b")))
    d = pl.concat(frames)
    tiet = d.filter((pl.col("company_id") == "BR_CVM_018970") & (pl.col("formation_date").dt.year() == 2017) & (pl.col("coluna") == "beta_capm"))
    out = {"celulas": d.height, "companhias": d["company_id"].n_unique(), "por_coluna_tipo": d.group_by("coluna", "tipo").len().sort("coluna", "tipo").rows(),
           "beta_capm_tiet_2017": [[str(r[1]), r[3], r[4]] for r in tiet.rows()],
           "companhias_por_celulas": d.group_by("company_id").len().sort("len", descending=True).head(15).rows()}
    shutil.rmtree(O / "resultado_medicao")
    (O / "formacao_v17_medicao.json").unlink()
    return out


def main():
    result = {o: measure(o) for o in ("signal_previous_selection_gaps", "sibling_windows")}
    (O / "medicao_opcoes_formacao_v17.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False)[:3500])


if __name__ == "__main__":
    main()
