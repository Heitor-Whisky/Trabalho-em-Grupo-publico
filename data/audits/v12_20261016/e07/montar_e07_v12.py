"""Tarefas documentais do tema E07 para a v12 (item 1.5): Cemig 9M20 e 3T20, Camil fevereiro/2024 e datação E2.

Executar da raiz: python data/audits/v12_20261016/e07/montar_e07_v12.py
Saídas nesta pasta:
- regras_controle_e07_v12.json: 4 regras de correção da Cemig, no formato do catálogo de controles (entram no catálogo v4);
- documentary_metadata_v4.json: o catálogo de metadados v3 com as regras de período restantes da Camil e as datas E2 corrigidas;
- correcao_referencia_camil.json: a troca da data de referência do DFP 136924 (2024-02-28 para 2024-02-29), aplicada pela
  preparação da v12 no inventário de documentos e nas contas candidatas;
- montagem.json: entradas com sha256, contagens e conferências.

Cemig (ITR 3T21, doc. 109865): os comparativos de 9M20 e 3T20 têm o erro já corrigido no 9M21 pelo E07 — o formulário gravou em
3.11 a parcela dos não controladores e deixou 3.11.01 zerado. Valores do anexo 1 do mesmo protocolo (DRE consolidada, p.4 para
9M20 e p.5 para 3T20, em milhares): lucro 1.592.816 e 579.299; controladores 1.592.047 e 578.987; não controladores 769 e 312
(o 3.11.02 do formulário confere). A p.5 está renderizada em paginas/.

Camil (DFP 136924): o exercício terminou em 29/02/2024 (ano bissexto) e o formulário traz 2024-02-28. O E07 corrigiu as 30
janelas anuais usadas pelos TTMs seguintes; aqui entram as demais linhas do documento que terminam em 2024-02-28 (balanço e
outras janelas), com a mesma fonte, e a data de referência do documento.

E2 (catálogo de datas da v10b): a docstring do gerador manda datar pela "data mais tardia entre o DFP e o ITR de 9M", mas o código
usou o 9M da versão mais recente. Aqui cada regra E2 é datada por max(recebimento do DFP, primeiro recebimento de um 9M do mesmo
exercício que satisfaz E2), com as contas candidatas da v11.2.
"""
import calendar
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
E07 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
V3_CONTROLS = ROOT / "data/audits/v11_20261004/documentary_control_rules_v3.json"
V3_META = ROOT / "data/audits/v11_20261004/documentary_metadata_v3.json"
V11_2 = ROOT / "data/audits/v11_2_20261005"
CEMIG_PDF = E07 / "fontes/109865_anexo1.pdf"
CEMIG = {  # (início, fim, conta): (valor esperado do formulário, valor corrigido em reais, página)
    ("2020-01-01", "2020-09-30", "3.11"): ("769000", "1592816000", "p.4 (DRE consolidada, Jan a Set/2020 reapresentado: LUCRO LÍQUIDO DO PERÍODO 1.592.816; controladores 1.592.047; não controladores 769)"),
    ("2020-01-01", "2020-09-30", "3.11.01"): ("0", "1592047000", "p.4 (DRE consolidada, Jan a Set/2020 reapresentado: participação dos acionistas controladores 1.592.047)"),
    ("2020-07-01", "2020-09-30", "3.11"): ("312000", "579299000", "p.5 (DRE consolidada, Jul a Set/2020 reapresentado: LUCRO LÍQUIDO DO PERÍODO 579.299; controladores 578.987; não controladores 312)"),
    ("2020-07-01", "2020-09-30", "3.11.01"): ("0", "578987000", "p.5 (DRE consolidada, Jul a Set/2020 reapresentado: participação dos acionistas controladores 578.987)"),
}
CAMIL_DOC = "BR_CVM_024228|DFP|2024-02-28|1|136924"
SELECTORS = ['company_id', 'document_id', 'filing_version', 'statement_type', 'account_code',
             'consolidated', 'start_date', 'end_date', 'currency', 'scale', 'equity_column', 'exercise_order']
