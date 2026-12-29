"""Um mundo sintético pequeno para a cadeia da base (marketdata/cadeia_base): duas rodadas do painel, a base anterior feita pelo motor e a cadeia
que a aprovou, para tests/test_cadeia_base_sintetica.py rodar a cadeia inteira no CI (decisão do pesquisador de 12/12/2026: "Cadeia no pacote,
insumos declarados", com a cadeia numa amostra pequena no CI).

O mundo é montado com as mesmas funções que a cadeia chama: a formação e o preparo da base anterior pelo motor (formation_panel, estimation_preparation)
e as camadas pela marketdata/live/base.py. Os recibos da cadeia anterior (trava.json, formacao/comparacao.json, camadas/relatorio.json) só registram o
sha256 do que foi montado, como a cadeia real registra. A rodada nova repete os dados da anterior, salvo ``mudar``: assim a cadeia confere as
ligações entre as etapas, a vigia, os recibos e os portões; as particularidades dos dados reais ficam com a prova por sha256 no PC.

Nada aqui lê data/ do repositório: tudo fica em ``raiz`` (o projeto) e ``raiz/motor`` (o motor).
"""
import json
import shutil
import zipfile
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import polars as pl

from marketdata.live import base as live_base
from marketdata.services import estimation_preparation, formation_panel
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.identifiers import extract_share_class

COMPANIES = [f"BR_CVM_00010{i}" for i in range(1, 7)]
TICKERS = {c: f"CO{i}3" for i, c in enumerate(COMPANIES, 1)}
DELISTED = date(2022, 9, 15)
LINEAGE_VARIABLES = ["assets", "assets_prior_year_at_current_cutoff", "assets_average", "net_income_total_ttm", "roa_ttm", "equity_total", "cash",
                     "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc", "financial_debt_identified", "gross_debt_without_leases"]
OLD, OLD_BASE_LABEL, NEW, NEW_BASE_LABEL = "r1", "r1_base", "r2", "r2_base"
ACCOUNTS = {"company_id": pl.String, "document_id": pl.String, "document_key": pl.String, "statement_type": pl.String, "consolidated": pl.Boolean, "account_code": pl.String,
            "start_date": pl.String, "end_date": pl.String, "exercise_order": pl.String, "scale": pl.String, "filing_date": pl.String, "analytic_value": pl.Float64}
LAYER_OUTPUTS = ("metadados.parquet", "revisoes_conhecidas_por_linha.csv", "equivalencia_escopo_b3.csv", "equivalencia_escopo_b3_teste.csv", "marcas.csv")


def sha(path) -> str:
    return compute_file_sha256(Path(path))


def write_json(path: Path, value) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return path


def quarter_ends(start: date, end: date) -> list:
    out, d = [], start
    while d <= end:
        out.append(d)
        d = formation_panel.quarter_end(d, 1)
    return out


def trading_days(start: date, end: date) -> list:
    days, d = [], start
    while d <= end:
        if d.weekday() < 5 and (d.month, d.day) not in {(12, 31), (1, 1), (12, 25)}:
            days.append(d)
        d += timedelta(days=1)
    return days


# --- os dados de uma rodada do painel -------------------------------------------------------------------------------------------------------------

def statements(seed: int = 7) -> tuple:
    """(painel, trilha, documentos): uma demonstração por companhia e trimestre, de 2019-03 a 2023-09, com a linhagem das variáveis das regressoras."""
    rng = np.random.default_rng(seed)
    refs = quarter_ends(date(2019, 3, 31), date(2023, 9, 30))
    panel, trail, docs, accounts = [], [], [], []
    for n, c in enumerate(COMPANIES):
        for i, ref in enumerate(refs):
            kind = "DFP" if ref.month == 12 else "ITR"
            known = ref + timedelta(days=80 if kind == "DFP" else 40)
            doc = f"{c}|{kind}|{ref}|1|{n * 100 + i}"
            assets = 1000.0 * (1 + 0.03 * i) * (1 + n * 0.1)
            prior = assets / 1.12
            ni = float(rng.normal(30, 40))
            prior_rev = 300.0 * ref.month / 12 * (1 + n)
            current_rev = prior_rev * float(rng.uniform(0.8, 1.4))
            row = dict(company_id=c, reference_date=str(ref), knowledge_date=f"{known}T00:00:00", filing_version=1, observation_document=doc, document_type=kind,
                       name=f"Companhia {n + 1}", first_version_missing_alert=False, scope_inherited=False, source_scope_label="consolidado", comparability_policy="pit",
                       assets=assets, assets_prior_year_at_current_cutoff=prior, assets_average=(assets + prior) / 2, net_income_total_ttm=ni,
                       roa_ttm=ni / ((assets + prior) / 2), equity_total=assets * 0.4, cash=assets * 0.05, financial_debt_identified=assets * 0.3,
                       gross_debt_without_leases=assets * 0.25, revenue_ttm=prior_rev * 12 / ref.month,
                       revenue_ytd_same_doc=current_rev, revenue_ytd_same_doc_prior_year=prior_rev, revenue_ytd_yoy_same_doc=current_rev / prior_rev - 1,
                       net_income_total_ttm__gap="available", net_income_total_ttm__gap_cause=None,
                       market_value_date=str(ref), beta_months_predecessor=0, beta_months_previous_selection=0, selection_tier="main",
                       instrument_id=f"i{TICKERS[c]}", ticker=TICKERS[c], isin=f"BR{TICKERS[c]}", provider_symbol=TICKERS[c] + ".SA", selection_status="selected",
                       presence=1.0, calculable=True, coverage_fraction=1.0, full_history=True, mean_daily_volume=1e6, liquidity_95=True, window_start="2019-01-01",
                       window_end="2019-12-31", expected_sessions=250, covered_sessions=250, traded_sessions=250, occurrence_start="2019-01-02", occurrence_end="2024-04-30")
            panel.append(row)
            for v in LINEAGE_VARIABLES:
                # uma célula com candidato de escopo misto (a regra B3 testa e recusa: sem contas candidatas), para a camada de equivalência ter linhas
                candidate = (n, i, v) == (0, 8, "net_income_total_ttm")
                if candidate:  # o trimestre individual igual ao consolidado no documento: a regra B3 aceita (equivalente)
                    accounts.append((c, doc.split("|")[-1], doc, "DRE", False, "3.11", str(date(ref.year, ref.month - 2, 1)), str(ref), "ÚLTIMO", "UNIDADE", str(known), ni))
                calc = json.dumps({"accepted_quarters_candidate": {"components": [
                    {"consolidated": scope, "reference_date": str(ref), "value": ni, "observation_document": doc, "component_documents": [doc]} for scope in (True, False)]}})
                trail.append(dict(company_id=c, reference_date=str(ref), variable=v, value=row[v], result_available_from=str(known), result_known_at_observation_cutoff=True,
                                  accepted_series_source_scopes=["consolidated"], unit="ratio" if v in ("roa_ttm", "revenue_ytd_yoy_same_doc") else "BRL", consolidated=True, source_consolidated=True,
                                  component_documents=[doc], calculation_route="reported", reasons=[], observation_document=doc, knowledge_date=str(known),
                                  calculation_warnings=[], calculation_json=calc if candidate else "{}"))
            prior_end = date(ref.year - 1, ref.month, 28) + timedelta(days=4)
            prior_end = prior_end - timedelta(days=prior_end.day)
            docs.append(dict(document_key=doc, company_id=c, document_type=kind, reference_date=str(ref), filing_version=1, filing_date=str(known), regimes=[True],
                             economic_starts=[str(date(ref.year - 1, 1, 1)), str(date(ref.year, 1, 1))], economic_ends=[str(prior_end), str(ref)]))
    return (pl.DataFrame(panel, infer_schema_length=None), pl.DataFrame(trail, infer_schema_length=None), pl.DataFrame(docs, infer_schema_length=None),
            pl.DataFrame(accounts, schema=ACCOUNTS, orient="row"))


