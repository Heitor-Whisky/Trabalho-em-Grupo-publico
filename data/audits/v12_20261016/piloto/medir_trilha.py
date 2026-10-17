"""Tamanho da trilha de cálculo no piloto da fase 1 (item 1.2, basis_evidence_scope consulted): A (chaves desligadas) contra B.

Executar da raiz: python data/audits/v12_20261016/piloto/medir_trilha.py   (grava trilha.json nesta pasta)
Mede o texto de calculation_json do painel longo (soma em 64 bits; a soma de len_bytes em 32 bits estoura acima de 4 GB),
o tamanho do arquivo do painel longo e o das partições da etapa current.
"""
import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
EXEC = Path("C:/motor_execucoes/v12_piloto")


def main():
    out = {}
    for run in ("pit", "restated"):
        out[run] = {}
        for label in ("A", "B"):
            root = EXEC / f"{run}_{label}/regeneracao"
            text = pl.scan_parquet(root / "analytical_long.parquet").select(
                pl.col("calculation_json").str.len_bytes().cast(pl.Int64).sum()).collect().item()
            out[run][label] = {"texto_da_trilha_mb": round(text / 1e6, 1),
                               "painel_longo_mb": round((root / "analytical_long.parquet").stat().st_size / 1e6, 1),
                               "particoes_current_mb": round(sum(p.stat().st_size for p in (root / "current/companies").glob("*.parquet")) / 1e6, 1)}
        a, b = out[run]["A"], out[run]["B"]
        out[run]["reducao"] = {k: f"{1 - b[k] / a[k]:.0%}" for k in a}
    (HERE / "trilha.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
