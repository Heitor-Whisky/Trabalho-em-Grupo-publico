"""Pendência E03 (v12): decide as 10 omissões totais de provento do E03 que falhavam só no C6b, pela fonte primária (RAD/CVM),
e registra o estado das 5 "diferenças além do provento" (somente leitura fora desta pasta).

Achado de partida: as 15 janelas já têm linha b3_series em correcoes_v11_2.parquet (E03-16a do verificador da revisão v11 e
E03b) e em correcoes_retorno_v12.parquet; o painel da formação v11.2 já usa o retorno da série B3. O que faltava era a
confirmação documental das 10 (a "rota de fonte primária" do E03: só o C6b falha e um documento oficial confirma valor e ex).

Regra de decisão (por janela):
- manter: o documento confirma valor por ação, tipo, posição (data com) e data ex de cada provento da série B3 na janela,
  e o retorno recalculado com o valor do documento é igual ao da linha vigente (|dif| <= 1e-9). A linha b3_series vigente fica,
  e correcoes_propostas.parquet traz a mesma linha (mesmos valores) com a evidência documental acrescentada, para SUBSTITUIR a
  linha de mesma chave (apply_return_corrections recusa chave repetida);
- corrigir: o documento diverge da B3 (valor, data ex ou provento a mais/a menos): linha documental com o valor do documento.

Entradas: correcoes_v11_2.parquet, correcoes_retorno_v12.parquet, painel_formacao.parquet (v11.2), base_principal.parquet
(v11.4), series_b3.parquet das 277, omissoes.csv e eventos_janela.csv do E03, fontes.json e textos/ desta pasta.
Saídas: documentos.csv (um provento por linha), decisoes.csv (15 janelas) e correcoes_propostas.parquet (esquema e ordem de
colunas de correcoes_v11_2.parquet).
Uso (da raiz do projeto, P314): python data/audits/formacao_v12_20261017/pendencias/e03_omissoes/decidir.py
"""
import json
import re
from datetime import date
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
CORR_V112 = Path("data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet")
CORR_V12 = Path("data/audits/formacao_v12_20261017/correcoes_retorno_v12.parquet")
PAINEL = Path("data/audits/formacao_v11_2_20261005/resultado/painel_formacao.parquet")
BASE = Path("data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet")
SERIE = Path("data/research/serie_b3_20261002/series_b3.parquet")
E03 = Path("data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos")
TOL = 1e-9

