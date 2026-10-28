"""Conferência dos betas com menos de 24 meses (PENDENCIAS_PROXIMA_VERSAO.md §4, Fase 1 da v16, 28/10/2026).

Pendência: "Beta com menos de 24 meses por antecessoras não emendadas (AMBV3, IMCH3, JPSA, ALLL3): a v15 liga o beta pela
seleção anterior da companhia e pelas sucessões datadas; conferir quais continuam curtos."

Os quatro códigos são as antecessoras; as sucessoras são ABEV3 (Ambev S.A., BR_CVM_023264, antecessora Cia. de Bebidas das
Américas, BR_CVM_018112), MEAL3 (IMC Alimentação, BR_CVM_023574, antecessora IMC Holdings, BR_CVM_022438), IGTI3 (Iguatemi,
BR_CVM_008672, antes JPSA4) e RAIL3 (Rumo S.A., BR_CVM_017450, antes ALLL3). Entra também o terceiro par de
``maturity_predecessors`` da base (AES Tietê Energia BR_CVM_018970 <- AES Tietê BR_CVM_018350).

Para cada companhia, lista as formações v15.5 com instrumento selecionado e beta nulo ou beta_months < 24, com a causa:
- inicio_da_serie_de_precos: occurrence_start na primeira sessão das séries (04/01/2010; nenhuma fonte de preços começa antes);
- ipo_sem_antecessora: listagem nova sem antecessora documentada;
- antecessora_de_outra_companhia_nao_emendada: a antecessora é outra company_id (``maturity_predecessors``), e nem
  ``signal_previous_selection`` (só dentro da company_id) nem as sucessões de liquidez (sucessoes_liquidez_v12_1.csv, que não
  têm esses pares) ligam o beta;
- historico_curto_da_propria_companhia: o resto.
Para as antecessoras de outra companhia, estima quantos meses a série da antecessora (série B3 da formação) acrescentaria
(monthly_prices + monthly_returns de marketdata/services/market_signals.py, sem fatores, correções de eventos nem negócios da
B3: é uma estimativa por cima). Cruza cada formação com a base v15.5 (presença, complete_basico, complete_mercado,
primary_exclusion). Confere ainda o caso Rumo (RUMO3, BR_CVM_023450, a entrar na v16) e a contagem geral de betas curtos
por ano (efeito do início das séries em 2010).

Saídas na pasta do script: betas_curtos_v15_5.csv, betas_curtos_v15_5.json e conferir_betas_curtos.log. Só lê arquivos.
"""
import csv
import json
import logging
import sys
from datetime import date
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from marketdata.services.market_signals import monthly_prices, monthly_returns  # noqa: E402

FORMATION_DIR = ROOT / "data/audits/formacao_v15_5_20261028/resultado"
FORMATION = FORMATION_DIR / "painel_formacao.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
SUCCESSIONS = ROOT / "data/audits/formacao_v12_1_20261017/sucessoes_liquidez_v12_1.csv"
YAHOO = ROOT / "data/research/precos_yahoo_v12_20261017/precos.parquet"
B3_SERIES = ROOT / "data/research/serie_b3_v15_20261024/series_b3_formacao_v15.parquet"
PANEL = ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"
MIN_MONTHS, MAX_MONTHS = 24, 60
PRICE_START = date(2010, 1, 4)

GROUPS = {  # pendência -> companhias e antecessora de outra companhia (sucessora: (antecessora, símbolo, data da troca))
    "AMBV3": ["BR_CVM_018112", "BR_CVM_023264"],
    "IMCH3": ["BR_CVM_022438", "BR_CVM_023574"],
    "JPSA": ["BR_CVM_008672"],
    "ALLL3": ["BR_CVM_017450"],
    "AES Tietê (extra, maturity_predecessors)": ["BR_CVM_018350", "BR_CVM_018970"],
}
CROSS = {"BR_CVM_023264": ("BR_CVM_018112", "AMBV3.B3", date(2013, 11, 11)),
         "BR_CVM_023574": ("BR_CVM_022438", "IMCH3.B3", date(2015, 3, 31)),
         "BR_CVM_018970": ("BR_CVM_018350", "GETI3.B3", date(2016, 1, 4))}

