"""E03b: autoconferência adversarial das decisões (somente leitura fora desta pasta).

1. Recalcula cada retorno corrigido (e o "manter") de forma independente: lê de novo os pregões da COTAHIST à vista v11
   (data/research/cotahist_vista_v11_20261004/anos, fechamento por ação close_per_unit, lote padrão) entre a entrada e a saída
   e aplica os proventos e eventos em ações dos avisos (avisos.py), sem usar a série B3 nem os valores da B3:
     - com reinvestimento no ex (convenção da série B3): produto, pregão a pregão, de P_t * r_t / (P_t-1 - D_t);
     - sem reinvestimento (convenção documental): (P_saída * ações acumuladas + ações de outra classe * fechamento delas na saída
       + soma dos proventos por ação possuída na data com) / P_entrada - 1.
   Para b3_series, o retorno corrigido tem de igualar o recálculo com reinvestimento (tolerância de 1e-4 por provento: o valor
   da B3 pode diferir do aviso por arredondamento, até 1e-4 do pré-ex); para documental, o recálculo sem reinvestimento (1e-9). Confere também a
   marca ex da COTAHIST (letra do evento depois do "E" na especificação) e a mudança do número de distribuição em cada data ex.
2. Aplica correcoes.csv com as funções da formação (load_return_corrections + apply_return_corrections, strict=True) sobre
   resultado_sem_correcoes/retornos_formacao.parquet junto com as 23 da v9 e as 15 do E03, e confere chaves disjuntas com as do
   E04 (8), do E03-16a (13) e do E10 (janelas_reconstrucao.csv).

Saídas: autoconferencia.csv e tmp/autoconferencia_formacao.json.
Uso (da raiz do projeto, P314): python data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/autoconferir.py
"""
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from avisos import ITENS  # noqa: E402

RAIZ = Path.cwd()
sys.path.insert(0, str(RAIZ))
from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections  # noqa: E402

COTAHIST = RAIZ / "data/research/cotahist_vista_v11_20261004/anos"
FORMACAO = RAIZ / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet"
V9 = RAIZ / "data/audits/revisao_v9_20261003/retornos/correcoes.parquet"
E03 = PASTA.parent / "E03_omissoes_proventos"
E04 = PASTA.parent / "E04_inconclusivos_parciais_lupa/correcoes.csv"
E10 = PASTA.parent / "E10_subscricoes_direitos/tabelas/janelas_reconstrucao.csv"
KEY = ["company_id", "formation_date"]
E03_16A = [("VALE3", "2011-09-30"), ("SAPR4", "2012-03-31"), ("KEPL3", "2012-09-30"), ("SAPR4", "2012-09-30"), ("BRAP4", "2012-09-30"),
           ("LEVE3", "2013-03-31"), ("MULT3", "2013-06-30"), ("LEVE3", "2013-09-30"), ("DXCO3", "2013-12-31"), ("LREN3", "2014-03-31"),
           ("SAUD3", "2014-03-31"), ("HYPE3", "2017-03-31"), ("ABEV3", "2025-06-30")]
MARCA = {"cash": "DJR", "acoes": "B"}


def pregoes(ticker, ini, fim):
    anos = range(date.fromisoformat(ini).year, date.fromisoformat(fim).year + 1)
    q = pl.concat([pl.read_parquet(COTAHIST / f"COTAHIST_VISTA_{a}.parquet", columns=["ticker", "date", "close_per_unit", "quantity", "share_spec",
                                                                                      "dist_number", "bdi_code", "source_line"]) for a in anos])
    q = q.filter((pl.col("ticker") == ticker) & pl.col("date").is_between(pl.lit(ini), pl.lit(fim))).sort("date")
    if q["date"].is_duplicated().any():
        raise ValueError(f"pregão repetido na COTAHIST: {ticker}")
    return q


def marca_ex(spec, letras):
    """True se a especificação da COTAHIST traz a marca ex com alguma das letras (ex.: 'ON  EDB N1' tem D e B)."""
    toks = [p for p in str(spec).split() if p.startswith("E") and len(p) >= 2 and p[1:].isalpha() and p[1:].isupper()]
    return any(any(letra in t[1:] for letra in letras) for t in toks)


