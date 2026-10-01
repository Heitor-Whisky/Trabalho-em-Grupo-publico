"""Catálogo de metadados v2: v1 + correções de DT_INI_EXERC de janelas anuais de DFP.

Executar da raiz: python data/audits/v10b_20260930/gerar_catalogo_datas.py

Critério (por documento DFP e janela que termina num encerramento de exercício):
a janela publicada começa depois do início padrão de doze meses (ex.: 2018-12-01
ou 2018-01-31 para um exercício encerrado em 2018-12-31). A data de início é
corrigida para o padrão somente com evidência estruturada da CVM:

E1  outro documento publica a janela padrão do mesmo período com valor idêntico
    (tipicamente o comparativo do DFP seguinte); disponível no recebimento dele.
E2  somente para o padrão de digitação (janela aparente de até 62 dias, ex.:
    início 2018-12-01, ou início fora do dia 1, ex.: 2018-01-31): a receita
    (3.01) da janela é >= receita de 9M do mesmo exercício e <= 2x ela. Uma
    janela aparente curta não pode superar 9M. Disponível no recebimento mais
    tardio entre o DFP e o ITR de 9M.

Janelas de vários meses que começam no dia 1 (ex.: transição de exercício
abril–dezembro) só são corrigidas com E1: podem ser períodos curtos legítimos.

Primeiros exercícios curtos (empresa constituída no ano) não passam em E2 e não
são corrigidos. Valores, contas e escopos nunca mudam; só start_date.
"""
import calendar
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V1 = ROOT / "data/audits/continuidade_fundamentos_B_20260918/frozen_run_v1/documentary_metadata_v1.json"
RUN = json.loads((ROOT / "data/audits/v10a_20260929/run_completo.json").read_text(encoding="utf8"))
DOCS = ROOT / "data/research/round6/documents.parquet"
RAW = [ROOT / "data/research/round3/raw", ROOT / "data/raw/cvm/dfp", ROOT / "data/raw/cvm/itr"]
COLS = ["canonical_id", "company_id", "document_key", "document_type", "reference_date", "filing_version", "filing_date",
        "statement_type", "account_code", "consolidated", "currency", "scale", "exercise_order", "start_date", "end_date",
        "analytic_value", "source_file", "source_sha256"]


def standard_start(end):
    """Day after the same month-end one year earlier (handles February and leap years)."""
    e = date.fromisoformat(end)
    prior = date(e.year - 1, e.month, calendar.monthrange(e.year - 1, e.month)[1])
    return (prior + timedelta(days=1)).isoformat()


def locate(name, sha):
    for base in RAW:
        path = base / name
        if path.is_file():
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() == sha:
                    return path
    return None


