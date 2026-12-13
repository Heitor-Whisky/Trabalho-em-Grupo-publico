"""Trava da base v17 contra a v16.2, pela trava-mestra (marketdata/validation/delivery_lock.py): cada linha nova ou retirada e cada célula alterada tem causa por
célula lida fora da base, dentro de um limite de magnitude.

Executar da raiz, depois da base v17: python data/audits/didatico_v17_20261030/trava_v17.py
Os dois sentidos: a configuração gerada aqui (trava/trava_v17.json) e a saída em trava/ (trava_mestra.json e as tabelas). O column_map liga cada coluna da base às suas
variáveis de origem pela configuração usada (o gerador é data/audits/v17_20261030/trava/controle.py), mais MARKET_SOURCES.
Causas, na ordem:
- pit_v17: diferencas_v17_v16_2_pit.csv do comparador da rodada contábil; variavel por célula;
- valor_documentado e valor_na: correcoes_valor_v17.csv, pela ação;
- formacao_<causa>: as células aceitas pela trava da formação (trava/<tabela>/trava_mestra_celulas.csv da formação), uma causa por origem: contabil, capitalizacao, sucessao,
  retorno, regra e demonstracao_diferente;
- linhagem_v17 e escopo_b3: os metadados e o catálogo da regra B3 da v16.2 contra os desta pasta;
- marcas_v17 e alertas_v17: as marcas e os alertas de comparabilidade, idem;
- pl_controladores: a troca do numerador do B/M, nas linhas do painel v17 em que equity_controlling difere de equity_total;
- crescimento_periodo: as linhas em que revenue_growth_period dá outro período com review_starts (D10). A função da preparação roda aqui, com e sem a chave, sobre a formação;
- variavel_nova: ln_bm e bm_pl_total, uma chave por data, para os limites novos da winsorização.
Linhas: nova ou retirada só com célula aceita na trava da formação. recalculo_winsor e recalculo_historico como na trava-mestra. limites: EXCECOES_BM cobre as datas de bm,
porque o numerador muda em todas. dicionario e cenarios com as listas declaradas abaixo. Depois, o Gretl contra a base (a checagem de trava_v16.py).
Limites: LIMITS. Valor acima do limite só com exceção nominal em excecoes_base_v17.csv, e limite de winsorização em excecoes_limites_v17.csv com o motivo em LIMIT_REASONS.
Saídas nesta pasta: trava_v17.json (no formato que a planilha lê), celulas_alteradas_v17.csv e trava/. Falha com qualquer checagem que não passe.
"""
import json
import sys
from pathlib import Path

import pandas as pd
import polars as pl

from _v17 import BASE, BASE_V162, D162, DOCUMENTS, FORMATION, FORMATION_DIR, O, PANEL, ROOT, V17, load

from marketdata.services import estimation_preparation as ep
from marketdata.utils.files import compute_file_sha256
from marketdata.validation.delivery_lock import run

L = load("data/audits/didatico_v16_20261028/trava_v16.py")
L.B = BASE
OUT = O / "trava"
CAUSES = OUT / "causas"
PIT_CELLS = V17 / "diferencas_v17_v16_2_pit.csv"
LABELS = {"a": "v16.2", "b": "v17"}
KEY = ["company_id", "formation_date"]
PK = ["company_id", "reference_date"]
LIMITS = {"pit_v17": 1.0, "valor": 2.0, "formacao": 1.0, "capitalizacao": 0.95, "sucessao": 0.6, "retorno": 0.8, "linhagem": 1.0, "escopo_b3": 1.0, "marcas": 1.0, "alertas": 1.0,
          "pl_controladores": 1.0, "crescimento": 2.0, "variavel_nova": 1.0}
