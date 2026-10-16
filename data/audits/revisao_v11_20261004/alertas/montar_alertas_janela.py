"""Alertas por janela de retorno da v11 (inputs.window_alerts da base didática), a partir dos da v9.

Executar da raiz: python data/audits/revisao_v11_20261004/alertas/montar_alertas_janela.py <v11a|v11>
  v11a: formação data/audits/formacao_v11_20261004/resultado_v11a (painel v10g) -> alertas_janela_v11a.parquet
  v11:  formação data/audits/formacao_v11_20261004/resultado (painel v11)       -> alertas_janela_v11.parquet
Mesmo formato e mesmas colunas da v9 (data/audits/revisao_v9_20261003/proventos/classificar.py; ver o LEIA_ME desta pasta), uma
linha por janela com retorno na formação do marco (já com as correções da v11):
- janelas que já estavam nos alertas da v9: a linha da v9, com return_cross_check trocado quando a janela recebeu correção nova
  na v11 (correcoes_<marco>.parquet): b3_series -> corrigido_para_b3, documental -> corrigido_documental, opa_cash_exit ->
  saida_opa_dinheiro. As janelas da v9 que ficaram sem retorno (suspensas) saem;
- janelas novas (falsas ausências, saídas por OPA, sucessões da GOL e da Azul e, no marco v11, as companhias novas e a Fictor):
  return_cross_check pelo tipo da correção; sem correção, somente_b3 (série B3) ou, no Yahoo, a comparação com a série B3 do
  mesmo papel nas mesmas pontas (concordante até 1 pp, divergencia_1_5pp, divergente_inconclusivo acima de 5 pp,
  sem_comparacao_b3_quebra se a série B3 quebra na janela, somente_yahoo se ela não cobre as pontas). Os booleanos vêm da série
  B3 do papel (restituição de capital e marca X sem fator nem provento ligado em (entrada, saída]) e da COTAHIST à vista da v11
  (pregões BDI 05 a 08 ou 58 em [entrada, saída] nos códigos da janela, com os antecessores). provento_repetido_na_janela e
  ret_alt_prov_rep_pct ficam nulos nas janelas novas (o teste da v9 não foi refeito);
- subscricao_banda_maior_1pp: janelas corrigidas pelo E10 em que um tique do direito pesa mais de 1 pp (cenário sem_subscricoes_incertas);
- janela_reorganizacao_gol: GOL em 30/06/2025 (E09: janela com o fim do período de preferência e a homologação do aumento de
  capital que dilui 99,9651%; cenário sem_gol_20250630).
Valores neutros sugeridos para window_alerts.neutral_values: os da v9 mais corrigido_documental e saida_opa_dinheiro.
Saídas: alertas_janela_<marco>.parquet e resumo_<marco>.json.
"""
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V9 = ROOT / "data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet"
CORRECTIONS = {m: ROOT / f"data/audits/revisao_v11_20261004/retornos/correcoes_{m}.parquet" for m in ("v11a", "v11")}
FORMATIONS = {"v11a": ROOT / "data/audits/formacao_v11_20261004/resultado_v11a", "v11": ROOT / "data/audits/formacao_v11_20261004/resultado"}
SERIES = [ROOT / p for p in ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
                             "data/research/serie_b3_v11_20261004/series_b3.parquet", "data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet",
                             "data/research/serie_b3_fictor_v11_20261004/series_b3.parquet"]]
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
KEY = ["company_id", "formation_date"]
LABEL = {"b3_series": "corrigido_para_b3", "documental": "corrigido_documental", "opa_cash_exit": "saida_opa_dinheiro"}
NEUTRAL = ["concordante", "corrigido_para_b3", "yahoo_confirmado", "somente_b3", "somente_yahoo", "repeticao", "codigo_duplo",
           "corrigido_documental", "saida_opa_dinheiro"]
SPECIAL_BDI = ["05", "06", "07", "08", "58"]
GOL = ("BR_CVM_019569", date(2025, 6, 30))
EV_ROOT = ROOT / "data/audits/revisao_v11_20261004/evidencias"
E10 = EV_ROOT / "E10_subscricoes_direitos"


