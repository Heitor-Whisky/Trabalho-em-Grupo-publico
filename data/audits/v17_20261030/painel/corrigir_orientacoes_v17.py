"""Atualiza a aba Como usar do painel v17 (orientacoes.json): o caminho da rodada em "Fontes e reprodução".

Executar da raiz, depois do release e antes do Excel: python data/audits/v17_20261030/painel/corrigir_orientacoes_v17.py
O release copia as orientações da v16.2, já corrigidas lá. orientacoes.json não entra em manifest.json (files), então a correção não muda nenhum
arquivo selado do release. A contagem de observações e de presença citada nas orientações herdadas é conferida contra o painel, e o script para
se ela não bater. Rodar de novo não muda nada.
Saída: orientacoes.json e, nesta pasta, corrigir_orientacoes_v17.json (antes e depois).
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[4]
X = ROOT / "data/exports/v17_20261030"
GUIDE = X / "orientacoes.json"
RECORD = Path(__file__).with_name("corrigir_orientacoes_v17.json")
OLD, NEW = "data/audits/v16_2_20261030", "data/audits/v17_20261030"


def main():
    panel = pl.read_parquet(X / "painel_fundamentos.parquet", columns=["company_id", "presence"])
    high = panel.filter(pl.col("presence") >= 0.95)
    assert (panel.height, panel["company_id"].n_unique()) == (19229, 429)
    assert (high.height, high["company_id"].n_unique()) == (8559, 235)
    guide = json.loads(GUIDE.read_text("utf8"))
    g = next(x for x in guide if x["assunto"] == "Fontes e reprodução")
    record = []
    if OLD in g["orientacao"]:
        record.append({"assunto": g["assunto"], "antes": g["orientacao"], "depois": g["orientacao"].replace(OLD, NEW)})
        g["orientacao"] = record[0]["depois"]
        GUIDE.write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
        RECORD.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf8")
    assert NEW in g["orientacao"]
    print(json.dumps({"assuntos": len(guide), "corrigidos": len(record)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