def market(folder: Path, seed: int = 11) -> dict:
    """Preços, fontes, candidatos e CDI da formação (o mercado não muda entre as rodadas: a formação o lê com o sha256 do manifest anterior)."""
    rng = np.random.default_rng(seed)
    days = trading_days(date(2019, 1, 2), date(2024, 4, 30))
    prices = []
    for c in COMPANIES:
        level = 10.0
        for d in days:
            level *= float(np.exp(rng.normal(0.0003, 0.015)))
            if c == COMPANIES[-1] and d > DELISTED:  # a última companhia sai da bolsa (o cenário de deslistagem tem linha)
                break
            prices.append(dict(provider_symbol=TICKERS[c] + ".SA", date=d, adjusted_close=level, close=level * 1.1, volume=1000.0))
    index, filler = 1000.0, 5.0
    for d in days:
        index *= float(np.exp(rng.normal(0.0002, 0.01)))
        prices.append(dict(provider_symbol="^BVSP", date=d, adjusted_close=index, close=index, volume=0.0))
        prices.append(dict(provider_symbol="FILL3.SA", date=d, adjusted_close=filler, close=filler, volume=10.0))
    candidates = [dict(company_id=c, ticker=TICKERS[c], share_class="ON", valid_from="2019-01-02", valid_to=str(DELISTED) if c == COMPANIES[-1] else "", provider_symbol=TICKERS[c] + ".SA",
                       instrument_id=f"i{TICKERS[c]}", left_censored="false", isin=f"BR{TICKERS[c]}", predecessor_ticker="", issuer_name=c) for c in COMPANIES]
    folder.mkdir(parents=True, exist_ok=True)
    out = {"prices": folder / "precos.parquet", "sources": folder / "fontes.csv", "candidates": folder / "candidatos.csv", "risk_free": folder / "cdi.parquet",
           "universe": folder / "universo.parquet", "registry": folder / "cadastro.parquet", "comparability_alerts": folder / "alertas_comparabilidade.csv"}
    pl.DataFrame({"company_id": [COMPANIES[1]], "formation_date": ["2021-03-31"], "quebra_comparabilidade_nivel": [True],
                  "quebra_comparabilidade_crescimento": [False]}).write_csv(out["comparability_alerts"])
    pl.DataFrame(prices).write_parquet(out["prices"])
    symbols = sorted({p["provider_symbol"] for p in prices})
    pl.DataFrame(dict(provider_symbol=symbols, status="observed", snapshot="yahoo.json", chart_sha256="abc", obtained_at="2026-10-02")).write_csv(out["sources"])
    pl.DataFrame(candidates).write_csv(out["candidates"])
    pl.DataFrame(dict(date=days, cdi_pct_dia=0.04)).write_parquet(out["risk_free"])
    pl.DataFrame([dict(company_id=c, name=c, included=True, reasons=[], recovered=False, review_class=None, review_reason=None) for c in COMPANIES],
                 schema_overrides={"review_class": pl.String, "review_reason": pl.String, "reasons": pl.List(pl.String)}).write_parquet(out["universe"])
    pl.DataFrame(dict(internal_company_id=COMPANIES, setor_atividade_cvm=["Energia Elétrica", "Alimentos"] * 3, codigo_cvm=[c[-6:] for c in COMPANIES],
                      cnpj_digits=[f"{i:014d}" for i in range(len(COMPANIES))])).write_parquet(out["registry"])
    return out


def formation_config(mkt: dict, panel: Path, output: Path) -> dict:
    return dict(inputs=dict(panel=panel.as_posix(), prices=mkt["prices"].as_posix(), sources=mkt["sources"].as_posix(), candidates=mkt["candidates"].as_posix(),
                            risk_free=mkt["risk_free"].as_posix()),
                output=output.as_posix(), formation_start="2020-03-31", formation_end="2023-12-31", maximum_statement_age_days=200, minimum_symbols_per_day=2,
                benchmark_symbol="^BVSP", instrument_policy=dict(mode="share_class_priority", class_priority=[["ON"], ["PN"], ["UNT"]], minimum_presence=0.95,
                                                                 minimum_coverage=1.0, alternative_class_priority=[["ON", "PN", "UNT"]]),
                flag_beyond_panel_horizon=True, risk_free_rate_column="cdi_pct_dia", statement_fallback=True)


