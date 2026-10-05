# -*- coding: utf-8 -*-
"""E17c (revisão v11.1): janelas de 3 meses da base v11 com subscrição, direito de prioridade ou cisão que nenhum tema decidiu,
mais as quatro janelas da auditoria independente de 04/10/2026, pela regra do E10.

Executar da raiz do projeto (P314), depois de baixar_documentos.py (fontes/ e textos/ prontos):
    python data/audits/revisao_v11_1_20261004/evidencias/E17c_subscricoes_auditoria/decidir.py

Janelas: as 10 linhas com grupo = "subscricao" de data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv e a IFCM3
2025-09-30 (grupo "acoes", com subscrição na mesma janela; o E17a a deixa para este tema).

Regra (E10, data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos: LEIA_ME.md, decidir.py e verificacao.json;
contraponto 4 do PLANO_V11: só preço OBSERVADO do direito):
  entrada = fechamento bruto da COTAHIST na entrada; saída = fechamento bruto × ações acumuladas + proventos da B3 (caixa, sem
  reinvestimento) + direitos por ação antiga (do aviso) × fechamento observado do direito no último pregão do direito até a saída
  (se o direito ainda negocia na saída, o fechamento da saída: desvio declarado do E10, sem olhar para frente).
  Reconstrói-se só quando valem as cinco condições: (1) o direito negociou até a saída; (2) o preço não está no piso (direito no
  preço mínimo, um tique, com banda de um tique × proporção acima de 1 pp: cotação censurada); (3) a proporção está em documento
  do RAD/CVM; (4) regra iii do E04: um tique × proporção ÷ fechamento da véspera <= p95 do |retorno anormal| diário (log do papel
  menos log do ^BVSP, 250 pregões limpos antes do dia ex, mínimo 60); (5) nenhuma outra quebra sem valor na janela.
  Bônus de subscrição entregues só a quem subscreve não entram para o acionista que vende o direito. Prioridade intransferível
  (sem direito negociável): o acionista que não aporta tem o retorno passivo pelo preço bruto (precedente E16-13, IFCM3
  2023-09-30), não o fator teórico do Yahoo.
  Decisão: reconstruível -> "manter" se |reconstruído - Yahoo| <= 1 pp (rótulo concordante), senão "documental";
  piso com banda documentada acima de 1 pp -> "suspender" (ressalva (a) da verificação do E10, adotada na v11: LEIA_ME da revisão
  v11, linha do E10); não reconstruível sem piso -> "suspender" se o Yahoo embute fator teórico no dia ex, "manter com alerta"
  se o Yahoo não ajusta e a banda não pode ser medida.

Saídas nesta pasta: decisoes.csv, correcoes.csv, resultado.json. Confere as correções com
marketdata.services.formation_panel.apply_return_corrections(..., strict=True) sobre a formação v11 sem correções (só leitura).
"""
import datetime as dt
import hashlib
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections  # noqa: E402

PASTA = Path(__file__).resolve().parent
REL = str(PASTA.relative_to(ROOT)).replace("\\", "/")
TRIAGEM = ROOT / "data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv"
RET = ROOT / "data/audits/formacao_v11_20261004/resultado/retornos_formacao.parquet"
RET0 = ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet"
COR_V11 = ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v11_20261004/base_principal.parquet"
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
COTAHIST_MANIFEST = ROOT / "data/research/cotahist_vista_v11_20261004/manifest.json"
SERIES = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
          ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet"]
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
SUPLEMENTOS = {"IFCM": "data/research/eventos_b3_v11_20261004", "ONCO": "data/research/eventos_b3_v11_20261004",
               "VVEO": "data/research/eventos_b3_v11_20261004", "JALL": "data/research/eventos_b3_v11_20261004",
               "CVCB": "data/research/eventos_b3_20261002", "VIVR": "data/research/eventos_b3_recuperadas_20261003"}
KEY = ["company_id", "formation_date"]
TOL = 0.01      # 1 pp: tolerância do "manter" (concordante) no E10
TOL_PISO = 1.0  # banda de um tique em pp acima da qual o direito no preço mínimo é cotação censurada
TICK = 0.01

# --------------------------------------------------------------------------------------------------------------------------
# Janelas (ordem da tarefa) e eventos lidos nos documentos (textos/). Cada trecho é conferido no texto do documento citado.
JANELAS = [("E17c-01", "BR_CVM_020702", "2013-06-30"), ("E17c-02", "BR_CVM_023310", "2023-03-31"), ("E17c-03", "BR_CVM_025496", "2023-06-30"),
           ("E17c-04", "BR_CVM_025682", "2026-06-30"), ("E17c-05", "BR_CVM_025747", "2024-12-31"), ("E17c-06", "BR_CVM_025747", "2025-03-31"),
           ("E17c-07", "BR_CVM_025747", "2025-06-30"), ("E17c-08", "BR_CVM_025747", "2025-09-30"), ("E17c-09", "BR_CVM_025747", "2025-12-31"),
           ("E17c-10", "BR_CVM_026123", "2024-03-31"), ("E17c-11", "BR_CVM_026123", "2025-09-30")]

