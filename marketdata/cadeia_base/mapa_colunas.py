"""De que colunas da formação (ou do painel) cada coluna da base vem: o ``column_map`` que liga uma causa da trava (uma célula da formação, uma
camada) à coluna da base que ela pode mudar.

Três camadas, cada uma cópia fiel da de origem:
- ``column_map_v17``: versionado/audits/didatico_v17_20261030/trava_v17.py (``column_map``, com ``MARKET_SOURCES``, ``SUFFIXES`` e ``NEW_FEATURES``);
- ``column_map_bloco8``: versionado/audits/bloco8_20261126/base/trava.py (o da v17 sem o marcador de variável nova da v17);
- ``column_map``: data/audits/rodada5_base_20261212/trava.py (o do Bloco 8 mais ``EXTRA_SOURCES``, as fontes do crescimento e as da política de
  lacuna interna), o que a trava da base viva usa desde a rodada3.
"""

# Sufixos das colunas de uma variável da base (trava_v17.SUFFIXES).
SUFFIXES = ("_available_from", "_known_at_signal", "_cutoff_mark", "_routes", "_mixed_scope", "_components_consistent", "_admissible")
# As variáveis novas da v17 (trava_v17.NEW_FEATURES): os limites de uma variável nova pedem causa em toda data.
NEW_FEATURES_V17 = ["ln_bm", "bm_pl_total"]
NEW_VARIABLE_MARK = "__variavel_nova__"
# coluna da base -> colunas da formação, para as colunas que não são regressoras e não mantêm o nome (trava_v17.MARKET_SOURCES)
MARKET_SOURCES = {"return_raw": ["return_yahoo_adj_3m"], "return_future_pct": ["return_yahoo_adj_3m"], "entry_date": ["entry_3m"], "exit_date": ["exit_3m"], "target_date": ["target_3m"],
                  "entry_adjusted_close": ["entry_adjusted_3m"], "exit_adjusted_close": ["exit_adjusted_3m"], "price_source": ["entry_price_source_3m"], "ret_capm_pct": ["ret_capm_3m"],
                  "ret_ff3_pct": ["ret_ff3_3m"], "excess_return_pct": ["return_yahoo_adj_3m", "benchmark_return_3m"], "benchmark_return_pct": ["benchmark_return_3m"],
                  "benchmark_available": ["benchmark_return_3m"], "excess_rf_pct": ["excess_rf_return_3m"], "risk_free_pct": ["risk_free_return_3m"],
                  "return_volume_first_pct": ["alt_return_yahoo_adj_3m"], "endpoints_observed": ["entry_traded_3m", "exit_traded_3m"], "entry_roll_sessions": ["entry_roll_sessions_3m"],
                  "exit_roll_sessions": ["exit_roll_sessions_3m"], "return_known_date": ["exit_3m"], "previous_window_exit_date": ["exit_3m"], "signal_adjusted": ["signal_adjusted"],
                  "source_entry_snapshot": ["entry_snapshot"], "source_exit_snapshot": ["exit_snapshot"], "source_entry_chart_sha256": ["entry_chart_sha256"],
                  "source_exit_chart_sha256": ["exit_chart_sha256"], "source_entry_price_source": ["entry_price_source"], "source_exit_price_source": ["exit_price_source"],
                  "source_return_yahoo_adj": ["return_yahoo_adj"], "source_entry": ["entry"], "source_exit": ["exit"], "quebra_comparabilidade": ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel"],
                  "value_corrections": ["cfo_ttm", "cfo_assets_ttm", "asset_turnover_ttm"], "return_source": ["return_yahoo_adj_3m"],
                  "revenue_growth_small_base": ["revenue_ytd_same_doc_prior_year", "revenue_growth_small_base"]}
