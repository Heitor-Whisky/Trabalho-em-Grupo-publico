"""E16b, passo 4: decisão das três janelas refeitas, correções no esquema do E03b, conferência na formação e resultado.

Executar da raiz (P314), depois de diagnosticar.py, listar_ipe.py e baixar_documentos.py:
    python data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas/decidir.py

Critérios: os do E16 da v11 (data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/decidir.py), sem regra nova:
  - regra mecânica da v9 (diagnosticar.py), gravada como decisao_mecanica_v9;
  - provento (E03/E03b/E04): o valor do aviso/ata do RAD-CVM decide, por ação, na data ex; uma fonte confere quando
    |D_aviso - D_fonte| / fechamento pré-ex <= 1e-4. b3_series se a série B3 confere com todos os eventos da janela; manter
    (Yahoo confirmado) se só o Yahoo confere; documental se nenhuma confere;
  - uma fonte só confere se também não aplica, dentro da janela, provento sem documento com ex na janela. Para isso, cada fator
    de provento do Yahoo em (entrada, saída] é casado com um provento documentado com ex no mesmo pregão; o que sobra é "fator do
    Yahoo sem evento na janela" e é comparado com os proventos documentados de ex fora da janela (mesmo valor = mesmo provento
    em data errada). No E16 isso aparecia como causa "fator_yahoo_sem_evento" (IFCM3 2023);
  - barra nas pontas: conferência das pontas do E16 (endpoint_check), só descritiva aqui (as três pontas conferem);
  - fechamento do plano: sem fonte primária ou com evidência ambígua, suspender se o erro do Yahoo é evidente, ou manter com
    alerta se não há erro identificado.
Convenção de data ex na saída (E03b): o fechamento de saída já é ex e o detentor na data com recebe o provento, que entra na
janela. b3_series reinveste o provento no ex (fator P/(P - D) da série, como o Yahoo); documental soma o provento à saída sem
reinvestimento. Precedentes b3_series com ex na saída: LEVE3 2012-09-30, MOVI3 2019-06-30 e CLSC4 2021-12-31 (E03b).
Valores: b3_series com a série B3 oficial (fill_calendar, como a formação) nas pontas.

Saídas (nesta pasta): decisoes.csv (as colunas pedidas), correcoes.csv e correcoes.parquet (colunas exatas do E03b),
resultado.json, tmp/conferencia_formacao.json e manifest.json.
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
OUTROS_V11_1 = [ROOT / f"data/audits/revisao_v11_1_20261004/evidencias/{t}/correcoes.csv"
                for t in ["E17a_quebras_eventos_acoes", "E17b_quebras_proventos", "E17c_subscricoes_auditoria", "E19_sucessoes_codigos"]]
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
SERIE_B3 = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"
AUDITORIA = ROOT / "data/audits/auditoria_independente_v11_20261004/mercado"
KEY = ["company_id", "formation_date"]
COLUNAS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
           "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]
COLUNAS_DECISOES = ["company_id", "formation_date", "ticker", "retorno_yahoo", "retorno_b3", "retorno_proposto", "diferenca_pp", "causa", "decisao",
                    "rotulo_sugerido", "documento", "motivo"]
TOL = 1e-4
FATOR_MIN = 1e-4  # variação mínima da razão ajustado/fechamento do Yahoo tratada como fator (ruído de arredondamento abaixo disso)
ROTULO = {"b3_series": "corrigido_para_b3", "documental": "corrigido_documental", "suspend": "suspensa"}

# Proventos: (data ex do documento, valor por ação detida na data com, descrição, protocolos IPE; o primeiro é o primário).
DIV_BRASKEM = ("2014-04-10", 0.606188802, "dividendos de 2013 de R$ 0,606188802 por ação ON, PNA ou PNB (R$ 482.593.324,83), aprovados na AGO de "
               "09/04/2014 (Brazilian Record Date), ex em 10/04/2014, pagos a partir de 23/04/2014", ["418936", "427020", "418023"])
JCP_CELESC = ("2013-12-31", 1.32440517, "JCP de R$ 1,32440517 por PN (R$ 1,20400470 por ON; R$ 49.214.940,00), detentores em 30/12/2013, ex a partir "
              "de 31/12/2013 (sem pregão: primeiro pregão ex em 02/01/2014, a saída da janela)", ["404786", "404704"])

ITENS = [
    dict(chave=("BR_CVM_004820", "2013-12-31"), causa="provento_data_ex_yahoo", proventos=[], proventos_fora=[DIV_BRASKEM],
         documentos_extra=["415379", "410416"],
         achado="O Yahoo da BRKM3 aplica em 27/03/2014 um fator de provento de 1,047271, equivalente a R$ 0,6062 por ação: é o dividendo de 2013 "
                "(R$ 0,606188802), que só foi aprovado na AGO de 09/04/2014 e tem ex em 10/04/2014, depois da saída (aviso de 09/04/2014 e ata da "
                "AGO; na COTAHIST, marca ex 'D' e distribuição 110 -> 111 em 10/04/2014, nada em 27/03). A AGO estava marcada para 26/03/2014 e foi "
                "adiada para 09/04/2014 pelo edital de cancelamento e convocação (datado de 25/03/2014, entregue no IPE em 24/03/2014): o Yahoo pôs "
                "o ex no pregão seguinte à data original. A proposta da administração diz que não houve antecipação de dividendos nem JCP no exercício. Sem provento nem evento "
                "na janela, o retorno é o dos fechamentos oficiais (R$ 16,00 -> R$ 13,98), que a série B3 reproduz. A BRKM5, de onde veio o "
                "rótulo 'concordante' herdado, tem o fator do Yahoo em 10/04/2014."),
    dict(chave=("BR_CVM_004820", "2014-03-31"), causa="provento_data_ex_yahoo", proventos=[DIV_BRASKEM], proventos_fora=[],
         documentos_extra=["415379", "410416"],
         achado="Mesmo dividendo: aviso de 09/04/2014 e ata da AGO de 09/04/2014, R$ 0,606188802 por ação ON, PNA ou PNB, ex em 10/04/2014, "
                "dentro da janela. A série B3 o aplica em 10/04/2014 com o valor do aviso (confere). O Yahoo da BRKM3 o pôs em 27/03/2014, antes "
                "da entrada, e não aplica nada na janela. A barra do Yahoo de 09/04/2014 (R$ 12,71) já é o preço ex teórico (13,32 - 0,606), "
                "contra R$ 13,32 na COTAHIST; não é ponta e não muda o retorno da janela (a regra da v9 a vê como dois termos de ações que se "
                "anulam em 09/04 e 10/04)."),
    dict(chave=("BR_CVM_002461", "2013-09-30"), causa="provento", proventos=[JCP_CELESC], proventos_fora=[], documentos_extra=[],
         achado="Ata do CA de 12/12/2013 e aviso aos acionistas de 13/12/2013: um único JCP de R$ 49.214.940,00, R$ 1,32440517 por PN "
                "(R$ 1,20400470 por ON), detentores em 30/12/2013, ações ex a partir de 31/12/2013. Não houve pregão em 31/12/2013: o primeiro "
                "pregão ex é 02/01/2014, a saída da janela (na COTAHIST, marca 'X' e distribuição 107 -> 108; na B3, último dia com em "
                "30/12/2013). O fechamento de saída (R$ 15,99) já é ex e o acionista que tinha a ação em 30/12 recebe o JCP: o provento entra "
                "na janela, como no E03b (CLSC4 2021-12-31 e 2023-06-30, MOVI3 2019-06-30, LEVE3 2012-09-30). A série B3 confere (R$ 1,32440517, "
                "fator 18,40 / (18,40 - 1,32440517) = 1,077561). O Yahoo aplica o dobro: fator 1,168166, equivalente a R$ 2,6488 por ação. O índice IPE não tem outro aviso aos "
                "acionistas nem fato relevante da Celesc entregue de 21/09/2013 a 28/02/2014 (ipe_candidatos.csv): não houve segundo JCP com o "
                "mesmo ex."),
]

# Trechos que cada documento precisa conter (texto extraído em textos/, espaços normalizados). A execução falha se faltar um.
TRECHOS = {
    ("BR_CVM_004820", "2013-12-31"): [
        ("R$ 0,606188802 por ação, ordinária ou preferencial", "418936"), ("A partir do dia 10 de abril de 2014", "418936"),
        ("09 de abril de 2014 considerado como", "418936"),
        ("0,606188802 (seis centavos e fração) por ação ordinária ou preferencial classes", "427020"),
        ("originalmente agendada para realizar-se no dia 26/03/2014", "415379"),
        ("Assembleia Geral Ordinária a realizar-se no dia 09 de abril de 2014", "415379"),
        ("Não houve qualquer antecipação de dividendos", "418023"), ("O dividendo unitário proposto é de R$ 0,606188802", "418023")],
    ("BR_CVM_004820", "2014-03-31"): [
        ("R$ 0,606188802 por ação, ordinária ou preferencial", "418936"), ("A partir do dia 10 de abril de 2014", "418936"),
        ("0,606188802 (seis centavos e fração) por ação ordinária ou preferencial classes", "427020"),
        ("originalmente agendada para realizar-se no dia 26/03/2014", "415379")],
    ("BR_CVM_002461", "2013-09-30"): [
        ("R$49.214.940,00", "404786"), ("R$1,32440517 por ação preferencial", "404786"),
        ("detentores de ações de emissão da Companhia em 30 de dezembro de 2013", "404786"), ("a partir de 31 de dezembro de 2013", "404786"),
        ("R$1,32440517 por ação preferencial", "404704"), ("a partir de 31 de dezembro de 2013", "404704")],
}
DESC_DOC = {
    "418936": "aviso aos acionistas de 09/04/2014: dividendos, ex em 10/04/2014",
    "427020": "ata da AGO de 09/04/2014, entregue em 22/05/2014",
    "418023": "proposta da administração para a AGO, 03/04/2014",
    "415379": "edital de cancelamento da AGO de 26/03/2014 e convocação para 09/04/2014, datado de 25/03/2014 e entregue no IPE em 24/03/2014",
    "410416": "ata do CA de 12/02/2014: contas e destinação do resultado de 2013",
    "404786": "aviso aos acionistas de 13/12/2013: JCP",
    "404704": "ata do CA de 12/12/2013: JCP",
}


def conferir_trechos(chave, fontes):
    out = []
    for trecho, prot in TRECHOS.get(chave, []):
        txt = (PASTA / "textos" / (Path(fontes[prot]["arquivo"]).stem + ".txt")).read_text(encoding="utf-8")
        achou = " ".join(trecho.split()) in " ".join(txt.split())
        if not achou:
            raise ValueError(f"{chave}: trecho '{trecho}' não está no texto do protocolo {prot}")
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
    """Função do E16: confere cada provento do aviso com ex na janela com a série B3 e com o fator do Yahoo, no pregão ex (o
    primeiro pregão negociado na B3 a partir da data ex do aviso)."""
    d = dias.filter((pl.col("company_id") == w["company_id"]) & (pl.col("formation_date") == w["formation_date"])).sort("date")
    serie_ex = {r["date"]: r for r in d.filter(pl.col("observed_bar") & (pl.col("cash_per_share") > 0)).iter_rows(named=True)}
    conf, usados = [], set()
    for dx, valor, desc, prots in it.get("proventos", []):
        dxd = date.fromisoformat(dx)
        barra = d.filter(pl.col("observed_bar") & (pl.col("date") >= dxd)).head(1).row(0, named=True)
        prev = barra["prev_close"]
        cy = float(d.filter((pl.col("date") > barra["prev_date"]) & (pl.col("date") <= barra["date"]))["c_y"].sum())
        d_y = (1 - math.exp(-cy)) * prev
        d_b3 = barra["cash_per_share"] if barra["date"] in serie_ex else 0.0
        usados.add(barra["date"])
        conf.append(dict(data_ex=dx, pregao_b3=str(barra["date"]), valor_aviso=valor, valor_b3=d_b3, valor_yahoo=d_y, fechamento_pre_ex=prev,
                         dif_b3=abs(valor - d_b3) / prev, dif_yahoo=abs(valor - d_y) / prev, b3_confere=abs(valor - d_b3) / prev <= TOL,
                         yahoo_confere=abs(valor - d_y) / prev <= TOL, descricao=desc, protocolos=prots))
    sobra = [str(x) for x in serie_ex if x not in usados]  # provento da série B3 sem aviso
    b3_ok = all(c["b3_confere"] for c in conf) and not sobra
    y_ok = all(c["yahoo_confere"] for c in conf) and not sobra
    return conf, sobra, b3_ok, y_ok


def fatores_yahoo(symbol, de, ate):
    """Pregões em que a razão ajustado/fechamento do Yahoo muda (fator de provento implícito), com o provento equivalente por ação
    (fechamento do Yahoo na véspera x (1 - 1/fator))."""
    y = (pl.read_parquet(YAHOO, columns=["provider_symbol", "date", "close", "adjusted_close"]).filter(pl.col("provider_symbol") == symbol)
         .with_columns(pl.col("date").cast(pl.String).str.slice(0, 10).str.to_date()).sort("date")
         .with_columns((pl.col("adjusted_close") / pl.col("close")).alias("r"))
         .with_columns((pl.col("r") / pl.col("r").shift(1)).alias("fator"), pl.col("close").shift(1).alias("vespera"), pl.col("date").shift(1).alias("data_vespera")))
    y = y.filter(pl.col("date").is_between(date.fromisoformat(de), date.fromisoformat(ate)) & ((pl.col("fator") - 1).abs() > FATOR_MIN))
    return [dict(pregao=str(r["date"]), fator=r["fator"], vespera=r["vespera"], data_vespera=str(r["data_vespera"]),
                 provento_equivalente=r["vespera"] * (1 - 1 / r["fator"])) for r in y.iter_rows(named=True)]


def conferir_fatores_yahoo(it, w, conf):
    """Casa os fatores de provento do Yahoo em (entrada, saída] com os proventos documentados com ex na janela; os que sobram são
    fatores sem evento na janela e são comparados com os proventos documentados de ex fora da janela."""
    lista = fatores_yahoo(w["provider_symbol"], str(w["entry"]), str(w["exit"]))
    dentro = [f for f in lista if date.fromisoformat(f["pregao"]) > w["entry"]]
    casados = {c["pregao_b3"] for c in conf}
    sem_evento = []
    for f in dentro:
        if f["pregao"] in casados:
            continue
        iguais = [dict(data_ex=dx, valor_aviso=v, dif_pre_ex=abs(v - f["provento_equivalente"]) / f["vespera"], protocolos=p)
                  for dx, v, _, p in it.get("proventos_fora", []) if abs(v - f["provento_equivalente"]) / f["vespera"] <= TOL]
        sem_evento.append({**f, "mesmo_provento_documentado_fora_da_janela": iguais})
    fora = []
    for dx, valor, desc, prots in it.get("proventos_fora", []):
        dxd = date.fromisoformat(dx)
        if w["entry"] < dxd <= w["exit"]:
            raise ValueError(f"{it['chave']}: provento 'fora' com ex dentro da janela")
        fora.append(dict(data_ex=dx, valor_aviso=valor, descricao=desc, protocolos=prots,
                         posicao="depois da saída" if dxd > w["exit"] else "antes da entrada (ou nela)"))
    return dentro, sem_evento, fora


def main():
    fontes = {f["protocolo_ipe"]: f for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}
    J = pl.read_parquet(TMP / "janelas.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    T = pl.read_parquet(TMP / "termos.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    dias = pl.read_parquet(TMP / "dias.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    form = pl.read_parquet(FORMATION / "retornos_formacao.parquet").filter(pl.col("horizon_months") == 3).with_columns(pl.col("formation_date").cast(pl.String))
    if len(ITENS) != J.height or {i["chave"] for i in ITENS} != set(J.select(KEY).rows()):
        raise ValueError("itens diferentes das janelas do diagnóstico")
    casos = {(r["formation_date"], r["ticker"]): r for r in pl.read_csv(AUDITORIA / "CASOS.csv", infer_schema_length=0).iter_rows(named=True)}
    tres = {r["formation_date"]: r for r in json.loads((AUDITORIA / "CLSC4_tres_candidatos.json").read_text(encoding="utf-8"))}
    linhas, decisoes, itens_json = [], [], []
    for it in ITENS:
        cid, fd = it["chave"]
        iid = f"{cid}|{fd}"
        w = J.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        f = form.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd)).row(0, named=True)
        assert f["provider_symbol"] == w["provider_symbol"] and f["entry"] == w["entry"] and f["exit"] == w["exit"]
        assert abs(f["return_yahoo_adj"] - w["yahoo_return"]) < 1e-12
        termos = T.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd))
        causa = it["causa"]
        conf, sobra, b3_ok, y_ok = conferir_proventos(it, w, dias)
        fat_dentro, fat_sem_evento, fora = conferir_fatores_yahoo(it, w, conf)
        y_ok = y_ok and not fat_sem_evento
        # série B3 sem provento na janela além dos documentados (sobra) e sem evento em ações
        d = dias.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == fd))
        acoes_b3 = d.filter(pl.col("observed_bar") & ((pl.col("share_ratio") - 1).abs() > 1e-12)).height
        b3_ok = b3_ok and acoes_b3 == 0
        mec = w["decisao"]
        formacao_b3_ok = (w["b3_entry_segment"] == w["b3_exit_segment"] and w["b3_entry_volume"] > 0 and w["b3_exit_volume"] > 0
                          and w["technical_available"] and w["entry_price_source"] == "yahoo_chart_adjusted_close")
        erro_ponta = bool(w["entrada_incompativel"] or w["saida_incompativel"])
        # ---------------------------------------------------------------- decisão (regra de provento do E16)
        dec = "b3_series" if b3_ok and formacao_b3_ok else "manter" if y_ok else "documental"
        if causa == "provento_data_ex_yahoo" and not conf:
            base = ("nenhum provento documentado com ex na janela (o do aviso tem ex depois da saída); a série B3 não tem evento e o Yahoo "
                    "aplica na janela, em data errada, o provento documentado de ex fora dela")
        elif causa == "provento_data_ex_yahoo":
            base = ("série B3 confere com o aviso em todos os eventos da janela; o Yahoo aplica o provento antes da entrada e nada na janela")
        else:
            base = ("série B3 confere com o aviso em todos os eventos" if dec == "b3_series" else
                    "só o Yahoo confere com o aviso (Yahoo confirmado)" if dec == "manter" else "nenhuma das fontes confere com o aviso")
        # A decisão já foi calculada acima pela regra do E16; este script só implementa o caminho de valores de b3_series, que é
        # o resultado das três janelas. Outra decisão interrompe a execução para que o item seja revisto antes de gravar.
        if dec != "b3_series":
            raise ValueError(f"{iid}: decisão {dec} fora do previsto; revisar o item antes de gravar")
        # ---------------------------------------------------------------- valores
        ent, sai = w["b3_entry_adjusted"], w["b3_exit_adjusted"]
        linha = dict(entry_adjusted=ent, exit_adjusted=sai, entry_volume=int(w["b3_entry_volume"]), exit_volume=int(w["b3_exit_volume"]),
                     entry_segment=int(w["b3_entry_segment"]), exit_segment=int(w["b3_exit_segment"]), **{"return": sai / ent - 1})
        proposto = linha["return"]
        metodo = "série B3 oficial (COTAHIST + proventos da B3, reinvestidos no ex) no calendário da formação"
        # Autoconferência: fechamentos oficiais das pontas e proventos do aviso reinvestidos no ex (fator P/(P - D)).
        e0, e1 = cotahist(w["entrada_cotahist_ticker"], w["entry"]), cotahist(w["saida_cotahist_ticker"], w["exit"])
        if abs(e0["close_per_unit"] - w["entrada_cotahist_fechamento"]) > 1e-9 or abs(e1["close_per_unit"] - w["saida_cotahist_fechamento"]) > 1e-9:
            raise ValueError(f"{iid}: fechamento da série nas pontas diferente da COTAHIST")
        fator_prov = 1.0
        for c in conf:
            fator_prov *= c["fechamento_pre_ex"] / (c["fechamento_pre_ex"] - c["valor_aviso"])
        auto = e1["close_per_unit"] / e0["close_per_unit"] * fator_prov - 1
        if abs(auto - proposto) > 1e-9:
            raise ValueError(f"{iid}: série B3 diferente da autoconferência ({auto} contra {proposto})")
        # Sensibilidade de convenção (não é a correção): documental do E03b, provento somado à saída sem reinvestimento.
        conv_doc = (e1["close_per_unit"] + sum(c["valor_aviso"] for c in conf)) / e0["close_per_unit"] - 1
        # Auditoria independente: diferença B3 - Yahoo informada
        aud = casos.get((fd, w["ticker"]))
        aud_txt = aud["motivo"] if aud else None
        if cid == "BR_CVM_002461":
            t = tres[fd]
            aud_txt = f"CLSC4_tres_candidatos.json: Yahoo {t['yahoo_pct']:.6f}%, B3 {t['b3_pct']:.6f}%, diferença {t['difference_pp']:.6f} pp"
            if abs(t["b3_pct"] / 100 - w["b3_return"]) > 1e-9 or abs(t["yahoo_pct"] / 100 - w["yahoo_return"]) > 1e-9:
                raise ValueError(f"{iid}: retornos diferentes dos da auditoria independente")
        # ---------------------------------------------------------------- documentos
        docs = sorted({p for x in it["proventos"] + it["proventos_fora"] for p in x[3]} | set(it["documentos_extra"]), key=int)
        for p in docs:
            if p not in fontes:
                raise ValueError(f"documento {p} sem registro em fontes.json")
            if hashlib.sha256((PASTA / fontes[p]["arquivo"]).read_bytes()).hexdigest() != fontes[p]["sha256"]:
                raise ValueError(f"documento {p} com sha256 diferente do registrado")
        trechos = conferir_trechos(it["chave"], fontes)
        primarios = [x[3][0] for x in it["proventos"] + it["proventos_fora"]]
        disp = max(fontes[p]["data_disponibilidade"] for p in primarios)
        disp_nota = ""
        if it["proventos_fora"] and not it["proventos"]:
            disp_nota = (f" (o edital de {fontes['415379']['data_disponibilidade']}, IPE 415379, já punha a AGO, e portanto o ex, depois da saída; "
                         f"o retorno é o dos fechamentos oficiais, conhecido na saída)")
        # ---------------------------------------------------------------- textos
        doc_txt = "; ".join(f"protocolo {p} ({DESC_DOC[p]}; entrega {fontes[p]['data_disponibilidade']}, {fontes[p]['arquivo']}, sha256 "
                            f"{fontes[p]['sha256'][:16]}…)" for p in docs)
        conf_txt = " | ".join(f"{c['data_ex']} (pregão {c['pregao_b3']}): aviso R$ {br(c['valor_aviso'], 9)}; série B3 R$ {br(c['valor_b3'], 9)} "
                              f"(dif/pré-ex {c['dif_b3']:.1e}); Yahoo R$ {br(c['valor_yahoo'], 6)} (dif/pré-ex {c['dif_yahoo']:.1e})" for c in conf)
        fat_txt = " | ".join(f"{x['pregao']}: fator {x['fator']:.6f}, equivale a R$ {br(x['provento_equivalente'], 6)} sobre a véspera R$ {br(x['vespera'], 2)}"
                             + (f" = provento documentado de ex {x['mesmo_provento_documentado_fora_da_janela'][0]['data_ex']} (dif/pré-ex "
                                f"{x['mesmo_provento_documentado_fora_da_janela'][0]['dif_pre_ex']:.1e})" if x["mesmo_provento_documentado_fora_da_janela"] else "")
                             for x in fat_sem_evento)
        mec_txt = (f"Regra da v9: {mec} (leitura estrita {w['decisao_leitura_estrita']}); dias {w['dias_atribuidos'] or 'nenhum'}; apoio {w['teste_b'] or '-'}; "
                   f"movimento bruto {w['teste_c'] or '-'}.")
        pontas_txt = (f"Pontas (COTAHIST oficial × Yahoo reescalado por k = {w['k_mediano']:.6g}; limite {br(100 * w['limite_pontas'], 2)}%): entrada "
                      f"{w['entry']} R$ {br(w['entrada_cotahist_fechamento'], 4)} ({w['entrada_cotahist_quantidade']} ações) × R$ "
                      f"{br(w['entrada_yahoo_reescalado'], 4)} (volume Yahoo {w['entrada_yahoo_volume']}), desvio {br(100 * w['entrada_desvio_log'], 2)}%"
                      f"{', incompatível' if w['entrada_incompativel'] else ''}; saída {w['exit']} R$ {br(w['saida_cotahist_fechamento'], 4)} "
                      f"({w['saida_cotahist_quantidade']} ações) × R$ {br(w['saida_yahoo_reescalado'], 4)} (volume Yahoo {w['saida_yahoo_volume']}), desvio "
                      f"{br(100 * w['saida_desvio_log'], 2)}%{', incompatível' if w['saida_incompativel'] else ''}.")
        evidencia = (f"E16b {iid}, {w['ticker']} {fd}, janela {w['entry']} a {w['exit']}: {it['achado']}"
                     + (f" Proventos pelo aviso: {conf_txt}." if conf else "")
                     + (" Proventos documentados de ex fora da janela: " + " | ".join(f"{x['data_ex']} R$ {br(x['valor_aviso'], 9)} ({x['posicao']})" for x in fora) + "." if fora else "")
                     + (f" Fatores de provento do Yahoo na janela sem evento documentado no pregão: {fat_txt}." if fat_sem_evento else "")
                     + f" {mec_txt} {pontas_txt} Documentos RAD/CVM: {doc_txt}. Base da decisão: {base}. Retorno Yahoo {pct(w['yahoo_return'])}; série B3 "
                     f"{pct(w['b3_return'])}; proposto {pct(proposto)} ({metodo}). Retorno conhecido na saída ({w['exit']}); evidência disponível em {disp}{disp_nota}.")
        linhas.append(dict(company_id=cid, formation_date=fd, entry=str(w["entry"]), exit=str(w["exit"]), evidence=evidencia,
                           provider_symbol=w["provider_symbol"], correction_type=dec, **linha))
        motivo = {
            "BR_CVM_004820|2013-12-31": "O Yahoo da BRKM3 aplica em 27/03/2014 o dividendo de 2013 (R$ 0,606188802), cujo ex documentado é 10/04/2014, "
                                        "depois da saída (AGO adiada de 26/03 para 09/04/2014). Sem provento na janela: a série B3 (fechamentos "
                                        "oficiais) é o retorno.",
            "BR_CVM_004820|2014-03-31": "Dividendo de R$ 0,606188802 com ex em 10/04/2014 dentro da janela (aviso e ata da AGO de 09/04/2014). A série "
                                        "B3 confere; o Yahoo da BRKM3 o pôs em 27/03/2014, antes da entrada, e o omite na janela.",
            "BR_CVM_002461|2013-09-30": "JCP único de R$ 1,32440517 por PN, detentores em 30/12/2013, ex a partir de 31/12/2013 (primeiro pregão ex em "
                                        "02/01/2014, a saída): entra na janela. A série B3 confere; o Yahoo aplica o dobro (R$ 2,6488).",
        }[iid]
        documento = "; ".join(f"RAD/CVM IPE {p} ({DESC_DOC[p]})" for p in docs)
        decisoes.append(dict(company_id=cid, formation_date=fd, ticker=w["ticker"], retorno_yahoo=w["yahoo_return"], retorno_b3=w["b3_return"],
                             retorno_proposto=proposto, diferenca_pp=(w["b3_return"] - w["yahoo_return"]) * 100, causa=causa, decisao=dec,
                             rotulo_sugerido=ROTULO[dec], documento=documento, motivo=motivo))
        itens_json.append(dict(
            id=iid, company_id=cid, data_formacao=fd, ticker=w["ticker"], provider_symbol=w["provider_symbol"], janela=[str(w["entry"]), str(w["exit"])],
            causa=causa, decisao=dec, rotulo_sugerido=ROTULO[dec], alerta_v11=w["alerta_v11"], achado=it["achado"], motivo=motivo,
            valor_original=w["yahoo_return"], valor_proposto=proposto, retorno_serie_b3=w["b3_return"],
            diferenca_b3_yahoo_pp=(w["b3_return"] - w["yahoo_return"]) * 100, decisao_mecanica_v9=mec,
            decisao_leitura_estrita_v9=w["decisao_leitura_estrita"], base_decisao=base, data_disponibilidade_evidencia=disp,
            evidencias=dict(
                auditoria_independente=aud_txt,
                dias_componentes=[dict(dia=str(r["dia"]), componente=r["componente"], valor_log=r["valor_log"], apoio=r["apoio"],
                                       teste_bruto=r["teste_bruto"], veredito=r["veredito"], veredito_leitura_estrita=r["veredito_leitura_estrita"],
                                       texto=f"{r['apoio_texto']}; {r['teste_texto']}", eventos_b3=r["eventos_b3"], cotahist=r["cotahist_texto"])
                                  for r in termos.iter_rows(named=True)],
                pontas={k: (str(w[k]) if isinstance(w[k], date) else w[k]) for k in J.columns
                        if k.startswith(("entrada_", "saida_")) or k in ("k_mediano", "limite_pontas", "ruido_pontas_p95", "gap_pontas_log",
                                                                         "residuo_alem_pontas_log", "yahoo_volume_nulo_na_janela")},
                pontas_compativeis=not erro_ponta,
                proventos_na_janela=conf, proventos_serie_b3_sem_aviso=sobra, eventos_acoes_serie_b3=acoes_b3,
                proventos_documentados_fora_da_janela=fora, fatores_yahoo_na_janela=fat_dentro, fatores_yahoo_sem_evento_na_janela=fat_sem_evento,
                serie_b3_confere=b3_ok, yahoo_confere=y_ok,
                cotahist_pontas=dict(entrada=dict(ticker=e0["ticker"], data=str(w["entry"]), fechamento=e0["close_per_unit"], quantidade=int(e0["quantity"]),
                                                  arquivo=e0["source_file"], linha=int(e0["source_line"])),
                                     saida=dict(ticker=e1["ticker"], data=str(w["exit"]), fechamento=e1["close_per_unit"], quantidade=int(e1["quantity"]),
                                                arquivo=e1["source_file"], linha=int(e1["source_line"]))),
                autoconferencia_b3=auto,
                sensibilidade_convencao_documental=dict(
                    retorno=conv_doc, diferenca_para_proposto_pp=(conv_doc - proposto) * 100,
                    nota="convenção documental do E03b (provento somado à saída, sem reinvestimento); não é a correção: b3_series segue a "
                         "convenção da série B3 e do Yahoo (reinveste no ex), a mesma das demais janelas da base"),
                documentos=[dict(protocolo=p, descricao_curta=DESC_DOC[p], arquivo=fontes[p]["arquivo"], sha256=fontes[p]["sha256"],
                                 data_entrega=fontes[p]["data_disponibilidade"], url=fontes[p]["url"], descricao=fontes[p]["descricao"]) for p in docs],
                trechos_conferidos=trechos,
                texto=evidencia)))
    # ---------------------------------------------------------------- saídas
    c = pl.DataFrame(linhas, schema={"company_id": pl.String, "formation_date": pl.String, "entry": pl.String, "exit": pl.String,
                                     "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64, "entry_volume": pl.Int64, "exit_volume": pl.Int64,
                                     "entry_segment": pl.Int64, "exit_segment": pl.Int64, "evidence": pl.String, "return": pl.Float64,
                                     "provider_symbol": pl.String, "correction_type": pl.String}).select(COLUNAS).sort("formation_date", "company_id")
    modelo = pl.read_csv(ROOT / "data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/correcoes.csv", n_rows=1)
    if modelo.columns != c.columns:
        raise ValueError("colunas de correcoes.csv diferentes das do E03b")
    c.write_csv(PASTA / "correcoes.csv")
    c.with_columns(pl.col("formation_date").str.to_date(), pl.col("entry").str.to_date(), pl.col("exit").str.to_date()).write_parquet(PASTA / "correcoes.parquet")
    dd = pl.DataFrame(decisoes, infer_schema_length=None).select(COLUNAS_DECISOES).sort("formation_date", "company_id")
    dd.write_csv(PASTA / "decisoes.csv")
    # ---------------------------------------------------------------- conferência na formação
    returns = pl.read_parquet(FORMATION / "retornos_formacao.parquet")
    conferencia = {}
    for nome, arq in [("csv", PASTA / "correcoes.csv"), ("parquet", PASTA / "correcoes.parquet")]:
        loaded = load_return_corrections(arq)
        applied = apply_return_corrections(returns, loaded, strict=True)
        hit = applied.join(loaded.select(KEY + ["correction_type", "provider_symbol", pl.col("return").alias("_proposto")]), on=KEY, how="inner")
        resto = applied.join(loaded.select(KEY), on=KEY, how="anti").join(returns.select(KEY + [pl.col("return_yahoo_adj").alias("_antes")]), on=KEY)
        conferencia[nome] = {
            "linhas": loaded.height, "aplicadas": int(hit["return_correction_type"].is_not_null().sum()),
            "por_tipo": dict(hit.group_by("return_correction_type").len().sort("return_correction_type").iter_rows()),
            "provider_symbol_igual_ao_da_janela": bool((hit["provider_symbol"] == hit["provider_symbol_right"]).all()) if "provider_symbol_right" in hit.columns else None,
            "retorno_igual_ao_proposto": bool((hit["return_yahoo_adj"] - hit["_proposto"]).abs().max() <= 1e-12),
            "original_igual_ao_yahoo": bool(hit.join(returns.select(KEY + [pl.col("return_yahoo_adj").alias("_y")]), on=KEY)
                                            .select(((pl.col("return_original") - pl.col("_y")).abs() <= 1e-15).all()).item()),
            "status_observed": bool((hit["return_status"] == "observed").all()),
            "negociadas_nas_pontas": bool((hit["entry_traded"] & hit["exit_traded"]).all()),
            "demais_inalteradas": bool(resto.select(((pl.col("return_yahoo_adj") == pl.col("_antes"))
                                                     | (pl.col("return_yahoo_adj").is_null() & pl.col("_antes").is_null())).all()).item())}
    # provider_symbol da correção = o da janela na formação
    simb = load_return_corrections(PASTA / "correcoes.csv").join(returns.filter(pl.col("horizon_months") == 3).select(KEY + [pl.col("provider_symbol").alias("_f")]),
                                                                 on=KEY, how="left")
    conferencia["provider_symbol_igual_ao_da_formacao"] = bool((simb["provider_symbol"] == simb["_f"]).all())
    v11 = pl.read_parquet(CORRECOES_V11)
    nossas = pl.read_parquet(PASTA / "correcoes.parquet")
    sobrepostas = v11.join(nossas.select(KEY), on=KEY, how="semi").height
    juntas = pl.concat([v11.select(COLUNAS), nossas.select(COLUNAS).with_columns(pl.col("entry_volume", "exit_volume").cast(pl.Float64))], how="vertical_relaxed")
    applied_all = apply_return_corrections(returns, juntas, strict=True)
    conferencia["junto_com_correcoes_v11"] = {"linhas_v11": v11.height, "linhas_e16b": nossas.height, "chaves_sobrepostas": sobrepostas,
                                              "aplicadas": int(applied_all["return_correction_type"].is_not_null().sum())}
    outros = {}
    for arq in OUTROS_V11_1:
        if arq.exists():
            o = pl.read_csv(arq, infer_schema_length=0).select(KEY)
            outros[arq.parent.name] = nossas.with_columns(pl.col("formation_date").cast(pl.String)).join(o, on=KEY, how="semi").height
    conferencia["chaves_sobrepostas_outros_temas_v11_1"] = outros
    ok = (all(v["retorno_igual_ao_proposto"] and v["original_igual_ao_yahoo"] and v["status_observed"] and v["negociadas_nas_pontas"]
              and v["demais_inalteradas"] and v["aplicadas"] == v["linhas"] for k, v in conferencia.items() if k in ("csv", "parquet"))
          and conferencia["provider_symbol_igual_ao_da_formacao"] and not sobrepostas and not any(outros.values())
          and conferencia["junto_com_correcoes_v11"]["aplicadas"] == v11.height + nossas.height)
    if not ok:
        raise ValueError("correções reprovadas na conferência: " + json.dumps(conferencia, ensure_ascii=False, default=str))
    (TMP / "conferencia_formacao.json").write_text(json.dumps(conferencia, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    # BRKM5 (papel de onde veio o rótulo herdado): fator do Yahoo no mesmo período, só descritivo
    brkm5 = fatores_yahoo("BRKM5.SA", "2014-01-02", "2014-06-30")
    resumo = {"janelas": dd.height, "por_decisao": dict(dd.group_by("decisao").len().sort("decisao").iter_rows()),
              "por_causa": dict(dd.group_by("causa").len().sort("causa").iter_rows()),
              "por_decisao_mecanica_v9": dict(J.group_by("decisao").len().sort("decisao").iter_rows()),
              "correcoes": c.height, "correcoes_por_tipo": dict(c.group_by("correction_type").len().sort("correction_type").iter_rows())}
    resultado = {
        "tema": "E16b", "titulo": "Janelas de retorno de 3 meses refeitas ou que entram na v11.1 com divergência Yahoo × série B3 acima de 1 pp",
        "data": str(date.today()), "pasta": REL,
        "insumo": ("três janelas: BRKM3 2013-12-31 e 2014-03-31 (alerta 'concordante' herdado da BRKM5 depois da troca de papel do E14; "
                   "auditoria independente, mercado/CASOS.csv) e CLSC4 2013-09-30 (entra com a sucessão CLSC6 -> CLSC4 do E19; "
                   "mercado/CLSC4_tres_candidatos.json)"),
        "criterios": {
            "base": "os do E16 da v11 (data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes), sem regra nova",
            "regra_v9": "diagnosticar.py: cópia do diagnosticar.py do E16 (regra da v9 e conferência das pontas), só com as três janelas",
            "proventos": ("E03/E03b/E04: valor do aviso por ação na data ex; |D_aviso - D_fonte| / pré-ex <= 1e-4; b3_series se a série confere com "
                          "todos os eventos da janela; manter se só o Yahoo confere; documental se nenhuma confere. Fator do Yahoo na janela sem "
                          "provento documentado no pregão: a fonte Yahoo não confere (precedente E16-13)"),
            "data_ex_na_saida": ("E03b: o fechamento de saída já é ex e o detentor na data com recebe o provento, que entra na janela; b3_series "
                                 "reinveste no ex (LEVE3 2012-09-30, MOVI3 2019-06-30, CLSC4 2021-12-31); documental soma à saída"),
            "fechamento": "sem fonte primária ou com evidência ambígua: suspender se o erro do Yahoo é evidente; manter com alerta se não há erro identificado"},
        "resumo": resumo, "itens": itens_json, "conferencia_formacao": conferencia,
        "alertas_sugeridos": {r["id"]: r["rotulo_sugerido"] for r in itens_json},
        "comparacao_brkm5_yahoo": {"fatores_yahoo_BRKM5.SA_2014-01-02_a_2014-06-30": brkm5,
                                   "nota": "a BRKM5 do Yahoo tem o dividendo em 10/04/2014 (a data do aviso); a BRKM3 do Yahoo, em 27/03/2014"},
        "pendencias": [
            "Verificação independente: como no E16, falta a verificação adversarial (verificacao.json) exigida por montar_correcoes_v11_1.py.",
            "As três decisões repousam em documento (aviso e ata); a regra da v9 fica divergente_inconclusivo nas três (na BRKM3 2014-03-31 a "
            "leitura estrita dá corrigir_para_b3), como nos proventos do E16 (E16-02, 03, 04, 06), e as pontas conferem nas três.",
            "CLSC4 2013-09-30: com a convenção documental do E03b (JCP somado à saída sem reinvestimento) o retorno seria "
            f"{pct(itens_json[-1]['evidencias']['sensibilidade_convencao_documental']['retorno'])}; a correção usa a convenção da série B3 "
            "(reinvestimento no ex), como as janelas b3_series do E03b com ex na saída.",
            "BRKM3: o Yahoo da BRKM3 tem a barra de 09/04/2014 no preço ex teórico (R$ 12,71 contra R$ 13,32); nenhuma janela da formação v11 tem "
            "ponta nesse pregão. Outras janelas da BRKM3 fora destas duas não foram revistas aqui.",
            "Formação v11.1: a conferência rodou na formação v11 sem correções, como pedido; montar_correcoes_v11_1.py exige a janela na "
            "formação v11.1 sem correções com o mesmo provider_symbol (BRKM3.SA e CLSC4.SA). Reconferir quando ela existir (a sucessão "
            "CLSC6 -> CLSC4 do E19 é de 2012 e não deve mudar o papel da janela de 30/09/2013).",
            "CLSC4: o Yahoo aplica o dobro do JCP de 02/01/2014; a janela seguinte (2013-12-31, entrada em 02/01/2014) não é afetada, porque o fator "
            "fica na entrada (auditoria: Yahoo 3,1895% = B3 3,1895%)."],
        "arquivos": ["listar_ipe.py", "baixar_documentos.py", "diagnosticar.py", "decidir.py", "decisoes.csv", "correcoes.csv", "correcoes.parquet",
                     "fontes.json", "fontes/", "textos/", "ipe_candidatos.csv", "ipe_indices.json", "tmp/", "resultado.json", "manifest.json", "LEIA_ME.md"]}
    (PASTA / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    entradas = [FORMATION / "retornos_formacao.parquet", FORMATION / "painel_formacao.parquet", FORMATION / "calendario.parquet", CORRECOES_V11, YAHOO,
                SERIE_B3, ROOT / "data/audits/revisao_v11_20261004/alertas/alertas_janela_v11.parquet", AUDITORIA / "CASOS.csv",
                AUDITORIA / "CLSC4_tres_candidatos.json"] + [p for p in OUTROS_V11_1 if p.exists()]
    manifest = {"executado_em": str(date.today()),
                "entradas": {str(p.relative_to(ROOT)).replace("\\", "/"): sha(p) for p in entradas},
                "codigo": {p.name: sha(p) for p in [PASTA / "listar_ipe.py", PASTA / "baixar_documentos.py", PASTA / "diagnosticar.py", PASTA / "decidir.py",
                                                    ROOT / "marketdata/services/formation_panel.py", ROOT / "marketdata/services/b3_total_return.py"]},
                "saidas": {p.name: sha(p) for p in [PASTA / "decisoes.csv", PASTA / "correcoes.csv", PASTA / "correcoes.parquet", PASTA / "resultado.json",
                                                    TMP / "janelas.parquet", TMP / "termos.parquet", TMP / "dias.parquet", TMP / "conferencia_formacao.json"]},
                "fontes": {f["arquivo"]: f["sha256"] for f in json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))}}
    (PASTA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with pl.Config(tbl_rows=10, tbl_width_chars=250, fmt_str_lengths=40):
        print(dd.select("company_id", "formation_date", "ticker", "retorno_yahoo", "retorno_b3", "retorno_proposto", "diferenca_pp", "causa", "decisao",
                        "rotulo_sugerido"))
    print(json.dumps(resumo, ensure_ascii=False))
    print(json.dumps(conferencia, ensure_ascii=False, default=str))
    for r in itens_json:
        print(r["id"], "fatores sem evento:", r["evidencias"]["fatores_yahoo_sem_evento_na_janela"], "| sens. documental:",
              r["evidencias"]["sensibilidade_convencao_documental"]["retorno"])
    print("BRKM5:", brkm5)


if __name__ == "__main__":
    main()
