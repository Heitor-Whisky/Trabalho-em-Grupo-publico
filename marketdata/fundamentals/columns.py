"""What each panel column is, and so whether it can be read at a past date.

The guard is an allowlist. A column is served under as_of only if it is known to be safe; a column nobody classified is refused. The earlier list of forbidden names let through every look-ahead
column it did not foresee, which is the failure this design removes.

- contabil: a cell with lineage, known from its documents.
- rotulo: a label of the same statement (scope, route, version mark).
- mercado: instrument and liquidity, measured on one instrument over a window, known from selection_knowledge_date. Some windows end years after the statement.
- chave: the row's identity; it comes with the answer and is not a variable.
- reapresentado, base_unica, futuro, icpc09, diagnostico: carry later information, or say what happened later. Refused under as_of.
"""
import re

KEYS = {"company_id", "reference_date", "knowledge_date", "observation_document", "document_type", "filing_version", "name", "ticker"}
MARKET = {"selection_knowledge_date", "instrument_id", "isin", "selection_status", "selection_reason", "calculable_candidates", "candidate_count", "presence", "calculable", "full_history", "coverage_fraction",
          "mean_daily_volume", "effective_calendar_days", "max_no_trade_run", "total_volume", "total_trades", "cutoff", "liquidity_50", "liquidity_80", "liquidity_95", "provider_symbol", "occurrence_start",
          "window_start", "window_end", "effective_start", "effective_end", "expected_sessions", "covered_sessions", "traded_sessions"}
LABELS = {"requested_consolidated", "source_consolidated", "scope_inherited", "scope_reason", "source_scope_label", "variables_mixed_scope", "has_mixed_scope_rolling_values", "first_version_missing_alert",
          "version_flag_known", "same_day_multiple_documents_alert", "lease_regime", "growth_standard_adoption_alert"}
LABEL_SUFFIX = re.compile(r"__(route_class|dda_scope|intangible|extended_items|outside)$")
FORWARD = re.compile(r"_(3|6|12)m$")
SAFE_AT_A_DATE = {"contabil", "rotulo", "mercado"}
REFUSALS = {"reapresentado": "é um valor reapresentado depois", "base_unica": "mistura a base original e a reapresentada", "futuro": "olha para depois da data", "icpc09": "tem disponibilidade própria não datada aqui",
            "diagnostico": "diz o que aconteceu depois, ou não foi classificada como segura"}


def classify(column: str, lineage_variables: set) -> str:
    if column in KEYS:
        return "chave"
    if "single_basis" in column:
        return "base_unica"
    if "restat" in column:
        return "reapresentado"
    if "icpc09" in column:
        return "icpc09"
    if FORWARD.search(column) or column == "occurrence_end":
        return "futuro"
    if column in MARKET:
        return "mercado"
    if column in LABELS or LABEL_SUFFIX.search(column):
        return "rotulo"
    if column in lineage_variables:
        return "contabil"
    return "diagnostico"
