"""E17a, passo 4: decisão das 74 janelas do grupo "acoes" da triagem v11.1, correções no esquema do E03b, conferência na formação e
resultado.

Executar da raiz (P314, PYTHONUTF8=1), depois de diagnosticar.py, listar_ipe.py e baixar_documentos.py:
    python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/decidir.py

Para cada janela (eventos_documentados.py traz o evento, a razão documentada, os protocolos e os trechos conferidos):
  1. Evento na data da quebra: COTAHIST à vista (mudança de dist_number, marca ex B/G no share_spec) e razão de escala dos preços
     brutos, (P_véspera - D) / P_dia (tmp/quebras.parquet). Proporção documentada pelo aviso, fato relevante ou ata (RAD/CVM);
     a execução falha se um trecho não estiver no texto do protocolo ou se o sha256 do arquivo não conferir com fontes.json.
  2. Série B3 ligada através da quebra (convenção documental do E03b): retorno = (P_saída x ações acumuladas + proventos em
     dinheiro da B3 na janela, por ação possuída na data com, somados em caixa, sem reinvestimento) / P_entrada - 1, com P os
     fechamentos brutos da COTAHIST nas pontas. Ações acumuladas: os eventos em ações registrados pela B3 na janela (share_ratio da
     série) e os documentados nas quebras. Provento no mesmo pregão de um evento sem registro: por ação antiga (data com igual à do
     evento), salvo indicação do documento. Quando o documento dá outro valor por ação que a série B3, vale o documento.
  3. Comparação com o retorno do Yahoo da formação v11 (diferença em pp). Também se calcula a ligação na convenção reinvestida (a do
     Yahoo e da série B3) e a decomposição diária da diferença (ações/barra e provento, como na v9), que localiza o dia e a causa.
  4. Decisão (critérios do projeto): |dif| <= 1 pp -> "concordante" (Yahoo mantido; a quebra só impedia a comparação). Acima de
     1 pp, a decisão vem do diagnóstico registrado em eventos_documentados.py ("documental", "manter" ou "suspender"); a execução
     falha se faltar. documental: pontas = fechamentos brutos da COTAHIST, volume positivo nas duas pontas, valor com o evento
     documentado. Sem documento da proporção e |dif| <= 1 pp pela razão de escala: "concordante" com a nota "proporção inferida da
     escala, sem documento" (não ocorre nesta execução: todas as 73 têm documento).
  IFCM3 2025-09-30 fica com o tema E17c (decisão "remetida_E17c", sem linha de correção).

Saídas (nesta pasta): decisoes.csv, correcoes.csv e correcoes.parquet (colunas exatas do E03b), resultado.json, tmp/dias.csv,
tmp/conferencia_formacao.json e manifest.json.
"""
import hashlib
import json
import math
import sys
from datetime import date
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections  # noqa: E402

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from eventos_documentados import E as EVENTOS  # noqa: E402

TMP = PASTA / "tmp"
REL = str(PASTA.relative_to(ROOT)).replace("\\", "/")
FORMACAO = ROOT / "data/audits/formacao_v11_20261004/resultado/retornos_formacao.parquet"
FORMACAO_SEM = ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet"
CORRECOES_V11 = ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
TRIAGEM = ROOT / "data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv"
KEY = ["company_id", "formation_date"]
COLUNAS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
           "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]
LIMITE_PP = 1.0
DIA_RELEVANTE = 0.003  # 0,3% em log: dias listados na decomposição
FORA = {("BR_CVM_025747", "2025-09-30"): "IFCM3 2025-09-30: tratada pelo tema E17c (exceção da tarefa)"}


def br(x, casas=4):
    return "NA" if x is None else f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(x):
    return "NA" if x is None else f"{100 * x:.4f} %".replace(".", ",")


def cotahist(ticker, dia):
    d = date.fromisoformat(str(dia))
    q = pl.read_parquet(VISTA / f"COTAHIST_VISTA_{d.year}.parquet").filter(
        (pl.col("ticker") == ticker) & (pl.col("date") == d.isoformat()) & (pl.col("market_type_code") == "010"))
    if q.height != 1:
        raise ValueError(f"COTAHIST: {q.height} linhas para {ticker} em {d}")
    return q.to_dicts()[0]


