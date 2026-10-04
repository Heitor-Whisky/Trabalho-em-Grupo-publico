"""v11: tabela única das correções de retorno (inputs.return_corrections da formação v11) e o registro de cada decisão.

Executar da raiz: python data/audits/revisao_v11_20261004/retornos/montar_correcoes.py <v11a|v11>
  v11a: janelas da formação v11-a sem correções (painel v10g) -> correcoes_v11a.parquet e decisoes_retorno_v11a.csv (as linhas de
        companhias que só existem no painel v11, como a Atom/Fictor, ficam para o marco v11, com registro na saída);
  v11:  janelas da formação v11 sem correções (painel v11)      -> correcoes_v11.parquet e decisoes_retorno_v11.csv
Fontes (cada uma com a sua evidência; ver docs/pesquisa/PLANO_V11.md):
- v9: data/audits/revisao_v9_20261003/retornos/correcoes.parquet (23, consenso da v9) -> b3_series;
- falsas ausências (D4): correcoes_falsas_ausencias.parquet desta pasta -> b3_series;
- temas da fase 1 (data/audits/revisao_v11_20261004/evidencias), sempre filtrados pelo veredito do verificador adversarial
  (verificacao.json: 'refutado' ou 'insuficiente' não aplicam; 'corrigido' usa o valor final):
  E01 JFEN3 (grupamento 5:1) -> série B3 da janela (b3_series) se o segmento é único, senão documental;
  E02 distribuições sem fator -> documental (só 'Yahoo ignorou o evento' ou 'ajustou de forma errada'; as diferenças de
      convenção de até 1,5 pp em que o Yahoo tratou o evento ficam como na v9) ou suspend;
  E03 omissões de proventos (via documental, critérios fechados) -> b3_series;
  E04 inconclusivos, omissões parciais e LUPA3 -> b3_series, documental ou suspend;
  E03b pendências do E03 decididas pelos avisos -> b3_series ou documental (as remetidas ao E10 ficam com o E10);
  E08 saídas por OPA em dinheiro -> opa_cash_exit ou suspend;
  E10 subscrições com direitos negociados -> documental ou suspend;
  E16 janelas novas da formação v11 com divergência Yahoo x B3 acima de 1 pp -> b3_series, documental ou suspend (só no marco v11);
  Atom/Fictor 2022-03-31 (bonificação sem registro na B3; candidatos/fictor/verificacao.json) -> documental;
  E15 (fontes primárias de CPFE3, MEAL3 e TAEE11): só acrescenta a evidência às linhas já corrigidas pelo E03, com o mesmo valor.
Uma janela só pode ter uma correção; conflito entre fontes é erro, salvo as precedências explícitas em PRECEDENCIA.
Saídas por marco: correcoes_<marco>.parquet (esquema de apply_return_corrections com correction_type e provider_symbol) e
decisoes_retorno_<marco>.csv (todas as janelas tratadas, inclusive as mantidas, com fonte, tipo, retorno original e proposto).
"""
import importlib.util
import json
from datetime import date
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EV = O.parent / "evidencias"
KEY = ["company_id", "formation_date"]
FORMATIONS = {"v11a": ROOT / "data/audits/formacao_v11_20261004/resultado_v11a_sem_correcoes",  # v9 windows plus the GOL and Azul successions
              "v11": ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes"}   # panel v11: also the new companies
FORMATION = FORMATIONS["v11a"]
OUT_COLUMNS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
               "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]
SCHEMA = {"company_id": pl.String, "formation_date": pl.Date, "entry": pl.Date, "exit": pl.Date, "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64,
          "entry_volume": pl.Float64, "exit_volume": pl.Float64, "entry_segment": pl.Int64, "exit_segment": pl.Int64, "evidence": pl.String,
          "return": pl.Float64, "provider_symbol": pl.String, "correction_type": pl.String}
LOG = []


def verdicts(theme):
    path = EV / theme / "verificacao.json"
    if not path.exists():
        raise SystemExit(f"{theme}: sem verificacao.json; rodar a verificação antes de montar as correções")
    return {i["id"]: i for i in json.loads(path.read_text("utf8"))["itens"]}


def accepted(theme, item_id, decision):
    """Verifier verdict for an item: the final decision when confirmed/corrected, else None (not applied)."""
    v = verdicts(theme).get(item_id)
    if v is None:
        LOG.append((theme, item_id, "sem_veredito")); return None
    if v["veredito"] in ("refutado", "insuficiente"):
        LOG.append((theme, item_id, v["veredito"])); return None
    return v["decisao_final"]


def windows():
    r = pl.read_parquet(FORMATION / "retornos_formacao.parquet", columns=KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"])
    return r


def frame(rows):
    return pl.DataFrame(rows, schema=SCHEMA) if rows else pl.DataFrame(schema=SCHEMA)


def from_v9():
    c = pl.read_parquet(ROOT / "data/audits/revisao_v9_20261003/retornos/correcoes.parquet")
    return c.with_columns(pl.lit("b3_series").alias("correction_type"), ("v9: " + pl.col("evidence")).alias("evidence")).select(OUT_COLUMNS).cast(SCHEMA), "v9"


def from_false_absences():
    c = pl.read_parquet(O / "correcoes_falsas_ausencias.parquet")
    return c.select(OUT_COLUMNS).cast(SCHEMA), "falsas_ausencias"


def b3_window(keys):
    """B3 total-return values of windows (same grid and comparison as falsas_ausencias.py / revisão v9)."""
    sys.path.insert(0, str(ROOT / "data/audits/revisao_v9_20261003"))
    import comum as C  # noqa: E402
    from marketdata.services.b3_total_return import fill_calendar
    spec = importlib.util.spec_from_file_location("diagnosticar", ROOT / "data/audits/revisao_v9_20261003/retornos/diagnosticar.py")
    D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)
    w = C.windows().join(keys, on=KEY, how="inner")
    bars = C.series(w["b3_symbol"].unique().to_list())
    grid = fill_calendar(bars.select("provider_symbol", "date", "close", "adjusted_close", "volume", "adjustment_segment", "price_source"), C.calendar(), outside="drop")
    return D.compare(w, grid)


def from_e01():
    if accepted("E01_jfen3_grupamento", "E01-1", "corrigir") != "corrigir":
        return frame([]), "E01"
    keys = pl.DataFrame({"company_id": ["BR_CVM_007811"], "formation_date": [date(2026, 6, 30)]})
    comp = b3_window(keys).row(0, named=True)
    evidence = ("E01: grupamento 5:1 da JFEN3 (ata da AGE de 17/08/2026 e fato relevante de 18/08/2026, RAD/CVM; primeiro pregão grupado em "
                "18/09/2026) ignorado pelo Yahoo; retorno pela série B3 da janela (verificação adversarial confirmada).")
    if comp["situacao_b3"] == "comparavel" and comp["b3_entry_volume"] and comp["b3_exit_volume"]:
        row = dict(company_id=comp["company_id"], formation_date=comp["formation_date"], entry=comp["entry"], exit=comp["exit"],
                   entry_adjusted=comp["b3_entry_adjusted"], exit_adjusted=comp["b3_exit_adjusted"], entry_volume=float(comp["b3_entry_volume"]),
                   exit_volume=float(comp["b3_exit_volume"]), entry_segment=int(comp["b3_entry_segment"]), exit_segment=int(comp["b3_exit_segment"]),
                   evidence=evidence, **{"return": comp["b3_exit_adjusted"] / comp["b3_entry_adjusted"] - 1}, provider_symbol=comp["provider_symbol"],
                   correction_type="b3_series")
    else:
        raise SystemExit("JFEN3: série B3 sem segmento único na janela; usar a via documental do E01")
    return frame([row]), "E01"


def from_e02(w):
    theme = "E02_distribuicoes_sem_fator"
    r = pl.read_csv(EV / theme / "reconstrucoes.csv", infer_schema_length=0)
    ids = {(i["ticker"], i["data_formacao"]): i["id"] for i in json.loads((EV / theme / "resultado.json").read_text("utf8"))["itens"] if i.get("ticker")}
    rows, kept = [], []
    for x in r.iter_rows(named=True):
        item = ids.get((x["ticker"], x["formation_date"]))
        final = accepted(theme, item, x["decisao"]) if item else None
        key = dict(company_id=x["company_id"], formation_date=pl.Series([x["formation_date"]]).str.to_date()[0])
        symbol = w.filter((pl.col("company_id") == key["company_id"]) & (pl.col("formation_date") == key["formation_date"]))["provider_symbol"]
        base = dict(**key, entry=pl.Series([x["entry_date"]]).str.to_date()[0], exit=pl.Series([x["exit_date"]]).str.to_date()[0],
                    provider_symbol=symbol[0] if symbol.len() else None, entry_segment=None, exit_segment=None)
        harmonization = x["natureza_correcao"].startswith("harmoniza")
        if final == "corrigir" and not harmonization:
            entry, exit_ = float(x["entrada_ajustada"]), float(x["saida_ajustada"])
            rows.append({**base, "entry_adjusted": entry, "exit_adjusted": exit_, "entry_volume": float(x["volume_b3_entrada"]),
                         "exit_volume": float(x["volume_b3_saida"]), "return": exit_ / entry - 1, "correction_type": "documental",
                         "evidence": f"E02: {x['tipo_evento']} ({x['proporcao_texto']}; documentos: {x['documentos']}) ignorado pelo provedor; saída = "
                                     f"fechamento bruto + proporção × fechamento observado de {x['ativo_distribuido']} na saída + proventos da janela."})
        elif final == "suspender":
            rows.append({**base, "entry_adjusted": None, "exit_adjusted": None, "entry_volume": None, "exit_volume": None, "return": None,
                         "correction_type": "suspend",
                         "evidence": f"E02: {x['tipo_evento']} ({x['proporcao_texto']}); ativo distribuído sem preço observado na saída: retorno suspenso."})
        else:
            kept.append(dict(**key, motivo="harmonizacao_de_convencao" if harmonization else f"decisao_{final or x['decisao']}"))
    return frame(rows), "E02", kept


def from_e03():
    """The 15 confirmed corrections plus the 13 total omissions the verifier moved to 'corrigir' (E03-16a), from omissoes.csv;
    the verifier's suspensions (E03-16c) apply only to windows that exist (not in the v9 base)."""
    import re
    theme = "E03_omissoes_proventos"
    v = json.loads((EV / theme / "verificacao.json").read_text("utf8"))
    items = {i["id"]: i for i in v["itens"]}
    base = pl.read_csv(EV / theme / "correcoes_omissoes.csv", infer_schema_length=0)
    confirmed = [i for i in v["itens"] if i["veredito"] == "confirmado" and i["decisao_final"] == "corrigir"]
    if base.height != len(confirmed):
        raise SystemExit("E03: correções do coletor diferentes das confirmadas pelo verificador")
    extra_keys = re.findall(r"(\w+) (\d{4}-\d{2}-\d{2}) \((BR_CVM_\d{6})", items["E03-16a"]["valor_final"])
    o = pl.read_csv(EV / theme / "omissoes.csv", infer_schema_length=0)
    extra = pl.DataFrame([dict(company_id=c, formation_date=d) for _, d, c in extra_keys]).join(o, on=KEY, how="inner")
    if extra.height != len(extra_keys) or extra.height != 13:
        raise SystemExit("E03: as 13 omissões do verificador não estão em omissoes.csv")
    extra = extra.select(KEY + [pl.col("entry"), pl.col("exit"), pl.col("entry_adjusted_b3").alias("entry_adjusted"), pl.col("exit_adjusted_b3").alias("exit_adjusted"),
                                pl.col("entry_volume_b3").alias("entry_volume"), pl.col("exit_volume_b3").alias("exit_volume"), "entry_segment", "exit_segment",
                                pl.format("E03 (verificação adversarial, E03-16a): omissão total de provento pelo Yahoo; {}; critérios {}; retorno pela série B3.",
                                          "detalhe_omissao", "criterios_atendidos").alias("evidence"),
                                "provider_symbol"])
    extra = extra.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date(),
                               *[pl.col(c).cast(pl.Float64) for c in ["entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume"]],
                               *[pl.col(c).cast(pl.Float64).cast(pl.Int64) for c in ["entry_segment", "exit_segment"]]).with_columns(
        (pl.col("exit_adjusted") / pl.col("entry_adjusted") - 1).alias("return"), pl.lit("b3_series").alias("correction_type"))
    first = base.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date(),
                              ("E03: " + pl.col("evidence")).alias("evidence"))
    table = pl.concat([first.select(OUT_COLUMNS).cast(SCHEMA), extra.select(OUT_COLUMNS).cast(SCHEMA)])
    return table, "E03"


