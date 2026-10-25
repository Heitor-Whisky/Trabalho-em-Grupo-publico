"""Causa de cada célula diferente entre o painel v14.1 (A) e o v15 (B), lida das trilhas: o mecanismo de causas_v13.py (derivada, ano
anterior e trimestre aceito, uma companhia por vez) com as causas próprias da v15, na ordem:
- versao_rad: a trilha de B (ou o documento da observação de B) usa um documento das versões anteriores baixadas do RAD (C1: a versão
  conhecida no corte, que os dados abertos não guardam), ou cita um deles na evidência da base contábil (uma reapresentação entre a
  versão do RAD e a seguinte, que muda a rota válida do TTM), ou a de A dependia do conhecimento adiado e a de B não (o operando passou a
  ser conhecido no corte);
- dfp_2026: um componente vem da DFP 2026 (A7, round18/contabil_dfp_2026);
- pl_subcontas: um componente é linha de controle com a regra B4 (equity_supported_by_subaccounts);
- curadoria_c2: um componente vem de documento com regra de escala redatada ou correção de valor da curadoria C2 (c2/);
- rota_documento_corrente: a trilha de B traz current_document_route_preferred (B5);
- comparativo_zero: a trilha de B traz zero_comparative_replaced_by_prior_document (B11);
- outra: nenhuma (o comparador falha).
"""
import importlib.util
import json
import re
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("causas_v13", ROOT / "data/audits/v13_20261018/causas_v13.py")
C13 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C13)
KEYS, POLICY_COLUMNS, differences = C13.KEYS, C13.POLICY_COLUMNS, C13.differences
C13.LINEAGE = C13.LINEAGE + ["observation_document", "hypotheses_json"]
DOCUMENT_KEY = re.compile(r"BR_CVM_\d{6}\|(?:DFP|ITR)\|\d{4}-\d{2}-\d{2}\|\d+\|\d+")


def references():
    docs = pl.read_parquet(OUT / "documents_v15.parquet", columns=["document_key"])["document_key"]
    old = set(pl.read_parquet(ROOT / "data/audits/v12_20261016/documents_v12.parquet", columns=["document_key"])["document_key"].to_list())
    new = set(docs.to_list()) - old
    dfp26 = {k for k in new if "|DFP|2026-" in k}
    controls = pl.read_parquet(OUT / "account_controls_reviewed_v10.parquet", columns=["canonical_id", "treatment_timeline"])
    b4 = set(controls.filter(pl.col("treatment_timeline").str.contains("equity_supported_by_subaccounts"))["canonical_id"].to_list())
    spec = json.loads((OUT / "c2/escala_evidencia_no_documento.json").read_text("utf8"))
    ids = {(d["company_id"], d["document_id"]) for d in spec["documentos"]}
    ids |= {(r["match"]["company_id"], r["match"]["document_id"]) for r in json.loads((OUT / "c2/regras_valor.json").read_text("utf8"))["rules"]}
    redated = {k for k in docs.to_list() if (k.split("|")[0], k.split("|")[-1]) in ids}
    return {"rad_docs": new - dfp26, "dfp26_docs": dfp26, "b4": b4, "redated_docs": redated}


def cell_cause(ra, rb, refs):
    ra, rb = ra or {}, rb or {}
    docs_b = set(rb.get("component_documents") or []) | {rb.get("observation_document")}
    comps = set(ra.get("canonical_components") or []) | set(rb.get("canonical_components") or [])
    tb = (rb.get("calculation_json") or "") + (rb.get("hypotheses_json") or "")
    found = []
    cited_b = set(DOCUMENT_KEY.findall(tb))  # documents in B's lineage, as the basis evidence (revisions) cites them
    if (docs_b | cited_b) & refs["rad_docs"] or (ra.get("deferred_cutoff") and not rb.get("deferred_cutoff")):
        found.append("versao_rad")
    if docs_b & refs["dfp26_docs"]:
        found.append("dfp_2026")
    if comps & refs["b4"]:
        found.append("pl_subcontas")
    docs_a = set(ra.get("component_documents") or [])
    if (docs_a | docs_b) & refs["redated_docs"]:
        found.append("curadoria_c2")
    if "current_document_route_preferred" in tb:
        found.append("rota_documento_corrente")
    if "zero_comparative_replaced_by_prior_document" in tb:
        found.append("comparativo_zero")
    return found


C13.cell_cause = cell_cause
classify = C13.classify