EVENTOS = [
    dict(company_id="BR_CVM_020702", ticker="VIVR3", data_ex="2013-08-07", tipo="subscricao",
         evento="direito de preferência a debêntures conversíveis em ações (4ª emissão, VN R$ 1,00, subscrição ao par), negociável",
         direitos=[dict(ticker="VIVR11", isin="BRVIVRD01M17", por_acao=0.37278996, objeto="debênture conversível (DIR DEB)")],
         docs=[("389189", "para cada 1 (uma) Ação detida, o Acionista terá Direito de Preferência na subscrição de 0,37278996 Debêntures"),
               ("389189", "negociadas sem o Direito de Preferência (ex- subscrição) a partir de 7 de agosto de 2013"),
               ("389189", "Os Acionistas poderão negociar seus Direitos de Preferência"),
               ("389189", "será de R$1,00 (um real)")],
         b3_percentual=None,
         nota="Unidade do direito: uma debênture por direito (a COTAHIST cota o VIVR11 com fator 1); a B3 não registra o evento no suplemento."),
    dict(company_id="BR_CVM_023310", ticker="CVCB3", data_ex="2023-06-14", tipo="prioridade_intransferivel",
         evento="oferta pública primária com exclusão do direito de preferência e prioridade intransferível (bônus só para subscritores)",
         direitos=[],
         docs=[("1113621", "Não será admitida a negociação ou cessão, total ou parcial, dos Direitos de Prioridade a quaisquer terceiros, incluindo entre os próprios Acionistas"),
               ("1113621", "Primeira Data de Corte 13 de junho de 2023"),
               ("1113621", "Data do crédito dos Bônus de Subscrição nas contas de custódia dos subscritores"),
               ("1116010", "foram atribuídos como vantagem adicional aos subscritores das Ações, na proporção de 1 (um) bônus de subscrição para cada 2 (duas) Ações subscritas"),
               ("B3:061/2023-VNC", "A atualização é um procedimento interno e não gera impacto financeiro para os investidores nem altera o preço dos ativos mencionados")],
         b3_percentual=None,
         nota="Sem direito negociável e sem ativo entregue a quem não subscreveu: o retorno do acionista é o passivo pelo preço bruto."),
    dict(company_id="BR_CVM_025496", ticker="JALL3", data_ex="2023-08-21", tipo="subscricao",
         evento="aumento de capital privado com direito de preferência negociável",
         direitos=[dict(ticker="JALL1", isin="BRJALLD01OR5", por_acao=0.03168254, objeto="ação ordinária")],
         docs=[("1135771", "preferência para subscrever ações na proporção de 0,03168254 nova ação ordinária para cada 1 (uma) Ação"),
               ("1135771", "adquiridas a partir do dia 21 de agosto de 2023 (inclusive) não farão jus ao direito de preferência"),
               ("1135771", "correspondentes a R$ 0,44260702986 por ação")],
         b3_percentual=3.168254, nota="O dividendo de R$ 0,44260702986 (ex em 01/08/2023, registrado pela B3) entra como caixa."),
    dict(company_id="BR_CVM_025682", ticker="VVEO3", data_ex="2026-07-02", tipo="subscricao",
         evento="aumento de capital privado com direito de preferência negociável (prazo de exercício prorrogado até 31/08/2026)",
         direitos=[dict(ticker="VVEO1", isin="BRVVEOD01OR5", por_acao=3.0600879315689, objeto="ação ordinária")],
         docs=[("1538683", "direito de subscrever até 3,0600879315689 novas ações"),
               ("1538683", "A partir de 02 de julho de 2026 (inclusive), as ações de emissão da Companhia serão negociadas ex-direitos de subscrição"),
               ("1556028", "passa a se encerrar em 31 de agosto de 2026 (inclusive)")],
         b3_percentual=306.00879315689, nota="Negociação do VVEO1 na B3 de 02/07 a 26/08/2026 (suplemento da B3)."),
    dict(company_id="BR_CVM_025747", ticker="IFCM3", data_ex="2025-03-31", tipo="subscricao",
         evento="aumento de capital privado (capitalização de créditos) com direito de preferência negociável",
         direitos=[dict(ticker="IFCM1", isin="BRIFCMD03OR9", por_acao=0.85529442303, objeto="ação ordinária")],
         docs=[("1352121", "proporção de 0,85529442303 nova ação ordinária para cada 1 (uma) ação"),
               ("1352121", "adquiridas a partir do dia 31 de março de 2025 (inclusive) não farão jus ao direito de preferência")],
         b3_percentual=None, nota="A B3 não registra este evento no suplemento."),
    dict(company_id="BR_CVM_025747", ticker="IFCM3", data_ex="2025-04-17", tipo="subscricao",
         evento="direito de preferência a debêntures conversíveis em ações (3ª emissão, duas séries), negociável",
         direitos=[dict(ticker="IFCM11", isin="BRIFCMD01M15", por_acao=0.9273913, objeto="debênture conversível da 1ª série (VN R$ 1,00)"),
                   dict(ticker="IFCM12", isin="BRIFCMD02M14", por_acao=0.1315893, objeto="debênture conversível da 2ª série (integralização a R$ 0,72)")],
         docs=[("1361015", "0,9273913 Debênture da Primeira Série para cada 1 (uma) ação"),
               ("1361015", "0,1315893 Debênture da Segunda Série para cada 1 (uma) ação"),
               ("1361015", "adquiridas a partir do dia 17 de abril de 2025 (inclusive) não farão jus ao Direito de Preferência")],
         b3_percentual=None,
         nota="O aviso não diz o código de cada série: IFCM11 (D01) e IFCM12 (D02) ligados à 1ª e 2ª séries pela ordem do ISIN. Os dois fecham no piso, então a banda não depende da ligação."),
    dict(company_id="BR_CVM_025747", ticker="IFCM3", data_ex="2025-07-31", tipo="grupamento", razao=0.05,
         evento="grupamento de 20 ações em 1 (sem registro no suplemento da B3)",
         docs=[("1405589", "passará a ser negociada exclusivamente sob a forma grupada, na proporção de 20:1"),
               ("1395727", "na proporção de 20 (vinte) ações convertidas em 1 (uma) ação")],
         nota="A série B3 marca quebra (G sem razão registrada); a razão documentada dá o valor."),
    dict(company_id="BR_CVM_025747", ticker="IFCM3", data_ex="2025-09-12", tipo="subscricao",
         evento="aumento de capital privado (capitalização de notas comerciais) com direito de preferência negociável; proporção rerratificada em 14/09/2025",
         direitos=[dict(ticker="IFCM1", isin="BRIFCMD04OR7", por_acao=1.120771853, objeto="ação ordinária")],
         docs=[("1423700", "proporção de 1,120771853 nova ação ordinária para cada 1 (uma) ação"),
               ("1423700", "ao invés de 1,451857486 inicialmente aprovado"),
               ("1423700", "adquiridas a partir do dia 12 de setembro de 2025 (inclusive) não farão jus ao direito de preferência")],
         b3_percentual=None,
         nota="Proporção final (rerratificada depois do dia ex) 1,120771853; a inicial era 1,451857486. Com qualquer das duas a banda passa de 1 pp."),
    dict(company_id="BR_CVM_025747", ticker="IFCM3", data_ex="2025-11-07", tipo="grupamento", razao=0.05,
         evento="grupamento de 20 ações em 1 (registrado pela B3, fator 0,05)",
         docs=[("1441399", "em 7 de novembro de 2025, a totalidade das ações representativas do capital social da Companhia passará a ser negociada exclusivamente sob a forma grupada, na proporção de 20:1")],
         nota="A série B3 aplica a razão 0,05 em 07/11/2025, sem quebra."),
    dict(company_id="BR_CVM_025747", ticker="IFCM3", data_ex="2025-11-12", tipo="subscricao",
         evento="aumento de capital privado (capitalização de créditos) com direito de preferência negociável, proporção após o grupamento",
         direitos=[dict(ticker="IFCM1", isin="BRIFCMD05OR4", por_acao=0.015248780, objeto="ação ordinária")],
         docs=[("1437823", "proporção de 0,015248780 nova ação ordinária para cada 1 (uma) ação"),
               ("1437823", "negociadas ex-direito de subscrição desde 12 de novembro de 2025")],
         b3_percentual=1.524878067, nota="A marca G do dia 12/11 é a remanescente do grupamento de 07/11 (já valorado na série)."),
    dict(company_id="BR_CVM_025747", ticker="IFCM3", data_ex="2026-01-16", tipo="subscricao",
         evento="aumento de capital privado com direito de preferência negociável",
         direitos=[dict(ticker="IFCM1", isin="BRIFCMD06OR2", por_acao=0.079192354, objeto="ação ordinária")],
         docs=[("1466878", "proporção de 0,079192354 nova ação ordinária para cada 1 (uma) ação"),
               ("1466878", "adquiridas a partir do dia 16 de janeiro de 2026 (inclusive) não farão jus ao direito de preferência")],
         b3_percentual=7.919235400, nota=""),
    dict(company_id="BR_CVM_025747", ticker="IFCM3", data_ex="2026-03-27", tipo="subscricao",
         evento="aumento de capital privado com direito de preferência negociável",
         direitos=[dict(ticker="IFCM1", isin="BRIFCMD07OR0", por_acao=0.047876656, objeto="ação ordinária")],
         docs=[("1493337", "proporção de 0,047876656 nova ação ordinária para cada 1 (uma) ação"),
               ("1493337", "adquiridas a partir do dia 27 de março de 2026 (inclusive) não farão jus ao direito de preferência")],
         b3_percentual=4.787665682, nota="O IFCM1 ainda negocia na saída (31/03/2026): vale o fechamento da saída."),
    dict(company_id="BR_CVM_026123", ticker="ONCO3", data_ex="2024-05-28", tipo="subscricao",
         evento="aumento de capital privado com direito de preferência negociável",
         direitos=[dict(ticker="ONCO1", isin="BRONCOD01OR1", por_acao=0.22700391, objeto="ação ordinária")],
         docs=[("1241938", "o direito de subscrever 0,22700391 Nova Ação"),
               ("1241938", "subscrição das Ações a partir do dia 28 de maio de 2024 (inclusive)")],
         b3_percentual=None, nota="A B3 não registra este evento no suplemento."),
    dict(company_id="BR_CVM_026123", ticker="ONCO3", data_ex="2025-10-09", tipo="subscricao",
         evento="aumento de capital privado com direito de preferência negociável e bônus de subscrição só para quem subscreve",
         direitos=[dict(ticker="ONCO1", isin="BRONCOD02OR9", por_acao=1.03089458391, objeto="ação ordinária")],
         docs=[("1430840", "exercer direito de preferência na subscrição de 1,03089458391 novas ações"),
               ("1430840", "serão emitidos Bônus de Subscrição como vantagem adicional aos subscritores das ações"),
               ("1430840", "a partir de 09 de outubro de 2025 (inclusive), as ações de emissão da Companhia serão negociadas ex-direitos de subscrição")],
         b3_percentual=103.08945839, nota="Os bônus (1 por ação subscrita) ficam fora: só quem subscreve os recebe."),
]