def from_e04():
    theme = "E04_inconclusivos_parciais_lupa"
    v = {i["id"]: i for i in json.loads((EV / theme / "verificacao.json").read_text("utf8"))["itens"]}
    if any(i["veredito"] in ("refutado", "insuficiente") for i in v.values()):
        raise SystemExit("E04: item refutado ou insuficiente; revisar antes de aplicar")
    c = pl.read_csv(EV / theme / "correcoes.csv", infer_schema_length=0)
    c = c.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date(),
                       pl.col("tipo").alias("correction_type"), ("E04: " + pl.col("evidencia")).alias("evidence"),
                       pl.col("retorno").cast(pl.Float64).alias("return"))
    rows = c.select(OUT_COLUMNS).cast(SCHEMA)
    if v["E04-10"]["decisao_final"] == "suspender":  # LUPA3 30/06/2014: rights in R$ 0.01 ticks worth 57% of the share
        win = windows().filter((pl.col("company_id") == "BR_CVM_020060") & (pl.col("formation_date") == date(2014, 6, 30))).row(0, named=True)
        lupa = frame([dict(company_id="BR_CVM_020060", formation_date=date(2014, 6, 30), entry=win["entry"], exit=win["exit"],
                           entry_adjusted=None, exit_adjusted=None, entry_volume=None, exit_volume=None, entry_segment=None, exit_segment=None,
                           evidence="E04-10: LUPA3 30/06/2014 suspensa; subscrição de 23/07/2014 com direitos negociados em ticks de R$ 0,01 "
                                    "(57% do preço da ação): o retorno pelo preço observado vai de -50,8% a +110,0%; Yahoo constante sem volume.",
                           **{"return": None}, provider_symbol="LUPA3.SA", correction_type="suspend")])
        rows = pl.concat([rows, lupa])
    return rows, "E04"


