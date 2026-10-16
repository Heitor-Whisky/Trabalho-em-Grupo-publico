"""E09: entradas propostas da lista explícita de sucessões (GOL e Azul), decisão por formação e resultado.json.

Executar da raiz do projeto, depois de analisar.py:
  python data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul/propor_sucessoes.py
Só lê: a COTAHIST à vista da v11 (pelas funções de analisar.py, com pl.scan_parquet e filtro por código), o calendário da
formação v9, as linhas da v9 (filtradas por companhia), o suplemento de eventos da B3 já guardado e fontes.json desta pasta.
Grava só nesta pasta: sucessoes.csv, candidatos_propostos.csv, decisoes_formacoes.csv e resultado.json.
"""
import hashlib
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
import analisar as A  # noqa: E402  (mesmas convenções da formação v9, conferidas em validacao_metodo.csv)

ROOT = Path.cwd()
REL = "data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul"
CUTOFF = "2026-10-01"
BDI_V1 = ["02", "05", "06", "07", "08"]
JUNCTION = 0.3  # limiar de quebra de linhagem da série B3 (data/research/serie_b3_recuperadas_20261003/construir.py)
FONTES = {r["arquivo"]: r for r in json.loads((O / "fontes.json").read_text("utf8"))}
SUPPLEMENT = "data/research/eventos_b3_recuperadas_20261003/respostas/supplement_AZUL.json"


def doc(name):
    r = FONTES[f"fontes/{name}"]
    return {"arquivo": f"{REL}/{r['arquivo']}", "sha256": r["sha256"], "url": r["url"], "data": r.get("data_disponibilidade")}


def ev(name):
    d = doc(name)
    return f"{d['arquivo']} (sha256 {d['sha256']}; publicado {d['data']})"