# Proventos declarados nos documentos: (company_id, formation_date, ticker, data ex, data com, tipo, valor bruto por ação,
# protocolo IPE, trechos que o texto do documento deve conter, depois de juntar os espaços).
DOCUMENTOS = [
    ("BR_CVM_004170", "2011-09-30", "VALE3", "2011-10-17", "2011-10-14", "JCP", 0.634329383, "307784",
     ["R$0,634329383 por ação em circulação", "detentores de ações de emissão da Vale em 14/10/2011"]),
    ("BR_CVM_004170", "2011-09-30", "VALE3", "2011-10-17", "2011-10-14", "dividendo", 0.389334620, "307784",
     ["R$0,389334620 por ação em circulação"]),
    ("BR_CVM_004170", "2011-09-30", "VALE3", "2011-10-17", "2011-10-14", "total (JCP + dividendo)", None, "307792",
     ["R$ 1,023664003 (US$ 0,583750002) por ação", "ex-direitos na BM&F Bovespa, NYSE e Euronext Paris a partir de 17 de outubro de 2011"]),
    ("BR_CVM_007870", "2012-09-30", "KEPL3", "2012-10-30", "2012-10-29", "JCP", 0.21, "355057",
     ["R$ 0,21 (vinte e um centavos) por ação ordinária", "registrados como tal em 29/10/2012", "a partir de 30/10/2012"]),
    ("BR_CVM_008575", "2013-03-31", "LEVE3", "2013-04-22", "2013-04-19", "dividendo", 0.35065826208, "376500",
     ["R$ 0,35065826208 por ação ordinária", "posição acionária em 19 de abril de 2013"]),
    ("BR_CVM_008575", "2013-03-31", "LEVE3", "2013-04-22", "2013-04-19", "JCP", 0.1056519306, "376500",
     ["R$ 0,1056519306por ação ordinária", "a partir de 22 de abril de 2013"]),
    ("BR_CVM_008575", "2013-09-30", "LEVE3", "2013-12-09", "2013-12-06", "JCP", 0.0378695681, "403427",
     ["R$ 0,0378695681 por ação ordinária", "posição acionária em 06 de dezembro de 2013"]),
    ("BR_CVM_008575", "2013-09-30", "LEVE3", "2013-12-09", "2013-12-06", "dividendo", 0.6239412246, "403427",
     ["R$ 0,6239412246 por ação ordinária", "a partir de 09 de dezembro de 2013"]),
    ("BR_CVM_018627", "2012-03-31", "SAPR4", "2012-07-02", "2012-06-29", "JCP", 0.163471869265, "341787",
     ["R$ 0,163471869265 por ação preferencial", "posição acionária de 29 de junho de 2012", "A partir de 02 de julho de 2012"]),
    ("BR_CVM_018627", "2012-09-30", "SAPR4", "2013-01-02", "2012-12-28", "JCP", 0.150519396232, "361448",
     ["R$ 0,150519396232 por ação preferencial", "posição acionária de 28 de dezembro de 2012", "A partir de 02 de janeiro de 2013"]),
    ("BR_CVM_018724", "2012-09-30", "BRAP4", "2012-11-01", "2012-10-31", "JCP", 0.650200450, "355423",
     ["R$0,650200450 por ação preferencial", "registros da Sociedade em 31.10.2012", "A partir de 1o.11.2012"]),
    ("BR_CVM_020982", "2013-06-30", "MULT3", "2013-09-27", "2013-09-26", "JCP", 0.23940828, "394823",
     ["R$ 0,23940828 por ação", "registros da Companhia em 26 de setembro de 2013", "a partir de 27 de setembro de 2013"]),
    ("BR_CVM_021091", "2013-12-31", "DXCO3", "2014-02-18", "2014-02-17", "JCP", 0.104625244, "410846",
     ["R$ 0,104625244 por ação", "posição acionária final do dia 17.02.2014"]),
    ("BR_CVM_023264", "2025-06-30", "ABEV3", "2025-08-08", "2025-08-07", "dividendo", 0.1283, "1405755",
     ["R$ 0,1283 por ação", "posição acionária de 7 de agosto de 2025", "a partir de 8 de agosto de 2025"]),
]
NOTAS = {
    ("BR_CVM_018627", "2012-03-31"): "a data ex (02/07/2012) é o próprio pregão de saída; na convenção (entrada, saída] o provento entra na janela e o fechamento de saída já é ex",
    ("BR_CVM_018627", "2012-09-30"): "a data ex (02/01/2013) é o próprio pregão de saída; na convenção (entrada, saída] o provento entra na janela e o fechamento de saída já é ex",
    ("BR_CVM_018724", "2012-09-30"): "o dividendo de R$ 0,310670961 por PN do mesmo fato relevante tem base acionária de 27/04/2012 (AGO), fora da janela",
    ("BR_CVM_021091", "2013-12-31"): "o documento não escreve a data ex; ela é o pregão seguinte à posição de 17/02/2014 (marca J na COTAHIST de 18/02/2014, linhagem DTEX3); o JCP de R$ 0,122283940 pago no mesmo dia tem posição de 16/12/2013, fora da janela",
    ("BR_CVM_007870", "2012-09-30"): "o grupamento de 50 para 1 de 2012 tem ex em 28/08/2012, antes da entrada (segmento único na janela)",
}
JANELAS = list(dict.fromkeys((d[0], d[1], d[2]) for d in DOCUMENTOS))
ALEM = [("BR_CVM_008133", "2014-03-31", "LREN3", "E03-16a: o C5 falhava só pelo arredondamento de proventos refletidos (resíduo descontado 3,8e-7); b3_series vigente"),
        ("BR_CVM_020125", "2014-03-31", "SAUD3", "E03-16a: o C5 falhava só pelo arredondamento de proventos refletidos (resíduo descontado -3,0e-7); b3_series vigente"),
        ("BR_CVM_021431", "2017-03-31", "HYPE3", "E03-16a: o C5 falhava só pelo arredondamento de proventos refletidos (resíduo descontado -6,4e-7); b3_series vigente"),
        ("BR_CVM_009512", "2013-03-31", "PETR3", "E03b-02: comunicado de 29/04/2013 confere com a B3; o resíduo vem do fechamento do Yahoo nas pontas; b3_series vigente"),
        ("BR_CVM_020524", "2016-03-31", "EVEN3", "E03b-03: avisos de 22/04 e 05/05/2016 conferem com a B3; o resíduo vem do fechamento do Yahoo nas pontas; b3_series vigente")]


