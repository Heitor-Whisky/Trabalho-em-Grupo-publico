"""Catálogo v4 de regras documentais (v12, item 1.7): fator 1000 em todas as contas monetárias dos documentos com escala declarada
errada, provada pelos comparativos que a própria companhia publicou.

Executar da raiz, depois do diagnostico_escala.py: python data/audits/v12_20261016/escala/montar_regras_escala_v12.py
Saídas nesta pasta: documentary_control_rules_v4.json, documentos_corrigidos.csv, documentos_nao_corrigidos.csv e montagem.json.

Critério por documento (todos os escopos):
- a escala declarada do documento é UNIDADE e a escala modal da companhia (por documento) é MIL;
- em algum escopo, ao menos 3 pares entre escalas diferentes e: comparativos deste documento contra os originais em MIL com 60% ou
  mais na razão 1000; ou só os de balanço com 80% ou mais; ou as janelas deste documento republicadas em MIL com 60% ou mais;
- nenhum par entre escalas diferentes na razão 1 em nenhum escopo (evidência contrária).
Os pares fora de 1000 são reapresentações de fluxo (ver diagnostico_escala.py); o balanço é o teste mais limpo.
Data da evidência: o recebimento do próprio documento, se a prova está nos seus comparativos; senão o primeiro documento em MIL que
republicou as janelas.

Regras: uma por linha monetária do documento nos dados liberados (todas as contas, não só as candidatas: os controles avaliam as
equações com contas de fora do conjunto candidato, e uma conta sem fator deixaria escala mista no documento), fator 1000 e escala
corrigida MIL. Linhas que já têm regra de correção no v3 ficam com ela; as restrições "documentary_scope_unresolved" (unidade em milhares
confirmada no PDF, mas sem fator geral) são substituídas; as outras restrições ficam.
Entram também as 4 regras da Cemig (comparativos de 9M20 e 3T20 do ITR 3T21) de ../e07/montar_e07_v12.py.
Para que nenhuma linha do documento fique na escala errada, os controles da v12 precisam incluir todas as contas desses documentos
(lista em montagem.json, chave documentos_para_controles).
"""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
V3 = ROOT / "data/audits/v11_20261004/documentary_control_rules_v3.json"
E07 = HERE.parent / "e07/regras_controle_e07_v12.json"  # regras da Cemig (9M20 e 3T20), de montar_e07_v12.py
V11_2 = ROOT / "data/audits/v11_2_20261005"
SELECTORS = ['company_id', 'document_id', 'filing_version', 'statement_type', 'account_code',
             'consolidated', 'start_date', 'end_date', 'currency', 'scale', 'equity_column', 'exercise_order']
CATEGORY = "documented_scale_correction_v12"
REVIEW_DATE = "2026-10-16"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def url(source_file):
    kind = source_file.split("_")[0].upper()
    return f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{kind}/DADOS/{source_file}"


