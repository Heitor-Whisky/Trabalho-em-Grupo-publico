"""Alertas por janela de retorno da v11.1 (inputs.window_alerts da base didática v11.1).

Executar da raiz: python data/audits/revisao_v11_1_20261004/alertas/montar_alertas_janela_v11_1.py
Mesmo formato, colunas e funções do construtor da v11 (data/audits/revisao_v11_20261004/alertas/montar_alertas_janela.py, importado
daqui: new_rows, uncertain_subscriptions, LABEL, NEUTRAL), com as duas correções pedidas pela auditoria independente de 04/10/2026:
1. alerta por instrumento: a linha da v9 só é herdada quando a janela da v11.1 é a mesma da v9 (mesmo provider_symbol, entrada e
   saída na formação v9 corrigida). Nas outras (trocas de papel do E14, sucessões do E09 e do E19), o alerta é refeito pelo papel
   da janela, como nas janelas novas. Ex.: BRKM3 em 31/12/2013 e 31/03/2014 herdavam o "concordante" da BRKM5;
2. rótulo pela decisão final: a janela que um tema verificado decidiu manter no Yahoo (decisão final "manter", veredito confirmado
   ou corrigido) e que segue com rótulo não neutro passa ao rótulo sugerido pelo tema (E16, E17a/b/c, E16b; neutro ou
   divergencia_1_5pp, como no E16 da v11) ou, nos temas da v11 sem sugestão, ao da lista WHITELIST, item a item, com o motivo
   (yahoo_confirmado quando a fonte confirma o Yahoo, concordante quando a reconstrução fica dentro de 1 pp; ex.: VLID3
   2024-12-31, confirmado pelo aviso no E04). Só vale se o papel da janela for o mesmo da formação v11 em que o tema decidiu.
Depois: return_cross_check pelo tipo da correção da v11.1 (correcoes_v11_1.parquet); subscricao_banda_maior_1pp nas janelas
corrigidas pelo E10 ou pelo E17c com um tique do direito acima de 1 pp; janela_reorganizacao_gol como na v11.
Saídas: alertas_janela_v11_1.parquet, rotulos_por_decisao_v11_1.csv (cada troca de rótulo, com o tema), janelas_refeitas_v11_1.csv
(as janelas refeitas por instrumento, com o rótulo herdado e o novo), janelas_para_revisao_v11_1.csv (janelas com rótulo não neutro
que não estavam assim nos alertas da v11: entrada do E16b) e resumo_v11_1.json.
"""
import importlib.util
import json
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("alertas_v11", ROOT / "data/audits/revisao_v11_20261004/alertas/montar_alertas_janela.py")
V11 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V11)
KEY, LABEL, NEUTRAL, GOL = V11.KEY, V11.LABEL, V11.NEUTRAL, V11.GOL
LABEL["succession_documental"] = "corrigido_documental"  # v11.1 (E19): window crossing a documented code succession; shared with new_rows
V9_ALERTS = V11.V9
V9_RETURNS = ROOT / "data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet"
V11_ALERTS = ROOT / "data/audits/revisao_v11_20261004/alertas/alertas_janela_v11.parquet"
V11_RETURNS = ROOT / "data/audits/formacao_v11_20261004/resultado/retornos_formacao.parquet"
FORMATION = ROOT / "data/audits/formacao_v11_1_20261004/resultado"
CORRECTIONS = ROOT / "data/audits/revisao_v11_1_20261004/retornos/correcoes_v11_1.parquet"
EV11 = ROOT / "data/audits/revisao_v11_20261004/evidencias"
EV111 = ROOT / "data/audits/revisao_v11_1_20261004/evidencias"
# Rótulo pela decisão final. Temas que sugerem o rótulo por janela (alertas_sugeridos no resultado.json ou rotulo_sugerido no
# decisoes.csv), aplicados só com veredito confirmado ou corrigido e decisão final "manter":
SUGGESTING_THEMES = [EV11 / "E16_janelas_novas_divergentes", EV111 / "E17a_quebras_eventos_acoes", EV111 / "E17b_quebras_proventos",
                     EV111 / "E17c_subscricoes_auditoria", EV111 / "E16b_janelas_refeitas"]