def conferir_documentos(chave, ev, fontes):
    out = []
    for p in ev["docs"]:
        if p not in fontes:
            raise ValueError(f"{chave}: documento {p} sem registro em fontes.json")
        if hashlib.sha256((PASTA / fontes[p]["arquivo"]).read_bytes()).hexdigest() != fontes[p]["sha256"]:
            raise ValueError(f"{chave}: documento {p} com sha256 diferente do registrado")
    faltam = []
    trechos = list(ev["trechos"]) + [(v[2], v[1]) for v in []]
    for trecho, prot in trechos:
        if prot not in ev["docs"]:
            raise ValueError(f"{chave}: trecho de protocolo fora da lista de documentos ({prot})")
        txt = (PASTA / "textos" / (Path(fontes[prot]["arquivo"]).stem + ".txt")).read_text(encoding="utf-8")
        achou = " ".join(trecho.split()) in " ".join(txt.split())
        if not achou:
            faltam.append(f"{prot}: '{trecho}'")
        out.append(dict(protocolo=prot, trecho=trecho, encontrado=achou))
    return out, faltam


def ligar(p0, p1, eventos, proventos):
    """Convenção documental (E03b): (P1 * prod(razões) + soma D_j * ações possuídas no ex de j) / P0 - 1, sem reinvestimento.
    eventos: [(data, razão)]; proventos: [(data, D por ação vigente, por_acao_nova)]."""
    total = math.prod(r for _, r in eventos) if eventos else 1.0
    caixa = 0.0
    for d, valor, nova in proventos:
        acum = 1.0
        for de, r in eventos:
            if de < d or (de == d and nova):
                acum *= r
        caixa += valor * acum
    return (p1 * total + caixa) / p0 - 1, caixa, total


def decompor(barras, razao, caixa, novas):
    """Decomposição diária (v9) da diferença em log entre a ligação documentada reinvestida e o Yahoo, nos pregões da B3:
    ações/barra = ln(razão) - ln(k_véspera / k_dia), k = COTAHIST / fechamento do Yahoo; provento = -ln(1 - D/P_véspera) -
    ln(f_dia / f_véspera), f = ajustado / fechamento do Yahoo. A soma dos dias é ln(1 + ligado reinvestido) - ln(1 + Yahoo).
    Um pregão da B3 sem barra do Yahoo junta-se ao pregão seguinte com barra (a soma continua exata)."""
    out, acc = [], None
    ancora = barras[0]
    for a, b in zip(barras[:-1], barras[1:]):
        d = b["date"]
        r = razao.get(d, 1.0)
        dv = caixa.get(d, 0.0) * (r if d in novas else 1.0)
        doc = math.log(b["P"] * r / (a["P"] - dv))
        prov_doc = -math.log(1 - dv / a["P"])
        if acc is None:
            acc = dict(doc=0.0, lnr=0.0, prov=0.0, r=1.0, dv=0.0, dias=[])
        acc["doc"] += doc
        acc["lnr"] += math.log(r)
        acc["prov"] += prov_doc
        acc["r"] *= r
        acc["dv"] += dv
        acc["dias"].append(str(d))
        if b["A"] is None or b["C"] is None:
            continue
        yah = math.log(b["A"] / ancora["A"])
        fy = (ancora["P"] / ancora["C"]) / (b["P"] / b["C"])
        gy = (b["A"] / b["C"]) / (ancora["A"] / ancora["C"])
        out.append(dict(data=d, pregoes_b3=",".join(acc["dias"]), ligado_log=acc["doc"], yahoo_log=yah, dif_log=acc["doc"] - yah,
                        acoes_barra_log=acc["lnr"] - math.log(fy), provento_log=acc["prov"] - math.log(gy), razao_documentada=acc["r"],
                        fator_acoes_yahoo=fy, provento=acc["dv"], fator_provento_yahoo=gy, P_vespera=ancora["P"], P_dia=b["P"],
                        C_vespera=ancora["C"], C_dia=b["C"], volume_yahoo_dia=b["yv"]))
        ancora, acc = b, None
    if acc is not None:
        raise ValueError("última barra da B3 sem barra do Yahoo")
    return out