def release_paths():
    """The released files of the panel (as preparar_v12.release_paths: preparar_v11.released_rows plus the round16 folder)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("preparar_v11", ROOT / "data/audits/v11_20261004/preparar_v11.py")
    P = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(P)
    groups = [sorted((P.ROUND5 / "accounting_released").glob("*.parquet")), [P.ROUND12 / "accounting_released/dfp_2010.parquet"],
              [P.ROUND13 / "accounting_released/itr_2026.parquet"]]
    groups += [sorted((ROOT / "data/research/round14" / f"contabil_{g}" / "accounting_released").glob("*.parquet")) for g in P.DIRS]
    groups += [sorted((P.ALL_DIRS[g] / "accounting_released").glob("*.parquet")) for g in P.ALL_DIRS]
    groups += [sorted((ROOT / "data/research/round16/contabil_2011_2025/accounting_released").glob("*.parquet"))]
    return [p for g in groups for p in g if p.exists()]


def num(r, k):
    v = r.get(k)
    return 0.0 if v is None else v


def scope_ok(r):
    comp = r["cruzado_comp_pares"] >= 3 and num(r, "cruzado_comp_1000") >= 0.6
    bp = r["cruzado_comp_bp_pares"] >= 3 and num(r, "cruzado_comp_bp_1000") >= 0.8
    rep = r["cruzado_rep_pares"] >= 3 and num(r, "cruzado_rep_1000") >= 0.6
    contrary = num(r, "cruzado_comp_1") > 0 or num(r, "cruzado_rep_1") > 0 or num(r, "cruzado_comp_bp_1") > 0
    return comp or bp, rep, contrary


def main():
    diag = pl.read_csv(HERE / "documentos.csv", infer_schema_length=100000)
    # Unidade em milhares já confirmada no PDF do mesmo protocolo pela curadoria anterior (regras v3 de escala do documento): a
    # evidência do fator geral está disponível desde então (o recebimento), e não só na republicação.
    pdf_unit = {}
    for rule in json.loads(V3.read_text("utf8"))["rules"]:
        scale_factor = rule.get("action", "correct") == "correct" and str(rule.get("factor")) in ("1000", "1E+3")
        if scale_factor or (rule["category"] in ("source_metadata_scale_error", "documentary_scope_unresolved")
                            and "unit" in (rule.get("source_location") or "") + (rule.get("reason") or "")):
            k = (rule["match"]["company_id"], rule["match"]["document_id"])
            pdf_unit[k] = min(pdf_unit.get(k, rule["evidence_available_date"]), rule["evidence_available_date"])
    modal = {c: Counter(dict(zip(g["escala_declarada"], g["n"]))).most_common(1)[0][0] for (c,), g in
             diag.unique(["document_key", "escala_declarada"]).group_by("company_id", "escala_declarada").len("n").group_by("company_id")}
    decisions, rejected = {}, []
    for (key,), part in diag.group_by("document_key", maintain_order=True):
        rows = part.to_dicts()
        scales = {r["escala_declarada"] for r in rows}
        company = rows[0]["company_id"]
        crossed = any(r["cruzado_comp_pares"] or r["cruzado_rep_pares"] for r in rows)
        if scales != {"UNIDADE"} or modal[company] != "MIL":
            if crossed and scales == {"UNIDADE"}:
                rejected.append({"document_key": key, "motivo": f"escala modal da companhia {modal[company]}"})
            continue
        checks = [scope_ok(r) for r in rows]
        own, later, contrary = any(c[0] for c in checks), any(c[1] for c in checks), any(c[2] for c in checks)
        if contrary or not (own or later):
            if crossed:
                rejected.append({"document_key": key, "motivo": "evidência contrária (par na razão 1)" if contrary else
                                 "pares entre escalas insuficientes ou sem 1000 dominante",
                                 **{f"{'cons' if r['consolidated'] else 'ind'}_{k}": r[k] for r in rows for k in
                                    ("cruzado_comp_pares", "cruzado_comp_1000", "cruzado_comp_bp_pares", "cruzado_comp_bp_1000",
                                     "cruzado_rep_pares", "cruzado_rep_1000")}})
            continue
        dates = [r["cruzado_rep_data_1000"] for r in rows if r["cruzado_rep_data_1000"]]
        pdf = pdf_unit.get((company, key.rsplit("|", 1)[1]))
        evidence = min([rows[0]["filing_date"]] if own else dates + ([pdf] if pdf else []))
        decisions[key] = {"company_id": company, "document_key": key, "document_type": rows[0]["document_type"],
                          "reference_date": rows[0]["reference_date"], "filing_date": rows[0]["filing_date"],
                          "evidencia": "comparativos do próprio documento" if own else (
                              "unidade em milhares confirmada no PDF (regras v3) e republicação em documento posterior" if pdf and pdf <= min(dates)
                              else "republicação em documento posterior"),
                          "evidence_available_date": evidence, "marcado_no_portao": any(r["marcado_no_portao"] for r in rows),
                          **{f"{'cons' if r['consolidated'] else 'ind'}_{k}": r[k] for r in rows for k in
                             ("cruzado_comp_pares", "cruzado_comp_1000", "cruzado_comp_bp_pares", "cruzado_comp_bp_1000",
                              "cruzado_rep_pares", "cruzado_rep_1000", "cruzado_rep_data_1000")}}
    companies = sorted({d["company_id"] for d in decisions.values()})
    key = pl.concat_str([pl.col("company_id"), pl.col("document_type"), pl.col("reference_date"), pl.col("filing_version").cast(pl.String),
                         pl.col("document_id")], separator="|").alias("document_key")
    accounts = pl.concat([pl.scan_parquet(path).filter(pl.col("company_id").is_in(companies)).with_columns(key)
                          .filter(pl.col("document_key").is_in(list(decisions)))
                          .select("canonical_id", "document_key", *SELECTORS, "analytic_unit", "analytic_value", "quality_status",
                                  "source_file", "source_sha256", "source_csv", "source_row")
                          for path in release_paths()], how="diagonal_relaxed").unique("canonical_id").collect()
    assert set(accounts["document_key"]) == set(decisions), sorted(set(decisions) - set(accounts["document_key"]))
    targets = accounts.filter(pl.col("document_key").is_in(list(decisions)), pl.col("analytic_unit") == "BRL",
                              pl.col("analytic_value").is_not_null(), pl.col("scale") == "UNIDADE").sort("document_key", "canonical_id")
    v3 = json.loads(V3.read_text("utf8"))
    by_key = defaultdict(list)
    for rule in v3["rules"]:
        by_key[tuple(rule["match"].get(k) for k in SELECTORS)].append(rule)
    new, superseded, kept = [], [], Counter()
    for r in targets.iter_rows(named=True):
        d = decisions[r["document_key"]]
        existing = by_key.get(tuple(r[k] for k in SELECTORS), [])
        if any(e.get("action", "correct") == "correct" for e in existing):
            kept["correcao_v3_mantida"] += 1
            continue
        other = [e for e in existing if e["category"] != "documentary_scope_unresolved"]
        if other:
            kept["restricao_v3_mantida:" + other[0]["category"]] += 1
            continue
        superseded += [e["rule_id"] for e in existing]
        location = (f"{d['evidencia']}: escala declarada UNIDADE com a companhia em MIL; pares entre escalas na razão 1000 — "
                    + "; ".join(f"{s} comparativos {d.get(s + '_cruzado_comp_pares')} ({(d.get(s + '_cruzado_comp_1000') or 0):.0%}), "
                                f"balanço {d.get(s + '_cruzado_comp_bp_pares')} ({(d.get(s + '_cruzado_comp_bp_1000') or 0):.0%}), "
                                f"republicados {d.get(s + '_cruzado_rep_pares')} ({(d.get(s + '_cruzado_rep_1000') or 0):.0%})"
                                for s in ("cons", "ind") if d.get(s + "_cruzado_comp_pares") is not None)
                    + f". Linha {r['source_csv']}:{r['source_row']}. Tabela: data/audits/v12_20261016/escala/documentos.csv")
        new.append({"rule_id": f"V12-SCALE-{r['document_id']}-{r['canonical_id'][:20]}",
                    "match": {**{k: r[k] for k in SELECTORS}, "canonical_id": r["canonical_id"]},
                    "action": "correct", "factor": "1000", "corrected_scale": "MIL", "review_status": "approved",
                    "reason": "Escala declarada UNIDADE contradiz os valores do documento, que a própria companhia publica em milhares nos documentos vizinhos; fator 1000 em todas as contas monetárias do documento.",
                    "source_url": url(r["source_file"]), "source_sha256": r["source_sha256"], "source_location": location,
                    "review_date": REVIEW_DATE, "evidence_available_date": d["evidence_available_date"], "category": CATEGORY,
                    "expected_normalized_value": str(r["analytic_value"])})
    superseded = sorted(set(superseded))
    e07 = json.loads(E07.read_text("utf8"))["rules"]
    rules = [x for x in v3["rules"] if x["rule_id"] not in set(superseded)] + new + e07
    catalog = {**{k: v for k, v in v3.items() if k != "rules"}, "version": v3["version"] + "+v12-escala",
               "v12_superseded_rule_ids": superseded, "v12_changed_companies": companies, "v12_base_catalog": str(V3.relative_to(ROOT)),
               "v12_base_catalog_sha256": sha(V3), "v12_e07_rules": str(E07.relative_to(ROOT)), "v12_e07_rules_sha256": sha(E07),
               "rules": rules}
    out = HERE / "documentary_control_rules_v4.json"
    out.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.services.accounting_controls import AccountingControls
    controls = AccountingControls(catalog)
    duplicated = [k for k, v in controls.rules_by_key.items() if len(v) > 1 and any(r["category"] == CATEGORY or r["rule_id"].startswith("V12-E07-") for r in v)]
    assert not duplicated, duplicated[:3]
    per_doc = targets.group_by("document_key").len("linhas_monetarias")
    new_doc = Counter(r["match"]["company_id"] + "|" + r["match"]["document_id"] for r in new)
    table = pl.DataFrame(list(decisions.values()), infer_schema_length=None).join(per_doc, on="document_key", how="left").with_columns(
        pl.struct("company_id", "document_key").map_elements(lambda s: new_doc.get(s["company_id"] + "|" + s["document_key"].rsplit("|", 1)[1], 0),
                                                              return_dtype=pl.Int64).alias("regras_novas")).sort("document_key")
    table.write_csv(HERE / "documentos_corrigidos.csv")
    pl.DataFrame(rejected, infer_schema_length=None).write_csv(HERE / "documentos_nao_corrigidos.csv")
    record = {"entradas": {str(p.relative_to(ROOT)): sha(p) for p in (V3, HERE / "documentos.csv", E07)},
              "saida": {"arquivo": str(out.relative_to(ROOT)), "sha256": sha(out), "regras": len(rules)},
              "documentos_corrigidos": len(decisions), "companhias": len(companies), "regras_novas": len(new),
              "regras_v3_substituidas": len(superseded), "linhas_mantidas": dict(kept), "regras_e07_cemig": len(e07),
              "documentos_nao_corrigidos": len(rejected),
              "documentos_para_controles": sorted(decisions)}
    (HERE / "montagem.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in record.items() if k != "documentos_para_controles"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
