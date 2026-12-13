"""Curadoria D8: decisão por barra de quebra (312) e correções propostas no formato de correcoes_retorno_v12_1. Não muda dado.

Lê fila_barras.parquet e fontes/fontes.json; escreve decisoes.csv, correcoes_propostas.csv, momento_afetado.csv e rotulos_reaplicar.csv.
Rodar da raiz do projeto com o P314 (só lê fontes.json e metadados; não abre os documentos baixados)."""
import hashlib
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[6]
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
F = ROOT / "data/audits/formacao_v16_2_20261030"
cfg = json.loads((F / "formacao_v16_2.json").read_text("utf8"))
paths = [(F / p).resolve() for p in cfg["inputs"]["signal_reference_series"]]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


reg = {e["arquivo"]: e for e in json.loads((HERE / "fontes/fontes.json").read_text("utf8"))}
E10 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/reconstrucoes.csv"
E10S = sha(E10)
COT = {y: sha(ROOT / f"data/research/round3/raw/COTAHIST_A{y}.ZIP") for y in (2012, 2020)}
q = pl.read_parquet(HERE / "fila_barras.parquet").sort("b3_symbol", "date")
pan = pl.read_parquet(F / "resultado/painel_formacao.parquet").select("company_id", "formation_date", "ticker", "mom_12_1", "mom_start_date", "mom_end_date", "mom_adjustment")
base = (pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=["company_id", "formation_date", "complete_mercado"])
        .with_columns(pl.col("formation_date").cast(pl.Date), pl.lit(True).alias("na_base")))
ret = pl.read_parquet(F / "resultado/retornos_formacao.parquet").filter(pl.col("horizon_months") == 3).select("company_id", "formation_date", "return_yahoo_adj")
q = (q.join(pan.select("company_id", "formation_date", pl.col("ticker").alias("t2")), on=["company_id", "formation_date"], how="left")
     .join(ret, on=["company_id", "formation_date"], how="left").with_columns(pl.coalesce("ticker", "t2").alias("ticker")))


def docs(*names):
    es = [reg[n] for n in names]
    return ";".join(e["sha256"] for e in es), max(e["data_disponibilidade"] for e in es), ", ".join(f"RAD {n} (entregue {e['data_disponibilidade']})" for n, e in zip(names, es))


