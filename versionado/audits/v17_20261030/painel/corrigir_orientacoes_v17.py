"""Atualiza a aba Como usar do painel v17 (orientacoes.json): o caminho da rodada em "Fontes e reprodução" e os avisos do ticker e da IGB.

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
NOTES = [
    {"assunto": "Ticker", "orientacao": ("A coluna ticker está vazia em 7.653 das 19.229 linhas, inclusive em todas depois de 30/09/2025: o release só carrega a coluna adiante. Filtre por company_id. "
                                         "A base de pesquisa não é afetada.")},
    {"assunto": "IGB em 2011", "orientacao": ("Na IGB, o TTM das referências de 03, 06 e 09/2011 mistura escalas: os ITR foram corrigidos e a DFP 2010 não. Não use essas células. A companhia só entra na "
                                              "base de pesquisa a partir de 2013.")}]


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
    known = {x["assunto"] for x in guide}
    missing = [x for x in NOTES if x["assunto"] not in known]
    if missing:
        at = next(i for i, x in enumerate(guide) if x["assunto"] == "Como ler ausências")
        guide[at + 1:at + 1] = missing
        record += [{"assunto": x["assunto"], "antes": None, "depois": x["orientacao"]} for x in missing]
        GUIDE.write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
        RECORD.write_text(json.dumps((json.loads(RECORD.read_text("utf8")) if RECORD.exists() else []) + record, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({"assuntos": len(guide), "corrigidos": len(record)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