# ---------------------------------------------------------------- sucessões propostas (uma linha por troca de código)
SUCC = [
    {"company_id": "BR_CVM_019569", "empresa": "GOL LINHAS AEREAS INTELIGENTES S.A.", "ticker_antigo": "GOLL4", "ticker_novo": "GOLL54",
     "isin_antigo": "BRGOLLACNPR4", "isin_novo": "BRGOLLA01PR5", "classe_antiga": "PN", "classe_nova": "PN", "tipo": "mesma_classe",
     "acoes_novas_por_antiga": 1.0, "aplicar_fator_pela_lista": "nao (fator 1)", "fator_coberto_por_evento_b3": "não se aplica (fator 1)",
     "documento": "B3_OC_005-2025-VPE_GOL.pdf",
     "complementares": ["CVM_GOL_2025-06-06_Aviso_aumento_capital.pdf", "CVM_GOL_2026-03-26_FR_eficacia_incorporacao_v2.pdf"],
     "observacao": "B3 OC 005/2025-VPE (06/06/2025): a partir de 12/06/2025 (ex-direito de preferência) GOLL4 passa a GOLL54 (ISIN BRGOLLA01PR5) "
                   "com fator de cotação e lote de 1.000; mesma ação PN, sem troca de quantidade. A troca coincide com o ex-direito de "
                   "286.132,3243930590% a R$ 0,01 (GOLL2 negociado 12/06 a 09/07/2025), por isso a junção tem salto e quebra a janela que a "
                   "atravessa. valid_to = 27/03/2026, último pregão (fato relevante de 25/03/2026, v2 de 26/03/2026: incorporação pela GLA, "
                   "não listada, eficaz em 01/04/2026)."},
    {"company_id": "BR_CVM_024112", "empresa": "AZUL S.A.", "ticker_antigo": "AZUL4", "ticker_novo": "AZUL54",
     "isin_antigo": "BRAZULACNPR4", "isin_novo": "BRAZULA02PR3", "classe_antiga": "PN", "classe_nova": "PN", "tipo": "mesma_classe",
     "acoes_novas_por_antiga": 1.0, "aplicar_fator_pela_lista": "nao (fator 1)", "fator_coberto_por_evento_b3": "não se aplica (fator 1)",
     "documento": "B3_OC_024-2025-VPE_AZUL_Oferta_PT.pdf",
     "complementares": ["B3_CL_024-2025-VPE_AZUL_Oferta_EN.pdf", "CVM_AZUL_2025-12-22_FR_lancamento_oferta_v2.pdf"],
     "observacao": "B3 OC 024/2025-VPE (22/12/2025): a partir de 23/12/2025 AZUL4 passa a AZUL54 (ISIN BRAZULA02PR3) com fator de cotação e "
                   "lote de 10.000; preço de abertura = fechamento de 22/12/2025 x 10.000 (sem ajuste de evento). A troca ocorre na oferta "
                   "pública com prioridade aos acionistas (posição de 19/12/2025; até 478,627089 PN por PN a R$ 0,01014509), prioridade "
                   "não negociável; o primeiro pregão abriu a 0,40 por ação contra 0,81 (ln -0,706) e fechou a 0,34 (ln -0,868)."},
    {"company_id": "BR_CVM_024112", "empresa": "AZUL S.A.", "ticker_antigo": "AZUL54", "ticker_novo": "AZUL53",
     "isin_antigo": "BRAZULA02PR3", "isin_novo": "BRAZULA01OR8", "classe_antiga": "PN", "classe_nova": "ON", "tipo": "conversao_classe",
     "acoes_novas_por_antiga": 75.0, "aplicar_fator_pela_lista": "sim",
     "fator_coberto_por_evento_b3": "não: o suplemento da B3 (supplement_AZUL.json) não registra a conversão; o fator 75 vem só da lista",
     "documento": "B3_OC_004-2026-VNC_AZUL_Conversao_PN_ON.pdf",
     "complementares": ["CVM_AZUL_2026-01-12_AGE_ata_conversao.pdf", "CVM_AZUL_2026-01-12_AGESP_ata_conversao.pdf",
                        "CVM_AZUL_2026-01-13_FR_conversao_PN_ON.pdf"],
     "observacao": "B3 OC 004/2026-VNC (09/01/2026) e atas da AGE e da AGESP de 12/01/2026: conversão compulsória de todas as PN em ON, 75 ON "
                   "(AZUL53, ISIN BRAZULA01OR8, fator de cotação 1.000.000) por 1 PN (AZUL54); posição de 12/01/2026, AZUL54 deixa de "
                   "negociar em 13/01/2026 (evento B3 'Atualização de 7.500%'). Abertura de 13/01 = 99/1.000.000 x 75 = 0,007425 por PN "
                   "contra 0,00725 (ln +0,024); fechamento 41,25/1.000.000 x 75 (ln -0,852)."},
    {"company_id": "BR_CVM_024112", "empresa": "AZUL S.A.", "ticker_antigo": "AZUL53", "ticker_novo": "AZUL3",
     "isin_antigo": "BRAZULA01OR8", "isin_novo": "BRAZULACNOR7", "classe_antiga": "ON", "classe_nova": "ON", "tipo": "mesma_classe",
     "acoes_novas_por_antiga": 1.0 / 150000, "aplicar_fator_pela_lista": "nao (não reaplicar)",
     "fator_coberto_por_evento_b3": "sim: grupamento no suplemento da B3, ISIN BRAZULA01OR8, fator 0,00000666670, aprovado 25/03/2026, "
                                    "último dia com 17/04/2026",
     "documento": "CVM_AZUL_2026-03-25_FR_grupamento.pdf",
     "complementares": ["CVM_AZUL_2026-03-25_AGE_ata_grupamento150000.pdf", "CVM_AZUL_2026-03-04_FR_grupamento_cancelamento_bonus_v2.pdf"],
     "observacao": "Fato relevante e ata da AGE de 25/03/2026: grupamento de 150.000 ON em 1 ON, eficaz em 20/04/2026 (ajuste de posições até "
                   "17/04/2026), fator de cotação de 1.000.000 para 1 e código AZUL3 no lugar de AZUL53. O ISIN BRAZULACNOR7 do AZUL3 vem "
                   "da COTAHIST e do registro da B3 da subscrição de 26/05/2026, não do texto do fato relevante. Salto da junção com o "
                   "fator: ln -0,054 (fechamento) e -0,072 (abertura)."},
]
# Evento no mesmo código (não é sucessão; registrado para o implementador)
SAME_CODE = {"company_id": "BR_CVM_024112", "ticker": "AZUL53", "isin": "BRAZULA01OR8", "evento": "grupamento 75:1",
             "ultimo_dia_com": "2026-02-18", "primeiro_pregao_ex": "2026-02-19", "fator": 1 / 75,
             "registro_b3": "suplemento B3: fator 0,01333333334, aprovado 12/02/2026, último dia com 18/02/2026",
             "documento": "CVM_AZUL_2026-02-12_AGE_ata_grupamento75.pdf"}