FEATURES = [
    dict(source="roa_ttm", name="roa_pct", transform="percent", dependencies=["net_income_total_ttm", "assets_average", "assets", "assets_prior_year_at_current_cutoff"],
         checks=[dict(operation="ratio", target="roa_ttm", numerator="net_income_total_ttm", denominator="assets_average")], definition="ROA", formula="", unit="pp", limitation=""),
    dict(source="equity_total", denominator="assets", name="equity_assets_pct", transform="ratio_percent", definition="PL", formula="", unit="pp", limitation=""),
    dict(source="assets", name="ln_assets", transform="log_positive", definition="ln", formula="", unit="log", limitation=""),
    dict(source="cash", denominator="assets", name="cash_assets_pct", transform="ratio_percent", required=False, definition="caixa", formula="", unit="pp", limitation=""),
    dict(source="revenue_ytd_yoy_same_doc", name="revenue_growth_pct", transform="percent", dependencies=["revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"],
         required=False, definition="crescimento", formula="", unit="pp", limitation=""),
    # os nomes das variáveis novas da v17 (a trava as procura: mapa_colunas.NEW_FEATURES_V17); aqui, do patrimônio contábil
    dict(source="equity_total", name="ln_bm", transform="log_positive", required=False, definition="ln PL", formula="", unit="log", limitation=""),
    dict(source="equity_total", denominator="assets", name="bm_pl_total", transform="ratio_percent", required=False, definition="PL/ativo", formula="", unit="pp", limitation=""),
]


def base_config(inputs: dict, output: Path) -> dict:
    names = ["return_future_pct", "roa_pct", "equity_assets_pct", "cash_assets_pct"]
    return dict(inputs={k: (v.as_posix() if isinstance(v, Path) else v) for k, v in inputs.items()}, output=output.as_posix(),
                observation_key=["company_id", "formation_date"], signal_column="formation_date", horizon_mode="next_formation_date",
                endpoint_observed_columns=["entry_traded_3m", "exit_traded_3m"], require_endpoints_observed=True, require_b3_endpoints=False,
                reference_start="2019-01-01", reference_end="2023-12-31", assessment_date="2026-10-02", market_coverage_end="2024-04-30", horizon_months=3,
                minimum_presence=0.95, minimum_liquidity_coverage=1.0, maximum_statement_age_days=200, exclude_mixed_scope_features=True,
                extreme_return_abs_flag=1.0, evaluation_split=dict(construction_end="2021-12-31"),
                winsorization=dict(quantiles=[0.1, 0.9], by="signal_date", columns=names, population="formation_eligible", admissible_only=True, na_inadmissible=True),
                maturity_basis="formation_eligible", winsorization_alternatives=[dict(label="w25", quantiles=[0.25, 0.75])],
                estimation_columns=["return_future_pct_winsor", "roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets"],
                positive_denominators=["assets", "assets_average"], small_denominator_fields=["revenue_ttm"], features=FEATURES,
                feature_sets=dict(basico=["roa_pct", "equity_assets_pct", "ln_assets"]), internal_gap_policy=dict(mode="exclude", variables=["net_income_total_ttm"]),
                sensitivity_scenarios=[["main", {}]], export_columns=["return_status_3m", "firm_id", "revenue_ttm"],
                benchmark=dict(symbol="^BVSP", return_column="benchmark_return", require=False), horizon_alternatives=[3],
                gretl_export=dict(columns={"firm_id": "firm_id", "signal_period_id": "time_id", "company_id": "company_id", "formation_date": "formation_date", "return_future_pct_winsor": "ret3m_w",
                                           "roa_pct_winsor": "roa_w", "complete_basico": "complete_basic", "capitalizacao_direitos_economicos": "cap_direitos_econ",
                                           "capitalizacao_quantidade_documental": "cap_qtd_documental"}, booleans_as_integers=True),
                dictionary=[dict(variable="firm_id", definition="id", unit="", formula="", limitation="")],
                company_coverage={"short_series_thresholds": [4, 8]}, minimum_observation_scenarios={"thresholds": [8, 4], "common_set": "basico", "gretl_common": True},
                statement_fallback={"scenarios": ["R1", "R2"]}, revenue_growth_period={"small_base_annual_pct": 1.0, "review_starts": True}, maturity_predecessors=[], prior_eligible_count=True, extra_row_scenarios={"delisting": {"returns_pct": [-30, -100]}},
                quality_flags={"flags": [{"name": "salto_ativo", "rule": "ratio_jump", "current": "assets", "prior": "assets_prior_year_at_current_cutoff", "ratio": 3,
                                          "unless": "quebra_comparabilidade", "gretl": "asset_jump", "explanation": "Salto do ativo"}]})


# --- a capitalização (montar(..., capitalizacao=True)): a formação lê o valor de mercado, e a base tem as variáveis dele ------------------------------

DEBT_FEATURE = dict(source="financial_debt_identified", denominator="assets", name="debt_assets_pct", transform="ratio_percent", definition="dívida", formula="", unit="pp", limitation="")
VALUE_FEATURES = [
    dict(source="market_value", name="ln_me", transform="log_positive", required=False, definition="ln valor de mercado", formula="", unit="log", limitation=""),
    dict(source="equity_total", denominator="market_value", name="bm", transform="ratio", required=False, definition="PL/valor", formula="", unit="razão", limitation=""),
]


SIGNAL_FEATURES = [
    dict(source="mom_12_1", name="mom_pct", transform="percent", required=False, definition="momento", formula="", unit="pp", limitation=""),
    dict(source="beta_capm", name="beta", transform="identity", required=False, definition="beta", formula="", unit="", limitation=""),
]


