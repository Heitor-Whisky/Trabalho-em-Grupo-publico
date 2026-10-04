# -*- coding: utf-8 -*-
"""E02 - Reconstrução do retorno total das janelas incluídas na base v9 atravessadas por
distribuição de ativo (cisão, restituição de capital em ações, bonificação em outra classe)
que a B3 registra sem fator utilizável e que o Yahoo ignora ou trata de forma aproximada.

Somente leitura; grava apenas nesta pasta (reconstrucoes.csv, eventos_na_janela.csv,
precos_usados.csv). Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator/reconstruir.py

FÓRMULA (convenção principal, "manter até a saída"):
    entrada          = fechamento bruto (COTAHIST, close_per_unit) do papel na data de entrada
    valor_distribuido = proporção documentada x fechamento OBSERVADO do ativo distribuído na data de saída
                        (+ proventos em dinheiro do ativo distribuído com data com em [data ex, saída), x proporção)
    proventos         = soma dos proventos em dinheiro da B3 do próprio papel com data com em
                        [entrada, saída) (valor / quotedPerShares; sem reinvestimento; repetições contadas uma vez)
    saida_ajustada    = fechamento bruto de saída + valor_distribuido + proventos
    retorno           = saida_ajustada / entrada - 1
Sensibilidades:
  (b) "valor no 1º pregão, sem reinvestimento": saída + proporção x P_dist(1º pregão) + proventos;
  (c) "reinvestido na data ex" (convenção do fator do Yahoo/índices): o valor do ativo distribuído no seu
      primeiro pregão é reinvestido no papel-mãe ao fechamento do mesmo dia:
      fator = 1 + proporção x P_dist(1º pregão)/P_mãe(mesmo dia); retorno = (saída x fator + proventos)/entrada - 1.
Decisão: "corrigir" sempre que a proporção está documentada em fonte primária e o ativo distribuído
negociou na data de saída (regra uniforme, sem tolerância); "suspender" se o ativo não negociou na
saída ou não tem preço; "manter" quando não há ativo distribuído (VSTE3: grupamento).
O retorno só é conhecido no fechamento da data de saída (return_known_date = exit_date).
"""
import datetime as dt
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator"
BASE = ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
COT = ROOT / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet"
EV_DIN = [ROOT / "data/research/eventos_b3_20261002/eventos_dinheiro.parquet",
          ROOT / "data/research/eventos_b3_recuperadas_20261003/eventos_dinheiro.parquet"]
EV_ACO = [ROOT / "data/research/eventos_b3_20261002/eventos_acoes.parquet",
          ROOT / "data/research/eventos_b3_recuperadas_20261003/eventos_acoes.parquet"]
TOL_PP = 0.5  # |v9 - bruto com proventos| acima disto indica que o Yahoo aplicou algum ajuste ao evento