# Temas da v11 sem rótulo sugerido: só os itens lidos um a um, em que o verificador confirma o Yahoo pela fonte ou pela reconstrução
# dentro de 1 pp. Ficam de fora (o alerta continua) os itens mantidos por falta de prova: E10 BR_CVM_012653|2013-09-30,
# BR_CVM_021237|2014-03-31 e BR_CVM_022187|2014-09-30 ("manter com alerta": direito a debêntures não valorado) e BR_CVM_025461|2024-09-30
# (proporção não encontrada).
WHITELIST = {
    "E02_distribuicoes_sem_fator": {
        "E02-07": ("yahoo_confirmado", "CSAN3 2014-09-30: fator do Yahoo igual ao da fórmula do projeto (cisão 1:1, RLOG3)"),
        "E02-09": ("yahoo_confirmado", "MRVE3 2018-09-30: Yahoo entre as convenções de valoração da LOGG3 distribuída; sem erro demonstrado"),
        "E02-10": ("yahoo_confirmado", "BRAP3 2021-09-30: fator do Yahoo igual ao da fórmula do projeto (VALE3 distribuída)"),
        "E02-13": ("yahoo_confirmado", "VSTE3 2022-12-31: grupamento 8:1 documentado; retorno igual ao da v9")},
    "E03b_pendencias_proventos": {"E03b-06": ("yahoo_confirmado", "CSNA3 2018-06-30: dividendo cancelado pelo Conselho; Yahoo igual à COTAHIST bruta")},
    "E04_inconclusivos_parciais_lupa": {"E04-04": ("yahoo_confirmado", "VLID3 2024-12-31: JCP total do aviso de 13/03/2025; recálculo igual ao Yahoo")},
    "E10_subscricoes_direitos": {k: ("concordante", "reconstrução pelo preço observado do direito dentro de 1 pp do Yahoo (verificador do E10)") for k in [
        "BR_CVM_021091|2011-12-31", "BR_CVM_019445|2016-03-31", "BR_CVM_007870|2014-06-30", "BR_CVM_014869|2025-06-30", "BR_CVM_014869|2024-09-30",
        "BR_CVM_004537|2026-03-31", "BR_CVM_005762|2020-12-31", "BR_CVM_007811|2025-06-30", "BR_CVM_020060|2020-12-31", "BR_CVM_021636|2022-06-30",
        "BR_CVM_006173|2015-03-31", "BR_CVM_020982|2016-12-31", "BR_CVM_020990|2019-06-30", "BR_CVM_021881|2022-09-30", "BR_CVM_007595|2018-09-30"]}}
E17C = EV111 / "E17c_subscricoes_auditoria"


def _day(value):
    return date.fromisoformat(str(value)[:10])


def _items(theme):
    final = {i["id"]: i for i in json.loads((theme / "verificacao.json").read_text("utf8"))["itens"]}
    result = json.loads((theme / "resultado.json").read_text("utf8")) if (theme / "resultado.json").exists() else {}
    where = {i["id"]: (i.get("company_id"), i.get("data_formacao") or i.get("formation_date")) for i in result.get("itens", [])}
    locate = lambda i: where.get(i) if where.get(i, (None,))[0] else tuple(i.split("|")[:2]) if "|" in i else (None, None)
    return final, result, where, locate


def kept_by_decision():
    """(company_id, formation_date) -> (tema, rótulo) das janelas mantidas no Yahoo com rótulo justificado pelo tema verificado."""
    out = {}
    for theme in SUGGESTING_THEMES:
        if not (theme / "verificacao.json").exists():
            continue
        final, result, where, locate = _items(theme)
        suggested = dict(result.get("alertas_sugeridos", {}))
        suggested |= {f"{c}|{str(d)[:10]}": suggested[i] for i, (c, d) in where.items() if i in suggested and c and d}
        if (theme / "decisoes.csv").exists():
            d = pl.read_csv(theme / "decisoes.csv", infer_schema_length=0)
            if "rotulo_sugerido" in d.columns:
                suggested |= {f"{r['company_id']}|{r['formation_date']}": r["rotulo_sugerido"] for r in d.iter_rows(named=True) if r["rotulo_sugerido"]}
        for i, item in final.items():
            if not str(item.get("decisao_final")).startswith("manter") or item.get("veredito") not in ("confirmado", "corrigido"):
                continue
            company, day = locate(i)
            label = item.get("rotulo_final") or suggested.get(i) or suggested.get(f"{company}|{str(day)[:10]}")  # the verifier's label first
            if company and day and label in NEUTRAL + ["divergencia_1_5pp"]:
                out[(company, _day(day))] = (theme.name, label)
    for name, items in WHITELIST.items():
        final, _, _, locate = _items(EV11 / name)
        for i, (label, _) in items.items():
            if not str(final[i]["decisao_final"]).startswith("manter") or final[i]["veredito"] not in ("confirmado", "corrigido"):
                raise ValueError(f"{name} {i}: item da lista sem decisão final manter confirmada")
            company, day = locate(i)
            out[(company, _day(day))] = (name, label)
    return out


