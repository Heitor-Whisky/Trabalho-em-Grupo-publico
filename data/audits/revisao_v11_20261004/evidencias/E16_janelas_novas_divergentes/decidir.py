"""E16, passo 4: decisão das 17 janelas novas divergentes, correções no esquema do E03b, conferência na formação e resultado.

Executar da raiz (P314), depois de diagnosticar.py e baixar_documentos.py:
    python data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/decidir.py

Critérios (os já usados; nada novo é presumido):
  - regra mecânica da v9 (diagnosticar.py: decomposição diária, dias identificados, apoio independente, movimento bruto),
    gravada como decisao_mecanica_v9;
  - provento na janela (E03/E03b/E04): o valor do aviso/ata do RAD-CVM decide, por ação, na data ex; uma fonte confere quando
    |D_aviso - D_fonte| / fechamento pré-ex <= 1e-4. Registros repetidos da B3 (mesmo código, valor e data com) são parcelas,
    e não duplicatas, quando o aviso os atribui à mesma data com (regra 2 do E04). b3_series se a série B3 confere com todos
    os eventos da janela; manter (Yahoo confirmado) se só o Yahoo confere; documental se nenhuma confere;
  - barra sem evento: a COTAHIST é o fechamento oficial. Erro do Yahoo quando a regra da v9 decide corrigir_para_b3 ou quando
    a conferência das pontas (diagnosticar.py, endpoint_check) acha a ponta do Yahoo incompatível com o fechamento oficial,
    com negócio na COTAHIST na ponta. A regra da v9 só olha os pregões de (entrada, saída]; a ponta de entrada fica fora dela.
    Precedente: E03b (PETR3 2013, EVEN3 2016), em que a diferença vinha do fechamento do Yahoo nas pontas. Sem erro
    identificado, mantém-se o Yahoo com alerta;
  - subscrição (E10): reconstrói-se pelo preço observado do direito quando (1) o direito negociou até a saída, (2) a proporção
    está em documento do RAD/CVM, (3) um tique x proporção / fechamento da véspera <= p95 do |retorno anormal| diário (regra iii
    do E04), (4) o preço não está no piso e (5) não há outra quebra sem valor. Fonte Yahoo: reconstruível -> documental se a
    diferença passa de 1 pp (senão manter); não reconstruível -> suspender se o Yahoo embute fator teórico;
  - fechamento do plano: sem fonte primária ou com evidência ambígua, suspender se o erro do Yahoo é evidente, ou manter com
    alerta se não há erro identificado.
Valores: b3_series com a série B3 oficial (fill_calendar, como a formação) nas pontas; documental pela COTAHIST à vista v11
(fechamento bruto por ação na entrada; na saída, fechamento x ações acumuladas + proventos do aviso por ação detida na data com,
sem reinvestimento, + direitos x preço observado do direito no último pregão até a saída); volume = quantidade da COTAHIST.

Saídas (nesta pasta): decisoes.csv, correcoes.csv e correcoes.parquet (colunas exatas do E03b), resultado.json,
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
TMP = PASTA / "tmp"
REL = str(PASTA.relative_to(ROOT)).replace("\\", "/")
FORMATION = ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes"
CORRECOES_V11 = ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
SERIE_V11 = ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
KEY = ["company_id", "formation_date"]
COLUNAS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
           "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]
TOL = 1e-4
TOL_MANTER = 0.01

# Uma entrada por janela, na ordem (data de formação, ticker). Proventos: (data ex, valor por ação detida na data com,
# descrição, protocolos IPE; o primeiro é o documento primário). Ações: (data ex, novas ações por ação, classe, descrição,
# protocolos). Os valores foram lidos nos textos de textos/ (pdftotext/antiword) e conferidos com o registro da B3.
ITENS = [
    dict(id="E16-01", chave=("BR_CVM_020060", "2011-12-31"), causa="barra_ponta",
         achado="Fechamento do Yahoo parado na entrada: o Yahoo repete por semanas um fechamento antigo (equivalente a R$ 7,97, volume 0) "
                "até 08/02/2012 e só volta ao nível da COTAHIST em 09/02/2012; na entrada (02/01/2012) a COTAHIST registra R$ 4,56 com "
                "439.700 ações. Sem provento nem evento na janela."),
    dict(id="E16-02", chave=("BR_CVM_005770", "2012-09-30"), causa="provento",
         achado="Ata do CA de 27/12/2012: um único JCP de R$ 0,190493 por PN (R$ 0,173175 por ON), posição de 27/12/2012, ex em "
                "28/12/2012. A B3 confere; o Yahoo aplica o dobro (cerca de R$ 0,381).",
         proventos=[("2012-12-28", 0.190493, "JCP de R$ 0,190493 por ação PN (R$ 0,173175 por ON), posição de 27/12/2012, ex em 28/12/2012", ["362070"])]),
    dict(id="E16-03", chave=("BR_CVM_019615", "2012-09-30"), causa="provento",
         achado="Aviso de 25/10/2012 e ata do CA: 3ª distribuição antecipada de dividendos, R$ 0,288 por ação, ex em 07/11/2012. A B3 "
                "confere. O Yahoo omite o provento: rebaixa o fechamento da véspera (R$ 4,97 ajustado = (15,20 - 0,288)/3) e não aplica fator.",
         proventos=[("2012-11-07", 0.288, "dividendo de R$ 0,288 por ação, inscritos em 06/11/2012, ex em 07/11/2012, pago a partir de 21/11/2012",
                     ["354867", "357714"])]),
    dict(id="E16-04", chave=("BR_CVM_019879", "2012-09-30"), causa="provento",
         achado="Aviso de 14/12/2012: dividendos de R$ 0,8330 + JCP de R$ 0,0750 por ação (R$ 0,908), data base 14/12/2012, ex em "
                "17/12/2012. A B3 confere; o Yahoo aplica cerca de 0,73 do valor.",
         proventos=[("2012-12-17", 0.908, "dividendos de R$ 0,8330 + JCP de R$ 0,0750 por ação, data base 14/12/2012, ex em 17/12/2012",
                     ["361228", "361207"])]),
    dict(id="E16-05", chave=("BR_CVM_016101", "2013-03-31"), causa="barra_ponta",
         achado="Fechamento do Yahoo fora do nível da COTAHIST na saída (01/07/2013): equivale a R$ 2,865 contra R$ 2,91 oficiais "
                "(7.103.600 ações). Sem provento nem evento na janela."),
    dict(id="E16-06", chave=("BR_CVM_014664", "2013-09-30"), causa="provento",
         achado="Ata do CA de 23/10/2013: JCP de R$ 0,1183 bruto por PN, posição de 23/10/2013, ex em 24/10/2013. A B3 confere. O Yahoo "
                "omite o provento: rebaixa o fechamento da véspera e não aplica fator.",
         proventos=[("2013-10-24", 0.1183, "JCP de R$ 0,1183 bruto por ação PN (R$ 0,1075 por ON), posição de 23/10/2013, ex em 24/10/2013",
                     ["397729"])]),
    dict(id="E16-07", chave=("BR_CVM_006700", "2014-09-30"), causa="barra_ponta",
         achado="Fechamento do Yahoo parado na saída (02/01/2015): repete R$ 0,42 (volume 0), o fechamento de 18/12/2014, enquanto a "
                "COTAHIST registra negócio a R$ 0,41 (5.000 ações). Sem provento nem evento na janela."),
    dict(id="E16-08", chave=("BR_CVM_020060", "2014-09-30"), causa="barra_ponta",
         achado="Fechamento do Yahoo parado na entrada: o Yahoo repete um fechamento anterior à subscrição de julho de 2014 (equivalente a "
                "R$ 0,58, volume 0) até 04/11/2014; na entrada (01/10/2014) a COTAHIST registra R$ 0,14 com 21.773.400 ações. Sem provento "
                "nem evento na janela (a subscrição, ex em 23/07/2014, é anterior à entrada)."),
    dict(id="E16-09", chave=("BR_CVM_006700", "2014-12-31"), causa="barra_ponta",
         achado="Mesma barra parada do Yahoo em 02/01/2015 (R$ 0,42, volume 0, contra R$ 0,41 e 5.000 ações na COTAHIST), agora na "
                "entrada. A regra da v9 não a vê (a entrada fica fora de (entrada, saída] e o termo que a reverte, em 05/01/2015, fica fora "
                "dos 10 maiores por causa das barras de volume 0 que vão e voltam); a conferência das pontas a acha. Mesma decisão da janela "
                "anterior, que corrige a mesma barra."),
    dict(id="E16-10", chave=("BR_CVM_020478", "2015-12-31"), causa="barra_ponta",
         achado="A única diferença é a saída (31/03/2016): o Yahoo equivale a R$ 4,50 contra R$ 4,52 oficiais, -0,44% em log, abaixo do "
                "piso de 0,5% da regra da v9 para barra. Não é barra parada (o fechamento anterior é R$ 4,55) e o volume do Yahoo é nulo em "
                "toda a janela (efeito do ajuste dos grupamentos posteriores), sem informação. A diferença passa de 1 pp só porque o retorno "
                "é de +173%. Sem erro identificado pelos critérios da v9."),
    dict(id="E16-11", chave=("BR_CVM_019623", "2016-03-31"), causa="barra_ponta",
         achado="Fechamento do Yahoo parado na saída (30/06/2016): R$ 11,49 (volume 0), o fechamento anterior da COTAHIST, contra negócio "
                "a R$ 11,30 (500 ações). A regra da v9 atribui a diferença a um pregão que se reverte e fica inconclusiva (ruído entre fontes "
                "de 2,4% por causa das barras de volume 0 do papel pouco líquido); a conferência das pontas acha a saída. O dividendo de "
                "R$ 0,02 da janela confere com o aviso nas duas fontes.",
         proventos=[("2016-04-26", 0.02, "dividendo de R$ 0,02 por ação aprovado na AGO/E de 25/04/2016, ex em 26/04/2016, pago em 23/06/2016",
                     ["513022"])]),
    dict(id="E16-12", chave=("BR_CVM_025747", "2022-06-30"), causa="subscricao",
         achado="Aumento de capital privado (fato relevante e aviso de 11/08/2022): direito de preferência de 28,3749772539% sobre a "
                "posição, a R$ 5,01 por ação, ex-direito em 17/08/2022. O direito IFCM1 negociou de 17/08 a 12/09/2022. A COTAHIST mudou o "
                "número de distribuição (100 -> 101) sem marca ex, e a série B3 seguiu sem quebra nem ajuste: ignora o direito (16,09%). O "
                "Yahoo embute um fator teórico de 6,47% no dia ex (23,84%). Pela regra do E10, a janela é reconstruível pelo preço observado "
                "do direito.",
         direitos=dict(data_ex="2022-08-17", proporcao=0.283749772539, ticker="IFCM1", preco_subscricao=5.01,
                       descricao="direito de preferência de 28,3749772539% sobre a posição, a R$ 5,01 por ação, ex-direito a partir de 17/08/2022",
                       protocolos=["1007264", "1007260", "1007255"]),
         documentos_extra=["1009366", "1018389", "1019565"]),
    dict(id="E16-13", chave=("BR_CVM_025747", "2023-09-30"), causa="fator_yahoo_sem_evento",
         achado="O Yahoo aplica um fator de 1,66% em 06/12/2023 sem evento na B3 nem mudança do número de distribuição na COTAHIST. Os "
                "documentos mostram uma oferta pública primária com exclusão do direito de preferência e prioridade aos acionistas "
                "(primeira data de corte 05/12/2023; item 7 do fato relevante de 07/12/2023: 'Não será admitida a negociação ou cessão, "
                "total ou parcial, dos Direitos de Prioridade') e bônus de subscrição só para quem subscreveu (1 bônus "
                "para cada 3 ações; o IFCM11 negocia a partir de 18/12/2023), a R$ 1,60 por ação. Nenhum ativo foi distribuído ao "
                "acionista que não subscreveu: o fator do Yahoo não tem contrapartida, e a série B3 (fechamento oficial, sem evento) é o "
                "retorno do acionista.",
         sem_ativo_distribuido=True, documentos_extra=["1170249", "1170251", "1174038", "1140530"]),
    dict(id="E16-14", chave=("BR_CVM_026123", "2025-06-30"), causa="barra_ponta",
         achado="Fechamento do Yahoo fora do nível da COTAHIST na saída (30/09/2025): R$ 3,1952 (fora da grade de tique) contra R$ 3,32 "
                "oficiais (6.056.300 ações). Sem provento nem evento na janela."),
    dict(id="E16-15", chave=("BR_CVM_026050", "2025-09-30"), causa="provento",
         achado="Avisos de 08/12 e 29/12/2025 e ata reapresentada da AGE de 29/12/2025: em 30/12/2025, ex-dividendos de R$ 0,566404454 "
                "por ação (R$ 200 milhões, pagos em seis parcelas de 2026 a 2028: 2 x 0,077880612, 2 x 0,092040724 e 2 x 0,113280891; as "
                "ações bonificadas não recebem) e ex-bonificação de 10,229824%. A B3 registra cada parcela duas vezes no mesmo código e a "
                "série somou uma vez cada valor (R$ 0,283202): são parcelas, não duplicatas (regra 2 do E04), e a série fica com metade. O "
                "Yahoo aplica a bonificação e um provento equivalente a R$ 0,6243 por ação antiga (o total dividido pelo fechamento já "
                "ajustado pela bonificação, isto é, pago também às ações bonificadas). Nenhuma das fontes confere; o dividendo de "
                "12/12/2025 (R$ 0,042480334) confere nas duas.",
         proventos=[("2025-12-12", 0.042480334, "dividendos intermediários de R$ 0,042480334 por ação, posição de 11/12/2025, ex em 12/12/2025, "
                     "pagos em 19/12/2025", ["1453796", "1453789"]),
                    ("2025-12-30", 0.566404454, "dividendos intermediários de R$ 0,566404454 por ação (R$ 200 milhões), posição de 29/12/2025, ex "
                     "em 30/12/2025, pagos em seis parcelas de 2026 a 2028; as ações bonificadas não recebem", ["1462001", "1453796", "1462202"])],
         acoes=[("2025-12-30", 0.10229824, "mesmo", "bonificação de 10,229824% (1 nova ação para cada 9,78), posição de 29/12/2025, ex em "
                 "30/12/2025, ações creditadas em 02/01/2026 (aviso e ata reapresentados; a primeira versão dizia 10,488971%)",
                 ["1462077", "1462202", "1462003", "1461994"])]),
    dict(id="E16-16", chave=("BR_CVM_025895", "2025-09-30"), causa="barra_ponta",
         achado="Fechamento do Yahoo parado na entrada (01/10/2025, primeiro pregão do código WDCN3, antes LVTC3): o Yahoo repete R$ 3,62 "
                "(volume 0), o fechamento do LVTC3 em 30/09/2025, enquanto a COTAHIST registra R$ 3,69 no WDCN3 (8.300 ações). Sem provento "
                "nem evento na janela."),
    dict(id="E16-17", chave=("BR_CVM_025780", "2025-12-31"), causa="provento",
         achado="Fato relevante de 18/12/2025 (reapresentado em 19/12) e ata do CA: dividendos de R$ 300 milhões, R$ 1,023968 por ação, ex "
                "em 09/01/2026, pagos em três parcelas anuais de R$ 0,341323, 0,341323 e 0,341322. A B3 registra as três parcelas, mas a "
                "série somou só duas (as duas iguais contam como uma): R$ 0,682645. O Yahoo aplica as três: confere com o documento.",
         proventos=[("2026-01-09", 1.023968, "dividendos de R$ 1,023968 por ação (R$ 300 milhões), posição de 08/01/2026, ex em 09/01/2026, "
                     "pagos em dez/2026, dez/2027 e dez/2028 (0,341323 + 0,341323 + 0,341322)", ["1459677", "1459160", "1462725"])]),
]


# Trechos que cada documento precisa conter (texto extraído em textos/, espaços normalizados): valores por ação, proporções e
# datas ex usados acima. A conferência falha se algum trecho não estiver no texto do protocolo indicado.
TRECHOS = {
    "E16-02": [("R$ 0,190493 por ação preferencial", "362070"), ("ex juros sobre o capital próprio em 28/12/12", "362070")],
    "E16-03": [("R$ 0,288 por ação", "354867"), ("ex-dividendos a partir de 07 de novembro de 2012", "354867"), ("R$0,288 por ação", "357714")],
    "E16-04": [("R$ 0,8330 por ação", "361228"), ("R$ 0,0750 por ação", "361228"), ("a partir de 17 de dezembro de 2012", "361228"), ("R$0,908", "361207")],
    "E16-06": [("R$ 0,1183 (valor bruto)", "397729"), ("a partir de 24/10/2013", "397729")],
    "E16-11": [("R$ 0,02 (dois centavos) por ação", "513022"), ("a partir do dia 26/04/2016 as ações serão negociadas ex-dividendos", "513022")],
    "E16-12": [("28,3749772539%", "1007264"), ("R$5,01", "1007264"), ("ex-direito de preferência a partir do dia 17 de agosto de 2022", "1007260")],
    "E16-13": [("Não será admitida a negociação ou cessão, total ou parcial, dos Direitos de Prioridade", "1170249"),
               ("ao final do dia 5 de dezembro de 2023", "1170249"), ("vantagem adicional aos subscritores", "1170249"), ("R$1,60", "1174038")],
    "E16-15": [("R$ 0,042480334 por ação", "1453796"), ("a partir de 12 de dezembro de 2025", "1453796"), ("R$ 0,566404454 por ação", "1462001"),
               ("a partir de 30 de dezembro de 2025", "1462001"), ("não farão jus aos Dividendos", "1462001"), ("10,229824%", "1462077"),
               ("10,229824%", "1462202"), ("10,488971%", "1462003")],
    "E16-17": [("R$ 1,023968 por ação", "1459677"), ("R$ 0,341322 por ação", "1459677"), ("a partir de 09 de janeiro de 2026", "1459677"),
               ("R$ 1,023968 por ação", "1462725")],
}


def conferir_trechos(item_id, fontes):
    out = []
    for trecho, prot in TRECHOS.get(item_id, []):
        txt = (PASTA / "textos" / (Path(fontes[prot]["arquivo"]).stem + ".txt")).read_text(encoding="utf-8")
        achou = " ".join(trecho.split()) in " ".join(txt.split())
        if not achou:
            raise ValueError(f"{item_id}: trecho '{trecho}' não está no texto do protocolo {prot}")
        out.append(dict(protocolo=prot, trecho=trecho, encontrado=achou))
    return out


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


def conferir_proventos(it, w, dias):
    """Confere cada provento do aviso com a série B3 e com o fator do Yahoo, no pregão ex (o primeiro pregão negociado na B3 a
    partir da data ex do aviso). Retorna a lista de conferências e se a série e o Yahoo conferem com todos."""
    d = dias.filter((pl.col("company_id") == w["company_id"]) & (pl.col("formation_date") == w["formation_date"])).sort("date")
    serie_ex = {r["date"]: r for r in d.filter(pl.col("observed_bar") & (pl.col("cash_per_share") > 0)).iter_rows(named=True)}
    conf, usados = [], set()
    for dx, valor, desc, prots in it.get("proventos", []):
        dxd = date.fromisoformat(dx)
        barra = d.filter(pl.col("observed_bar") & (pl.col("date") >= dxd)).head(1).row(0, named=True)
        prev = barra["prev_close"]
        # Yahoo: soma dos fatores de provento implícitos de (pregão negociado anterior, pregão ex]
        cy = float(d.filter((pl.col("date") > barra["prev_date"]) & (pl.col("date") <= barra["date"]))["c_y"].sum())
        d_y = (1 - math.exp(-cy)) * prev
        d_b3 = barra["cash_per_share"] if barra["date"] in serie_ex else 0.0
        usados.add(barra["date"])
        conf.append(dict(data_ex=dx, pregao_b3=str(barra["date"]), valor_aviso=valor, valor_b3=d_b3, valor_yahoo=d_y, fechamento_pre_ex=prev,
                         dif_b3=abs(valor - d_b3) / prev, dif_yahoo=abs(valor - d_y) / prev, b3_confere=abs(valor - d_b3) / prev <= TOL,
                         yahoo_confere=abs(valor - d_y) / prev <= TOL, descricao=desc, protocolos=prots))
    sobra = [str(x) for x in serie_ex if x not in usados]  # provento da série B3 sem aviso
    acoes_ok = True
    for dx, razao, classe, desc, prots in it.get("acoes", []):
        barra = d.filter(pl.col("observed_bar") & (pl.col("date") >= date.fromisoformat(dx))).head(1).row(0, named=True)
        acoes_ok &= classe == "mesmo" and abs(barra["share_ratio"] - (1 + razao)) <= 1e-6
    b3_ok = all(c["b3_confere"] for c in conf) and not sobra and acoes_ok
    y_ok = all(c["yahoo_confere"] for c in conf) and not sobra
    return conf, sobra, b3_ok, y_ok, acoes_ok


def ruido_e10(b3sym, ex):
    """p95 do |retorno anormal| (log do papel na série B3 - log do ^BVSP) nos 250 pregões antes do dia ex, sem eventos nem quebras
    (função ruido do reconstruir.py do E10; mínimo de 60 pregões)."""
    s = pl.read_parquet(SERIE_V11, columns=["provider_symbol", "date", "log_gross", "events", "break_reason"]).filter(pl.col("provider_symbol") == b3sym)
    y = (pl.read_parquet(YAHOO, columns=["provider_symbol", "date", "adjusted_close"]).filter(pl.col("provider_symbol") == "^BVSP").sort("date")
         .with_columns((pl.col("adjusted_close") / pl.col("adjusted_close").shift(1)).log().alias("lr_mkt")).select("date", "lr_mkt"))
    s = s.join(y, on="date", how="left").with_columns((pl.col("log_gross") - pl.col("lr_mkt")).alias("lr_anormal")).sort("date")
    x = s.filter((pl.col("date") < ex) & pl.col("break_reason").is_null() & (pl.col("events").is_null() | (pl.col("events") == ""))
                 & pl.col("lr_anormal").is_not_null()).tail(250)
    return (float(x["lr_anormal"].abs().quantile(0.95)) if x.height >= 60 else None), x.height


def subscricao_e10(it, w, dias, fontes):
    """Regra do E10 para a janela com subscrição (fonte Yahoo)."""
    di = it["direitos"]
    ex = date.fromisoformat(di["data_ex"])
    barras = pl.concat([pl.read_parquet(VISTA / f"COTAHIST_VISTA_{a}.parquet") for a in sorted({w["entry"].year, w["exit"].year})])
    dirs = barras.filter((pl.col("ticker") == di["ticker"]) & (pl.col("market_type_code") == "010")).with_columns(pl.col("date").str.to_date()).sort("date")
    ate = dirs.filter(pl.col("date") <= w["exit"])
    ultimo = ate.row(-1, named=True)
    tick = 0.01 / ultimo["quote_factor"]
    d = dias.filter((pl.col("company_id") == w["company_id"]) & (pl.col("formation_date") == w["formation_date"])).sort("date")
    barra_ex = d.filter(pl.col("date") == ex).row(0, named=True)
    vespera = barra_ex["prev_close"]
    p95, n = ruido_e10(w["b3_symbol"], ex)
    e0, e1 = cotahist(w["ticker"], w["entry"]), cotahist(w["ticker"], w["exit"])
    banda_pp = tick * di["proporcao"] / e0["close_per_unit"] * 100
    piso = abs(ultimo["close_per_unit"] - tick) < 1e-12 and banda_pp > 1.0
    outras_quebras = d.filter(pl.col("break_reason").is_not_null()).height
    # proporção documentada: o percentual (10 casas) está no texto do documento primário do direito
    texto = (PASTA / "textos" / (Path(fontes[di["protocolos"][0]]["arquivo"]).stem + ".txt")).read_text(encoding="utf-8")
    documentada = f"{100 * di['proporcao']:.10f}".replace(".", ",") + "%" in " ".join(texto.split())
    cond = {"direito_negociou_ate_saida": ate.height > 0, "proporcao_documentada": documentada,
            "portao_tick": tick * di["proporcao"] / vespera <= p95 if p95 is not None else False, "preco_fora_do_piso": not piso,
            "sem_outra_quebra": outras_quebras == 0}
    valor_direitos = di["proporcao"] * ultimo["close_per_unit"]
    saida = e1["close_per_unit"] + valor_direitos  # sem proventos nem eventos em ações na janela (série B3 e documentos)
    yahoo_teorico = abs(float(d.filter(pl.col("date") == ex)["g_split"][0])) > 0.002
    return dict(condicoes=cond, reconstruivel=all(cond.values()), direito=di["ticker"], direito_isin=ultimo["isin"], direito_data_preco=str(ultimo["date"]),
                direito_preco=ultimo["close_per_unit"], direito_pregoes_ate_saida=ate.height, direito_quantidade_ate_saida=int(ate["quantity"].sum()),
                direito_fonte=f"{ultimo['source_file']} linha {ultimo['source_line']}", tick=tick, vespera=vespera,
                tick_x_prop_sobre_vespera=tick * di["proporcao"] / vespera, ruido_p95=p95, ruido_pregoes=n, banda_um_tick_pp=banda_pp,
                yahoo_fator_teorico=yahoo_teorico, entrada=e0, saida_cot=e1, valor_direitos=valor_direitos, saida_ajustada=saida)


def main():
    fontes = {f["protocolo_ipe"]: f for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    J = pl.read_parquet(TMP / "janelas.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    T = pl.read_parquet(TMP / "termos.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    dias = pl.read_parquet(TMP / "dias.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    form = pl.read_parquet(FORMATION / "retornos_formacao.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    if len(ITENS) != J.height or {i["chave"] for i in ITENS} != set(J.select(KEY).rows()):
        raise ValueError("itens diferentes das 17 janelas")
    linhas, decisoes, itens_json = [], [], []
    for it in ITENS:
        cid, fd = it["chave"]
        w = J.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        f = form.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        assert f["provider_symbol"] == w["provider_symbol"] and f["entry"] == w["entry"] and f["exit"] == w["exit"]
        assert abs(f["return_yahoo_adj"] - w["yahoo_return"]) < 1e-12
        termos = T.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd))
        causa = it["causa"]
        conf, sobra, b3_ok, y_ok, acoes_ok = conferir_proventos(it, w, dias) if it.get("proventos") else ([], [], True, True, True)
        sub = subscricao_e10(it, w, dias, fontes) if causa == "subscricao" else None
        erro_ponta = bool(w["entrada_incompativel"] or w["saida_incompativel"])
        mec = w["decisao"]
        formacao_b3_ok = (w["b3_entry_segment"] == w["b3_exit_segment"] and w["b3_entry_volume"] > 0 and w["b3_exit_volume"] > 0
                          and w["technical_available"] and w["entry_price_source"] == "yahoo_chart_adjusted_close")
        # ---------------------------------------------------------------- decisão
        if causa == "provento":
            dec = "b3_series" if b3_ok and formacao_b3_ok else "manter" if y_ok else "documental"
            base = ("série B3 confere com o aviso em todos os eventos" if dec == "b3_series" else
                    "só o Yahoo confere com o aviso (Yahoo confirmado)" if dec == "manter" else "nenhuma das fontes confere com o aviso")
        elif causa == "barra_ponta":
            erro = mec == "corrigir_para_b3" or erro_ponta
            dec = "b3_series" if erro and b3_ok and formacao_b3_ok else "manter"
            base = ("regra da v9 (corrigir_para_b3) e conferência das pontas" if mec == "corrigir_para_b3" and erro_ponta else
                    "regra da v9 (corrigir_para_b3)" if mec == "corrigir_para_b3" else
                    "conferência das pontas (a regra da v9 fica inconclusiva)" if erro_ponta else
                    "sem erro identificado: desvio dentro do ruído entre fontes (regra da v9 e conferência das pontas)")
        elif causa == "subscricao":
            if sub["reconstruivel"]:
                rec = sub["saida_ajustada"] / sub["entrada"]["close_per_unit"] - 1
                dec = "documental" if abs(rec - w["yahoo_return"]) > TOL_MANTER else "manter"
            else:
                dec = "suspend" if sub["yahoo_fator_teorico"] else "manter"
            base = "regra do E10 (subscrição pelo preço observado do direito)"
        else:  # fator do Yahoo sem evento
            dec = "b3_series" if mec == "corrigir_para_b3" and it.get("sem_ativo_distribuido") and formacao_b3_ok else "suspend"
            base = "regra da v9 (corrigir_para_b3) e documentos: nenhum ativo distribuído ao acionista"
        # ---------------------------------------------------------------- valores
        linha, metodo = None, None
        if dec == "b3_series":
            ent, sai = w["b3_entry_adjusted"], w["b3_exit_adjusted"]
            linha = dict(entry_adjusted=ent, exit_adjusted=sai, entry_volume=int(w["b3_entry_volume"]), exit_volume=int(w["b3_exit_volume"]),
                         entry_segment=int(w["b3_entry_segment"]), exit_segment=int(w["b3_exit_segment"]), **{"return": sai / ent - 1})
            metodo = "série B3 oficial (COTAHIST + proventos da B3, reinvestidos no ex) no calendário da formação"
        elif dec == "documental" and causa == "provento":
            e0, e1 = cotahist(w["entrada_cotahist_ticker"], w["entry"]), cotahist(w["saida_cotahist_ticker"], w["exit"])
            fator = 1.0
            for _, razao, _, _, _ in it.get("acoes", []):
                fator *= 1 + razao
            soma = 0.0
            for dx, valor, _, _ in it["proventos"]:
                acum = 1.0
                for ax, razao, _, _, _ in it.get("acoes", []):
                    if ax < dx:
                        acum *= 1 + razao
                soma += valor * acum
            ent, sai = e0["close_per_unit"], e1["close_per_unit"] * fator + soma
            linha = dict(entry_adjusted=ent, exit_adjusted=sai, entry_volume=int(e0["quantity"]), exit_volume=int(e1["quantity"]),
                         entry_segment=int(w["b3_entry_segment"]), exit_segment=int(w["b3_exit_segment"]), **{"return": sai / ent - 1})
            metodo = (f"documental: entrada R$ {br(ent, 2)} ({e0['ticker']}, COTAHIST {e0['source_file']} linha {e0['source_line']}, {e0['quantity']} ações); "
                      f"saída R$ {br(e1['close_per_unit'], 2)} ({e1['ticker']}, linha {e1['source_line']}, {e1['quantity']} ações) × {br(fator, 8)} ações "
                      f"+ proventos R$ {br(soma, 9)}, sem reinvestimento")
        elif dec == "documental" and causa == "subscricao":
            ent, sai = sub["entrada"]["close_per_unit"], sub["saida_ajustada"]
            linha = dict(entry_adjusted=ent, exit_adjusted=sai, entry_volume=int(sub["entrada"]["quantity"]), exit_volume=int(sub["saida_cot"]["quantity"]),
                         entry_segment=int(w["b3_entry_segment"]), exit_segment=int(w["b3_exit_segment"]), **{"return": sai / ent - 1})
            metodo = (f"documental (E10): entrada R$ {br(ent, 2)} (COTAHIST {sub['entrada']['source_file']} linha {sub['entrada']['source_line']}, "
                      f"{sub['entrada']['quantity']} ações); saída R$ {br(sub['saida_cot']['close_per_unit'], 2)} (linha {sub['saida_cot']['source_line']}, "
                      f"{sub['saida_cot']['quantity']} ações) + {br(it['direitos']['proporcao'], 10)} direitos {sub['direito']} × R$ "
                      f"{br(sub['direito_preco'], 2)} (último pregão do direito até a saída, {sub['direito_data_preco']}, {sub['direito_fonte']})")
        elif dec == "suspend":
            linha = dict(entry_adjusted=None, exit_adjusted=None, entry_volume=None, exit_volume=None, entry_segment=None, exit_segment=None,
                         **{"return": None})
            metodo = "suspensa"
        else:
            metodo = "manter o Yahoo"
        proposto = linha["return"] if linha else w["yahoo_return"]
        # Autoconferência da série B3: fechamentos oficiais das pontas e proventos do aviso reinvestidos no ex (fator P/(P - D)).
        auto = None
        if dec == "b3_series":
            fator_prov = 1.0
            for cc in conf:
                fator_prov *= cc["fechamento_pre_ex"] / (cc["fechamento_pre_ex"] - cc["valor_aviso"])
            auto = w["saida_cotahist_fechamento"] / w["entrada_cotahist_fechamento"] * fator_prov - 1
            if abs(auto - proposto) > 1e-9:
                raise ValueError(f"{it['id']}: série B3 diferente da autoconferência ({auto} contra {proposto})")
        # ---------------------------------------------------------------- textos
        docs = sorted({p for x in it.get("proventos", []) for p in x[3]} | {p for x in it.get("acoes", []) for p in x[4]}
                      | set(it.get("direitos", {}).get("protocolos", [])) | set(it.get("documentos_extra", [])), key=int)
        for p in docs:
            if p not in fontes:
                raise ValueError(f"documento {p} sem registro em fontes.json")
            if hashlib.sha256((PASTA / fontes[p]["arquivo"]).read_bytes()).hexdigest() != fontes[p]["sha256"]:
                raise ValueError(f"documento {p} com sha256 diferente do registrado")
        trechos = conferir_trechos(it["id"], fontes)
        primarios = [x[3][0] for x in it.get("proventos", [])] + [x[4][0] for x in it.get("acoes", [])] + \
            (it["direitos"]["protocolos"][:1] if it.get("direitos") else [])
        if not primarios:  # janela sem provento, evento em ações ou direito documentado: o primeiro documento extra
            primarios = it.get("documentos_extra", [])[:1]
        disp = max([fontes[p]["data_disponibilidade"] for p in primarios] + ([] if primarios else [str(w["exit"])]))
        if causa == "barra_ponta":
            disp = str(w["exit"])  # fechamento oficial das pontas (COTAHIST), conhecido na saída
        doc_txt = "; ".join(f"protocolo {p} ({fontes[p]['data_disponibilidade']}, {fontes[p]['arquivo']}, sha256 {fontes[p]['sha256'][:16]}…)" for p in docs)
        conf_txt = " | ".join(f"{c['data_ex']}: aviso R$ {br(c['valor_aviso'], 9)}; série B3 R$ {br(c['valor_b3'], 6)} (dif/pré-ex {c['dif_b3']:.1e}); "
                              f"Yahoo R$ {br(c['valor_yahoo'], 6)} (dif/pré-ex {c['dif_yahoo']:.1e})" for c in conf)
        mec_txt = (f"Regra da v9: {mec} (leitura estrita {w['decisao_leitura_estrita']}); dias {w['dias_atribuidos'] or 'nenhum'}; apoio {w['teste_b'] or '-'}; "
                   f"movimento bruto {w['teste_c'] or '-'}.")
        pontas_txt = (f"Pontas (COTAHIST oficial × Yahoo reescalado por k = {w['k_mediano']:.6g}; limite {br(100 * w['limite_pontas'], 2)}%): entrada "
                      f"{w['entry']} R$ {br(w['entrada_cotahist_fechamento'], 4)} ({w['entrada_cotahist_quantidade']} ações) × R$ "
                      f"{br(w['entrada_yahoo_reescalado'], 4)} (volume Yahoo {w['entrada_yahoo_volume']}), desvio {br(100 * w['entrada_desvio_log'], 2)}%"
                      f"{', barra parada' if w['entrada_barra_parada'] else ''}{', incompatível' if w['entrada_incompativel'] else ''}; saída {w['exit']} "
                      f"R$ {br(w['saida_cotahist_fechamento'], 4)} ({w['saida_cotahist_quantidade']} ações) × R$ {br(w['saida_yahoo_reescalado'], 4)} "
                      f"(volume Yahoo {w['saida_yahoo_volume']}), desvio {br(100 * w['saida_desvio_log'], 2)}%{', barra parada' if w['saida_barra_parada'] else ''}"
                      f"{', incompatível' if w['saida_incompativel'] else ''}.")
        k_muda = causa in ("subscricao", "fator_yahoo_sem_evento") or bool(it.get("acoes"))
        if k_muda:
            pontas_txt += " (Janela com evento em ações ou fator do Yahoo: k muda dentro da janela e a conferência das pontas é só descritiva.)"
        sub_txt = ""
        if sub:
            c = sub["condicoes"]
            sub_txt = (f" E10: direito {sub['direito']} ({sub['direito_isin']}), {sub['direito_pregoes_ate_saida']} pregões e {sub['direito_quantidade_ate_saida']} "
                       f"direitos negociados até a saída; último preço R$ {br(sub['direito_preco'], 2)} em {sub['direito_data_preco']}; tique R$ "
                       f"{br(sub['tick'], 2)} × proporção / véspera = {br(100 * sub['tick_x_prop_sobre_vespera'], 4)}% <= p95 {br(100 * sub['ruido_p95'], 2)}% "
                       f"({sub['ruido_pregoes']} pregões); banda de um tique {br(sub['banda_um_tick_pp'], 3)} pp; condições "
                       + ", ".join(f"{k}={'sim' if v else 'não'}" for k, v in c.items())
                       + f"; Yahoo com fator teórico no dia ex: {'sim' if sub['yahoo_fator_teorico'] else 'não'}.")
        evidencia = (f"E16 {it['id']}, {w['ticker']} {fd}, janela {w['entry']} a {w['exit']}: {it['achado']}"
                     + (f" Proventos pelo aviso: {conf_txt}." if conf else "") + sub_txt
                     + f" {mec_txt} {pontas_txt}" + (f" Documentos RAD/CVM: {doc_txt}." if docs else "")
                     + f" Base da decisão: {base}. Retorno Yahoo {pct(w['yahoo_return'])}; série B3 {pct(w['b3_return'])}; proposto "
                     f"{pct(proposto) if dec != 'suspend' else 'NA (suspensa)'} ({metodo}). Retorno conhecido na saída ({w['exit']}); evidência disponível em {disp}.")
        if linha:
            linhas.append(dict(company_id=cid, formation_date=fd, entry=str(w["entry"]), exit=str(w["exit"]), evidence=evidencia,
                               provider_symbol=w["provider_symbol"], correction_type=dec, **linha))
        decisoes.append(dict(id=it["id"], company_id=cid, formation_date=fd, ticker=w["ticker"], provider_symbol=w["provider_symbol"],
                             companhia_nova_v11=w["companhia_nova_v11"], alerta_v11=w["alerta_v11"], entry=str(w["entry"]), exit=str(w["exit"]),
                             causa=causa, dias_componentes=" | ".join(f"{r['dia']} {r['componente']} {br(100 * r['valor_log'], 2)}%" for r in termos.iter_rows(named=True)),
                             decisao_mecanica_v9=mec, decisao_leitura_estrita_v9=w["decisao_leitura_estrita"], conferencia_pontas=(
                                 "não se aplica (k muda no evento)" if k_muda else
                                 "entrada incompatível" if w["entrada_incompativel"] and not w["saida_incompativel"] else
                                 "saída incompatível" if w["saida_incompativel"] and not w["entrada_incompativel"] else
                                 "entrada e saída incompatíveis" if w["entrada_incompativel"] else "compatível"),
                             decisao=dec, correction_type=dec if linha else None, base_decisao=base,
                             retorno_yahoo=w["yahoo_return"], retorno_b3=w["b3_return"], retorno_proposto=proposto if dec != "suspend" else None,
                             dif_proposto_yahoo_pp=(proposto - w["yahoo_return"]) * 100 if dec != "suspend" else None,
                             dif_b3_yahoo_pp=w["diff_pp"], autoconferencia_b3=auto, proventos_aviso=" | ".join(f"{x[0]}: R$ {br(x[1], 9)} ({x[2]})" for x in it.get("proventos", [])) or None,
                             eventos_acoes=" | ".join(f"{x[0]}: {br(x[1], 8)} ação por ação ({x[3]})" for x in it.get("acoes", [])) or None,
                             conferencia_proventos=conf_txt or None, documentos=", ".join(docs) or None, data_disponibilidade_evidencia=disp,
                             achado=it["achado"], evidencia=evidencia))
        itens_json.append(dict(id=it["id"], company_id=cid, ticker=w["ticker"], data_formacao=fd, provider_symbol=w["provider_symbol"],
                               janela=[str(w["entry"]), str(w["exit"])], causa=causa, decisao=dec, achado=it["achado"],
                               valor_original=w["yahoo_return"], valor_proposto=proposto if dec != "suspend" else None, retorno_serie_b3=w["b3_return"],
                               decisao_mecanica_v9=mec, base_decisao=base, data_disponibilidade_evidencia=disp,
                               evidencias=dict(
                                   dias_componentes=[dict(dia=str(r["dia"]), componente=r["componente"], valor_log=r["valor_log"], apoio=r["apoio"],
                                                          teste_bruto=r["teste_bruto"], veredito=r["veredito"], texto=f"{r['apoio_texto']}; {r['teste_texto']}")
                                                     for r in termos.iter_rows(named=True)],
                                   pontas={k: (str(w[k]) if isinstance(w[k], date) else w[k]) for k in J.columns
                                           if k.startswith(("entrada_", "saida_")) or k in ("k_mediano", "limite_pontas", "ruido_pontas_p95", "gap_pontas_log",
                                                                                            "residuo_alem_pontas_log", "yahoo_volume_nulo_na_janela")},
                                   proventos=[{k: v for k, v in c.items()} for c in conf],
                                   subscricao=({k: (v if not isinstance(v, dict) or k == "condicoes" else None) for k, v in sub.items()
                                                if k not in ("entrada", "saida_cot")} if sub else None),
                                   documentos=[dict(protocolo=p, arquivo=fontes[p]["arquivo"], sha256=fontes[p]["sha256"], data_entrega=fontes[p]["data_disponibilidade"],
                                                    url=fontes[p]["url"], descricao=fontes[p]["descricao"]) for p in docs],
                                   trechos_conferidos=trechos,
                                   texto=evidencia)))
    # ---------------------------------------------------------------- saídas
    c = pl.DataFrame(linhas, schema={"company_id": pl.String, "formation_date": pl.String, "entry": pl.String, "exit": pl.String,
                                     "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64, "entry_volume": pl.Int64, "exit_volume": pl.Int64,
                                     "entry_segment": pl.Int64, "exit_segment": pl.Int64, "evidence": pl.String, "return": pl.Float64,
                                     "provider_symbol": pl.String, "correction_type": pl.String}).select(COLUNAS).sort("formation_date", "company_id")
    c.write_csv(PASTA / "correcoes.csv")
    c.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date()).write_parquet(PASTA / "correcoes.parquet")
    d = pl.DataFrame(decisoes, infer_schema_length=None).sort("formation_date", "ticker")
    d.write_csv(PASTA / "decisoes.csv")
    # ---------------------------------------------------------------- conferência na formação
    returns = pl.read_parquet(FORMATION / "retornos_formacao.parquet")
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
                                            .select(((pl.col("return_original") - pl.col("_y")).abs() <= 1e-15).all()).item()),
            "status_observed": bool((priced["return_status"] == "observed").all()) if priced.height else True,
            "negociadas_nas_pontas": bool((priced["entry_traded"] & priced["exit_traded"]).all()) if priced.height else True,
            "suspensas_sem_retorno": bool(hit.filter(pl.col("correction_type") == "suspend")["return_yahoo_adj"].is_null().all()),
            "demais_inalteradas": bool(resto.select(((pl.col("return_yahoo_adj") == pl.col("_antes"))
                                                     | (pl.col("return_yahoo_adj").is_null() & pl.col("_antes").is_null())).all()).item())}
    v11 = pl.read_parquet(CORRECOES_V11)
    nossas = pl.read_parquet(PASTA / "correcoes.parquet")
    sobrepostas = v11.join(nossas.select(KEY), on=KEY, how="semi").height
    juntas = pl.concat([v11.select(COLUNAS), nossas.select(COLUNAS).with_columns(pl.col("entry_volume", "exit_volume").cast(pl.Float64))], how="vertical_relaxed")
    applied_all = apply_return_corrections(returns, juntas, strict=True)
    conferencia["junto_com_correcoes_v11"] = {"linhas_v11": v11.height, "linhas_e16": nossas.height, "chaves_sobrepostas": sobrepostas,
                                              "aplicadas": int(applied_all["return_correction_type"].is_not_null().sum())}
    ok = all(v["retorno_igual_ao_proposto"] and v["original_igual_ao_yahoo"] and v["status_observed"] and v["negociadas_nas_pontas"]
             and v["suspensas_sem_retorno"] and v["demais_inalteradas"] and v["aplicadas"] == v["linhas"] for k, v in conferencia.items() if k in ("csv", "parquet"))
    if not ok or sobrepostas:
        raise ValueError("correções reprovadas na conferência: " + json.dumps(conferencia, ensure_ascii=False, default=str))
    (TMP / "conferencia_formacao.json").write_text(json.dumps(conferencia, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    resumo = {"janelas": d.height, "por_decisao": dict(d.group_by("decisao").len().sort("decisao").iter_rows()),
              "por_causa": dict(d.group_by("causa").len().sort("causa").iter_rows()),
              "por_decisao_mecanica_v9": dict(d.group_by("decisao_mecanica_v9").len().sort("decisao_mecanica_v9").iter_rows()),
              "correcoes": c.height, "correcoes_por_tipo": dict(c.group_by("correction_type").len().sort("correction_type").iter_rows())}
    resultado = {
        "tema": "E16", "titulo": "Janelas de retorno de 3 meses novas na formação v11 com divergência Yahoo × série B3 acima de 1 pp",
        "data": str(date.today()), "pasta": REL,
        "insumo": "data/audits/revisao_v11_20261004/alertas/janelas_novas_divergentes_v11.csv (17 janelas: 13 de 1 a 5 pp e 4 acima de 5 pp)",
        "criterios": {
            "regra_v9": "data/audits/revisao_v9_20261003/retornos/diagnosticar.py (copiada em diagnosticar.py, com os insumos da v11)",
            "proventos": "E03/E03b/E04: valor do aviso por ação na data ex; |D_aviso - D_fonte| / pré-ex <= 1e-4; parcelas repetidas somam (regra 2 do E04)",
            "barra": "COTAHIST é o fechamento oficial; erro do Yahoo pela regra da v9 ou pela conferência das pontas (precedente E03b)",
            "subscricao": "E10: preço observado do direito, cinco condições, regra iii do E04",
            "fechamento": "sem fonte primária ou com evidência ambígua: suspender se o erro do Yahoo é evidente; manter com alerta se não há erro identificado"},
        "resumo": resumo, "itens": itens_json, "conferencia_formacao": conferencia,
        "alertas_sugeridos": {r["id"]: ("corrigido_para_b3" if r["decisao"] == "b3_series" else "corrigido_documental" if r["decisao"] == "documental" else
                                        "yahoo_confirmado" if r["base_decisao"].startswith("só o Yahoo") else
                                        "divergencia_1_5pp" if r["decisao"] == "manter" else "suspensa") for r in decisoes},
        "pendencias": [
            "Verificação independente: a v9 exigia consenso entre a decisão mecânica e uma verificação independente; o E16 ainda não tem a sua.",
            "Decisões só pela regra da v9 e pelas pontas (sem documento, o fechamento oficial é a fonte): E16-01, 05, 07, 08, 14, 16 (as duas "
            "concordam); E16-09 e E16-11 só pela conferência das pontas (a regra da v9 fica inconclusiva).",
            "Decisões por documento: E16-02, 03, 04, 06 (b3_series), E16-15 (documental), E16-17 (Yahoo confirmado), E16-12 (documental pelo "
            "E10) e E16-13 (b3_series: oferta com prioridade não negociável; o E10 não tem precedente de oferta prioritária numa janela).",
            "Alternativas pela leitura literal (para quem verificar): E16-09 (HOOT4 2014-12-31) e E16-11 (DASA3 2016-03-31) pela regra da v9 "
            "sozinha seriam divergente_inconclusivo e manteriam o Yahoo (-7,14% e 7,86%); a correção repousa só na conferência das pontas "
            "(barra parada do Yahoo, volume 0, contra negócio na COTAHIST). E16-13 (IFCM3 2023-09-30) pela leitura literal do E10 (Yahoo com "
            "fator teórico, direito sem preço observável) seria suspend; a decisão b3_series repousa em o direito de prioridade ser "
            "intransferível por documento, logo sem valor para o acionista que não subscreve.",
            "E16-10 (PDGR3 2015-12-31) fica com o Yahoo e alerta: desvio de 0,44% na saída, dentro do piso de 0,5% da regra da v9.",
            "E16-15 (FIQE3): os dividendos de 30/12/2025 são pagos de 2026 a 2028; a convenção (E03b) soma o valor declarado na saída, sem "
            "desconto. Os registros repetidos da B3 levam também a série B3 a meia contagem: outras janelas da Unifique fora do E16 não foram vistas.",
            "E16-17 (RECV3): a série B3 conta duas das três parcelas de 09/01/2026; janelas da série B3 que usem esse pregão (nenhuma na formação "
            "v11, que usa o Yahoo) herdariam o erro.",
            "IFCM3 2022 (E16-12): a série B3 ignora a subscrição (mudança de distribuição sem marca ex), sem quebra; outras janelas que usassem a "
            "série no mesmo pregão herdariam o erro."],
        "arquivos": ["diagnosticar.py", "listar_ipe.py", "baixar_documentos.py", "decidir.py", "decisoes.csv", "correcoes.csv", "correcoes.parquet",
                     "fontes.json", "fontes/", "textos/", "ipe_candidatos.csv", "ipe_indices.json", "tmp/", "resultado.json", "manifest.json", "LEIA_ME.md"]}
    (PASTA / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    entradas = [ROOT / "data/audits/revisao_v11_20261004/alertas/janelas_novas_divergentes_v11.csv", FORMATION / "retornos_formacao.parquet",
                FORMATION / "painel_formacao.parquet", FORMATION / "calendario.parquet", CORRECOES_V11, YAHOO, SERIE_V11,
                ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
    manifest = {"executado_em": str(date.today()),
                "entradas": {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p) for p in entradas},
                "codigo": {p.name: sha(p) for p in [PASTA / "diagnosticar.py", PASTA / "listar_ipe.py", PASTA / "baixar_documentos.py", PASTA / "decidir.py",
                                                    ROOT / "marketdata/services/formation_panel.py", ROOT / "marketdata/services/b3_total_return.py"]},
                "saidas": {p.name: sha(p) for p in [PASTA / "decisoes.csv", PASTA / "correcoes.csv", PASTA / "correcoes.parquet", PASTA / "resultado.json",
                                                    TMP / "janelas.parquet", TMP / "termos.parquet", TMP / "dias.parquet", TMP / "conferencia_formacao.json"]},
                "fontes": {f["arquivo"]: f["sha256"] for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}}
    (PASTA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with pl.Config(tbl_rows=30, tbl_width_chars=250, fmt_str_lengths=30):
        print(d.select("id", "ticker", "formation_date", "causa", "decisao_mecanica_v9", "conferencia_pontas", "decisao", "retorno_yahoo", "retorno_b3",
                       "retorno_proposto", "dif_proposto_yahoo_pp"))
    print(json.dumps(resumo, ensure_ascii=False))
    print(json.dumps(conferencia, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