def main():
    fontes = {f["protocolo_ipe"]: f for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    J = pl.read_parquet(TMP / "janelas.parquet")
    Q = pl.read_parquet(TMP / "quebras.parquet")
    B = pl.read_parquet(TMP / "barras.parquet")
    tri = pl.read_csv(TRIAGEM, infer_schema_length=0).filter(pl.col("grupo") == "acoes")
    form = pl.read_parquet(FORMACAO_SEM).with_columns(pl.col("formation_date").cast(pl.String))
    if set(EVENTOS) | set(FORA) != set(J.select(KEY).rows()) or len(EVENTOS) + len(FORA) != J.height:
        raise ValueError("eventos documentados diferentes das 74 janelas")
    linhas, decisoes, itens, dias_all, faltas = [], [], [], [], []
    for n, w in enumerate(tri.select(KEY).rows(named=True), start=1):
        cid, fd = w["company_id"], w["formation_date"]
        iid = f"E17a-{n:02d}"
        j = J.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        f = form.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        assert f["provider_symbol"] == j["provider_symbol"] and f["entry"] == j["entry"] and f["exit"] == j["exit"]
        ry = f["return_yahoo_adj"]
        assert abs(ry - j["retorno_yahoo"]) < 1e-12
        base = dict(id=iid, company_id=cid, formation_date=fd, ticker=j["ticker"], provider_symbol=j["provider_symbol"], entry=str(j["entry"]),
                    exit=str(j["exit"]), retorno_yahoo=ry)
        if (cid, fd) in FORA:
            decisoes.append(base | dict(evento="ver tema E17c", decisao="remetida_E17c", rotulo_sugerido=None, motivo=FORA[(cid, fd)]))
            itens.append(dict(id=iid, company_id=cid, ticker=j["ticker"], data_formacao=fd, decisao="remetida_E17c", achado=FORA[(cid, fd)],
                              valor_original=ry, valor_proposto=None, evidencias={}))
            continue
        ev = EVENTOS[(cid, fd)]
        trechos, faltam = conferir_documentos(iid, ev, fontes)
        faltas += [f"{iid} {j['ticker']} {fd}: {x}" for x in faltam]
        b = B.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).sort("date")
        q = Q.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).sort("data_quebra")
        dentro = b.filter(pl.col("date") > j["entry"])
        registrados = [(d, v) for d, v in dentro.filter(pl.col("share_ratio") != 1).select("date", "share_ratio").rows()]
        documentados = [(date.fromisoformat(d), r) for d, r in ev["eventos"]]
        remanescentes = [date.fromisoformat(d) for d in ev.get("remanescentes", [])]
        quebras = q["data_quebra"].to_list()
        # Cada quebra tem um evento documentado ou é marca remanescente; nenhum evento documentado fora de uma quebra.
        if sorted(quebras) != sorted([d for d, _ in documentados] + remanescentes):
            raise ValueError(f"{iid}: quebras {quebras} e eventos documentados {documentados} + remanescentes {remanescentes} não conferem")
        eventos = sorted(registrados + documentados)
        prov_doc = {date.fromisoformat(d): v for d, v in ev.get("proventos_doc", {}).items()}
        prov_b3 = [(d, v) for d, v in dentro.filter(pl.col("cash_per_share") > 0).select("date", "cash_per_share").rows()]
        for d in prov_doc:
            if d not in [x for x, _ in prov_b3]:
                raise ValueError(f"{iid}: provento do documento em {d} sem provento da B3 no pregão")
        novas = {date.fromisoformat(d) for d in ev.get("por_acao_nova", [])}
        proventos = [(d, prov_doc[d][0] if d in prov_doc else v, d in novas) for d, v in prov_b3]
        pe, px = b.filter(pl.col("date") == j["entry"]).row(0, named=True), b.filter(pl.col("date") == j["exit"]).row(0, named=True)
        p0, p1 = pe["close_per_unit"], px["close_per_unit"]
        lig, caixa, acoes_total = ligar(p0, p1, eventos, proventos)
        sem_doc = ligar(p0, p1, registrados, proventos)[0]
        barras = [dict(date=r["date"], P=r["close_per_unit"], C=r["y_close"], A=r["y_adj"], yv=r["y_vol"])
                  for r in b.filter(pl.col("close_per_unit").is_not_null()).iter_rows(named=True)]
        assert barras[0]["date"] == j["entry"] and barras[-1]["date"] == j["exit"]
        razao = dict(eventos)
        caixa_dia = {d: v for d, v, _ in proventos}
        dias = decompor(barras, razao, caixa_dia, novas)
        rei = math.exp(sum(x["ligado_log"] for x in dias)) - 1
        soma = sum(x["dif_log"] for x in dias)
        assert abs(soma - (math.log(1 + rei) - math.log(1 + ry))) < 1e-9, (iid, soma)
        dif_pp = (lig - ry) * 100
        dif_rei_pp = (rei - ry) * 100
        escala = "; ".join(f"{d}: {br(e, 6)}" for d, e in q.select("data_quebra", "proporcao_escala").rows())
        fator_y = "; ".join(f"{d}: {br(e, 6)}" for d, e in q.select("data_quebra", "fator_yahoo_mediana").rows())
        prop_doc = "; ".join(f"{d}: {br(r, 11)}" for d, r in documentados) or None
        dias_rel = [x for x in dias if abs(x["dif_log"]) > DIA_RELEVANTE or abs(x["acoes_barra_log"]) > DIA_RELEVANTE or abs(x["provento_log"]) > DIA_RELEVANTE]
        dias_txt = " | ".join(f"{x['data']}: dif {br(100 * x['dif_log'], 2)}% (ações/barra {br(100 * x['acoes_barra_log'], 2)}%, fator do Yahoo "
                              f"{br(x['fator_acoes_yahoo'], 6)} contra razão {br(x['razao_documentada'], 6)}; provento {br(100 * x['provento_log'], 2)}%, "
                              f"D = R$ {br(x['provento'], 6)}, fator de provento do Yahoo {br(x['fator_provento_yahoo'], 6)})" for x in dias_rel) or "nenhum"
        for x in dias:
            dias_all.append(dict(id=iid, company_id=cid, formation_date=fd, ticker=j["ticker"], **x))
        # ---------------------------------------------------------------- decisão
        if abs(dif_pp) <= LIMITE_PP:
            dec, rot = "concordante", "concordante"
            motivo = (f"|diferença| = {br(abs(dif_pp), 3)} pp <= 1 pp: Yahoo mantido; a quebra da série B3 só impedia a comparação "
                      f"(evento documentado: {ev['evento']})."
                      + "".join(f" Provento de {d} pelo documento (protocolo {v[1]}): {v[2]}." for d, v in sorted(ev.get("proventos_doc", {}).items())))
        elif "decisao" in ev:
            dec, rot, motivo = ev["decisao"], ev["rotulo"], ev["motivo"]
        else:
            dec, rot, motivo = "pendente", None, "diferença acima de 1 pp sem diagnóstico registrado"
        linha = None
        metodo = "Yahoo mantido"
        if dec == "documental":
            t0, t1 = pe["source_ticker"], px["source_ticker"]
            c0, c1 = cotahist(t0, j["entry"]), cotahist(t1, j["exit"])
            assert abs(c0["close_per_unit"] - p0) < 1e-12 and abs(c1["close_per_unit"] - p1) < 1e-12
            if not (c0["quantity"] > 0 and c1["quantity"] > 0):
                raise ValueError(f"{iid}: documental sem volume B3 nas duas pontas")
            ent, sai = p0, p1 * acoes_total + caixa
            linha = dict(entry_adjusted=ent, exit_adjusted=sai, entry_volume=int(c0["quantity"]), exit_volume=int(c1["quantity"]),
                         entry_segment=int(pe["adjustment_segment"]), exit_segment=int(px["adjustment_segment"]), **{"return": sai / ent - 1})
            assert abs(linha["return"] - lig) < 1e-12
            metodo = (f"documental: entrada R$ {br(ent, 4)} ({t0}, COTAHIST {c0['source_file']} linha {c0['source_line']}, {c0['quantity']} ações); "
                      f"saída R$ {br(p1, 4)} ({t1}, linha {c1['source_line']}, {c1['quantity']} ações) × {br(acoes_total, 11)} ações + proventos "
                      f"R$ {br(caixa, 9)} por ação inicial, sem reinvestimento")
        elif dec == "suspender":
            linha = dict(entry_adjusted=None, exit_adjusted=None, entry_volume=None, exit_volume=None, entry_segment=None, exit_segment=None,
                         **{"return": None})
            metodo = "suspensa"
        proposto = linha["return"] if linha else (None if dec == "pendente" else ry)
        docs_txt = "; ".join(f"protocolo {p} ({fontes[p]['data_disponibilidade']}, {fontes[p]['arquivo']}, sha256 {fontes[p]['sha256'][:16]}…)"
                             for p in ev["docs"])
        # Disponibilidade: o último documento cujo valor entra no retorno (todos os protocolos de docs trazem razão, data ex ou provento).
        disp = max(fontes[p]["data_disponibilidade"] for p in ev["docs"])
        assert disp <= str(j["exit"]), (iid, disp)
        prov_txt = " | ".join(f"{d}: R$ {br(v, 9)}" + (" (documento; série B3 R$ " + br(dict(prov_b3)[d], 9) + ")" if d in prov_doc else " (B3)")
                              + (" por ação nova" if nv else "") for d, v, nv in proventos) or "nenhum"
        evid = (f"E17a {iid}, {j['ticker']} {fd}, janela {j['entry']} a {j['exit']}: quebra da série B3 em {', '.join(map(str, quebras))} "
                f"(motivo unrecorded_stock_event; marcas ex {', '.join(q['marcas_ex'].to_list())}). Evento: {ev['evento']}. "
                f"Proporção documentada: {prop_doc or 'nenhuma (marca remanescente, sem evento novo)'}; razão de escala dos preços brutos {escala}; "
                f"fator de ações do Yahoo (mediana de k) {fator_y}. Eventos registrados pela B3 na janela: "
                f"{'; '.join(f'{d} {br(v, 9)}' for d, v in registrados) or 'nenhum'}. Proventos em dinheiro na janela: {prov_txt}. "
                f"Documentos RAD/CVM: {docs_txt}. Série B3 ligada (COTAHIST {br(p0, 4)} -> {br(p1, 4)}, ações acumuladas {br(acoes_total, 9)}, "
                f"proventos somados R$ {br(caixa, 6)}): {pct(lig)} (reinvestida {pct(rei)}); Yahoo {pct(ry)}; diferença {br(dif_pp, 3)} pp "
                f"(reinvestida {br(dif_rei_pp, 3)} pp). Dias com diferença ou componente acima de 0,3%: {dias_txt}. Decisão: {dec} ({motivo}) "
                f"Proposto: {pct(proposto) if dec not in ('suspender', 'pendente') else 'NA'} ({metodo}). Retorno conhecido na saída ({j['exit']}); "
                f"evidência disponível em {disp}.")
        if linha:
            linhas.append(dict(company_id=cid, formation_date=fd, entry=str(j["entry"]), exit=str(j["exit"]), evidence=evid,
                               provider_symbol=j["provider_symbol"], correction_type="suspend" if dec == "suspender" else dec, **linha))
        decisoes.append(base | dict(
            evento=ev["evento"], datas_quebra="; ".join(map(str, quebras)), marcas_ex="; ".join(q["marcas_ex"].to_list()),
            proporcao_documentada=prop_doc, proporcao_escala=escala, fator_yahoo=fator_y,
            eventos_registrados_b3="; ".join(f"{d} {br(v, 9)}" for d, v in registrados) or None, proventos=prov_txt,
            retorno_b3_ligado=lig, retorno_b3_ligado_reinvestido=rei, retorno_sem_evento_documentado=sem_doc, diferenca_pp=dif_pp,
            diferenca_reinvestida_pp=dif_rei_pp, decisao=dec, rotulo_sugerido=rot, correction_type=("suspend" if dec == "suspender" else dec) if linha else None,
            retorno_proposto=proposto, documento=", ".join(ev["docs"]), data_disponibilidade_evidencia=disp, motivo=motivo,
            dias_relevantes=dias_txt, evidencia=evid))
        itens.append(dict(id=iid, company_id=cid, ticker=j["ticker"], data_formacao=fd, provider_symbol=j["provider_symbol"],
                          janela=[str(j["entry"]), str(j["exit"])], decisao=dec, rotulo_sugerido=rot, achado=f"{ev['evento']}. {motivo}",
                          valor_original=ry, valor_proposto=proposto, retorno_b3_ligado=lig, diferenca_pp=dif_pp,
                          evidencias=dict(quebras=[str(d) for d in quebras], proporcao_documentada=prop_doc, proporcao_escala=escala,
                                          fator_yahoo=fator_y, eventos_registrados_b3=[[str(d), v] for d, v in registrados],
                                          proventos=[[str(d), v, nv] for d, v, nv in proventos],
                                          pontas=dict(entrada=[str(j["entry"]), pe["source_ticker"], p0, pe["quantity"]],
                                                      saida=[str(j["exit"]), px["source_ticker"], p1, px["quantity"]]),
                                          dias_relevantes=[{k: (str(v) if isinstance(v, date) else v) for k, v in x.items()} for x in dias_rel],
                                          documentos=[dict(protocolo=p, arquivo=fontes[p]["arquivo"], sha256=fontes[p]["sha256"],
                                                           data_entrega=fontes[p]["data_disponibilidade"], url=fontes[p]["url"],
                                                           descricao=fontes[p]["descricao"]) for p in ev["docs"]],
                                          trechos_conferidos=trechos, texto=evid)))
    d = pl.DataFrame(decisoes, infer_schema_length=None)
    pl.DataFrame(dias_all, infer_schema_length=None).write_csv(TMP / "dias.csv")
    if faltas:
        print("TRECHOS NÃO ENCONTRADOS:\n  " + "\n  ".join(faltas))
    pend = d.filter(pl.col("decisao") == "pendente")
    with pl.Config(tbl_rows=80, tbl_width_chars=250, fmt_str_lengths=40):
        print(d.select("id", "ticker", "formation_date", "proporcao_documentada", "fator_yahoo", "retorno_yahoo", "retorno_b3_ligado",
                       "diferenca_pp", "diferenca_reinvestida_pp", "decisao"))
    if faltas or pend.height:
        for r in pend.iter_rows(named=True):
            print("PENDENTE", r["id"], r["ticker"], r["formation_date"], br(r["diferenca_pp"], 3), "pp |", r["dias_relevantes"])
        raise SystemExit("há trechos não encontrados ou janelas pendentes")
    gravar(d, linhas, itens)


