"""Tabelas da interface: rótulos humanos das colunas e formatos numéricos nativos (a ordenação continua numérica)."""
from __future__ import annotations

from typing import Any, Mapping, Optional

import streamlit as st

LABELS = {
    "modelo": "Modelo", "variavel": "Variável", "coef": "Coeficiente", "ep": "Erro-padrão", "t": "t", "p": "Valor-p", "n": "Observações",
    "companhias": "Empresas", "r2": "R²", "r2_fora": "R² fora da amostra", "r2_fora_pct": "R² fora da amostra (%)", "acerto_sinal": "Acerto de sinal",
    "delta_r2": "Ganho de R²", "ganho_r2_pp": "Ganho de R² (p.p.)", "dm_p": "Valor-p de Diebold-Mariano", "cw_p": "Valor-p de Clark-West",
    "minimo_treino": "Mínimo de treino", "aplicacao_minimo": "Aplicação do mínimo", "conjunto": "Conjunto", "amostra": "Amostra", "dependente": "Dependente",
    "winsorizacao": "Winsorização", "variante": "Variante",
    "scenario": "Cenário", "observations": "Observações", "companies": "Empresas", "diferenca_para_principal": "Diferença para a principal",
    "step": "Etapa", "explanation": "Explicação", "removed": "Removidas", "remaining": "Restantes",
    "company_id": "Empresa", "name": "Nome", "ticker": "Papel", "sector": "Setor", "macro_sector": "Macrossetor", "split": "Divisão", "formation_date": "Data de formação", "reference_date": "Data de referência",
    "rows": "Linhas", "count": "Quantidade", "status": "Situação",
}

FOUR = {"coef", "ep", "ep_duplo"}
TWO = {"t", "t_duplo", "t_principal"}
THREE = {"p", "dm_p", "cw_p", "p_duplo_t", "p_principal_student", "p_holm", "p_bh"}
PERCENT = {"acerto_sinal"}
COUNTS = {"n", "companhias", "observations", "companies", "removed", "remaining", "rows", "count", "diferenca_para_principal", "minimo_treino", "datas"}


def label(column: str) -> str:
    return LABELS.get(column, column)


def column_config(frame: Any, *, labels: Optional[Mapping[str, str]] = None, formats: Optional[Mapping[str, str]] = None) -> dict:
    """Configuração de colunas para st.dataframe: datas DD/MM/AAAA, números com casas fixas, contagens com milhar, frações em %."""
    labels = {**LABELS, **(labels or {})}
    formats = dict(formats or {})
    is_polars = type(frame).__module__.startswith("polars")
    config = {}
    for name in frame.columns:
        title = labels.get(name, name)
        dtype = str(frame.schema[name]) if is_polars else str(frame[name].dtype)
        lowered = dtype.lower()
        if name in formats:
            config[name] = st.column_config.NumberColumn(title, format=formats[name])
        elif lowered.startswith("date") or "datetime" in lowered:
            config[name] = st.column_config.DateColumn(title, format="DD/MM/YYYY")
        elif lowered.startswith("bool"):
            config[name] = st.column_config.CheckboxColumn(title)
        elif any(lowered.startswith(k) for k in ("int", "uint", "float", "decimal")):
            if name in FOUR:
                fmt = "%.4f"
            elif name in TWO:
                fmt = "%.2f"
            elif name in THREE:
                fmt = "%.3f"
            elif name in PERCENT:
                fmt = "percent"
            elif "_pct" in name or name.endswith("pct"):
                fmt = "%.2f"
            elif name in COUNTS or lowered.startswith(("int", "uint")):
                fmt = "localized"
            else:
                fmt = "%.4f"
            config[name] = st.column_config.NumberColumn(title, format=fmt)
        else:
            config[name] = st.column_config.Column(title)
    return config


def show(frame: Any, *, alt: Optional[str] = None, height: Any = "auto", labels: Optional[Mapping[str, str]] = None,
         formats: Optional[Mapping[str, str]] = None, **kwargs) -> None:
    """st.dataframe sem índice, com os rótulos e formatos acima."""
    st.dataframe(frame, hide_index=True, column_config=column_config(frame, labels=labels, formats=formats), alt=alt, height=height, **kwargs)


def kv(mapping: Mapping[str, Any], *, key_label: str = "Item", value_label: str = "Valor") -> None:
    """Resumo chave-valor como tabela estática com linhas horizontais."""
    rows = [{key_label: str(k), value_label: _text(v)} for k, v in mapping.items()]
    if rows:
        st.table(rows, border="horizontal", hide_index=True, width="content")


def _text(value: Any) -> str:
    if isinstance(value, bool):
        return "sim" if value else "não"
    if isinstance(value, int):
        return f"{value:,}".replace(",", ".")
    if isinstance(value, float):
        return f"{value:,.4f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if isinstance(value, (list, tuple)):
        return ", ".join(map(str, value)) if all(not isinstance(v, (dict, list)) for v in value) else str(value)
    return "—" if value is None else str(value)