META_SELECTORS = ["canonical_id", "company_id", "document_key", "filing_version", "statement_type", "account_code", "consolidated",
                  "currency", "scale", "exercise_order", "start_date", "end_date"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def accounts(filter_expr, extra=()):
    cols = ["canonical_id", "document_key", "document_type", "filing_date", *SELECTORS, "analytic_value", *extra]
    return pl.concat([pl.scan_parquet(V11_2 / f"{n}_candidate_accounts_v11_2.parquet").filter(filter_expr).select(cols)
                      for n in ("basic", "legacy", "current")]).unique("canonical_id").collect()


def cemig_rules():
    rows = accounts((pl.col("document_id") == "109865") & (pl.col("statement_type") == "DRE") & pl.col("consolidated")
                    & pl.col("account_code").is_in(["3.11", "3.11.01"]) & (pl.col("exercise_order") == "PENÚLTIMO"))
    template = next(r for r in json.loads((E07 / "regras_propostas.json").read_text("utf8"))["rules"] if r["rule_id"].startswith("E07-109865-"))
    assert sha(CEMIG_PDF) == template["source_sha256"]
    rules = []
    for r in rows.sort("start_date", "account_code").iter_rows(named=True):
        expected, corrected, page = CEMIG[(r["start_date"], r["end_date"], r["account_code"])]
        assert r["analytic_value"] == pl.Series([expected]).cast(pl.Decimal(38, 10))[0], (r["account_code"], r["analytic_value"])
        rules.append({**{k: template[k] for k in ("review_status", "reason", "source_url", "source_path", "source_sha256", "availability_basis",
                                                  "category", "action")},
                      "rule_id": f"V12-E07-109865-{r['canonical_id'][:20]}", "match": {**{k: r[k] for k in SELECTORS}, "canonical_id": r["canonical_id"]},
                      "source_location": "109865_anexo1.pdf; " + page, "review_date": "2026-10-16", "evidence_available_date": r["filing_date"],
                      "expected_normalized_value": str(r["analytic_value"]), "corrected_value": corrected})
    assert len(rules) == 4, len(rules)
    return rules


def camil_rules(meta):
    existing = {r["match"]["canonical_id"] for r in meta["rules"]}
    template = next(r for r in meta["rules"] if r["match"]["document_key"] == CAMIL_DOC)
    rows = accounts(pl.col("document_key") == CAMIL_DOC).filter(pl.col("end_date") == "2024-02-28")
    rules = []
    for r in rows.filter(~pl.col("canonical_id").is_in(list(existing))).sort("canonical_id").iter_rows(named=True):
        rules.append({**{k: template[k] for k in ("status", "reason", "source", "evidence_available_date")},
                      "rule_id": "v12-e07-period-136924-" + r["canonical_id"][:20],
                      "match": {k: r[k] for k in META_SELECTORS}, "changes": {"end_date": "2024-02-29"}, "reviewed_at": "2026-10-16"})
    return rules, rows.height


def end_nine_months(end):
    y, m = int(end[:4]), int(end[5:7])
    yy, mm = divmod(y * 12 + m - 1 - 3, 12)
    return f"{yy:04d}-{mm + 1:02d}-{calendar.monthrange(yy, mm + 1)[1]:02d}"


def standard_start(end):
    e = date.fromisoformat(end)
    prior = date(e.year - 1, e.month, calendar.monthrange(e.year - 1, e.month)[1])
    return (prior + timedelta(days=1)).isoformat()


def e2_dates(meta):
    rules = [r for r in meta["rules"] if r["rule_id"].startswith("dfp-annual-start-") and "E2_" in r["source"]["locator"]]
    companies = sorted({r["match"]["company_id"] for r in rules})
    revenue = accounts(pl.col("company_id").is_in(companies) & (pl.col("statement_type") == "DRE") & (pl.col("account_code") == "3.01"))
    filing = dict(pl.read_parquet(V11_2 / "documents_v11_2.parquet").select("document_key", "filing_date").iter_rows())
    changes = []
    for r in rules:
        m = r["match"]
        window = revenue.filter(pl.col("document_key") == m["document_key"], pl.col("consolidated") == m["consolidated"],
                                pl.col("start_date") == m["start_date"], pl.col("end_date") == m["end_date"])
        nine = revenue.filter(pl.col("company_id") == m["company_id"], pl.col("consolidated") == m["consolidated"],
                              pl.col("start_date") == standard_start(m["end_date"]), pl.col("end_date") == end_nine_months(m["end_date"])).sort("filing_date")
        a = window["analytic_value"][0] if window.height else None
        first = next((n for n in nine.iter_rows(named=True) if a is not None and n["analytic_value"] is not None
                      and n["analytic_value"] > 0 and n["analytic_value"] <= a <= 2 * n["analytic_value"]), None)
        if first is None:
            changes.append({"rule_id": r["rule_id"], "status": "sem_9m_que_satisfaz_E2", "antes": r["evidence_available_date"]})
            continue
        new = max(filing[m["document_key"]], first["filing_date"])
        evidence = json.loads(r["source"]["locator"])
        if new != r["evidence_available_date"]:
            changes.append({"rule_id": r["rule_id"], "document_key": m["document_key"], "status": "redatada", "antes": r["evidence_available_date"],
                            "depois": new, "documento_9m": first["document_key"], "receita_9m": str(first["analytic_value"])})
            r["evidence_available_date"] = new
            r["source"] = {**r["source"], "locator": json.dumps({**evidence, "nine_months_document": first["document_key"],
                                                                 "revenue_9m": str(first["analytic_value"]), "available": new,
                                                                 "v12_dating": "max(DFP receipt, first receipt of a 9M satisfying E2)"},
                                                                ensure_ascii=False)}
            r["reviewed_at"] = max(r["reviewed_at"], "2026-10-16")
        else:
            changes.append({"rule_id": r["rule_id"], "status": "mantida", "antes": r["evidence_available_date"]})
    return changes


def main():
    meta = json.loads(V3_META.read_text("utf8"))
    controls_v3 = json.loads(V3_CONTROLS.read_text("utf8"))
    cemig = cemig_rules()
    keys = {tuple(r["match"].get(k) for k in SELECTORS) for r in controls_v3["rules"]}
    clash = [r["rule_id"] for r in cemig if tuple(r["match"][k] for k in SELECTORS) in keys]
    assert not clash, clash
    (HERE / "regras_controle_e07_v12.json").write_text(json.dumps({"schema_version": 1, "version": "e07-v12-cemig-2020", "rules": cemig},
                                                                    ensure_ascii=False, indent=1), encoding="utf8")
    camil, camil_rows = camil_rules(meta)
    e2 = e2_dates(meta)
    meta_v4 = {**meta, "version": meta["version"] + "+v12-e07", "rules": meta["rules"] + camil,
               "v12_base_catalog": str(V3_META.relative_to(ROOT)), "v12_base_catalog_sha256": sha(V3_META)}
    out = HERE / "documentary_metadata_v4.json"
    out.write_text(json.dumps(meta_v4, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.services.documentary_metadata import DocumentaryMetadata
    DocumentaryMetadata(out)  # validação: seletores, datas e sha256 das fontes
    template = next(r for r in meta["rules"] if r["match"]["document_key"] == CAMIL_DOC)
    reference = {"document_key": CAMIL_DOC, "field": "reference_date", "from": "2024-02-28", "to": "2024-02-29",
                 "applies_to": ["documents", "candidate_accounts"], "evidence_available_date": template["evidence_available_date"],
                 "source": template["source"],
                 "reason": "O exercício da Camil terminou em 29/02/2024 (ano bissexto), como declaram o relatório e as notas do próprio DFP; o formulário traz 2024-02-28. A data de referência do documento e das suas linhas passa a 2024-02-29; os períodos das janelas mudam pelas regras de metadados."}
    (HERE / "correcao_referencia_camil.json").write_text(json.dumps(reference, ensure_ascii=False, indent=1), encoding="utf8")
    counts = {}
    for c in e2:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    record = {"entradas": {str(p.relative_to(ROOT)): sha(p) for p in (V3_CONTROLS, V3_META, CEMIG_PDF, E07 / "regras_propostas.json")},
              "saidas": {p.name: sha(p) for p in (HERE / "regras_controle_e07_v12.json", out, HERE / "correcao_referencia_camil.json")},
              "cemig_regras": len(cemig), "camil_linhas_fim_2024_02_28": camil_rows, "camil_regras_novas": len(camil),
              "e2_regras": len(e2), "e2_por_status": counts, "e2_redatadas": [c for c in e2 if c["status"] == "redatada"],
              "e2_sem_9m": [c for c in e2 if c["status"] == "sem_9m_que_satisfaz_E2"]}
    (HERE / "montagem.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in record.items() if k not in ("e2_redatadas", "e2_sem_9m")}, ensure_ascii=False, indent=1))
    for c in record["e2_redatadas"][:20]:
        print(c["document_key"], c["antes"], "->", c["depois"])


if __name__ == "__main__":
    main()