def from_e08(w):
    """Cash tender-offer exits (general rule of counterpoint 3): 'incluir' -> opa_cash_exit with the verifier's values (entry and
    exit both on the raw-close basis, cash paid plus cash events of the window); 'suspender' -> suspend; 'manter' stays as is."""
    theme = "E08_saidas_opa"
    v = json.loads((EV / theme / "verificacao.json").read_text("utf8"))
    if any(i["veredito"] in ("refutado", "insuficiente") and i["decisao_final"] != "manter" for i in v["itens"]):
        raise SystemExit("E08: item refutado ou insuficiente fora de 'manter'")
    rows, kept = [], []
    for i in v["itens"]:
        _, cvm, formation = i["id"].split("-", 2)
        key = dict(company_id=f"BR_CVM_{cvm}", formation_date=date.fromisoformat(formation))
        win = w.filter((pl.col("company_id") == key["company_id"]) & (pl.col("formation_date") == key["formation_date"]))
        if i["decisao_final"] == "incluir":
            x = i["valor_final"]
            if (x["company_id"], x["formation_date"]) != (key["company_id"], formation):
                raise SystemExit(f"E08: valor_final de outra janela em {i['id']}")
            dividend = f"; mais {x['provento_somado']} de proventos da janela" if x.get("provento_somado") else ""
            rows.append({**key, "entry": date.fromisoformat(x["entry"]), "exit": date.fromisoformat(x["exit"]), "entry_adjusted": float(x["entry_adjusted"]),
                         "exit_adjusted": float(x["exit_adjusted"]), "entry_volume": float(x["entry_volume"]), "exit_volume": None,
                         "entry_segment": None, "exit_segment": None, "return": float(x["exit_adjusted"]) / float(x["entry_adjusted"]) - 1,
                         "provider_symbol": x["provider_symbol"], "correction_type": "opa_cash_exit",
                         "evidence": f"E08 ({i['id']}, ramo {x['ramo']}): saída por OPA em dinheiro (leilão {x['leilao']}, liquidação {x['settlement_date']}); "
                                     f"entrada = fechamento bruto da B3, saída = preço pago em dinheiro{dividend}; verificação adversarial {i['veredito']}."})
        elif i["decisao_final"] == "suspender":
            if win.height != 1:
                raise SystemExit(f"E08: janela ausente para suspensão {i['id']}")
            x = win.row(0, named=True)
            rows.append({**key, "entry": x["entry"], "exit": x["exit"], "entry_adjusted": None, "exit_adjusted": None, "entry_volume": None, "exit_volume": None,
                         "entry_segment": None, "exit_segment": None, "return": None, "provider_symbol": x["provider_symbol"], "correction_type": "suspend",
                         "evidence": f"E08 ({i['id']}): {i['valor_final']['resumo']}. {i['motivo'][:400]}"})
        else:
            kept.append(dict(**key, motivo="E08: " + i["valor_final"].get("resumo", "manter")[:200]))
    return frame(rows), "E08", kept


