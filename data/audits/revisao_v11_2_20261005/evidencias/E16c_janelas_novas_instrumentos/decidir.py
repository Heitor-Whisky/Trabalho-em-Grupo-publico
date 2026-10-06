# -*- coding: utf-8 -*-
"""E16c, passo 3: decide as duas janelas da GPA (BR_CVM_014826, PCAR3.SA) que passam a existir na formação v11.2 pela ligação PN -> ON de
02/03/2020 (E20) e cujo retorno do Yahoo ainda não tinha sido revisado.

  * 2020-03-31 (janela 2020-04-01 a 2020-06-30): Yahoo +18,0047%, rótulo divergente_inconclusivo. Regra do E16 para proventos: decide o valor
    do aviso por ação na data ex; série B3 do papel (PCAR3.B3, ON) confere -> b3_series.
  * 2020-12-31 (janela 2021-01-04 a 2021-03-31): Yahoo +233,7142%, rótulo sem_comparacao_b3_quebra. A janela atravessa a cisão parcial do GPA com
    entrega de ações da Sendas (ASAI3) 1:1. Regra do E02 (distribuição de outro ativo sem fator): saída ajustada = fechamento bruto de saída
    + razão x fechamento observado do ativo distribuído + proventos em dinheiro; documental.

Somente leitura fora desta pasta. Rodar da raiz do projeto, em P314, com PYTHONUTF8=1:
    python data/audits/revisao_v11_2_20261005/evidencias/E16c_janelas_novas_instrumentos/decidir.py
Precisa antes de baixar.py (índices IPE), listar_ipe.py e baixar_documentos.py (documentos e textos).

Convenção do valor do ativo distribuído: a do E02 (reconstruir.py, LEIA_ME e verificação independente do E02): o ativo distribuído é mantido até a
saída e vale o seu fechamento bruto NA DATA DE SAÍDA (sem reinvestimento). O texto da tarefa do E16c descreve o valor como o do primeiro pregão
do ativo; esse valor, e o do reinvestimento no ex, ficam como sensibilidade (campos sensibilidade_* de resultado.json e do motivo).
"""
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections  # noqa: E402

PASTA = Path(__file__).resolve().parent
REL = PASTA.relative_to(ROOT).as_posix()
FORMACAO = ROOT / "data/audits/formacao_v11_2_20261005/resultado_sem_correcoes"
CORRECOES_V11_2 = ROOT / "data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet"
SERIE_B3 = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"
EVENTOS_VINCULADOS = ROOT / "data/research/serie_b3_20261002/eventos_vinculados.parquet"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet"
EV_ACOES = ROOT / "data/research/eventos_b3_20261002/eventos_acoes.parquet"
EV_DINHEIRO = ROOT / "data/research/eventos_b3_20261002/eventos_dinheiro.parquet"
CID = "BR_CVM_014826"
SIMBOLO = "PCAR3.SA"
SIMBOLO_B3 = "PCAR3.B3"
W1, W2 = "2020-03-31", "2020-12-31"
COLUNAS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
           "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]
DISPONIBILIDADE_W1 = "2020-04-23"   # aviso aos acionistas de dividendos (IPE 2020-04-23)
DISPONIBILIDADE_W2 = "2021-02-19"   # fato relevante conjunto de listagem da Sendas (data de corte, ex e ASAI3); a razão já constava do FR de 2020-12-14


def br(x, casas=4):
    return f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(x, casas=4):
    return br(x * 100, casas) + "%"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------------------------ textos e fontes
FONTES = {f["arquivo"].split("/")[-1]: f for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}


def doc(prefixo):
    achados = [k for k in FONTES if k.startswith(prefixo)]
    if len(achados) != 1:
        raise ValueError(f"documento {prefixo}: {achados}")
    return FONTES[achados[0]]


def prot(f):
    return re.search(r"numProtocolo=(\d+)", f["url"]).group(1)


def texto(f):
    return re.sub(r"\s+", " ", (PASTA / "textos" / (Path(f["arquivo"]).stem + ".txt")).read_text(encoding="utf-8")).lower()


def exigir(f, *trechos):
    """Cada valor, data ou razão usado tem de estar no texto extraído do documento; senão a execução falha."""
    t = texto(f)
    for x in trechos:
        if re.sub(r"\s+", " ", x).lower() not in t:
            raise ValueError(f"trecho não encontrado em {f['arquivo']}: {x!r}")


def conferir_sha(f):
    if sha256(PASTA / f["arquivo"]) != f["sha256"]:
        raise ValueError(f"sha256 diferente do registrado: {f['arquivo']}")


D_AV = doc("GPA_2020-04-23_AV_dividendos_JCP")
D_ATA = doc("GPA_2020-04-23_AGOE_remuneracao_ata")
D_RCA = [doc("GPA_2020-03-24_AV_aumento_capital_RCA"), doc("GPA_2020-05-14_AV_aumento_capital_RCA"), doc("GPA_2020-07-29_AV_aumento_capital_RCA")]
D_FR1214 = doc("GPA_2020-12-14_FR_reorganizacao_CBD_Sendas")
D_FR1231 = doc("GPA_2020-12-31_FR_aprovacao_cisao")
D_FR0219 = doc("GPA_2021-02-19_FR_listagem_Sendas")
D_IB0219 = doc("GPA_2021-02-19_IB_listagem_Sendas")
for f in [D_AV, D_ATA, D_FR1214, D_FR1231, D_FR0219, D_IB0219, *D_RCA]:
    conferir_sha(f)
exigir(D_AV, "R$ 0,582024107 por ação ordinária", "ex-dividendos a partir de 4 de maio de 2020", "posição acionária de 30 de abril de 2020",
       "R$ 155.869.933,33")
exigir(D_ATA, "R$ 155.869.933,33", "pago até 15 de junho de 2020")
for f in D_RCA:
    exigir(f, "plano", "opções")