def uncertain_subscriptions():
    """E10 windows corrected with the observed price of the rights whose one-tick band exceeds 1 pp (or with the right at the floor):
    the sensitivity the E10 verifier asked for (cenário sem_subscricoes_incertas)."""
    final = {i["id"]: i["decisao_final"] for i in json.loads((E10 / "verificacao.json").read_text("utf8"))["itens"]}
    r = pl.read_csv(E10 / "reconstrucoes.csv", infer_schema_length=0).with_columns((pl.col("company_id") + "|" + pl.col("formation_date")).alias("_id"))
    r = r.filter(pl.col("_id").replace_strict(final, default=None).eq("corrigir")
                 & ((pl.col("banda_um_tick_pp").cast(pl.Float64) > 1) | pl.col("direito_no_piso").str.to_lowercase().eq("true")))
    return r.select("company_id", pl.col("formation_date").str.to_date())


def series_bars(symbols):
    cols = ["provider_symbol", "date", "adjusted_close", "adjustment_segment", "events", "ex_marks", "distribution_changed", "ratio_event",
            "cash_event", "break_reason"]
    parts = [pl.scan_parquet(p).select(cols).filter(pl.col("provider_symbol").is_in(symbols)).collect() for p in SERIES if p.exists()]
    bars = pl.concat(parts).unique(["provider_symbol", "date"], keep="first")
    return bars


def new_rows(w, panel):
    """Alert columns of windows that the v9 alerts do not have."""
    w = w.join(panel.select(KEY + ["ticker", "predecessor_ticker"]), on=KEY, how="left").with_columns(
        pl.when(pl.col("provider_symbol").str.ends_with(".SA")).then(pl.col("ticker") + ".B3").otherwise(pl.col("provider_symbol")).alias("b3_symbol"))
    bars = series_bars(w["b3_symbol"].unique().to_list())
    all_tickers = sorted({t for r in w.iter_rows(named=True) for t in [r["ticker"]] + (r["predecessor_ticker"].split(">") if r["predecessor_ticker"] else [])})
    vista = (pl.scan_parquet(VISTA / "*.parquet").filter(pl.col("ticker").is_in(all_tickers) & (pl.col("market_type_code") == "010"))
             .select("ticker", "date", pl.col("bdi_code").cast(pl.String)).collect())
    out = []
    for r in w.iter_rows(named=True):
        b = bars.filter(pl.col("provider_symbol") == r["b3_symbol"])
        inside = b.filter((pl.col("date") > r["entry"]) & (pl.col("date") <= r["exit"]))
        ends = b.filter(pl.col("date").is_in([r["entry"], r["exit"]]))
        if r["correction_type"] in LABEL:
            check = LABEL[r["correction_type"]]
        elif not r["provider_symbol"].endswith(".SA"):
            check = "somente_b3"
        elif ends.height < 2 or ends["adjusted_close"].null_count():
            check = "somente_yahoo"
        elif ends["adjustment_segment"].n_unique() > 1 or inside["break_reason"].drop_nulls().len():
            check = "sem_comparacao_b3_quebra"
        else:
            e = ends.sort("date")["adjusted_close"].to_list()
            diff = abs((e[1] / e[0] - 1) - r["return_yahoo_adj"])
            check = "concordante" if diff <= 0.01 else "divergencia_1_5pp" if diff <= 0.05 else "divergente_inconclusivo"
        x_marks = inside.filter(pl.col("distribution_changed").fill_null(False) & pl.col("ex_marks").fill_null("").str.contains("X")
                                & ~pl.col("ratio_event").fill_null(False) & ~pl.col("cash_event").fill_null(False) & pl.col("break_reason").is_null())
        tickers = [r["ticker"]] + (r["predecessor_ticker"].split(">") if r["predecessor_ticker"] else [])
        days = vista.filter(pl.col("ticker").is_in(tickers) & (pl.col("date") >= str(r["entry"])) & (pl.col("date") <= str(r["exit"])))
        special = days.filter(pl.col("bdi_code").is_in(SPECIAL_BDI))["date"].n_unique()
        out.append(dict(company_id=r["company_id"], formation_date=r["formation_date"], return_cross_check=check,
                        restituicao_capital_na_janela=bool(inside["events"].fill_null("").str.contains("REST CAP DIN").any()),
                        provento_repetido_na_janela=None, ret_alt_prov_rep_pct=None, marca_x_sem_fator_na_janela=x_marks.height > 0,
                        situacao_especial_na_janela=special > 0, dias_situacao_especial=special,
                        bdi58_na_janela=bool(days["bdi_code"].eq("58").any())))
    return out