def from_e03b(w):
    """Pending items of E03 decided with notices (E03b), only the verifier's b3_series/documental decisions; the values must equal
    correcoes.csv of the theme (the verifier confirmed all of them). 'remetida_E10' windows are left to E10."""
    theme = "E03b_pendencias_proventos"
    v = json.loads((EV / theme / "verificacao.json").read_text("utf8"))
    if any(i["veredito"] in ("refutado", "insuficiente") for i in v["itens"]):
        raise SystemExit("E03b: item refutado ou insuficiente")
    keep = {(i["valor_final"]["company_id"], i["valor_final"]["formation_date"]): i for i in v["itens"] if i["decisao_final"] in ("b3_series", "documental")}
    c = pl.read_csv(EV / theme / "correcoes.csv", infer_schema_length=0)
    c = c.filter(pl.struct("company_id", "formation_date").map_elements(lambda s: (s["company_id"], s["formation_date"]) in keep, return_dtype=pl.Boolean))
    if c.height != len(keep):
        raise SystemExit("E03b: correções verificadas fora de correcoes.csv")
    for r in c.iter_rows(named=True):
        f = keep[(r["company_id"], r["formation_date"])]
        if f["decisao_final"] != r["correction_type"] or abs(float(r["return"]) - f["valor_final"]["return"]) > 1e-9:
            raise SystemExit(f"E03b: valor do verificador difere de correcoes.csv em {r['company_id']} {r['formation_date']}")
    c = c.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date(),
                       *[pl.col(x).cast(pl.Float64) for x in ["entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "return"]],
                       *[pl.col(x).cast(pl.Float64).cast(pl.Int64) for x in ["entry_segment", "exit_segment"]],
                       (pl.col("evidence") + " Verificação adversarial: confirmado.").alias("evidence"))
    kept = [dict(company_id=i["id"] and r["company_id"], formation_date=date.fromisoformat(r["data_formacao"]),
                 motivo=f"E03b {i['decisao_final']}: {i['motivo'][:200]}")
            for i, r in zip(v["itens"], json.loads((EV / theme / "resultado.json").read_text("utf8"))["itens"])
            if i["decisao_final"] in ("manter", "remetida_E10") and i["id"] == r["id"]]
    if len(kept) != sum(i["decisao_final"] in ("manter", "remetida_E10") for i in v["itens"]):
        raise SystemExit("E03b: itens do verificador e do coletor fora de ordem")
    return c.select(OUT_COLUMNS).cast(SCHEMA), "E03b", kept


def from_fictor():
    """Atom/Fictor 2022-03-31: bonus issue of 0.1390451617 (ex 02/05/2022) not recorded by B3, documentary route with the verifier's
    value (raw-basis convention, as E02 and E03b)."""
    path = ROOT / "data/audits/formacao_v11_20261004/candidatos/fictor/verificacao.json"
    v = json.loads(path.read_text("utf8"))
    rows = []
    for i in v["itens"]:
        if i["veredito"] in ("refutado", "insuficiente") or i["decisao_final"] != "documental":
            raise SystemExit(f"Fictor: decisão inesperada em {i['id']}")
        x = i["valor_final"]
        rows.append(dict(company_id=x["company_id"], formation_date=date.fromisoformat(x["formation_date"]), entry=date.fromisoformat(x["entry"]),
                         exit=date.fromisoformat(x["exit"]), entry_adjusted=float(x["entry_adjusted"]), exit_adjusted=float(x["exit_adjusted"]),
                         entry_volume=float(x["entry_volume"]), exit_volume=float(x["exit_volume"]), entry_segment=None, exit_segment=None,
                         evidence="Fictor/Atom (E12; fictor/verificacao.json): bonificação de 0,1390451617 ON por ON com ex em 02/05/2022 (FRE 2022 v5, item 3.3; "
                                  "marca EDB e distribuição 104->105 na COTAHIST), sem evento na B3; saída = fechamento bruto × 1,1390451617 + dividendo de "
                                  "R$ 0,06898 por ação antiga (as bonificadas não recebem o dividendo da AGO); verificação adversarial: corrigido.",
                         **{"return": float(x["exit_adjusted"]) / float(x["entry_adjusted"]) - 1}, provider_symbol=x["provider_symbol"], correction_type="documental"))
    return frame(rows), "fictor"


E10_KEPT_BELOW_TOLERANCE = {("BR_CVM_021091", "2011-12-31"): "DXCO3: dividendo omitido pelo Yahoo com efeito de 0,004 pp (E03b), abaixo da tolerância das omissões do E03"}


def from_e10(w):
    """Subscriptions valued at the observed price of the rights (counterpoint 4), with the verifier's final decisions:
    'corrigir' -> documental with the verifier's values (symbols of the v11-a windows: GOLL54.B3, AZUL3.B3); 'suspender' ->
    suspend (confirmed; 'insuficiente' also suspends, by the closure criterion; the floor rule -- right closing at the minimum
    tick weighing more than 1 pp of the window, a censored price -- holds whether or not the provider adjusted); 'manter' stays."""
    theme = "E10_subscricoes_direitos"
    v = json.loads((EV / theme / "verificacao.json").read_text("utf8"))
    rows, kept = [], []
    for i in v["itens"]:
        cid, formation = i["id"].split("|")
        key = dict(company_id=cid, formation_date=date.fromisoformat(formation))
        win = w.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == key["formation_date"]))
        if i["decisao_final"] == "corrigir" and i["veredito"] in ("confirmado", "corrigido"):
            x = i["valor_final"]
            rows.append({**key, "entry": date.fromisoformat(x["entry"]), "exit": date.fromisoformat(x["exit"]), "entry_adjusted": float(x["entry_adjusted"]),
                         "exit_adjusted": float(x["exit_adjusted"]), "entry_volume": float(x["entry_volume"]), "exit_volume": float(x["exit_volume"]),
                         "entry_segment": None, "exit_segment": None, "return": float(x["exit_adjusted"]) / float(x["entry_adjusted"]) - 1,
                         "provider_symbol": x["provider_symbol"], "correction_type": "documental",
                         "evidence": f"E10 ({i['id']}): subscrição com direito negociado; saída = fechamento bruto × ações acumuladas + proventos da B3 + "
                                     f"{x.get('direitos_por_acao')} direito(s) {x.get('ticker_direito')} × fechamento observado {x.get('fechamento_direito')} "
                                     f"({x.get('data_fechamento_direito')}); verificação adversarial {i['veredito']}. {i['motivo'][:300]}"})
        elif i["decisao_final"] == "suspender":
            if win.height != 1:
                raise SystemExit(f"E10: janela ausente para suspensão {i['id']}")
            x = win.row(0, named=True)
            rows.append({**key, "entry": x["entry"], "exit": x["exit"], "entry_adjusted": None, "exit_adjusted": None, "entry_volume": None, "exit_volume": None,
                         "entry_segment": None, "exit_segment": None, "return": None, "provider_symbol": x["provider_symbol"], "correction_type": "suspend",
                         "evidence": f"E10 ({i['id']}, verificação {i['veredito']}): subscrição sem preço observado utilizável do direito"
                                     f"{' (fonte primária não obtida: critério de fechamento)' if i['veredito'] == 'insuficiente' else ''}. {i['motivo'][:400]}"})
        elif i["decisao_final"] == "manter" or i["veredito"] == "refutado":
            kept.append(dict(**key, motivo=f"E10 {i['decisao_final']} ({i['veredito']}): {i['motivo'][:200]}"))
        else:
            raise SystemExit(f"E10: decisão inesperada em {i['id']}: {i['veredito']} {i['decisao_final']}")
    for (cid, formation), reason in E10_KEPT_BELOW_TOLERANCE.items():
        kept.append(dict(company_id=cid, formation_date=date.fromisoformat(formation), motivo="E10/E03b manter: " + reason))
    return frame(rows), "E10", kept


