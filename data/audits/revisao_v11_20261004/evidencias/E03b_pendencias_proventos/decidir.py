"""E03b: decide cada janela pendente do E03 pelos avisos (avisos.py) e grava correcoes.csv/.parquet e decisoes.csv.

Regras (critério de fechamento aprovado: corrigir só com fonte primária ou evidência mecânica conclusiva; sem isso, suspender):
  - o aviso confere com um valor quando |D_aviso - D_fonte| / fechamento pré-ex <= 1e-4 (0,01 pp no retorno do dia);
  - b3_series: todos os proventos e eventos em ações da série B3 oficial em (entrada, saída] conferem com os avisos, a série
    tem segmento único e volume B3 nas duas pontas. Valores da série B3 oficial (serie_b3_20261002 e serie_b3_recuperadas_20261003)
    preenchida no calendário da formação (tmp/serie_b3_janelas.parquet, gerado por serie_b3_janelas.py);
  - documental: entrada = fechamento bruto da COTAHIST à vista v11 na entrada (por ação, close_per_unit); saída = fechamento
    bruto na saída vezes as ações acumuladas por bonificação/desdobramento documentados, mais as ações de outra classe recebidas
    vezes o fechamento delas na saída, mais os proventos da janela pelo aviso (por ação possuída na data com; sem reinvestimento).
    Volume B3 (quantidade da COTAHIST) positivo nas duas pontas. Segmentos: os da série B3 oficial nas pontas (informativo);
  - manter: o Yahoo está certo (não há linha de correção);
  - remetida_E10: janela com subscrição; o provento fica conferido para o E10 (não há linha aqui, para não repetir a chave).

Saídas: correcoes.csv e correcoes.parquet (colunas exatas da tarefa), decisoes.csv (todas as janelas tratadas).
Uso (da raiz do projeto, P314): python data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/decidir.py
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
COTAHIST = RAIZ / "data/research/cotahist_vista_v11_20261004/anos"
FORMACAO = RAIZ / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet"
TOL = 1e-4
COLUNAS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
           "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]


def br(x, casas=4):
    return f"{x:.{casas}f}".replace(".", ",") if x is not None else "NA"


def pct(x):
    return f"{100 * x:.4f} %".replace(".", ",") if x is not None else "NA"


def cotahist(ticker, dia):
    """Linha da COTAHIST à vista v11 (lote padrão) do papel no pregão."""
    d = date.fromisoformat(str(dia))
    q = pl.read_parquet(COTAHIST / f"COTAHIST_VISTA_{d.year}.parquet").filter((pl.col("ticker") == ticker) & (pl.col("date") == d.isoformat()))
    if q.height != 1:
        raise ValueError(f"COTAHIST: {q.height} linhas para {ticker} em {d}")
    return q.to_dicts()[0]


def main():
    fontes = {f["protocolo_ipe"]: f for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    alvos = pl.read_csv(PASTA / "alvos.csv", infer_schema_length=0)
    serie = pl.read_parquet(PASTA / "tmp/serie_b3_janelas.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    barras = pl.read_parquet(PASTA / "tmp/serie_janelas.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    ev = pl.read_csv(PASTA / "eventos_alvo.csv", infer_schema_length=0)
    form = pl.read_parquet(FORMACAO, columns=["company_id", "formation_date", "provider_symbol", "entry", "exit", "return_yahoo_adj",
                                              "technical_available", "entry_price_source"]).with_columns(pl.col("formation_date").cast(pl.String))
    assert len(ITENS) == alvos.height == 40, (len(ITENS), alvos.height)
    assert {tuple(i["chave"]) for i in ITENS} == set(map(tuple, alvos.select("company_id", "formation_date").rows()))
    linhas, decisoes = [], []
    for it in ITENS:
        cid, fd = it["chave"]
        a = alvos.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).to_dicts()[0]
        s = serie.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).to_dicts()[0]
        f = form.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).to_dicts()[0]
        assert str(f["entry"]) == a["entry"] and str(f["exit"]) == a["exit"] and f["provider_symbol"] == a["provider_symbol"]
        assert abs(f["return_yahoo_adj"] - float(a["retorno_yahoo"])) < 1e-12
        b = barras.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).sort("date")
        dentro = b.filter(pl.col("date") > f["entry"])
        prov = {p[0]: p for p in it["proventos"]}
        acoes = {x[0]: x for x in it.get("acoes", [])}
        # Conferência de cada provento e evento em ações da série B3 oficial contra o aviso.
        conf, falhas = [], []
        for r in dentro.filter(pl.col("cash_per_share") > 0).iter_rows(named=True):
            dx = str(r["date"])
            p = prov.get(dx)
            gap = abs(p[1] - r["cash_per_share"]) / r["prev_close"] if p else None
            conf.append((dx, r["cash_per_share"], p[1] if p else None, gap, r["prev_close"]))
            if p is None or gap > TOL:
                falhas.append(f"provento B3 de {dx}: série {r['cash_per_share']:.9f}, aviso {p[1] if p else 'ausente'}")
        series_ex = {str(r["date"]) for r in dentro.filter(pl.col("cash_per_share") > 0).iter_rows(named=True)}
        for dx, p in prov.items():
            if dx not in series_ex:
                conf.append((dx, None, p[1], None, None))
                falhas.append(f"provento do aviso em {dx} sem registro na série B3")
        for r in dentro.filter(pl.col("share_ratio") != 1).iter_rows(named=True):
            x = acoes.get(str(r["date"]))
            if x is None or x[2] != "mesmo" or abs((1 + x[1]) - r["share_ratio"]) > 1e-9:
                falhas.append(f"razão de ações da série em {r['date']}: {r['share_ratio']}")
        for dx, x in acoes.items():
            if dentro.filter((pl.col("date") == date.fromisoformat(dx)) & (pl.col("share_ratio") != 1)).height == 0:
                falhas.append(f"evento em ações do aviso em {dx} ({x[3][:40]}) sem razão na série B3")
        # Yahoo: valor equivalente ao fator implícito no trecho do evento (E03, eventos_alvo.csv).
        yv = {r["data_ex"]: r["valor_yahoo_equivalente"] for r in ev.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).iter_rows(named=True)}
        docs = sorted({d for p in it["proventos"] for d in p[3]} | {d for x in it.get("acoes", []) for d in x[4]} | set(it.get("documentos_extra", [])))
        for d in docs:
            assert d in fontes, d
        # Disponibilidade: o documento primário (o primeiro listado) de cada evento; no "manter", o último documento da cadeia.
        primarios = [p[3][0] for p in it["proventos"]] + [x[4][0] for x in it.get("acoes", [])] + it.get("documentos_extra", [])[-1:]
        disp = max(fontes[d]["data_disponibilidade"] for d in primarios)
        doc_txt = "; ".join(f"protocolo {d} ({fontes[d]['data_disponibilidade']}, {fontes[d]['arquivo']}, sha256 {fontes[d]['sha256'][:16]}…)" for d in docs)
        prov_txt = " | ".join(f"{p[0]}: R$ {br(p[1], 9)} ({p[2]})" for p in it["proventos"]) or "nenhum provento pago na janela"
        acoes_txt = " | ".join(f"{x[0]}: {br(x[1], 11)} ação(ões) {'da mesma classe' if x[2] == 'mesmo' else x[2]} por ação ({x[3]})" for x in it.get("acoes", []))
        b3_txt = " | ".join(f"{c[0]}: série {br(c[1], 9) if c[1] is not None else 'sem registro'}" + (f", dif/pré-ex {c[3]:.1e}" if c[3] is not None else "")
                            for c in conf) or "sem provento na série"
        y_txt = " | ".join(f"{dx}: R$ {br(float(v), 6)}" for dx, v in yv.items() if v not in (None, "")) or "fator constante (provento omitido)"
        ret_y, ret_b3 = f["return_yahoo_adj"], s["b3_return"]
        dec = it["decisao"]
        linha = None
        if dec == "b3_series":
            if falhas:
                raise ValueError(f"{it['id']}: série B3 não confere com o aviso: {falhas}")
            assert s["situacao_b3"] == "comparavel" and s["b3_entry_segment"] == s["b3_exit_segment"]
            assert s["b3_entry_volume"] > 0 and s["b3_exit_volume"] > 0
            ent, sai = s["b3_entry_adjusted"], s["b3_exit_adjusted"]
            linha = dict(entry_adjusted=ent, exit_adjusted=sai, entry_volume=s["b3_entry_volume"], exit_volume=s["b3_exit_volume"],
                         entry_segment=s["b3_entry_segment"], exit_segment=s["b3_exit_segment"], **{"return": sai / ent - 1})
            metodo = "série B3 oficial (COTAHIST + proventos da B3, reinvestidos no ex) no calendário da formação"
        elif dec == "documental":
            t0 = b.filter(pl.col("date") == f["entry"])["source_ticker"][0]
            t1 = b.filter(pl.col("date") == f["exit"])["source_ticker"][0]
            c0, c1 = cotahist(t0, f["entry"]), cotahist(t1, f["exit"])
            assert c0["quantity"] > 0 and c1["quantity"] > 0
            fator, outras, extra_txt = 1.0, 0.0, []
            for x in sorted(it.get("acoes", [])):
                if x[2] == "mesmo":
                    fator *= 1 + x[1]
                else:
                    co = cotahist(x[2], f["exit"])
                    outras += x[1] * co["close_per_unit"]
                    extra_txt.append(f"{br(x[1], 11)} × {x[2]} R$ {br(co['close_per_unit'], 2)} (COTAHIST {co['source_file']} linha {co['source_line']})")
            soma = 0.0
            for p in it["proventos"]:
                acum = 1.0
                for x in it.get("acoes", []):
                    if x[2] == "mesmo" and x[0] < p[0]:
                        acum *= 1 + x[1]
                soma += p[1] * acum
            ent = c0["close_per_unit"]
            sai = c1["close_per_unit"] * fator + outras + soma
            linha = dict(entry_adjusted=ent, exit_adjusted=sai, entry_volume=c0["quantity"], exit_volume=c1["quantity"],
                         entry_segment=s["b3_entry_segment"], exit_segment=s["b3_exit_segment"], **{"return": sai / ent - 1})
            metodo = (f"documental: entrada R$ {br(ent, 2)} ({t0}, COTAHIST {c0['source_file']} linha {c0['source_line']}, {c0['quantity']} ações); "
                      f"saída R$ {br(c1['close_per_unit'], 2)} ({t1}, linha {c1['source_line']}, {c1['quantity']} ações)"
                      + (f" × {br(fator, 11)} ações" if fator != 1 else "") + (" + " + " + ".join(extra_txt) if extra_txt else "")
                      + f" + proventos R$ {br(soma, 9)}, sem reinvestimento")
        elif dec == "manter":
            metodo = "manter o Yahoo"
        else:
            metodo = "remetida ao E10 (subscrição na janela)"
        ret_prop = linha["return"] if linha else (ret_y if dec == "manter" else None)
        evidencia = (f"E03b {it['id']} ({it['pendencia']}), {a['ticker']} {fd}, janela {a['entry']} a {a['exit']}: {it['achado']} "
                     f"Proventos pelo aviso: {prov_txt}." + (f" Eventos em ações: {acoes_txt}." if acoes_txt else "")
                     + f" Série B3: {b3_txt}. Yahoo (valor equivalente ao fator): {y_txt}. Documentos RAD/CVM: {doc_txt}. "
                     f"Retorno Yahoo {pct(ret_y)}; série B3 {pct(ret_b3)}; proposto {pct(ret_prop)} ({metodo}). "
                     f"Retorno conhecido na saída ({a['exit']}); evidência disponível em {disp}.")
        if linha:
            linhas.append(dict(company_id=cid, formation_date=fd, entry=a["entry"], exit=a["exit"], evidence=evidencia,
                               provider_symbol=a["provider_symbol"], correction_type=dec, **linha))
        decisoes.append(dict(id=it["id"], pendencia=it["pendencia"], company_id=cid, formation_date=fd, ticker=a["ticker"],
                             provider_symbol=a["provider_symbol"], na_base_v9=a["na_base_v9"], entry=a["entry"], exit=a["exit"], decisao=dec,
                             correction_type=dec if linha else None, retorno_yahoo=ret_y, retorno_b3=ret_b3, retorno_proposto=ret_prop,
                             dif_proposto_yahoo_pp=(ret_prop - ret_y) * 100 if ret_prop is not None else None,
                             situacao_serie_b3=s["situacao_b3"], proventos_aviso=prov_txt, eventos_acoes=acoes_txt or None, valor_serie_b3=b3_txt,
                             valor_yahoo=y_txt, falhas_serie_b3="; ".join(falhas) or None, documentos=", ".join(docs),
                             data_disponibilidade_evidencia=disp, evidencia=evidencia))
    c = pl.DataFrame(linhas).select(COLUNAS).sort("formation_date", "company_id")
    c.write_csv(PASTA / "correcoes.csv")
    c.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date()).write_parquet(
        PASTA / "correcoes.parquet")
    d = pl.DataFrame(decisoes).sort("formation_date", "company_id")
    d.write_csv(PASTA / "decisoes.csv")
    with pl.Config(tbl_rows=50, tbl_width_chars=220, fmt_str_lengths=20):
        print(d.select("id", "ticker", "formation_date", "decisao", "retorno_yahoo", "retorno_b3", "retorno_proposto", "dif_proposto_yahoo_pp",
                       "data_disponibilidade_evidencia"))
    print(d.group_by("decisao").len().sort("decisao"))


if __name__ == "__main__":
    main()
