"""Causa de cada célula diferente entre o painel v14 (A) e o v14.1 (B), lida das trilhas: o mecanismo de causas_v13.py/causas_v14.py
(derivada, ano anterior e trimestre aceito, uma companhia por vez) com a causa própria da v14.1:
- documento_mesma_referencia: a trilha de B traz same_reference_documents (deferred_knowledge.same_reference_documents: um documento
  posterior da mesma referência supriu uma conta ausente do documento fixado, com result_available_from = o recebimento dele);
- outra: nenhuma (o comparador falha).
Os insumos de controles, metadados, regras e políticas são os da v14: as causas da v13 e da v14 não se aplicam.
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
_spec = importlib.util.spec_from_file_location("causas_v14", ROOT / "data/audits/v14_20261019/causas_v14.py")
C14 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C14)
C13 = C14.C13
KEYS, POLICY_COLUMNS, differences = C13.KEYS, C13.POLICY_COLUMNS, C13.differences


def cell_cause(ra, rb, refs):
    tb = (rb or {}).get("calculation_json") or ""
    return ["documento_mesma_referencia"] if '"same_reference_documents"' in tb else []


C13.cell_cause = cell_cause
classify = C13.classify


def references():
    return {}