# Fatos de cada distribuição, transcritos das fontes primárias (ENET/CVM) em fontes/ e textos/.
CASOS = [
    dict(ticker="PCAR3", formacao="2023-06-30", na_lista=True, ativo="EXCO32", ativo_isin="BREXCOBDR000", razao=1.0,
         razao_txt="1 BDR EXCO32 (= 4 ações do Éxito) por ação PCAR3", tipo="restituição de capital em BDRs do Éxito",
         data_com="2023-08-22", data_ex="2023-08-23", inicio_negociacao="2023-08-23", entrega="2023-08-25",
         docs=["PCAR3_FR_20230808_1130833.pdf", "PCAR3_FR_20230214_1060712.pdf"], data_doc="2023-08-08"),
    dict(ticker="VAMO3", formacao="2024-09-30", na_lista=True, ativo="AMOB3", ativo_isin="BRAMOBACNOR9", razao=1.15136366,
         razao_txt="0,86845811 AMOB3 (dividendo in natura) + 0,28290555 AMOB3 (cisão parcial) = 1,15136366 AMOB3 por VAMO3",
         tipo="dividendo in natura + cisão parcial em ações da Automob Participações",
         data_com="2024-12-13", data_ex="2024-12-16", inicio_negociacao="2024-12-16", entrega="2024-12-18",
         docs=["VAMO3_AV_20241203_1310907.pdf", "VAMO3_AV_20241130_1309809.pdf", "VAMO3_FR_20241122_1307214.pdf"], data_doc="2024-11-30"),
    dict(ticker="AZEV3", formacao="2024-12-31", na_lista=True, ativo="AZTE3", ativo_isin="BRAZTEACNOR4", razao=1.0,
         razao_txt="1 AZTE3 por ação AZEV3/AZEV4", tipo="cisão parcial (Azevedo & Travassos Energia)",
         data_com="2025-02-13", data_ex="2025-02-14", inicio_negociacao="2025-02-14", entrega="2025-02-18",
         docs=["AZEV3_FR_20250130_1329063.pdf", "AZEV3_AV_20250211_1333638.pdf"], data_doc="2025-01-30"),
    dict(ticker="AXIA3", formacao="2025-09-30", na_lista=True, ativo="AXIA7", ativo_isin="BRAXIAACNPC9", razao=0.2628378881074,
         razao_txt="0,2628378881074 PNC (AXIA7) por ação ON", tipo="bonificação em ações preferenciais classe C (resgatáveis/conversíveis)",
         data_com="2025-12-19", data_ex="2025-12-22", inicio_negociacao="2025-12-22", entrega="2025-12-26",
         docs=["AXIA3_FR_20251219_1459593.pdf", "AXIA3_FR_20251208_1454311.pdf", "AXIA3_AV_20251208_1454335.pdf", "AXIA3_FR_20251127_1450656.pdf"],
         data_doc="2025-12-08"),
    dict(ticker="CYRE3", formacao="2025-09-30", na_lista=True, ativo="CYRE4", ativo_isin="BRCYREACNPR4", razao=0.18958333333,
         razao_txt="0,18958333333 PN especial (CYRE4) por ação ON", tipo="bonificação em ações PN especiais resgatáveis/conversíveis",
         data_com="2025-12-30", data_ex="2026-01-02", inicio_negociacao="2026-01-02", entrega="2026-01-06",
         docs=["CYRE3_AV_20251231_1462916.pdf", "CYRE3_FR_20251231_1462915.pdf", "CYRE3_FR_20251210_1455107.pdf"], data_doc="2025-12-31"),
    dict(ticker="OPCT3", formacao="2026-06-30", na_lista=True, ativo=None, ativo_isin="BRO1CTARNPR4", razao=1.0,
         razao_txt="1 ação preferencial compulsoriamente resgatável da Holding UP por OPCT3, resgatada por R$ 0,01 à vista + parcela contingente",
         tipo="cisão parcial com resgate compulsório (sem negociação do ativo distribuído)", resgate_vista=0.01,
         data_com="2026-09-16", data_ex="2026-09-17", inicio_negociacao=None, entrega="2026-09-25 (pagamento da parcela à vista)",
         docs=["OPCT3_AV_20260901_1563377.pdf", "OPCT3_FR_20260901_1563378.pdf", "OPCT3_AV_20260910_1566540.pdf", "OPCT3_FR_20260227_1483502.pdf"],
         data_doc="2026-09-01"),
    dict(ticker="CSAN3", formacao="2014-09-30", na_lista=False, ativo="RLOG3", ativo_isin="BRRLOGACNOR4", razao=1.0,
         razao_txt="1 RLOG3 por ação CSAN3", tipo="cisão parcial (Cosan Logística)",
         data_com="2014-10-03", data_ex="2014-10-06", inicio_negociacao="2014-10-06", entrega="não informada (posição na data com)",
         docs=["CSAN3_FR_20141001_440917.pdf", "CSAN3_AV_20141001_440922.pdf", "CSAN3_FR_20141002_440965.pdf"], data_doc="2014-10-02"),
    dict(ticker="GFSA3", formacao="2017-03-31", na_lista=False, ativo="TEND3", ativo_isin="BRTENDACNOR4", razao=1.0,
         razao_txt="1 TEND3 por ação GFSA3", tipo="redução de capital paga em ações da Tenda",
         data_com="2017-04-27", data_ex="2017-04-28", inicio_negociacao="2017-05-04", entrega="2017-05-04",
         docs=["GFSA3_CM_20170424_558984.pdf"], data_doc="2017-04-24"),
    dict(ticker="MRVE3", formacao="2018-09-30", na_lista=False, ativo="LOGG3", ativo_isin="BRLOGGACNOR7", razao=0.07215075382,
         razao_txt="0,07215075382 LOGG3 por ação MRVE3", tipo="cisão parcial (Log Commercial Properties)",
         data_com="2018-12-20", data_ex="2018-12-21", inicio_negociacao="2018-12-21", entrega="2018-12-20",
         docs=["MRVE3_AV_20181217_657311.pdf", "MRVE3_FR_20181212_656589.pdf"], data_doc="2018-12-17"),
    dict(ticker="BRAP3", formacao="2021-09-30", na_lista=False, ativo="VALE3", ativo_isin="BRVALEACNOR0", razao=0.332373453,
         razao_txt="0,332373453 VALE3 por ação BRAP3/BRAP4", tipo="redução de capital paga em ações da Vale",
         data_com="2021-12-16", data_ex="2021-12-17", inicio_negociacao="(já listada)", entrega="2021-12-20",
         docs=["BRAP3_AV_20211217_926814.pdf", "BRAP3_AV_20211111_915967.pdf", "BRAP3_AV_20211112_916486.pdf"], data_doc="2021-11-11"),
    dict(ticker="VIVR3", formacao="2025-03-31", na_lista=False, ativo="CCTY3", ativo_isin="BRCCTYACNOR7", razao=0.004,
         razao_txt="0,004 CCTY3 por ação VIVR3", tipo="cisão parcial (RDVC City)",
         data_com="2025-04-28", data_ex="2025-04-29", inicio_negociacao="2025-04-29", entrega="2025-05-02",
         docs=["VIVR3_FR_20250409_1359705.pdf", "VIVR3_FR_20241111_1302447.pdf"], data_doc="2025-04-09"),
    dict(ticker="RENT3", formacao="2025-09-30", na_lista=False, ativo="RENT4", ativo_isin="BRRENTACNPR1", razao=0.0384609533429,
         razao_txt="0,0384609533429 PN (RENT4) por ação ON", tipo="bonificação em ações preferenciais resgatáveis/conversíveis",
         data_com="2025-12-29", data_ex="2025-12-30", inicio_negociacao="2025-12-30", entrega="2026-01-05",
         docs=["RENT3_FR_20251229_1462029.pdf", "RENT3_AV_20260105_1463722.pdf"], data_doc="2025-12-29"),
    dict(ticker="VSTE3", formacao="2022-12-31", na_lista=False, ativo=None, ativo_isin=None, razao=None, grupamento=8,
         razao_txt="grupamento 8:1 e troca de código LLIS3 -> VSTE3 (sem ativo distribuído)", tipo="grupamento + troca de código",
         data_com="2023-02-08", data_ex="2023-02-09", inicio_negociacao="2023-02-09", entrega=None,
         docs=["VSTE3_FR_20230110_1048785.pdf"], data_doc="2023-01-10"),
]
CLASSE = {"3": "ON", "4": "PN", "11": "UNT", "5": "PNA", "6": "PNB", "7": "PNC"}

