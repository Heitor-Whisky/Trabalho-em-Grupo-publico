"""Conferência dos "ROA tardios" (PENDENCIAS_PROXIMA_VERSAO.md §4, Fase 1 da v16, 28/10/2026).

Pendência: "ROA tardios, Profarma 09/2023, BrasilAgro 12/2022 e 03/2023 e Grupo Mateus 12/2025: a primeira versão do documento
só existia nos metadados da CVM; as versões originais do RAD devem recuperá-los."

As datas da pendência são datas de formação (= data do sinal). Na base v14.1 essas linhas saíam por
``feature_not_known_at_signal`` (roa_pct_known_at_signal falso). O script parte de todas as linhas das três companhias que
a v14.1 excluía por esse motivo (as quatro citadas e outras da mesma causa) e confere, na base v15.5:

- se a linha está na base (``base_principal``) e o estado em ``estado_empresa_data`` (primary_exclusion);
- roa_pct, roa_pct_known_at_signal, roa_pct_available_from e os conjuntos (complete_basico ... complete_mercado);
- a linhagem do roa_ttm no painel v15.1 (metadados_v15_1): documentos componentes, data de entrega e origem
  (pacote do RAD em C:/motor_execucoes/rad_versoes_20261024 ou zip dos dados abertos da CVM);
- outras regressoras não conhecidas no sinal na mesma linha (efeito sobre ampliado/mercado).

Classificação: "ok" (ROA conhecido no sinal e linha na base), "ausencia_justificada" (fora por causa documentada que não
é o ROA) ou "erro_para_v16". Saídas na pasta do script: roa_tardios_v15_5.csv, roa_tardios_v15_5.json e
conferir_roa_tardios.log. Só lê arquivos; não altera nada fora desta pasta.
"""
import json
import logging
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
BASE_V14_1 = ROOT / "data/exports/mestrado_didatico_v14_1_20261019"
LINEAGE = ROOT / "data/audits/didatico_v15_1_20261026/metadados_v15_1.parquet"
DOCUMENTS = ROOT / "data/audits/v15_1_20261026/documents_v15_1.parquet"
PANEL = ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"

# (company_id, data de formação citada na pendência)
CITED = {("BR_CVM_020346", "2023-09-30"): "Profarma 09/2023", ("BR_CVM_020036", "2022-12-31"): "BrasilAgro 12/2022",
         ("BR_CVM_020036", "2023-03-31"): "BrasilAgro 03/2023", ("BR_CVM_025186", "2025-12-31"): "Grupo Mateus 12/2025"}
COMPANIES = sorted({c for c, _ in CITED})
REGRESSORS = ["roa_pct", "equity_assets_pct", "ln_assets", "cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct",
              "cash_assets_pct", "asset_turnover", "ln_me", "bm", "mom_pct", "beta_capm"]
LINEAGE_OF = {"roa_pct": "roa_ttm", "cfo_assets_pct": "cfo_assets_ttm", "revenue_growth_pct": "revenue_ttm_yoy",
              "debt_assets_pct": "financial_debt_identified", "equity_assets_pct": "equity_total", "ln_assets": "assets"}

log = logging.getLogger("roa_tardios")


def setup_log():
    log.setLevel(logging.INFO)
    for h in (logging.FileHandler(HERE / "conferir_roa_tardios.log", mode="w", encoding="utf-8"), logging.StreamHandler(sys.stdout)):
        h.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        log.addHandler(h)


def as_date_str(col):
    return pl.col(col).cast(pl.Date).cast(pl.String).alias(col)