def capitalization(path: Path, change=None, base_line=None, against=None, late=()) -> Path:
    """Uma tabela de capitalização mensal (e uma linha de dezembro, que a formação não lê), com o log da marca, a lista das diferenças contra ``against`` e o
    manifest ao lado, como a base inteira os grava. ``change``: {(companhia, mês): valor novo, None = vazio}, as linhas que a curadoria mudou, que são também
    o log; ``base_line``: o mesmo para o que muda na própria linha-base, sem correção; ``late``: as correções cuja prova
    foi entregue depois do mês."""
    from marketdata.live.capitalizacao import diferencas_vigente, log_marca_base_inteira

    change, base_line = change or {}, base_line or {}
    rows = []
    for n, c in enumerate(COMPANIES):
        for i, d in enumerate(quarter_ends(date(2020, 3, 31), date(2023, 12, 31))):
            month = f"{d:%Y-%m}"
            value = base_line.get((c, month), 500.0 * (1 + n) * (1 + 0.02 * i))
            corrected = (c, month) in change
            rows.append(dict(company_id=c, ano_mes=month, d=d, finalidade="mensal", me_documental=change.get((c, month), value),
                             me_documental_linha_base=value if corrected else None, correcao_base_inteira="erro_provado" if corrected else None,
                             erro_provado_prova_posterior=(c, month) in late if corrected else None))
        rows.append(dict(company_id=c, ano_mes="2022-12", d=date(2022, 12, 31), finalidade="dezembro_formacao", me_documental=1.0))
    path.parent.mkdir(parents=True, exist_ok=True)
    table = pl.DataFrame(rows, schema_overrides={"me_documental": pl.Float64, "me_documental_linha_base": pl.Float64, "correcao_base_inteira": pl.String, "erro_provado_prova_posterior": pl.Boolean},
                         infer_schema_length=None)
    table.write_parquet(path)
    rules, log, differences = path.parent / "regras.json", path.parent / "log_marca.csv", path.parent / "diferencas_vigente.csv"
    write_json(rules, {"TOLERANCIA_MARCA": 1e-12})
    log_marca_base_inteira(table, {"TOLERANCIA_MARCA": 1e-12}).write_csv(log)
    diferencas_vigente(table, pl.read_parquet(against or path)).write_csv(differences)
    write_json(path.parent / "manifest.json", {"modo": "base_inteira", "codigo": {"x.py": "1"}, "codigo_ff3": {"e04": {"codigo": "1", "regras": {}}}, "insumos": {"comparar": {"sha256": sha(against or path)}},
                                               "regras": {"regras.json": {"caminho": rules.as_posix(), "sha256": sha(rules)}},
                                               "saidas_sha256": {p.name: sha(p) for p in (path, log, differences)}})
    return path


def factors(path: Path) -> Path:
    days = trading_days(date(2019, 1, 2), date(2024, 4, 30))
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame({"Date": [str(d) for d in days], "Rm_minus_Rf": 0.0002, "SMB": 0.0001, "HML": 0.0001, "Risk_Free": 0.0003}).write_csv(path)
    return path


def with_value(cfg: dict) -> dict:
    """A configuração da base com as variáveis do valor de mercado."""
    cfg["features"] = cfg["features"] + VALUE_FEATURES
    cfg["feature_sets"] = {**cfg["feature_sets"], "mercado": ["roa_pct", "ln_me", "bm"]}
    cfg["winsorization"]["columns"] = [*cfg["winsorization"]["columns"], "bm"]
    cfg["market_columns"] = {**cfg.get("market_columns", {}), "market_value": "market_value_date"}
    cfg["export_columns"] = [*cfg["export_columns"], "market_value", "market_value_date"]
    cfg["gretl_export"]["columns"] = {**cfg["gretl_export"]["columns"], "ln_me": "ln_me", "bm_winsor": "bm_w", "complete_mercado": "complete_market"}
    return cfg


# --- os retornos (montar(..., retornos=True)): a formação lê correções de retorno, e a cadeia ganha o registro e as séries da B3 ----------------------

SUSPENDED = {COMPANIES[0]: "2021-03-31", COMPANIES[-1]: "2022-06-30"}  # a segunda é a janela da saída da bolsa, que o registro resolve


def return_corrections(prices: Path, path: Path) -> Path:
    """As correções de retorno da base anterior: duas janelas suspensas."""
    days = pl.read_parquet(prices).filter(pl.col("provider_symbol") == "^BVSP")["date"].sort().to_list()
    rows = []
    for company, formation in SUSPENDED.items():
        d = date.fromisoformat(formation)
        entry, exit_ = next(x for x in days if x > d), next(x for x in days if x >= formation_panel.quarter_end(d, 1))
        rows.append(dict(company_id=company, formation_date=d, provider_symbol=TICKERS[company] + ".SA", entry=entry, exit=exit_, evidence="suspensa (sintética)",
                         correction_type="suspend", entry_adjusted=None, exit_adjusted=None, entry_volume=None, exit_volume=None))
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, schema_overrides={k: pl.Float64 for k in ("entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume")}).write_parquet(path)
    return path


UNLISTED = (COMPANIES[0], "2021-12-31")  # janela com retorno que a tabela de alertas da base anterior não traz


def window_alerts(returns: Path, folder: Path) -> dict:
    """Os insumos dos alertas de janela da base anterior: toda janela com retorno conferida com a B3, e o teste do provento repetido que as leu."""
    folder.mkdir(parents=True, exist_ok=True)
    r = pl.read_parquet(returns).filter((pl.col("horizon_months") == 3) & pl.col("return_yahoo_adj").is_not_null())
    keys = r.select("company_id", "formation_date")
    listed = keys.filter(~((pl.col("company_id") == UNLISTED[0]) & (pl.col("formation_date").cast(pl.String).str.slice(0, 10) == UNLISTED[1])))
    listed.with_columns(pl.lit("divergencia_1_5pp").alias("return_cross_check"), pl.lit(None, pl.String).alias("provento_repetido_na_janela"),
                        pl.lit(False).alias("situacao_especial_na_janela")).write_parquet(folder / "alertas.parquet")
    keys.write_parquet(folder / "testadas.parquet")
    r.write_parquet(folder / "retornos_testados.parquet")
    return {"window_alerts": folder / "alertas.parquet", "v9_window_alerts": folder / "testadas.parquet", "v9_returns": folder / "retornos_testados.parquet"}


