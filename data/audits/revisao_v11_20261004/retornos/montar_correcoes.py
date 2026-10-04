"""v11: tabela única das correções de retorno (inputs.return_corrections da formação v11) e o registro de cada decisão.

Executar da raiz: python data/audits/revisao_v11_20261004/retornos/montar_correcoes.py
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
  E08 saídas por OPA em dinheiro -> opa_cash_exit;
  E10 subscrições com direitos negociados -> documental.
Uma janela só pode ter uma correção; conflito entre fontes é erro, salvo as precedências explícitas em PRECEDENCIA.
Saídas: correcoes_v11.parquet (esquema de apply_return_corrections com correction_type e provider_symbol) e
decisoes_retorno_v11.csv (todas as janelas tratadas, inclusive as mantidas, com fonte, tipo, retorno original e proposto).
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
FORMATION = ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes"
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


def main():
    w = windows()
    parts, names, kept_all = [], [], []
    for builder in [from_v9, from_false_absences, from_e01]:
        f, name = builder(); parts.append(f.with_columns(pl.lit(name).alias("_fonte"))); names.append(name)
    f, name, kept = from_e02(w); parts.append(f.with_columns(pl.lit(name).alias("_fonte"))); kept_all += [dict(k, fonte=name) for k in kept]
    table = pl.concat(parts)
    dup = table.filter(table.select(KEY).is_duplicated())
    if dup.height:
        raise SystemExit(f"janela com mais de uma correção: {dup.select(KEY + ['_fonte']).rows()}")
    missing = table.join(w.select(KEY), on=KEY, how="anti")
    if missing.height:
        raise SystemExit(f"correção sem janela na formação v9: {missing.select(KEY + ['_fonte']).rows()}")
    registry = table.join(w.select(KEY + [pl.col("return_yahoo_adj").alias("return_original")]), on=KEY, how="left").select(
        KEY + ["_fonte", "correction_type", "return_original", "return", "evidence"]).rename({"_fonte": "fonte", "return": "return_proposto"})
    registry = pl.concat([registry, pl.DataFrame(kept_all).with_columns(pl.lit("mantido").alias("correction_type"))] if kept_all else [registry],
                         how="diagonal_relaxed").sort(KEY)
    table.drop("_fonte").sort(KEY).write_parquet(O / "correcoes_v11.parquet")
    registry.write_csv(O / "decisoes_retorno_v11.csv")
    print(table.group_by("_fonte", "correction_type").len().sort("_fonte").to_pandas().to_string())
    print("não aplicados pelo veredito:", LOG)


if __name__ == "__main__":
    main()