EXCEPTIONS = O / "excecoes_base_v17.csv"  # causa, company_id, formation_date, coluna, motivo (gerar_excecoes_base_v17.py: só células com origem lida na formação)
# Limites de winsorização acima de 10%: a data ganhou ou perdeu um extremo por uma correção da v17, e nenhuma outra linha muda. Lidos em trava_mestra_limites.csv.
LIMIT_REASONS = {"asset_turnover": "NA de giro por receita negativa (AES Tietê 2016-09, Gafisa 2017-12) e linha nova da Auren Participações com giro zero (2021-06), em caudas próximas de zero",
                 "beta_capm": "betas refeitos nas janelas corrigidas ou suspensas (Klabin, Taurus, PRIO) e linha nova da Smiles com beta pela sucessão, em caudas próximas de zero",
                 "cfo_assets_pct": "FCO pela ponte ou NA dos três níveis (OSX, Allied, Vamos, Casas Bahia, Magazine Luiza) e linha nova da Smiles (2018-03) mudam o extremo da data",
                 "excess_return_pct": "janela da GSHP3 de 2018-12-31 suspensa: sai o extremo inferior da data", "excess_rf_pct": "janela da GSHP3 de 2018-12-31 suspensa: sai o extremo inferior da data",
                 "return_future_pct": "janela da GSHP3 de 2018-12-31 suspensa: sai o extremo inferior da data", "ret_ff3_pct": "retorno FF3 da Smiles refeito com o beta da sucessão",
                 "mom_pct": "linha nova da Raia Drogasil em 2012 (escopo) e janela da GSHP3 suspensa, que tira a linha de 2019-09 da base", "revenue_growth_pct": "linhas novas por escopo e sucessão (Locamerica 2018-06, Armac e Auren 2022-06)",
                 "roa_pct": "linha nova da Smiles em 2018-03 pela sucessão entra na cauda superior"}
SCENARIO_REASONS = {"com_maturacao_4": "6 pares de maturação novos das sucessões, mais as linhas novas", "sem_quebra_comparabilidade": "513 alertas novos ou revistos retiram mais linhas",
                    "minimo_20_obs_comum": "conjunto comum sem ln_assets no mercado: companhias passam do mínimo", "minimo_16_obs_comum": "conjunto comum sem ln_assets no mercado: companhias passam do mínimo",
                    "minimo_8_obs_comum": "conjunto comum sem ln_assets no mercado: companhias passam do mínimo"}
NEW_FEATURES = ["ln_bm", "bm_pl_total"]
SUFFIXES = ("_available_from", "_known_at_signal", "_cutoff_mark", "_routes", "_mixed_scope", "_components_consistent", "_admissible")
WINSOR = ("_winsor", "_winsor_w25")
NEW_MARKS = ["cfo_ponte_substituida", "cfo_ponte_na", "ttm_rotas_divergentes", "capitalizacao_v17_corrigida", "sucessao_v17"]
NEW_COLUMNS = NEW_FEATURES + [f + s for f in NEW_FEATURES for s in SUFFIXES + WINSOR] + NEW_MARKS + [
    "equity_controlling", "equity_noncontrolling", "market_value_reference", "mom_12_1_compound", "mom_compound_mark", "return_to_last_trade_3m", "last_trade_date_3m",
    "benchmark_filled_3m", "complete_mercado_anterior", "formation_known_date", "revenue_growth_start_reviewed"]
REMOVED_COLUMNS = ["escala_suspeita"]
DICTIONARY_ALTERED = ["bm", "complete_mercado", "formacao_2011", "ln_me", "maturity_via_predecessor", "v12_mills", "value_corrections"]
SCENARIOS_ADDED = ["bm_nivel_dois_tamanhos", "bm_pl_total", "gpa_20201231_asai3_mar21", "sem_capitalizacao_v17_corrigida", "sem_cfo_ponte", "sem_cfo_ponte_na", "sem_sucessao_v17", "sem_ttm_rotas_divergentes"]
SCENARIOS_REMOVED = ["sem_datas_alem_do_painel", "sem_escala_suspeita", "sem_mills"]
SCENARIO_TOLERANCE = {"observations": 15, "companies": 2}
GROWTH_COLUMNS = ep.GROWTH_COLUMNS
# base column -> formation columns, for the columns that are not a regressor and do not keep the name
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


def column_map(cfg, base_columns):
    """The generator of the control (data/audits/v17_20261030/trava/controle.py), with the sources of the market columns and of the new variables."""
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
    for name in NEW_FEATURES:  # the bounds of a new variable need a cause on every date, and no other variable may share it
        origin[name] = origin[name] + ["__variavel_nova__"]
    return origin


def keys_file(rows, name):
    path = CAUSES / name
    rows.unique().sort(rows.columns).write_csv(path)
    return path


def controlling_rows():
    p = pl.read_parquet(PANEL, columns=PK + ["equity_total", "equity_controlling"]).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    return keys_file(p.filter(pl.col("equity_total").ne_missing(pl.col("equity_controlling"))).select(PK), "pl_controladores.csv")