def b3_series(prices: Path, path: Path, cash: dict = None, breaks: dict = None, formula: str = "canonical", rights=(), special: tuple = None) -> Path:
    """As séries da B3 das companhias, do fechamento do Yahoo sem ajuste. ``cash``: {(companhia, dia): fração do fechamento anterior paga em dinheiro};
    ``breaks``: {(companhia, dia)} em que a série abre outro segmento; ``rights``: os que abrem pela marca de um direito de subscrição;
    ``special``: (companhia, mês) negociado no boletim de recuperação judicial."""
    frames = []
    for company, ticker in TICKERS.items():
        x = pl.read_parquet(prices).filter(pl.col("provider_symbol") == ticker + ".SA").sort("date")
        dates, close = x["date"].to_list(), x["close"].to_list()
        paid = [0.0] + [close[i - 1] * (cash or {}).get((company, str(dates[i])), 0.0) for i in range(1, len(close))]
        reasons = ["spinoff_or_subscription" if (company, str(d)) in rights else "unrecorded_stock_event" if (company, str(d)) in (breaks or ()) else None for d in dates]
        cut = [r is not None for r in reasons]
        gross = [1.0] + [(close[i] + paid[i]) / close[i - 1] if formula == "canonical" else close[i] / (close[i - 1] - paid[i]) for i in range(1, len(close))]
        f = pl.DataFrame(dict(provider_symbol=ticker + ".B3", company_id=company, share_type=extract_share_class(ticker), date=dates, close=close,
                              cash_per_share=paid, share_ratio=1.0, volume=1000.0,
                              events="", ex_marks="", distribution_changed=False, ratio_event=False, cash_event=np.array(paid) > 0,
                              bdi_code=["08" if (company, f"{d}"[:7]) == special else "02" for d in dates],
                              break_reason=reasons, adjustment_segment=np.cumsum(cut),
                              _log=[0.0 if b else float(np.log(g)) for b, g in zip(cut, gross)]), schema_overrides={"break_reason": pl.String})
        cum = pl.col("_log").cum_sum().over("adjustment_segment")
        frames.append(f.with_columns(cum.alias("_c")).with_columns((pl.col("close").last().over("adjustment_segment") * (
            pl.col("_c") - pl.col("_c").last().over("adjustment_segment")).exp()).alias("adjusted_close")).drop("_log", "_c"))
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.concat(frames).write_parquet(path)
    return path


def installments(path: Path = None, **change) -> pl.DataFrame:
    """A tabela das parcelas iguais da B3 (vazia sem ``change``), gravada em ``path``."""
    row = dict(company_id=COMPANIES[0], typeStock=extract_share_class(TICKERS[COMPANIES[0]]), corporateAction="DIVIDENDO", lastDatePriorEx="09/08/2021", valueCash="1",
               quotedPerShares="1", dateApproval="01/08/2021", n="2", conta="2", prova="documento", total_data="2") | change
    table = pl.DataFrame([row]) if change else pl.DataFrame([row]).clear()
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        table.write_csv(path)
    return table


def exit_registry(path: Path, **change) -> Path:
    """O registro da saída da bolsa: a última companhia sai em dinheiro."""
    row = dict(company_id=COMPANIES[-1], formation_date="2022-06-30", simbolo_b3=TICKERS[COMPANIES[-1]] + ".B3", tipo="dinheiro", valor_dinheiro="20", relacao_troca="",
               simbolo_incorporadora="", documento="fato relevante sintético", sha256="ab" * 32, publicado_em="2022-09-01") | change
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame([row]).write_csv(path)
    return path


def subscription_rights(path: Path, **change) -> Path:
    """A tabela dos direitos de subscrição: uma janela da primeira companhia, com um direito que vale perto de um décimo da ação."""
    row = dict(company_id=COMPANIES[0], formation_date="2022-03-31", simbolo_b3=TICKERS[COMPANIES[0]] + ".B3", tipo="direito", decisao="corrigir", dia_ex="2022-05-16", novas_por_acao="0.5",
               direito=TICKERS[COMPANIES[0]][:-1] + "1", preco_do_direito="2", preco_em="2022-06-08", documento="aviso sintético", sha256="cd" * 32, motivo="") | change
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame([row]).write_csv(path)
    return path


# --- o mercado estendido (montar(..., corte=dia)): a base anterior lê o mercado até o corte, e a montagem traz o resto ---------------------------------

def cut_market(mkt: dict, cut: date, target: Path, extra: Path = None, signal: Path = None) -> Path:
    """Corta os arquivos do mercado em ``cut`` e grava em ``target`` a montagem que os estende até o fim, como live/mercado_estendido a grava (o arquivo
    anterior primeiro), com o CDI e os fatores inteiros ao lado e a fila de curadoria com um ponto. ``signal``: a série da B3 dos sinais, que a montagem não muda."""
    target.mkdir(parents=True, exist_ok=True)
    full = pl.read_parquet(mkt["prices"])
    old, tail = full.filter(pl.col("date") <= cut), full.filter(pl.col("date") > cut)
    old.write_parquet(mkt["prices"])
    pl.concat([old, tail]).write_parquet(target / "precos.parquet")
    cdi = pl.read_parquet(mkt["risk_free"])
    cdi.write_parquet(target / "cdi.parquet")
    cdi.filter(pl.col("date") <= cut).write_parquet(mkt["risk_free"])
    if extra is not None:
        rows = pl.read_csv(extra, infer_schema_length=0)
        rows.write_csv(target / "nefin.csv")
        rows.filter(pl.col("Date") <= str(cut)).write_csv(extra)
    pl.DataFrame({"tipo": ["sem_barra_nova"], "item": ["CO63.B3"], "data": [str(cut)], "achado": ["vivo no corte"]}).write_csv(target / "fila_mercado.csv")
    write_json(target / "insumos.json", {"prices": "precos.parquet", "signal_reference_series": [{"sem_mudanca": signal.as_posix()}] if signal else []})
    write_json(target / "manifest.json", {"codigo": {"y.py": "1"}, "corte": str(cut), "fim": str(full["date"].max()), "fontes": {"prices": {"sha256": sha(mkt["prices"])}},
                                          "saidas": {n: {"sha256": sha(target / n)} for n in ("precos.parquet", "fila_mercado.csv")}})
    return target


def fca_archive(path: Path) -> str:
    """O FCA de 2019 de todas as companhias, no formato dos dados abertos."""
    path.parent.mkdir(parents=True, exist_ok=True)
    main = "ID_DOC;DT_RECEB\n" + "".join(f"{i};2019-01-10\n" for i in range(len(COMPANIES)))
    general = "Data_Referencia;Versao;ID_Documento;Codigo_CVM;Setor_Atividade;Situacao_Registro_CVM;Situacao_Emissor;Nome_Empresarial\n" + "".join(
        f"2019-01-01;1;{i};{c[-6:]};Alimentos;Ativo;Fase Operacional;Companhia {i}\n" for i, c in enumerate(COMPANIES))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("fca_cia_aberta_2019.csv", main.encode("latin1"))
        z.writestr("fca_cia_aberta_geral_2019.csv", general.encode("latin1"))
    return path.as_posix()


# --- o mundo --------------------------------------------------------------------------------------------------------------------------------------