# Conferência da proporção por quantidades publicadas nos próprios documentos (evidência mecânica).
CONF = {
    "PCAR3": "1.080.556.276 ações do Éxito / 4 ações por BDR = 270.139.069 BDRs, 1 por ação PCAR3 (FR 08/08/2023)",
    "VAMO3": "1.081.032.537 ações VAMO3 x 1,15136366 = 1.244.661.578 vs 1.244.661.577 ações AMOB3 na estreia (diferença de 1 ação, arredondamento; AV 30/11 e 03/12/2024)",
    "AZEV3": "proporção 1:1 declarada no FR 30/01/2025 para ON e PN; sem contagem a conferir",
    "AXIA3": "606.796.117 PNC / 0,2628378881074 = 2.308.632.600 ações ON+PNA+PNB (inclusive tesouraria) implícitas (FR 19/12/2025)",
    "CYRE3": "72.800.000 PN especiais / 384.000.000 ON = 0,189583333 (AV 31/12/2025)",
    "OPCT3": "199.954.942 PN da Holding UP = 1 por ação OPCT3 fora da tesouraria (AV 01/09/2026)",
    "CSAN3": "proporção 1:1 declarada (FR 01/10/2014); cesta CSAN3 = 1 CSAN + 1 RLOG em 02-03/10/2014 (FR 02/10/2014)",
    "GFSA3": "proporção 1:1 declarada (CM 24/04/2017)",
    "MRVE3": "proporção 0,07215075382 declarada (AV 17/12/2018)",
    "BRAP3": "proporção 0,332373453 declarada (AV 11/11/2021 e 17/12/2021)",
    "VIVR3": "proporção 0,004 declarada (FR 09/04/2025)",
    "RENT3": "41.638.625 PN / 1.082.620.720 ON = 0,0384609533 (FR 29/12/2025, antes da saída; a razão exata só aparece impressa no AV 05/01/2026)",
    "VSTE3": "grupamento 8:1 (FR 10/01/2023)",
}
OBS = {
    "PCAR3": "Sem proventos do BDR na janela: IPE do Éxito (CVM 80225) sem aviso de dividendos entre 01/08 e 02/10/2023 e número de distribuição do EXCO32 fixo em 100 nos 28 pregões (exito_ipe_2023.csv, exito_exco32_janela.csv).",
    "VAMO3": "1,15136366 = 0,86845811 (dividendo in natura) + 0,28290555 (cisão); a B3 registrou só a parcela da cisão (28,29%). A incorporação da Automob pela AMOB3 em 31/12/2024 (diluição) já está no preço observado de saída.",
    "AZEV3": "AZEV3 subiu de 0,98 para 1,40 antes da data com e caiu 0,60 na data ex (AZTE3 abriu a 0,89): retorno alto é do papel, não da reconstrução.",
    "AXIA3": "Entrada em ELET3 (BRELETACNOR6), saída em AXIA3 (BRAXIAACNOR0): troca de código e ISIN em nov/2025 sem evento econômico. ON caiu de 62,80 para 48,65 na data ex; 0,26284 x 48,20 = 12,67.",
    "CYRE3": "Data de saída = data ex = primeiro pregão da CYRE4 (02/01/2026); crédito das ações em 06/01/2026, depois da saída: valor observado em bolsa, mas ainda não em custódia.",
    "OPCT3": "Ativo distribuído (PN compulsoriamente resgatável da Holding UP, ISIN BRO1CTARNPR4) nunca foi negociado; resgate de R$ 0,01 à vista (pago até 25/09/2026) + parcela contingente dependente de ações judiciais contra a Petrobras. A queda de 11,87% na data ex mistura o fim do direito com a incorporação da CBO (274.551.446 ações novas).",
    "CSAN3": "Yahoo aplicou fator; diferença para a convenção de manter até a saída é de convenção (reinvestimento na data ex).",
    "GFSA3": "TEND3 só começou a negociar em 04/05/2017, quatro pregões depois da data ex (28/04). O direito de preferência na compra de ações da Tenda (art. 253, I) não é distribuição gratuita e fica fora.",
    "MRVE3": "Yahoo aplicou fator; diferença de convenção.",
    "BRAP3": "Yahoo aplicou fator; diferença de convenção (inclui dividendo de 5,49 com data com 16/12/2021).",
    "VIVR3": "CCTY3 sem negócio na saída (último negócio em 26/06/2025: 1 negócio, 100 ações a 19,00, contra 0,63 no primeiro pregão); VIVR3 também ilíquida na saída (30 negócios, R$ 6.892).",
    "RENT3": "Yahoo ignorou a bonificação em RENT4.",
    "VSTE3": "Grupamento com troca de código LLIS3 -> VSTE3; sem ativo distribuído; a v9 já reflete o grupamento.",
}


