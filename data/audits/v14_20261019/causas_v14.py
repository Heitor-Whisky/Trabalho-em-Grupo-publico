"""Causa de cada célula diferente entre o painel v13 (A) e o v14 (B), lida das trilhas: o mecanismo de causas_v13.py (derivada, ano
anterior e trimestre aceito, uma companhia por vez) com as causas próprias da v14:
- contexto_restrito: a trilha de B traz restricted_context_superseded (linha restrita do mesmo período que deixou de bloquear a rota) ou
  a de A traz restricted_overlapping_context e a de B não;
- escopo_ano_anterior: a trilha de B traz prior_year_balance_individual_scope (saldo individual do ano anterior no ativo médio);
- trimestre_aceito (de causas_v13): também quando a rota dos trimestres aceitos aparece só no método da trilha de B
  (accepted_quarters_route_selection), caso de BR_CVM_024058 em 2024 (o trimestre 2023-T4 muda por contexto_restrito);
- outra: nenhuma (o comparador falha).
Os insumos de controles, metadados e regras são os mesmos da v13: as causas da v13 não se aplicam.
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
_spec = importlib.util.spec_from_file_location("causas_v13", ROOT / "data/audits/v13_20261018/causas_v13.py")
C13 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C13)
KEYS, POLICY_COLUMNS, differences = C13.KEYS, C13.POLICY_COLUMNS, C13.differences


def cell_cause(ra, rb, refs):
    ra, rb = ra or {}, rb or {}
    ta, tb = ra.get("calculation_json") or "", rb.get("calculation_json") or ""
    wb = set(rb.get("calculation_warnings") or [])
    found = []
    if "restricted_context_superseded" in wb or "superseded_restricted_context_origins" in tb or (
            "restricted_overlapping_context" in ta and "restricted_overlapping_context" not in tb):
        found.append("contexto_restrito")
    if "prior_year_balance_individual_scope" in wb or "prior_year_balance_individual_scope" in tb:
        found.append("escopo_ano_anterior")
    return found


def accepted(ra, rb):
    """A rota dos trimestres aceitos também aparece só no método da trilha (accepted_quarters_route_selection, com o aviso
    accepted_series_not_revalidated...), quando um trimestre anterior alterado passa a completar a série aceita."""
    if _ACCEPTED13(ra, rb):
        return True
    return any('"method": "accepted_quarters_route_selection"' in ((r or {}).get("calculation_json") or "") for r in (ra, rb))


_ACCEPTED13 = C13._accepted
C13.cell_cause = cell_cause
C13._accepted = accepted
classify = C13.classify


def references():
    return {}