def from_e09(w):
    """GOL and Azul (E09): windows the decision table suspends and that no other theme (E08, E10) decides."""
    d = pl.read_csv(EV / "E09_instrumentos_gol_azul/decisoes_formacoes.csv", infer_schema_length=0).filter(pl.col("decisao") == "suspender")
    decided = {tuple(i["id"].split("|")) for t in ["E10_subscricoes_direitos"] for i in json.loads((EV / t / "verificacao.json").read_text("utf8"))["itens"]}
    rows = []
    for x in d.iter_rows(named=True):
        if (x["company_id"], x["data_formacao"]) in decided:
            continue
        key = dict(company_id=x["company_id"], formation_date=date.fromisoformat(x["data_formacao"]))
        win = w.filter((pl.col("company_id") == key["company_id"]) & (pl.col("formation_date") == key["formation_date"])).row(0, named=True)
        rows.append({**key, "entry": win["entry"], "exit": win["exit"], "entry_adjusted": None, "exit_adjusted": None, "entry_volume": None, "exit_volume": None,
                     "entry_segment": None, "exit_segment": None, "return": None, "provider_symbol": win["provider_symbol"], "correction_type": "suspend",
                     "evidence": f"E09 (sucessões da GOL e da Azul): {x['motivo'][:500]}" if "motivo" in x else "E09: janela suspensa"})
    return frame(rows), "E09", []