M = "manter"
# (símbolo B3, data): razão (ações novas por antiga), decisão, confiança, fontes, texto
S = {
    ("GSHP3.B3", "2019-03-27"): (None, "suspender", "alta", ["GSHP3_2019/202233.pdf", "GSHP3_2019/198033.pdf"],
                                 "Não é bonificação de ações: a AGE de 26/03/2019 ratificou dividendo de R$ 3,06965410033 em dinheiro mais parcela in natura de 1 cota do FII General Shopping e Outlets do Brasil (GSFI11, valor de referência de cerca de R$ 9,21) ou 1 debênture perpétua, ex em 27/03/2019. O Yahoo aplicou só o dinheiro. A cota só foi listada em 30/04/2019 (fechamento 5,40, COTAHIST_A2019 linha 70681), depois da saída da janela (01/04/2019): sem preço observado na janela. Faixa, não adotada: +139,2% pelo valor de referência, +72,5% pela primeira cotação, -21,9% contando só o dinheiro. Banda muito acima de 1 pp: suspensão pela regra do E10, não estimativa."),
    ("CTSA3.B3", "2020-07-02"): (1.832101627, "corrigir", "alta", ["CTSA3_2020/296165.pdf", "CTSA3_2020/296160.pdf"],
                                 "Bonificação em outra classe: 183,2101627% em PN (CTSA4) a todos os acionistas, data de corte 01/07/2020, ex em 02/07/2020, com dividendo de R$ 0,0304376. O Yahoo tratou como desdobramento da ON (fator 2,8321). Retorno documental: (saída ON 2,39 + 1,832101627 x saída PN 2,03 + 0,0304376) / entrada 6,82 - 1, COTAHIST_A2020 linhas 134491, 211239 e 211255, sem reinvestimento (convenção E02/E03b). O salto do dia (0,50 log no Yahoo; 0,44 log, ou +54,9%, com ON + PN a preço observado) é em boa parte real; o erro está na janela, porque ON e PN divergem depois."),
    ("OIBR3.B3", "2012-03-30"): (None, "corrigir", "alta", ["OIBR3_2012/p322040.pdf", "OIBR3_2012/p321426.pdf"],
                                 "Bonificação de ações classe B/C na proporção de 1 por ação, resgatadas de imediato por R$ 2,543282 por ação (AGE de 27/02/2012, item 7.3), ex em 30/03/2012 (fato relevante de 23/02/2012). O código era BRTO3: fechamento 13,80 em 29/03 e 11,20 em 30/03, queda igual ao valor distribuído. Nem B3 nem Yahoo registram o valor. Retorno documental: (saída 11,60 + 2,543282) / entrada 12,00 - 1, COTAHIST_A2012 linhas 129 e 80046. A janela (formação 2011-12-31) não está na base; muda o momento de 3 formações da base."),
    ("TASA4.B3", "2011-07-07"): (None, "suspender", "media", ["TASA4_2011/p295781.pdf"],
                                 "Reestruturação Polimetal, não simples fracionamento: 1000 PN viram cerca de 1004 PN mais 225 a 247 ON (incorporações, desdobramento 1:29 e grupamento 21:1). O Yahoo aplicou 1,3810 na mesma classe. O exemplo do comunicado depende do montante da renúncia do controlador, não confirmado aqui; a faixa da parcela em ON passa de 1 pp (cerca de -32% a -34% contra -26,1% atual; FJTA3 1,91 e FJTA4 1,79 em 30/09/2011). Janela fora da base; momento de 2 formações da base."),
    ("CSNA3.B3", "2018-08-23"): (None, M, "alta", ["CSNA3_2018/172684.pdf", "CSNA3_2018/172464.pdf"],
                                 "Marca D sem valor na B3: dividendo extraordinário declarado em 17/08/2018, bloqueado por decisão judicial e cancelado (fatos relevantes de 28 e 29/08/2018). Nada foi pago, então o preço bruto é o retorno certo; confirma o rótulo yahoo_confirmado."),
    ("DXCO3.B3", "2014-04-23"): (1.1, M, "alta", ["DXCO3_2014/p420735.pdf"],
                                 "Bonificação de 1 ação para cada 10. O ln do dia vem de uma barra Yahoo isolada em 22/04 (fator 0,60 contra 0,66 na véspera); a janela confere com o documento (0,0 pp)."),
    ("CTSA3.B3", "2022-11-17"): (.25, M, "alta", ["CTSA3_2022/547293.pdf"], "Grupamento 4:1 documentado, igual ao aplicado pelo Yahoo; a janela confere (0,0 pp). A queda de 18,3% no dia é de mercado."),
    ("JFEN3.B3", "2018-04-05"): (.1, M, "alta", ["JFEN3_2018/147631.pdf"], "Grupamento 10:1 documentado, igual ao Yahoo; a janela confere (0,0 pp)."),
    ("JFEN3.B3", "2023-02-22"): (.2, M, "alta", ["JFEN3_2023/575842.pdf"], "Grupamento 5:1 documentado, igual ao Yahoo; a janela confere (0,0 pp)."),
    ("LUPA3.B3", "2015-06-18"): (.002, M, "alta", ["LUPA3_2015/5460.pdf"], "Grupamento 500:1 documentado, igual ao Yahoo; a janela confere (0,0 pp). Preço antes do evento em R$ 0,03: um tique vale 33%, então o ln do dia é impreciso, mas é negócio observado."),
    ("NEXP3.B3", "2018-09-18"): (.1, M, "alta", ["NEXP3_2018/171722.pdf"], "Grupamento 10:1 documentado, igual ao Yahoo; a janela confere (0,0 pp)."),
    ("OIBR3.B3", "2014-12-22"): (.1, M, "alta", ["OIBR3_2014/p450514.pdf"], "Grupamento 10:1 documentado; fator do Yahoo 9,90 por arredondamento, diferença de 0,4 pp na janela."),
    ("OIBR3.B3", "2024-06-17"): (.1, M, "alta", ["OIBR3_2024/738568.pdf"], "Grupamento 10:1 documentado, igual ao Yahoo; a janela confere (0,0 pp)."),
    ("PDGR3.B3", "2023-03-06"): (.01, M, "alta", ["PDGR3_2023/568746.pdf"], "Grupamento 100:1 documentado, igual ao Yahoo; a janela confere (0,0 pp). Preço antes do evento perto do tique."),
    ("PDGR3.B3", "2025-02-28"): (.008, M, "alta", ["PDGR3_2025/852848.pdf"], "Grupamento 125:1 documentado (250:1 foi rejeitado em 27/11/2024), negociação grupada desde 28/02/2025, igual ao Yahoo; a janela confere (0,0 pp). Entrada a R$ 0,01: um tique vale 100%, retorno impreciso, mas de negócio observado."),
    ("RCSL4.B3", "2015-08-10"): (1 / 75, M, "alta", ["RCSL4_2015/22662.pdf"], "A proposta era 100:1, mas o aviso de 06/08/2015 fixa 2.068.328 PN (de 155.124.585), ou seja 75:1, igual ao Yahoo; a janela confere (0,0 pp). Preço antes em R$ 0,03: tique de 33%."),
    ("RCSL4.B3", "2017-10-25"): (.4, M, "alta", ["RCSL4_2017/126232.pdf"], "Ata da AGE de 24/10/2017: grupamento de 2,5 para 1 (a proposta era 2), igual ao Yahoo; a janela confere (0,0 pp)."),
    ("RCSL4.B3", "2018-01-26"): (1 / 3, M, "alta", ["RCSL4_2018/137295.pdf"], "Grupamento 3:1 documentado, igual ao Yahoo; a janela confere (0,0 pp)."),
    ("RSID3.B3", "2014-11-21"): (.2, M, "alta", ["RSID3_2014/p446818.pdf"], "Grupamento 5:1 documentado; a janela confere (0,0 pp), só o fator do dia difere por uma barra Yahoo."),
    ("VIVR3.B3", "2016-05-02"): (.01, M, "alta", ["VIVR3_2016/56728.pdf"], "Grupamento 100:1 documentado, igual ao Yahoo; a janela confere (0,0 pp). Preço antes em R$ 0,04: tique de 25%."),
    ("VIVR3.B3", "2019-04-15"): (.1, M, "alta", ["VIVR3_2019/205409.pdf"], "Grupamento 10:1 documentado, igual ao Yahoo; a janela confere (0,0 pp)."),
    ("DEXP3.B3", "2011-08-09"): (2.0, M, "alta", ["DEXP3_2011/p300330.bin"], "Desdobramento de 1 nova para cada ação, ex em 09/08/2011, igual ao Yahoo; a janela confere (0,0 pp). Janela fora da base."),
    ("AALR3.B3", "2024-12-03"): (None, M, "alta", ["AALR3_2024/833415.pdf"], "Subscrição privada a R$ 15,00 com o papel a R$ 10,68 no ex: direito fora do dinheiro, sem valor a recompor. A queda de 10% é de mercado."),
    ("IFCM3.B3", "2026-03-27"): (None, M, "alta", ["IFCM3_2026/1018043.pdf"], "Subscrição de 0,047876656 ação por ação a R$ 0,76: com o papel a 0,80 o direito vale cerca de 0,002 por ação, menos de 0,3 pp. A queda de 18% é de mercado."),
}
for k, t in {("INEP4.B3", "2018-12-03"): "direito INEP11 a R$ 0,01, reconstrução difere 0,02 pp", ("INEP3.B3", "2025-05-06"): "sem reconstrução, banda de 0,005 pp, alerta do E10",
             ("LIGT3.B3", "2026-05-20"): "direito LIGT1 a R$ 0,01, reconstrução difere 0,13 pp", ("VIVR3.B3", "2020-03-26"): "direito VIVR1 a R$ 0,24, reconstrução difere 0,43 pp",
             ("ENEV3.B3", "2016-08-03"): "direito ENEV1 a R$ 0,01, reconstrução difere 0,08 pp"}.items():
    S[k] = (None, M, "alta", [], f"Veredito E10 'manter': {t}. O Yahoo não ajustou e o direito não tem valor relevante.")