def d(s):
    return dt.date.fromisoformat(s)


def cot(ano, filtro):
    p = Path(str(COT).format(ano))
    if not p.exists():
        return pl.DataFrame()
    return (pl.scan_parquet(p).filter(filtro)
            .select("date", "ticker", "isin", "close_per_unit", "close_raw", "quote_factor", "volume", "trades_count", "dist_number")
            .collect().with_columns(pl.col("date").str.to_date()))


def linha(isins, tickers, data):
    f = (pl.col("date") == str(data)) & (pl.col("isin").is_in(isins) | pl.col("ticker").is_in(tickers))
    x = cot(data.year, f)
    if x.height == 0:
        return None
    x = x.with_columns(pl.col("isin").is_in(isins).alias("_i")).sort("_i", "volume", descending=True)
    return x.row(0, named=True)


def serie(isin, ini, fim):
    out = [cot(a, (pl.col("isin") == isin) & (pl.col("date") >= str(ini)) & (pl.col("date") <= str(fim))) for a in range(ini.year, fim.year + 1)]
    out = [o for o in out if o.height]
    return pl.concat(out).sort("date") if out else pl.DataFrame()


base = (pl.scan_parquet(BASE).filter(pl.col("included_main"))
        .select("company_id", "formation_date", "ticker", "isin", "predecessor_ticker", "entry_date", "exit_date", "return_known_date",
                "return_future_pct", "entry_adjusted_close", "exit_adjusted_close", "entry_close_3m", "exit_close_3m", "price_source",
                "return_correction_3m", "estimation_id")
        .collect().with_columns(*[pl.col(c).cast(pl.Date) for c in ["formation_date", "entry_date", "exit_date", "return_known_date"]]))

