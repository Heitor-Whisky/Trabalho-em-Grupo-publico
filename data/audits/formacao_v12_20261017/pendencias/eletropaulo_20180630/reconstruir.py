"""Pendência Eletropaulo 30/06/2018 (formação v12): reconstrução documental da janela ELPL3.B3 2018-07-02 a 2018-10-01.

A janela fica `adjustment_break_in_window` na formação v11.2 e na trava da v12: a série B3 do ELPL3 quebra em 01/08/2018 (marca ex
S, `spinoff_or_subscription`, distribuição 130 -> 131), que é o aumento de capital por subscrição privada aprovado na RCA de
26/07/2018 (R$ 45,22 por ação, 0,201911410043 nova ação por ação, data com 31/07/2018). O E10 da revisão v11 (subscrições pelo
preço observado dos direitos) rodou sobre a formação v9, em que esta formação não existia (below_threshold até a regra de
liquidez do E20 da v11.2); por isso a quebra nunca foi avaliada. Aqui se aplica a mesma regra e a mesma fórmula do E10:
  saída = fechamento bruto x ações acumuladas + proventos B3 da janela + direitos por ação x fechamento observado do direito
          no último pregão do direito até a saída;
  entrada = fechamento bruto da série B3 na entrada; volumes = volume financeiro da série B3 nas pontas.
As cinco condições do E10 são conferidas e gravadas em resultado.json.

Executar da raiz do projeto (depois de baixar_lote.py, que traz os documentos da CVM para fontes/):
  python data/audits/formacao_v12_20261017/pendencias/eletropaulo_20180630/reconstruir.py
Entradas (só leitura):
  data/audits/formacao_v12_20261017/resultado_trava/retornos_formacao.parquet  (pontas da janela na trava v12)
  data/audits/formacao_v12_20261017/candidatos/series_b3_formacao_v12.parquet   (série B3 do ELPL3 usada pela formação)
  data/research/serie_b3_20261002/series_b3.parquet                              (log_gross, para o ruído do E04 iii)
  data/research/precos_yahoo_20261003/precos.parquet                             (^BVSP, para o retorno anormal)
  data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2018.parquet     (ELPL1 e pontas do ELPL3)
  data/research/eventos_b3_20261002/respostas/{supplement,cash}_ELPL*.json       (subscrição e proventos da B3)
  data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet            (esquema e ordem das colunas)
  fontes/ e fontes.json desta pasta (aviso aos acionistas com a proporção)
Saídas nesta pasta: correcao_proposta.parquet (uma linha, esquema de correcoes_v11_2.parquet), precos_janela.csv (série do
ELPL3 na janela), direito_elpl1.csv (pregões do ELPL1), resultado.json.
"""
import hashlib
import json
import re
from datetime import date
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
ROOT = O.parents[4]
RET = ROOT / "data/audits/formacao_v12_20261017/resultado_trava/retornos_formacao.parquet"
SERIE = ROOT / "data/audits/formacao_v12_20261017/candidatos/series_b3_formacao_v12.parquet"
SERIE_LOG = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"
YAHOO = ROOT / "data/research/precos_yahoo_20261003/precos.parquet"
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2018.parquet"
SUPP = ROOT / "data/research/eventos_b3_20261002/respostas/supplement_ELPL.json"
CASH = ROOT / "data/research/eventos_b3_20261002/respostas/cash_ELPL_1.json"
MODELO = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
AVISO = O / "fontes/CVM_ELETROPAULO_2018-07-27_Aviso_aumento_capital_outros.pdf"
AVISO_TXT = O / "textos/CVM_ELETROPAULO_2018-07-27_Aviso_aumento_capital_outros.txt"

CID, FD, SYM, ON, DIR = "BR_CVM_014176", date(2018, 6, 30), "ELPL3.B3", "ELPL3", "ELPL1"
PROPORCAO = 0.201911410043  # aviso aos acionistas de 27/07/2018 (protocolo 634167), item 5.2
TICK = 0.01


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(p):
    return Path(p).relative_to(ROOT).as_posix()