E10_SUSP = {("KLBN4.B3", "2013-11-29"): "sem direito PR negociado", ("ENEV3.B3", "2014-05-14"): "ENEV1 sem proporção documentada", ("PRIO3.B3", "2014-10-27"): "sem direito OR negociado"}
e10 = pl.read_csv(E10, infer_schema_length=0).with_columns(pl.col("formation_date").str.to_date()).select("company_id", "formation_date", pl.col("decisao").alias("e10"))
q = q.join(e10, on=["company_id", "formation_date"], how="left")
owner = {}
for p in paths:
    for s_ in pl.scan_parquet(p).select("provider_symbol").unique().collect()["provider_symbol"].to_list():
        owner.setdefault(s_, p)
hp = {p: sha(p) for p in paths}
RS = {"spinoff_or_subscription": "marca S sem movimento forte", "unrecorded_stock_event": "marca B/G sem movimento forte: o Yahoo aplicou o evento e o dia fica abaixo de 0,10 log",
      "unrecorded_cash_event": "marca de provento sem movimento forte: omissão eventual abaixo de 0,10 log, coberta pelos testes E03", "recorded_event_without_ratio": "evento sem razão, sem movimento forte",
      "lineage_exchange": "troca de linhagem sem movimento forte"}
rows, corr, mom = [], [], []
for r in q.iter_rows(named=True):
    key, day = (r["b3_symbol"], str(r["date"])), r["date"]
    m = (pan.filter((pl.col("company_id") == r["company_id"]) & pl.col("mom_12_1").is_not_null() & (pl.col("mom_start_date") < day) & (pl.col("mom_end_date") >= day))
         .join(base, on=["company_id", "formation_date"], how="left"))
    jan = f"janela:{r['formation_date']}" + ("" if r["na_base"] else "(fora da base)")
    momf = "|".join(str(x) + ("" if b else "(fora da base)") for x, b in zip(m["formation_date"].to_list(), m["na_base"].fill_null(False).to_list()))
    atual, prop = r["return_yahoo_adj"], None
    if key in S:
        rz, dec, conf, fs, txt = S[key]
        h, disp, cite = docs(*fs) if fs else (E10S, str(day), "E10_subscricoes_direitos/reconstrucoes.csv")
        ev = f"{txt} Fonte: {cite}."
    elif key in E10_SUSP:
        rz, dec, conf, h, disp = None, "suspender", "media", E10S, str(day)
        ev = f"Veredito E10 'suspender' ({E10_SUSP[key]}, ramo yahoo_fator_teorico_sem_reconstrucao) nunca levado às correções: 56 das 59 suspensões do E10 estão em correcoes_retorno_v12_1 e esta não. Fonte: E10_subscricoes_direitos/reconstrucoes.csv."
    else:
        rz, dec, conf, h, disp = r["razao_documentada"], M, "media", hp[owner[r["b3_symbol"]]], str(day)
        ev = (f"Regra: {RS[r['break_reason']]} (|ln Yahoo| {abs(r['ln_yahoo']):.3f}). " + (f"Veredito E10 '{r['e10']}' nesta janela. " if r["e10"] else "")
              + f"Fonte: série B3 ({owner[r['b3_symbol']].parent.name}) e preços Yahoo.")
    if key == ("CTSA3.B3", "2020-07-02"):
        out = 2.39 + 1.832101627 * 2.03 + 0.0304376
        prop = out / 6.82 - 1
        corr.append(dict(company_id=r["company_id"], formation_date=r["formation_date"], entry=r["entry"], exit=r["exit"], entry_adjusted=6.82, exit_adjusted=out, entry_volume=6300.0, exit_volume=5400.0,
                         entry_segment=None, exit_segment=None, evidence=f"v17 D8: {ev} COTAHIST_A2020 sha256 {COT[2020]}.", **{"return": prop}, provider_symbol=r["provider_symbol"], correction_type="documental"))
        h += ";" + COT[2020]
    elif key == ("OIBR3.B3", "2012-03-30"):
        out = 11.60 + 2.543282
        prop = out / 12.00 - 1
        corr.append(dict(company_id=r["company_id"], formation_date=r["formation_date"], entry=r["entry"], exit=r["exit"], entry_adjusted=12.0, exit_adjusted=out, entry_volume=11200.0, exit_volume=114700.0,
                         entry_segment=None, exit_segment=None, evidence=f"v17 D8: {ev} COTAHIST_A2012 sha256 {COT[2012]}.", **{"return": prop}, provider_symbol=r["provider_symbol"], correction_type="documental"))
        h += ";" + COT[2012]
    elif dec == "suspender":
        corr.append(dict(company_id=r["company_id"], formation_date=r["formation_date"], entry=r["entry"], exit=r["exit"], entry_adjusted=None, exit_adjusted=None, entry_volume=None, exit_volume=None,
                         entry_segment=None, exit_segment=None, evidence=f"v17 D8: {ev}", **{"return": None}, provider_symbol=r["provider_symbol"], correction_type="suspend"))
    rows.append(dict(company_id=r["company_id"], ticker=r["ticker"], data_barra=str(day), formacoes_afetadas=jan + (";momento:" + momf if momf else ""), ln_yahoo=r["ln_yahoo"], ln_bruto=r["ln_bruto"],
                     razao_documentada=rz, decisao=dec, retorno_atual=atual, retorno_proposto=prop, evidencia=ev, sha256=h, disponibilidade=disp, confianca=conf))
    if dec != M:
        for x in m.iter_rows(named=True):
            mom.append(dict(company_id=r["company_id"], ticker=r["ticker"], data_barra=str(day), decisao=dec, formation_date=str(x["formation_date"]), mom_12_1=x["mom_12_1"], mom_adjustment=x["mom_adjustment"],
                            na_base=bool(x["na_base"]), complete_mercado=x["complete_mercado"]))