def uncertain_subscriptions():
    """E10 (como na v11) mais as correções do E17c com banda de um tique acima de 1 pp ou direito no piso."""
    rows = [V11.uncertain_subscriptions()]
    if (E17C / "verificacao.json").exists():
        final = {i["id"]: str(i["decisao_final"]) for i in json.loads((E17C / "verificacao.json").read_text("utf8"))["itens"]}
        d = pl.read_csv(E17C / "decisoes.csv", infer_schema_length=0).with_columns((pl.col("company_id") + "|" + pl.col("formation_date")).alias("_id"))
        d = d.filter(pl.col("_id").replace_strict(final, default=None).is_in(["corrigir", "documental"])
                     & ((pl.col("banda_um_tick_pp").cast(pl.Float64) > 1) | pl.col("direito_no_piso").str.to_lowercase().eq("true")))
        rows.append(d.select("company_id", pl.col("formation_date").str.to_date()))
    return pl.concat(rows).unique().sort(KEY)


def main():
    v9 = pl.read_parquet(V9_ALERTS)
    returns = pl.read_parquet(FORMATION / "retornos_formacao.parquet")
    panel = pl.read_parquet(FORMATION / "painel_formacao.parquet", columns=KEY + ["ticker", "predecessor_ticker"])
    corr = pl.read_parquet(CORRECTIONS).select(KEY + ["correction_type"])
    v9_corr = pl.read_parquet(ROOT / "data/audits/revisao_v9_20261003/retornos/correcoes.parquet").select(KEY)
    w = (returns.filter(pl.col("return_yahoo_adj").is_not_null()).select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"])
         .join(corr, on=KEY, how="left"))
    # 1. Same window as in v9 (same security and endpoints): the v9 row is inherited; otherwise the alert is redone.
    v9_windows = pl.read_parquet(V9_RETURNS, columns=KEY + ["provider_symbol", "entry", "exit", "horizon_months"]).filter(pl.col("horizon_months") == 3).drop("horizon_months")
    same = w.join(v9_windows, on=KEY + ["provider_symbol", "entry", "exit"], how="semi").select(KEY)
    new_corr = corr.join(v9_corr, on=KEY, how="anti").filter(pl.col("correction_type") != "suspend")
    kept = v9.join(same, on=KEY, how="semi").join(new_corr, on=KEY, how="left").with_columns(
        pl.col("correction_type").replace_strict(LABEL, default=None).fill_null(pl.col("return_cross_check")).alias("return_cross_check")).drop("correction_type")
    fresh = w.join(kept.select(KEY), on=KEY, how="anti")
    added = pl.DataFrame(V11.new_rows(fresh, panel), schema=v9.schema) if fresh.height else pl.DataFrame(schema=v9.schema)
    redone = (added.join(v9.select(KEY + [pl.col("return_cross_check").alias("rotulo_v9_herdado")]), on=KEY, how="inner")
              .join(w.select(KEY + ["provider_symbol"]), on=KEY).join(v9_windows.select(KEY + [pl.col("provider_symbol").alias("provider_symbol_v9")]), on=KEY, how="left")
              .select(KEY + ["provider_symbol_v9", "provider_symbol", "rotulo_v9_herdado", pl.col("return_cross_check").alias("rotulo_refeito")]))
    alerts = pl.concat([kept.select(v9.columns), added])
    # 2. Label from the final decision of a verified theme (window kept on the provider, same security as in v11).
    decided = kept_by_decision()
    v11_symbol = pl.read_parquet(V11_RETURNS, columns=KEY + ["provider_symbol", "horizon_months"]).filter(pl.col("horizon_months") == 3).select(
        KEY + [pl.col("provider_symbol").alias("_v11_symbol")])
    frame = pl.DataFrame([dict(company_id=k[0], formation_date=k[1], _theme=t, _label=l) for k, (t, l) in decided.items()],
                         schema={"company_id": pl.String, "formation_date": pl.Date, "_theme": pl.String, "_label": pl.String})
    hits = (alerts.select(KEY + ["return_cross_check"]).join(frame, on=KEY).join(w.select(KEY + ["provider_symbol", "correction_type"]), on=KEY)
            .join(v11_symbol, on=KEY, how="left")
            .filter(~pl.col("return_cross_check").is_in(NEUTRAL) & (pl.col("_label") != pl.col("return_cross_check")) & pl.col("correction_type").is_null()
                    & (pl.col("provider_symbol") == pl.col("_v11_symbol"))))
    alerts = alerts.join(hits.select(KEY + ["_label"]), on=KEY, how="left").with_columns(
        pl.coalesce("_label", "return_cross_check").alias("return_cross_check")).drop("_label")
    relabeled = hits.select(KEY + ["provider_symbol", pl.col("return_cross_check").alias("rotulo_anterior"), pl.col("_label").alias("rotulo_novo"),
                                   pl.col("_theme").alias("tema")])
    uncertain = uncertain_subscriptions().with_columns(pl.lit(True).alias("subscricao_banda_maior_1pp"))
    alerts = alerts.with_columns(((pl.col("company_id") == GOL[0]) & (pl.col("formation_date") == GOL[1])).alias("janela_reorganizacao_gol")).join(
        uncertain, on=KEY, how="left").with_columns(pl.col("subscricao_banda_maior_1pp").fill_null(False)).sort(KEY)
    if alerts["subscricao_banda_maior_1pp"].sum() != uncertain.height:
        raise ValueError("janela de subscrição incerta sem retorno na v11.1")
    if alerts.select(KEY).is_duplicated().any() or alerts["return_cross_check"].null_count() or alerts.height != w.height:
        raise ValueError("alerta repetido, janela sem classificação ou janela com retorno sem alerta")
    target = O / "alertas_janela_v11_1.parquet"
    alerts.write_parquet(target)
    relabeled.sort(KEY).write_csv(O / "rotulos_por_decisao_v11_1.csv")
    redone.sort(KEY).write_csv(O / "janelas_refeitas_v11_1.csv")
    v11 = pl.read_parquet(V11_ALERTS).select(KEY + [pl.col("return_cross_check").alias("rotulo_v11")])
    review = (alerts.filter(~pl.col("return_cross_check").is_in(NEUTRAL)).join(v11, on=KEY, how="left")
              .filter(pl.col("rotulo_v11").is_null() | (pl.col("rotulo_v11") != pl.col("return_cross_check")))
              .join(w.select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"]), on=KEY).join(panel.select(KEY + ["ticker"]), on=KEY)
              .select(KEY + ["ticker", "provider_symbol", "entry", "exit", "return_yahoo_adj", "rotulo_v11", "return_cross_check"]).sort(KEY))
    review.write_csv(O / "janelas_para_revisao_v11_1.csv")
    count = lambda f: {r["return_cross_check"]: r["len"] for r in f.group_by("return_cross_check").len().sort("return_cross_check").iter_rows(named=True)}
    summary = {"janelas": alerts.height, "herdadas_da_v9": kept.height, "refeitas_ou_novas": added.height, "refeitas_por_instrumento": redone.height,
               "refeitas_com_rotulo_mudado": int((redone["rotulo_v9_herdado"] != redone["rotulo_refeito"]).sum()),
               "rotulos_por_decisao": relabeled.height, "rotulos_por_decisao_por_tema": {r["tema"]: r["len"] for r in relabeled.group_by("tema").len().sort("tema").iter_rows(named=True)},
               "janelas_para_revisao": review.height, "return_cross_check": count(alerts), "gol_20250630": int(alerts["janela_reorganizacao_gol"].sum()),
               "subscricoes_incertas": int(alerts["subscricao_banda_maior_1pp"].sum()), "neutral_values": NEUTRAL,
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [V9_ALERTS, V9_RETURNS, V11_ALERTS, V11_RETURNS, CORRECTIONS,
                                                                                       FORMATION / "retornos_formacao.parquet"]},
               "temas_lidos": [t.name for t in SUGGESTING_THEMES if (t / "verificacao.json").exists()] + sorted(WHITELIST),
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / "resumo_v11_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