def br(x, n=6):
    return f"{x * 100:.{n}f}".replace(".", ",") + " %"


def dbr(s):
    return date.fromisoformat(s).strftime("%d/%m/%Y")


def junta(t):
    return re.sub(r"\s+", " ", t)


def main():
    fontes = {f["protocolo_ipe"]: f for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    linhas = []
    for cid, fd, tk, ex, com, tipo, valor, prot, trechos in DOCUMENTOS:
        f = fontes[prot]
        t = junta((PASTA / "textos" / (Path(f["arquivo"]).stem + ".txt")).read_text(encoding="utf-8"))
        faltam = [x for x in trechos if junta(x) not in t]
        linhas.append(dict(company_id=cid, formation_date=fd, ticker=tk, data_ex=ex, data_com=com, tipo=tipo, valor_documento=valor,
                           protocolo_ipe=prot, arquivo=f["arquivo"], sha256=f["sha256"], data_entrega=f["data_disponibilidade"],
                           trechos=" | ".join(trechos), trechos_encontrados=not faltam))
    doc = pl.DataFrame(linhas)
    if not doc["trechos_encontrados"].all():
        raise SystemExit("trecho ausente no texto: " + str(doc.filter(~pl.col("trechos_encontrados")).select("ticker", "protocolo_ipe").rows()))
    doc.write_csv(PASTA / "documentos.csv")
    caixa = doc.filter(pl.col("valor_documento").is_not_null())

    c112 = pl.read_parquet(CORR_V112)
    c12 = pl.read_parquet(CORR_V12)
    painel = pl.scan_parquet(PAINEL).select("company_id", "formation_date", "ticker", "entry_3m", "exit_3m", "return_original_3m",
                                            "return_yahoo_adj_3m", "return_correction_type_3m", "return_status_3m").collect()
    todas = [(c, f, t) for c, f, t in JANELAS] + [(c, f, t) for c, f, t, _ in ALEM]
    chaves = pl.DataFrame([(c, date.fromisoformat(f)) for c, f, _ in todas], schema=["company_id", "formation_date"], orient="row")
    base = (pl.scan_parquet(BASE).select("company_id", pl.col("signal_date").cast(pl.Date).alias("formation_date"), "entry_date", "return_raw")
            .join(chaves.lazy(), on=["company_id", "formation_date"]).collect())
    omis = pl.read_csv(E03 / "omissoes.csv", infer_schema_length=0).select("company_id", "formation_date", "retorno_yahoo", "retorno_b3", "criterios_falhos")
    serie = pl.scan_parquet(SERIE)

    dec, novas = [], []
    for cid, fd, tk in todas:
        d = date.fromisoformat(fd)
        atual = c112.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == d))
        em_v12 = c12.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == d)).height
        p = painel.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == d)).to_dicts()[0]
        b = base.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == d))
        o = omis.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).to_dicts()[0]
        r = atual.to_dicts()[0]
        grupo = "omissao_total_c6b" if (cid, fd, tk) in JANELAS else "diferenca_alem_provento"
        linha = dict(grupo=grupo, company_id=cid, formation_date=fd, ticker=tk, entry=str(r["entry"]), exit=str(r["exit"]),
                     retorno_yahoo_original=p["return_original_3m"], retorno_painel_v11_2=p["return_yahoo_adj_3m"],
                     tipo_painel_v11_2=p["return_correction_type_3m"], linha_correcoes_v11_2=atual.height, tipo_correcoes_v11_2=r["correction_type"],
                     linha_correcoes_v12=em_v12, na_base_v11_4=b.height > 0,
                     retorno_base_v11_4=b["return_raw"][0] if b.height else None, criterios_falhos_e03=o["criterios_falhos"])
        if grupo == "diferenca_alem_provento":
            linha.update(decisao="manter", retorno_recalculado=None, motivo=next(m for c, f, _, m in ALEM if (c, f) == (cid, fd)))
            dec.append(linha)
            continue
        # Série B3 na janela: segmento único, sem quebra nem evento em ações; proventos (entrada, saída] = os do documento.
        s = (serie.filter((pl.col("provider_symbol") == tk + ".B3") & pl.col("date").is_between(r["entry"], r["exit"]))
             .select("date", "source_ticker", "close", "adjusted_close", "adjustment_segment", "cash_per_share", "ratio_event", "event_break")
             .sort("date").collect())
        ent, sai = s.row(0, named=True), s.row(-1, named=True)
        assert ent["date"] == r["entry"] and sai["date"] == r["exit"]
        um_segmento = s["adjustment_segment"].n_unique() == 1 and not s["event_break"].any() and not s["ratio_event"].any()
        ev_serie = s.filter((pl.col("cash_per_share") > 0) & (pl.col("date") > r["entry"]))
        cx = caixa.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd))
        ev_doc = cx.group_by("data_ex").agg(pl.col("valor_documento").sum()).sort("data_ex")
        datas_ok = [str(x) for x in ev_serie["date"].to_list()] == ev_doc["data_ex"].to_list()
        dif_valor = max(abs(a - b) for a, b in zip(ev_serie["cash_per_share"].to_list(), ev_doc["valor_documento"].to_list())) if datas_ok else None
        # Retorno com o valor do documento, pela regra da série (reinveste no ex): prod close_t / (close_{t-1} - D_t).
        s2 = s.with_columns(pl.col("close").shift(1).alias("ant")).join(
            ev_doc.select(pl.col("data_ex").str.to_date().alias("date"), pl.col("valor_documento").alias("D")), on="date", how="left")
        fator = s2.slice(1).select((pl.col("close") / (pl.col("ant") - pl.col("D").fill_null(0.0))).product()).item()
        ret = fator - 1
        ret_serie = sai["adjusted_close"] / ent["adjusted_close"] - 1
        confere = (um_segmento and datas_ok and dif_valor is not None and dif_valor <= 1e-9
                   and abs(ret - r["return"]) <= TOL and abs(ret_serie - r["return"]) <= TOL
                   and abs(p["return_yahoo_adj_3m"] - r["return"]) <= TOL and ent["adjusted_close"] == r["entry_adjusted"])
        decisao = "manter" if confere else "corrigir"
        txt_doc = "; ".join(f"{x['tipo']} de R$ {str(x['valor_documento']).replace('.', ',')} por ação, posição {dbr(x['data_com'])}, ex {dbr(x['data_ex'])}"
                            for x in cx.iter_rows(named=True))
        protos = doc.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).unique("protocolo_ipe", maintain_order=True)
        txt_fontes = "; ".join(f"{x['arquivo']} (RAD/CVM, protocolo IPE {x['protocolo_ipe']}, entregue em {dbr(x['data_entrega'])}, sha256 {x['sha256'][:16]}…)"
                               for x in protos.iter_rows(named=True))
        nota = NOTAS.get((cid, fd))
        motivo = (f"Documento confirma valor, posição e ex de todos os proventos da série B3 na janela ({txt_doc}); diferença máxima de valor "
                  f"para a B3 {dif_valor:.1e}; série B3 com segmento único ({ent['adjustment_segment']}) nas duas pontas; retorno recalculado com o "
                  f"documento {br(ret)} = linha b3_series vigente {br(r['return'])}." + (f" Nota: {nota}." if nota else "")) if confere else \
                 "Documento ou série não confere com a linha vigente: ver colunas."
        linha.update(decisao=decisao, retorno_recalculado=ret, retorno_serie_b3=ret_serie, dif_recalculado_vigente=ret - r["return"],
                     dif_valor_documento_b3=dif_valor, segmento=ent["adjustment_segment"], datas_ex_conferem=datas_ok,
                     documentos=" | ".join(protos["arquivo"].to_list()), motivo=motivo)
        dec.append(linha)
        if confere:
            ev = (r["evidence"] + f" Fonte primária (pendência E03 da v12, data/audits/formacao_v12_20261017/pendencias/e03_omissoes): "
                  f"{txt_doc}, igual ao registro da B3; {txt_fontes}. Retorno recalculado pela COTAHIST e pelo documento {br(ret, 4)} = série B3"
                  + (f"; {nota}" if nota else "") + ".")
            novas.append({**r, "evidence": ev})

    pl.DataFrame(dec, infer_schema_length=None).write_csv(PASTA / "decisoes.csv")
    prop = pl.DataFrame(novas, schema=c112.schema) if novas else c112.clear()
    assert prop.columns == c112.columns and prop.schema == c112.schema
    prop.write_parquet(PASTA / "correcoes_propostas.parquet")
    print(pl.DataFrame(dec, infer_schema_length=None).select("grupo", "ticker", "formation_date", "decisao", "retorno_yahoo_original",
                                                              "retorno_painel_v11_2", "retorno_recalculado", "na_base_v11_4"))
    print("linhas propostas (substituem as de mesma chave):", prop.height)


if __name__ == "__main__":
    main()