exigir(D_FR1214, "na razão de uma ação de emissão de Sendas para cada uma ação de emissão do GPA")
exigir(D_FR1231, "na razão de uma ação de emissão de Sendas para cada uma ação de emissão de GPA", "aprovaram")
exigir(D_FR0219, "uma ação de emissão de Sendas para cada uma ação de emissão de GPA", "26 de fevereiro de 2021", "a partir de 01 de março de 2021",
       "ASAI3", "ex direito ao recebimento")
exigir(D_IB0219, "uma ação ordinária de Sendas para cada ação ordinária", "26 de fevereiro de 2021", "ASAI3", "liquidada em 3 de março de 2021")

# ------------------------------------------------------------------------------------------------------------------ dados
ret = pl.read_parquet(FORMACAO / "retornos_formacao.parquet").with_columns(pl.col("formation_date").cast(pl.String), pl.col("entry").cast(pl.String),
                                                                           pl.col("exit").cast(pl.String))
painel = pl.read_parquet(FORMACAO / "painel_formacao.parquet", columns=["company_id", "formation_date", "ticker", "name"]).with_columns(
    pl.col("formation_date").cast(pl.String))
ret3 = ret.filter(pl.col("horizon_months") == 3)


def janela(fd):
    r = ret3.filter((pl.col("company_id") == CID) & (pl.col("formation_date") == fd))
    if r.height != 1:
        raise ValueError(f"janela {fd}: {r.height} linhas")
    r = r.row(0, named=True)
    p = painel.filter((pl.col("company_id") == CID) & (pl.col("formation_date") == fd))
    if p.height != 1 or p["ticker"][0] != "PCAR3" or r["provider_symbol"] != SIMBOLO:
        raise ValueError(f"janela {fd}: painel/símbolo inesperado")
    if r["return_status"] != "observed" or not r["entry_traded"] or not r["exit_traded"]:
        raise ValueError(f"janela {fd}: retorno do Yahoo não observado")
    return r


J1, J2 = janela(W1), janela(W2)
assert (J1["entry"], J1["exit"]) == ("2020-04-01", "2020-06-30") and (J2["entry"], J2["exit"]) == ("2021-01-04", "2021-03-31")
assert abs(J1["return_yahoo_adj"] - 0.1800470663418141) < 1e-12 and abs(J2["return_yahoo_adj"] - 2.337141726849174) < 1e-12

cot = pl.concat([pl.read_parquet(COTAHIST.__str__().format(y)) for y in (2020, 2021)]).filter(pl.col("market_type_code") == "010").with_columns(
    pl.col("date").cast(pl.String))


def cotahist(ticker, dia):
    x = cot.filter((pl.col("ticker") == ticker) & (pl.col("date") == dia))
    if x.height != 1:
        raise ValueError(f"COTAHIST {ticker} {dia}: {x.height} linhas")
    return x.row(0, named=True)


s = pl.read_parquet(SERIE_B3).filter(pl.col("provider_symbol") == SIMBOLO_B3).with_columns(pl.col("date").cast(pl.String)).sort("date")
ev = pl.read_parquet(EVENTOS_VINCULADOS).filter(pl.col("provider_symbol") == SIMBOLO_B3).with_columns(pl.col("date").cast(pl.String), pl.col("com_date").cast(pl.String))
y = pl.read_parquet(YAHOO).filter(pl.col("provider_symbol") == SIMBOLO).with_columns(pl.col("date").cast(pl.String)).sort("date")


def barra(fonte, dia):
    x = fonte.filter(pl.col("date") == dia)
    if x.height != 1:
        raise ValueError(f"barra {dia}: {x.height}")
    return x.row(0, named=True)


# ------------------------------------------------------------------------------------------------------------------ janela 1: proventos (E16)
e1, x1 = cotahist("PCAR3", J1["entry"]), cotahist("PCAR3", J1["exit"])
b3e, b3x = barra(s, J1["entry"]), barra(s, J1["exit"])
for b, c in ((b3e, e1), (b3x, x1)):
    assert abs(b["close"] - c["close_per_unit"]) < 1e-9 and b["volume"] == c["quantity"] and b["volume"] > 0
assert b3e["adjustment_segment"] == b3x["adjustment_segment"] == 0 and b3e["source_ticker"] == b3x["source_ticker"] == "PCAR3"
assert b3e["isin"] == b3x["isin"] == "BRPCARACNOR3"
ret_b3_1 = b3x["adjusted_close"] / b3e["adjusted_close"] - 1
dias1 = s.filter((pl.col("date") > J1["entry"]) & (pl.col("date") <= J1["exit"]))
assert dias1.filter(pl.col("break_reason").is_not_null() | (pl.col("share_ratio") != 1.0) | pl.col("event_break")).height == 0
caixa1 = dias1.filter(pl.col("cash_per_share") > 0).select("date", "cash_per_share", "events").rows(named=True)
assert [c["date"] for c in caixa1] == ["2020-05-04"], caixa1
ev1 = ev.filter((pl.col("date") > J1["entry"]) & (pl.col("date") <= J1["exit"])).select("com_date", "date", "kind", "label", "value_per_share").rows(named=True)
assert len(ev1) == 1 and ev1[0]["label"] == "DIVIDENDO" and ev1[0]["com_date"] == "2020-04-30", ev1
D_AVISO = 0.582024107                        # aviso aos acionistas de 23/04/2020 (exigido no texto acima)
D_B3 = caixa1[0]["cash_per_share"]
pre_ex = barra(s, "2020-04-30")["close"]       # último fechamento com direito (data com 30/04/2020); ex em 04/05/2020 (1º pregão ex)
dif_b3 = abs(D_B3 - D_AVISO) / pre_ex
# Yahoo: fatores de provento na janela (razão adjusted/close entre barras consecutivas; o ruído de float32 do Yahoo é de ~1e-7, limiar 1e-4) e escala k da barra bruta do Yahoo
yy = y.with_columns((pl.col("adjusted_close") / pl.col("close")).alias("f")).with_columns((pl.col("f") / pl.col("f").shift(1)).alias("fr"))
fat1 = yy.filter((pl.col("date") > J1["entry"]) & (pl.col("date") <= J1["exit"]) & ((pl.col("fr") - 1).abs() > 1e-4)).select("date", "fr", "close").rows(named=True)
assert [f["date"] for f in fat1] == ["2020-05-04"], fat1
fator_y = fat1[0]["fr"]
d_y_bruto = pre_ex * (1 - 1 / fator_y)                    # provento por ação (em R$ brutos) que o fator do Yahoo equivale
d_y_escala = barra(yy, "2020-04-30")["close"] * (1 - 1 / fator_y)   # o mesmo na escala do Yahoo (barra da véspera já dividida por k)
dif_y = abs(d_y_bruto - D_AVISO) / pre_ex
# escala k do Yahoo (a barra bruta do Yahoo antes de 01/03/2021 é a COTAHIST dividida por uma constante)
ks = []
for d_ in y.filter((pl.col("date") >= "2020-01-02") & (pl.col("date") < "2021-03-01") & (pl.col("volume") > 0))["date"].to_list():
    try:
        ks.append(cotahist("PCAR3", d_)["close_per_unit"] / barra(y, d_)["close"])
    except ValueError:
        pass