# Como a trava da rodada3: colunas que o column_map liga só a si mesmas, mas que a preparação calcula de células do painel (trava da rodada5, EXTRA_SOURCES).
EXTRA_SOURCES = {"receita_negativa": ["revenue_ttm"], "revenue_ttm_small_warning": ["revenue_ttm"], "patrimonio_negativo": ["equity_total", "equity_controlling"],
                 "salto_ativo": ["assets", "assets_prior_year_at_current_cutoff"], "entrega_atrasada": ["knowledge_date"],
                 "primeira_versao_ausente": ["first_version_missing_alert", "filing_version"], "statement_age_days": ["reference_date"], "accounting_year": ["reference_date"],
                 "same_statement_as_previous_date": ["reference_date", "observation_document"], "revenue_current_zero": ["revenue_ytd_same_doc"]}
GROWTH_SOURCES = ["revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc"]


def column_map_v17(cfg: dict, base_columns) -> dict:
    """O gerador do controle (versionado/audits/v17_20261030/trava/controle.py), com as fontes das colunas de mercado e das variáveis novas da v17.
    Cópia fiel de trava_v17.column_map."""
    origin = {}
    for f in cfg["features"]:
        src = list(dict.fromkeys([f["source"]] + ([f["denominator"]] if f.get("denominator") else []) + list(f.get("dependencies") or [])))
        for c in [f["name"]] + [f["name"] + s for s in SUFFIXES]:
            if c in base_columns:
                origin[c] = src
    skip = {"company_rows_main", "company_rows_common", "prior_eligible_formations", "company_id", "formation_date"}
    for c in base_columns:
        if c not in origin and "_winsor" not in c and c not in skip:
            origin[c] = MARKET_SOURCES.get(c, [c])
    feats = {f["name"]: origin.get(f["name"], []) for f in cfg["features"]}
    for name, variables in cfg["feature_sets"].items():
        origin["complete_" + name] = sorted({o for v in variables for o in feats.get(v, [])})
    every = sorted({o for v in feats.values() for o in v})
    origin["escopo_equivalente_b3"] = every
    origin["model_available_from"] = origin["model_all_known_at_signal"] = origin["model_any_mixed_scope"] = every
    origin["revenue_growth_prior_base_assets_pct"] = ["revenue_ytd_same_doc_prior_year", "revenue_growth_prior_base_assets_pct"]
    for name in NEW_FEATURES_V17:  # the bounds of a new variable need a cause on every date, and no other variable may share it
        origin[name] = origin[name] + [NEW_VARIABLE_MARK]
    return origin


def column_map_bloco8(cfg: dict, columns) -> dict:
    """O da v17 sem o marcador de variável nova: na base viva ln_bm e bm_pl_total já existem dos dois lados. Cópia fiel de
    versionado/audits/bloco8_20261126/base/trava.py, ``column_map``."""
    origin = column_map_v17(cfg, columns)
    return {c: [s for s in v if s != NEW_VARIABLE_MARK] for c, v in origin.items()}


def column_map(cfg: dict, columns: list) -> dict:
    """O do Bloco 8 mais as fontes que a preparação lê do painel: ``EXTRA_SOURCES``; ``GROWTH_SOURCES`` para toda coluna revenue_growth_*; e, para
    ``feature_internal_gap`` e ``feature_internal_gap_causes``, as colunas de lacuna das variáveis da política de lacuna interna; e ``<v>__internal_gap``
    (frame.py: ``v__gap == "internal"``) com a origem ``<v>__gap``. Cópia fiel de data/audits/rodada5_base_20261212/trava.py, ``column_map``, da trava
    que registrou a rodada5_base (3ª revisão independente)."""
    origin = column_map_bloco8(cfg, columns)
    extra = dict(EXTRA_SOURCES)
    for c in columns:
        if c.startswith("revenue_growth_") and c in origin:
            extra[c] = GROWTH_SOURCES
    policy = list((cfg.get("internal_gap_policy") or {}).get("variables", []))
    for c in ("feature_internal_gap", "feature_internal_gap_causes"):
        extra[c] = [f"{v}__{s}" for v in policy for s in ("gap", "gap_cause")]
    for c, sources in extra.items():
        if c in origin:
            origin[c] = list(dict.fromkeys([*origin[c], *sources]))
    for v in policy:
        c = f"{v}__internal_gap"
        if c in origin:
            origin[c] = list(dict.fromkeys([*origin[c], f"{v}__gap"]))
    return origin