def main():
    setup_log()
    # 1. linhas da v14.1 fora por feature_not_known_at_signal com ROA tardio
    v14 = (pl.scan_parquet(BASE_V14_1 / "observacoes_auditadas.parquet")
           .filter(pl.col("company_id").is_in(COMPANIES))
           .select("company_id", "reference_date", as_date_str("signal_date"), "primary_exclusion", "roa_pct",
                   "roa_pct_known_at_signal", pl.col("roa_pct_available_from").cast(pl.Date).cast(pl.String), "observation_document")
           .collect())
    late = v14.filter((pl.col("primary_exclusion") == "feature_not_known_at_signal") & ~pl.col("roa_pct_known_at_signal").fill_null(True))
    cited_keys = pl.DataFrame([{"company_id": c, "signal_date": d} for c, d in CITED])
    cases = pl.concat([late.select("company_id", "signal_date"), cited_keys]).unique().sort("company_id", "signal_date")
    log.info("v14.1: %d linhas das três companhias fora por ROA não conhecido no sinal; casos conferidos: %d", late.height, cases.height)

    # 2. base v15.5 e estado por empresa-data
    cols = (["company_id", "name", "reference_date", "formation_date", "signal_date", "observation_document", "filing_version",
             "first_version_missing_alert", "roa_pct_available_from", "complete_basico", "complete_ampliado", "complete_opcional",
             "complete_mercado"] + REGRESSORS + [r + "_known_at_signal" for r in REGRESSORS])
    base = pl.read_parquet(BASE / "base_principal.parquet", columns=cols).with_columns(
        as_date_str("formation_date"), as_date_str("signal_date"), pl.col("roa_pct_available_from").cast(pl.Date).cast(pl.String))
    state = pl.read_parquet(BASE / "estado_empresa_data.parquet",
                            columns=["company_id", "formation_date", "primary_exclusion", "reference_date"]).with_columns(
        as_date_str("formation_date")).rename({"formation_date": "signal_date", "reference_date": "state_reference_date"})
    docs = pl.read_parquet(DOCUMENTS, columns=["document_key", "filing_date", "source_file"]).with_columns(
        pl.col("source_file").list.first().alias("source_file"))
    lineage = pl.scan_parquet(LINEAGE).filter(pl.col("company_id").is_in(COMPANIES)).collect()
    panel = (pl.scan_parquet(PANEL).filter(pl.col("company_id").is_in(COMPANIES))
             .select("company_id", "reference_date", "variables_known_later", "cfo_ttm__route_class").collect())

    def components(company, ref, variable, signal):
        row = lineage.filter((pl.col("company_id") == company) & (pl.col("reference_date") == ref) & (pl.col("variable") == variable))
        if row.height == 0:
            return None
        r = row.row(0, named=True)
        comp = []
        for key in r["component_documents"] or []:
            d = docs.filter(pl.col("document_key") == key)
            src = d["source_file"][0] if d.height else None
            comp.append({"document": key, "filing_date": d["filing_date"][0] if d.height else None,
                         "origem": ("pacote_RAD" if src and "rad_versoes" in src else "dados_abertos_CVM") if src else None,
                         "conhecido_no_sinal": bool(d.height and d["filing_date"][0] <= signal)})
        return {"variable": variable, "value": r["value"], "result_available_from": r["result_available_from"],
                "result_known_at_observation_cutoff": r["result_known_at_observation_cutoff"], "reasons": r["reasons"],
                "components": comp}

    rows, details = [], []
    for company, signal in cases.iter_rows():
        label = CITED.get((company, signal), "mesma causa na v14.1 (não citada)")
        b = base.filter((pl.col("company_id") == company) & (pl.col("signal_date") == signal))
        s = state.filter((pl.col("company_id") == company) & (pl.col("signal_date") == signal))
        old = v14.filter((pl.col("company_id") == company) & (pl.col("signal_date") == signal))
        rec = {"company_id": company, "caso": label, "signal_date": signal,
               "v14_1_primary_exclusion": old["primary_exclusion"][0] if old.height else None,
               "v14_1_roa_pct": old["roa_pct"][0] if old.height else None,
               "v14_1_roa_available_from": old["roa_pct_available_from"][0] if old.height else None,
               "v14_1_document": old["observation_document"][0] if old.height else None,
               "v15_5_primary_exclusion": s["primary_exclusion"][0] if s.height else None, "na_base_v15_5": b.height > 0}
        extra = {}
        if b.height:
            r = b.row(0, named=True)
            ref = r["reference_date"]
            unknown = [v for v in REGRESSORS if r[v] is not None and r[v + "_known_at_signal"] is False]
            rec |= {"name": r["name"], "reference_date": ref, "observation_document": r["observation_document"],
                    "roa_pct": r["roa_pct"], "roa_pct_known_at_signal": r["roa_pct_known_at_signal"],
                    "roa_pct_available_from": r["roa_pct_available_from"], "complete_basico": r["complete_basico"],
                    "complete_ampliado": r["complete_ampliado"], "complete_mercado": r["complete_mercado"],
                    "regressoras_nao_conhecidas_no_sinal": ";".join(unknown)}
            roa = components(company, ref, "roa_ttm", signal)
            rad = [c["document"] for c in (roa or {}).get("components", []) if c["origem"] == "pacote_RAD"]
            rec |= {"roa_componentes_do_RAD": ";".join(rad),
                    "roa_todos_componentes_conhecidos_no_sinal": all(c["conhecido_no_sinal"] for c in (roa or {}).get("components", []))}
            extra["roa_ttm"] = roa
            for v in unknown:
                extra[LINEAGE_OF.get(v, v)] = components(company, ref, LINEAGE_OF.get(v, v), signal)
            p = panel.filter((pl.col("company_id") == company) & (pl.col("reference_date") == ref))
            if p.height:
                extra["painel_variables_known_later"] = p["variables_known_later"][0].to_list()
                extra["painel_cfo_ttm_route_class"] = p["cfo_ttm__route_class"][0]
        ok = rec["na_base_v15_5"] and rec.get("roa_pct_known_at_signal") is True
        rec["classificacao"] = "ok" if ok else ("ausencia_justificada" if rec["v15_5_primary_exclusion"] not in (None, "included",
                                                 "feature_not_known_at_signal") else "erro_para_v16")
        rows.append(rec)
        details.append({**rec, "linhagem": extra})
        log.info("%s %s (%s): base=%s roa=%.4f conhecido=%s desde=%s RAD=%s -> %s; não conhecidas no sinal: %s",
                 company, signal, label, rec["na_base_v15_5"], rec.get("roa_pct") or float("nan"), rec.get("roa_pct_known_at_signal"),
                 rec.get("roa_pct_available_from"), rec.get("roa_componentes_do_RAD"), rec["classificacao"],
                 rec.get("regressoras_nao_conhecidas_no_sinal") or "-")

    # 3. achado lateral: BrasilAgro 03/2023 sem FCO no sinal (ampliado e mercado). O valor do cfo_ttm diferido (DFP 2022-06 v2,
    #    entregue em 15/05/2023) usa o anual consolidado de 205.178 mil, igual ao da v1 do RAD (120419, 01/09/2022); confere-se a conta 6.01.
    side = {}
    try:
        acc = (pl.scan_parquet(ROOT / "data/audits/v15_1_20261026/current_candidate_accounts_v15_1.parquet")
               .filter(pl.col("document_id").is_in(["120419", "126821", "123554"]) & pl.col("statement_type").str.starts_with("DFC")
                       & (pl.col("account_code") == "6.01") & pl.col("consolidated"))
               .select("document_id", "filing_version", "filing_date", "start_date", "end_date", pl.col("analytic_value").cast(pl.Float64))
               .collect().sort("document_id", "end_date"))
        side = {"conta_6_01_consolidada": acc.to_dicts()}
        fy_v1 = acc.filter((pl.col("document_id") == "120419") & (pl.col("end_date") == "2022-06-30"))["analytic_value"]
        fy_v2 = acc.filter((pl.col("document_id") == "126821") & (pl.col("end_date") == "2022-06-30"))["analytic_value"]
        side["anual_fy22_igual_v1_v2"] = bool(fy_v1.len() and fy_v2.len() and fy_v1[0] == fy_v2[0])
        log.info("BrasilAgro DFC 6.01 consolidado FY22 (jul/21-jun/22): v1 120419 = %s, v2 126821 = %s; igual = %s",
                 fy_v1.to_list(), fy_v2.to_list(), side["anual_fy22_igual_v1_v2"])
        ytd = acc.filter(pl.col("document_id") == "123554").sort("end_date")["analytic_value"].to_list()  # [6M dez/21 comparativo, 6M dez/22]
        if len(ytd) == 2 and fy_v1.len():
            side["cfo_ttm_dez22_com_v1"] = ytd[1] + fy_v1[0] - ytd[0]
            side["cfo_ttm_dez22_painel_v15_1"] = 118064000.0
        side["classificacao"] = "erro_para_v16" if side.get("anual_fy22_igual_v1_v2") else "ausencia_justificada"
        side["confianca"] = "media: a razão exata de o motor não aceitar a v1 no corte de 15/02/2023 não foi reproduzida"
        side["impacto"] = ("1 linha da base v15.5 (BrasilAgro, formação 31/03/2023, ref. 31/12/2022) voltaria ao ampliado, ao opcional "
                           "(se as demais estiverem conhecidas) e ao mercado; o valor não muda, só a data de conhecimento (15/05/2023 -> 15/02/2023)")
        log.info("cfo_ttm dez/22 com o anual da v1 e o comparativo do ITR 12/2022 = %s (painel: 118064000); achado lateral -> %s",
                 side.get("cfo_ttm_dez22_com_v1"), side["classificacao"])
    except Exception as exc:  # o arquivo de contas é grande; a conferência principal não depende dele
        side = {"erro": str(exc)}

    out = pl.DataFrame(rows, infer_schema_length=None)
    out.write_csv(HERE / "roa_tardios_v15_5.csv")
    summary = {"pendencia": "ROA tardios (PENDENCIAS §4)", "casos": details, "achado_lateral_brasilagro_cfo": side,
               "contagem": out.group_by("classificacao").len().to_dicts()}
    (HERE / "roa_tardios_v15_5.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    log.info("classificação: %s", summary["contagem"])


if __name__ == "__main__":
    main()