def succession_rows(q, sessions):
    rows = []
    for s in SUCC:
        old = q.filter((pl.col("ticker") == s["ticker_antigo"]) & (pl.col("isin") == s["isin_antigo"])).sort("date")
        new = q.filter((pl.col("ticker") == s["ticker_novo"]) & (pl.col("isin") == s["isin_novo"])).sort("date")
        lo = old.row(-1, named=True)
        fn = new.row(0, named=True)
        ln_ = new.row(-1, named=True)
        old_after = old.filter(pl.col("date") >= fn["date"]).height
        between = sessions.filter((pl.col("date") > lo["date"]) & (pl.col("date") < fn["date"])).height
        f = s["acoes_novas_por_antiga"]
        jump_close = math.log(fn["preco_por_acao"] * f / lo["preco_por_acao"])
        jump_open = math.log(fn["open"] / fn["quote_factor"] * f / lo["preco_por_acao"])
        d = doc(s["documento"])
        rows.append({
            "company_id": s["company_id"], "empresa": s["empresa"], "ticker_antigo": s["ticker_antigo"], "ticker_novo": s["ticker_novo"],
            "isin_antigo": s["isin_antigo"], "isin_novo": s["isin_novo"], "classe_antiga": s["classe_antiga"], "classe_nova": s["classe_nova"],
            "data_troca": fn["date"], "ultimo_pregao_antigo": lo["date"],
            "valid_to": ln_["date"] if ln_["date"] < CUTOFF else "",
            "valid_to_motivo": "último pregão do código novo" if ln_["date"] < CUTOFF else f"aberto: negocia até o corte ({ln_['date']})",
            "tipo": s["tipo"], "acoes_novas_por_antiga": f, "aplicar_fator_pela_lista": s["aplicar_fator_pela_lista"],
            "fator_coberto_por_evento_b3": s["fator_coberto_por_evento_b3"],
            "fator_cotacao_antigo": lo["quote_factor"], "fator_cotacao_novo": fn["quote_factor"],
            "bdi_antigo": lo["bdi_code"], "bdi_novo": fn["bdi_code"], "pregoes_entre": between, "negocios_do_antigo_apos_troca": old_after,
            "fech_antigo_por_acao": lo["preco_por_acao"], "abert_novo_por_acao": fn["open"] / fn["quote_factor"],
            "fech_novo_por_acao": fn["preco_por_acao"], "ln_salto_fechamento": round(jump_close, 6), "ln_salto_abertura": round(jump_open, 6),
            "quebra_de_juncao_esperada": abs(jump_close) > JUNCTION,
            "documento": d["arquivo"], "documento_sha256": d["sha256"], "documento_publicado_em": d["data"], "documento_url": d["url"],
            "documento_antes_da_troca": d["data"] < fn["date"],
            "documentos_complementares": "; ".join(f"{doc(c)['arquivo']} ({doc(c)['sha256']})" for c in s["complementares"]),
            "fonte_cotacoes": f"{lo['source_file']} linha {lo['source_line']} / {fn['source_file']} linha {fn['source_line']}",
            "observacao": s["observacao"]})
    return pl.DataFrame(rows)


def candidate_id(company_id, ticker, isin):  # marketdata.services.instrument_candidates.candidate_instrument_id
    return hashlib.sha256(f"v6|{company_id}|{ticker}|{isin}".encode()).hexdigest()


def candidates():
    base = pl.read_csv(ROOT / "data/audits/formacao_v11_20261004/candidatos/candidatos_v11.csv", infer_schema_length=0)
    old = base.filter(pl.col("ticker").is_in(["GOLL4", "AZUL4"]))
    new = [("BR_CVM_019569", "GOLL54", "BRGOLLA01PR5", "PN", "2011-01-03", "2026-03-27", "true", "GOLL54.B3", "GOLL4", "GOL"),
           ("BR_CVM_024112", "AZUL3", "BRAZULACNOR7", "ON", "2017-04-11", "", "false", "AZUL3.B3", "AZUL4>AZUL54>AZUL53", "AZUL")]
    rows = [dict(zip(base.columns[:10], r)) | {"instrument_id": candidate_id(r[0], r[1], r[2]), "price_source": "b3_cotahist_total_return"}
            for r in new]
    prop = pl.DataFrame(rows).select(base.columns).with_columns(
        pl.Series("substitui", [f"{t} ({i})" for t, i in zip(old.sort("company_id")["ticker"], old.sort("company_id")["instrument_id"])]))
    return prop