# --------------------------------------------------------------------------------------------------------------------------
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def pct(x, k=4):
    return "NA" if x is None else f"{100 * x:.{k}f}%".replace(".", ",")


def num(x, k=6):
    return "NA" if x is None else f"{x:.{k}g}".replace(".", ",")


def ppf(x, sinal=False):
    return "NA" if x is None else (f"{x:+.4f} pp" if sinal else f"{x:.4f} pp").replace(".", ",")


def norm(t):
    t = unicodedata.normalize("NFC", t).replace("​", " ").replace("\xa0", " ").replace("­", "")
    return re.sub(r"\s+", " ", t)


def fontes():
    reg = json.loads((PASTA / "fontes.json").read_text("utf8"))
    for d in reg:
        if sha(PASTA / d["arquivo"]) != d["sha256"]:
            raise SystemExit(f"sha256 difere de fontes.json: {d['arquivo']}")
    por_prot = {}
    for d in reg:
        k = d["protocolo_ipe"] if d.get("protocolo_ipe") else ("B3:061/2023-VNC" if "061_2023" in d["arquivo"] else d["arquivo"])
        por_prot[k] = d
    return reg, por_prot


def conferir_trechos(por_prot):
    """Cada trecho citado precisa estar no texto extraído do documento (espaços normalizados)."""
    out = {}
    for ev in EVENTOS:
        conf = []
        for prot, trecho in ev["docs"]:
            d = por_prot[prot]
            txt = norm((PASTA / "textos" / (Path(d["arquivo"]).stem + ".txt")).read_text("utf8"))
            ok = norm(trecho) in txt
            if not ok:
                raise SystemExit(f"trecho não encontrado em {d['arquivo']}: {trecho}")
            conf.append({"protocolo": prot, "arquivo": d["arquivo"], "sha256": d["sha256"], "url": d["url"], "data_disponibilidade": d["data_disponibilidade"],
                         "consultado_em": d["consultado_em"], "trecho": trecho})
        out[(ev["company_id"], ev["data_ex"])] = conf
    return out


def suplementos():
    """Registros de subscrição e de grupamento do suplemento da B3 (sha256 conferido contra o manifesto da coleta)."""
    rows, arquivos = [], {}
    for cod, pasta in SUPLEMENTOS.items():
        f = ROOT / pasta / "respostas" / f"supplement_{cod}.json"
        man = json.loads((ROOT / pasta / "manifest.json").read_text("utf8"))["files"]
        dig = sha(f)
        if man.get(f.name) != dig:
            raise SystemExit(f"{f}: sha256 difere do manifesto")
        arquivos[cod] = {"arquivo": str(f.relative_to(ROOT)).replace("\\", "/"), "sha256": dig}
        if f.stat().st_size == 0:
            continue
        for comp in json.loads(f.read_text("utf8")):
            for s in comp.get("subscriptions") or []:
                rows.append({"codigo": cod, "label": s["label"], "percentual": float(s["percentage"].replace(".", "").replace(",", ".")),
                             "preco": s["priceUnit"], "periodo": s.get("tradingPeriod"), "data_com": s["lastDatePrior"], "isin": s["isinCode"]})
            for s in comp.get("stockDividends") or []:
                rows.append({"codigo": cod, "label": s["label"], "fator": float(s["factor"].replace(".", "").replace(",", ".")), "data_com": s["lastDatePrior"],
                             "isin": s["isinCode"]})
    return rows, arquivos


def cotahist(anos, tickers):
    files = [COTAHIST / f"COTAHIST_VISTA_{a}.parquet" for a in sorted(anos)]
    cols = ["date", "ticker", "bdi_code", "share_spec", "isin", "close_raw", "quote_factor", "close_per_unit", "trades_count", "quantity", "volume",
            "dist_number", "source_file", "source_line", "source_sha256"]
    return (pl.scan_parquet(files).filter(pl.col("ticker").is_in(tickers)).select(cols).collect()
            .with_columns(pl.col("date").str.to_date()).sort("ticker", "date"))


def cotahist_hashes(anos):
    man = json.loads(COTAHIST_MANIFEST.read_text("utf8")).get("outputs_sha256", {})
    out = {}
    for a in sorted(anos):
        f = COTAHIST / f"COTAHIST_VISTA_{a}.parquet"
        dig = sha(f)
        ref = next((v for k, v in man.items() if k.replace("\\", "/").endswith(f.name)), None)
        if ref is not None and ref != dig:
            raise SystemExit(f"{f.name}: sha256 difere do manifesto da COTAHIST v11")
        out[f.name] = {"sha256": dig, "confere_manifesto": ref == dig if ref else None}
    return out


