# -*- coding: utf-8 -*-
"""E07 - critério E2 do catálogo de datas v2 (v10b) reavaliado com a informação conhecida no recebimento do DFP.

Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos/02_e2_no_corte.py

O gerador da v10b (data/audits/v10b_20260930/gerar_catalogo_datas.py) aprova a correção de DT_INI_EXERC de janelas
anuais de DFP com E2 (receita da janela >= receita de 9M do mesmo exercício e <= 2x) e diz, na docstring, que a evidência
fica disponível "no recebimento mais tardio entre o DFP e o ITR de 9M". O código, porém, usa o 9M da versão mais recente
(nine.sort('filing_date')[-1]), em geral o comparativo do ITR do ano seguinte; a evidência fica datada meses depois do
DFP e a correção não vale nas formações seguintes.

Aqui o E2 é recalculado para cada janela que a v10b corrigiu ou manteve:
  - e2_no_corte: com o 9M já recebido até o recebimento do DFP (ITR de 30/09 do mesmo exercício);
  - e2_disponibilidade_minima: max(recebimento do DFP, primeiro recebimento de um 9M do mesmo exercício que satisfaça E2),
    a regra da docstring; comparada com a data usada pela v10b.
Somente leitura; grava e2_no_corte.csv nesta pasta.
"""
import calendar
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
DEC = ROOT / "data/audits/v10b_20260930/decisoes_datas_inicio.parquet"
CAND = [ROOT / f"data/audits/v10g_20261003/{s}_candidate_accounts_v10g.parquet" for s in ("current", "legacy", "basic")]


def end_nine_months(end):
    y, m = int(end[:4]), int(end[5:7])
    yy, mm = divmod(y * 12 + m - 1 - 3, 12)
    return f"{yy:04d}-{mm + 1:02d}-{calendar.monthrange(yy, mm + 1)[1]:02d}"


def main():
    dec = pl.read_parquet(DEC)
    cos = dec["company_id"].unique().to_list()
    rev = pl.concat([pl.scan_parquet(f).filter(pl.col("company_id").is_in(cos) & (pl.col("statement_type") == "DRE")
                                               & (pl.col("account_code") == "3.01")).select(
        ["canonical_id", "company_id", "document_key", "document_type", "filing_date", "consolidated", "start_date", "end_date",
         "analytic_value"]).collect() for f in CAND]).unique("canonical_id")
    rows = []
    for w in dec.iter_rows(named=True):
        end9 = end_nine_months(w["end_date"])
        win = rev.filter((pl.col("document_key") == w["document_key"]) & (pl.col("consolidated") == w["consolidated"])
                         & (pl.col("start_date") == w["start_date"]) & (pl.col("end_date") == w["end_date"]))
        nine_all = rev.filter((pl.col("company_id") == w["company_id"]) & (pl.col("consolidated") == w["consolidated"])
                              & (pl.col("start_date") == w["standard_start"]) & (pl.col("end_date") == end9)).sort("filing_date")
        nine = nine_all.filter(pl.col("filing_date") <= w["filing_date"])
        a = win["analytic_value"][0] if win.height else None
        b = nine["analytic_value"][-1] if nine.height else None
        days = (pl.Series([w["end_date"]]).str.to_date() - pl.Series([w["start_date"]]).str.to_date()).dt.total_days()[0] + 1
        typo = days <= 62 or not w["start_date"].endswith("-01")
        ok = bool(typo and a is not None and b is not None and b > 0 and b <= a <= 2 * b)
        first = None
        if typo and a is not None:
            for n in nine_all.iter_rows(named=True):
                v = n["analytic_value"]
                if v is not None and v > 0 and v <= a <= 2 * v:
                    first = n
                    break
        minima = max(w["filing_date"], first["filing_date"]) if first else None
        rows.append({**{k: w[k] for k in ("company_id", "document_key", "filing_date", "consolidated", "start_date", "end_date",
                                          "standard_start", "decision", "evidence_available_date")},
                     "dias_aparentes": days, "padrao_digitacao": typo, "receita_janela": None if a is None else str(a),
                     "receita_9m_no_corte": None if b is None else str(b),
                     "documento_9m_no_corte": nine["document_key"][-1] if nine.height else None,
                     "recebimento_9m_no_corte": nine["filing_date"][-1] if nine.height else None,
                     "e2_no_corte": ok, "disponibilidade_proposta": w["filing_date"] if ok else None,
                     "e2_primeiro_9m_documento": first["document_key"] if first else None,
                     "e2_disponibilidade_minima": minima,
                     "antecipa_v10b": bool(minima and w["evidence_available_date"] and minima < w["evidence_available_date"])})
    out = pl.DataFrame(rows, infer_schema_length=None).sort(["company_id", "document_key", "consolidated"])
    out.write_csv(OUT / "e2_no_corte.csv")
    print(out.group_by(["decision", "e2_no_corte", "antecipa_v10b"]).len().sort(["decision", "e2_no_corte", "antecipa_v10b"]))
    return out


if __name__ == "__main__":
    main()