def growth_rule_rows(cfg):
    """Rows whose compared period changes with review_starts: the preparation's own function, with and without the key, on the formation panel."""
    panel = pl.read_parquet(FORMATION).to_pandas()
    documents = pl.read_parquet(DOCUMENTS).select("document_key", "company_id", "document_type", "reference_date", "economic_starts", "economic_ends").to_pandas()
    spec = cfg["revenue_growth_period"]
    gs = {**ep.GROWTH_DEFAULTS, **spec}
    lineage = (pl.scan_parquet(O / "metadados_v17.parquet").filter(pl.col("variable").is_in([gs["current"], gs["growth"]])).collect().to_pandas())
    new, _ = ep.revenue_growth_period(panel, documents, lineage, spec)
    old, _ = ep.revenue_growth_period(panel, documents, lineage, {k: v for k, v in spec.items() if k != "review_starts"})
    changed = new[KEY][(new.revenue_growth_period_irregular != old.revenue_growth_period_irregular).to_numpy()].copy()
    changed["formation_date"] = pd.to_datetime(changed.formation_date).dt.strftime("%Y-%m-%d")
    return keys_file(pl.from_pandas(changed, schema_overrides={c: pl.String for c in KEY}), "crescimento_periodo.csv")


def new_variable_rows():
    f = pl.read_parquet(FORMATION, columns=KEY).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
    return keys_file(f.group_by("formation_date").agg(pl.col("company_id").first()).select(KEY), "variavel_nova.csv")


def exceptions(name):
    if not EXCEPTIONS.exists():
        return []
    rows = pl.read_csv(EXCEPTIONS, infer_schema_length=0).filter(pl.col("causa") == name)
    return [{"key": {"company_id": r["company_id"], "formation_date": r["formation_date"]}, "column": r["coluna"], "reason": r["motivo"]} for r in rows.iter_rows(named=True)]


def cause(name, limit, source):
    return {"name": name, "source": source, "max_relative_change": LIMITS[limit], "exceptions": exceptions(name)}


def causes(cfg):
    cells = str(FORMATION_DIR / "trava/painel_formacao/trava_mestra_celulas.csv")
    returns = str(FORMATION_DIR / "trava/retornos_formacao/trava_mestra_celulas.csv")
    corrections = str(O / "correcoes_valor_v17.csv")
    formation = lambda names: {"kind": "long", "path": cells, "key": KEY, "column_field": "coluna", "where": {"causa": names, "situacao": "com_causa"}}
    out = [cause("pit_v17", "pit_v17", {"kind": "long", "path": str(PIT_CELLS), "key": PK, "column_field": "variable"}),
           cause("valor_documentado", "valor", {"kind": "long", "path": corrections, "key": PK, "column_field": "variable", "where": {"action": "documented_value"}}),
           cause("valor_na", "valor", {"kind": "long", "path": corrections, "key": PK, "column_field": "variable", "where": {"action": "na"}}),
           cause("formacao_capitalizacao", "capitalizacao", formation("capitalizacao")),
           cause("formacao_sucessao", "sucessao", formation("sucessao")),
           cause("formacao_retorno", "retorno", formation(["retorno_janela", "retorno_sinais", "retorno_proveniencia"])),
           cause("formacao_regra", "formacao", formation("regra")),
           cause("formacao_contabil", "formacao", formation("contabil")),
           cause("formacao_demonstracao", "valor", formation("demonstracao_diferente")),
           cause("formacao_retornos", "retorno", {"kind": "long", "path": returns, "key": KEY, "column_field": "coluna", "where": {"situacao": "com_causa"}}),
           cause("pl_controladores", "pl_controladores", {"kind": "keys", "path": str(controlling_rows()), "key": PK, "columns": ["equity_controlling"]}),
           cause("linhagem_v17", "linhagem", {"kind": "diff", "a": str(D162 / "metadados_v16_2.parquet"), "b": str(O / "metadados_v17.parquet"), "key": PK, "column_field": "variable"}),
           cause("escopo_b3", "escopo_b3", {"kind": "diff", "a": str(D162 / "equivalencia_escopo_b3.csv"), "b": str(O / "equivalencia_escopo_b3.csv"), "key": PK, "column_field": "variable"}),
           cause("marcas_v17", "marcas", {"kind": "diff", "a": str(D162 / "marcas_v16_2.csv"), "b": str(O / "marcas_v17.csv"), "key": KEY}),
           cause("alertas_v17", "alertas", {"kind": "diff", "a": str(ROOT / "data/audits/didatico_v16_20261028/alertas_comparabilidade_v16.csv"), "b": str(O / "alertas_comparabilidade_v17.csv"), "key": KEY}),
           cause("crescimento_periodo", "crescimento", {"kind": "keys", "path": str(growth_rule_rows(cfg)), "key": KEY, "columns": ["revenue_ytd_yoy_same_doc"] + GROWTH_COLUMNS}),
           cause("variavel_nova", "variavel_nova", {"kind": "keys", "path": str(new_variable_rows()), "key": KEY, "columns": ["__variavel_nova__"]})]
    return out