def series(simbolos):
    cols = ["provider_symbol", "date", "close", "close_raw", "financial_volume", "isin", "dist_number", "cash_per_share", "share_ratio",
            "ratio_event", "cash_event", "events", "ex_marks", "break_reason", "log_gross"]
    fr = []
    for f in SERIES:
        lf = pl.scan_parquet(f)
        have = lf.collect_schema().names()
        fr.append(lf.filter(pl.col("provider_symbol").is_in(simbolos)).select([c if c in have else pl.lit(None).alias(c) for c in cols])
                  .collect().with_columns(pl.lit(str(f.relative_to(ROOT)).replace("\\", "/")).alias("arquivo_serie")))
    s = pl.concat(fr, how="vertical_relaxed").sort("provider_symbol", "date")
    if s.select("provider_symbol", "date").is_duplicated().any():
        raise SystemExit("série B3 duplicada entre arquivos")
    return s.with_columns(pl.col("ex_marks").fill_null(""), pl.col("events").fill_null(""),
                          pl.col("close").shift(1).over("provider_symbol").alias("close_prev"))


def yahoo(simbolos):
    y = (pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol").is_in(simbolos + ["^BVSP"]))
         .select("provider_symbol", "date", "close", "adjusted_close").collect().sort("provider_symbol", "date")
         .with_columns(pl.col("adjusted_close").shift(1).over("provider_symbol").alias("ya_prev")))
    mkt = y.filter(pl.col("provider_symbol") == "^BVSP").select("date", (pl.col("adjusted_close") / pl.col("ya_prev")).log().alias("lr_mkt"))
    return y.filter(pl.col("provider_symbol") != "^BVSP"), mkt


def ruido(s, d):
    x = s.filter((pl.col("date") < d) & pl.col("break_reason").is_null() & (pl.col("events") == "") & pl.col("lr_anormal").is_not_null()).tail(250)
    return (float(x["lr_anormal"].abs().quantile(0.95)) if x.height >= 60 else None), x.height