din = pl.concat([pl.read_parquet(p) for p in EV_DIN], how="diagonal").with_columns(
    pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y", strict=False).alias("data_com"),
    (pl.col("valueCash").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
     / pl.col("quotedPerShares").str.replace(",", ".").cast(pl.Float64)).alias("valor_por_acao"))
din = din.unique(subset=["code", "typeStock", "corporateAction", "valueCash", "lastDatePriorEx", "dateApproval"])
aco = pl.concat([pl.read_parquet(p) for p in EV_ACO], how="diagonal").with_columns(
    pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("data_com")).unique()

linhas, eventos, precos = [], [], []
for c in CASOS:
    b = base.filter((pl.col("ticker") == c["ticker"]) & (pl.col("formation_date") == d(c["formacao"])))
    assert b.height == 1, c["ticker"]
    b = b.row(0, named=True)
    ent, sai = b["entry_date"], b["exit_date"]
    tks = [c["ticker"]] + ([t for t in (b["predecessor_ticker"] or "").split(">") if t])
    pe = linha([b["isin"]], tks, ent)
    ps = linha([b["isin"]], tks, sai)
    code, suf = c["ticker"][:4], c["ticker"][4:]
    codes = {t[:4] for t in tks}
    # proventos em dinheiro do papel na janela (data com em [entrada, saída))
    pv = din.filter(pl.col("code").is_in(list(codes)) & (pl.col("typeStock") == CLASSE[suf])
                    & (pl.col("data_com") >= ent) & (pl.col("data_com") < sai))
    for r in pv.iter_rows(named=True):
        eventos.append(dict(ticker=c["ticker"], formacao=c["formacao"], origem="B3 proventos em dinheiro", papel=f"{r['code']} {r['typeStock']}",
                            rotulo=r["corporateAction"], valor=r["valor_por_acao"], data_com=str(r["data_com"]), aprovado=r["dateApproval"]))
    proventos = float(pv["valor_por_acao"].sum()) if pv.height else 0.0
    # todos os eventos em ações do emissor na janela (qualquer rótulo)
    ea = aco.filter(pl.col("code").is_in(list(codes)) & (pl.col("data_com") >= ent) & (pl.col("data_com") < sai))
    for r in ea.iter_rows(named=True):
        eventos.append(dict(ticker=c["ticker"], formacao=c["formacao"], origem="B3 eventos em ações", papel=r["isinCode"],
                            rotulo=r["label"], valor=r["factor"], data_com=str(r["data_com"]), aprovado=r["approvedOn"],
                            ativo_emitido=r["assetIssued"]))
    # série do papel-mãe na janela: número de distribuição e fator de cotação
    sp = pl.concat([serie(i, ent, sai) for i in {pe["isin"], ps["isin"]}]).sort("date")
    rec = dict(ticker=c["ticker"], formation_date=c["formacao"], company_id=b["company_id"], estimation_id=b["estimation_id"],
               na_lista_da_tarefa=c["na_lista"], tipo_evento=c["tipo"], ativo_distribuido=c["ativo"], ativo_isin=c["ativo_isin"],
               proporcao=c["razao"], proporcao_texto=c["razao_txt"], data_com=c["data_com"], data_ex=c["data_ex"],
               inicio_negociacao_ativo=c["inicio_negociacao"], data_entrega=c["entrega"], documento_data=c["data_doc"],
               documentos=" | ".join(c["docs"]), entry_date=str(ent), exit_date=str(sai), return_known_date=str(b["return_known_date"]),
               ticker_entrada=pe["ticker"], isin_entrada=pe["isin"], ticker_saida=ps["ticker"], isin_saida=ps["isin"],
               entrada_fechamento_bruto=pe["close_per_unit"], saida_fechamento_bruto=ps["close_per_unit"],
               volume_b3_entrada=pe["volume"], negocios_entrada=pe["trades_count"], volume_b3_saida=ps["volume"], negocios_saida=ps["trades_count"],
               dist_number_entrada=pe["dist_number"], dist_number_saida=ps["dist_number"],
               quote_factor_constante=bool(sp["quote_factor"].n_unique() == 1), proventos_dinheiro_janela=proventos,
               n_proventos_dinheiro=pv.height, eventos_acoes_b3_janela="; ".join(sorted({f"{r['label']}({r['isinCode']})" for r in ea.iter_rows(named=True)})),
               return_v9_pct=b["return_future_pct"], price_source_v9=b["price_source"],
               proporcao_conferencia=CONF[c["ticker"]], observacao=OBS[c["ticker"]])
    for nome, r in [("mae_entrada", pe), ("mae_saida", ps)]:
        precos.append(dict(ticker=c["ticker"], formacao=c["formacao"], papel=r["ticker"], isin=r["isin"], uso=nome, data=str(r["date"]),
                           fechamento=r["close_per_unit"], volume=r["volume"], negocios=r["trades_count"], dist_number=r["dist_number"]))
    e0, s0 = pe["close_per_unit"], ps["close_per_unit"]
    rec["ret_bruto_pct"] = (s0 / e0 - 1) * 100
    rec["ret_bruto_com_proventos_pct"] = ((s0 + proventos) / e0 - 1) * 100
    if c.get("grupamento"):
        g = c["grupamento"]
        rec.update(valor_distribuido_por_acao=0.0, entrada_ajustada=e0 * g, saida_ajustada=s0 + proventos * g,
                   ret_reconstruido_pct=((s0 + proventos * g) / (e0 * g) - 1) * 100, observacao_preco="grupamento 8:1 aplicado à entrada")
    elif c["ativo"] is None:  # OPCT3: ativo sem negociação; só a parcela à vista é observável
        v = c["razao"] * c["resgate_vista"]
        rec.update(valor_distribuido_por_acao=None, valor_distribuido_limite_inferior=v, entrada_ajustada=e0, saida_ajustada=None,
                   ret_limite_inferior_pct=((s0 + v + proventos) / e0 - 1) * 100,
                   ret_reconstruido_pct=None, observacao_preco="ativo distribuído sem preço observado (resgate R$ 0,01 + parcela contingente não negociada)")
        dp = serie(c["ativo_isin"], ent, sai)
        rec["ativo_negociado_na_janela"] = dp.height > 0
        x = cot(d(c["data_ex"]).year, (pl.col("isin") == b["isin"]) & pl.col("date").is_in([c["data_com"], c["data_ex"]]))
        for r in x.sort("date").iter_rows(named=True):
            precos.append(dict(ticker=c["ticker"], formacao=c["formacao"], papel=r["ticker"], isin=r["isin"], uso="mae_data_com_e_ex", data=str(r["date"]),
                               fechamento=r["close_per_unit"], volume=r["volume"], negocios=r["trades_count"], dist_number=r["dist_number"]))
        if x.height == 2:
            rec["queda_na_data_ex_pct"] = (x["close_per_unit"][1] / x["close_per_unit"][0] - 1) * 100
    else:
        dp = serie(c["ativo_isin"], d(c["data_ex"]) - dt.timedelta(days=10), sai)
        dp_win = dp.filter(pl.col("date") <= sai)
        prim = dp_win.filter(pl.col("date") >= d(c["data_ex"])).row(0, named=True)
        ult = dp_win.row(-1, named=True)
        no_dia = ult["date"] == sai
        # proventos do ativo distribuído a partir da data ex do papel-mãe
        pva = din.filter((pl.col("code") == c["ativo"][:4]) & (pl.col("typeStock") == CLASSE.get(c["ativo"][4:], "ON"))
                         & (pl.col("data_com") >= d(c["data_ex"])) & (pl.col("data_com") < sai))
        prov_ativo = float(pva["valor_por_acao"].sum()) if pva.height else 0.0
        for r in pva.iter_rows(named=True):
            eventos.append(dict(ticker=c["ticker"], formacao=c["formacao"], origem="B3 proventos do ativo distribuído", papel=f"{r['code']} {r['typeStock']}",
                                rotulo=r["corporateAction"], valor=r["valor_por_acao"], data_com=str(r["data_com"]), aprovado=r["dateApproval"]))
        v = c["razao"] * (ult["close_per_unit"] + prov_ativo)
        mae_prim = linha([b["isin"], pe["isin"], ps["isin"]], tks, prim["date"])
        fator = 1 + c["razao"] * prim["close_per_unit"] / mae_prim["close_per_unit"]
        rec.update(ativo_primeiro_pregao=str(prim["date"]), ativo_fech_primeiro_pregao=prim["close_per_unit"],
                   ativo_volume_primeiro_pregao=prim["volume"], mae_fech_no_primeiro_pregao_do_ativo=mae_prim["close_per_unit"],
                   ativo_data_preco_saida=str(ult["date"]), ativo_negociou_na_saida=no_dia, ativo_fech_saida=ult["close_per_unit"],
                   ativo_volume_saida=ult["volume"] if no_dia else 0.0, ativo_negocios_saida=ult["trades_count"] if no_dia else 0,
                   ativo_volume_ultimo_pregao=ult["volume"], ativo_volume_medio_janela=float(dp_win.filter(pl.col("date") >= d(c["data_ex"]))["volume"].mean()),
                   ativo_dias_negociados_janela=dp_win.filter(pl.col("date") >= d(c["data_ex"])).height,
                   proventos_ativo_distribuido=prov_ativo, valor_distribuido_por_acao=v,
                   entrada_ajustada=e0, saida_ajustada=s0 + v + proventos,
                   ret_reconstruido_pct=((s0 + v + proventos) / e0 - 1) * 100,
                   ret_reinvestido_data_ex_pct=((s0 * fator + proventos) / e0 - 1) * 100,
                   valor_distribuido_primeiro_pregao=c["razao"] * prim["close_per_unit"],
                   ativo_dist_number_primeiro=prim["dist_number"], ativo_dist_number_saida=ult["dist_number"],
                   ativo_sem_evento_na_janela=bool(dp_win.filter(pl.col("date") >= d(c["data_ex"]))["dist_number"].n_unique() == 1),
                   observacao_preco=("preço observado na data de saída" if no_dia else f"sem negócio na saída; último negócio em {ult['date']}"))
        for nome, r in [("ativo_primeiro_pregao", prim), ("ativo_saida", ult)]:
            precos.append(dict(ticker=c["ticker"], formacao=c["formacao"], papel=r["ticker"], isin=r["isin"], uso=nome, data=str(r["date"]),
                               fechamento=r["close_per_unit"], volume=r["volume"], negocios=r["trades_count"], dist_number=r["dist_number"]))
        rec["ret_valor_primeiro_pregao_pct"] = ((s0 + c["razao"] * prim["close_per_unit"] + proventos) / e0 - 1) * 100
        if not no_dia:  # sem negócio na saída: nada é proposto nem publicado como limite; fica só o valor do 1º pregão
            # (o último negócio antes da saída fica registrado apenas como informação, marcado como não utilizável)
            rec.update(ret_reconstruido_pct=None, saida_ajustada=None, valor_distribuido_por_acao=None,
                       ret_reinvestido_data_ex_pct=None, valor_ultimo_negocio_nao_utilizavel=v)
    if rec.get("ret_reconstruido_pct") is not None:
        rec["dif_reconstruido_menos_v9_pp"] = rec["ret_reconstruido_pct"] - b["return_future_pct"]
    rec["dif_v9_menos_bruto_com_proventos_pp"] = b["return_future_pct"] - rec["ret_bruto_com_proventos_pct"]
    linhas.append(rec)