def gravar(d, linhas, itens):
    c = pl.DataFrame(linhas, schema={"company_id": pl.String, "formation_date": pl.String, "entry": pl.String, "exit": pl.String,
                                     "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64, "entry_volume": pl.Int64, "exit_volume": pl.Int64,
                                     "entry_segment": pl.Int64, "exit_segment": pl.Int64, "evidence": pl.String, "return": pl.Float64,
                                     "provider_symbol": pl.String, "correction_type": pl.String}).select(COLUNAS).sort("formation_date", "company_id")
    c.write_csv(PASTA / "correcoes.csv")
    c.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date()).write_parquet(PASTA / "correcoes.parquet")
    cols = ["id", "company_id", "formation_date", "ticker", "provider_symbol", "entry", "exit", "evento", "datas_quebra", "marcas_ex",
            "proporcao_documentada", "proporcao_escala", "fator_yahoo", "eventos_registrados_b3", "proventos", "retorno_yahoo", "retorno_b3_ligado",
            "retorno_b3_ligado_reinvestido", "retorno_sem_evento_documentado", "diferenca_pp", "diferenca_reinvestida_pp", "decisao",
            "rotulo_sugerido", "correction_type", "retorno_proposto", "documento", "data_disponibilidade_evidencia", "motivo", "dias_relevantes", "evidencia"]
    d = d.select([c_ for c_ in cols if c_ in d.columns])
    d.write_csv(PASTA / "decisoes.csv")
    # ---------------------------------------------------------------- conferência na formação (só leitura)
    returns = pl.read_parquet(FORMACAO_SEM)
    conferencia = {}
    for nome, arq in [("csv", PASTA / "correcoes.csv"), ("parquet", PASTA / "correcoes.parquet")]:
        loaded = load_return_corrections(arq)
        applied = apply_return_corrections(returns, loaded, strict=True)
        hit = applied.join(loaded.select(KEY + ["correction_type", pl.col("return").alias("_proposto")]), on=KEY, how="inner")
        resto = applied.join(loaded.select(KEY), on=KEY, how="anti").join(returns.select(KEY + [pl.col("return_yahoo_adj").alias("_antes")]), on=KEY)
        priced = hit.filter(pl.col("correction_type") != "suspend")
        conferencia[nome] = {
            "linhas": loaded.height, "aplicadas": hit.height, "por_tipo": dict(hit.group_by("correction_type").len().sort("correction_type").iter_rows()),
            "retorno_igual_ao_proposto": bool((priced["return_yahoo_adj"] - priced["_proposto"]).abs().max() <= 1e-12) if priced.height else True,
            "original_igual_ao_yahoo": bool(hit.join(returns.select(KEY + [pl.col("return_yahoo_adj").alias("_y")]), on=KEY)
                                            .select(((pl.col("return_original") - pl.col("_y")).abs() <= 1e-15).all()).item()) if hit.height else True,
            "status_observed": bool((priced["return_status"] == "observed").all()) if priced.height else True,
            "negociadas_nas_pontas": bool((priced["entry_traded"] & priced["exit_traded"]).all()) if priced.height else True,
            "suspensas_sem_retorno": bool(hit.filter(pl.col("correction_type") == "suspend")["return_yahoo_adj"].is_null().all()),
            "demais_inalteradas": bool(resto.select(((pl.col("return_yahoo_adj") == pl.col("_antes"))
                                                     | (pl.col("return_yahoo_adj").is_null() & pl.col("_antes").is_null())).all()).item())}
    v11 = pl.read_parquet(CORRECOES_V11)
    nossas = pl.read_parquet(PASTA / "correcoes.parquet")
    sobrepostas = v11.join(nossas.select(KEY), on=KEY, how="semi").height
    juntas = pl.concat([v11.select(COLUNAS), nossas.select(COLUNAS).with_columns(pl.col("entry_volume", "exit_volume").cast(pl.Float64))],
                       how="vertical_relaxed")
    applied_all = apply_return_corrections(returns, juntas, strict=True)
    conferencia["junto_com_correcoes_v11"] = {"linhas_v11": v11.height, "linhas_e17a": nossas.height, "chaves_sobrepostas": sobrepostas,
                                              "aplicadas": int(applied_all["return_correction_type"].is_not_null().sum())}
    ok = all(v["retorno_igual_ao_proposto"] and v["original_igual_ao_yahoo"] and v["status_observed"] and v["negociadas_nas_pontas"]
             and v["suspensas_sem_retorno"] and v["demais_inalteradas"] and v["aplicadas"] == v["linhas"] for k, v in conferencia.items() if k in ("csv", "parquet"))
    if not ok or sobrepostas:
        raise ValueError("correções reprovadas na conferência: " + json.dumps(conferencia, ensure_ascii=False, default=str))
    (TMP / "conferencia_formacao.json").write_text(json.dumps(conferencia, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    trat = d.filter(pl.col("decisao") != "remetida_E17c")
    resumo = {"janelas": d.height, "companhias": d["company_id"].n_unique(), "por_decisao": dict(d.group_by("decisao").len().sort("decisao").iter_rows()),
              "por_rotulo": dict(trat.group_by("rotulo_sugerido").len().sort("rotulo_sugerido").iter_rows()),
              "abs_diferenca_pp": {"ate_0_1": int((trat["diferenca_pp"].abs() <= 0.1).sum()), "0_1_a_0_5": int(trat["diferenca_pp"].abs().is_between(0.1, 0.5, closed="right").sum()),
                                   "0_5_a_1": int(trat["diferenca_pp"].abs().is_between(0.5, 1.0, closed="right").sum()), "acima_de_1": int((trat["diferenca_pp"].abs() > 1).sum())},
              "correcoes": c.height, "correcoes_por_tipo": dict(c.group_by("correction_type").len().sort("correction_type").iter_rows())}
    resultado = {
        "tema": "E17a", "titulo": "Quebras da série B3 por evento em ações sem registro na B3 (unrecorded_stock_event) em janelas sem decisão",
        "data": str(date.today()), "pasta": REL,
        "insumo": "data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv, grupo = acoes (74 janelas, 46 companhias); IFCM3 2025-09-30 fica com o E17c",
        "criterios": {
            "evento": "COTAHIST à vista (dist_number, marca ex B/G no share_spec, razão de escala dos preços brutos) e proporção no aviso, fato relevante ou ata do RAD/CVM (índice IPE)",
            "ligacao": "convenção documental do E03b: fechamentos brutos da COTAHIST nas pontas x ações acumuladas + proventos em dinheiro da B3 (ou do documento, quando difere) somados em caixa, sem reinvestimento",
            "decisao": "|dif| <= 1 pp: concordante (Yahoo mantido); > 1 pp: dia e causa pela decomposição diária e pela fonte primária; documental, manter (yahoo_confirmado) ou suspender",
            "sem_documento": "proporção inferida da escala com |dif| <= 1 pp: concordante com nota (não ocorreu)"},
        "resumo": resumo, "itens": itens, "conferencia_formacao": conferencia,
        "alertas_sugeridos": {r["id"]: r["rotulo_sugerido"] for r in d.iter_rows(named=True)},
        "achados": [
            "Marca B remanescente (sem evento novo) quebra a série B3 no ex de um provento em dinheiro: RADL3 2020-09-25, SHUL4 2021-04-22, "
            "SHUL4 2022-04-20 e TRIS3 2025-12-29; nos quatro a razão do evento anterior registrada pela B3 confere com o documento.",
            "Deliberação diferente da proposta (vale a ata ou o aviso de aprovação, e o Yahoo confere): RCSL4 2017 (2,5:1), LLIS3 2017 (7:1), "
            "HRTP3 2014 (10:1), OIBR3 2023 (10:1), PDGR3 2025 (125:1); RADL3 2023 com data ex retificada para 22/05/2023.",
            "Série B3 soma parcelas a menos: CMIG3 03/05/2021 e 02/05/2022 e 27/06/2022 (metade), TRIS3 29/12/2025 (duas de três)."],
        "limitacoes": [
            "Sem verificação independente (a v9 exigia consenso).",
            "Proventos conferidos com documento só nas janelas diagnosticadas (as 4 corrigidas, CMIG3 2021 e TRIS3 2025); nas concordantes "
            "valem os da B3.",
            "Convenção documental do E03b (proventos somados em caixa, sem reinvestimento); na CMIG3 2022 a diferença para a reinvestida é de 0,2 pp.",
            "CPFE3 2015: cerca de 0,9 pp da correção vem das barras do Yahoo fora da COTAHIST nas pontas, além da bonificação omitida.",
            "Quatro atas digitalizadas sem texto (FJTA4 447141, GPCP3 792538, RSID3 446825, VIVR3 679306), nenhuma usada como fonte de trecho."],
        "arquivos": ["diagnosticar.py", "listar_ipe.py", "baixar_documentos.py", "trechos_candidatos.py", "eventos_documentados.py", "decidir.py",
                     "decisoes.csv", "correcoes.csv", "correcoes.parquet", "fontes.json", "fontes/", "textos/", "ipe_candidatos.csv", "ipe_indices.json",
                     "tmp/", "resultado.json", "manifest.json", "LEIA_ME.md"]}
    (PASTA / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    entradas = [TRIAGEM, FORMACAO, FORMACAO_SEM, CORRECOES_V11, ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"]
    manifest = {"executado_em": str(date.today()),
                "entradas": {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p) for p in entradas},
                "codigo": {p.name: sha(p) for p in [PASTA / "diagnosticar.py", PASTA / "listar_ipe.py", PASTA / "baixar_documentos.py",
                                                    PASTA / "trechos_candidatos.py", PASTA / "eventos_documentados.py", PASTA / "decidir.py",
                                                    ROOT / "marketdata/services/formation_panel.py"]},
                "saidas": {p.name: sha(p) for p in [PASTA / "decisoes.csv", PASTA / "correcoes.csv", PASTA / "correcoes.parquet", PASTA / "resultado.json",
                                                    TMP / "janelas.parquet", TMP / "quebras.parquet", TMP / "barras.parquet", TMP / "dias.csv",
                                                    TMP / "conferencia_formacao.json"]},
                "fontes": {f["arquivo"]: f["sha256"] for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}}
    (PASTA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False))
    print(json.dumps(conferencia, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
