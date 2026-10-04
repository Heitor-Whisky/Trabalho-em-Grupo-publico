"""E04 - verificação mecânica dos 10 casos e montagem das tabelas de saída (somente leitura dos insumos).

Uso (da raiz do projeto):
    python data/audits/revisao_v11_20261004/evidencias/E04_inconclusivos_parciais_lupa/verificar.py

Grava só nesta pasta:
- verificacao_dia_ex.csv: por dia ex, o provento do documento (aviso/fato/ata, textos/), o que a série B3 aplicou,
  o que o Yahoo aplicou (fração e valor implícito) e a barra da véspera no Yahoo contra a COTAHIST;
- verificacao_dias_divergentes.csv: pregões da janela em que o retorno diário do Yahoo difere do da série B3 (|gap| > 1e-4);
- correcoes.csv / correcoes.parquet: as janelas corrigidas para a série B3 (valores lidos de janelas_comparadas.parquet);
- lupa3_cenarios.csv e lupa3_barras.csv: LUPA3 30/06/2014 (subscrição de 23/07/2014) sob cada leitura do direito.

Fórmulas: fator do Yahoo f = adjusted_close / close; fração aplicada no dia ex = 1 - f_véspera / f_ex.
Escala do Yahoo para a COTAHIST no dia ex: k = close_yahoo_ex / close_cotahist_ex (o Yahoo ajusta desdobramentos no close).
Valor implícito do Yahoo em R$ por ação (base do dia ex) = fração × close_yahoo_véspera / k.
"""
from __future__ import annotations

import math
import re
from datetime import date, timedelta
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
TEXTOS = PASTA / "textos"
J = "data/audits/revisao_v9_20261003/retornos/janelas_comparadas.parquet"
YAHOO = "data/research/precos_yahoo_20261003/precos.parquet"
SERIES = ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
CASH = ["data/research/eventos_b3_20261002/eventos_dinheiro.parquet", "data/research/eventos_b3_recuperadas_20261003/eventos_dinheiro.parquet"]
COT = "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet"
E03 = "data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/omissoes.csv"