# --------------------------------------------------------------------------------------------------------------------------
def main():
    reg, por_prot = fontes()
    trechos = conferir_trechos(por_prot)
    sup, sup_arquivos = suplementos()

    tri = pl.read_csv(TRIAGEM, infer_schema_length=0)
    alvo = tri.filter((pl.col("grupo") == "subscricao") | ((pl.col("company_id") == "BR_CVM_025747") & (pl.col("formation_date") == "2025-09-30")))
    if sorted(map(tuple, alvo.select(KEY).rows())) != sorted((c, f) for _, c, f in JANELAS):
        raise SystemExit("janelas da triagem diferem da lista do E17c")
    r = pl.read_parquet(RET).with_columns(pl.col("formation_date").cast(pl.Date))
    r0 = pl.read_parquet(RET0).with_columns(pl.col("formation_date").cast(pl.Date))
    base = pl.read_parquet(BASE).with_columns(pl.col("formation_date").cast(pl.Date))
    jan = pl.DataFrame([{"id": i, "company_id": c, "formation_date": dt.date.fromisoformat(f)} for i, c, f in JANELAS])
    w = (jan.join(r.select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "return_status", "return_correction_type"]), on=KEY, how="left")
         .join(base.select(KEY + ["ticker", "name", "return_cross_check", "janela_com_alerta"]), on=KEY, how="left"))
    if w["entry"].null_count() or w["ticker"].null_count():
        raise SystemExit("janela sem linha na formação v11 ou na base v11")
    if w["return_correction_type"].drop_nulls().len():
        raise SystemExit("janela já corrigida na formação v11")

    tickers = sorted(set(w["ticker"].to_list()))
    ev_tk = sorted({d["ticker"] for e in EVENTOS for d in e.get("direitos", [])})
    anos = sorted({d.year for d in w["entry"].to_list() + w["exit"].to_list()})
    c = cotahist(anos, tickers + ev_tk)
    hashes = cotahist_hashes(anos)
    b3syms = [t + ".B3" for t in tickers]
    s_all = series(b3syms)
    yb, mkt = yahoo(w["provider_symbol"].unique().to_list())
    s_all = s_all.join(mkt, on="date", how="left").with_columns((pl.col("log_gross") - pl.col("lr_mkt")).alias("lr_anormal"))

    decisoes, correcoes, itens = [], [], []
    for jr in w.iter_rows(named=True):
        cid, fd, tk, sym = jr["company_id"], jr["formation_date"], jr["ticker"], jr["provider_symbol"]
        ent, sai, r_y = jr["entry"], jr["exit"], jr["return_yahoo_adj"]
        s = s_all.filter(pl.col("provider_symbol") == tk + ".B3")
        acao = c.filter((pl.col("ticker") == tk) & (pl.col("bdi_code") == "02"))
        pe = acao.filter(pl.col("date") == ent)
        ps = acao.filter(pl.col("date") == sai)
        if pe.height != 1 or ps.height != 1:
            raise SystemExit(f"{tk} {fd}: ponta sem barra única na COTAHIST")
        pe, ps = pe.row(0, named=True), ps.row(0, named=True)
        p_ent, p_sai = pe["close_per_unit"], ps["close_per_unit"]
        evs = sorted([e for e in EVENTOS if e["company_id"] == cid and ent < dt.date.fromisoformat(e["data_ex"]) <= sai], key=lambda e: e["data_ex"])
        if not evs:
            raise SystemExit(f"{tk} {fd}: nenhum evento documentado na janela")
        inwin = s.filter((pl.col("date") > ent) & (pl.col("date") <= sai))
        # conferência das pontas com a série B3 (fechamento bruto)
        for d, p in [(ent, p_ent), (sai, p_sai)]:
            b = s.filter(pl.col("date") == d)
            if b.height != 1 or abs(b["close_raw"][0] - p) > 1e-9:
                raise SystemExit(f"{tk} {d}: série B3 e COTAHIST diferem na ponta")
        # ---- caminho dos eventos (ações acumuladas, proventos, direitos)
        grup = {dt.date.fromisoformat(e["data_ex"]): e for e in evs if e["tipo"] == "grupamento"}
        N, cash, prov_txt, razoes_txt = 1.0, 0.0, [], []
        N_at = {}
        for b in inwin.iter_rows(named=True):
            if b["date"] in grup:
                g = grup[b["date"]]
                if not (abs(b["share_ratio"] - 1.0) < 1e-12 or abs(b["share_ratio"] - g["razao"]) < 1e-9):
                    raise SystemExit(f"{tk} {b['date']}: razão da série difere da documentada")
                N *= g["razao"]
                razoes_txt.append(f"{b['date']}: ×{num(g['razao'])} ({'registrada pela B3' if abs(b['share_ratio'] - g['razao']) < 1e-9 else 'documentada; a série marca quebra'})")
            elif b["share_ratio"] is not None and abs(b["share_ratio"] - 1.0) > 1e-12:
                raise SystemExit(f"{tk} {b['date']}: razão da série sem documento no E17c")
            if b["cash_per_share"]:
                cash += N * b["cash_per_share"]
                prov_txt.append(f"{b['date']}: R$ {num(b['cash_per_share'], 10)} por ação ({b['events']})")
            N_at[b["date"]] = N
        # quebras da série na janela e a explicação documental de cada uma
        quebras, outras = [], []
        datas_ev = {dt.date.fromisoformat(e["data_ex"]): e for e in evs}
        for b in inwin.filter(pl.col("break_reason").is_not_null()).iter_rows(named=True):
            e = datas_ev.get(b["date"])
            expl = None
            if e is not None and e["tipo"] == "grupamento" and "G" in b["ex_marks"]:
                expl = f"grupamento documentado ({num(e['razao'])})"
            elif e is not None and e["tipo"] == "subscricao" and "S" in b["ex_marks"]:
                resto = b["ex_marks"].replace("S", "")
                anterior_g = [d for d, g in grup.items() if 0 < (b["date"] - d).days <= 10]
                if resto == "":
                    expl = "subscrição documentada"
                elif resto == "G" and anterior_g:
                    expl = f"subscrição documentada; marca G remanescente do grupamento de {anterior_g[0]} (já valorado)"
            quebras.append({"data": str(b["date"]), "motivo": b["break_reason"], "marcas": b["ex_marks"], "explicacao": expl})
            if expl is None:
                outras.append(f"{b['date']} {b['break_reason']} ({b['ex_marks']})")
        # ---- eventos de subscrição: direito, preço, portão, piso, Yahoo
        ev_out, rights, band_total, piso, cond_ev = [], 0.0, 0.0, False, []
        prioridade = any(e["tipo"] == "prioridade_intransferivel" for e in evs)
        y_tr = []
        for e in evs:
            de = dt.date.fromisoformat(e["data_ex"])
            prev = s.filter(pl.col("date") < de).tail(1).row(0, named=True)
            bex = s.filter(pl.col("date") == de)
            bex = bex.row(0, named=True) if bex.height else None
            yy = yb.filter((pl.col("provider_symbol") == sym) & (pl.col("date") == de))
            ylg, ytr = None, None
            if yy.height and bex is not None:
                # retorno bruto do detentor no dia ex pela COTAHIST/B3 (no grupamento, as ações caem pela razão documentada)
                if e["tipo"] == "grupamento":
                    g_b3 = bex["close"] * e["razao"] / prev["close"]
                else:
                    g_b3 = bex["close"] * bex["share_ratio"] / (prev["close"] - (bex["cash_per_share"] or 0.0))
                ylg = math.log((yy["adjusted_close"][0] / yy["ya_prev"][0]) / g_b3)
                ytr = "yahoo_sem_ajuste" if abs(ylg) <= 0.002 else "yahoo_fator_teorico"
            info = {"data_ex": e["data_ex"], "tipo": e["tipo"], "evento": e["evento"], "nota": e.get("nota", ""), "yahoo_log_fator_ex": ylg,
                    "yahoo_tratamento": ytr, "fechamento_vespera": prev["close"], "data_vespera": str(prev["date"]), "documentos": trechos[(cid, e["data_ex"])]}
            if e["tipo"] == "grupamento":
                info["razao"] = e["razao"]
                ev_out.append(info)
                continue
            if e["tipo"] == "prioridade_intransferivel":
                y_tr.append(ytr)
                info["direitos"] = []
                ev_out.append(info)
                continue
            y_tr.append(ytr)
            Ne = N_at.get(de, None)
            if Ne is None:
                raise SystemExit(f"{tk} {de}: dia ex sem barra na série")
            partes, val, tick_prop, banda_piso, obs = [], 0.0, 0.0, 0.0, True
            for d in e["direitos"]:
                barras = c.filter((pl.col("isin") == d["isin"]) & pl.col("share_spec").str.starts_with("DIR") & (pl.col("date") <= sai)).sort("date")
                tot = c.filter((pl.col("isin") == d["isin"]) & pl.col("share_spec").str.starts_with("DIR")).sort("date")
                if barras.is_empty():
                    obs = False
                    partes.append({**d, "negociou_ate_saida": False})
                    continue
                lb = barras.row(-1, named=True)
                tick_u = TICK / lb["quote_factor"]
                no_piso = abs(lb["close_per_unit"] - tick_u) < 1e-12
                val += d["por_acao"] * lb["close_per_unit"]
                tick_prop += d["por_acao"] * tick_u
                bp = Ne * tick_u * d["por_acao"] / p_ent * 100
                if no_piso:
                    banda_piso += bp
                partes.append({**d, "negociou_ate_saida": True, "ticker_cotahist": lb["ticker"], "especificacao": lb["share_spec"].strip(),
                               "fechamento": lb["close_per_unit"], "data_fechamento": str(lb["date"]), "fator_cotacao": lb["quote_factor"],
                               "tique": tick_u, "no_piso": no_piso, "banda_um_tique_pp": bp,
                               "pregoes_ate_saida": barras.height, "negocios_ate_saida": int(barras["trades_count"].sum()),
                               "primeiro_pregao": str(tot["date"].min()), "ultimo_pregao": str(tot["date"].max()),
                               "ainda_negocia_na_saida": tot["date"].max() > sai or lb["date"] == sai,
                               "fonte": f"{lb['source_file']}:{lb['source_line']} (sha256 {lb['source_sha256'][:16]})"})
            p95, n95 = ruido(s, de)
            tick_v = tick_prop / prev["close"]
            portao = p95 is not None and tick_v <= p95
            piso_ev = banda_piso > TOL_PISO
            piso = piso or piso_ev
            doc_ok = all(t["trecho"] for t in trechos[(cid, e["data_ex"])])
            if e.get("b3_percentual") is not None:
                if abs(sum(d["por_acao"] for d in e["direitos"]) * 100 - e["b3_percentual"]) > 1e-6:
                    raise SystemExit(f"{tk} {de}: proporção do aviso difere do suplemento da B3")
            if obs:
                rights += Ne * val
            band_total += Ne * tick_prop / p_ent * 100
            cond = {"direito_negociou_ate_saida": obs, "preco_fora_do_piso": not piso_ev, "proporcao_documentada": doc_ok, "regra_iii": portao}
            cond_ev.append(cond)
            info.update({"direitos": partes, "acoes_por_acao_inicial_no_ex": Ne, "direitos_por_acao_inicial": [Ne * d["por_acao"] for d in e["direitos"]],
                         "valor_direitos_por_acao_inicial": Ne * val if obs else None, "tique_x_proporcao_sobre_vespera": tick_v, "ruido_p95": p95,
                         "ruido_pregoes": n95, "banda_um_tique_pp": Ne * tick_prop / p_ent * 100, "banda_no_piso_pp": banda_piso,
                         "direito_no_piso": piso_ev, "condicoes": cond, "b3_percentual": e.get("b3_percentual")})
            ev_out.append(info)
        sem_outra = not outras
        # ---- reconstrução
        saida_sem_dir = N * p_sai + cash
        if prioridade:
            recon = sem_outra
            r_rec = saida_sem_dir / p_ent - 1
            exit_adj = saida_sem_dir
            falhas = [] if sem_outra else ["sem_outra_quebra"]
        else:
            cond_all = {k: all(cd[k] for cd in cond_ev) for k in ["direito_negociou_ate_saida", "preco_fora_do_piso", "proporcao_documentada", "regra_iii"]}
            cond_all["sem_outra_quebra"] = sem_outra
            falhas = [k for k, v in cond_all.items() if not v]
            recon = not falhas
            exit_adj = saida_sem_dir + rights
            r_rec = exit_adj / p_ent - 1 if recon else None
        r_sem = saida_sem_dir / p_ent - 1
        r_tique = (saida_sem_dir + sum(x["acoes_por_acao_inicial_no_ex"] * sum(p["por_acao"] * p.get("tique", TICK) for p in x["direitos"])
                                       for x in ev_out if x.get("direitos"))) / p_ent - 1 if not prioridade else None
        teorico = any(t == "yahoo_fator_teorico" for t in y_tr)
        if recon:
            decisao = "manter" if abs(r_rec - r_y) <= TOL else "documental"
            ramo = "reconstruida_" + decisao
        elif piso:
            decisao, ramo = "suspender", "direito_no_piso_banda_maior_1pp"
        elif teorico:
            decisao, ramo = "suspender", "yahoo_fator_teorico_sem_reconstrucao"
        else:
            decisao, ramo = "manter", "yahoo_sem_ajuste_sem_reconstrucao_alerta"
        rotulo = {"documental": "corrigido_documental", "suspender": "suspenso (return_status suspended_by_review; sai da base)"}.get(decisao)
        if decisao == "manter":
            rotulo = "concordante" if recon else jr["return_cross_check"]
        # marca de sensibilidade do E10: valor reconstruído (corrigido ou confirmado) com banda de um tique acima de 1 pp fora do piso
        banda_flag = bool(recon and not prioridade and band_total > TOL_PISO)
        dif = (r_rec - r_y) * 100 if r_rec is not None else None
        # ---- textos
        sub_ev = [x for x in ev_out if x.get("direitos")]
        direitos_txt = "; ".join(num(p["por_acao"], 12) for x in sub_ev for p in x["direitos"])
        tick_txt = "; ".join(p["ticker"] for x in sub_ev for p in x["direitos"])
        fech_txt = "; ".join(num(p.get("fechamento"), 6) for x in sub_ev for p in x["direitos"])
        dfech_txt = "; ".join(str(p.get("data_fechamento")) for x in sub_ev for p in x["direitos"])
        docs_usados = [t for x in ev_out for t in x["documentos"]]
        doc_txt = "; ".join(dict.fromkeys(f"{t['protocolo']} ({t['data_disponibilidade']}, {t['arquivo']})" for t in docs_usados))
        disp = max([t["data_disponibilidade"] for t in docs_usados] + [p.get("data_fechamento") for x in sub_ev for p in x["direitos"] if p.get("data_fechamento")])
        evento_txt = " + ".join(f"{x['data_ex']} {x['evento']}" for x in ev_out)
        partes_mot = []
        for x in ev_out:
            if x["tipo"] == "grupamento":
                igual = x["yahoo_log_fator_ex"] is not None and abs(x["yahoo_log_fator_ex"]) <= 0.002
                partes_mot.append(f"{x['data_ex']}: grupamento 20:1 (×{num(x['razao'])}); o Yahoo aplica {'a mesma razão' if igual else 'outra razão'} "
                                  f"(log da diferença {num(x['yahoo_log_fator_ex'], 3)})")
                continue
            if x["tipo"] == "prioridade_intransferivel":
                partes_mot.append(f"{x['data_ex']}: prioridade intransferível (sem direito negociável), bônus só para subscritores; o Yahoo embute fator "
                                  f"{num(math.exp(x['yahoo_log_fator_ex']) if x['yahoo_log_fator_ex'] is not None else None)} no dia ({x['yahoo_tratamento']})")
                continue
            for p in x["direitos"]:
                partes_mot.append(f"{x['data_ex']} {p['ticker']} ({p['isin']}, {p['objeto']}): {num(p['por_acao'], 12)} por ação"
                                  + (f" (×{num(x['acoes_por_acao_inicial_no_ex'])} ações por ação inicial)" if abs(x["acoes_por_acao_inicial_no_ex"] - 1) > 1e-12 else "")
                                  + (f"; último fechamento até a saída R$ {num(p['fechamento'])} em {p['data_fechamento']} ({p['pregoes_ate_saida']} "
                                     f"{'pregão' if p['pregoes_ate_saida'] == 1 else 'pregões'}, {p['negocios_ate_saida']} negócios)"
                                     f"{', no preço mínimo (um tique)' if p['no_piso'] else ''}" if p["negociou_ate_saida"] else "; não negociou até a saída"))
            cd = x["condicoes"]
            partes_mot.append(f"tique×proporção÷véspera {pct(x['tique_x_proporcao_sobre_vespera'], 3)} vs p95 {pct(x['ruido_p95'], 2)} ({x['ruido_pregoes']} pregões): "
                              f"regra iii {'ok' if cd['regra_iii'] else 'falha'}; banda de um tique {ppf(x['banda_um_tique_pp'])}"
                              + (f"; direito no piso: preço mínimo com banda de {ppf(x['banda_no_piso_pp'])}, acima de 1 pp (cotação censurada)" if x["direito_no_piso"]
                                 else (f"; preço mínimo com banda de {ppf(x['banda_no_piso_pp'])}, até 1 pp: o tique vale como preço observado" if x["banda_no_piso_pp"] > 0 else ""))
                              + f"; Yahoo {x['yahoo_tratamento']} (log {num(x['yahoo_log_fator_ex'], 4)})")
        if outras:
            partes_mot.append("outra quebra sem valor: " + ", ".join(outras))
        if decisao == "suspender" and ramo.startswith("direito_no_piso"):
            partes_mot.append(f"não reconstruível (piso); faixa do retorno entre {pct(r_sem)} (direito a zero) e {pct(r_tique)} (direito a um tique); Yahoo {pct(r_y)}")
        elif recon and not prioridade:
            partes_mot.append(f"reconstruído {pct(r_rec)} contra Yahoo {pct(r_y)} ({ppf(dif, True)})")
        elif prioridade:
            partes_mot.append(f"retorno passivo pelo preço bruto {pct(r_rec)} contra Yahoo {pct(r_y)} ({ppf(dif, True)})")
        motivo = " | ".join(partes_mot)
        calc = (f"entrada R$ {num(p_ent)} ({ent}, COTAHIST {pe['source_file']} linha {pe['source_line']}, volume R$ {num(pe['volume'], 10)}); "
                f"saída {num(N)} × R$ {num(p_sai)} ({sai}, linha {ps['source_line']}, volume R$ {num(ps['volume'], 10)})"
                + (f" + proventos B3 R$ {num(cash, 10)} ({'; '.join(prov_txt)})" if cash else "")
                + ((f" + direitos R$ {num(rights, 10)} por ação inicial" if recon else " (direito no piso: sem valor certificado; ver a faixa)") if rights and not prioridade else "")
                + (f"; razões {'; '.join(razoes_txt)}" if razoes_txt else ""))
        row ={"id": jr["id"], "company_id": cid, "formation_date": str(fd), "ticker": tk, "provider_symbol": sym, "entry": str(ent), "exit": str(sai),
               "evento": evento_txt, "direitos_por_acao": direitos_txt or None, "ticker_direito": tick_txt or None, "fechamento_direito": fech_txt or None,
               "data_fechamento_direito": dfech_txt or None, "banda_um_tick_pp": None if prioridade else round(band_total, 6),
               "direito_no_piso": None if prioridade else piso, "regra_iii_ok": None if prioridade else all(cd["regra_iii"] for cd in cond_ev),
               "retorno_yahoo": r_y, "retorno_reconstruido": r_rec, "diferenca_pp": dif, "decisao": decisao, "rotulo_sugerido": rotulo,
               "documento": doc_txt, "motivo": motivo, "subscricao_banda_maior_1pp": banda_flag, "ramo": ramo,
               "direito_no_preco_minimo": None if prioridade else any(p.get("no_piso", False) for x in sub_ev for p in x["direitos"]),
               "condicoes_falhas": "; ".join(falhas), "retorno_sem_direito": r_sem, "retorno_direito_um_tique": r_tique,
               "yahoo_tratamento": "; ".join(sorted({t for t in y_tr if t})), "rotulo_atual": jr["return_cross_check"],
               "data_disponibilidade_evidencia": disp, "retorno_conhecido_em": str(sai)}
        decisoes.append(row)
        ev_txt = (f"E17c {jr['id']}, {tk} {fd}, janela {ent} a {sai}: {evento_txt}. Regra do E10 (preço observado do direito; cinco condições; "
                  f"prioridade intransferível = retorno passivo). {motivo}. Cálculo: {calc}. Documentos: "
                  + "; ".join(dict.fromkeys(f"protocolo {t['protocolo']} ({t['data_disponibilidade']}, {t['arquivo']}, sha256 {t['sha256'][:16]}…)" for t in docs_usados))
                  + f". Retorno Yahoo {pct(r_y)}; "
                  + (f"proposto {pct(r_rec)} (documental)" if decisao == "documental" else "janela suspensa" if decisao == "suspender" else f"mantido {pct(r_y)}")
                  + f". Retorno conhecido na saída ({sai}); evidência disponível em {disp}.")
        if decisao == "documental":
            correcoes.append({"company_id": cid, "formation_date": fd, "entry": ent, "exit": sai, "entry_adjusted": p_ent, "exit_adjusted": exit_adj,
                              "entry_volume": float(pe["volume"]), "exit_volume": float(ps["volume"]), "entry_segment": 0, "exit_segment": 0,
                              "evidence": ev_txt, "return": exit_adj / p_ent - 1, "provider_symbol": sym, "correction_type": "documental"})
        elif decisao == "suspender":
            correcoes.append({"company_id": cid, "formation_date": fd, "entry": ent, "exit": sai, "entry_adjusted": None, "exit_adjusted": None,
                              "entry_volume": None, "exit_volume": None, "entry_segment": None, "exit_segment": None,
                              "evidence": ev_txt, "return": None, "provider_symbol": sym, "correction_type": "suspend"})
        itens.append({"id": jr["id"], "company_id": cid, "ticker": tk, "data_formacao": str(fd), "provider_symbol": sym, "janela": [str(ent), str(sai)],
                      "decisao": decisao, "ramo": ramo, "achado": motivo, "valor_original": r_y,
                      "valor_proposto": r_rec if decisao == "documental" else (r_y if decisao == "manter" else None),
                      "rotulo_atual": jr["return_cross_check"], "rotulo_sugerido": rotulo, "subscricao_banda_maior_1pp": banda_flag,
                      "data_disponibilidade_evidencia": disp, "retorno_conhecido_em": str(sai),
                      "evidencias": {"pontas": {"entrada": {"data": str(ent), "fechamento_bruto": p_ent, "volume_financeiro": pe["volume"], "negocios": pe["trades_count"],
                                                            "fonte": f"{pe['source_file']}:{pe['source_line']} (sha256 {pe['source_sha256'][:16]})"},
                                                "saida": {"data": str(sai), "fechamento_bruto": p_sai, "volume_financeiro": ps["volume"], "negocios": ps["trades_count"],
                                                          "fonte": f"{ps['source_file']}:{ps['source_line']} (sha256 {ps['source_sha256'][:16]})"}},
                                     "acoes_por_acao_inicial": N, "razoes": razoes_txt, "proventos_por_acao_inicial": cash, "proventos": prov_txt,
                                     "valor_direitos_por_acao_inicial": rights if not prioridade else 0.0, "quebras_serie_b3": quebras,
                                     "eventos": ev_out, "retorno_sem_direito": r_sem, "retorno_direito_um_tique": r_tique, "calculo": calc,
                                     "correction_type": {"documental": "documental", "suspender": "suspend"}.get(decisao)}})

    D = pl.DataFrame(decisoes, infer_schema_length=None)
    cols = ["company_id", "formation_date", "ticker", "evento", "direitos_por_acao", "ticker_direito", "fechamento_direito", "data_fechamento_direito",
            "banda_um_tick_pp", "direito_no_piso", "regra_iii_ok", "retorno_yahoo", "retorno_reconstruido", "diferenca_pp", "decisao", "rotulo_sugerido",
            "documento", "motivo"]
    D.select(cols + [c for c in D.columns if c not in cols]).write_csv(PASTA / "decisoes.csv")
    C = pl.DataFrame(correcoes, schema={"company_id": pl.String, "formation_date": pl.Date, "entry": pl.Date, "exit": pl.Date, "entry_adjusted": pl.Float64,
                                        "exit_adjusted": pl.Float64, "entry_volume": pl.Float64, "exit_volume": pl.Float64, "entry_segment": pl.Int64,
                                        "exit_segment": pl.Int64, "evidence": pl.String, "return": pl.Float64, "provider_symbol": pl.String,
                                        "correction_type": pl.String})
    C.write_csv(PASTA / "correcoes.csv")

    # ---- conferência na formação v11 sem correções (só leitura)
    conf = conferir(C, r0, D)
    resultado(D, itens, conf, reg, sup_arquivos, hashes, C)
    print(D.select("id", "ticker", "formation_date", "decisao", "retorno_yahoo", "retorno_reconstruido", "diferenca_pp", "banda_um_tick_pp", "direito_no_piso",
                   "regra_iii_ok", "subscricao_banda_maior_1pp", "ramo"))
    print(json.dumps(conf, ensure_ascii=False, indent=1))


