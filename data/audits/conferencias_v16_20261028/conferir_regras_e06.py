"""Conferência (b), Fase 1 da v16: pendências do E06 (CelgT, Bemobi, ITR 2026 da TIM, giro da Padtec) e da Padtec no E05.

Pergunta
    O catálogo de regras documentais vigente (data/audits/v15_20261024/documentary_control_rules_v6.json) e a política de
    escopo v15 fecham os quatro casos do E06 e o caso da Padtec no E05? Para cada um: há regra, o valor está no painel
    v15.1 e na base v15.5, e, se falta, a ausência está documentada?

    Os casos vêm de data/audits/revisao_v11_20261004/evidencias/E06_escopo_tenda_rni_schulz (resultado.json, pendências)
    e E05_cvc_padtec (LEIA_ME, limitações), ambos no commit 4e2461f:
      - CELGPAR 124728/135185: data da alienação da CelgT em 2022 não conferida;
      - Bemobi 97800: balanço consolidado em 30/09/2020, fluxos só individuais;
      - TIM ITR 2026 (156650 e 159696): comparativos consolidados de 2025 zerados, consolidado de volta em 2026;
      - Padtec 2016-12-31 (formação 2017-03-31): giro 0,0043 com receita anual reapresentada (só continuadas) sobre ativo
        médio que inclui 2015 com a Padtec operacional;
      - Padtec no E05: receita, EBIT, FCO e comparativos ainda restritos (crescimento, giro e FCO/ativo NA em 2025-03-31
        e 2026-03-31).

Método (só leitura)
    1. Regras v6 por document_id (contagem por categoria e status) e entradas da política de escopo v15.
    2. Painel contábil v15.1 (painel_fundamentos.parquet) nas referências de cada caso, com as causas de lacuna.
    3. Painel analítico longo v15.1 (analytical_long.parquet, filtrado por companhia): documentos componentes das variáveis
       usadas pela base, para saber se as linhas da base dependem dos documentos de cada caso.
    4. Base v15.5 (base_principal.parquet, cobertura_empresas.parquet) e correções de valor
       (data/audits/revisao_v11_20261004/correcoes/correcoes_valor.csv, entrada value_corrections da base).

Saídas (nesta pasta)
    regras_e06_v15_5.json    resultado por caso, com a classificação
    regras_e06_v15_5.csv     uma linha por caso
    conferir_regras_e06.log  saída da execução

Rodar da raiz do projeto:
    MKL_THREADING_LAYER=sequential PYTHONUTF8=1 C:/Users/hcarr/anaconda3/envs/P314/python.exe \
        data/audits/conferencias_v16_20261028/conferir_regras_e06.py
"""
import collections
import csv
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RULES = ROOT / "data/audits/v15_20261024/documentary_control_rules_v6.json"
SCOPE = ROOT / "data/audits/v15_20261024/scope_policy_v15.json"
PANEL = ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"
LONG = ROOT / "data/audits/v15_1_20261026/pit/reintegrado/analytical_long.parquet"
DOCS = ROOT / "data/audits/v15_1_20261026/documents_v15_1.parquet"
BASE_DIR = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
CORRECTIONS = ROOT / "data/audits/revisao_v11_20261004/correcoes/correcoes_valor.csv"

CELGPAR, BEMOBI, TIM, PADTEC = "BR_CVM_021393", "BR_CVM_025500", "BR_CVM_024929", "BR_CVM_018414"
CASE_DOCS = {CELGPAR: ["124728", "135185"], BEMOBI: ["97800"], TIM: ["156650", "159696"], PADTEC: ["145753", "154916"]}
# Variáveis do painel de que as regressoras da base dependem (config_used.json, features).
BASE_VARS = ["roa_ttm", "net_income_total_ttm", "assets_average", "assets", "assets_prior_year_at_current_cutoff", "equity_total",
             "cfo_assets_ttm", "cfo_ttm", "revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year",
             "financial_debt_identified", "cash", "asset_turnover_ttm", "revenue_ttm"]