def from_e16(w):
    """Windows new in the v11 formation (new companies or instruments chosen by the COTAHIST liquidity) with a Yahoo x B3 divergence
    above 1 pp, decided by the criteria of the v9 review, E03/E03b and E10, with the verifier's final values. Only the v11 milestone
    has these windows."""
    theme = "E16_janelas_novas_divergentes"
    path = EV / theme / "verificacao.json"
    if not path.exists():
        raise SystemExit("E16 sem verificacao.json")
    v = json.loads(path.read_text("utf8"))
    rows, kept = [], []
    for i in v["itens"]:
        cid, formation = i["id"].split("|")
        key = dict(company_id=cid, formation_date=date.fromisoformat(formation))
        x = i["valor_final"]
        if i["decisao_final"] in ("b3_series", "documental") and i["veredito"] in ("confirmado", "corrigido"):
            rows.append({**key, "entry": date.fromisoformat(x["entry"]), "exit": date.fromisoformat(x["exit"]), "entry_adjusted": float(x["entry_adjusted"]),
                         "exit_adjusted": float(x["exit_adjusted"]), "entry_volume": float(x["entry_volume"]), "exit_volume": float(x["exit_volume"]),
                         "entry_segment": None if x.get("entry_segment") is None else int(x["entry_segment"]),
                         "exit_segment": None if x.get("exit_segment") is None else int(x["exit_segment"]),
                         "return": float(x["exit_adjusted"]) / float(x["entry_adjusted"]) - 1, "provider_symbol": x["provider_symbol"],
                         "correction_type": i["decisao_final"], "evidence": f"E16 ({i['id']}, verificação {i['veredito']}): {i['motivo'][:500]}"})
        elif i["decisao_final"] == "suspender":
            win = w.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == key["formation_date"])).row(0, named=True)
            rows.append({**key, "entry": win["entry"], "exit": win["exit"], "entry_adjusted": None, "exit_adjusted": None, "entry_volume": None, "exit_volume": None,
                         "entry_segment": None, "exit_segment": None, "return": None, "provider_symbol": win["provider_symbol"], "correction_type": "suspend",
                         "evidence": f"E16 ({i['id']}, verificação {i['veredito']}): {i['motivo'][:500]}"})
        elif i["decisao_final"] == "manter":
            kept.append(dict(**key, motivo=f"E16 manter ({i['veredito']}): {i['motivo'][:200]}"))
        else:
            raise SystemExit(f"E16: decisão inesperada em {i['id']}: {i['veredito']} {i['decisao_final']}")
    return frame(rows), "E16", kept


