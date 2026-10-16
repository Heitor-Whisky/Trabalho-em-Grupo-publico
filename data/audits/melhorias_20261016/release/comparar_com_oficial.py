"""Compara a entrega reproduzida pelo marketdata release-panel (saida_v11_2) com a entrega oficial do painel v11.2.

Executar da raiz, depois de: python -m marketdata release-panel data/audits/melhorias_20261016/release/release_panel_v11_2.json
Parquet com igualdade exata (e, se diferente, com as linhas ordenadas); demais arquivos byte a byte; manifest.json fica de fora
(data de criação e identidade do código). Grava comparacao_com_oficial.json nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
OFFICIAL, NEW = ROOT / "data/exports/v11_2_20261005", HERE / "saida_v11_2"


def main():
    result = {}
    for p in sorted(NEW.iterdir()):
        if p.name == "manifest.json" or not p.is_file():
            continue
        q = OFFICIAL / p.name
        if not q.exists():
            result[p.name] = "só na reprodução"
        elif p.suffix == ".parquet":
            a, b = pl.read_parquet(q), pl.read_parquet(p)
            result[p.name] = "igual" if a.equals(b) else ("mesmas_linhas_em_outra_ordem" if a.sort(a.columns).equals(b.sort(b.columns)) else "diferente")
        elif p.suffix == ".csv":
            a, b = pl.read_csv(q, infer_schema_length=0), pl.read_csv(p, infer_schema_length=0)
            result[p.name] = "igual" if a.equals(b) else ("mesmas_linhas_em_outra_ordem" if a.sort(a.columns).equals(b.sort(b.columns)) else "diferente")
        else:
            result[p.name] = "igual" if p.read_bytes() == q.read_bytes() else "diferente"
    only_official = sorted(q.name for q in OFFICIAL.iterdir() if q.suffix in (".parquet", ".csv", ".json") and q.name != "manifest.json" and not (NEW / q.name).exists())
    summary = {"arquivos": len(result), "iguais": sum(v == "igual" for v in result.values()), "outra_ordem": [k for k, v in result.items() if v == "mesmas_linhas_em_outra_ordem"],
               "diferentes": [k for k, v in result.items() if v in ("diferente", "só na reprodução")], "so_na_oficial": only_official, "detalhe": result}
    (HERE / "comparacao_com_oficial.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "detalhe"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
