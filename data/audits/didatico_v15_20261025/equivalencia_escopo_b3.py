"""Regra B3 da v15 (decisão do pesquisador, 25/10/2026): equivalência de escopo das regressoras que somam trimestres aceitos de escopos
diferentes. Antes, toda regressora com componentes individuais e consolidados era excluída (mixed_scope_feature) sem testar se os
valores dos dois escopos eram iguais.

Executar da raiz, depois da cópia da rodada contábil v15 e antes da preparação da base (rodar_base_v15.sh o chama):
    python data/audits/didatico_v15_20261025/equivalencia_escopo_b3.py
Candidatas: as chaves do PIT v15 cujo TTM de lucro, receita ou FCO soma trimestres aceitos (accepted_quarters_candidate) dos dois
escopos. O valor de cada trimestre nos dois escopos sai dos próprios documentos do trimestre,
conhecidos no corte, na conta da variável (3.11, 3.01 ou 6.01): a janela trimestral publicada ou a diferença entre os acumulados do ano
(t e t-1). A variável é equivalente quando:
- (C) cada trimestre que veio do consolidado tem o individual do mesmo trimestre igual (o TTM misto é igual ao TTM só individual); ou
- cada trimestre que veio do individual passa por (A) ou (B):
  - (A) os documentos do trimestre têm o consolidado: o consolidado do mesmo trimestre é igual;
  - (B) os documentos do trimestre só têm o regime individual: no documento da observação, o acumulado do ano corrente consolidado é
    igual ao individual, e todo comparativo consolidado diferente de zero também.
Igual: diferença de até 0,5% ou de 4 unidades da escala do documento (a tolerância da v12). Saídas nesta pasta:
- equivalencia_escopo_b3.csv: o catálogo (company_id, reference_date, variable) das variáveis equivalentes, com a evidência, lido pela
  preparação da base (inputs.scope_equivalence). As regressoras leem as razões do motor (roa_ttm, asset_turnover_ttm, cfo_assets_ttm),
  que herdam os escopos do numerador: a razão entra no catálogo quando o numerador é equivalente e o ativo médio (denominador) vem de um
  só escopo nos metadados da base (metadados_v15.parquet);
- equivalencia_escopo_b3_teste.csv: todas as variáveis testadas, com o resultado e o motivo da recusa.
"""
import json
from datetime import date, timedelta
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V15 = ROOT / "data/audits/v15_20261024"
LONG = V15 / "pit/reintegrado/analytical_long.parquet"
LINEAGE = O / "metadados_v15.parquet"
# the regressors read the engine ratios, which inherit the scopes of their numerator; the ratio is equivalent when its numerator is
# and its denominator is read in a single scope
RATIOS = {"net_income_total_ttm": "roa_ttm", "revenue_ttm": "asset_turnover_ttm", "cfo_ttm": "cfo_assets_ttm"}
FEATURES = {"roa_pct": ("net_income_total_ttm", "3.11", "DRE"), "asset_turnover": ("revenue_ttm", "3.01", "DRE"),
            "cfo_assets_pct": ("cfo_ttm", "6.01", "DFC_MI")}
RELATIVE, UNITS = 0.005, 4


def equal(c, i, scale):
    unit = 1000 if scale == "MIL" else 1
    return abs(c - i) <= max(RELATIVE * max(abs(c), abs(i)), UNITS * unit)


def quarter(known, documents, code, statement, scope, end):
    """The quarter ending at end in one scope, from the given documents: the published three-month window, or YTD(end) - YTD(previous
    quarter end) (the year starting in January); None when the documents do not have it."""
    x = known.filter(pl.col("document_id").is_in(documents) & (pl.col("account_code") == code) & (pl.col("statement_type") == statement)
                     & (pl.col("consolidated") == scope))
    if not x.height:
        return None
    e = date.fromisoformat(end[:10])
    start = (date(e.year, e.month - 2, 1) if e.month > 2 else date(e.year - 1, e.month + 10, 1)).isoformat()
    year_start = f"{e.year}-01-01"

    def pick(a, b):
        return x.filter((pl.col("start_date").cast(pl.String).str.slice(0, 10) == a) & (pl.col("end_date").cast(pl.String).str.slice(0, 10) == b))["v"]

    direct = pick(start, end[:10])
    if direct.len():
        return float(direct[0]), x["scale"][0]
    ytd = pick(year_start, end[:10])
    if not ytd.len():
        return None
    if start == year_start:
        return float(ytd[0]), x["scale"][0]
    prev = pick(year_start, (date.fromisoformat(start) - timedelta(days=1)).isoformat())
    return (float(ytd[0]) - float(prev[0]), x["scale"][0]) if prev.len() else None