rc = pl.DataFrame(linhas, infer_schema_length=None)


def decidir(r):
    t = r["ticker"]
    if t == "VSTE3":
        return "manter", "fora do padrão: grupamento 8:1 e troca de código; a v9 (Yahoo) já reflete o grupamento"
    if t == "OPCT3":
        return "suspender", "proporção documentada, mas o ativo distribuído não foi negociado; só a parcela à vista (R$ 0,01) é observável; parcela contingente sem preço"
    if not r["ativo_negociou_na_saida"]:
        return "suspender", "ativo distribuído sem negócio na data de saída; preço observável só em pregões sem liquidez"
    return "corrigir", "proporção documentada em fonte primária e preço observado do ativo distribuído na data de saída"


# O Yahoo "tratou" o evento quando o retorno da v9 fica mais perto da reconstrução com reinvestimento na data ex
# (a convenção de fator que ele usa) do que do retorno bruto com proventos; sem reconstrução, compara com o bruto.
ref = pl.coalesce("ret_reinvestido_data_ex_pct", "ret_reconstruido_pct")
rc = rc.with_columns(pl.when(ref.is_null()).then((pl.col("dif_v9_menos_bruto_com_proventos_pp").abs() > TOL_PP))
                     .otherwise((pl.col("return_v9_pct") - ref).abs() < pl.col("dif_v9_menos_bruto_com_proventos_pp").abs())
                     .alias("yahoo_tratou_evento"))