def config(cfg, base_columns):
    bm_dates = pl.read_parquet(BASE / "limites_winsorizacao.parquet").filter(pl.col("variable") == "bm")["signal_date"].cast(pl.String).str.slice(0, 10).to_list()
    bounds = [{"variable": "bm", "signal_date": d, "reason": "numerador trocado por equity_controlling em todas as linhas com não controladores"} for d in bm_dates]
    if (O / "excecoes_limites_v17.csv").exists():
        bounds += [{"variable": r["variable"], "signal_date": r["signal_date"], "reason": LIMIT_REASONS[r["variable"]]} for r in pl.read_csv(O / "excecoes_limites_v17.csv", infer_schema_length=0).iter_rows(named=True)]
    cells = str(FORMATION_DIR / "trava/painel_formacao/trava_mestra_celulas.csv")
    rows = {"path": cells, "where": {"situacao": "com_causa"}}
    predecessors = cfg["maturity_predecessors"]
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date", "where": "formation_eligible",
                                                                                "predecessors": predecessors}}}
    return {"labels": LABELS, "a": str(BASE_V162), "b": str(BASE), "output": str(OUT), "table": {"file": "base_principal.parquet", "key": KEY},
            "declared_columns": {"added": NEW_COLUMNS, "removed": REMOVED_COLUMNS, "type_changes": {}}, "column_map": column_map(cfg, base_columns), "causes": causes(cfg),
            "row_causes": [{"name": "formacao_nova", "direction": "nova", "source": rows}, {"name": "formacao_retirada", "direction": "retirada", "source": rows}],
            "winsorization": {"suffixes": {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}, "date_column": "signal_date",
                              "source_date_column": "formation_date", "max_relative_change": 0.10, "exceptions": bounds},
            "history": history, "dictionary": {"file": "dicionario.parquet", "altered": DICTIONARY_ALTERED, "added": NEW_COLUMNS, "removed": REMOVED_COLUMNS},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": SCENARIO_TOLERANCE, "added": SCENARIOS_ADDED, "removed": SCENARIOS_REMOVED, "exceptions": SCENARIO_REASONS}}


def main():
    CAUSES.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((BASE / "config_used.json").read_text("utf8"))
    a, b = pl.read_parquet(BASE_V162 / "base_principal.parquet", columns=KEY + ["complete_basico", "complete_ampliado", "complete_opcional", "complete_mercado"]), pl.read_parquet(BASE / "base_principal.parquet")
    path = OUT / "trava_v17.json"
    path.write_text(json.dumps(config(cfg, b.columns), ensure_ascii=False, indent=1), encoding="utf8")
    result = run(path)
    checks = {c["checagem"]: c for c in result["checagens"]}
    cells = pl.read_csv(OUT / "trava_mestra_celulas.csv", infer_schema_length=0)
    cells.select(KEY + ["coluna", "tipo", "mudanca", "valor_a", "valor_b", "causa", "situacao"]).write_csv(O / "celulas_alteradas_v17.csv")
    gretl = L.gretl()
    bad = cells.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"]))
    res = {"base_principal.parquet": {"linhas": {"v16_2": a.height, "v17": b.height}, "companhias": {"v16_2": a["company_id"].n_unique(), "v17": b["company_id"].n_unique()},
                                      "linhas_novas": {"com_causa": checks["linhas"]["novas"]}, "linhas_retiradas": checks["linhas"]["retiradas"],
                                      "fora_das_causas": dict(bad.group_by("coluna").len().iter_rows()) if bad.height else {},
                                      "conjuntos": {s: {"v16_2": int(a[s].sum()), "v17": int(b[s].sum())} for s in ("complete_basico", "complete_ampliado", "complete_opcional", "complete_mercado")}},
           "trava_mestra": {"execucao": result["execucao"], "tudo_ok": result["tudo_ok"], "causas_sem_celula": result["causas_sem_celula"],
                            "checagens": {k: v["situacao"] for k, v in checks.items()}, "fontes_das_causas": result["fontes_das_causas"]}, "gretl": gretl,
           "tudo_ok": result["tudo_ok"] and gretl["ok"], "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "trava_v17.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({"tudo_ok": res["tudo_ok"], "base": res["base_principal.parquet"], "checagens": res["trava_mestra"]["checagens"]}, ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a v17 difere da v16.2 além das causas (trava_v17.json e trava/trava_mestra*.csv)")


if __name__ == "__main__":
    main()