def main():
    corr = pl.read_csv(PASTA / "correcoes.csv", infer_schema_length=0)
    dec = pl.read_csv(PASTA / "decisoes.csv", infer_schema_length=0)
    barras = pl.read_parquet(PASTA / "tmp/serie_janelas.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    itens = {tuple(i["chave"]): i for i in ITENS}
    linhas = []
    for d in dec.iter_rows(named=True):
        if d["decisao"] not in ("b3_series", "documental", "manter"):
            continue
        it = itens[(d["company_id"], d["formation_date"])]
        b = barras.filter((pl.col("company_id") == d["company_id"]) & (pl.col("formation_date") == d["formation_date"]))
        tickers = b["source_ticker"].unique().to_list()
        if len(tickers) != 1:
            raise ValueError(f"{it['id']}: mais de um ticker na janela {tickers}")
        tk = tickers[0]
        q = pregoes(tk, d["entry"], d["exit"])
        assert q["date"][0] == d["entry"] and q["date"][-1] == d["exit"], (it["id"], q["date"][0], q["date"][-1])
        p0, p1 = q["close_per_unit"][0], q["close_per_unit"][-1]
        v0, v1 = q["quantity"][0], q["quantity"][-1]
        cash = {}
        for p in it["proventos"]:
            dia = min(x for x in q["date"].to_list() if x >= p[0])  # ex em dia sem negócio: primeiro pregão negociado
            cash[dia] = cash.get(dia, 0.0) + p[1]
        same = {x[0]: 1 + x[1] for x in it.get("acoes", []) if x[2] == "mesmo"}
        other = [x for x in it.get("acoes", []) if x[2] != "mesmo"]
        # Marcas ex da COTAHIST nas datas ex dos avisos.
        marcas = []
        rows = q.to_dicts()
        for i, r in enumerate(rows):
            letras = ("DJR" if r["date"] in cash else "") + ("B" if r["date"] in same or r["date"] in {x[0] for x in other} else "")
            if letras:
                ok = marca_ex(r["share_spec"], letras) and i > 0 and r["dist_number"] != rows[i - 1]["dist_number"]
                marcas.append(f"{r['date']} '{r['share_spec']}' dist {rows[i - 1]['dist_number'] if i else '?'}->{r['dist_number']} "
                              f"(linha {r['source_line']}): {'ok' if ok else 'NAO CONFERE'}")
        # Com reinvestimento (convenção da série B3).
        reinv = None
        if not other:
            g = 1.0
            for i in range(1, len(rows)):
                r, ant = rows[i], rows[i - 1]
                g *= r["close_per_unit"] * same.get(r["date"], 1.0) / (ant["close_per_unit"] - cash.get(r["date"], 0.0))
            reinv = g - 1
        # Sem reinvestimento (convenção documental).
        fator = 1.0
        for v in same.values():
            fator *= v
        val_outras = 0.0
        for x in other:
            qo = pregoes(x[2], d["exit"], d["exit"])
            val_outras += x[1] * qo["close_per_unit"][0]
        soma = sum(p[1] * eval_acum(it, p[0]) for p in it["proventos"])
        sem = (p1 * fator + val_outras + soma) / p0 - 1
        c = corr.filter((pl.col("company_id") == d["company_id"]) & (pl.col("formation_date") == d["formation_date"]))
        ret = float(c["return"][0]) if c.height else float(d["retorno_yahoo"])
        alvo = reinv if d["decisao"] == "b3_series" else sem
        # b3_series: a B3 pode diferir do aviso em até 1e-4 do pré-ex por provento (tolerância da conferência em decidir.py).
        tol = 1e-4 * max(1, len(it["proventos"])) if d["decisao"] == "b3_series" else 1e-9
        dif = ret - alvo
        ok = abs(dif) <= tol and all(m.endswith("ok") for m in marcas) and v0 > 0 and v1 > 0
        if d["decisao"] == "manter":
            ok = abs(dif) <= 1e-6 and v0 > 0 and v1 > 0
        linhas.append(dict(id=it["id"], ticker=d["ticker"], cotahist_ticker=tk, formation_date=d["formation_date"], decisao=d["decisao"],
                           entry=d["entry"], exit=d["exit"], fech_entrada_cotahist=p0, fech_saida_cotahist=p1, volume_entrada=v0, volume_saida=v1,
                           proventos_aviso=round(sum(p[1] for p in it["proventos"]), 12), retorno_yahoo=float(d["retorno_yahoo"]),
                           retorno_correcao=ret, retorno_indep_com_reinvestimento=reinv, retorno_indep_sem_reinvestimento=sem,
                           dif_correcao_menos_recalculo=dif, tolerancia=tol, marcas_ex=" | ".join(marcas) or None, conferido=ok))
    out = pl.DataFrame(linhas).sort("formation_date", "ticker")
    out.write_csv(PASTA / "autoconferencia.csv")
    with pl.Config(tbl_rows=50, tbl_width_chars=230):
        print(out.select("id", "ticker", "formation_date", "decisao", "retorno_correcao", "retorno_indep_com_reinvestimento",
                         "retorno_indep_sem_reinvestimento", "dif_correcao_menos_recalculo", "conferido"))
    assert out["conferido"].all(), out.filter(~pl.col("conferido")).select("id", "marcas_ex")

    # 2. Aplicação pela formação.
    r = pl.read_parquet(FORMACAO)
    mine = load_return_corrections(PASTA / "correcoes.csv")
    v9 = pl.read_parquet(V9).with_columns(pl.lit("b3_series").alias("correction_type"))
    e03 = pl.read_parquet(E03 / "correcoes_omissoes.parquet")
    cols = mine.columns
    tudo = pl.concat([v9.select(cols), e03.select(cols), mine.select(cols).cast({c: v9.schema[c] for c in cols if c in v9.schema})])
    keys = lambda df: set(map(tuple, df.select(KEY).with_columns(pl.col("formation_date").cast(pl.String)).rows()))  # noqa: E731
    k_mine = keys(mine)
    e04 = pl.read_csv(E04, infer_schema_length=0)
    om = pl.read_csv(E03 / "omissoes.csv", infer_schema_length=0)
    k16a = {(x["company_id"], x["formation_date"]) for x in om.iter_rows(named=True) if (x["ticker"], x["formation_date"]) in set(E03_16A)}
    e10 = pl.read_csv(E10, infer_schema_length=0)
    k_e10 = set(map(tuple, e10.select(KEY).rows()))
    remetidas = set(map(tuple, dec.filter(pl.col("decisao") == "remetida_E10").select(KEY).rows()))
    base = apply_return_corrections(r, pl.concat([v9.select(cols), e03.select(cols)]), strict=True)
    aplicado = apply_return_corrections(r, tudo, strict=True)
    m = aplicado.join(mine.select(KEY + [pl.col("return").alias("_ret"), pl.col("correction_type").alias("_tipo")]), on=KEY, how="inner")
    outros = aplicado.join(mine.select(KEY), on=KEY, how="anti").sort(KEY)
    base_outros = base.join(mine.select(KEY), on=KEY, how="anti").sort(KEY)
    iguais = outros.select("return_yahoo_adj").equals(base_outros.select("return_yahoo_adj"))
    res = {
        "linhas_e03b": mine.height,
        "por_tipo": {k: v for k, v in mine.group_by("correction_type").len().rows()},
        "chaves_repetidas_no_conjunto": int(tudo.select(KEY).is_duplicated().sum()),
        "total_aplicado_v9_e03_e03b": tudo.height,
        "intersecao_v9": len(k_mine & keys(v9)), "intersecao_e03": len(k_mine & keys(e03)),
        "intersecao_e04": len(k_mine & set(map(tuple, e04.select(KEY).rows()))), "intersecao_e03_16a": len(k_mine & k16a),
        "e03_16a_chaves_encontradas": len(k16a),
        "intersecao_e10": len(k_mine & k_e10), "remetidas_e10_presentes_no_e10": len(remetidas & k_e10), "remetidas_e10": len(remetidas),
        "max_dif_retorno_aplicado": float(m.select((pl.col("return_yahoo_adj") - pl.col("_ret")).abs().max()).item()),
        "status_corrigidas": sorted(m["return_status"].unique().to_list()),
        "tipo_aplicado": sorted(m["return_correction_type"].unique().to_list()),
        "fonte_preco": sorted(m["entry_price_source"].unique().to_list()),
        "demais_linhas_inalteradas": bool(iguais),
        "retorno_original_igual_ao_yahoo": bool(m.join(dec.select(KEY + [pl.col("retorno_yahoo").cast(pl.Float64)]).with_columns(
            pl.col("formation_date").str.to_date()), on=KEY).select((pl.col("return_original") - pl.col("retorno_yahoo")).abs().max()).item() <= 1e-12),
        "uma_linha_por_chave_na_formacao": bool(not r.select(KEY).is_duplicated().any()),
    }
    assert res["chaves_repetidas_no_conjunto"] == 0 and res["intersecao_e04"] == 0 and res["intersecao_e03_16a"] == 0 and res["intersecao_e10"] == 0
    assert res["max_dif_retorno_aplicado"] <= 1e-12 and res["status_corrigidas"] == ["observed"] and iguais
    assert res["e03_16a_chaves_encontradas"] == 13 and res["remetidas_e10_presentes_no_e10"] == res["remetidas_e10"]
    (PASTA / "tmp/autoconferencia_formacao.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


def eval_acum(it, ex):
    """Ações possuídas na data com do provento (por ação inicial): bonificações/desdobramentos da mesma classe com ex anterior."""
    a = 1.0
    for x in it.get("acoes", []):
        if x[2] == "mesmo" and x[0] < ex:
            a *= 1 + x[1]
    return a


if __name__ == "__main__":
    main()