ks = sorted(ks)
k_med, k_min, k_max = ks[len(ks) // 2], ks[0], ks[-1]
# autoconferência: fechamentos oficiais das pontas, provento do aviso reinvestido no ex (fator P/(P-D))
auto1 = x1["close_per_unit"] / e1["close_per_unit"] * (pre_ex / (pre_ex - D_AVISO)) - 1
assert abs(auto1 - ret_b3_1) < 1e-8, (auto1, ret_b3_1)
conv_doc1 = (x1["close_per_unit"] + D_AVISO) / e1["close_per_unit"] - 1
bruto1 = x1["close_per_unit"] / e1["close_per_unit"] - 1
# pontas: COTAHIST oficial x Yahoo reescalado por k
pont1 = {}
for lado, dia in (("entrada", J1["entry"]), ("saida", J1["exit"])):
    yb, cb = barra(y, dia), cotahist("PCAR3", dia)
    pont1[lado] = dict(data=dia, cotahist=cb["close_per_unit"], yahoo_bruto=yb["close"], yahoo_reescalado=yb["close"] * k_med,
                       desvio=yb["close"] * k_med / cb["close_per_unit"] - 1, volume_yahoo=yb["volume"], quantidade_cotahist=cb["quantity"])
decisao1 = "b3_series" if dif_b3 <= 1e-4 and dif_y > 1e-4 else None
if decisao1 != "b3_series":
    raise ValueError(f"janela 1: decisão fora do previsto (dif_b3={dif_b3}, dif_y={dif_y})")
prop1 = ret_b3_1

# ------------------------------------------------------------------------------------------------------------------ janela 2: cisão (E02)
e2, x2 = cotahist("PCAR3", J2["entry"]), cotahist("PCAR3", J2["exit"])
a1, ax = cotahist("ASAI3", "2021-03-01"), cotahist("ASAI3", J2["exit"])
primeiro = cot.filter(pl.col("ticker") == "ASAI3")["date"].min()
assert primeiro == "2021-03-01", primeiro
for c in (e2, x2, a1, ax):
    assert c["volume"] > 0 and c["quantity"] > 0 and c["close_per_unit"] > 0
RAZAO = 1.0                                   # uma ação da Sendas (ASAI3) por ação do GPA (FR 14/12/2020, FR 31/12/2020, FR 19/02/2021)
b3e2, b3x2 = barra(s, J2["entry"]), barra(s, J2["exit"])
assert abs(b3e2["close"] - e2["close_per_unit"]) < 1e-9 and abs(b3x2["close"] - x2["close_per_unit"]) < 1e-9
quebras2 = s.filter((pl.col("date") > J2["entry"]) & (pl.col("date") <= J2["exit"]) & (pl.col("break_reason").is_not_null() | pl.col("event_break")
                    | (pl.col("share_ratio") != 1.0))).select("date", "events", "break_reason").rows(named=True)
assert [q["date"] for q in quebras2] == ["2021-03-01"] and quebras2[0]["events"] == "CIS RED CAP", quebras2
assert b3e2["adjustment_segment"] == 0 and b3x2["adjustment_segment"] == 1
caixa2 = s.filter((pl.col("date") > J2["entry"]) & (pl.col("date") <= J2["exit"]) & (pl.col("cash_per_share") > 0)).height
ev2 = ev.filter((pl.col("date") > J2["entry"]) & (pl.col("date") <= J2["exit"])).select("com_date", "date", "kind", "label").rows(named=True)
assert caixa2 == 0 and len(ev2) == 1 and ev2[0]["label"] == "CIS RED CAP" and ev2[0]["com_date"] == "2021-02-26" and ev2[0]["date"] == "2021-03-01", ev2
# proventos em dinheiro do GPA com data com na janela: nenhum na B3 (próximo: data com 05/05/2021)
prox = ev.filter((pl.col("kind") == "cash") & (pl.col("com_date") > J2["entry"])).sort("com_date").row(0, named=True)
assert prox["com_date"] == "2021-05-05", prox
# ativo distribuído: sem proventos nem eventos em ações entre o 1º pregão e a saída (número de distribuição constante)
asai_dias = cot.filter((pl.col("ticker") == "ASAI3") & (pl.col("date") >= "2021-03-01") & (pl.col("date") <= J2["exit"]))
assert asai_dias["dist_number"].n_unique() == 1 and asai_dias.height == 23, asai_dias.height  # 23 pregões de 01/03 a 31/03/2021
asai_eventos = []
for p_, nome in ((EV_ACOES, "acoes"), (EV_DINHEIRO, "dinheiro")):
    d_ = pl.read_parquet(p_)
    d_ = d_.filter(pl.col("code") == "ASAI")
    col = "lastDatePrior" if nome == "acoes" else "lastDatePriorEx"
    for r in d_.iter_rows(named=True):
        dd = dt.datetime.strptime(r[col], "%d/%m/%Y").date().isoformat()
        asai_eventos.append((nome, dd, r.get("label") or r.get("corporateAction")))
assert all(dd > J2["exit"] for _, dd, _ in asai_eventos), asai_eventos   # o primeiro evento do ASAI3 é de 28/04/2021
# valores
entrada2 = e2["close_per_unit"]
saida_bruta2 = x2["close_per_unit"]
valor_asai_saida = RAZAO * ax["close_per_unit"]
valor_asai_1o = RAZAO * a1["close_per_unit"]
saida_aj2 = saida_bruta2 + valor_asai_saida + 0.0
prop2 = saida_aj2 / entrada2 - 1
sens_1o = (saida_bruta2 + valor_asai_1o) / entrada2 - 1
p_mae_1o = cotahist("PCAR3", "2021-03-01")["close_per_unit"]
fator_reinv = 1 + valor_asai_1o / p_mae_1o                    # convenção de fator: ativo do 1º pregão reinvestido na mãe no mesmo fechamento
sens_reinv = saida_bruta2 * fator_reinv / entrada2 - 1
bruto2 = saida_bruta2 / entrada2 - 1
yahoo2 = J2["return_yahoo_adj"]
# artefato do Yahoo: a barra bruta antes de 01/03/2021 vem dividida por k; nenhum fator de provento na janela
fat2 = yy.filter((pl.col("date") > J2["entry"]) & (pl.col("date") <= J2["exit"]) & ((pl.col("fr") - 1).abs() > 1e-4)).height
assert fat2 == 0
yc = {d_: barra(y, d_) for d_ in ("2021-02-26", "2021-03-01", J2["entry"], J2["exit"])}
k2 = cotahist("PCAR3", "2021-02-26")["close_per_unit"] / yc["2021-02-26"]["close"]
assert abs(k2 / k_med - 1) < 5e-3, (k2, k_med)
assert abs(yahoo2 - (yc[J2["exit"]]["adjusted_close"] / yc[J2["entry"]]["adjusted_close"] - 1)) < 1e-12
razao_yahoo_bruto = (yc[J2["exit"]]["close"] / yc[J2["entry"]]["close"]) - 1   # sem fator na janela, o retorno do Yahoo é o da barra bruta dividida por k
assert abs(yahoo2 - razao_yahoo_bruto) < 1e-4, (yahoo2, razao_yahoo_bruto)
pont2 = {}
for lado, dia, c in (("entrada", J2["entry"], e2), ("saida", J2["exit"], x2)):
    yb = barra(y, dia)
    pont2[lado] = dict(data=dia, cotahist=c["close_per_unit"], yahoo_bruto=yb["close"], yahoo_reescalado_se_antes_de_01_03_2021=(yb["close"] * k_med if dia < "2021-03-01" else yb["close"]),
                       volume_yahoo=yb["volume"], quantidade_cotahist=c["quantity"])
# regra: retorno é conhecido no fechamento da saída; ASAI3 negociou na saída (volume positivo) -> corrigir (documental), senão suspender
decisao2 = "documental" if ax["volume"] > 0 and ax["trades_count"] > 0 else "suspend"
assert decisao2 == "documental"

# ------------------------------------------------------------------------------------------------------------------ textos
doc1 = (f"RAD/CVM IPE {prot(D_AV)} (aviso aos acionistas de 23/04/2020: dividendos de R$ 0,582024107 por ação ordinária, ex em 04/05/2020); "
        f"RAD/CVM IPE {prot(D_ATA)} (ata da AGO/E de 23/04/2020: destinação do resultado de 2019); "
        + "; ".join(f"RAD/CVM IPE {prot(f)} (comunicação de aumento de capital por exercício de opções, {f['data_disponibilidade']})" for f in D_RCA))
doc2 = (f"RAD/CVM IPE {prot(D_FR1214)} (fato relevante de 14/12/2020: reorganização GPA/Sendas, 1 ação da Sendas por ação do GPA); "
        f"RAD/CVM IPE {prot(D_FR1231)} (fato relevante conjunto de 31/12/2020: AGE aprova a cisão, 1:1); "
        f"RAD/CVM IPE {prot(D_FR0219)} (fato relevante conjunto de 19/02/2021: data de corte 26/02/2021, GPA ex e ASAI3 a partir de 01/03/2021); "
        f"RAD/CVM IPE {prot(D_IB0219)} (comunicado de 19/02/2021: liquidação da distribuição em 03/03/2021)")

causa1 = "provento_yahoo_artefato_cisao"
causa2 = "cisao_ativo_distribuido_artefato_yahoo"
motivo1 = (f"Dividendo único da janela: R$ 0,582024107 por ação ON (aviso de 23/04/2020), data com 30/04/2020, ex em 04/05/2020 (R$ {br(pre_ex, 2)} na véspera). "
           f"A série B3 do papel (PCAR3.B3, ON, ISIN BRPCARACNOR3, segmento 0 nas duas pontas, volume positivo) confere (R$ {br(D_B3, 6)}, dif/pré-ex {dif_b3:.1e}); "
           f"o Yahoo aplica um fator de {br(fator_y, 6)} em 04/05/2020 ({pct(fator_y - 1, 2)} sobre a véspera; o provento documentado é {pct(D_AVISO / pre_ex, 2)} dela), que equivale a "
           f"R$ {br(d_y_bruto, 4)} por ação na escala bruta ({br(d_y_bruto / D_AVISO, 1)} vezes o aviso; dif/pré-ex {dif_y:.1e}) ou R$ {br(d_y_escala, 4)} na escala do Yahoo, em que a barra bruta "
           f"antes de 01/03/2021 vem dividida por k = {br(k_med, 4)} (artefato da cisão da Sendas): não é o provento do aviso em nenhuma das duas escalas. "
           f"O retorno é o da série B3: {pct(prop1)} contra {pct(J1['return_yahoo_adj'])} do Yahoo. Pela convenção documental do E03b (provento somado à saída, sem "
           f"reinvestimento) seria {pct(conv_doc1)}; o bruto sem provento, {pct(bruto1)}.")
motivo2 = (f"Cisão parcial do GPA com entrega de ações da Sendas (ASAI3), uma por ação do GPA (FR de 14/12/2020, AGE de 31/12/2020, FR de 19/02/2021), data de corte "
           f"26/02/2021, GPA ex e ASAI3 em negociação em 01/03/2021, liquidação em 03/03/2021 (dentro da janela). A série B3 quebra em 01/03/2021 (CIS RED CAP, sem fator). "
           f"O Yahoo não aplica fator na janela: a barra bruta do Yahoo antes de 01/03/2021 vem dividida por k = {br(k2, 4)}, e por isso entra a R$ {br(yc[J2['entry']]['close'], 4)} "
           f"em vez de R$ {br(entrada2, 2)} e sai a R$ {br(saida_bruta2, 2)} (+{br(yahoo2 * 100, 2)}%), o que não corresponde a nenhuma convenção. "
           f"Regra do E02 (ativo mantido até a saída): ({br(saida_bruta2, 2)} + 1 x {br(ax['close_per_unit'], 2)} (ASAI3 em {J2['exit']}) + 0 em dinheiro) / {br(entrada2, 2)} - 1 = {pct(prop2)}. "
           f"Sensibilidades: ASAI3 no 1º pregão (R$ {br(a1['close_per_unit'], 2)} em 01/03/2021) {pct(sens_1o)}; reinvestido na ex (convenção de fator) {pct(sens_reinv)}; "
           f"bruto sem a distribuição {pct(bruto2)}.")

# ------------------------------------------------------------------------------------------------------------------ correcoes
ev1_txt = (f"E16c E16c-01, PCAR3 {W1}, janela {J1['entry']} a {J1['exit']}: aviso aos acionistas de 23/04/2020 (IPE {prot(D_AV)}) e ata da AGO/E de 23/04/2020 (IPE {prot(D_ATA)}): "
           f"dividendos de R$ 155.869.933,33, R$ 0,582024107 por ação ON, posição de 30/04/2020, ações ex-dividendos a partir de 04/05/2020 (primeiro pregão ex = 04/05/2020, dentro da janela; "
           f"na B3, distribuição 162 -> 163). É o único provento da janela (os três avisos de aumento de capital de 24/03, 14/05 e 29/07/2020 são exercícios de opções do plano, sem direito de "
           f"preferência negociável). A série B3 do papel PCAR3.B3 (ON, ISIN BRPCARACNOR3; formação v11.2 só traz PCAR4.B3 antes de 02/03/2020) confere: R$ {br(D_B3, 6)}, fator "
           f"{br(pre_ex, 2)} / ({br(pre_ex, 2)} - 0,582024) = {br(pre_ex / (pre_ex - D_B3), 6)} (dif/pré-ex {dif_b3:.1e}). O Yahoo aplica o fator {br(fator_y, 6)} em 04/05/2020, equivalente a "
           f"R$ {br(d_y_bruto, 4)} por ação na escala bruta ({br(d_y_bruto / D_AVISO, 1)} x o aviso; dif/pré-ex {dif_y:.1e}) ou R$ {br(d_y_escala, 4)} na escala do Yahoo (barra bruta dividida por "
           f"k = {br(k_med, 4)} antes de 01/03/2021, artefato da cisão da Sendas): o Yahoo não confere em nenhuma das escalas. Regra do E16 para proventos: série B3 confere com o documento e o Yahoo não -> b3_series. Rótulo da v11.2: divergente_inconclusivo. "
           f"Pontas (COTAHIST oficial x Yahoo reescalado por k): entrada {J1['entry']} R$ {br(e1['close_per_unit'], 2)} ({e1['quantity']} ações) x R$ {br(pont1['entrada']['yahoo_reescalado'], 4)} "
           f"(desvio {pont1['entrada']['desvio'] * 100:.3f}%); saída {J1['exit']} R$ {br(x1['close_per_unit'], 2)} ({x1['quantity']} ações) x R$ {br(pont1['saida']['yahoo_reescalado'], 4)} "
           f"(desvio {pont1['saida']['desvio'] * 100:.3f}%). Retorno B3 (fechamentos oficiais, provento reinvestido no ex) {pct(prop1)}; Yahoo {pct(J1['return_yahoo_adj'])}; "
           f"convenção documental (E03b) {pct(conv_doc1)}. Retorno conhecido na saída ({J1['exit']}); evidência disponível em {DISPONIBILIDADE_W1}.")
ev2_txt = (f"E16c E16c-02, PCAR3 {W2}, janela {J2['entry']} a {J2['exit']}: cisão parcial do GPA com entrega de ações ordinárias da Sendas Distribuidora (ASAI3) aos acionistas, "
           f"na razão de uma ação da Sendas para cada ação do GPA (fato relevante de 14/12/2020, IPE {prot(D_FR1214)}; fato relevante conjunto de 31/12/2020, IPE {prot(D_FR1231)}, AGE aprova; "
           f"fato relevante conjunto de 19/02/2021, IPE {prot(D_FR0219)}: data de corte 26/02/2021, PCAR3 'ex direito ao recebimento' e ASAI3 em negociação a partir de 01/03/2021; "
           f"comunicado de 19/02/2021, IPE {prot(D_IB0219)}: liquidação em 03/03/2021). A B3 registra CIS RED CAP em 01/03/2021 sem fator (série B3 quebra: segmento 0 -> 1) e o Yahoo não "
           f"aplica fator na janela: a barra bruta do Yahoo antes de 01/03/2021 vem dividida por k = {br(k2, 4)} (entrada R$ {br(yc[J2['entry']]['close'], 4)} contra R$ {br(entrada2, 2)} na COTAHIST), "
           f"o que dá {pct(yahoo2)} e não corresponde a nenhuma convenção. Regra do E02 (distribuição de outro ativo sem fator; ativo mantido até a saída, sem reinvestimento): "
           f"entrada R$ {br(entrada2, 2)} (PCAR3, COTAHIST COTAHIST_A2021.ZIP, {e2['quantity']} ações); saída R$ {br(saida_bruta2, 2)} (PCAR3, {x2['quantity']} ações) + "
           f"{br(RAZAO, 0)} x R$ {br(ax['close_per_unit'], 2)} (ASAI3 em {J2['exit']}: {ax['trades_count']} negócios, volume R$ {br(ax['volume'], 0)}, distribuição {ax['dist_number']} constante desde 01/03/2021) "
           f"+ proventos em dinheiro R$ 0,00 (nenhum com data com na janela; o seguinte é de 05/05/2021). Sem outra quebra na janela. Sensibilidades: ASAI3 no 1º pregão (R$ {br(a1['close_per_unit'], 2)}, "
           f"{a1['trades_count']} negócios) {pct(sens_1o)}; reinvestido na ex (convenção de fator, {br(fator_reinv, 4)}) {pct(sens_reinv)}; bruto sem a distribuição {pct(bruto2)}. "
           f"Retorno {pct(prop2)}; conhecido na saída ({J2['exit']}); evidência disponível em {DISPONIBILIDADE_W2}.")

linhas = [
    dict(company_id=CID, formation_date=W1, entry=J1["entry"], exit=J1["exit"], entry_adjusted=b3e["adjusted_close"], exit_adjusted=b3x["adjusted_close"],
         entry_volume=int(b3e["volume"]), exit_volume=int(b3x["volume"]), entry_segment=int(b3e["adjustment_segment"]), exit_segment=int(b3x["adjustment_segment"]),
         evidence=ev1_txt, **{"return": prop1}, provider_symbol=SIMBOLO, correction_type="b3_series"),
    dict(company_id=CID, formation_date=W2, entry=J2["entry"], exit=J2["exit"], entry_adjusted=entrada2, exit_adjusted=saida_aj2,
         entry_volume=int(e2["quantity"]), exit_volume=int(x2["quantity"]), entry_segment=None, exit_segment=None,
         evidence=ev2_txt, **{"return": prop2}, provider_symbol=SIMBOLO, correction_type="documental"),
]
SCHEMA = {"company_id": pl.String, "formation_date": pl.String, "entry": pl.String, "exit": pl.String, "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64,
          "entry_volume": pl.Int64, "exit_volume": pl.Int64, "entry_segment": pl.Int64, "exit_segment": pl.Int64, "evidence": pl.String, "return": pl.Float64,
          "provider_symbol": pl.String, "correction_type": pl.String}
corr = pl.DataFrame(linhas, schema=SCHEMA).select(COLUNAS)
corr.write_csv(PASTA / "correcoes.csv")
corr.write_parquet(PASTA / "correcoes.parquet")

decisoes = pl.DataFrame([
    dict(company_id=CID, formation_date=W1, ticker="PCAR3", retorno_yahoo=J1["return_yahoo_adj"], retorno_proposto=prop1, diferenca_pp=(prop1 - J1["return_yahoo_adj"]) * 100,
         causa=causa1, decisao="b3_series", rotulo_sugerido="corrigido_para_b3", documento=doc1, motivo=motivo1),
    dict(company_id=CID, formation_date=W2, ticker="PCAR3", retorno_yahoo=yahoo2, retorno_proposto=prop2, diferenca_pp=(prop2 - yahoo2) * 100,
         causa=causa2, decisao="documental", rotulo_sugerido="corrigido_documental", documento=doc2, motivo=motivo2)])
decisoes.write_csv(PASTA / "decisoes.csv")

# ------------------------------------------------------------------------------------------------------------------ conferência com a formação
# apply_return_corrections(retornos, correcoes, strict=True) sobre o arquivo de retornos da formação v11.2 sem correções (somente leitura)
ret_raw = pl.read_parquet(FORMACAO / "retornos_formacao.parquet")
reload = load_return_corrections(PASTA / "correcoes.csv")
reload_pq = load_return_corrections(PASTA / "correcoes.parquet")
assert reload.select(COLUNAS).equals(reload_pq.select(COLUNAS), null_equal=True)
chaves = ["company_id", "formation_date"]
sozinhas = apply_return_corrections(ret_raw, reload, strict=True)
assert sozinhas.height == ret_raw.height and sozinhas.filter(pl.col("return_correction_type").is_not_null()).height == 2
comp = []
for fd, prop, tipo in ((W1, prop1, "b3_series"), (W2, prop2, "documental")):
    r = sozinhas.filter((pl.col("company_id") == CID) & (pl.col("formation_date").cast(pl.String) == fd) & (pl.col("horizon_months") == 3)).row(0, named=True)
    assert abs(r["return_yahoo_adj"] - prop) < 1e-12 and r["return_correction_type"] == tipo and r["return_status"] == "observed"
    assert abs(r["return_original"] - (J1 if fd == W1 else J2)["return_yahoo_adj"]) < 1e-12
    assert r["entry_traded"] and r["exit_traded"] and r["technical_available"]
    comp.append(dict(formation_date=fd, tipo=tipo, retorno_aplicado=r["return_yahoo_adj"], retorno_original=r["return_original"], entry_adjusted=r["entry_adjusted"],
                     exit_adjusted=r["exit_adjusted"], entry_price_source=r["entry_price_source"], exit_price_source=r["exit_price_source"]))
# as demais linhas ficam inalteradas
hit = reload.select(chaves).with_columns(pl.lit(True).alias("_hit"))
a_ = ret_raw.join(hit, on=chaves, how="left").with_row_index("_i")
b_ = sozinhas.join(hit, on=chaves, how="left").with_row_index("_i")
assert a_.height == b_.height
rest_a = a_.filter(pl.col("_hit").is_null()).sort(chaves + ["horizon_months"]).select("return_yahoo_adj", "entry_adjusted", "exit_adjusted", "return_status")
rest_b = b_.filter(pl.col("_hit").is_null()).sort(chaves + ["horizon_months"]).select("return_yahoo_adj", "entry_adjusted", "exit_adjusted", "return_status")
assert rest_a.equals(rest_b, null_equal=True)
# junto com as correções da v11.2 existentes: sem chave repetida e todas aplicadas
existentes = load_return_corrections(CORRECOES_V11_2)
assert existentes.join(reload.select(chaves), on=chaves, how="inner").height == 0
todas = pl.concat([existentes.select(COLUNAS), reload.select(COLUNAS)], how="vertical_relaxed")
assert not todas.select(chaves).is_duplicated().any()
junto = apply_return_corrections(ret_raw, todas, strict=True)
n_aplicadas_junto = junto.filter(pl.col("return_correction_type").is_not_null()).height
assert n_aplicadas_junto == todas.height == existentes.height + 2, (n_aplicadas_junto, todas.height)
n_existentes, n_total = existentes.height, todas.height

# ------------------------------------------------------------------------------------------------------------------ resultado.json
FONTES_REL = lambda f: f"{REL}/{f['arquivo']}"
ev_w1 = [FONTES_REL(D_AV), FONTES_REL(D_ATA)] + [FONTES_REL(f) for f in D_RCA] + [
    f"{REL}/textos/{Path(f['arquivo']).stem}.txt" for f in (D_AV, D_ATA)] + [
    "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2020.parquet (entrada 2020-04-01, saída 2020-06-30, véspera ex 2020-04-30)",
    "data/research/serie_b3_20261002/series_b3.parquet (PCAR3.B3)", "data/research/serie_b3_20261002/eventos_vinculados.parquet (PCAR3.B3)",
    "data/research/eventos_b3_20261002/eventos_dinheiro.parquet (PCAR)", "data/research/precos_yahoo_v11_20261004/precos.parquet (PCAR3.SA)",
    f"{REL}/ipe_candidatos.csv", f"{REL}/fontes.json", f"{REL}/correcoes.csv"]
ev_w2 = [FONTES_REL(f) for f in (D_FR1214, D_FR1231, D_FR0219, D_IB0219)] + [f"{REL}/textos/{Path(f['arquivo']).stem}.txt" for f in (D_FR1214, D_FR1231, D_FR0219, D_IB0219)] + [
    "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2021.parquet (PCAR3 2021-01-04 e 2021-03-31; ASAI3 2021-03-01 a 2021-03-31)",
    "data/research/serie_b3_20261002/series_b3.parquet (PCAR3.B3: quebra em 2021-03-01)", "data/research/serie_b3_20261002/eventos_vinculados.parquet (PCAR3.B3: CIS RED CAP)",
    "data/research/eventos_b3_20261002/eventos_acoes.parquet (PCAR e ASAI)", "data/research/eventos_b3_20261002/eventos_dinheiro.parquet (PCAR e ASAI)",
    "data/research/precos_yahoo_v11_20261004/precos.parquet (PCAR3.SA)", f"{REL}/ipe_candidatos.csv", f"{REL}/fontes.json", f"{REL}/correcoes.csv",
    "data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator/LEIA_ME.md (regra)", "data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator/verificacao.json (verificação do E02)"]
itens = [
    dict(id=f"{CID}|{W1}", company_id=CID, ticker="PCAR3", data_formacao=W1, provider_symbol=SIMBOLO, janela=[J1["entry"], J1["exit"]], causa=causa1, decisao="b3_series",
         rotulo_sugerido="corrigido_para_b3", rotulo_v11_2="divergente_inconclusivo", achado=motivo1, valor_original=J1["return_yahoo_adj"], valor_proposto=prop1,
         retorno_serie_b3=ret_b3_1, diferenca_proposto_yahoo_pp=(prop1 - J1["return_yahoo_adj"]) * 100, sensibilidade_convencao_documental=conv_doc1, retorno_bruto_sem_provento=bruto1,
         conferencia_provento=dict(aviso=D_AVISO, serie_b3=D_B3, dif_serie_pre_ex=dif_b3, yahoo_fator=fator_y, yahoo_provento_equivalente_bruto=d_y_bruto,
                                   yahoo_provento_equivalente_escala_yahoo=d_y_escala, dif_yahoo_pre_ex=dif_y, fechamento_pre_ex=pre_ex, data_ex="2020-05-04", data_com="2020-04-30",
                                   limite_dif=1e-4),
         escala_yahoo_k=dict(mediana=k_med, minimo=k_min, maximo=k_max, n=len(ks)), pontas=pont1, autoconferencia_b3=auto1,
         base_decisao="regra de proventos do E16: a série B3 confere com o aviso e o Yahoo não (fator ~6,8 vezes o provento documentado)",
         data_disponibilidade_evidencia=DISPONIBILIDADE_W1, retorno_conhecido_em=J1["exit"], evidencias=ev_w1),
    dict(id=f"{CID}|{W2}", company_id=CID, ticker="PCAR3", data_formacao=W2, provider_symbol=SIMBOLO, janela=[J2["entry"], J2["exit"]], causa=causa2, decisao="documental",
         rotulo_sugerido="corrigido_documental", rotulo_v11_2="sem_comparacao_b3_quebra", achado=motivo2, valor_original=yahoo2, valor_proposto=prop2,
         diferenca_proposto_yahoo_pp=(prop2 - yahoo2) * 100, sensibilidade_asai3_primeiro_pregao=sens_1o, sensibilidade_reinvestido_na_ex=sens_reinv, retorno_bruto_sem_distribuicao=bruto2,
         componentes=dict(entrada=entrada2, saida_bruta=saida_bruta2, razao=RAZAO, asai3_saida=ax["close_per_unit"], asai3_primeiro_pregao=a1["close_per_unit"],
                          primeiro_pregao_asai3=primeiro, dinheiro=0.0, saida_ajustada=saida_aj2, negocios_asai3_saida=ax["trades_count"], volume_asai3_saida=ax["volume"]),
         escala_yahoo_k=dict(k_2021_02_26=k2), pontas=pont2, quebras_na_janela=quebras2, eventos_asai3_depois_da_saida=asai_eventos,
         base_decisao="regra do E02: razao em fonte primaria anterior a saida, ativo distribuido com negocio na saida e preco bruto observavel na COTAHIST; sem outra quebra",
         data_disponibilidade_evidencia=DISPONIBILIDADE_W2, retorno_conhecido_em=J2["exit"], evidencias=ev_w2)]
insumos_locais = {}
for ano in (2020, 2021):
    pq = Path(str(COTAHIST).format(ano))
    zsha = pl.read_parquet(pq, columns=["source_file", "source_sha256"]).unique().row(0, named=True)
    insumos_locais[pq.relative_to(ROOT).as_posix()] = dict(sha256_parquet=sha256(pq), origem=f"https://bvmf.bmfbovespa.com.br/InstDados/SerHist/{zsha['source_file']}",
                                                           sha256_zip_origem=zsha["source_sha256"])
resultado = dict(
    tema="E16c_janelas_novas_instrumentos", titulo="Janelas novas da GPA (PCAR3) na formação v11.2 pela ligação PN -> ON de 02/03/2020", data="2026-10-06", pasta=REL,
    insumo=dict(formacao="data/audits/formacao_v11_2_20261005/resultado_sem_correcoes", correcoes_existentes="data/audits/revisao_v11_2_20261005/retornos/correcoes_v11_2.parquet",
                serie_b3="data/research/serie_b3_20261002/series_b3.parquet (PCAR3.B3)", cotahist="data/research/cotahist_vista_v11_20261004/anos"),
    resumo=(f"Duas janelas da GPA (PCAR3.SA). 2020-03-31: Yahoo {pct(J1['return_yahoo_adj'])} -> {pct(prop1)} (b3_series; o fator do Yahoo em 04/05/2020 equivale a "
            f"R$ {br(d_y_bruto, 2)} por ação contra R$ 0,582024 do aviso). 2020-12-31: Yahoo {pct(yahoo2)} -> {pct(prop2)} (documental, regra do E02: PCAR3 R$ {br(saida_bruta2, 2)} + "
            f"1 ASAI3 a R$ {br(ax['close_per_unit'], 2)} na saída; com ASAI3 do 1º pregão, R$ {br(a1['close_per_unit'], 2)}, seria {pct(sens_1o)}). Duas correções, nenhuma suspensão."),
    criterios=["E16 (proventos): decide o valor do aviso por ação na data ex; série B3 confere (|D_aviso - D_fonte| / fechamento pré-ex <= 1e-4) -> b3_series",
               "E02 (distribuição de outro ativo sem fator): saída ajustada = fechamento bruto de saída + razão x fechamento observado do ativo distribuído na data de saída + proventos em dinheiro; documental",
               "diferença <= 1 pp: manter; > 1 pp: b3_series, documental, manter ou suspend"],
    insumos_locais_cotahist=insumos_locais,
    itens=itens,
    conferencia_formacao=dict(sozinhas=comp, correcoes_v11_2_existentes=n_existentes, correcoes_totais=n_total, aplicadas_junto=int(n_aplicadas_junto),
                              demais_linhas_inalteradas=True, chave_repetida=False),
    alertas_sugeridos={f"{CID}|{W1}": "corrigido_para_b3", f"{CID}|{W2}": "corrigido_documental"},
    pendencias=["Verificação independente (o verificacao.json que montar_correcoes_v11_2.py e montar_alertas_janela_v11_2.py exigem) ainda não existe para este tema.",
                f"Valor do ativo distribuído: o texto da tarefa descreve o fechamento do 1º pregão da ASAI3 (R$ {br(a1['close_per_unit'], 2)}, {pct(sens_1o)}); a regra documentada e verificada do E02 usa o fechamento na data de saída (R$ {br(ax['close_per_unit'], 2)}, {pct(prop2)}). Foi usada a do E02, por consistência com as 10 linhas do E02 na base; a diferença é de {br((prop2 - sens_1o) * 100, 2)} pp.",
                "Provento do ativo distribuído: sem provento da ASAI3 entre 01/03 e 31/03/2021 (o primeiro é o de 28/04/2021; o desdobramento 1:5 é de 11/08/2021).",
                "As janelas vizinhas (2020-06-30, 2020-09-30 e 2021-03-31) têm as duas pontas do mesmo lado da cisão e não foram alteradas."],
    arquivos=["baixar.py", "listar_ipe.py", "baixar_documentos.py", "decidir.py", "decisoes.csv", "correcoes.csv", "correcoes.parquet", "fontes.json", "fontes/", "textos/",
              "ipe_candidatos.csv", "resultado.json", "manifest.json", "LEIA_ME.md"])
(PASTA / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

manifest = dict(executado_em=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                entradas={str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in (FORMACAO / "retornos_formacao.parquet", FORMACAO / "painel_formacao.parquet",
                                                                                        CORRECOES_V11_2, SERIE_B3, EVENTOS_VINCULADOS, YAHOO, Path(str(COTAHIST).format(2020)),
                                                                                        Path(str(COTAHIST).format(2021)), EV_ACOES, EV_DINHEIRO)},
                saidas={p.name: sha256(p) for p in (PASTA / "decisoes.csv", PASTA / "correcoes.csv", PASTA / "correcoes.parquet", PASTA / "resultado.json")},
                codigo=sha256(Path(__file__)))
(PASTA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
print(decisoes.select("formation_date", "retorno_yahoo", "retorno_proposto", "diferenca_pp", "decisao", "rotulo_sugerido"))
print("correções existentes", n_existentes, "total", n_total)
print("k", k_med, k_min, k_max, "k2", k2)
print("sens 1o pregão", sens_1o, "reinvestido", sens_reinv, "bruto", bruto2)
print("W1 dividendo equivalente yahoo", d_y_bruto, d_y_escala, "dif_y", dif_y, "dif_b3", dif_b3, "conv doc", conv_doc1, "bruto", bruto1)