dec = [decidir(r) for r in rc.iter_rows(named=True)]
rc = rc.with_columns(pl.Series("decisao", [x[0] for x in dec]), pl.Series("motivo_decisao", [x[1] for x in dec]),
                     pl.when(pl.Series([x[0] for x in dec]) == "corrigir").then(pl.col("ret_reconstruido_pct")).otherwise(None).alias("return_proposto_pct"))
TOL_CONV = 1.5  # pp: até aqui, com fator aplicado pelo Yahoo, a diferença é só de convenção (reinvestir na data ex x manter até a saída)


def natureza(r):
    if r["decisao"] != "corrigir":
        return {"suspender": "sem valor proposto", "manter": "fora do padrão"}.get(r["decisao"], "")
    if not r["yahoo_tratou_evento"]:
        return "Yahoo ignorou o evento"
    if abs(r["dif_reconstruido_menos_v9_pp"]) <= TOL_CONV:
        return "harmonização de convenção (diferença até 1,5 pp)"
    return "Yahoo ajustou de forma errada"


rc = rc.with_columns(pl.Series("natureza_correcao", [natureza(r) for r in rc.iter_rows(named=True)]))
rc.write_csv(OUT / "reconstrucoes.csv")
pl.DataFrame(eventos, infer_schema_length=None).write_csv(OUT / "eventos_na_janela.csv")
pl.DataFrame(precos, infer_schema_length=None).write_csv(OUT / "precos_usados.csv")
with pl.Config(tbl_rows=50, tbl_cols=20, tbl_width_chars=250, fmt_str_lengths=40):
    print(rc.select("ticker", "formation_date", "entrada_fechamento_bruto", "saida_fechamento_bruto", "proventos_dinheiro_janela",
                    "valor_distribuido_por_acao", "saida_ajustada", "ret_bruto_com_proventos_pct", "ret_reconstruido_pct",
                    "ret_reinvestido_data_ex_pct", "return_v9_pct", "dif_reconstruido_menos_v9_pp", "decisao"))
