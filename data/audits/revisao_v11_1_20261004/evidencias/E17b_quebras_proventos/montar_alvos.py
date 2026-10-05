"""E17b, passo 1: janelas do grupo "dinheiro" da triagem v11.1 e os eventos de cada uma (somente leitura fora desta pasta).

Janelas: data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv com grupo = "dinheiro" (30 janelas, 8 companhias): a série
de retorno total da B3 quebra (break_reason = unrecorded_cash_event) porque a COTAHIST muda o número de distribuição num pregão
com marca ex de dinheiro (D, J ou R) e nenhum provento da B3 está ligado a esse pregão.

Para cada janela, os eventos de (entrada, saída]:
  - quebra: pregão com break_reason = unrecorded_cash_event (data ex = o pregão; data com = o pregão anterior negociado do papel);
  - dinheiro_b3: provento em dinheiro da B3 ligado à série (eventos_vinculados das três séries), com o valor e a data com da B3;
  - acoes_b3: evento em ações da B3 ligado à série (bonificação, desdobramento), com a razão.
Cada evento traz a barra da COTAHIST à vista v11 (fechamento bruto, quantidade, marca ex em share_spec, número de distribuição) no
pregão ex e no pregão anterior, e os registros brutos da B3 (eventos_b3_*) do mesmo código com a mesma data com, inclusive os
repetidos (a série soma uma vez os registros iguais).

Saídas (nesta pasta): tmp/janelas.parquet, tmp/eventos.parquet e alvos.csv.
Uso (da raiz, P314): python data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/montar_alvos.py
"""
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
TMP = PASTA / "tmp"
KEY = ["company_id", "formation_date"]
TRIAGEM = ROOT / "data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv"
SERIES = ["data/research/serie_b3_20261002", "data/research/serie_b3_recuperadas_20261003", "data/research/serie_b3_v11_20261004"]
EVENTOS = ["data/research/eventos_b3_20261002", "data/research/eventos_b3_recuperadas_20261003", "data/research/eventos_b3_v11_20261004"]
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
FORMACAO = ROOT / "data/audits/formacao_v11_20261004/resultado/retornos_formacao.parquet"


def cotahist(tickers, anos):
    return (pl.concat([pl.read_parquet(VISTA / f"COTAHIST_VISTA_{a}.parquet",
                                       columns=["date", "ticker", "market_type_code", "share_spec", "dist_number", "close_per_unit", "quantity",
                                                "isin", "source_file", "source_line", "bdi_code"]) for a in sorted(anos)])
            .filter(pl.col("ticker").is_in(tickers) & (pl.col("market_type_code") == "010"))
            .with_columns(pl.col("date").str.to_date()).sort("ticker", "date"))