# Valores por ação lidos nos documentos (o script confere que cada string está no texto extraído do documento).
# base: razão de ações no dia ex (TPIS3: grupamento 4:1 com a mesma data com; o provento é por ação antiga).
CASOS = [
    dict(id="E04-01", ticker="BRAP3", cid="BR_CVM_018724", fd="2014-03-31", grupo="inconclusivo", decisao="corrigir",
         ex=[dict(ex="2014-04-29", doc="BRAP3_2014_2014-04-28_Fato_Relevan__Pagamento_de_dividendos_e_juro_0.txt",
                  comp=[("JCP", "0,330422717"), ("dividendo", "0,419240612")], base=1.0)]),
    dict(id="E04-02", ticker="BRAP3", cid="BR_CVM_018724", fd="2020-09-30", grupo="inconclusivo", decisao="corrigir",
         ex=[dict(ex="2020-11-12", doc="BRAP3_2020_2020-11-11_Aviso_aos_Ac_Outros_aviso_Aprovar_proposta_da_Diretoria_0.txt",
                  comp=[("dividendo", "1,038798995"), ("JCP", "0,782471970")], base=1.0)]),
    dict(id="E04-03", ticker="CSNA3", cid="BR_CVM_004030", fd="2013-09-30", grupo="inconclusivo", decisao="corrigir",
         ex=[dict(ex="2013-11-14", doc="CSNA3_2013_2013-11-13_Aviso_aos_Ac_Outros_aviso_Pagamento_de_Dividendos_Interm_0.txt",
                  comp=[("dividendo", "0,27435405"), ("JCP", "0,06858851")], base=1.0)]),
    dict(id="E04-04", ticker="VLID3", cid="BR_CVM_020028", fd="2024-12-31", grupo="inconclusivo", decisao="manter",
         ex=[dict(ex="2025-03-14", doc="VLID3_2025_2025-03-13_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.txt",
                  comp=[("JCP total (4 parcelas iguais de 0,39387731000, todas aos acionistas de 13/03/2025)", "1,57550924000")],
                  base=1.0, confere_tambem=["0,39387731000", "13 de março de 2025"])]),
    dict(id="E04-05", ticker="TPIS3", cid="BR_CVM_019330", fd="2023-03-31", grupo="inconclusivo", decisao="corrigir",
         ex=[dict(ex="2023-04-28", doc="TPIS3_2023_2023-04-27_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.txt",
                  comp=[("dividendo por ação antes do grupamento 4:1", "0,0458966269653469")], base=0.25,
                  confere_tambem_doc={"TPIS3_2023_2023-04-27_Assembleia_AGO_E_Deliberar_a_manutenção_do_func_0.txt":
                                      ["176.000.000", "44.000.000", "7.963.367,68"]})]),
    dict(id="E04-06", ticker="LEVE3", cid="BR_CVM_008575", fd="2014-03-31", grupo="omissao_parcial", decisao="corrigir",
         ex=[dict(ex="2014-04-24", doc="LEVE3_2014_2014-04-23_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.txt",
                  comp=[("dividendo", "0,6984873955"), ("JCP", "0,1253789352")], base=1.0)]),
    dict(id="E04-07", ticker="CYRE3", cid="BR_CVM_014460", fd="2015-03-31", grupo="omissao_parcial", decisao="corrigir",
         ex=[dict(ex="2015-04-29", doc="CYRE3_2015_2015-04-28_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.txt",
                  comp=[("dividendo", "0,414990696")], base=1.0)]),
    dict(id="E04-08", ticker="GRND3", cid="BR_CVM_019615", fd="2017-03-31", grupo="omissao_parcial", decisao="corrigir",
         ex=[dict(ex="2017-04-13", doc="GRND3_2017_2017-04-10_Aviso_aos_Ac_Outros_aviso_Dividendos_Juros_sobre_Capital_0.txt",
                  comp=[("JCP", "0,432306667"), ("dividendo", "0,061832683")], base=1.0),
             dict(ex="2017-05-03", doc="GRND3_2017_2017-04-27_Aviso_aos_Ac_Outros_aviso_1_distribuição_antecipada_de_p_0.txt",
                  comp=[("JCP", "0,099763077"), ("dividendo", "0,229714663")], base=1.0)]),
    dict(id="E04-09", ticker="HBOR3", cid="BR_CVM_020877", fd="2025-12-31", grupo="omissao_parcial", decisao="corrigir",
         ex=[dict(ex="2026-01-06", doc="HBOR3_2025_2025-12-30_Fato_Relevan__Distribuição_de_Dividendos_0.txt",
                  comp=[("dividendo total (0,01884039452 do lucro do exercício + 0,1130423671 da reserva)", "0,13188276162")],
                  base=1.0, confere_tambem=["0,01884039452", "0,1130423671"])]),
]
TOL = 5e-4  # tolerância na fração do fechamento (0,05 pp)