# ---------------------------------------------------------------- decisões por formação
FORMS = [
    ("BR_CVM_019569", "2025-03-31", "suspender",
     "Janela atravessa o ex-direito de preferência de 12/06/2025 (286.132,3243930590% a R$ 0,01 por PN, diluição de 99,9651% para quem não "
     "subscreve) e a troca GOLL4->GOLL54; GOLL2 negociou 19 pregões (12/06 a 09/07/2025). O suplemento da B3 da GOLL guardado não tem "
     "registro desta subscrição (0 subscrições); só a regra de junção |ln|>0,3 a detecta. Reconstrução pelo preço observado do direito "
     "fica com E10.",
     ["B3_OC_005-2025-VPE_GOL.pdf", "CVM_GOL_2025-06-06_Aviso_aumento_capital.pdf"]),
    ("BR_CVM_019569", "2025-06-30", "incluir",
     "Entra com alerta, como no plano: janela só com GOLL54 (sem troca, dist_number 100 constante, sem marca ex, sem evento da B3), mas "
     "contém o fim do período de preferência (14/07/2025) e a homologação do aumento de capital que dilui 99,9651% (fato relevante de "
     "16/07/2025). Fazer a sensibilidade sem esta linha.",
     ["B3_OC_005-2025-VPE_GOL.pdf", "CVM_GOL_2025-07-16_FR_aumento_capital_preferencia.pdf"]),
    ("BR_CVM_019569", "2025-09-30", "incluir",
     "Janela só com GOLL54, sem evento (dist_number 100 constante, sem marca ex); o fato relevante de 13/10/2025 só anuncia a incorporação "
     "e a saída do Nível 2 (sem ajuste de preço na janela).",
     ["B3_OC_005-2025-VPE_GOL.pdf", "CVM_GOL_2025-10-13_FR_incorporacao_deslistagem_v2.pdf"]),
    ("BR_CVM_019569", "2025-12-31", "suspender",
     "Saída: GOLL54 negociou até 27/03/2026 e não há preço em 31/03/2026. Houve OPA de saída do Nível 2 (leilão 19/02/2026, R$ 11,45 por "
     "lote de 1.000 PN, liquidação 23/02/2026; aquisição das remanescentes até 25/03/2026 pelo mesmo preço com SELIC) e incorporação pela "
     "GLA, não listada (35 ON GLA por PN, eficaz em 01/04/2026). O retorno por OPA é regra geral de E08; aqui fica suspenso.",
     ["CVM_GOL_2026-03-26_FR_eficacia_incorporacao_v2.pdf", "B3_GOL_OPA_Anexo2A_Aditamento_Edital.pdf"]),
    ("BR_CVM_024112", "2025-09-30", "suspender",
     "A sucessão AZUL4->AZUL54 torna a saída observável (retorno só de preço -92,62%), mas a janela atravessa a oferta pública com "
     "prioridade não negociável aos acionistas (até 478,627089 PN por PN a R$ 0,01014509) e a junção de 23/12/2025 tem ln -0,868, acima "
     "do limiar 0,3 de quebra de linhagem. Pelo contraponto 4 (subscrição sem direito negociado fica fora), suspender; -92,62% fica só "
     "como sensibilidade. Coerente com o '+1 em 30/06/2026' do plano.",
     ["B3_OC_024-2025-VPE_AZUL_Oferta_PT.pdf", "CVM_AZUL_2025-12-22_FR_lancamento_oferta_v2.pdf"]),
    ("BR_CVM_024112", "2025-12-31", "suspender",
     "Janela com conversão 75 ON por PN (13/01/2026), grupamento 75:1 (ex 19/02/2026) e direito de preferência dos bônus de subscrição "
     "séries 1 a 3 (ex 23/02/2026; AZUL12, AZUL14 e AZUL16 negociados 20 pregões, 23/02 a 20/03/2026). O retorno só de preço da cadeia "
     "(-99,75%) omite os direitos; reconstrução pelo preço observado fica com E10.",
     ["B3_OC_004-2026-VNC_AZUL_Conversao_PN_ON.pdf", "CVM_AZUL_2026-02-19_FR_bonus_subscricao.pdf",
      "CVM_AZUL_2026-02-12_AGE_ata_grupamento75.pdf"]),
    ("BR_CVM_024112", "2026-03-31", "suspender",
     "Janela com o grupamento 150.000:1 e a troca AZUL53->AZUL3 (20/04/2026, fator coberto pela B3) e com o direito de preferência dos "
     "bônus série 4 (ex 27/05/2026; 1,89286535145% a R$ 0,000001; AZUL18 negociado 14 pregões, 27/05 a 23/06/2026). O retorno só de preço "
     "(-33,04%) omite o direito; reconstrução pelo preço observado fica com E10.",
     ["CVM_AZUL_2026-03-25_FR_grupamento.pdf", "CVM_AZUL_2026-05-21_FR_entrega_bonus.pdf"]),
    ("BR_CVM_024112", "2026-06-30", "incluir",
     "Instrumento na formação: AZUL3 (cadeia AZUL4->AZUL54->AZUL53->AZUL3). Janela só com AZUL3, sem evento: dist_number 102 constante nos "
     "65 pregões, sem marca ex; suplemento da B3 sem evento depois de 26/05/2026 e sem dividendos em dinheiro; IPE de julho a setembro de "
     "2026 sem aviso de provento (os bônus série 4, AZUL19, negociados a partir de 02/07/2026, vão só a quem exerceu AZUL18 até 23/06/2026). "
     "Presença 1,0 só com a política de BDI v2 das recuperadas (163 dos 250 pregões em BDI 58).",
     ["CVM_AZUL_2026-03-25_FR_grupamento.pdf", "CVM_AZUL_2026-06-30_FR_bonus_serie4.pdf"]),
]


def presence_policy(daily, sessions, f, bdi):
    start, end = A.year_before(f), (date.fromisoformat(f) - timedelta(days=1)).isoformat()
    s = sessions.filter((pl.col("date") >= start) & (pl.col("date") <= end))
    d = daily.filter(pl.col("bdi_code").is_in(bdi) & (pl.col("date") >= start) & (pl.col("date") <= end) & (pl.col("trades_count") > 0))
    return s.join(d.select("date").unique(), on="date", how="semi").height, s.height


