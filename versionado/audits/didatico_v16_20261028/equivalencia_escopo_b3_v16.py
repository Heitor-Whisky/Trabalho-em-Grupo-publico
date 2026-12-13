"""Regra B3 na base v16: o teste da v15 (data/audits/didatico_v15_20261025/equivalencia_escopo_b3.py, sem mudança de critério) sobre a
trilha PIT v16, os metadados v16, o inventário v16 e as contas candidatas v16 (as da v15.1 com as da Rumo Logística). O script da v15 lê o
inventário e as contas da pasta da v15 dentro de main(); aqui main() é o mesmo com esses caminhos como constantes, e as funções do teste
(equal, quarter, windows, candidates) são as do módulo da v15. A regra continua rotulada B3-v15. Na v16 o teste importa mais que na v15.1:
as entradas de equivalência dos comparativos zerados trocam operandos de roa, giro e FCO/ativo, e o catálogo é o inputs.scope_equivalence.
Executar da raiz, depois de preparar_metadados_v16.py: python data/audits/didatico_v16_20261028/equivalencia_escopo_b3_v16.py
Saídas: equivalencia_escopo_b3.csv e equivalencia_escopo_b3_teste.csv nesta pasta.
"""
import json

import polars as pl

from _v16 import DOCUMENTS, LINEAGE, O, PIT, V16, load

M = load("data/audits/didatico_v15_20261025/equivalencia_escopo_b3.py")
M.LONG, M.LINEAGE, M.O = PIT, LINEAGE, O
ACCOUNTS = [V16 / f"{s}_candidate_accounts_v16.parquet" for s in ("basic", "legacy", "current")]