def release(live: Path, label: str, previous: str, panel: pl.DataFrame, trail: pl.DataFrame, docs: pl.DataFrame) -> Path:
    """data/live/<rótulo>: painel, documentos, linhagem (a trilha sem calculation_json), dicionário e o recibo."""
    folder = live / label
    folder.mkdir(parents=True, exist_ok=True)
    panel.write_parquet(folder / "painel_fundamentos.parquet")
    docs.write_parquet(folder / "documentos.parquet")
    trail.drop("calculation_json").write_parquet(folder / "linhagem_pit.parquet")
    pl.DataFrame({"variable": panel.columns}).write_parquet(folder / "dicionario.parquet")
    write_json(folder / "release.json", {"nome": label, "anterior": previous, "regras": [],
                                         "sha256": {n: sha(folder / n) for n in ("painel_fundamentos.parquet", "documentos.parquet", "linhagem_pit.parquet")}})
    return folder


def run_folder(folder: Path, trail: pl.DataFrame, docs: pl.DataFrame, accounts: pl.DataFrame) -> Path:
    """<motor>/vivo_<rótulo>: a trilha reintegrada, as contas candidatas (só no basic), a lista do reapresentado e as fontes que a publicação marcou (nenhuma)."""
    (folder / "pit/reintegrado").mkdir(parents=True, exist_ok=True)
    trail.write_parquet(folder / "pit/reintegrado/analytical_long.parquet")
    stages = []
    for stage in ("basic", "legacy", "current"):
        path = folder / f"contas/{stage}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        (accounts if stage == "basic" else accounts.clear()).write_parquet(path)
        stages.append({"name": stage, "accounts": path.as_posix()})
    docs.write_parquet(folder / "reapresentado_documentos.parquet")
    write_json(folder / "configs/run_pit.json", {"stages": stages})
    write_json(folder / "configs/run_restated.json", {"documents": (folder / "reapresentado_documentos.parquet").as_posix()})
    marks = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "_marcas": pl.List(pl.String), "mudou_valor": pl.Boolean})
    (folder / "publicacao").mkdir(parents=True, exist_ok=True)
    marks.write_parquet(folder / "publicacao/fontes_mudadas.parquet")
    marks.write_parquet(folder / "publicacao/fontes_mudadas_reapresentado.parquet")
    return folder


def flag_sources(folder: Path, anchor: Path) -> dict:
    """As tabelas curadas das marcas (fontes_marcas da configuração) e os logs da curadoria viva, com uma linha cada, fora das linhas da formação."""
    folder.mkdir(parents=True, exist_ok=True)
    c = COMPANIES[0]
    tables = {"fixed": pl.DataFrame({"company_id": [c], "formation_date": ["2018-06-30"], "janela_apos_cancelamento_registro": ["false"]}),
              "units": pl.DataFrame({"company_id": [c], "ano_mes": ["2018-06"], "tipo": ["classes_pela_unit"]}),
              "capitalization_v15": pl.DataFrame({"company_id": [c], "ano_mes": ["2018-06"], "tipo": ["quantidade_documental_fora_do_ff3"]}),
              "capitalization_v15_3": pl.DataFrame({"company_id": [c], "ano_mes": ["2018-09"], "tipo": ["escala_potencia_10"]}),
              "capitalization_v17": pl.DataFrame({"company_id": [c], "formation_date": ["2018-09-30"]}),
              "cfo_levels": pl.DataFrame({"company_id": [c], "reference_date": ["2018-03-31"], "nivel": ["1"]}),
              "successions": pl.DataFrame({"company_id": [c], "predecessor_company_id": [""]})}
    out = {}
    for name, frame in tables.items():
        frame.write_csv(folder / f"{name}.csv")
        out[name] = folder / f"{name}.csv"
    out["anchor"] = anchor
    for name in ("viva", "auditoria", "marca"):
        pl.DataFrame({"company_id": [c], "ano_mes": ["2018-12"]}).write_csv(folder / f"log_{name}.csv")
    out["live_capitalization"] = [folder / "log_viva.csv"]
    return out