d = pl.DataFrame(rows, infer_schema_length=None)
d.write_csv(HERE / "decisoes.csv")
schema = {"company_id": pl.String, "formation_date": pl.Date, "entry": pl.Date, "exit": pl.Date, "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64, "entry_volume": pl.Float64, "exit_volume": pl.Float64,
          "entry_segment": pl.Int64, "exit_segment": pl.Int64, "evidence": pl.String, "return": pl.Float64, "provider_symbol": pl.String, "correction_type": pl.String}
c = pl.DataFrame(corr, schema=schema)
c.write_csv(HERE / "correcoes_propostas.csv")
pl.DataFrame(mom, infer_schema_length=None).write_csv(HERE / "momento_afetado.csv")
proved = {k for k, v in S.items() if v[1] == M}
lab = q.filter(pl.col("return_cross_check") == "concordante").with_columns(
    pl.struct("b3_symbol", pl.col("date").cast(pl.String).alias("d")).map_elements(lambda s: "yahoo_confirmado" if (s["b3_symbol"], s["d"]) in proved else None, return_dtype=pl.String).alias("rotulo_proposto"))
lab.select("company_id", "formation_date", "ticker", "provider_symbol", pl.col("date").alias("data_barra"), pl.col("return_cross_check").alias("rotulo_atual"),
           pl.lit("sem_comparacao_b3_quebra").alias("rotulo_regra_atual"), "rotulo_proposto", "na_base").write_csv(HERE / "rotulos_reaplicar.csv")
print(d.group_by("decisao").len().sort("decisao"))
print("fortes:", d.filter(pl.col("ln_yahoo").abs() > .1).group_by("decisao").len().sort("decisao"))
print("janelas e linhas", q.select("company_id", "formation_date").unique().height, "na base: barras", q.filter("na_base").height, "janelas", q.filter("na_base").select("company_id", "formation_date").unique().height)
print(q.join(d.select(pl.col("data_barra").str.to_date().alias("date"), "company_id", "decisao"), on=["company_id", "date"]).filter("na_base").group_by("decisao").len().sort("decisao"))
print("rotulos", lab.height, "provados", lab.filter(pl.col("rotulo_proposto").is_not_null()).height, "na base", lab.filter("na_base").height, "momento", len(mom), "na base", sum(1 for x in mom if x["na_base"]))
print(q.group_by("return_cross_check").len().sort("return_cross_check"))
print(d.filter(pl.col("retorno_proposto").is_not_null()).select("ticker", "retorno_atual", "retorno_proposto"))