def main():
    trails = M.candidates()
    rows = pl.DataFrame(list(trails), schema=["company_id", "reference_date", "variable"], orient="row").group_by(
        "company_id", "reference_date").agg(pl.col("variable"))
    regimes = {r["document_key"]: r["regimes"] for r in pl.read_parquet(DOCUMENTS, columns=["document_key", "regimes"]).iter_rows(named=True)}
    accounts = pl.concat([pl.scan_parquet(p).select(
        "company_id", pl.col("document_id").cast(pl.String), "document_key", "statement_type", "consolidated", "account_code", "start_date", "end_date",
        "exercise_order", "scale", "filing_date", pl.col("analytic_value").cast(pl.Float64).alias("v")) for p in ACCOUNTS]).filter(
        pl.col("company_id").is_in(rows["company_id"].unique().to_list())).unique().collect()
    tested = []
    for r in rows.iter_rows(named=True):
        ref = str(r["reference_date"])[:10]
        for feature, (variable, code, statement) in M.FEATURES.items():
            if variable not in r["variable"]:
                continue
            lin = trails[(r["company_id"], ref, variable)]
            record = dict(company_id=r["company_id"], reference_date=ref, variable=variable, feature=feature)
            cutoff = str(lin["knowledge_date"])[:10]
            known = accounts.filter((pl.col("company_id") == r["company_id"]) & (pl.col("filing_date").cast(pl.String).str.slice(0, 10) <= cutoff))
            components = (json.loads(lin["calculation_json"] or "{}").get("accepted_quarters_candidate") or {}).get("components") or []
            individual = [c for c in components if c.get("consolidated") is False]
            if not individual:
                tested.append(record | dict(equivalente=False, motivo="sem_trimestre_individual_na_trilha")); continue
            observation = lin["observation_document"].split("|")[-1]
            ids = lambda c: [d.split("|")[-1] for d in (c.get("component_documents") or [c["observation_document"]])]
            c_evidence, c_ok = [], True
            for c in [c for c in components if c.get("consolidated") is True]:
                other = M.quarter(known, ids(c), code, statement, False, c["reference_date"])
                if other is None or not M.equal(c["value"], other[0], other[1]):
                    c_ok = False
                    break
                c_evidence.append(f"C {c['reference_date']}: c={c['value']:.0f} i={other[0]:.0f}")
            if c_ok:
                tested.append(record | dict(equivalente=True, motivo=None, trimestres_individuais=len(individual), documento_observacao=lin["observation_document"],
                                            corte=cutoff, evidencia="TTM misto igual ao só individual: " + "; ".join(c_evidence)))
                continue
            evidence, failures = [], []
            for c in individual:
                docs = c.get("component_documents") or [c["observation_document"]]
                with_consolidated = [d for d in docs if True in (regimes.get(d) or [])]
                if with_consolidated:  # (A)
                    other = M.quarter(known, ids(c), code, statement, True, c["reference_date"])
                    if other is None or other[0] == 0:
                        failures.append(f"A:{c['reference_date']}:sem_consolidado_do_trimestre")
                    elif not M.equal(other[0], c["value"], other[1]):
                        failures.append(f"A:{c['reference_date']}:consolidado_difere")
                    else:
                        evidence.append(f"A {c['reference_date']}: c={other[0]:.0f} i={c['value']:.0f}")
                else:  # (B)
                    ws = M.windows(known, [observation], code, statement)
                    current = [w for w in ws if w["exercise_order"] == "ÚLTIMO"]
                    bad = [w for w in ws if not M.equal(w["true"], w["false"], w["scale"])]
                    if not current or bad:
                        failures.append(f"B:{c['reference_date']}:" + ("sem_acumulado_corrente" if not current else "consolidado_difere_no_documento_corrente"))
                    else:
                        evidence.append(f"B {c['reference_date']} (documentos só individuais): doc {observation} " + "; ".join(
                            f"{w['start_date']}..{w['end_date']} c={w['true']:.0f} i={w['false']:.0f}" for w in ws))
            tested.append(record | dict(equivalente=not failures, motivo=";".join(failures) or None, trimestres_individuais=len(individual),
                                        documento_observacao=lin["observation_document"], corte=cutoff, evidencia=" | ".join(dict.fromkeys(evidence)) or None))
    t = pl.DataFrame(tested, infer_schema_length=None).unique(["company_id", "reference_date", "variable"], keep="first").sort("company_id", "reference_date", "variable")
    t.write_csv(O / "equivalencia_escopo_b3_teste.csv")
    catalog = t.filter(pl.col("equivalente")).select("company_id", "reference_date", "variable", "documento_observacao", "corte", "trimestres_individuais", "evidencia")
    scopes = pl.read_parquet(LINEAGE, columns=["company_id", "reference_date", "variable", "accepted_series_source_scopes"]).filter(
        pl.col("variable") == "assets_average").select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                                                       pl.col("accepted_series_source_scopes").list.unique().list.len().alias("denominador_escopos"))
    ratios = catalog.join(scopes, on=["company_id", "reference_date"], how="left").filter(pl.col("denominador_escopos") == 1).with_columns(
        pl.col("variable").replace_strict(M.RATIOS).alias("variable"),
        ("razão do motor sobre " + pl.col("variable") + " equivalente, com assets_average num só escopo").alias("evidencia")).drop("denominador_escopos")
    catalog = pl.concat([catalog, ratios]).sort("company_id", "reference_date", "variable")
    catalog.with_columns(pl.lit("B3-v15").alias("regra")).write_csv(O / "equivalencia_escopo_b3.csv")
    old = pl.read_csv(M.ROOT / "data/audits/didatico_v15_1_20261026/equivalencia_escopo_b3.csv", infer_schema_length=0)
    k = ["company_id", "reference_date", "variable"]
    print(json.dumps({"variaveis_testadas": t.height, "equivalentes": t.filter(pl.col("equivalente")).height, "razoes_equivalentes": ratios.height,
                      "catalogo_v15_1": old.height, "catalogo_v16": catalog.height,
                      "entraram": catalog.select(k).join(old.select(k), on=k, how="anti").height,
                      "sairam": old.select(k).join(catalog.select(k), on=k, how="anti").height,
                      "por_variavel": {f"{v}|{e}": n for v, e, n in t.group_by("variable", "equivalente").len().sort("variable", "equivalente").iter_rows()}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