def write_layers(folder: Path, layers: dict) -> dict:
    """As camadas como a etapa camadas.main as grava (parquet zstd, CSV sem troca de fim de linha)."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, frame in layers.items():
        if name.endswith(".parquet"):
            frame.write_parquet(folder / name, compression="zstd")
        else:
            (folder / name).write_text(frame.write_csv(), encoding="utf8", newline="")
    return {n: sha(folder / n) for n in LAYER_OUTPUTS}


LATE = (COMPANIES[2], ("2021-06-30", "2021-09-30", "2021-12-31"))  # as demonstrações que a rodada anterior só tinha na versão 2, entregue depois


def restated_later(frame: pl.DataFrame) -> pl.DataFrame:
    """O painel, a trilha ou a lista de documentos como a rodada anterior os via: as demonstrações de LATE só na versão 2, entregue em 2023-05-02."""
    company, refs = LATE
    hit = (pl.col("company_id") == company) & pl.col("reference_date").is_in(refs)
    out = []
    for c, kind in frame.schema.items():
        if c in ("observation_document", "document_key"):
            new = pl.col(c).str.replace(r"\|1\|(\d+)$", "|2|9$1")
        elif c == "component_documents":
            new = pl.col(c).list.eval(pl.element().str.replace(r"\|1\|(\d+)$", "|2|9$1"))
        elif c == "filing_version":
            new = pl.lit(2, kind)
        elif c in ("knowledge_date", "result_available_from", "filing_date"):
            new = pl.lit("2023-05-02T00:00:00" if c == "knowledge_date" and "assets" in frame.columns else "2023-05-02")
        else:
            continue
        out.append(pl.when(hit).then(new).otherwise(pl.col(c)).alias(c))
    return frame.with_columns(out)


def layers_of(formation_b: Path, trail: Path, lineage: Path, documents: Path, accounts: list, sources: live_base.FlagSources, cfg: dict) -> dict:
    """As camadas pelas funções da base viva, como a etapa camadas.main as faz."""
    lineage_rows = live_base.lineage(lineage, live_base.lineage_variables(cfg))
    revisions = live_base.known_revisions(formation_b, lineage_rows, documents)
    catalog, tested = live_base.scope_equivalence(trail, lineage_rows, accounts, documents)
    marks, _ = live_base.row_flags(formation_b, trail, revisions, sources, live_base.ttm_conflicts(trail))
    return {"metadados.parquet": lineage_rows, "revisoes_conhecidas_por_linha.csv": revisions, "equivalencia_escopo_b3.csv": catalog,
            "equivalencia_escopo_b3_teste.csv": tested, "marcas.csv": marks}


def montar(raiz: Path, capitalizacao: bool = False, retornos: bool = False, corte: date = None, fca: bool = False, sinais: bool = False,
           a_antiga: date = None, versao1: bool = False, divida: bool = False) -> Path:
    """Monta o mundo em ``raiz`` e devolve a configuração da cadeia (config/cadeia_base/sintetica.json, caminhos relativos à raiz e o motor em raiz/motor).
    Com ``capitalizacao``, a formação lê o valor de mercado de uma tabela (data/research/cap_antiga); com ``retornos``, ela lê correções de
    retorno (data/research/ret_antigo); com ``corte``, o mercado da base anterior termina nele e data/research/mercado_novo traz a montagem; com ``fca``,
    a base anterior tem os FCAs de que a decisão fca_situation precisa; com ``sinais`` (e ``capitalizacao``), a formação corrige momento e betas por uma série da
    B3 sem proventos (data/research/serie_antiga), e a base tem as variáveis deles; com ``a_antiga``, a formação A da base anterior lê outro mercado, que para
    nesse dia antes do corte (a cadeia que vem do Bloco 8), e só a B lê o que a montagem estende; com ``versao1``, a rodada nova acha a versão 1 de três
    demonstrações que a anterior só conhecia pela reapresentação (LATE)."""
    raiz = Path(raiz)
    live, motor = raiz / "data/live", raiz / "motor"
    panel, trail, docs, accounts = statements()
    if capitalizacao:
        panel = panel.drop("market_value_date")  # vem da tabela de capitalização, pela formação
    new_panel, new_trail, new_docs = panel, trail, docs
    if versao1:
        panel, trail, docs = (restated_later(f) for f in (panel, trail, docs))
    # a rodada anterior: o painel r1, a release da base anterior (r1_base, o mesmo painel) e a pasta da rodada no motor
    write_json(raiz / "versionado/live/versao_substituida.json", {"version": "versao_substituida_sintetica", "reread_in_force": True})  # a regra da leitura na versão em vigor
    release(live, OLD, "r0", panel, trail, docs)
    release(live, OLD_BASE_LABEL, OLD, panel, trail, docs)
    old_run = run_folder(motor / f"vivo_{OLD}", trail, docs, accounts)
    # a formação da base anterior (A e B, a mesma configuração) pelo motor, sobre o painel da r1_base
    mkt = market(raiz / "data/research/mercado")
    if capitalizacao:
        value_inputs = {"market_factors": factors(raiz / "data/research/mercado/nefin.csv").as_posix(),
                        "market_capitalization": capitalization(raiz / "data/research/cap_antiga/capitalizacao_documental.parquet").as_posix()}
    if sinais:
        old_series = b3_series(mkt["prices"], raiz / "data/research/serie_antiga/series_b3.parquet")
    if corte:
        cut_market(mkt, corte, raiz / "data/research/mercado_novo", raiz / "data/research/mercado/nefin.csv" if capitalizacao else None, old_series if sinais else None)
    first = dict(mkt)
    if a_antiga:
        first["prices"] = raiz / "data/research/mercado_da_a/precos.parquet"
        first["prices"].parent.mkdir(parents=True)
        pl.read_parquet(mkt["prices"]).filter(pl.col("date") <= a_antiga).write_parquet(first["prices"])
    old_staging = motor / f"vivo_{OLD_BASE_LABEL}"
    old_panel = live / OLD_BASE_LABEL / "painel_fundamentos.parquet"
    for run in ("A", "B"):
        cfg = formation_config(first if run == "A" else mkt, old_panel, old_staging / f"formacao/{run}/resultado")
        if capitalizacao:
            cfg["inputs"] |= value_inputs
            cfg["market_signals"] = {}
        if sinais:
            cfg["inputs"]["signal_reference_series"] = [old_series.as_posix()]
            cfg["market_signals"] = {"event_corrections": {}}
        if retornos:
            cfg["inputs"]["return_corrections"] = return_corrections(mkt["prices"], raiz / "data/research/ret_antigo/correcoes_retorno.parquet").as_posix()
        write_json(old_staging / f"formacao/{run}/formacao.json", cfg)
        formation_panel.execute(old_staging / f"formacao/{run}/formacao.json")
    formation_b = old_staging / "formacao/B/resultado/painel_formacao.parquet"
    fs = flag_sources(raiz / "data/research/marcas", formation_b)  # a âncora: a formação B da base anterior (nenhuma linha pendente de curadoria)
    features = FEATURES + ([DEBT_FEATURE] if divida else [])
    linhagem_cfg = write_json(raiz / "examples/linhagem_sintetica.json", {"features": features})
    sources = live_base.FlagSources(**{k: v for k, v in fs.items() if k != "live_capitalization"},
                                    live_capitalization=(*fs["live_capitalization"], raiz / "data/research/marcas/log_auditoria.csv", raiz / "data/research/marcas/log_marca.csv"),
                                    documents=live / OLD / "documentos.parquet")
    account_files = [Path(s["accounts"]) for s in json.loads((old_run / "configs/run_pit.json").read_text("utf8"))["stages"]]
    layers = layers_of(formation_b, old_run / "pit/reintegrado/analytical_long.parquet", live / OLD / "linhagem_pit.parquet", live / OLD / "documentos.parquet",
                       account_files, sources, {"features": features})
    layer_sha = write_layers(old_staging / "camadas", layers)
    # a base anterior pelo motor, sobre a formação B e as camadas, no staging; depois copiada como a etapa copiar copia (base.json vira base_rodada.json)
    old_base = live / "bases/viva_r1"
    corrections = old_staging / "base/correcoes_valor_r1.csv"
    corrections.parent.mkdir(parents=True, exist_ok=True)
    corrections.write_text("company_id,reference_date,variable,action,reason,evidence\n", encoding="utf8", newline="")
    inputs = {"panel": formation_b, "returns": old_staging / "formacao/B/resultado/retornos_formacao.parquet",
              "fallback_panel": old_staging / "formacao/B/resultado/demonstracoes_anteriores.parquet", "lineage": old_staging / "camadas/metadados.parquet",
              "scope_equivalence": old_staging / "camadas/equivalencia_escopo_b3.csv", "row_flags": old_staging / "camadas/marcas.csv",
              "documents": live / OLD / "documentos.parquet", "scale_panel": old_panel, "value_corrections": corrections, "universe": mkt["universe"], "registry": mkt["registry"],
              "comparability_alerts": mkt["comparability_alerts"]}
    if fca:
        inputs["fca_archives"] = [fca_archive(raiz / "data/research/fca/fca_cia_aberta_2019.zip")]
    if retornos:
        inputs |= window_alerts(inputs["returns"], raiz / "data/research/alertas")
    cfg = base_config(inputs, old_staging / "base/resultado")
    if versao1:  # um motivo próprio de cenário que é da demonstração em vigor: a idade dela
        cfg["sensitivity_scenarios"] = [*cfg["sensitivity_scenarios"], ["idade_maxima_120_dias", {"maximum_statement_age_days": 120}]]
    cfg["quality_gate"] = True  # como a base publicada: o portão relê as saídas e o registro das causas de estresse, e a vigia vê
    if retornos:
        cfg["window_alerts"] = {"neutral_values": ["concordante", "corrigido_para_b3", "saida_opa_dinheiro"]}
        cfg["quality_flags"]["dividend_test_state"] = True
    if divida:
        cfg["features"] = cfg["features"] + [DEBT_FEATURE]
    if fca:  # a conferência das decisões lê a variável da dívida; aqui, do caixa
        cfg["features"] = cfg["features"] + [{**next(f for f in FEATURES if f["name"] == "cash_assets_pct"), "name": "debt_assets_pct"}]
    if sinais:
        cfg["features"] = cfg["features"] + SIGNAL_FEATURES
        cfg["market_columns"] = {"mom_12_1": "mom_end_date", "beta_capm": "formation_date"}
    if corte:
        cfg["market_coverage_end"] = str(corte)
    write_json(old_staging / "base/base.json", with_value(cfg) if capitalizacao else cfg)
    estimation_preparation.execute(old_staging / "base/base.json")
    shutil.copytree(old_staging / "base/resultado", old_base)
    shutil.copy2(old_staging / "base/base.json", old_base / "base_rodada.json")
    for k in ("value_corrections", "lineage", "scope_equivalence", "row_flags"):
        shutil.copy2(inputs[k], old_base / Path(inputs[k]).name)
    base_files = ("manifest.json", "config_used.json", "base_principal.parquet", "observacoes_auditadas.parquet")
    # os recibos da cadeia anterior: só o sha256 do que foi montado, com tudo_ok
    old_chain = raiz / "data/audits/r1_base"
    write_json(old_chain / "trava.json", {"tudo_ok": True, "sha256": {**{n: sha(old_base / n) for n in base_files}, "base.json": sha(old_base / "base_rodada.json")}})
    write_json(old_chain / "formacao/comparacao.json", {"tudo_ok": True, "sha256": {f"painel_{r}": sha(old_staging / f"formacao/{r}/resultado/painel_formacao.parquet")
                                                                                     for r in ("A", "B")}})
    write_json(old_chain / "camadas/relatorio.json", {"tudo_ok": True, "sha256": layer_sha})
    main = pl.read_parquet(old_base / "base_principal.parquet")
    # a rodada nova: os mesmos dados (salvo ``mudar``), a release r2 e a pasta da rodada
    release(live, NEW, OLD_BASE_LABEL, new_panel, new_trail, new_docs)
    pl.DataFrame([(c, LATE[0], f"{NEW}: documentos novos ou reapresentados da companhia") for c in panel.columns] if versao1 else [],
                 schema={"coluna": pl.String, "company_id": pl.String, "causa": pl.String}, orient="row").write_parquet(live / NEW / f"mudancas_vs_{OLD_BASE_LABEL}.parquet")
    run_folder(motor / f"vivo_{NEW}", new_trail, new_docs, accounts)
    write_json(live / "catalogo_live.json", {"latest": NEW, "releases": {OLD: {}, OLD_BASE_LABEL: {}, NEW: {"panel": f"data/live/{NEW}/painel_fundamentos.parquet"}}})
    rel = lambda p: Path(p).relative_to(raiz).as_posix()
    config = {"descricao": "mundo sintético da cadeia da base (tests/cadeia_sintetica.py)", "rotulo": NEW, "anterior": OLD_BASE_LABEL, "rotulo_base": NEW_BASE_LABEL,
              "motor": motor.as_posix(), "rodada": (motor / f"vivo_{NEW}").as_posix(), "staging": (motor / f"vivo_{NEW_BASE_LABEL}").as_posix(),
              "recibos": f"data/audits/{NEW_BASE_LABEL}", "base_anterior": rel(old_base), "base_nova": "data/live/bases/viva_r2",
              "staging_anterior": old_staging.as_posix(), "recibos_anterior": rel(old_chain), "rodada_anterior": old_run.as_posix(), "rotulo_rodada_anterior": OLD,
              "configuracao_da_linhagem": rel(linhagem_cfg),
              "fontes_marcas": {**{k: rel(v) for k, v in fs.items() if k != "live_capitalization"}, "live_capitalization": [rel(v) for v in fs["live_capitalization"]]},
              "log_auditoria": "data/research/marcas/log_auditoria.csv", "log_marca": "data/research/marcas/log_marca.csv", "nome_correcoes": "correcoes_valor_r2.csv",
              "correcoes_v17": "so_sobre_valor_corrigido", "amostra_principal_esperada": {"linhas": main.height, "companhias": main["company_id"].n_unique()},
              "regra_da_trava": "regras_r2", "rotulos_da_trava": {"a": "viva_r1", "b": "viva_r2"},
              "trava": {"so_elegibilidade": "aceitar", "motivos_proprios": True, "nome_pela_trilha": True, "sufixo_da_pasta": "", "pasta_dos_cenarios": "r2_base_cenarios"},
              "colunas_retiradas_da_formacao": [], "cadeia_antiga": [f"vivo_{OLD_BASE_LABEL}/", f"data/live/{OLD}/"]}
    return write_json(raiz / "config/cadeia_base/sintetica.json", config)