def with_e15(table):
    """E15: primary sources (notices and statements) for CPFE3 2025-03-31, MEAL3 2018-12-31 and TAEE11 2014-06-30, already corrected by
    E03 with the same values; the evidence of those rows records them (the values must agree within 1e-6)."""
    r = pl.read_csv(EV / "E15_fontes_primarias/reconciliacao_retorno.csv", infer_schema_length=0)
    for x in r.iter_rows(named=True):
        hit = table.filter(pl.col("provider_symbol").str.starts_with(x["ticker"] + ".") & (pl.col("formation_date") == date.fromisoformat(x["data_formacao"])))
        if hit.height != 1 or abs(hit["return"][0] - float(x["retorno_serie_b3_auditoria_0410"])) > 1e-6 or x["reconcilia_1e-6"] != "true":
            raise SystemExit(f"E15: janela {x['ticker']} {x['data_formacao']} sem correção igual à reconciliação")
        note = f" Fonte primária (E15): provento de R$ {x['provento_documento']} por ação no documento da companhia; Yahoo + provento = série B3."
        table = table.with_columns(pl.when(pl.col("provider_symbol").str.starts_with(x["ticker"] + ".") & (pl.col("formation_date") == date.fromisoformat(x["data_formacao"])))
                                   .then(pl.col("evidence") + note).otherwise(pl.col("evidence")).alias("evidence"))
    return table