log = logging.getLogger("betas_curtos")


def setup_log():
    log.setLevel(logging.INFO)
    for h in (logging.FileHandler(HERE / "conferir_betas_curtos.log", mode="w", encoding="utf-8"), logging.StreamHandler(sys.stdout)):
        h.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        log.addHandler(h)


def predecessor_months(symbol, formation_date, before):
    """Meses de retorno da antecessora na janela do beta (até m-1, no máximo 60) e antes da troca: estimativa sem fatores."""
    i = formation_date.year * 12 + formation_date.month - 1
    r = PRED_RETURNS.filter(pl.col("provider_symbol") == symbol)
    r = r.filter((pl.col("_i") <= i - 1) & (pl.col("_i") > i - 1 - MAX_MONTHS) & (pl.col("date") < before))
    return r.height


def main():
    setup_log()
    global PRED_RETURNS
    ids = sorted({c for v in GROUPS.values() for c in v})
    cols = ["company_id", "name", "formation_date", "reference_date", "ticker", "provider_symbol", "occurrence_start", "selection_status",
            "return_status_3m", "beta_capm", "beta_months", "beta_months_predecessor", "beta_months_previous_selection", "beta_months_excluded"]
    form_all = pl.scan_parquet(FORMATION).select(cols).collect()
    form = form_all.filter(pl.col("company_id").is_in(ids))
    base = pl.read_parquet(BASE / "base_principal.parquet", columns=["company_id", "formation_date", "complete_basico", "complete_mercado",
                                                                     "beta_capm_known_at_signal"]).with_columns(
        pl.col("formation_date").cast(pl.Date), pl.lit(True).alias("na_base"))
    state = pl.read_parquet(BASE / "estado_empresa_data.parquet", columns=["company_id", "formation_date", "primary_exclusion"]).with_columns(
        pl.col("formation_date").cast(pl.Date))
    succ = list(csv.DictReader(open(SUCCESSIONS, encoding="utf-8")))
    succ_ids = {s["company_id"] for s in succ}
    b3 = pl.read_parquet(B3_SERIES, columns=["provider_symbol", "date", "adjusted_close", "volume", "adjustment_segment"])
    PRED_RETURNS = monthly_returns(monthly_prices(b3, [v[1] for v in CROSS.values()]))

    short = (form.filter(pl.col("provider_symbol").is_not_null() & (pl.col("beta_capm").is_null() | (pl.col("beta_months") < MIN_MONTHS)))
             .join(base, on=["company_id", "formation_date"], how="left").join(state, on=["company_id", "formation_date"], how="left")
             .with_columns(pl.col("na_base").fill_null(False)).sort("company_id", "formation_date"))
    rows = []
    for r in short.iter_rows(named=True):
        start = date.fromisoformat(r["occurrence_start"]) if r["occurrence_start"] else None
        group = next(g for g, v in GROUPS.items() if r["company_id"] in v)
        pred_n, cause = None, "historico_curto_da_propria_companhia"
        if r["company_id"] in CROSS:
            _, symbol, change = CROSS[r["company_id"]]
            pred_n = predecessor_months(symbol, r["formation_date"], change)
            cause = "antecessora_de_outra_companhia_nao_emendada"
        elif start is not None and start <= PRICE_START:
            cause = "inicio_da_serie_de_precos"
        elif r["company_id"] == "BR_CVM_022438":
            cause = "ipo_sem_antecessora"
        total = (r["beta_months"] or 0) + (pred_n or 0)
        fixable = pred_n is not None and min(total, MAX_MONTHS) >= MIN_MONTHS
        klass = ("erro_para_v16" if fixable else "ausencia_justificada")
        rows.append({**{k: r[k] for k in ["company_id", "name", "formation_date", "reference_date", "ticker", "occurrence_start",
                                          "return_status_3m", "beta_months", "beta_months_predecessor", "beta_months_previous_selection"]},
                     "pendencia": group, "causa": cause, "meses_antecessora_estimados": pred_n,
                     "meses_com_antecessora_estimados": min(total, MAX_MONTHS) if pred_n is not None else None,
                     "antecessora_preencheria_24": fixable, "na_base_v15_5": r["na_base"], "complete_basico": r["complete_basico"],
                     "complete_mercado": r["complete_mercado"], "primary_exclusion": r["primary_exclusion"],
                     "sucessao_documentada_no_csv": r["company_id"] in succ_ids, "classificacao": klass})
    out = pl.DataFrame(rows, infer_schema_length=None)
    out.write_csv(HERE / "betas_curtos_v15_5.csv")
    for r in rows:
        log.info("%s %s %s meses=%s causa=%s antecessora=%s base=%s mercado=%s excl=%s -> %s", r["pendencia"], r["ticker"], r["formation_date"],
                 r["beta_months"], r["causa"], r["meses_antecessora_estimados"], r["na_base_v15_5"], r["complete_mercado"],
                 r["primary_exclusion"], r["classificacao"])

    # ligação pela seleção anterior (v15) dentro da mesma companhia: IGTI3 <- JPSA4 e RAIL3 <- ALLL3
    borrowed = (form.filter(pl.col("beta_months_previous_selection").fill_null(0) > 0)
                .group_by("company_id", "ticker").agg(pl.len().alias("formacoes"), pl.col("formation_date").min().alias("de"),
                                                      pl.col("formation_date").max().alias("ate"),
                                                      pl.col("beta_months_previous_selection").max().alias("max_meses_emprestados"),
                                                      pl.col("beta_months").min().alias("min_beta_months")).sort("company_id"))
    log.info("meses emprestados da seleção anterior (v15): %s", borrowed.rows())

    # Rumo: buraco de 2015-04 a 2017-02 na série do beta da RAIL3 (RUMO3 pertencia a outra companhia; a v16 traz BR_CVM_023450)
    rail = form.filter((pl.col("company_id") == "BR_CVM_017450") & (pl.col("ticker") == "RAIL3") & (pl.col("beta_months_previous_selection") > 0))
    yahoo_rail = pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol") == "RAIL3.SA").select(pl.col("date").min()).collect().item()
    rumo_panel = pl.scan_parquet(PANEL).filter(pl.col("company_id") == "BR_CVM_023450").select(pl.len()).collect().item()
    rumo_series = b3.filter(pl.col("provider_symbol").str.starts_with("RUMO")).height
    v10d = (pl.read_csv(FORMATION_DIR / "selecao_instrumentos.csv", columns=["company_id", "formation_date", "selection_reason", "v10d_ticker"],
                        infer_schema_length=0).filter((pl.col("company_id") == "BR_CVM_017450") & (pl.col("v10d_ticker") == "RUMO3"))
            .unique().sort("formation_date"))
    rumo = {"rail3_formacoes_com_meses_da_alll3": rail.height,
            "rail3_de": str(rail["formation_date"].min()) if rail.height else None, "rail3_ate": str(rail["formation_date"].max()) if rail.height else None,
            "meses_sem_retorno_na_janela": "2015-04 a 2017-02 (ALLL3 até 31/03/2015, RAIL3 desde 13/03/2017)",
            "yahoo_RAIL3_SA_primeira_barra": str(yahoo_rail), "painel_v15_1_linhas_BR_CVM_023450": rumo_panel,
            "serie_b3_RUMO3": rumo_series, "formacoes_017450_com_v10d_ticker_RUMO3": v10d.height,
            "motivos_dessas_formacoes": v10d["selection_reason"].unique().to_list()}
    log.info("Rumo: %s", rumo)

    # contagem geral: betas curtos em formações com instrumento, por ano e se a ocorrência começa no início das séries
    gen = (form_all.filter(pl.col("provider_symbol").is_not_null())
           .with_columns(pl.col("formation_date").dt.year().alias("ano"),
                         (pl.col("beta_capm").is_null() | (pl.col("beta_months") < MIN_MONTHS)).alias("curto"),
                         (pl.col("occurrence_start") <= str(PRICE_START)).alias("inicio_serie"))
           .group_by("ano").agg(pl.len().alias("com_instrumento"), pl.col("curto").sum().alias("beta_curto"),
                                (pl.col("curto") & pl.col("inicio_serie")).sum().alias("curto_por_inicio_da_serie")).sort("ano"))
    log.info("betas curtos por ano (toda a formação): %s", gen.rows())
    base_short = (pl.read_parquet(BASE / "base_principal.parquet", columns=["formation_date", "beta_capm", "complete_mercado"])
                  .with_columns(pl.col("formation_date").dt.year().alias("ano"))
                  .group_by("ano").agg(pl.len().alias("linhas_base"), pl.col("beta_capm").is_null().sum().alias("beta_nulo"),
                                       pl.col("complete_mercado").sum().alias("mercado")).sort("ano"))

    fix = out.filter(pl.col("classificacao") == "erro_para_v16")
    # das linhas corrigíveis, quantas teriam todas as outras regressoras do conjunto mercado conhecidas no sinal (só falta o beta)
    others = ["roa_pct", "equity_assets_pct", "ln_assets", "cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct", "ln_me", "bm", "mom_pct"]
    bm = pl.read_parquet(BASE / "base_principal.parquet", columns=["company_id", "formation_date"] + others
                         + [v + "_known_at_signal" for v in others]).with_columns(pl.col("formation_date").cast(pl.Date))
    cand = fix.select("company_id", "formation_date").join(bm, on=["company_id", "formation_date"], how="left").with_columns(
        pl.all_horizontal([pl.col(v).is_not_null() & pl.col(v + "_known_at_signal").fill_null(False) for v in others]).alias("so_falta_beta"))
    log.info("linhas corrigíveis com as outras 9 regressoras do mercado conhecidas: %d de %d", int(cand["so_falta_beta"].sum()), cand.height)
    summary = {
        "pendencia": "Betas com menos de 24 meses (PENDENCIAS §4)",
        "por_pendencia": out.group_by("pendencia", "ticker", "causa", "classificacao").agg(
            pl.len().alias("formacoes"), pl.col("formation_date").min().cast(pl.String).alias("de"),
            pl.col("formation_date").max().cast(pl.String).alias("ate"), pl.col("na_base_v15_5").sum().alias("na_base"),
            pl.col("complete_basico").sum().alias("basico"), pl.col("complete_mercado").fill_null(False).sum().alias("mercado"),
            pl.col("antecessora_preencheria_24").sum().alias("antecessora_preencheria")).sort("pendencia", "de").to_dicts(),
        "ligacao_selecao_anterior": borrowed.with_columns(pl.col("de").cast(pl.String), pl.col("ate").cast(pl.String)).to_dicts(),
        "rumo": rumo,
        "betas_curtos_por_ano_formacao": gen.to_dicts(),
        "base_v15_5_por_ano": base_short.to_dicts(),
        "correcao_v16": {"linhas_formacao": fix.height, "linhas_na_base": int(fix["na_base_v15_5"].sum()) if fix.height else 0,
                         "linhas_basico": int(fix["complete_basico"].fill_null(False).sum()) if fix.height else 0,
                         "linhas_que_entrariam_no_mercado_se_o_beta_existir": int(cand["so_falta_beta"].sum()),
                         "linhas_por_companhia": cand.group_by("company_id").agg(pl.len().alias("linhas"),
                                                                                  pl.col("so_falta_beta").sum().alias("entrariam_no_mercado")).sort("company_id").to_dicts(),
                         "ressalva": "meses da antecessora estimados por cima (sem fatores NEFIN, correções de eventos nem negócios da B3)",
                         "descricao": "ligar o beta da sucessora à antecessora de outra company_id (maturity_predecessors) por uma entrada "
                                      "de sucessão só do sinal (o CSV de sucessões também alimenta a liquidez) ou estendendo "
                                      "signal_previous_selection pelos maturity_predecessors"},
    }
    (HERE / "betas_curtos_v15_5.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    log.info("resumo: %s", json.dumps(summary["por_pendencia"], ensure_ascii=False, default=str))
    log.info("correção v16: %s", summary["correcao_v16"])


if __name__ == "__main__":
    main()