def conferir(C, r0, D):
    out = {}
    lido = load_return_corrections(PASTA / "correcoes.csv")
    for nome, corr in [("csv", lido)]:
        a = apply_return_corrections(r0, corr, strict=True)
        k = corr.select(KEY).with_columns(pl.col("formation_date").cast(pl.Date))
        hit = a.join(k, on=KEY, how="semi")
        doc = corr.filter(pl.col("correction_type") == "documental").select(KEY + [pl.col("return").alias("_p")])
        hd = hit.join(doc, on=KEY, how="inner")
        sus = hit.join(corr.filter(pl.col("correction_type") == "suspend").select(KEY), on=KEY, how="semi")
        resto_a = a.join(k, on=KEY, how="anti").select("company_id", "formation_date", "return_yahoo_adj", "return_status")
        resto_0 = r0.join(k, on=KEY, how="anti").select("company_id", "formation_date", "return_yahoo_adj", "return_status")
        orig = hit.join(r0.select(KEY + [pl.col("return_yahoo_adj").alias("_y0")]), on=KEY)
        out[nome] = {"linhas": corr.height, "aplicadas": int(hit["return_correction_type"].is_not_null().sum()),
                     "por_tipo": {r["return_correction_type"]: r["len"] for r in hit.group_by("return_correction_type").len().iter_rows(named=True)},
                     "documental_retorno_igual_ao_proposto": bool(((hd["return_yahoo_adj"] - hd["_p"]).abs() <= 1e-12).all()) if hd.height else None,
                     "documental_status_observed": bool((hd["return_status"] == "observed").all()) if hd.height else None,
                     "documental_negociadas_nas_pontas": bool((hd["entry_traded"] & hd["exit_traded"]).all()) if hd.height else None,
                     "suspensas_sem_retorno": bool((sus["return_yahoo_adj"].is_null() & (sus["return_status"] == "suspended_by_review")).all()) if sus.height else None,
                     "original_igual_ao_yahoo": bool(((orig["return_original"] - orig["_y0"]).abs() <= 1e-12).all()),
                     "demais_inalteradas": resto_a.sort(KEY).equals(resto_0.sort(KEY))}
    # junto com as correções da v11 (sem chave repetida, aplicação estrita)
    v11 = pl.read_parquet(COR_V11).with_columns(pl.col("formation_date").cast(pl.Date))
    rep = v11.join(lido.select(KEY), on=KEY, how="semi").height
    junto = pl.concat([v11, lido.select(v11.columns).cast(v11.schema)], how="vertical")
    a2 = apply_return_corrections(r0, junto, strict=True)
    out["junto_com_correcoes_v11"] = {"linhas_v11": v11.height, "linhas_e17c": lido.height, "chaves_repetidas": rep,
                                      "aplicadas": int(a2["return_correction_type"].is_not_null().sum()), "estrito_sem_erro": True}
    out["formacao"] = str(RET0.relative_to(ROOT)).replace("\\", "/")
    return out