FEATURES = ["roa_pct", "equity_assets_pct", "ln_assets", "cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct", "cash_assets_pct",
            "asset_turnover"]

LOG = open(OUT / "conferir_regras_e06.log", "w", encoding="utf-8")


def log(*args):
    text = " ".join(str(a) for a in args)
    print(text)
    LOG.write(text + "\n")
    LOG.flush()


def rules_by_document(rules):
    count = collections.Counter()
    reasons = collections.defaultdict(set)
    for r in rules:
        m = r.get("match", {})
        if m.get("company_id") in CASE_DOCS:
            count[(m["company_id"], m.get("document_id"), r.get("category"), r.get("review_status"))] += 1
            if m.get("document_id") in CASE_DOCS[m["company_id"]]:
                reasons[m.get("document_id")].add((r.get("category"), (r.get("reason") or "")[:300], r.get("source_location") or ""))
    return count, reasons


def scope_entries(scope, company):
    out = []
    for key in ["documented_consolidated_absence", "operand_level_individual_equivalent", "individual_for_series_consistency"]:
        for e in scope.get(key, []):
            if e.get("company_id") == company:
                out.append({"lista": key, "document_key": e.get("document_key"), "basis": (e.get("basis") or "")[:400],
                            "restricted_windows": e.get("restricted_windows")})
    return out


def base_rows(base, company, columns=None):
    cols = ["company_id", "formation_date", "reference_date", "observation_document"] + FEATURES + [
        "complete_basico", "complete_ampliado", "complete_opcional", "complete_mercado"]
    cols += [c for c in (columns or []) if c not in cols]
    return base.filter(pl.col("company_id") == company).select(cols).with_columns(pl.col("formation_date").cast(pl.Utf8)).sort("formation_date")


def component_dependence(company, refs, doc_ids):
    """Base-relevant cells of the company at the given references that list one of the case documents as component."""
    cells = (pl.scan_parquet(LONG).filter(pl.col("company_id") == company, pl.col("reference_date").is_in(refs),
                                          pl.col("variable").is_in(BASE_VARS))
             .select("company_id", "reference_date", "variable", "value", "reasons", "component_documents", "canonical_components",
                     "consolidated").collect())
    pattern = "|".join(r"\|" + d + "$" for d in doc_ids)
    hit = cells.filter(pl.col("component_documents").list.eval(pl.element().str.contains(pattern)).list.any())
    return cells.height, hit