def main():
    global FORMATION
    marco = sys.argv[1] if len(sys.argv) > 1 else "v11a"
    FORMATION = FORMATIONS[marco]
    w = windows()
    parts, names, kept_all = [], [], []
    for builder in [from_v9, from_false_absences, from_e01, from_e03, from_e04, from_fictor]:
        f, name = builder(); parts.append(f.with_columns(pl.lit(name).alias("_fonte"))); names.append(name)
    for builder in [from_e02, from_e03b, from_e08, from_e10, from_e09] + ([from_e16] if marco == "v11" else []):
        f, name, kept = builder(w); parts.append(f.with_columns(pl.lit(name).alias("_fonte"))); kept_all += [dict(k, fonte=name) for k in kept]
    table = with_e15(pl.concat(parts))
    # Concordant suspensions of the same window by two themes (e.g. LUPA3 2014-06-30 in E04 and E10): the first source stays.
    agree = table.filter(table.select(KEY).is_duplicated()).group_by(KEY).agg(pl.col("correction_type").unique().alias("_t"), pl.col("_fonte").alias("_f"))
    agree = agree.filter(pl.col("_t").list.len().eq(1) & pl.col("_t").list.first().eq("suspend"))
    if agree.height:
        print("suspensões concordantes (fica a primeira fonte):", agree.select(KEY + ["_f"]).rows())
        first = table.with_row_index("_i").join(agree.select(KEY), on=KEY, how="semi").group_by(KEY).agg(pl.col("_i").min())["_i"]
        table = table.with_row_index("_i").filter(~pl.struct(KEY).is_in(agree.select(KEY).to_struct().implode()) | pl.col("_i").is_in(first.implode())).drop("_i")
    dup = table.filter(table.select(KEY).is_duplicated())
    if dup.height:
        raise SystemExit(f"janela com mais de uma correção: {dup.select(KEY + ['_fonte']).rows()}")
    missing = table.join(w.select(KEY), on=KEY, how="anti")
    outside = missing.filter(~pl.col("company_id").is_in(w["company_id"].unique().implode()))
    if marco == "v11a" and outside.height:  # companies only in the v11 panel (e.g. Atom/Fictor): applied in the v11 formation
        print("fora do painel do marco v11a:", outside.select(KEY + ["_fonte"]).rows())
        table, missing = table.join(outside.select(KEY), on=KEY, how="anti"), missing.join(outside.select(KEY), on=KEY, how="anti")
    if missing.height:
        raise SystemExit(f"correção sem janela na formação do marco {marco}: {missing.select(KEY + ['_fonte']).rows()}")
    registry = table.join(w.select(KEY + [pl.col("return_yahoo_adj").alias("return_original")]), on=KEY, how="left").select(
        KEY + ["_fonte", "correction_type", "return_original", "return", "evidence"]).rename({"_fonte": "fonte", "return": "return_proposto"})
    registry = pl.concat([registry, pl.DataFrame(kept_all).with_columns(pl.lit("mantido").alias("correction_type"))] if kept_all else [registry],
                         how="diagonal_relaxed").sort(KEY)
    suffix = "_v11a" if marco == "v11a" else "_v11"
    table.drop("_fonte").sort(KEY).write_parquet(O / f"correcoes{suffix}.parquet")
    registry.write_csv(O / f"decisoes_retorno{suffix}.csv")
    print(table.group_by("_fonte", "correction_type").len().sort("_fonte").to_pandas().to_string())
    print("não aplicados pelo veredito:", LOG)


if __name__ == "__main__":
    main()
