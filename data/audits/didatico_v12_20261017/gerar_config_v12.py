"""Gera a configuração da base v12: examples/prepare_didactic_panel_v12.json, herdando da v11.4 ("extends").

Executar da raiz, antes de montar_marcas_v12.py (que lê as regressoras daqui): python data/audits/didatico_v12_20261017/gerar_config_v12.py
O "extends" junta dicionários e substitui listas: as listas da v11.4 (regressoras, cenários, dicionário, colunas exportadas) são lidas
da configuração resolvida da v11.4 e estendidas aqui. Muda em relação à v11.4:
- insumos v12: formação v12 com correções (painel e retornos), metadados v12, universo e cadastro v12, alertas de janela v12, documentos
  v12, alertas de comparabilidade v12 (mais a curadoria dos saltos, quando existir), fallback da formação v12, marcas v12 (row_flags),
  painel v12 (escala) e as janelas já testadas para provento repetido (v9 e v12; janelas_testadas_provento_*.parquet desta pasta);
- market_columns e as regressoras de mercado (opcionais, não tiram linhas da amostra principal): ln_me (log do valor de mercado da
  capitalização documental do FF3 no mês da formação), bm (patrimônio líquido da demonstração / valor de mercado), mom_pct (momento
  12-1) e beta_capm (CAPM, 24 a 60 meses até o mês anterior à formação); conjunto mercado = ampliado + as quatro;
- dependentes alternativas ret_capm_pct e ret_ff3_pct (retornos ajustados por CAPM e Fama-French 3 da formação), winsorizadas;
- company_flags new_v12 (cenário sem_novas_v12); scenario_flags das marcas v12 (uma por hipótese ou correção, retirada por presença),
  da Fictor e do direito no preço mínimo; sensitivity_scenarios regra_completa_cotahist (E14); extra_row_scenarios.fixed_rows com a Azul
  30/09/2025 a -92,623% (decisão registrada no E09: incluir só em cenário);
- os cenários de sensibilidade da v11.4 que trazem a própria lista de regressoras recebem as de mercado (o conjunto mercado as exige);
- dicionário: entradas das colunas novas;
- sector_groups: os setores de holding das companhias novas que o mapa não tinha, pela regra da v11.4 (o macrossetor do setor).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.config_files import load_config_file

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "examples/prepare_didactic_panel_v11_4.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v12.json"
F = ROOT / "data/audits/formacao_v12_20261017"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()
V9_ALERTS = ROOT / "data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet"
V9_RETURNS = ROOT / "data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet"
TESTED_V12 = F / "alertas/janelas_testadas_provento_v12.parquet"
KEY = ["company_id", "formation_date"]

MARKET = {"market_value": "market_value_date", "mom_12_1": "mom_end_date", "beta_capm": None}
FEATURES = [
    dict(source="market_value", name="ln_me", transform="log_positive", required=False, definition="Tamanho de mercado: logaritmo natural do valor de mercado da companhia no mês da formação",
         formula="ln(valor de mercado em reais)", unit="log de reais nominais",
         limitation="Capitalização documental do FF3 v2.23, variante contemporânea (ações em circulação do documento disponível na data); conferida contra a composição do capital da CVM desde 2020 (data/audits/formacao_v12_20261017/sinais)."),
    dict(source="equity_total", denominator="market_value", name="bm", transform="ratio", required=False, component_units={"equity_total": "BRL"},
         definition="Book-to-market: patrimônio líquido total da demonstração da linha sobre o valor de mercado no mês da formação",
         formula="patrimônio líquido total / valor de mercado", unit="razão",
         limitation="Patrimônio da linhagem contábil (conhecido na formação) e valor de mercado do FF3; patrimônio negativo preservado."),
    dict(source="mom_12_1", name="mom_pct", transform="percent", required=False, definition="Momento 12-1: retorno do papel do fim do mês m-12 ao fim do mês m-1 (m = mês da formação)",
         formula="100 × (P(m-1) / P(m-12) − 1)", unit="pontos percentuais",
         limitation="Preços ajustados do papel selecionado na formação, mesmo segmento de ajuste nas duas pontas e sem histórico de outro emissor."),
    dict(source="beta_capm", name="beta_capm", transform="identity", required=False, definition="Beta CAPM do papel contra o mercado do NEFIN",
         formula="MQO dos excessos mensais de retorno sobre Rm − Rf, de 24 a 60 meses até o mês anterior à formação", unit="coeficiente",
         limitation="Fatores diários do NEFIN compostos entre as datas das barras mensais; nulo com menos de 24 meses."),
]
ALTERNATIVE = [dict(name="ret_capm_pct", column="ret_capm"), dict(name="ret_ff3_pct", column="ret_ff3")]
V12_MARKS = [("v12_escopo_operando", "Escopo por operando: algum operando das regressoras usa o individual equivalente do mesmo documento (hipótese rotulada)"),
             ("v12_mills", "Mills 2T11: individual pela consistência da série (decisão do pesquisador de 17/10/2026)"),
             ("v12_controladores", "Lucro dos controladores igual ao total com a ausência de não controladores provada no documento (hipótese rotulada)"),
             ("v12_tolerancia", "Rotas aceitas com diferença relativa imaterial de até 0,5% do valor (tolerância da v12)"),
             ("v12_rota_fiscal", "Rota TTM do exercício que termina em março (DFP de março mais o acumulado do ano)"),
             ("v12_escala", "Correção de escala documental da v12 (regras V12-SCALE do catálogo v4)"),
             ("v12_cemig", "Regras documentais da Cemig de 2020 (E07)"),
             ("v12_camil", "Data de referência da Camil corrigida (E07)"),
             ("v12_datacao_e2", "Documentos redatados pelo recebimento correto (E07, E2)")]
OTHER_FLAGS = [("sem_ir_diferido_revertido", "ir_diferido_revertido", "Sem as linhas da Fictor com lucro inflado por IR/CS diferido revertido na DFP seguinte"),
               ("sem_direito_no_preco_minimo", "direito_no_preco_minimo_ate_1pp",
                "Sem as janelas de subscrição em que o direito fecha no preço mínimo com banda de um tique até 1 pp (ressalva b do E10 e E17c)")]
GRETL = {"ln_me": "ln_me", "bm": "bm", "bm_winsor": "bm_w", "mom_pct": "mom_pct", "mom_pct_winsor": "mom_w", "beta_capm": "beta_capm",
         "beta_capm_winsor": "beta_w", "ret_capm_pct": "ret_capm_pct", "ret_capm_pct_winsor": "ret_capm_w", "ret_ff3_pct": "ret_ff3_pct",
         "ret_ff3_pct_winsor": "ret_ff3_w", "complete_mercado": "complete_market", "market_value": "market_value", "beta_months": "beta_months",
         "factor_status_3m": "factor_status", "new_v12": "new_v12", "ir_diferido_revertido": "deferred_tax_rev", "ponta_sem_negocio_cotahist": "endpoint_no_trade_b3",
         "direito_no_preco_minimo_ate_1pp": "right_floor_1pp", **{m: m for m, _ in V12_MARKS}}
EXPORT = ["market_value", "market_value_date", "mom_12_1", "mom_start_date", "mom_end_date", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml",
          "beta_months", "ret_capm_3m", "ret_ff3_3m", "factor_rf_3m", "factor_mkt_3m", "factor_smb_3m", "factor_hml_3m", "factor_status_3m"]
DICTIONARY = {
    "complete_mercado": ("Linha completa no conjunto mercado (ampliado + ln_me, bm, mom_pct e beta_capm)", "booleano",
                         "Todas as regressoras do conjunto finitas, conhecidas na formação e consistentes."),
    "ret_capm_pct": ("Retorno da janela ajustado pelo CAPM: retorno menos Rf e beta × (Rm − Rf) da janela", "pontos percentuais",
                     "Beta CAPM estimado antes da formação; fatores do NEFIN compostos entre a entrada e a saída. Nulo sem beta ou quando a saída passa de 03/07/2026 (fim do NEFIN)."),
    "ret_ff3_pct": ("Retorno da janela ajustado por Fama-French 3: retorno menos Rf e os betas × MKT, SMB e HML da janela", "pontos percentuais",
                    "Betas FF3 estimados antes da formação (24 a 60 meses); mesma cobertura do NEFIN que ret_capm_pct."),
    "market_value": ("Valor de mercado da companhia no mês da formação (capitalização documental do FF3)", "reais (R$)", "Soma das classes; ver ln_me."),
    "market_value_date": ("Último pregão do mês usado no valor de mercado", "data", "Anterior ou igual à formação."),
    "mom_12_1": ("Momento 12-1 em fração", "fração", "Ver mom_pct."),
    "mom_start_date": ("Data do preço inicial do momento (fim do mês m-12)", "data", ""),
    "mom_end_date": ("Data do preço final do momento (fim do mês m-1)", "data", "Anterior à formação."),
    "beta_ff3_mkt": ("Beta de mercado do modelo Fama-French 3", "coeficiente", ""),
    "beta_ff3_smb": ("Beta do fator tamanho (SMB) do modelo Fama-French 3", "coeficiente", ""),
    "beta_ff3_hml": ("Beta do fator valor (HML) do modelo Fama-French 3", "coeficiente", ""),
    "beta_months": ("Meses de retorno usados na estimação dos betas", "contagem", "Mínimo de 24 para haver beta."),
    "ret_capm_3m": ("Retorno ajustado pelo CAPM da janela de 3 meses, em fração (formação)", "fração", ""),
    "ret_ff3_3m": ("Retorno ajustado por Fama-French 3 da janela de 3 meses, em fração (formação)", "fração", ""),
    "factor_rf_3m": ("Taxa livre de risco do NEFIN composta na janela", "fração", ""),
    "factor_mkt_3m": ("Excesso de retorno do mercado (NEFIN) composto na janela", "fração", ""),
    "factor_smb_3m": ("Fator SMB do NEFIN composto na janela", "fração", ""),
    "factor_hml_3m": ("Fator HML do NEFIN composto na janela", "fração", ""),
    "factor_status_3m": ("Situação do retorno ajustado por fatores", "categoria", "ok, sem_retorno, sem_beta, nefin_sem_cobertura ou fator_sem_data."),
    "ir_diferido_revertido": ("Lucro da linha inclui IR/CS diferido revertido na DFP seguinte (Fictor, 2024)", "booleano", "Só marca e cenário; o valor publicado na formação fica."),
    "ponta_sem_negocio_cotahist": ("Ponta da janela sem negócio na COTAHIST (regra completa do E14)", "booleano", "Cenário regra_completa_cotahist."),
    "direito_no_preco_minimo_ate_1pp": ("Janela de subscrição com o direito no preço mínimo e banda de um tique até 1 pp", "booleano", "Cenário sem_direito_no_preco_minimo."),
    **{m: (text, "booleano", "Marca por presença da hipótese na trilha de alguma regressora; cenário sem_" + m[4:] + ".") for m, text in V12_MARKS},
}


def tested_windows():
    """Windows already tested for repeated payments: v9 (only its B3-series windows, somente_b3 and corrigido_para_b3: the v9 test ran only
    there) plus the v12 tests (same key: the v12 window wins). v11.4 counted every v9 alert window as tested, so 54 windows of other
    sources later corrected to the B3 series read sem_repeticao without a test (pendencias/provento_repetido_v12/LEIA_ME.md)."""
    v9_alerts = pl.read_parquet(V9_ALERTS).filter(pl.col("return_cross_check").is_in(["somente_b3", "corrigido_para_b3"])).select(KEY)
    v9_returns = pl.read_parquet(V9_RETURNS).filter(pl.col("horizon_months") == 3).select(KEY + ["provider_symbol", "entry", "exit", "horizon_months"])
    v9 = v9_returns.join(v9_alerts, on=KEY, how="semi")
    v12 = pl.read_parquet(TESTED_V12).select(KEY + ["provider_symbol", "entry", "exit"]).with_columns(pl.lit(3, v9_returns.schema["horizon_months"]).alias("horizon_months"))
    v12 = v12.cast({k: v9.schema[k] for k in v12.columns})
    windows = pl.concat([v9.join(v12.select(KEY), on=KEY, how="anti"), v12]).sort(KEY)
    windows.write_parquet(O / "janelas_testadas_provento_retornos.parquet")
    windows.select(KEY).write_parquet(O / "janelas_testadas_provento_alertas.parquet")
    return {"v9": v9.height, "v12": v12.height, "total": windows.height}


def main():
    base = load_config_file(BASE)
    counts = tested_windows()
    features = base["features"] + FEATURES
    names = [f["name"] for f in features]
    if len(set(names)) != len(names):
        raise SystemExit("regressora repetida")
    sets = dict(base["feature_sets"])
    sets["mercado"] = sets["ampliado"] + ["ln_me", "bm", "mom_pct", "beta_capm"]
    winsor = dict(base["winsorization"])
    winsor["columns"] = list(dict.fromkeys(winsor["columns"] + ["bm", "mom_pct", "beta_capm", "ret_capm_pct", "ret_ff3_pct"]))
    estimation = list(dict.fromkeys(base["estimation_columns"] + ["ln_me", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor", "ret_capm_pct_winsor",
                                                                 "ret_ff3_pct_winsor"]))
    entries = list(base["dictionary"])
    have = {e["variable"] for e in entries}
    clash = have & set(DICTIONARY)
    if clash:
        raise SystemExit("entrada repetida no dicionário: " + ", ".join(sorted(clash)))
    entries += [dict(variable=v, definition=d, formula="", unit=u, limitation=l, **({"gretl_name": GRETL[v]} if v in GRETL else {}))
                for v, (d, u, l) in DICTIONARY.items()]
    curated = O / "comparabilidade/curadoria_saltos/alertas_curadoria_v12.csv"
    alerts = O / "comparabilidade/alertas_comparabilidade_v12.csv"
    if curated.exists():  # comparability alerts plus the curated asset jumps (same schema)
        merged = pl.concat([pl.read_csv(alerts, infer_schema_length=0), pl.read_csv(curated, infer_schema_length=0)], how="vertical")
        flags = ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_conhecido_na_formacao"]
        texts = [c for c in merged.columns if c not in KEY + flags]
        # same key in both files: the flags join by "or" (as the comparability builder joins its themes) and the texts are kept side by side
        merged = merged.group_by(KEY, maintain_order=True).agg(
            *[(pl.col(c) == "true").any().cast(pl.String).str.to_lowercase().alias(c) for c in flags],
            *[pl.col(c).filter(pl.col(c).fill_null("") != "").unique(maintain_order=True).str.join(" | ").alias(c) for c in texts]).select(merged.columns)
        alerts = O / "comparabilidade/alertas_comparabilidade_v12_com_curadoria.csv"
        merged.write_csv(alerts)
    mapping = base["sector_groups"]["mapping"]
    holdings = {}
    for label in ["Emp. Adm. Part. - Brinquedos e Lazer", "Emp. Adm. Part. - Farmacêutico e Higiene", "Emp. Adm. Part. - Petroquímicos e Borracha"]:
        if label not in mapping:  # v11.4 rule: a holding of a sector goes to the sector's macro-sector (companhias novas da v12)
            holdings[label] = mapping[label.split(" - ", 1)[1]]
    fca = dict(base["quality_flags"]["fca_sector"])
    fca["mapping_extra"] = {**fca.get("mapping_extra", {}), **{k: v for k, v in holdings.items() if k not in fca.get("mapping_extra", {})}}
    cfg = {
        "extends": "prepare_didactic_panel_v11_4.json",
        "sector_groups": {"mapping": holdings},
        "quality_flags": {"fca_sector": fca},
        "method_version": "didactic-panel-12",
        "output": "../data/exports/mestrado_didatico_v12_20261017",
        "inputs": {
            "panel": rel(F / "resultado/painel_formacao.parquet"),
            "lineage": rel(O / "metadados_v12.parquet"),
            "returns": rel(F / "resultado/retornos_formacao.parquet"),
            "universe": "../data/research/round17/universo_v12.parquet",
            "registry": "../data/research/round17/companies_reference_v12.parquet",
            "previous_sample": "../data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet",
            "window_alerts": rel(F / "alertas/alertas_janela_v12.parquet"),
            "documents": "../data/audits/v12_20261016/documents_v12.parquet",
            "comparability_alerts": rel(alerts),
            "fallback_panel": rel(F / "resultado/demonstracoes_anteriores.parquet"),
            "row_flags": rel(O / "marcas_v12.csv"),
            "scale_panel": "../data/exports/v12_20261017/painel_fundamentos.parquet",
            "v9_window_alerts": rel(O / "janelas_testadas_provento_alertas.parquet"),
            "v9_returns": rel(O / "janelas_testadas_provento_retornos.parquet"),
        },
        "market_columns": MARKET,
        "features": features,
        "feature_sets": sets,
        "winsorization": winsor,
        "estimation_columns": estimation,
        "alternative_returns": base["alternative_returns"] + ALTERNATIVE,
        "export_columns": list(dict.fromkeys(base["export_columns"] + EXPORT)),
        "gretl_export": {"columns": {**base["gretl_export"]["columns"], **GRETL}},
        "company_flags": base["company_flags"] + [dict(name="new_v12", column="new_v12", gretl="new_v12", scenario="sem_novas_v12",
                                                       explanation="Companhia nova na v12 (universo sem o requisito de 5 anos e antecessoras do D1)")],
        "scenario_flags": base["scenario_flags"] + [["sem_" + m[4:], m, "Sem as linhas com a marca: " + text] for m, text in V12_MARKS] + [list(x) for x in OTHER_FLAGS],
        "sensitivity_scenarios": [[label, {**patch, "features": patch["features"] + FEATURES} if "features" in patch else patch]
                                  for label, patch in base["sensitivity_scenarios"]] + [["regra_completa_cotahist", {"require_endpoints_observed": False, "exclusion_flags": [
            {"column": "ponta_sem_negocio_cotahist", "code": "ponta_sem_negocio_cotahist", "return_dependent": True,
             "explanation": "Ponta da janela sem negócio na COTAHIST (regra completa do E14)"}]}]],
        "extra_row_scenarios": {**base["extra_row_scenarios"], "fixed_rows": [
            {"label": "incluir_azul_20250930", "note": "E09: janela suspensa incluída com o retorno só de preço (1,22 -> 0,09), decisão registrada",
             "rows": [{"company_id": "BR_CVM_024112", "formation_date": "2025-09-30", "return_pct": -92.623}]}]},
        "dictionary": entries,
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"saida": str(TARGET.relative_to(ROOT)), "regressoras": len(features), "janelas_testadas": counts,
                      "comparabilidade": str(alerts.relative_to(ROOT))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