def main():
    TMP.mkdir(exist_ok=True)
    t = (pl.read_csv(TRIAGEM, infer_schema_length=0).filter(pl.col("grupo") == "dinheiro")
         .with_columns(pl.col("entry", "exit").str.to_date()))
    if t.height != 30:
        raise ValueError(f"esperadas 30 janelas do grupo dinheiro, há {t.height}")
    f = pl.read_parquet(FORMACAO, columns=KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "return_status", "return_correction_type"]) \
        .with_columns(pl.col("formation_date").cast(pl.String))
    j = t.join(f, on=KEY, how="left", suffix="_formacao")
    if not (j["provider_symbol"] == j["provider_symbol_formacao"]).all() or not (j["entry"] == j["entry_formacao"]).all() \
            or not (j["exit"] == j["exit_formacao"]).all():
        raise ValueError("triagem diferente da formação v11")
    if j["return_correction_type"].is_not_null().any():
        raise ValueError("janela já corrigida na formação v11")
    if ((j["return_yahoo_adj"].cast(pl.Float64) - j["return_yahoo_adj_formacao"]).abs() > 1e-12).any():
        raise ValueError("retorno do provedor da triagem diferente do da formação v11")
    j = j.with_columns(pl.col("return_yahoo_adj_formacao").alias("return_yahoo_adj"))
    syms = j["b3_symbol"].unique().to_list()
    serie = pl.concat([pl.read_parquet(ROOT / s / "series_b3.parquet").filter(pl.col("provider_symbol").is_in(syms))
                       .with_columns(pl.lit(s).alias("serie_origem")) for s in SERIES], how="diagonal_relaxed").unique(["provider_symbol", "date"], keep="first")
    vinc = pl.concat([pl.read_parquet(ROOT / s / "eventos_vinculados.parquet").filter(pl.col("provider_symbol").is_in(syms)) for s in SERIES],
                     how="diagonal_relaxed").unique()
    anos = {d.year for d in j["entry"].to_list()} | {d.year for d in j["exit"].to_list()} | {d.year - 1 for d in j["entry"].to_list()}
    cot = cotahist(j["ticker"].unique().to_list(), anos).with_columns(
        pl.col("date").shift(1).over("ticker").alias("prev_date"), pl.col("close_per_unit").shift(1).over("ticker").alias("prev_close"),
        pl.col("dist_number").shift(1).over("ticker").alias("prev_dist"), pl.col("share_spec").shift(1).over("ticker").alias("prev_spec"))
    brutos_c = pl.concat([pl.read_parquet(ROOT / e / "eventos_dinheiro.parquet").with_columns(pl.lit(e).alias("coleta")) for e in EVENTOS]) \
        .with_columns(pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y", strict=False).alias("com_date"))
    brutos_a = pl.concat([pl.read_parquet(ROOT / e / "eventos_acoes.parquet").with_columns(pl.lit(e).alias("coleta")) for e in EVENTOS]) \
        .with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("com_date"))
    janelas, eventos = [], []
    for w in j.iter_rows(named=True):
        s = serie.filter((pl.col("provider_symbol") == w["b3_symbol"]) & (pl.col("date") > w["entry"]) & (pl.col("date") <= w["exit"])).sort("date")
        ev = []
        for r in s.filter(pl.col("break_reason") == "unrecorded_cash_event").iter_rows(named=True):
            ev.append(dict(tipo="quebra", data_ex=r["date"], valor_b3=None, razao_b3=None, rotulo_b3=r["events"], marcas=r["ex_marks"]))
        v = vinc.filter((pl.col("provider_symbol") == w["b3_symbol"]) & (pl.col("date") > w["entry"]) & (pl.col("date") <= w["exit"]))
        for r in v.sort("date", "kind").iter_rows(named=True):
            ev.append(dict(tipo="dinheiro_b3" if r["kind"] == "cash" else "acoes_b3", data_ex=r["date"], com_b3=r["com_date"],
                           valor_b3=r["value_per_old_share"], razao_b3=r["share_ratio"], rotulo_b3=r["label"], marcas=None))
        code = w["ticker"][:4]
        for e in ev:
            c = cot.filter((pl.col("ticker") == w["ticker"]) & (pl.col("date") == e["data_ex"]))
            if c.height != 1:
                raise ValueError(f"COTAHIST sem barra única para {w['ticker']} em {e['data_ex']}")
            c = c.row(0, named=True)
            com = c["prev_date"]
            rc = brutos_c.filter((pl.col("code") == code) & (pl.col("com_date") >= com) & (pl.col("com_date") < e["data_ex"]))
            ra = brutos_a.filter((pl.col("code") == code) & (pl.col("com_date") >= com) & (pl.col("com_date") < e["data_ex"]))
            eventos.append(dict(company_id=w["company_id"], formation_date=w["formation_date"], ticker=w["ticker"], b3_symbol=w["b3_symbol"],
                                tipo=e["tipo"], data_ex=e["data_ex"], data_com_cotahist=com, com_b3=e.get("com_b3"), valor_b3=e["valor_b3"],
                                razao_b3=e["razao_b3"], rotulo_b3=e["rotulo_b3"], marca_ex=c["share_spec"], marca_ex_anterior=c["prev_spec"],
                                dist_anterior=c["prev_dist"], dist=c["dist_number"], fechamento_pre_ex=c["prev_close"], fechamento_ex=c["close_per_unit"],
                                quantidade_ex=c["quantity"], cotahist_fonte=f"{c['source_file']} linha {c['source_line']}",
                                registros_b3_dinheiro=" | ".join(f"{x['typeStock']} {x['corporateAction']} {x['valueCash']} com {x['lastDatePriorEx']} aprov. {x['dateApproval']}"
                                                                 for x in rc.sort("typeStock", "corporateAction", "valueCash").iter_rows(named=True)) or None,
                                registros_b3_acoes=" | ".join(f"{x['isinCode']} {x['label']} {x['factor']} com {x['lastDatePrior']} aprov. {x['approvedOn']}"
                                                              for x in ra.sort("isinCode").iter_rows(named=True)) or None))
        e0 = cot.filter((pl.col("ticker") == w["ticker"]) & (pl.col("date") == w["entry"]))
        e1 = cot.filter((pl.col("ticker") == w["ticker"]) & (pl.col("date") == w["exit"]))
        seg = lambda d: serie.filter((pl.col("provider_symbol") == w["b3_symbol"]) & (pl.col("date") <= d)).sort("date").tail(1)["adjustment_segment"].item()
        janelas.append(dict(company_id=w["company_id"], formation_date=w["formation_date"], ticker=w["ticker"], provider_symbol=w["provider_symbol"],
                            b3_symbol=w["b3_symbol"], company_name=w["company_name"], entry=w["entry"], exit=w["exit"], return_yahoo=w["return_yahoo_adj"],
                            datas_quebra=w["datas_quebra"], marcas_ex=w["marcas_ex"], eventos_b3=w["eventos_b3"],
                            entrada_fechamento=e0["close_per_unit"].item() if e0.height == 1 else None, entrada_quantidade=e0["quantity"].item() if e0.height == 1 else None,
                            entrada_fonte=f"{e0['source_file'].item()} linha {e0['source_line'].item()}" if e0.height == 1 else None,
                            saida_fechamento=e1["close_per_unit"].item() if e1.height == 1 else None, saida_quantidade=e1["quantity"].item() if e1.height == 1 else None,
                            saida_fonte=f"{e1['source_file'].item()} linha {e1['source_line'].item()}" if e1.height == 1 else None,
                            entrada_segmento=seg(w["entry"]), saida_segmento=seg(w["exit"]), eventos=len(ev)))
    J = pl.DataFrame(janelas, infer_schema_length=None).sort(KEY)
    E = pl.DataFrame(eventos, infer_schema_length=None).sort(KEY + ["data_ex", "tipo"])
    J.write_parquet(TMP / "janelas.parquet")
    E.write_parquet(TMP / "eventos.parquet")
    E.with_columns(pl.col("data_ex", "data_com_cotahist", "com_b3").cast(pl.String)).write_csv(PASTA / "alvos.csv")
    with pl.Config(tbl_rows=80, tbl_width_chars=260, fmt_str_lengths=40):
        print(E.select("ticker", "formation_date", "tipo", "data_ex", "data_com_cotahist", "valor_b3", "razao_b3", "marca_ex", "dist_anterior", "dist"))
    print(J.height, "janelas;", E.height, "eventos;", E.group_by("tipo").len().rows())


if __name__ == "__main__":
    main()