def main():
    marco = sys.argv[1]
    formation = FORMATIONS[marco]
    v9 = pl.read_parquet(V9)
    returns = pl.read_parquet(formation / "retornos_formacao.parquet")
    panel = pl.read_parquet(formation / "painel_formacao.parquet", columns=KEY + ["ticker", "predecessor_ticker"])
    corr = pl.read_parquet(CORRECTIONS[marco]).select(KEY + ["correction_type"])
    v9_corr = pl.read_parquet(ROOT / "data/audits/revisao_v9_20261003/retornos/correcoes.parquet").select(KEY)
    w = (returns.filter(pl.col("return_yahoo_adj").is_not_null()).select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"])
         .join(corr, on=KEY, how="left"))
    new_corr = corr.join(v9_corr, on=KEY, how="anti").filter(pl.col("correction_type") != "suspend")
    kept = v9.join(w.select(KEY), on=KEY, how="semi").join(new_corr, on=KEY, how="left").with_columns(
        pl.col("correction_type").replace_strict(LABEL, default=None).fill_null(pl.col("return_cross_check")).alias("return_cross_check")
    ).drop("correction_type")
    fresh = w.join(v9.select(KEY), on=KEY, how="anti")
    added = pl.DataFrame(new_rows(fresh, panel), schema=v9.schema) if fresh.height else pl.DataFrame(schema=v9.schema)
    if marco == "v11":  # E16: windows kept on the provider whose divergence the theme explained (e.g. RECV3: the notice confirms the Yahoo)
        e16 = EV_ROOT / "E16_janelas_novas_divergentes"
        final = {i["id"]: i["decisao_final"] for i in json.loads((e16 / "verificacao.json").read_text("utf8"))["itens"]}
        result = json.loads((e16 / "resultado.json").read_text("utf8"))
        labels = {f"{i['company_id']}|{i['data_formacao']}": result["alertas_sugeridos"][i["id"]] for i in result["itens"]}
        override = pl.DataFrame([dict(company_id=k.split("|")[0], formation_date=date.fromisoformat(k.split("|")[1]), _label=labels[k])
                                 for k, d in final.items() if d == "manter" and labels.get(k) in NEUTRAL + ["divergencia_1_5pp"]],
                                schema={"company_id": pl.String, "formation_date": pl.Date, "_label": pl.String})
        added = added.join(override, on=KEY, how="left").with_columns(pl.coalesce("_label", "return_cross_check").alias("return_cross_check")).drop("_label")
    uncertain = uncertain_subscriptions().with_columns(pl.lit(True).alias("subscricao_banda_maior_1pp"))
    alerts = pl.concat([kept.select(v9.columns), added]).with_columns(
        ((pl.col("company_id") == GOL[0]) & (pl.col("formation_date") == GOL[1])).alias("janela_reorganizacao_gol")).join(
        uncertain, on=KEY, how="left").with_columns(pl.col("subscricao_banda_maior_1pp").fill_null(False)).sort(KEY)
    if alerts["subscricao_banda_maior_1pp"].sum() != uncertain.height:
        raise ValueError("janela de subscrição incerta sem retorno no marco")
    if alerts.select(KEY).is_duplicated().any() or alerts["return_cross_check"].null_count():
        raise ValueError("alerta repetido ou janela sem classificação")
    target = O / f"alertas_janela_{marco}.parquet"
    alerts.write_parquet(target)
    summary = {"marco": marco, "janelas": alerts.height, "da_v9": kept.height, "v9_sem_retorno_no_marco": v9.height - kept.height, "novas": added.height,
               "trocas_por_correcao_nova": int(kept.join(v9.select(KEY + [pl.col("return_cross_check").alias("_v9")]), on=KEY)
                                              .filter(pl.col("return_cross_check") != pl.col("_v9")).height),
               "return_cross_check": {r["return_cross_check"]: r["len"] for r in alerts.group_by("return_cross_check").len().sort("return_cross_check").iter_rows(named=True)},
               "novas_por_classe": {r["return_cross_check"]: r["len"] for r in added.group_by("return_cross_check").len().sort("return_cross_check").iter_rows(named=True)},
               "booleanos_novas": {c: int(added[c].sum()) for c in ["restituicao_capital_na_janela", "marca_x_sem_fator_na_janela", "situacao_especial_na_janela",
                                                                   "bdi58_na_janela"]},
               "gol_20250630": int(alerts["janela_reorganizacao_gol"].sum()), "subscricoes_incertas": int(alerts["subscricao_banda_maior_1pp"].sum()),
               "neutral_values": NEUTRAL,
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [V9, CORRECTIONS[marco], formation / "retornos_formacao.parquet"]},
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / f"resumo_{marco}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs",)}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