def main():
    w = pl.scan_parquet(RET).filter((pl.col("company_id") == CID) & (pl.col("formation_date") == FD)).collect()
    assert w.height == 1, w
    w = w.row(0, named=True)
    entry, exit_ = w["entry"], w["exit"]
    assert w["provider_symbol"] == SYM and w["return_status"] == "adjustment_break_in_window", w

    s = (pl.scan_parquet(SERIE).filter((pl.col("provider_symbol") == SYM) & pl.col("date").is_between(entry, exit_))
         .collect().sort("date"))
    s.write_csv(O / "precos_janela.csv")
    e0, e1 = s.row(0, named=True), s.row(-1, named=True)
    assert e0["date"] == entry and e1["date"] == exit_
    # condição 5: uma única quebra na janela, só explicada pela subscrição (sem cisão, sem provento nem evento em ações)
    quebras = s.filter(pl.col("break_reason").is_not_null())
    segs = s["adjustment_segment"].unique().sort().to_list()
    so_s = (quebras.height == 1 and quebras["break_reason"][0] == "spinoff_or_subscription" and "S" in (quebras["ex_marks"][0] or "")
            and not re.search("[CDJRBG]", quebras["ex_marks"][0] or ""))
    data_ex = quebras["date"][0]
    proventos = float(s.filter(pl.col("date") > entry)["cash_per_share"].fill_null(0).sum())
    razao = float(s.filter(pl.col("date") > entry)["share_ratio"].fill_null(1).product())
    eventos = s.filter(pl.col("events").is_not_null() & (pl.col("events") != ""))

    # proventos e subscrição na B3
    cash = json.loads(CASH.read_text("utf8"))
    cash_2018 = re.findall(r"\d{2}/\d{2}/2018", json.dumps(cash, ensure_ascii=False))
    supp = json.loads(SUPP.read_text("utf8"))[0]["subscriptions"]
    sub = [x for x in supp if x["lastDatePrior"] == "31/07/2018"]
    assert len(sub) == 1
    pct_b3 = float(sub[0]["percentage"].replace(".", "").replace(",", "."))
    preco_sub = float(sub[0]["priceUnit"].replace(".", "").replace(",", "."))

    # condição 3: proporção no documento da CVM
    texto = re.sub(r"\s+", " ", AVISO_TXT.read_text("utf8"))
    trecho = re.search(r"Cada 1 \(uma\) ação ordinária conferirá ao seu titular o direito à subscrição de 0,201911410043 nova ação ordinária", texto)
    reg = {r["arquivo"]: r for r in json.loads((O / "fontes.json").read_text("utf8"))}
    aviso_reg = reg["fontes/" + AVISO.name]
    assert aviso_reg["sha256"] == sha(AVISO)

    # condição 1 e 2: direito negociado até a saída, fora do piso
    c = pl.scan_parquet(COTAHIST).filter(pl.col("ticker").is_in([ON, DIR])).collect().with_columns(pl.col("date").str.to_date())
    d = c.filter((pl.col("ticker") == DIR) & pl.col("share_spec").str.starts_with("DIR")).sort("date")
    d.select("date", "ticker", "bdi_code", "share_spec", "isin", "open", "high", "low", "close_raw", "quote_factor", "close_per_unit",
             "quantity", "trades_count", "volume", "dist_number", "source_file", "source_line", "source_sha256").write_csv(O / "direito_elpl1.csv")
    du = d.filter(pl.col("date") <= exit_).row(-1, named=True)
    preco_dir = du["close_per_unit"]
    on_e0 = c.filter((pl.col("ticker") == ON) & (pl.col("date") == entry)).row(0, named=True)
    on_e1 = c.filter((pl.col("ticker") == ON) & (pl.col("date") == exit_)).row(0, named=True)
    assert on_e0["close_raw"] == e0["close"] and on_e1["close_raw"] == e1["close"]
    vespera = s.filter(pl.col("date") < data_ex).row(-1, named=True)

    # condição 4: um tique x proporção / fechamento da véspera <= p95 do |retorno anormal| (250 pregões antes do ex, sem evento)
    mkt = (pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol") == "^BVSP").select("date", "adjusted_close").collect().sort("date")
           .with_columns((pl.col("adjusted_close") / pl.col("adjusted_close").shift(1)).log().alias("lr_mkt")))
    lg = (pl.scan_parquet(SERIE_LOG).filter((pl.col("provider_symbol") == SYM) & (pl.col("date") < data_ex))
          .select("date", "log_gross", "break_reason", "events").collect().sort("date").join(mkt.select("date", "lr_mkt"), on="date", how="left")
          .with_columns((pl.col("log_gross") - pl.col("lr_mkt")).alias("lr_anormal")))
    x = lg.filter(pl.col("break_reason").is_null() & (pl.col("events").is_null() | (pl.col("events") == "")) & pl.col("lr_anormal").is_not_null()).tail(250)
    p95 = float(x["lr_anormal"].abs().quantile(0.95))
    tick_vespera = TICK * PROPORCAO / vespera["close"]
    banda_pp = 100 * TICK * PROPORCAO / e0["close"]

    entry_adj = float(e0["close"])
    valor_dir = PROPORCAO * preco_dir
    exit_adj = float(e1["close"]) * razao + proventos + valor_dir
    ret = exit_adj / entry_adj - 1
    ret_sem = (float(e1["close"]) * razao + proventos) / entry_adj - 1
    cond = {"1_direito_negociou_ate_a_saida": du["date"] <= exit_ and du["trades_count"] > 0,
            "2_fora_do_piso": not (preco_dir <= TICK and banda_pp > 1.0),
            "3_proporcao_em_documento_cvm": bool(trecho) and abs(pct_b3 / 100 - PROPORCAO) < 1e-12,
            "4_tique_x_proporcao_menor_que_p95": tick_vespera <= p95,
            "5_sem_outra_quebra": so_s and len(segs) == 2 and razao == 1.0 and eventos.height == 0 and not cash_2018}
    assert all(cond.values()), cond

    ev = (f"Pendência v12 eletropaulo_20180630 (regra e fórmula do E10, revisão v11): subscrição com direito negociado; saída = "
          f"fechamento bruto × ações acumuladas + proventos da B3 + {PROPORCAO:.12f} direito(s) {DIR} × fechamento observado "
          f"{preco_dir:.2f} ({du['date']}). Entrada R$ {entry_adj:.2f} em {entry} ({ON}, COTAHIST {on_e0['source_file']} linha "
          f"{on_e0['source_line']}, R$ {e0['financial_volume']:.0f}); saída R$ {e1['close']:.2f} em {exit_} ({ON}, linha "
          f"{on_e1['source_line']}, R$ {e1['financial_volume']:.0f}) × {razao:g} + proventos B3 R$ {proventos:g} (nenhum provento do ELPL "
          f"em 2018, cash_ELPL_1.json sha256 {sha(CASH)[:16]}…); {DIR} (DIR ORD NM, {du['isin']}) negociou de {d['date'][0]} a "
          f"{d['date'][-1]} ({d.height} pregões, {int(d['trades_count'].sum())} negócios), último pregão até a saída {du['date']} a "
          f"R$ {preco_dir:.2f} ({du['trades_count']} negócios, linha {du['source_line']}). Aumento de capital da RCA de 26/07/2018: "
          f"R$ {preco_sub:.2f} por ação, data com 31/07/2018, ex 01/08/2018 (marca S, distribuição COTAHIST {on_e0['dist_number']}→{on_e1['dist_number']}, "
          f"única quebra da janela); proporção 0,201911410043 nova ação por ação no Aviso aos Acionistas de 27/07/2018, item 5.2 "
          f"(RAD/CVM protocolo 634167, {AVISO.name}, sha256 {aviso_reg['sha256'][:16]}…), igual à da B3 (supplement_ELPL.json, "
          f"{pct_b3:.11f} %). Tique × proporção ÷ entrada {banda_pp:.4f} pp (não é piso); tique × proporção ÷ véspera "
          f"{tick_vespera:.2e} ≤ p95 do |retorno anormal| {p95:.4f}. Retorno sem o direito {100 * ret_sem:.4f} %; proposto "
          f"{100 * ret:.4f} %. Não é saída por OPA: a obrigação de compra das ações remanescentes da OPA de controle (art. 32-A da "
          f"ICVM 361, R$ 45,22 + Selic) terminou em 04/07/2018 (comunicados de 27/06, 06/07 e 13/07/2018) e o papel seguiu "
          f"negociado; a OPA de saída é a de 2019 (E08). Retorno conhecido na saída ({exit_}); evidência disponível em "
          f"{aviso_reg['data_disponibilidade']}.")
    modelo = pl.read_parquet(MODELO)
    row = {"company_id": CID, "formation_date": FD, "entry": entry, "exit": exit_, "entry_adjusted": entry_adj, "exit_adjusted": exit_adj,
           "entry_volume": float(e0["financial_volume"]), "exit_volume": float(e1["financial_volume"]), "entry_segment": None,
           "exit_segment": None, "evidence": ev, "return": ret, "provider_symbol": SYM, "correction_type": "documental"}
    out = pl.DataFrame([row], schema=modelo.schema).select(modelo.columns)
    out.write_parquet(O / "correcao_proposta.parquet")
    res = {"company_id": CID, "formation_date": str(FD), "provider_symbol": SYM, "entrada": str(entry), "saida": str(exit_),
           "status_trava_v12": w["return_status"], "decisao": "corrigir (documental, regra E10)", "retorno": ret, "retorno_sem_direito": ret_sem,
           "entry_adjusted": entry_adj, "exit_adjusted": exit_adj, "fechamento_saida": e1["close"], "valor_direitos_por_acao": valor_dir,
           "direito": {"ticker": DIR, "isin": du["isin"], "ultimo_pregao": str(du["date"]), "fechamento": preco_dir,
                       "pregoes": d.height, "negocios": int(d["trades_count"].sum())},
           "subscricao": {"proporcao": PROPORCAO, "preco": preco_sub, "data_com": "2018-07-31", "data_ex": str(data_ex),
                          "percentual_b3": pct_b3},
           "condicoes": cond, "ruido_p95": p95, "ruido_n": x.height, "tick_x_prop_sobre_vespera": tick_vespera, "banda_um_tick_pp": banda_pp,
           "segmentos_na_janela": segs, "proventos_janela": proventos, "acoes_por_acao_inicial": razao,
           "entradas": {rel(p): sha(p) for p in [RET, SERIE, SERIE_LOG, YAHOO, COTAHIST, SUPP, CASH, MODELO, AVISO]}}
    (O / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: res[k] for k in ["entrada", "saida", "retorno", "retorno_sem_direito", "condicoes", "ruido_p95"]}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