def formation_rows(q, sessions, obs):
    cal_max = sessions["date"].max()
    rows = []
    for company, f, decision, reason, docs in FORMS:
        daily = A.chain_daily(q, company)
        p = A.presence(daily, sessions, f)
        t1, n1 = presence_policy(daily, sessions, f, BDI_V1)
        entry, exit_ = A.endpoints(sessions, f)
        w, changes = A.window_events(daily, entry, exit_)
        e, x = w.filter(pl.col("date") == entry), w.filter(pl.col("date") == exit_)
        ve = e["valor_por_acao_original"][0] if e.height else None
        vx = x["valor_por_acao_original"][0] if x.height else None
        on_date = daily.filter(pl.col("date") <= f).sort("date").row(-1, named=True)
        v9 = obs.filter((pl.col("company_id") == company) & (pl.col("formation_date") == f))
        v9r = v9.row(0, named=True) if v9.height else {}
        rows.append({
            "company_id": company, "empresa": A.NAME[company], "data_formacao": f, "codigo_na_formacao": on_date["ticker"],
            "isin_na_formacao": on_date["isin"], "janela_liquidez": f"{p['window_start']} a {p['window_end']}",
            "pregoes_esperados": p["expected_sessions"], "pregoes_negociados_v2": p["traded_sessions"], "presenca_v2": p["presence"],
            "liquidez_95_v2": p["liquidity_95"], "pregoes_bdi58": p["pregoes_bdi58"], "pregoes_por_codigo": p["pregoes_por_ticker"],
            "presenca_sem_bdi58_v1": t1 / n1, "entrada": entry, "saida": exit_,
            "retorno_conhecido_em": exit_ if (x.height and exit_ <= cal_max) else None,
            "codigo_entrada": e["ticker"][0] if e.height else None, "codigo_saida": x["ticker"][0] if x.height else None,
            "preco_entrada_do_codigo": e["preco_por_acao"][0] if e.height else None,
            "preco_saida_do_codigo": x["preco_por_acao"][0] if x.height else None,
            "valor_entrada_por_acao_original": ve, "valor_saida_por_acao_original": vx,
            "retorno_so_preco_cadeia": (vx / ve - 1) if ve and vx else None,
            "pregoes_na_janela": w.height, "mudancas_na_janela": " | ".join(changes) if changes else "nenhuma",
            "decisao": decision, "motivo": reason,
            "retorno_proposto": ((vx / ve - 1) if decision == "incluir" and ve and vx else None),
            "v9_codigo": v9r.get("ticker"), "v9_presence": v9r.get("presence"), "v9_return_status": v9r.get("return_status_3m"),
            "v9_primary_exclusion": v9r.get("primary_exclusion"), "v9_statement_age_days": v9r.get("statement_age_days"),
            "v9_model_all_known_at_signal": v9r.get("model_all_known_at_signal"), "v9_complete_basico": v9r.get("complete_basico"),
            "documentos": "; ".join(f"{doc(d)['arquivo']} ({doc(d)['sha256']})" for d in docs)})
    return pl.DataFrame(rows, infer_schema_length=None)


def gol_rights_sensitivity(q):
    """Informativo para E10 (não proposto): direitos GOLL2 vendidos no fechamento de 12/06/2025 e reinvestidos em GOLL54."""
    n = 286132.3243930590 / 100
    g54 = q.filter((pl.col("ticker") == "GOLL54") & (pl.col("date") == "2025-06-12")).row(0, named=True)
    g2 = q.filter((pl.col("ticker") == "GOLL2") & (pl.col("date") == "2025-06-12")).row(0, named=True)
    p_ex, r = g54["preco_por_acao"], g2["preco_por_acao"]
    factor = (p_ex + n * r) / p_ex
    pe = q.filter((pl.col("ticker") == "GOLL4") & (pl.col("date") == "2025-04-01"))["preco_por_acao"][0]
    px = q.filter((pl.col("ticker") == "GOLL54") & (pl.col("date") == "2025-06-30"))["preco_por_acao"][0]
    return {"direitos_por_acao": n, "goll2_fech_12062025_por_direito": r, "goll54_fech_12062025_por_acao": p_ex, "fator": factor,
            "retorno": px / pe * factor - 1}


def pct(x, nd=4):
    return f"{100 * x:.{nd}f} %".replace(".", ",")


def br(x, fmt=".4f"):
    return format(x, fmt).replace(".", ",")