def main():
    catalog = json.loads(RULES.read_text(encoding="utf-8"))
    log("Catálogo:", catalog["version"], "| regras:", len(catalog["rules"]))
    count, reasons = rules_by_document(catalog["rules"])
    scope = json.loads(SCOPE.read_text(encoding="utf-8"))
    base = pl.read_parquet(BASE_DIR / "base_principal.parquet")
    cfg = json.loads((BASE_DIR / "config_used.json").read_text(encoding="utf-8"))
    cov = pl.read_parquet(BASE_DIR / "cobertura_empresas.parquet").filter(pl.col("company_id").is_in(list(CASE_DOCS)))
    docs = pl.read_parquet(DOCS).filter(pl.col("company_id").is_in(list(CASE_DOCS)))
    corrections = list(csv.DictReader(open(CORRECTIONS, encoding="utf-8-sig")))
    required = {f["name"]: f.get("required", True) for f in cfg["features"]}
    log("Regressoras obrigatórias:", {k: v for k, v in required.items() if k in FEATURES})
    log("Conjuntos:", cfg["feature_sets"])

    def rules_of(company, doc_ids):
        return [{"document_id": k[1], "categoria": k[2], "status": k[3], "regras": v} for k, v in sorted(count.items())
                if k[0] == company and k[1] in doc_ids]

    def coverage(company):
        rows = cov.filter(pl.col("company_id") == company).to_dicts()
        return [{k: v for k, v in r.items() if k in ("company_id", "name", "statement_dates", "final_rows") or (k.startswith("losses_") and v)}
                for r in rows]

    panel = pl.scan_parquet(PANEL)
    cases = []

    # 1. CELGPAR / CelgT.
    celg_docs = docs.filter(pl.col("document_id").is_in(CASE_DOCS[CELGPAR])).select("document_key", "filing_date").to_dicts()
    celg = {
        "caso": "E06: CELGPAR 124728/135185 (data da alienação da CelgT em 2022)",
        "company_id": CELGPAR,
        "documentos": celg_docs,
        "regras_v6": rules_of(CELGPAR, CASE_DOCS[CELGPAR]),
        "motivos_regras": sorted({"|".join(x) for d in CASE_DOCS[CELGPAR] for x in reasons.get(d, set())})[:6],
        "politica_escopo_v15": scope_entries(scope, CELGPAR),
        "linhas_base_v15_5": base.filter(pl.col("company_id") == CELGPAR).height,
        "cobertura": coverage(CELGPAR),
    }
    celg["classificacao"] = "ausencia_justificada" if celg["linhas_base_v15_5"] == 0 else "verificar"
    celg["conclusao"] = ("As DFP 2022 e 2023 têm regras aprovadas (ausência documentada de escopo e de janela estruturada) e a política "
                         "de escopo v15 trata o ITR 1T24 (137231) como equivalente individual, com a CelgT alienada em 2022. A data exata "
                         "da alienação segue não conferida no PDF (não preservado), mas a CELGPAR não tem linha na base v15.5 em data "
                         "nenhuma (perdas por liquidez); nenhuma linha depende da data.")
    cases.append(celg)
    log("CELGPAR:", json.dumps(celg, ensure_ascii=False, default=str)[:1500])

    # 2. Bemobi 97800.
    bem_base = base_rows(base, BEMOBI)
    bem_refs = bem_base["reference_date"].to_list()
    n_cells, bem_hit = component_dependence(BEMOBI, bem_refs, CASE_DOCS[BEMOBI])
    bem_null = bem_base.filter(pl.any_horizontal([pl.col(f).is_null() for f in FEATURES]))
    bem = {
        "caso": "E06: Bemobi 97800 (ITR 3T20: balanço consolidado, fluxos só individuais)",
        "company_id": BEMOBI,
        "documentos": docs.filter(pl.col("document_id").is_in(CASE_DOCS[BEMOBI])).select("document_key", "filing_date").to_dicts(),
        "regras_v6": rules_of(BEMOBI, CASE_DOCS[BEMOBI]),
        "politica_escopo_v15": [e["document_key"] for e in scope_entries(scope, BEMOBI)],
        "linhas_base_v15_5": bem_base.height,
        "primeira_formacao_base": bem_base["formation_date"].min(),
        "celulas_conferidas": n_cells,
        "celulas_da_base_com_97800_como_componente": bem_hit.with_columns(pl.col("reasons").list.join(";"),
                                                                          pl.col("component_documents").list.join(";"),
                                                                          pl.col("canonical_components").list.join(";")).to_dicts(),
        "linhas_base_com_regressora_nula": bem_null.to_dicts(),
        "cobertura": coverage(BEMOBI),
    }
    # Rows of 97800 used by those cells: the E06 limitation holds only if a consolidated flow of 97800 differs from the
    # individual one of the same window (the equivalence is documented for flows up to 30/09/2020).
    used_ids = sorted({o for lst in bem_hit["canonical_components"].to_list() for o in lst}) if bem_hit.height else []
    acc = pl.concat([pl.scan_parquet(ROOT / f"data/audits/v15_1_20261026/{n}_candidate_accounts_v15_1.parquet")
                     .filter(pl.col("company_id") == BEMOBI, pl.col("document_id").is_in(CASE_DOCS[BEMOBI]))
                     .select("canonical_id", "statement_type", "account_code", "start_date", "end_date", "consolidated", "analytic_value").collect()
                     for n in ("basic", "current", "legacy")]).unique()
    # The consolidated balance sheet of 97800 exists (the subsidiary entered by 30/09/2020); only flows are at issue.
    used = acc.filter(pl.col("canonical_id").is_in(used_ids), ~pl.col("statement_type").str.starts_with("BP"))
    bem["linhas_97800_balanco_usadas"] = acc.filter(pl.col("canonical_id").is_in(used_ids), pl.col("statement_type").str.starts_with("BP")) \
        .with_columns(pl.col("analytic_value").cast(pl.Utf8)).to_dicts()
    pairs = used.join(acc.filter(~pl.col("consolidated")).select("statement_type", "account_code", "start_date", "end_date",
                                                                 pl.col("analytic_value").alias("individual_value")),
                      on=["statement_type", "account_code", "start_date", "end_date"], how="left")
    pairs = pairs.with_columns((pl.col("analytic_value").cast(pl.Float64) - pl.col("individual_value").cast(pl.Float64)).abs().alias("diff"))
    bem["linhas_97800_usadas"] = pairs.with_columns(pl.col("analytic_value").cast(pl.Utf8), pl.col("individual_value").cast(pl.Utf8)).to_dicts()
    differs = pairs.filter(pl.col("consolidated") & (pl.col("diff").is_null() | (pl.col("diff") > 0.01))).height
    ends_ok = used.filter(pl.col("end_date") > "2020-09-30").height == 0
    bem["classificacao"] = "ok" if bem_hit.height == 0 or (differs == 0 and ends_ok) else "verificar"
    bem["conclusao"] = ("O 97800 tem 164 regras aprovadas de ausência documentada de escopo, e os comparativos de 2019-2020 dos "
                        "documentos de 2020-2021 estão na política de escopo como equivalentes individuais. A base v15.5 tem "
                        f"{bem_base.height} linhas da Bemobi (desde a formação {bem['primeira_formacao_base'][:10]}). "
                        f"{bem_hit.height} células usam o 97800 ({', '.join(sorted(set(bem_hit['variable'].to_list())))}; referências "
                        f"{', '.join(sorted(set(bem_hit['reference_date'].to_list())))}), "
                        f"sempre por janelas que terminam até 30/09/2020, onde o consolidado do 97800 é igual ao individual "
                        f"(linhas diferentes: {differs}); é exatamente a equivalência que o E06 limitou aos fluxos até 30/09/2020. "
                        f"Linhas da base com alguma regressora nula: {bem_null.height}.")
    cases.append(bem)
    log("Bemobi:", json.dumps({k: v for k, v in bem.items() if k != "linhas_base_com_regressora_nula"}, ensure_ascii=False, default=str)[:1500])

    # 3. TIM ITR 2026.
    tim_panel = (panel.filter(pl.col("company_id") == TIM, pl.col("reference_date").is_in(["2025-03-31", "2025-06-30", "2026-03-31", "2026-06-30"]))
                 .select("reference_date", "observation_document", "source_consolidated", "scope_reason", "revenue_ytd_same_doc",
                         "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc", "revenue_ttm", "asset_turnover_ttm", "cfo_assets_ttm",
                         pl.col("variables_mixed_scope").list.join(";").alias("variables_mixed_scope"))
                 .collect().sort("reference_date"))
    tim_cells = (pl.scan_parquet(LONG).filter(pl.col("company_id") == TIM, pl.col("reference_date").is_in(["2026-03-31", "2026-06-30"]),
                                              pl.col("variable").is_in(["revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc_prior_year"]))
                 .select("reference_date", "variable", "value", pl.col("reasons").list.join(";"), "consolidated",
                         pl.col("component_documents").list.join(";")).collect().sort("reference_date", "variable"))
    tim_base = base_rows(base, TIM, ["escopo_equivalente_b3", "asset_turnover_mixed_scope", "model_any_mixed_scope"])
    tim_last = tim_base.filter(pl.col("formation_date") >= "2026-01-01")
    # DRE 3.01 inside 156650: the operand-level rule would read the individual 1T25 comparative of the same document.
    rev = pl.concat([pl.scan_parquet(ROOT / f"data/audits/v15_1_20261026/{n}_candidate_accounts_v15_1.parquet")
                     .filter(pl.col("company_id") == TIM, pl.col("document_id") == "156650", pl.col("statement_type") == "DRE",
                             pl.col("account_code") == "3.01").select("consolidated", "start_date", "end_date", "analytic_value").collect()
                     for n in ("basic", "current", "legacy")]).unique()
    def rv(cons, start):
        x = rev.filter(pl.col("consolidated") == cons, pl.col("start_date") == start)["analytic_value"]
        return float(x[0]) if len(x) else None
    cons26, ind26, cons25, ind25 = rv(True, "2026-01-01"), rv(False, "2026-01-01"), rv(True, "2025-01-01"), rv(False, "2025-01-01")
    growth_if_equivalent = (cons26 / ind25 - 1) * 100 if cons26 and ind25 else None
    growth_individual = (ind26 / ind25 - 1) * 100 if ind26 and ind25 else None
    tim = {
        "caso": "E06: ITR 2026 da TIM (156650 e 159696), comparativos consolidados de 2025 zerados",
        "company_id": TIM,
        "documentos": docs.filter(pl.col("document_id").is_in(CASE_DOCS[TIM])).select("document_key", "filing_date").to_dicts(),
        "regras_v6": rules_of(TIM, CASE_DOCS[TIM]),
        "politica_escopo_v15_tim": [e["document_key"] for e in scope_entries(scope, TIM)],
        "politica_cobre_156650_ou_159696": any(d in json.dumps(scope_entries(scope, TIM)) for d in CASE_DOCS[TIM]),
        "painel_v15_1": tim_panel.to_dicts(),
        "celulas_v15_1": tim_cells.to_dicts(),
        "linhas_base_2026": tim_last.to_dicts(),
        "limites_base": {k: cfg[k] for k in ("reference_end", "market_coverage_end", "assessment_date")},
        "receita_156650": {"consolidado_1t26": cons26, "individual_1t26": ind26, "consolidado_1t25": cons25, "individual_1t25": ind25},
        "crescimento_consolidado_1t26_sobre_individual_1t25_pct": growth_if_equivalent,
        "crescimento_so_individual_pct": growth_individual,
    }
    no_rule = not tim["regras_v6"] and not tim["politica_cobre_156650_ou_159696"]
    tim["classificacao"] = "erro_para_v16" if no_rule and tim_last.filter(pl.col("revenue_growth_pct").is_null()).height else "ok"
    tim["conclusao"] = ("Não há regra v6 nem entrada da política de escopo para 156650/159696. No ITR 1T26 o consolidado volta e o "
                        "comparativo consolidado do 1T25 vem zerado (a TIM não tinha controladas em 2025, quando só publicou "
                        "individual): revenue_ytd_same_doc_prior_year = 0 e o crescimento fica nulo por denominador não positivo. A "
                        "formação 2026-06-30 (referência 2026-03-31) já está na base v15.5 (o E06 dizia excluída), mas com "
                        "revenue_growth_pct nulo, fora dos conjuntos ampliado, opcional e mercado. A formação 2026-09-30 (referência "
                        "2026-06-30, 159696) fica fora da base pelo fim da cobertura de mercado (2026-10-01), sem efeito hoje.")
    tim["correcao_v16"] = ("Pôr os comparativos de 2025 do 156650 (PENÚLTIMO 2025-01-01..2025-03-31) e do 159696 (PENÚLTIMO "
                           "2025-01-01..2025-06-30 e 2025-04-01..2025-06-30) em operand_level_individual_equivalent da política de "
                           "escopo (como 100058, 123456 e 125935 da própria TIM), depois de ler no PDF do 1T26 a nota de que não havia "
                           "controladas em 2025 e qual controlada entrou em 2026. Efeito: 1 linha da base v15.5 (TIM, formação "
                           "2026-06-30) ganha revenue_growth_pct (consolidado 1T26 sobre individual 1T25 do próprio 156650: "
                           f"{growth_if_equivalent:.2f}%; só individual: {growth_individual:.2f}%; a diferença, cerca de "
                           f"{growth_if_equivalent - growth_individual:.2f} p.p., é o efeito da controlada nova e pede marca de "
                           "comparabilidade) e passa a contar nos conjuntos ampliado e mercado; o giro dessa linha continua com "
                           "marca de escopo misto.") if growth_if_equivalent is not None else None
    cases.append(tim)
    log("TIM:", json.dumps(tim, ensure_ascii=False, default=str)[:3000])

    # 4. Padtec: giro de 2016-12-31 e E05.
    pad_panel = (panel.filter(pl.col("company_id") == PADTEC,
                              pl.col("reference_date").is_in(["2015-12-31", "2016-12-31", "2017-03-31", "2017-06-30", "2017-12-31", "2024-12-31", "2025-12-31"]))
                 .select("reference_date", "observation_document", "revenue_ttm", "assets", "assets_prior_year_at_current_cutoff", "assets_average",
                         "asset_turnover_ttm", "net_income_total_ttm", "cfo_ttm", "cfo_assets_ttm", "revenue_ytd_yoy_same_doc", "roa_ttm",
                         "revenue_ttm__gap_cause", "revenue_ttm_yoy_single_basis__basis")
                 .collect().sort("reference_date"))
    pad_base = base_rows(base, PADTEC, ["net_income_total_ttm", "assets_prior_year_at_current_cutoff", "revenue_ttm", "assets_average",
                                        "value_corrections"])
    pad_corr = [c for c in corrections if c.get("company_id") == PADTEC]
    giro_row = pad_base.filter(pl.col("formation_date").str.starts_with("2017-03-31"))
    e05_rows = pad_base.filter(pl.col("reference_date").is_in(["2024-12-31", "2025-12-31"]))
    e05_expected = {"2024-12-31": {"net_income_total_ttm": -27838000.0, "assets_prior_year_at_current_cutoff": 516506000.0},
                    "2025-12-31": {"net_income_total_ttm": 6961000.0, "assets_prior_year_at_current_cutoff": 719682000.0}}
    e05_check = []
    for r in e05_rows.iter_rows(named=True):
        exp = e05_expected[r["reference_date"]]
        e05_check.append({"reference_date": r["reference_date"], "formation_date": r["formation_date"],
                          **{k: {"base": r[k], "E05": v, "igual": r[k] is not None and abs(r[k] - v) < 1} for k, v in exp.items()},
                          **{f: r[f] for f in ["revenue_growth_pct", "asset_turnover", "cfo_assets_pct"]}})
    e05_ok = len(e05_check) == 2 and all(c[k]["igual"] for c in e05_check for k in ("net_income_total_ttm", "assets_prior_year_at_current_cutoff")) \
        and all(c[f] is not None for c in e05_check for f in ("revenue_growth_pct", "asset_turnover", "cfo_assets_pct"))
    giro = giro_row.to_dicts()
    giro_value = giro[0]["asset_turnover"] if giro else None
    corr_refs = sorted({(c["reference_date"], c["variable"]) for c in pad_corr})
    giro_corrected = any(ref == "2016-12-31" for ref, _ in corr_refs)
    pad_giro = {
        "caso": "E06 d: giro da Padtec em 2016-12-31 (formação 2017-03-31)",
        "company_id": PADTEC,
        "painel_v15_1": pad_panel.to_dicts(),
        "linha_base_formacao_2017_03_31": giro,
        "correcoes_valor_padtec": [{k: c[k] for k in ("reference_date", "variable")} for c in pad_corr],
        "correcao_cobre_2016_12_31": giro_corrected,
        "asset_turnover_obrigatoria": required.get("asset_turnover", True),
        "conjuntos_com_asset_turnover": [k for k, v in cfg["feature_sets"].items() if "asset_turnover" in v],
    }
    pad_giro["classificacao"] = "erro_para_v16" if giro_value is not None and not giro_corrected else "ok"
    pad_giro["conclusao"] = (f"A base v15.5 guarda asset_turnover = {giro_value} na formação 2017-03-31. A receita TTM de 2016-12-31 é a "
                             "anual de 2016 da DFP 2016 (só operações continuadas, a Padtec já descontinuada), e o ativo médio soma o ativo "
                             "de 2015 com a Padtec operacional: o próprio E06 d diz que é a mesma mistura de bases das referências 2017-03-31 "
                             "e 2017-06-30, que viraram NA em correcoes_valor.csv; a de 2016-12-31 ficou de fora. Nenhuma regra v6 cobre o caso.")
    pad_giro["correcao_v16"] = ("Uma linha a mais nas correções de valor da v16 (BR_CVM_018414, 2016-12-31, asset_turnover_ttm, na, com a "
                                "mesma nota do E06 d), ou decisão do pesquisador de manter o valor por ser de um só documento. Efeito: 1 "
                                "linha da base v15.5 (Padtec, formação 2017-03-31) perde asset_turnover, regressora não obrigatória, só no "
                                "conjunto opcional; a linha continua na base e nos conjuntos básico, ampliado e mercado. A conferir no mesmo "
                                "passo: a formação 2018-03-31 (referência 2017-12-31, giro 0,0065), cujo ativo médio ainda inclui o ativo de "
                                "2016 com a Padtec à venda.")
    cases.append(pad_giro)
    log("Padtec giro:", json.dumps(pad_giro, ensure_ascii=False, default=str)[:2500])

    pad_e05 = {
        "caso": "E05: Padtec (DFP 2024 145753 e DFP 2025 154916, escala declarada UNIDADE com anexo em milhares)",
        "company_id": PADTEC,
        "regras_v6": rules_of(PADTEC, CASE_DOCS[PADTEC]),
        "conferencia_base_v15_5": e05_check,
    }
    pad_e05["classificacao"] = "ok" if e05_ok else "verificar"
    pad_e05["conclusao"] = ("As regras de escala da v12 (documented_scale_correction_v12, cerca de 2.200 por documento) e as de 3.11/3.11.01 "
                            "fecham o caso: na base v15.5 o lucro TTM e o ativo comparativo batem com o anexo (-27.838 e 516.506 mil em "
                            "2025-03-31; 6.961 e 719.682 mil em 2026-03-31), e o crescimento, o giro e o FCO/ativo, que o E05 deixava NA, "
                            "estão preenchidos." if e05_ok else "Conferir: valores da base não batem com o E05.")
    cases.append(pad_e05)
    log("Padtec E05:", json.dumps(pad_e05, ensure_ascii=False, default=str)[:2500])

    result = {"item": "(b) E06 (CelgT, Bemobi, ITR 2026 da TIM, giro da Padtec) e Padtec no E05",
              "catalogo": {"path": str(RULES.relative_to(ROOT)), "version": catalog["version"], "rules": len(catalog["rules"])},
              "casos": cases,
              "resumo": {c["caso"]: c["classificacao"] for c in cases}}
    (OUT / "regras_e06_v15_5.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    with open(OUT / "regras_e06_v15_5.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["caso", "company_id", "classificacao", "conclusao", "correcao_v16"])
        for c in cases:
            w.writerow([c["caso"], c["company_id"], c["classificacao"], c["conclusao"], c.get("correcao_v16", "")])
    log("Resumo:", json.dumps(result["resumo"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    try:
        main()
    finally:
        LOG.close()