def main():
    rows = pl.concat([pl.scan_parquet(s["accounts"]).select(COLS).collect() for s in RUN["stages"]]).unique("canonical_id")
    flows = rows.filter(pl.col("start_date").is_not_null() & pl.col("statement_type").is_in(["DRE", "DRA", "DFC_MI", "DFC_MD", "DVA"]))
    dfp = flows.filter(pl.col("document_type") == "DFP")
    # Candidate windows: end at a fiscal year end the DFP reports, start later than the standard start.
    ends = dfp.select("document_key", "end_date").unique()
    odd = dfp.with_columns(pl.col("end_date").map_elements(standard_start, return_dtype=pl.String).alias("standard_start")).filter(
        (pl.col("start_date") > pl.col("standard_start")) & (pl.col("end_date").str.slice(0, 4).cast(pl.Int32) >= pl.col("reference_date").str.slice(0, 4).cast(pl.Int32) - 1))
    windows = odd.select("company_id", "document_key", "filing_date", "consolidated", "start_date", "end_date", "standard_start").unique()
    revenue = flows.filter(pl.col("account_code") == "3.01")
    decisions = []
    for w in windows.iter_rows(named=True):
        key = dict(company_id=w["company_id"], consolidated=w["consolidated"])
        odd_rev = revenue.filter((pl.col("document_key") == w["document_key"]) & (pl.col("consolidated") == w["consolidated"])
                                 & (pl.col("start_date") == w["start_date"]) & (pl.col("end_date") == w["end_date"]))
        # E1: the standard window of the same period elsewhere with identical values for every shared account.
        mine = odd.filter((pl.col("document_key") == w["document_key"]) & (pl.col("consolidated") == w["consolidated"])
                          & (pl.col("start_date") == w["start_date"]) & (pl.col("end_date") == w["end_date"]))
        other = flows.filter((pl.col("company_id") == w["company_id"]) & (pl.col("consolidated") == w["consolidated"])
                             & (pl.col("start_date") == w["standard_start"]) & (pl.col("end_date") == w["end_date"])
                             & (pl.col("document_key") != w["document_key"]))
        e1 = None
        if other.height:
            shared = mine.join(other, on=["statement_type", "account_code"], suffix="_other")
            for doc, group in shared.group_by("document_key_other"):
                if group.height >= 3 and (group["analytic_value"] == group["analytic_value_other"]).all():
                    filed = group["filing_date_other"][0]
                    e1 = dict(evidence="E1_standard_window_identical_values", document=doc[0], accounts=group.height, available=filed)
                    break
        e2 = None
        fiscal_start = w["standard_start"]
        # 9M end: month-end three months before the fiscal year end.
        e = date.fromisoformat(w["end_date"])
        y9, mo9 = divmod(e.year * 12 + e.month - 1 - 3, 12)
        end9 = date(y9, mo9 + 1, calendar.monthrange(y9, mo9 + 1)[1]).isoformat()
        nine = revenue.filter((pl.col("company_id") == w["company_id"]) & (pl.col("consolidated") == w["consolidated"])
                              & (pl.col("start_date") == fiscal_start) & (pl.col("end_date") == end9))
        apparent_days = (date.fromisoformat(w["end_date"]) - date.fromisoformat(w["start_date"])).days + 1
        typo_pattern = apparent_days <= 62 or not w["start_date"].endswith("-01")
        if typo_pattern and odd_rev.height and nine.height:
            a, b = odd_rev["analytic_value"][0], nine.sort("filing_date")["analytic_value"][-1]
            if a is not None and b is not None and b > 0 and b <= a <= 2 * b:
                e2 = dict(evidence="E2_revenue_at_least_nine_months_same_fiscal_year", revenue_window=str(a), revenue_9m=str(b),
                          nine_months_document=nine.sort("filing_date")["document_key"][-1],
                          available=max(w["filing_date"], nine.sort("filing_date")["filing_date"][-1]))
        chosen = e2 or e1
        decisions.append({**w, "e1": json.dumps(e1) if e1 else None, "e2": json.dumps(e2) if e2 else None,
                          "decision": "correct_start" if chosen else "keep", "evidence_available_date": chosen["available"] if chosen else None})
    decisions = pl.DataFrame(decisions, infer_schema_length=None)
    decisions.write_parquet(OUT / "decisoes_datas_inicio.parquet")
    docs = pl.read_parquet(DOCS).select("document_key", "source_file", "source_sha256")
    catalog = json.loads(V1.read_text(encoding="utf8"))
    catalog["version"] = "continuity-documentary-dates-2-dfp-annual-start"
    rules = []
    approved = decisions.filter(pl.col("decision") == "correct_start")
    targets = odd.join(approved.select("document_key", "consolidated", "start_date", "end_date", "e1", "e2", "evidence_available_date"),
                       on=["document_key", "consolidated", "start_date", "end_date"])
    for r in targets.iter_rows(named=True):
        meta = docs.filter(pl.col("document_key") == r["document_key"]).row(0, named=True)
        path = locate(meta["source_file"][0], meta["source_sha256"][0])
        if path is None:
            raise SystemExit("Arquivo CVM de origem não localizado: " + str(meta["source_file"]))
        evidence = json.loads(r["e2"] or r["e1"])
        rules.append({"rule_id": "dfp-annual-start-" + r["canonical_id"][:20],
            "match": {k: r[k] for k in ["canonical_id", "company_id", "document_key", "filing_version", "statement_type", "account_code",
                                        "consolidated", "currency", "scale", "exercise_order", "start_date", "end_date"]},
            "changes": {"start_date": standard_start(r["end_date"])}, "status": "approved",
            "reason": ("DT_INI_EXERC da janela anual do DFP publicado depois do início do exercício; corrigido para o início "
                       "padrão de doze meses com evidência estruturada " + evidence["evidence"] + ". Valor, conta e escopo inalterados."),
            "source": {"uri": "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/" + path.name, "local_file": str(path.relative_to(ROOT)),
                       "sha256": meta["source_sha256"][0], "locator": json.dumps(evidence, ensure_ascii=False),
                       "availability_basis": "Recebimento CVM do documento que contém a evidência"},
            "evidence_available_date": evidence["available"], "reviewed_at": "2026-09-30"})
    catalog["rules"] = catalog["rules"] + rules
    (OUT / "documentary_metadata_v2.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf8")
    summary = {"windows": decisions.height, "corrected_windows": approved.height, "rules": len(rules),
               "by_evidence": {"E2": approved.filter(pl.col("e2").is_not_null()).height, "E1_only": approved.filter(pl.col("e2").is_null()).height},
               "companies": approved["company_id"].n_unique(), "kept": decisions.filter(pl.col("decision") == "keep").select("company_id", "start_date", "end_date").to_dicts()}
    (OUT / "catalogo_datas_resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "kept"}, ensure_ascii=False), "| mantidas:", len(summary["kept"]))


if __name__ == "__main__":
    main()