def main():
    q = A.quotes()
    sessions = pl.read_parquet(A.CAL).select(pl.col("date").cast(pl.String))
    obs = (pl.scan_parquet(A.OBS).filter(pl.col("company_id").is_in(list(A.CHAINS)))
           .select("company_id", pl.col("formation_date").cast(pl.Date).cast(pl.String), "ticker", "presence", "return_status_3m",
                   "primary_exclusion", "statement_age_days", "model_all_known_at_signal", "complete_basico").collect())

    succ = succession_rows(q, sessions)
    succ.write_csv(O / "sucessoes.csv")
    cand = candidates()
    cand.write_csv(O / "candidatos_propostos.csv")
    forms = formation_rows(q, sessions, obs)
    forms.write_csv(O / "decisoes_formacoes.csv")
    sens = gol_rights_sensitivity(q)
    sup_sha = hashlib.sha256((ROOT / SUPPLEMENT).read_bytes()).hexdigest()

    items = []
    for i, s in enumerate(succ.iter_rows(named=True), 1):
        meta = SUCC[i - 1]
        items.append({
            "id": f"E09-S{i}", "empresa": s["empresa"], "company_id": s["company_id"], "ticker": f"{s['ticker_antigo']}->{s['ticker_novo']}",
            "data_formacao": "", "data_disponibilidade_evidencia": s["documento_publicado_em"], "criterio_fechamento_atendido": True,
            "achado": (f"{s['ticker_antigo']} ({s['isin_antigo']}, {s['classe_antiga']}, fator de cotação {s['fator_cotacao_antigo']}) -> "
                       f"{s['ticker_novo']} ({s['isin_novo']}, {s['classe_nova']}, fator de cotação {s['fator_cotacao_novo']}): último pregão "
                       f"do antigo {s['ultimo_pregao_antigo']}, primeiro do novo {s['data_troca']}, {s['pregoes_entre']} pregões entre eles, "
                       f"{s['negocios_do_antigo_apos_troca']} negócios do antigo depois da troca; ações novas por antiga "
                       f"{s['acoes_novas_por_antiga']:.10g}; ln do salto no fechamento {s['ln_salto_fechamento']:.3f} "
                       f"(abertura {s['ln_salto_abertura']:.3f}). " + meta["observacao"]),
            "decisao": "incluir",
            "valor_original": ("GOLL54 descartada na v9 como isin_nao_e_acao_ou_unit; GOLL4 com valid_to 2025-06-11" if s["company_id"] == "BR_CVM_019569"
                               else "AZUL4 com valid_to 2025-12-22; sucessores fora dos candidatos da v9"),
            "valor_proposto": (f"sucessoes.csv: {s['ticker_antigo']}->{s['ticker_novo']}, data_troca {s['data_troca']}, valid_to "
                               f"{s['valid_to'] or 'aberto'}, tipo {s['tipo']}, acoes_novas_por_antiga {s['acoes_novas_por_antiga']:.10g}, "
                               f"aplicar fator pela lista: {s['aplicar_fator_pela_lista']}"),
            "evidencias": [f"{s['documento']} (sha256 {s['documento_sha256']}; publicado {s['documento_publicado_em']})", s["documento_url"]]
                          + [c for c in s["documentos_complementares"].split("; ")]
                          + [f"COTAHIST: {s['fonte_cotacoes']}", f"{REL}/sucessoes.csv", f"{REL}/juncoes.csv"],
            "observacao": f"Fator coberto por evento B3: {s['fator_coberto_por_evento_b3']}. Tipo {s['tipo']}."})
    items.append({
        "id": "E09-S5", "empresa": "AZUL S.A.", "company_id": "BR_CVM_024112", "ticker": "AZUL53", "data_formacao": "",
        "data_disponibilidade_evidencia": "2026-02-12", "criterio_fechamento_atendido": True,
        "achado": "Grupamento 75:1 no mesmo código AZUL53 (ISIN BRAZULA01OR8), aprovado na AGE de 12/02/2026, ex em 19/02/2026 "
                  "(COTAHIST: dist_number 100->101, fator de cotação 1.000.000 mantido). Não é sucessão: está no suplemento da B3 "
                  "(fator 0,01333333334, último dia com 18/02/2026) e é ajustado como evento comum.",
        "decisao": "manter", "valor_original": "evento B3 já registrado", "valor_proposto": "nenhuma entrada em sucessoes.csv",
        "evidencias": [ev(SAME_CODE["documento"]), f"{SUPPLEMENT} (sha256 {sup_sha})", f"{REL}/eventos_b3_azul.csv"],
        "observacao": "Registrado para o implementador não confundir com a troca AZUL53->AZUL3."})
    for r in forms.iter_rows(named=True):
        tk = r["codigo_na_formacao"]
        ret = r["retorno_so_preco_cadeia"]
        obs_txt = r["motivo"]
        if r["company_id"] == "BR_CVM_019569" and r["data_formacao"] == "2025-03-31":
            obs_txt += (f" Informativo para E10 (não proposto): {sens['direitos_por_acao']:.6f} direitos por PN; GOLL2 fechou 12/06/2025 a "
                        f"{sens['goll2_fech_12062025_por_direito']:.5f} por direito e GOLL54 a {sens['goll54_fech_12062025_por_acao']:.5f} por ação; "
                        f"vendendo os direitos e reinvestindo no fechamento, fator {sens['fator']:.4f} e retorno {pct(sens['retorno'])} "
                        f"(o preço do direito está a 7 tiques de R$ 0,01 por lote; o de 13/06 foi 0,15).")
        items.append({
            "id": f"E09-F-{'GOL' if r['company_id'] == 'BR_CVM_019569' else 'AZUL'}-{r['data_formacao']}",
            "empresa": r["empresa"], "company_id": r["company_id"], "ticker": tk, "data_formacao": r["data_formacao"],
            "data_disponibilidade_evidencia": r["retorno_conhecido_em"] or "",
            "criterio_fechamento_atendido": r["decisao"] == "incluir",
            "achado": (f"Presença da cadeia em {r['janela_liquidez']}: {r['pregoes_negociados_v2']}/{r['pregoes_esperados']} = "
                       f"{br(r['presenca_v2'])} (BDI v2; {r['pregoes_bdi58']} pregões em BDI 58; sem o 58 seria {br(r['presenca_sem_bdi58_v1'])}); "
                       f"por código: {r['pregoes_por_codigo']}. Janela {r['entrada']} a {r['saida']}: "
                       + (f"{r['codigo_entrada']} {br(r['preco_entrada_do_codigo'], '.8g')} -> {r['codigo_saida']} "
                          f"{br(r['preco_saida_do_codigo'], '.8g')} por ação do código ({br(r['valor_entrada_por_acao_original'], '.8g')} -> "
                          f"{br(r['valor_saida_por_acao_original'], '.8g')} por ação original da cadeia), retorno só de preço {pct(ret)}"
                          if ret is not None else "sem preço na saída")
                       + f"; mudanças na janela: {r['mudancas_na_janela']}. v9: {r['v9_return_status']} / {r['v9_primary_exclusion']}."),
            "decisao": r["decisao"],
            "valor_original": f"v9: return_status {r['v9_return_status']}, primary_exclusion {r['v9_primary_exclusion']}, presence {r['v9_presence']}",
            "valor_proposto": (f"instrumento {tk} pela cadeia; presença {br(r['presenca_v2'])}; return_raw {r['retorno_proposto']:.10f} "
                               f"({pct(r['retorno_proposto'])}); retorno conhecido em {r['retorno_conhecido_em']}"
                               if r["decisao"] == "incluir" else
                               f"janela suspensa (retorno só de preço {pct(ret)} apenas como sensibilidade)" if ret is not None
                               else "janela suspensa (sem preço listado na saída)"),
            "evidencias": [f"{REL}/decisoes_formacoes.csv", f"{REL}/cadeia_diaria_{r['company_id']}.csv", f"{REL}/presenca_cadeias.csv",
                           f"{REL}/retornos_cadeias.csv"] + r["documentos"].split("; "),
            "observacao": obs_txt})
    items.append({
        "id": "E09-V", "empresa": "GOL e Azul", "company_id": "BR_CVM_019569; BR_CVM_024112", "ticker": "GOLL4; AZUL4",
        "data_formacao": "2024-09-30; 2024-12-31; 2025-03-31; 2025-06-30", "data_disponibilidade_evidencia": "",
        "criterio_fechamento_atendido": True,
        "achado": "Validação do método contra a v9 em linhas de um só código: presença idêntica nas 4 (AZUL4 2025-06-30 248/248, AZUL4 "
                  "2024-09-30 249/249, GOLL4 2025-03-31 250/250, GOLL4 2024-12-31 251/251) e retorno idêntico nas 3 observadas "
                  "(AZUL4 27,659574%, AZUL4 -38,823529%, GOLL4 0,729927%, diferenças < 1e-14).",
        "decisao": "manter", "valor_original": "v9", "valor_proposto": "sem mudança",
        "evidencias": [f"{REL}/validacao_metodo.csv"], "observacao": "Linha Azul 2025-06-30 já observada na v9 (incluída) fica como está."})

    incl = forms.filter(pl.col("decisao") == "incluir")
    az = forms.filter((pl.col("company_id") == "BR_CVM_024112") & (pl.col("data_formacao") == "2026-06-30")).row(0, named=True)
    resumo = (
        "GOL: o ofício B3 005/2025-VPE (06/06/2025) e o aviso de 06/06/2025 documentam a troca GOLL4 (BRGOLLACNPR4) -> GOLL54 "
        "(BRGOLLA01PR5) em 12/06/2025, mesma PN, fator de cotação e lote de 1.000; a COTAHIST confirma (último GOLL4 11/06/2025, "
        "primeiro GOLL54 12/06/2025, 0 pregões entre eles) e o último pregão do GOLL54 em 27/03/2026, como no fato relevante de "
        "25/03/2026. Azul: AZUL4 (BRAZULACNPR4) -> AZUL54 (BRAZULA02PR3, PN, fator 10.000) em 23/12/2025 (OC 024/2025-VPE); AZUL54 -> "
        "AZUL53 (BRAZULA01OR8, ON, fator 1.000.000) em 13/01/2026 pela conversão compulsória de 75 ON por PN (OC 004/2026-VNC, atas de "
        "12/01/2026); grupamento 75:1 no AZUL53 em 19/02/2026 (evento B3); AZUL53 -> AZUL3 (BRAZULACNOR7, fator 1) em 20/04/2026 pelo "
        "grupamento 150.000:1 (ata e fato relevante de 25/03/2026). Quatro entradas propostas em sucessoes.csv (GOL mesma_classe; Azul "
        "mesma_classe, conversao_classe com fator 75 aplicado pela lista, e mesma_classe com fator 1/150.000 já coberto pela B3). "
        f"Formações: incluir GOL 30/09/2025 (+6,6550%), GOL 30/06/2025 com alerta (-96,6921%) e Azul 30/06/2026 (presença da cadeia "
        f"{az['pregoes_negociados_v2']}/{az['pregoes_esperados']} = 1,0 com BDI v2; retorno 01/07 a 30/09/2026 "
        f"{pct(az['retorno_proposto'])}, de 22,60 a 19,41, sem evento na janela, conhecido em 30/09/2026); suspender GOL 31/03/2025 e Azul "
        "31/12/2025 e 31/03/2026 (subscrições com direito negociado: E10), Azul 30/09/2025 (oferta com prioridade não negociável, junção "
        "ln -0,868) e GOL 31/12/2025 (saída por OPA e incorporação: E08). Ganho líquido proposto: GOL +2, Azul +1.")
    result = {
        "tema": "E09_instrumentos_gol_azul",
        "resumo": resumo,
        "itens": items,
        "regra_proposta": (
            "Lista explícita de sucessões (sucessoes.csv), uma linha por troca de código: company_id, ticker e ISIN antigo e novo, classes, "
            "data_troca (primeiro pregão do código novo), valid_to (último pregão do novo; vazio se negocia no corte), tipo "
            "(mesma_classe | conversao_classe), acoes_novas_por_antiga, fatores de cotação e documento primário (B3 ou CVM) com sha256. "
            "Uma troca só entra com documento primário publicado até a data da troca e evidência mecânica na COTAHIST (0 pregões entre os "
            "códigos, nenhum negócio do antigo depois da troca, fator de cotação igual ao do documento). O fator de ações é aplicado pela "
            "lista só quando o evento não está no suplemento da B3 (conversão AZUL54->AZUL53, 75 ON por PN); grupamento registrado pela B3 "
            "não é reaplicado (AZUL53->AZUL3). Preço por ação = fechamento / fator de cotação (como close_per_unit da série B3). A junção "
            "continua sujeita à quebra de linhagem |ln| > 0,3: janelas que atravessam GOLL4->GOLL54, AZUL4->AZUL54 ou AZUL54->AZUL53 "
            "ficam suspensas, salvo reconstrução documental (E10 para subscrições com direito negociado, E08 para OPA). A presença na "
            "liquidez soma os pregões de toda a cadeia, com a política de BDI do grupo (v2, com o 58, para as recuperadas). No cadastro, a "
            "cadeia vira um candidato só, com o código final e predecessor_ticker encadeado (GOLL54 <- GOLL4; AZUL3 <- AZUL4>AZUL54>AZUL53), "
            "como nas renomeações já aceitas (candidatos_propostos.csv)."),
        "arquivos_gravados": [f"{REL}/{p}" for p in [
            "resultado.json", "LEIA_ME.md", "sucessoes.csv", "candidatos_propostos.csv", "decisoes_formacoes.csv", "juncoes.csv",
            "instrumentos_cotahist.csv", "presenca_cadeias.csv", "retornos_cadeias.csv", "validacao_metodo.csv", "direitos_e_bonus_cotahist.csv",
            "eventos_b3_azul.csv", "proveniencia_eventos_b3.json", "cadeia_diaria_BR_CVM_019569.csv", "cadeia_diaria_BR_CVM_024112.csv",
            "cotahist_cadeias_e_direitos.parquet", "ipe_gol_azul_2025_2026.csv", "fontes.json", "fontes/", "textos/", "baixar.py",
            "extrair_ipe.py", "completar_fontes.py", "analisar.py", "propor_sucessoes.py"]],
        "pendencias": [
            "E10: reconstruir pelo preço observado dos direitos as janelas GOL 31/03/2025 (GOLL2), Azul 31/12/2025 (AZUL12, AZUL14, AZUL16) e "
            "Azul 31/03/2026 (AZUL18); até lá ficam suspensas. O suplemento da B3 da GOLL guardado não registra a subscrição de 2025.",
            "E08: GOL 31/12/2025 depende da regra geral de saída por OPA em dinheiro (R$ 11,45 por lote de 1.000 PN; incorporação em ações "
            "não listadas da GLA fica fora pelo contraponto 3).",
            "Decisão do usuário: Azul 30/09/2025 proposta como suspensa (oferta com prioridade não negociável); a alternativa de incluir "
            "(-92,62%, B3 sem ajuste de preço) fica registrada como sensibilidade.",
            "Implementação (fora desta pasta): gravar as quatro linhas de sucessoes.csv, trocar as linhas GOLL4 e AZUL4 do cadastro pelas de "
            "candidatos_propostos.csv, aplicar o fator 75 na junção AZUL54->AZUL53 e não reaplicar o 1/150.000; conferir que a série B3 da "
            "cadeia AZUL3 marca quebra nas junções de 23/12/2025 e 13/01/2026 e que a presença de 30/06/2026 sai 250/250 com BDI v2.",
            "Presença da GOL em 30/06/2025 e 30/09/2025 e da Azul em 30/06/2026 só passa de 95% com o BDI 58 (política v2 das recuperadas); "
            "com a política v1 seria 5,6%, 32,1% e 34,8%. Depende de manter a política v2 para este grupo (contraponto 2 do plano)."],
        "usou_rede": True}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf8")
    print(succ.select("ticker_antigo", "ticker_novo", "data_troca", "valid_to", "tipo", "acoes_novas_por_antiga", "ln_salto_fechamento",
                      "quebra_de_juncao_esperada"))
    print(forms.select("company_id", "data_formacao", "codigo_na_formacao", "presenca_v2", "presenca_sem_bdi58_v1", "retorno_so_preco_cadeia",
                       "decisao"))
    print(sens)
    print("incluir:", incl.height)


if __name__ == "__main__":
    main()