def num(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


def texto(nome: str) -> str:
    return re.sub(r"\s+", " ", (TEXTOS / nome).read_text(encoding="utf-8"))


def cot_bar(ticker: str, d: date) -> dict | None:
    x = (pl.scan_parquet(COT.format(d.year)).filter((pl.col("ticker") == ticker) & (pl.col("date") == str(d)))
         .select("date", "bdi_code", "close_raw", "quantity", "trades_count", "low").collect())
    return x.row(0, named=True) if x.height else None


def cot_prev(ticker: str, d: date) -> dict:
    anos = sorted({d.year, (d - timedelta(days=15)).year})
    x = pl.concat([pl.scan_parquet(COT.format(a)).filter((pl.col("ticker") == ticker) & (pl.col("date") < str(d))
                                                          & (pl.col("date") >= str(d - timedelta(days=15))))
                   .select("date", "bdi_code", "close_raw", "quantity", "low").collect() for a in anos]).sort("date")
    return x.row(-1, named=True)


def yahoo(symbol: str, a: date, b: date) -> pl.DataFrame:
    return (pl.scan_parquet(YAHOO).filter((pl.col("provider_symbol") == symbol) & pl.col("date").is_between(a, b))
            .select("date", "close", "adjusted_close", "volume").collect().sort("date"))


def serie(symbol: str, a: date, b: date) -> pl.DataFrame:
    for p in SERIES:
        s = pl.scan_parquet(p).filter((pl.col("provider_symbol") == symbol) & pl.col("date").is_between(a, b)).collect()
        if s.height:
            return s.sort("date")
    return pl.DataFrame()


def janela(cid: str, fd: str) -> dict:
    w = pl.scan_parquet(J).filter((pl.col("company_id") == cid) & (pl.col("formation_date") == date.fromisoformat(fd))).collect()
    assert w.height == 1, (cid, fd)
    return w.row(0, named=True)


def registros_b3(code: str, com: str) -> tuple[int, float, float]:
    """n de registros, soma dos valores (com repetições) e soma das frações publicadas (corporateActionPrice) na data com."""
    n, soma, frac = 0, 0.0, 0.0
    for p in CASH:
        c = pl.scan_parquet(p).filter((pl.col("code") == code) & (pl.col("lastDatePriorEx") == com)).collect()
        for r in c.iter_rows(named=True):
            if r["typeStock"] != "ON":
                continue
            n += 1
            soma += num(r["valueCash"])
            frac += num(r["corporateActionPrice"]) / 100
        if n:
            break
    return n, soma, frac


def verificar_dia_ex() -> pl.DataFrame:
    linhas = []
    for c in CASOS:
        w = janela(c["cid"], c["fd"])
        for e in c["ex"]:
            t = texto(e["doc"])
            for _, v in e["comp"]:
                assert v in t, (c["id"], v, e["doc"])
            for v in e.get("confere_tambem", []):
                assert v in t, (c["id"], v, e["doc"])
            for nome, vs in e.get("confere_tambem_doc", {}).items():
                tt = texto(nome)
                for v in vs:
                    assert v in tt, (c["id"], v, nome)
            dex = date.fromisoformat(e["ex"])
            ant = cot_prev(c["ticker"], dex)
            bex = cot_bar(c["ticker"], dex)
            y = yahoo(c["ticker"] + ".SA", dex - timedelta(days=15), dex)
            ya, yb = y.row(-2, named=True), y.row(-1, named=True)
            assert yb["date"] == dex and str(ya["date"]) == ant["date"], (c["id"], ya["date"], ant["date"])
            frac_y = 1 - (ya["adjusted_close"] / ya["close"]) / (yb["adjusted_close"] / yb["close"])
            k = yb["close"] / bex["close_raw"]
            base = e["base"]
            cprev_cot_base = ant["close_raw"] / base  # véspera na base de ações do dia ex
            cprev_y_base = ya["close"] / k
            d_doc = sum(num(v) for _, v in e["comp"])
            d_doc_base = d_doc / base
            frac_doc = d_doc / ant["close_raw"]
            s = serie(c["ticker"] + ".B3", dex, dex).row(0, named=True)
            frac_b3 = s["cash_per_share"] / ant["close_raw"]
            com = date.fromisoformat(ant["date"]).strftime("%d/%m/%Y")
            n_reg, soma_reg, frac_pub = registros_b3(c["ticker"][:4], com)
            d_y_base = frac_y * cprev_y_base
            linhas.append(dict(
                id=c["id"], ticker=c["ticker"], company_id=c["cid"], formation_date=c["fd"], grupo=c["grupo"], dia_ex=e["ex"],
                data_com=ant["date"], documento=f"textos/{e['doc']}", componentes_documento=" + ".join(f"{k_} {v}" for k_, v in e["comp"]),
                provento_documento=d_doc, base_acoes_dia_ex=base, provento_documento_base_dia_ex=d_doc_base,
                fech_vespera_cotahist=ant["close_raw"], minima_vespera_cotahist=ant["low"], fech_ex_cotahist=bex["close_raw"],
                bdi_ex=bex["bdi_code"], fracao_documento=frac_doc,
                b3_registros=n_reg, b3_soma_registros=soma_reg, b3_fracao_publicada_soma=frac_pub,
                b3_serie_provento=s["cash_per_share"], b3_serie_fracao=frac_b3,
                yahoo_fracao=frac_y, yahoo_provento_implicito_base_dia_ex=d_y_base,
                yahoo_razao_sobre_documento=d_y_base / d_doc_base,
                yahoo_fech_vespera_base_dia_ex=cprev_y_base, yahoo_vespera_confere_cotahist=abs(cprev_y_base / cprev_cot_base - 1) < 1e-3,
                serie_b3_confere_documento=abs(frac_b3 - frac_doc) < TOL, yahoo_confere_documento=abs(frac_y - frac_doc) < TOL,
            ))
    return pl.DataFrame(linhas)


def dias_divergentes() -> tuple[pl.DataFrame, pl.DataFrame]:
    linhas, resumo = [], []
    for c in CASOS:
        w = janela(c["cid"], c["fd"])
        y = yahoo(c["ticker"] + ".SA", w["entry"], w["exit"]).select("date", pl.col("adjusted_close").alias("y"), pl.col("volume").alias("vol_y"))
        s = serie(c["ticker"] + ".B3", w["entry"], w["exit"]).select("date", pl.col("adjusted_close").alias("b"), "close_raw", "adjustment_segment",
                                                                      "events", "ex_marks")
        so_b3 = s.join(y, on="date", how="anti")["date"].cast(pl.String).to_list()  # pregões sem barra no Yahoo (ex.: 20/11/2020)
        so_y = y.join(s, on="date", how="anti")["date"].cast(pl.String).to_list()
        j = y.join(s, on="date", how="inner").sort("date")  # retornos entre pregões comuns; entrada e saída estão nas duas fontes
        assert j["date"][0] == w["entry"] and j["date"][-1] == w["exit"], c["id"]
        j = j.with_columns((pl.col("y") / pl.col("y").shift(1)).log().alias("ly"), (pl.col("b") / pl.col("b").shift(1)).log().alias("lb"))
        j = j.with_columns((pl.col("ly") - pl.col("lb")).alias("gap"))
        gap_total = math.log((1 + w["return_yahoo_adj"]) / (1 + w["b3_return"]))
        assert abs(j["gap"].sum() - gap_total) < 1e-6, c["id"]
        d = j.filter(pl.col("gap").abs() > 1e-4)
        for r in d.iter_rows(named=True):
            linhas.append(dict(id=c["id"], ticker=c["ticker"], formation_date=c["fd"], date=str(r["date"]), close_cotahist=r["close_raw"],
                               ret_log_yahoo=r["ly"], ret_log_b3=r["lb"], gap_log=r["gap"], eventos_b3=r["events"], marcas_ex=r["ex_marks"]))
        resumo.append(dict(id=c["id"], ticker=c["ticker"], formation_date=c["fd"], entry=str(w["entry"]), exit=str(w["exit"]), pregoes=j.height,
                           pregoes_so_na_b3=";".join(so_b3), pregoes_so_no_yahoo=";".join(so_y), dias_divergentes=d.height, gap_log_janela=gap_total, soma_gaps_dias_divergentes=d["gap"].sum(),
                           retorno_yahoo=w["return_yahoo_adj"], retorno_b3=w["b3_return"]))
    return pl.DataFrame(linhas), pl.DataFrame(resumo)


def br(v: float, nd: int) -> str:
    """Número com vírgula decimal (padrão dos textos de evidência do projeto)."""
    return f"{v:.{nd}f}".replace(".", ",")


def correcoes(ex: pl.DataFrame, div: pl.DataFrame) -> pl.DataFrame:
    e03 = pl.read_csv(E03, infer_schema_length=0)
    linhas = []
    for c in CASOS:
        if c["decisao"] != "corrigir":
            continue
        w = janela(c["cid"], c["fd"])
        assert w["b3_entry_segment"] == w["b3_exit_segment"], c["id"]
        assert w["b3_entry_volume"] > 0 and w["b3_exit_volume"] > 0, c["id"]
        assert w["situacao_b3"] == "comparavel", c["id"]
        ret = w["b3_exit_adjusted"] / w["b3_entry_adjusted"] - 1
        assert abs(ret - w["b3_return"]) < 1e-9, c["id"]
        x = ex.filter(pl.col("id") == c["id"])
        assert x["serie_b3_confere_documento"].all() and not x["yahoo_confere_documento"].all(), c["id"]
        if c["grupo"] == "omissao_parcial":  # E03 adiou estas 4 linhas para o E04 (sobreposicao); os valores têm de bater
            o = e03.filter((pl.col("company_id") == c["cid"]) & (pl.col("formation_date") == c["fd"])).row(0, named=True)
            assert o["sobreposicao"] == "E04_inconclusivos_parciais_lupa"
            assert abs(float(o["entry_adjusted_b3"]) - w["b3_entry_adjusted"]) < 1e-9 and abs(float(o["exit_adjusted_b3"]) - w["b3_exit_adjusted"]) < 1e-9
            assert int(o["entry_volume_b3"]) == w["b3_entry_volume"] and int(o["exit_volume_b3"]) == w["b3_exit_volume"]
            assert int(o["entry_segment"]) == w["b3_entry_segment"] and int(o["exit_segment"]) == w["b3_exit_segment"]
        partes = []
        for r in x.iter_rows(named=True):
            base = "" if r["base_acoes_dia_ex"] == 1 else (f" (por ação antiga; R$ {br(r['provento_documento_base_dia_ex'], 6)} por ação depois do grupamento "
                                                            f"com a mesma data com)")
            partes.append(
                f"{r['dia_ex']}: documento {r['documento']} dá {r['componentes_documento']} = R$ {br(r['provento_documento'], 10)} por ação{base} "
                f"(data com {r['data_com']}; {br(100 * r['fracao_documento'], 2)}% do fechamento de R$ {br(r['fech_vespera_cotahist'], 2)} na COTAHIST); "
                f"a série B3 aplica R$ {br(r['b3_serie_provento'], 10)} ({br(100 * r['b3_serie_fracao'], 2)}%, confere); o Yahoo aplica "
                f"{br(100 * r['yahoo_fracao'], 2)}% (R$ {br(r['yahoo_provento_implicito_base_dia_ex'], 4)} por ação na base do dia ex, "
                f"{br(r['yahoo_razao_sobre_documento'], 2)} vez(es) o documento"
                + (", confere)" if r["yahoo_confere_documento"] else ")")
                + ("" if r["yahoo_vespera_confere_cotahist"] else
                   f"; barra da véspera no Yahoo com fechamento R$ {br(r['yahoo_fech_vespera_base_dia_ex'], 2)} contra "
                   f"R$ {br(r['fech_vespera_cotahist'] / r['base_acoes_dia_ex'], 2)} na COTAHIST (mínima do dia R$ {br(r['minima_vespera_cotahist'], 2)})"))
        dias_ev = set(x["dia_ex"].to_list()) | {d for d in x["data_com"].to_list() if not x.filter(pl.col("data_com") == d)["yahoo_vespera_confere_cotahist"].all()}
        fora = div.filter((pl.col("id") == c["id"]) & ~pl.col("date").is_in(list(dias_ev)))
        txt_fora = ("nenhum outro pregão da janela diverge" if fora.height == 0 else
                    f"fora desses dias, {fora.height} pregões divergem por barras do Yahoo diferentes da COTAHIST, em pares que se anulam "
                    f"(soma {fora['gap_log'].sum():.1e} em log)")
        ev = (f"Provento confirmado em fonte primária (RAD/CVM, sha256 em fontes.json): " + " | ".join(partes)
              + f". Retorno pela série B3 do papel no segmento {w['b3_entry_segment']}: {br(100 * ret, 4)}% (Yahoo {br(100 * w['return_yahoo_adj'], 4)}%); "
              f"{txt_fora} (verificacao_dias_divergentes.csv). Retorno conhecido em {w['exit']} (saída da janela).")
        linhas.append(dict(company_id=c["cid"], formation_date=c["fd"], provider_symbol=w["provider_symbol"], entry=str(w["entry"]), exit=str(w["exit"]),
                           entry_adjusted=w["b3_entry_adjusted"], exit_adjusted=w["b3_exit_adjusted"], entry_volume=w["b3_entry_volume"],
                           exit_volume=w["b3_exit_volume"], entry_segment=w["b3_entry_segment"], exit_segment=w["b3_exit_segment"],
                           tipo="b3_series", evidencia=ev, retorno=ret, retorno_conhecido_em=str(w["exit"]), retorno_yahoo_v9=w["return_yahoo_adj"]))
    return pl.DataFrame(linhas)


def lupa3() -> tuple[pl.DataFrame, pl.DataFrame]:
    a, b = date(2014, 6, 26), date(2014, 10, 3)
    bars = (pl.scan_parquet(COT.format(2014)).filter(pl.col("ticker").is_in(["LUPA3", "LUPA1"]) & pl.col("date").is_between(pl.lit(str(a)), pl.lit(str(b))))
            .select("date", "ticker", "bdi_code", "share_spec", "isin", "open", "high", "low", "average", "close_raw", "trades_count", "quantity", "volume",
                    "quote_factor", "dist_number", "source_file", "source_line", "source_sha256").collect().sort("date", "ticker"))
    y = yahoo("LUPA3.SA", a, b).with_columns(pl.col("date").cast(pl.String), pl.lit("LUPA3.SA (Yahoo)").alias("ticker"))
    barras = pl.concat([bars, y.rename({"close": "close_raw"}).select("date", "ticker", "close_raw", "adjusted_close", pl.col("volume").cast(pl.Float64))],
                       how="diagonal").sort("date", "ticker")
    w = janela("BR_CVM_020060", "2014-06-30")
    p = {d: bars.filter((pl.col("ticker") == "LUPA3") & (pl.col("date") == d))["close_raw"][0] for d in ["2014-07-01", "2014-07-22", "2014-07-23", "2014-09-30"]}
    pe, pc, px, ps = p["2014-07-01"], p["2014-07-22"], p["2014-07-23"], p["2014-09-30"]
    n, S = 33.50155619487, 0.25  # aviso de 22/07/2014, itens 2 e 4
    r1 = bars.filter((pl.col("ticker") == "LUPA1") & (pl.col("date") == "2014-07-23")).row(0, named=True)
    dirs = bars.filter(pl.col("ticker") == "LUPA1")
    vwap_dia = r1["volume"] / r1["quantity"]
    vwap_tot = dirs["volume"].sum() / dirs["quantity"].sum()
    teo = (pc + n * S) / (1 + n)
    linhas = []
    for unidade, mult in [("1 LUPA1 = direito a 1 ação nova (33,50 direitos por ação antiga)", n), ("1 LUPA1 por ação antiga (direito a 33,50 ações novas)", 1.0)]:
        for rot, R in [("mínimo negociado 0,01", 0.01), ("0,02", 0.02), ("fechamento do direito em 23/07 (0,03)", r1["close_raw"]),
                       (f"preço médio do direito em 23/07 ({vwap_dia:.4f})", vwap_dia), (f"preço médio do direito no período ({vwap_tot:.4f})", vwap_tot),
                       ("máximo em 23-24/07 (0,05)", 0.05)]:
            fator = (px + mult * R) / px
            linhas.append(dict(cenario=f"preço observado do direito: {rot}", unidade_do_direito=unidade, preco_direito=R, fator_dia_ex=fator,
                               retorno_dia_ex=(px + mult * R) / pc - 1, retorno_janela=ps / pe * fator - 1))
    linhas.append(dict(cenario=f"teórico B3 (ofício SAE 2464/14: preço ajustado {teo:.5f}; oscilação de 23/07 {100 * (px / teo - 1):.2f}%) - vedado pelo plano",
                       unidade_do_direito="não se aplica", preco_direito=teo - S, fator_dia_ex=pc / teo, retorno_dia_ex=px / teo - 1, retorno_janela=ps / pe * pc / teo - 1))
    linhas.append(dict(cenario="Yahoo (série constante, volume zero; degrau em 23/07) - inválido", unidade_do_direito="não se aplica", preco_direito=None,
                       fator_dia_ex=None, retorno_dia_ex=None, retorno_janela=w["return_yahoo_adj"]))
    cen = pl.DataFrame(linhas).with_columns(pl.lit(pe).alias("p_entrada_0107"), pl.lit(pc).alias("p_com_2207"), pl.lit(px).alias("p_ex_2307"),
                                            pl.lit(ps).alias("p_saida_3009"), pl.lit(n).alias("proporcao"), pl.lit(S).alias("preco_emissao"),
                                            pl.lit(n * 0.01 / pc).alias("um_tick_do_direito_sobre_p_com"))
    return cen, barras


def main():
    ex = verificar_dia_ex()
    ex.write_csv(PASTA / "verificacao_dia_ex.csv")
    div, resumo = dias_divergentes()
    div.write_csv(PASTA / "verificacao_dias_divergentes.csv")
    resumo.write_csv(PASTA / "verificacao_janelas.csv")
    cor = correcoes(ex, div)
    cor.write_csv(PASTA / "correcoes.csv")
    cor.with_columns(pl.col("formation_date", "entry", "exit", "retorno_conhecido_em").str.to_date()).write_parquet(PASTA / "correcoes.parquet")
    cen, barras = lupa3()
    cen.write_csv(PASTA / "lupa3_cenarios.csv")
    barras.write_csv(PASTA / "lupa3_barras.csv")
    with pl.Config(tbl_rows=50, tbl_cols=30, tbl_width_chars=250, fmt_str_lengths=60):
        print(ex.select("id", "ticker", "dia_ex", "provento_documento", "fracao_documento", "b3_serie_fracao", "yahoo_fracao",
                        "yahoo_razao_sobre_documento", "yahoo_vespera_confere_cotahist", "serie_b3_confere_documento", "yahoo_confere_documento"))
        print(div.select("id", "ticker", "date", "close_cotahist", "ret_log_yahoo", "ret_log_b3", "gap_log", "eventos_b3"))
        print(resumo)
        print(cor.select("company_id", "formation_date", "provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume",
                         "exit_volume", "entry_segment", "exit_segment", "retorno", "retorno_yahoo_v9"))
        print(cen.select("cenario", "unidade_do_direito", "preco_direito", "fator_dia_ex", "retorno_dia_ex", "retorno_janela"))


if __name__ == "__main__":
    main()