def resultado(D, itens, conf, reg, sup_arquivos, hashes, C):
    resumo = {"janelas": D.height, "por_decisao": {r["decisao"]: r["len"] for r in D.group_by("decisao").len().sort("decisao").iter_rows(named=True)},
              "por_ramo": {r["ramo"]: r["len"] for r in D.group_by("ramo").len().sort("ramo").iter_rows(named=True)},
              "correcoes": C.height, "correcoes_por_tipo": {r["correction_type"]: r["len"] for r in C.group_by("correction_type").len().iter_rows(named=True)},
              "subscricao_banda_maior_1pp": D.filter(pl.col("subscricao_banda_maior_1pp"))["id"].to_list(),
              "documentos": len(reg)}
    out = {"tema": "E17c", "titulo": "Subscrições, direitos de prioridade e cisões sem decisão na base v11 e as janelas da auditoria independente",
           "data": "2026-10-04", "pasta": REL,
           "insumo": ("data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv (grupo subscricao, 10 janelas) e IFCM3 2025-09-30 "
                      "(grupo acoes, com subscrição); evidência inicial da auditoria em data/audits/auditoria_independente_v11_20261004"),
           "criterios": {"regra": "E10 (LEIA_ME, decidir.py, verificacao.json) e contraponto 4 do PLANO_V11: só preço observado do direito",
                         "retorno": "(saída bruta × ações acumuladas + proventos da B3 em caixa + direitos por ação antiga × fechamento observado do direito no último pregão até a saída) ÷ entrada bruta − 1",
                         "condicoes": ["direito negociou até a saída", "preço fora do piso (um tique com banda acima de 1 pp é cotação censurada)",
                                       "proporção documentada no RAD/CVM", "regra iii do E04 (um tique × proporção ÷ véspera <= p95 do |retorno anormal| diário)",
                                       "nenhuma outra quebra sem valor na janela"],
                         "bonus": "bônus de subscrição entregues só a quem subscreve ficam fora",
                         "prioridade": "prioridade intransferível: retorno passivo pelo preço bruto (precedente E16-13)",
                         "decisao": "documental (reconstruído, diferença > 1 pp), manter (<= 1 pp, rótulo concordante), suspender (piso com banda > 1 pp, ou não reconstruível com fator teórico do Yahoo); manter com alerta se não reconstruível sem piso e o Yahoo não ajusta",
                         "piso": "ressalva (a) da verificação do E10, adotada na v11 (LEIA_ME da revisão v11: '82 suspensas, inclusive a regra do piso')"},
           "resumo": resumo, "itens": itens, "conferencia_formacao": conf,
           "alertas_sugeridos": {r["id"]: r["rotulo_sugerido"] for r in D.iter_rows(named=True)},
           "pendencias": [
               "Banda de um tique acima de 1 pp fora do piso: " + (", ".join(resumo["subscricao_banda_maior_1pp"]) or "nenhuma")
               + " (IFCM3 2024-12-31: R$ 0,01 no IFCM1 move o retorno em 14,25 pp). Vale como as 4 do E10: corrigir e marcar para o cenário sem_subscricoes_incertas.",
               "IFCM3 2025-06-30: a banda no piso é 1,12 pp, pouco acima do limiar convencional de 1 pp; com a proporção inicial (1,451857486, antes da "
               "rerratificação de 14/09/2025, posterior ao dia ex) seria 1,45 pp. A decisão (suspender) não muda.",
               "Direitos a debêntures (VIVR11 em 2013; IFCM11 e IFCM12 em 2025): a unidade é uma debênture por direito (fator de cotação 1 na COTAHIST), como "
               "no precedente SEQL3 2024-03-31 da verificação do E10. O aviso da IFCM não diz o código de cada série; a ligação pela ordem do ISIN não muda "
               "a banda, porque os dois direitos fecham no preço mínimo.",
               "JALL3 2023-06-30: a diferença de +0,73 pp inclui a convenção do E10 (provento em caixa, sem reinvestimento) contra o Yahoo (reinvestido).",
               "As janelas 'manter' não têm linha de correção: o retorno do Yahoo fica, e só o rótulo muda (sem_comparacao_b3_quebra -> concordante).",
               "Falta a verificação independente do E17c (a v11 exigia verificação de cada tema).",
               "Nada foi aplicado na formação nem alterado fora desta pasta."],
           "insumos": {"cotahist_v11": hashes, "suplementos_b3": sup_arquivos,
                       "series_b3": [str(f.relative_to(ROOT)).replace("\\", "/") for f in SERIES],
                       "yahoo": str(YAHOO.relative_to(ROOT)).replace("\\", "/"), "formacao": str(RET.relative_to(ROOT)).replace("\\", "/"),
                       "formacao_sem_correcoes": str(RET0.relative_to(ROOT)).replace("\\", "/"), "base": str(BASE.relative_to(ROOT)).replace("\\", "/")},
           "arquivos": ["baixar_documentos.py", "decidir.py", "decisoes.csv", "correcoes.csv", "fontes.json", "fontes/", "textos/", "ipe_candidatos.csv",
                        "ipe_indices.json", "resultado.json", "LEIA_ME.md"]}
    (PASTA / "resultado.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