def windows(accounts, document_ids, code, statement):
    """Windows of the account in the documents, with both scopes side by side (zero or absent consolidated left out)."""
    x = accounts.filter(pl.col("document_id").is_in(document_ids) & (pl.col("account_code") == code) & (pl.col("statement_type") == statement))
    if not x.height:
        return []
    p = x.pivot(on="consolidated", index=["document_id", "start_date", "end_date", "exercise_order", "scale"], values="v", aggregate_function="first")
    if "true" not in p.columns or "false" not in p.columns:
        return []
    return [w for w in p.sort("document_id", "start_date", "end_date", "exercise_order").iter_rows(named=True) if w["true"] not in (None, 0) and w["false"] is not None]


def candidates():
    """Keys of the PIT v15 whose TTM of a tested variable sums accepted quarters of both scopes."""
    lin = pl.scan_parquet(LONG).filter(pl.col("variable").is_in([v for v, _, _ in FEATURES.values()])
                                       & pl.col("calculation_json").str.contains('"accepted_quarters_candidate"')).select(
        "company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "variable", "observation_document", "knowledge_date",
        "calculation_json").collect()
    keep = {}
    for r in lin.iter_rows(named=True):
        comps = (json.loads(r["calculation_json"]).get("accepted_quarters_candidate") or {}).get("components") or []
        if {c.get("consolidated") for c in comps} >= {True, False}:
            keep[(r["company_id"], r["reference_date"], r["variable"])] = r
    return keep


def main():
    trails = candidates()
    rows = pl.DataFrame(list(trails), schema=["company_id", "reference_date", "variable"], orient="row").group_by(
        "company_id", "reference_date").agg(pl.col("variable"))
    regimes = {r["document_key"]: r["regimes"] for r in pl.read_parquet(V15 / "documents_v15.parquet", columns=["document_key", "regimes"]).iter_rows(named=True)}
    accounts = pl.concat([pl.scan_parquet(V15 / f"{s}_candidate_accounts_v15.parquet").select(
        "company_id", pl.col("document_id").cast(pl.String), "document_key", "statement_type", "consolidated", "account_code", "start_date", "end_date",
        "exercise_order", "scale", "filing_date", pl.col("analytic_value").cast(pl.Float64).alias("v")) for s in ("basic", "legacy", "current")]).filter(
        pl.col("company_id").is_in(rows["company_id"].unique().to_list())).unique().collect()
    tested = []
    for r in rows.iter_rows(named=True):
        ref = str(r["reference_date"])[:10]
        for feature, (variable, code, statement) in FEATURES.items():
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
            # (C): every consolidated quarter equal to its individual version (the mixed TTM is the individual-only TTM)
            c_evidence, c_ok = [], True
            for c in [c for c in components if c.get("consolidated") is True]:
                other = quarter(known, ids(c), code, statement, False, c["reference_date"])
                if other is None or not equal(c["value"], other[0], other[1]):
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
                    other = quarter(known, ids(c), code, statement, True, c["reference_date"])
                    if other is None or other[0] == 0:
                        failures.append(f"A:{c['reference_date']}:sem_consolidado_do_trimestre")
                    elif not equal(other[0], c["value"], other[1]):
                        failures.append(f"A:{c['reference_date']}:consolidado_difere")
                    else:
                        evidence.append(f"A {c['reference_date']}: c={other[0]:.0f} i={c['value']:.0f}")
                else:  # (B)
                    ws = windows(known, [observation], code, statement)
                    current = [w for w in ws if w["exercise_order"] == "ÚLTIMO"]
                    bad = [w for w in ws if not equal(w["true"], w["false"], w["scale"])]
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
        pl.col("variable").replace_strict(RATIOS).alias("variable"),
        ("razão do motor sobre " + pl.col("variable") + " equivalente, com assets_average num só escopo").alias("evidencia")).drop("denominador_escopos")
    catalog = pl.concat([catalog, ratios]).sort("company_id", "reference_date", "variable")
    catalog.with_columns(pl.lit("B3-v15").alias("regra")).write_csv(O / "equivalencia_escopo_b3.csv")
    print(json.dumps({"variaveis_testadas": t.height, "equivalentes": t.filter(pl.col("equivalente")).height, "razoes_equivalentes": ratios.height,
                      "por_variavel": {f"{v}|{e}": n for v, e, n in t.group_by("variable", "equivalente").len().sort("variable", "equivalente").iter_rows()},
                      "recusas": dict(t.filter(~pl.col("equivalente")).select(pl.col("motivo").str.split(";").list.eval(pl.element().str.split(":").list.get(0) + ":" + pl.element().str.split(":").list.last()).list.unique()).explode("motivo").group_by("motivo").len().iter_rows())},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
