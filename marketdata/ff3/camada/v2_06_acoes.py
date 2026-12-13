"""v2_06 (v1, etapa 4, para o universo v2): quantidade diária de ações emitidas, em tesouraria e em circulação, por companhia e espécie (ON, PN),
e divisão das PN por classe (PNA, PNB, ...). Quantidades sempre na base de ações da própria data.

Âncoras (quantidade conhecida numa data):
- ITR/DFP composição do capital (2020-2026), na data de referência do trimestre;
- FRE 17.1, posição de cada ano, na data de entrega (a data de aprovação do FRE às vezes não acompanha a quantidade),
  usada antes do primeiro ITR/DFP da companhia (ou sempre, sem ITR/DFP).
Entre âncoras, a quantidade anda com os eventos (razão na data ex) e com os aumentos de capital do FRE 17.2 (na data
de emissão). Em cada âncora, a diferença para a quantidade projetada fica registrada (conferencia_ancoras):
- se equivale à razão de um evento a até 120 dias, é defasagem de base da âncora: a série não é reiniciada;
- se o ITR/DFP difere por um fator ~1000, foi informado em milhares: corrigido e marcado;
- nos demais casos, a série passa a usar a âncora (mudança de capital não datada).
Antes da primeira âncora, a série é reconstruída para trás desfazendo eventos e aumentos.
Tesouraria: ITR/DFP (2020+) e FRE 19 (quantidade final de cada exercício social); entre âncoras anda com os eventos.
Saídas (dados/): acoes_diarias.parquet, classes_pn.parquet, conferencia_ancoras.parquet, conferencia_b3_atual.parquet
"""
import json
import math
from datetime import date, timedelta

import polars as pl

from comum import DADOS, EVENTOS_B, EVENTOS_NOVOS, registrar

EVENTOS = EVENTOS_B + [EVENTOS_NOVOS]

PRIOR = {"Capital Integralizado": 0, "Capital Emitido": 1, "Capital Subscrito": 2}
TOL = 0.005          # |log| abaixo disso: âncora confere com a projeção
TOL_EVENTO = 0.02    # diferença explicada pela razão de um evento próximo
JANELA_EV = 120


def num(c):
    return pl.col(c).cast(pl.Float64, strict=False)


def ancoras_itr():
    c = pl.read_parquet(DADOS / "cvm_composicao.parquet")
    return pl.concat([
        c.select("company_id", pl.col("data_ref").alias("data"), pl.lit("ON").alias("especie"),
                 num("QT_ACAO_ORDIN_CAP_INTEGR").alias("emitidas"), num("QT_ACAO_ORDIN_TESOURO").alias("tesouraria"),
                 pl.lit("ITR/DFP").alias("fonte")),
        c.select("company_id", pl.col("data_ref").alias("data"), pl.lit("PN").alias("especie"),
                 num("QT_ACAO_PREF_CAP_INTEGR").alias("emitidas"), num("QT_ACAO_PREF_TESOURO").alias("tesouraria"),
                 pl.lit("ITR/DFP").alias("fonte"))])


def snapshots_fre():
    f = pl.read_parquet(DADOS / "fre_capital.parquet").filter(pl.col("Tipo_Capital").is_in(list(PRIOR)))
    f = (f.with_columns(pl.col("Tipo_Capital").replace_strict(PRIOR).alias("_p"),
                        pl.col("Data_Autorizacao_Aprovacao").str.to_date(strict=False).alias("aprov"),
                        pl.col("data_entrega").str.to_date(strict=False).alias("entrega"))
         .filter(pl.col("entrega").is_not_null())
         .sort(pl.all()).sort("company_id", "ano_fre", "_p", "aprov", descending=[False, False, False, True], maintain_order=True)
         .unique(["company_id", "ano_fre"], keep="first", maintain_order=True))
    # Checagem interna do FRE: total de ações implícito na distribuição do capital (ações em circulação no mercado /
    # percentual). Posição do 17.1 que difere disso por mais de e^2 (~7x) tem erro de escala: não vira âncora.
    d = pl.read_parquet(DADOS / "fre_distribuicao.parquet").select(
        "company_id", "ano_fre", (num("Quantidade_Total_Acoes_Circulacao") / (num("Percentual_Total_Acoes_Circulacao") / 100)).alias("total_implicito")) \
        .sort(pl.all()).unique(["company_id", "ano_fre"], keep="first", maintain_order=True)
    f = f.join(d, on=["company_id", "ano_fre"], how="left").with_columns(
        (num("Quantidade_Total_Acoes") / pl.col("total_implicito")).log().alias("dif_log_distribuicao"))
    ruins = f.filter(pl.col("dif_log_distribuicao").abs() > 2)
    ruins.select("company_id", "ano_fre", "entrega", "Quantidade_Total_Acoes", "total_implicito", "dif_log_distribuicao") \
        .write_parquet(DADOS / "fre_posicoes_descartadas.parquet")
    print("posições FRE descartadas (escala inconsistente com a distribuição do capital):", ruins.height)
    return f.filter(~(pl.col("dif_log_distribuicao").abs() > 2).fill_null(False))


def ancoras_fre(snap):
    return pl.concat([
        snap.select("company_id", pl.col("entrega").alias("data"), pl.lit("ON").alias("especie"),
                    num("Quantidade_Acoes_Ordinarias").alias("emitidas"), pl.lit(None, pl.Float64).alias("tesouraria"),
                    pl.lit("FRE").alias("fonte")),
        snap.select("company_id", pl.col("entrega").alias("data"), pl.lit("PN").alias("especie"),
                    num("Quantidade_Acoes_Preferenciais").alias("emitidas"), pl.lit(None, pl.Float64).alias("tesouraria"),
                    pl.lit("FRE").alias("fonte"))])


def aumentos():
    a = pl.read_parquet(DADOS / "fre_aumento.parquet").filter(pl.col("Tipo_Subscricao") != "Sem emissão de ações")
    a = a.with_columns(pl.coalesce(pl.col("Data_Emissao").str.to_date(strict=False),
                                   pl.col("Data_Deliberacao").str.to_date(strict=False)).alias("data"))
    a = a.unique(["company_id", "data", "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais"])
    a = pl.concat([a.select("company_id", "data", pl.lit("ON").alias("especie"), num("Quantidade_Acoes_Ordinarias").alias("delta")),
                   a.select("company_id", "data", pl.lit("PN").alias("especie"), num("Quantidade_Acoes_Preferenciais").alias("delta"))]) \
        .filter(pl.col("delta") > 0, pl.col("data").is_not_null())
    # o mesmo aumento aparece em FREs seguidos com datas diferentes (deliberação, emissão, homologação):
    # mesma quantidade em até 400 dias conta uma vez (a data mais antiga)
    a = (a.sort("company_id", "especie", "delta", "data")
         .with_columns(((pl.col("data").diff().over("company_id", "especie", "delta").dt.total_days().fill_null(9999)) > 400)
                       .cum_sum().over("company_id", "especie", "delta").alias("_g"))
         .unique(["company_id", "especie", "delta", "_g"], keep="first", maintain_order=True).drop("_g"))
    return a.sort("company_id", "especie", "data")


def tesouraria_fre():
    t = pl.read_parquet(DADOS / "fre_tesouraria.parquet").filter(pl.col("Valor_Mobiliario") == "Ações")
    t = t.with_columns(pl.col("Data_Fim_Exercicio_Social").str.to_date(strict=False).alias("data"),
                       pl.when(pl.col("Especie_Acao") == "Ordinária").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("especie"),
                       num("Quantidade_Final").alias("q"))
    # a mesma posição aparece nos FRE de três anos: fica a do FRE mais recente
    t = t.sort("ano_fre").group_by("company_id", "especie", "data", "Tipo_Classe_Acao_Preferencial", "Descricao_Valor_Mobiliario") \
        .agg(pl.col("q").last())
    return t.group_by("company_id", "especie", "data").agg(pl.col("q").sum().alias("tesouraria")).filter(pl.col("data").is_not_null())


def eventos_especie():
    ev = pl.read_parquet(DADOS / "eventos.parquet").filter(pl.col("status").is_in(["ok", "ex_por_salto_de_preco"]),
                                                            pl.col("classe") != "UNT", pl.col("classe").is_not_null())
    ev = ev.with_columns(pl.when(pl.col("classe") == "ON").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("especie"))
    # PNA e PNB com a mesma razão na mesma data são um evento da espécie PN
    return ev.select("company_id", "especie", "data_ex", "razao", "label", "fonte").sort(pl.all()).unique(["company_id", "especie", "data_ex", "razao"], keep="first", maintain_order=True)


def salto_compativel(barras, d_ini, d_fim, resid):
    """Pregão em (d_ini, d_fim] do ticker principal cujo salto de preço compensa a mudança de quantidade
    (log retorno ~ -resid, erro < 0,10). Devolve a data ou None."""
    melhor, err_min = None, 0.10
    for d, lr in barras:
        if d_ini < d <= d_fim and lr is not None:
            err = abs(lr + resid)
            if err < err_min:
                melhor, err_min = d, err
    return melhor


def serie(ancs, evs, incs, t0, t1, barras=()):
    """Passos (data_inicio, quantidade), conferência das âncoras e eventos inferidos para uma companhia/espécie.

    Âncora com diferença grande (|log| > 0,2) e sem evento conhecido: se houver salto de preço compensatório entre a
    âncora anterior e esta, é um evento não registrado (inferido, na data do salto); se a diferença for potência de 10
    sem salto, é erro de escala da âncora (ignorada); senão, mudança de capital não datada."""
    itens = ([(d, 0, "ev", r, None) for d, r in evs] + [(d, 1, "inc", x, None) for d, x in incs]
             + [(d, 2, "anc", q, f) for d, q, f in ancs])
    itens.sort(key=lambda x: (x[0], x[1]))
    pos = [i for i, x in enumerate(itens) if x[2] == "anc"]
    passos, conf = [], []
    ev_datas = [(d, r) for d, r in evs]

    def explicado_por_evento(d, resid):
        for de, r in ev_datas:
            if abs((de - d).days) <= JANELA_EV and min(abs(resid - math.log(r)), abs(resid + math.log(r))) < TOL_EVENTO:
                return True
        return False

    primeiro = pos[0]
    d0, q = itens[primeiro][0], itens[primeiro][3]
    # Para trás: o estado em [d, limite) é qb; depois desfaz o item de d.
    qb = q
    ultima = None
    for d, _, k, v, _f in reversed(itens[:primeiro]):
        if d != ultima:  # vários itens na mesma data: vale o estado antes de desfazer qualquer um deles
            passos.append((d, qb))
            ultima = d
        if k == "ev":
            qb = qb / v
        elif k == "inc" and v < 0.6 * qb:  # aumento maior que 60% do capital não é desfeito (provável erro de escala)
            qb = qb - v
    passos.append((date(1900, 1, 1), qb))
    passos.append((d0, q))
    conf.append({"data": d0, "fonte": itens[primeiro][4], "ancora": q, "projetada": None, "dif_log": None,
                 "tratamento": "primeira_ancora"})
    inferidos = []
    d_ant = d0

    def confirmada_adiante(j, v):
        """Todas as âncoras seguintes (na base de eventos, inclusive a quantidade atual da B3) repetem o nível v?
        Então a mudança é persistente, não erro de escala da fonte. Sem âncora seguinte: não confirmada."""
        fator, alguma = 0.0, False
        for d2, _, k2, v2, _f2 in itens[j + 1:]:
            if k2 == "ev":
                fator += math.log(v2)
            elif k2 == "anc" and v2:
                if abs(math.log(v2 / v) - fator) >= 0.05:
                    return False
                alguma = True
        return alguma

    def isolada(j, q):
        """A âncora seguinte volta ao nível projetado q (na base de eventos)? Então a âncora j é um erro isolado."""
        fator = 0.0
        for d2, _, k2, v2, _f2 in itens[j + 1:]:
            if k2 == "ev":
                fator += math.log(v2)
            elif k2 == "anc" and v2:
                return abs(math.log(v2 / q) - fator) < 0.05
        return False

    def proxima_ancora(j):
        """Quantidade da próxima âncora trazida para a base da posição j (desfaz eventos entre elas)."""
        fator = 0.0
        for d2, _, k2, v2, _f2 in itens[j + 1:]:
            if k2 == "ev":
                fator += math.log(v2)
            elif k2 == "anc" and v2:
                return v2 / math.exp(fator)
        return None

    # Para frente
    for j, (d, _, k, v, f) in enumerate(itens[primeiro + 1:], start=primeiro + 1):
        if k == "ev":
            q = q * v
        elif k == "inc":
            # aumento que repete uma bonificação já aplicada como evento é ignorado; com âncora adiante, o aumento
            # só entra se aproximar a série dela
            alvo = proxima_ancora(j)
            if not explicado_por_evento(d, math.log((q + v) / q)) and (
                    alvo is None or abs(math.log(alvo / (q + v))) < abs(math.log(alvo / q))):
                q = q + v
        else:
            if v is None or v <= 0:
                continue
            proj, resid, trat = q, math.log(v / q), "confere"
            if abs(resid) > TOL:
                if f.startswith("ITR") and abs(abs(resid) - math.log(1000)) < 0.05:
                    v = v * (1000 if resid < 0 else 0.001)
                    trat = "itr_em_milhares_corrigido"
                    if abs(math.log(v / q)) > TOL:
                        q = v
                elif explicado_por_evento(d, resid):
                    trat = "defasagem_de_base_ignorada"
                elif abs(resid) > 0.2 and isolada(j, q):
                    trat = "ancora_isolada_ignorada"
                elif abs(resid) > 0.2 and (ds := salto_compativel(barras, d_ant, d, resid)) is not None \
                        and all(abs((de - ds).days) > 30 for de, _r in ev_datas):  # perto de evento conhecido não se infere outro
                    trat = "evento_inferido_por_salto"
                    inferidos.append((ds, math.exp(resid)))
                    q = v
                elif abs(resid) > 0.2 and abs(resid / math.log(10) - round(resid / math.log(10))) < 0.01 and not confirmada_adiante(j, v):
                    trat = "escala_suspeita_ignorada"
                else:
                    trat = "mudanca_de_capital_nao_datada"
                    q = v
            conf.append({"data": d, "fonte": f, "ancora": v, "projetada": proj, "dif_log": resid, "tratamento": trat})
            d_ant = d
        passos.append((d, q))
    return passos, conf, inferidos


def b3_atual():
    """Quantidade de ações emitidas hoje informada pela B3 (GetListedSupplementCompany, coletas do projeto e da v2, out/2026).
    Só vale a resposta de código cujo cadastro da B3 é do mesmo emissor (status ok); o código é ligado à empresa pelo universo v2."""
    codigo_empresa = dict(pl.read_parquet(DADOS / "tickers_v2.parquet").filter(pl.col("incluido")).select("codigo", "company_id").unique("codigo").iter_rows())
    b3 = []
    for d in EVENTOS:
        ok = set(pl.read_parquet(d / "emissores.parquet").filter(pl.col("status") == "ok")["code"].to_list())
        for arq in (d / "respostas").glob("supplement_*.json"):
            codigo = arq.stem.replace("supplement_", "")
            if codigo not in ok or codigo not in codigo_empresa:
                continue
            try:
                r = json.loads(arq.read_text("utf8"))[0]
            except Exception:
                continue
            n = lambda s: float(s.replace(".", "").replace(",", ".")) if s else None
            b3.append({"company_id": codigo_empresa[codigo], "codigo": codigo, "on_b3": n(r.get("numberCommonShares")),
                       "pn_b3": n(r.get("numberPreferredShares")), "coleta": date.fromtimestamp(arq.stat().st_mtime)})
    return pl.DataFrame(b3).sort(pl.all()).sort("codigo", maintain_order=True).unique("company_id", keep="last", maintain_order=True)


def fator_acumulado(evs):
    """log acumulado das razões dos eventos até cada data ex, por companhia/espécie (para mudar de base)."""
    return (evs.sort(pl.all()).sort("data_ex", maintain_order=True).with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum"))
            .select("company_id", "especie", pl.col("data_ex").alias("data"), "_cum").sort("data", maintain_order=True))


def com_cum(df, fator, nome):
    return df.sort("data").join_asof(fator, on="data", by=["company_id", "especie"], strategy="backward") \
        .with_columns(pl.col("_cum").fill_null(0).alias(nome)).drop("_cum")


def escala_itr(itr, fre, fator):
    """O ITR/DFP pede o número de ações em milhares e muitas companhias seguem isso; outras informam unidades.
    Cada âncora ITR/DFP é comparada com a posição do FRE mais próxima (na mesma base de eventos); a escala x1 ou
    x1000 que deixa a âncora mais perto do FRE é a adotada."""
    a = com_cum(itr.with_row_index("_i"), fator, "_cum_a")
    f = com_cum(fre.filter(pl.col("emitidas") > 0).select("company_id", "especie", pl.col("data").alias("data_f"), pl.col("emitidas").alias("q_f"))
                .rename({"data_f": "data"}), fator, "_cum_f").rename({"data": "data_f"})
    par = a.join(f, on=["company_id", "especie"], how="inner").with_columns((pl.col("data") - pl.col("data_f")).dt.total_days().abs().alias("_dd"))
    par = par.sort(pl.all()).sort("_dd", maintain_order=True).unique("_i", keep="first", maintain_order=True)
    par = par.with_columns((pl.col("q_f") * (pl.col("_cum_a") - pl.col("_cum_f")).exp()).alias("_ref")) \
        .with_columns(((pl.col("emitidas") * 1000 / pl.col("_ref")).log().abs() < (pl.col("emitidas") / pl.col("_ref")).log().abs()).alias("milhares"))
    a = a.join(par.select("_i", "milhares"), on="_i", how="left").with_columns(pl.col("milhares").fill_null(False))
    m = pl.when(pl.col("milhares")).then(1000.0).otherwise(1.0)
    return a.with_columns(pl.col("emitidas") * m, pl.col("tesouraria") * m,
                          pl.when(pl.col("milhares")).then(pl.lit("ITR/DFP_milhares")).otherwise(pl.col("fonte")).alias("fonte")) \
        .drop("_i", "_cum_a", "milhares").select(itr.columns)


def main():
    cal = pl.read_parquet(DADOS / "pregoes.parquet").select("data").unique().sort("data")
    t0, t1 = cal["data"].min(), cal["data"].max()
    snap = snapshots_fre()
    fre = ancoras_fre(snap)
    fator0 = fator_acumulado(eventos_especie())
    itr = escala_itr(ancoras_itr(), fre, fator0)
    print("âncoras ITR/DFP em milhares (x1000):", itr.filter(pl.col("fonte") == "ITR/DFP_milhares").height, "de", itr.height)
    # FRE só antes do primeiro ITR/DFP da companhia
    ini_itr = itr.group_by("company_id").agg(pl.col("data").min().alias("ini_itr"))
    fre = fre.join(ini_itr, on="company_id", how="left").filter(pl.col("ini_itr").is_null() | (pl.col("data") < pl.col("ini_itr"))).drop("ini_itr")
    # Âncora final: quantidade atual da B3, um dia depois do último pregão, para companhias negociadas no último mês.
    # Não muda nenhum dia da série; serve para inferir eventos recentes (salto de preço depois do último ITR) e para
    # confirmar ou não mudanças de nível das âncoras anteriores.
    ult_neg = pl.read_parquet(DADOS / "pregoes.parquet").group_by("company_id").agg(pl.col("data").max().alias("_u"))
    ativas = ult_neg.filter(pl.col("_u") >= t1 - timedelta(days=30)).select("company_id")
    b3a = b3_atual().join(ativas, on="company_id")
    b3_anc = pl.concat([b3a.select("company_id", pl.lit("ON").alias("especie"), pl.col("on_b3").alias("emitidas")),
                        b3a.select("company_id", pl.lit("PN").alias("especie"), pl.col("pn_b3").alias("emitidas"))]) \
        .filter(pl.col("emitidas") > 0).with_columns(pl.lit(t1 + timedelta(days=1)).alias("data"), pl.lit(None, pl.Float64).alias("tesouraria"),
                                                     pl.lit("B3_atual").alias("fonte")).select(itr.columns)
    anc = pl.concat([itr, fre, b3_anc]).filter(pl.col("emitidas").is_not_null()).sort(pl.all()).sort("company_id", "especie", "data", maintain_order=True)
    inc = aumentos()
    evs = eventos_especie()
    tes_fre = tesouraria_fre()

    # Ticker principal de cada companhia/espécie (mais negócios): saltos de preço para inferir eventos.
    p = pl.read_parquet(DADOS / "pregoes.parquet").filter(pl.col("classe") != "UNT").with_columns(
        pl.when(pl.col("classe") == "ON").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("especie"))
    principal = (p.group_by("company_id", "especie", "ticker").agg(pl.col("trades_count").sum())
                 .sort(pl.all()).sort("trades_count", descending=True, maintain_order=True).unique(["company_id", "especie"], keep="first", maintain_order=True))
    barras = (p.join(principal.select("company_id", "especie", "ticker"), on=["company_id", "especie", "ticker"])
              .sort("ticker", "data").with_columns((pl.col("close_per_unit") / pl.col("close_per_unit").shift().over("ticker")).log().alias("lr"))
              .select("company_id", "especie", "data", "lr").partition_by(["company_id", "especie"], as_dict=True))

    linhas, confs, infs = [], [], []
    for (cid, esp), g in anc.group_by(["company_id", "especie"], maintain_order=True):
        if g["emitidas"].max() <= 0:
            continue
        g = g.filter(pl.col("emitidas") > 0)
        e = evs.filter(pl.col("company_id") == cid, pl.col("especie") == esp)
        i = inc.filter(pl.col("company_id") == cid, pl.col("especie") == esp)
        ancs = list(zip(g["data"], g["emitidas"], g["fonte"]))
        b = barras.get((cid, esp))
        b = list(zip(b["data"], b["lr"])) if b is not None else []
        ev_l, inc_l = list(zip(e["data_ex"], e["razao"])), list(zip(i["data"], i["delta"]))
        passos, conf, inferidos = serie(ancs, ev_l, inc_l, t0, t1, b)
        if inferidos:  # refaz com os eventos inferidos na data do salto
            passos, conf, _ = serie(ancs, ev_l + inferidos, inc_l, t0, t1, b)
            infs.append(pl.DataFrame(inferidos, schema={"data_ex": pl.Date, "razao": pl.Float64}, orient="row")
                        .with_columns(pl.lit(cid).alias("company_id"), pl.lit(esp).alias("especie")))
        df = pl.DataFrame(passos, schema={"data": pl.Date, "emitidas": pl.Float64}, orient="row").with_columns(
            pl.lit(cid).alias("company_id"), pl.lit(esp).alias("especie"))
        linhas.append(df)
        confs.append(pl.DataFrame(conf, infer_schema_length=None).with_columns(pl.lit(cid).alias("company_id"), pl.lit(esp).alias("especie")))
    passos = pl.concat(linhas).sort("company_id", "especie", "data", maintain_order=True).unique(["company_id", "especie", "data"], keep="last", maintain_order=True)
    conf = pl.concat(confs, how="diagonal_relaxed")
    inferidos = pl.concat(infs) if infs else pl.DataFrame(schema={"data_ex": pl.Date, "razao": pl.Float64, "company_id": pl.String, "especie": pl.String})
    inferidos.write_parquet(DADOS / "eventos_inferidos.parquet")
    print("eventos inferidos por salto de preço:", inferidos.height)
    # A tesouraria também anda com os eventos inferidos
    evs = pl.concat([evs, inferidos.select("company_id", "especie", "data_ex", "razao", pl.lit("INFERIDO").alias("label"),
                                           pl.lit("salto_preco").alias("fonte"))], how="diagonal_relaxed")

    # Diário: última quantidade com data <= dia
    chaves = passos.select("company_id", "especie").unique()
    diario = chaves.join(cal, how="cross").sort("company_id", "especie", "data")
    diario = diario.join_asof(passos.sort("company_id", "especie", "data"), on="data", by=["company_id", "especie"], strategy="backward")

    # Tesouraria: âncoras ITR + FRE, andando com os eventos entre âncoras
    tanc = pl.concat([itr.select("company_id", "especie", "data", "tesouraria"), tes_fre.select("company_id", "especie", "data", "tesouraria")]) \
        .filter(pl.col("tesouraria").is_not_null()).sort("company_id", "especie", "data", maintain_order=True).unique(["company_id", "especie", "data"], keep="first", maintain_order=True)
    fator = (evs.sort(pl.all()).sort("data_ex", maintain_order=True).with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum"))
             .select("company_id", "especie", pl.col("data_ex").alias("data"), "_cum"))
    tanc = tanc.sort("data", maintain_order=True).join_asof(fator.sort("data", maintain_order=True), on="data", by=["company_id", "especie"], strategy="backward") \
        .with_columns(pl.col("_cum").fill_null(0).alias("_cum_anc"), pl.col("data").alias("data_tes")).drop("_cum")
    diario = diario.join_asof(fator.sort("data", maintain_order=True), on="data", by=["company_id", "especie"], strategy="backward") \
        .with_columns(pl.col("_cum").fill_null(0))
    diario = diario.join_asof(tanc.sort("data"), on="data", by=["company_id", "especie"], strategy="backward")
    diario = diario.with_columns(
        (pl.col("tesouraria") * (pl.col("_cum") - pl.col("_cum_anc")).exp()).alias("tesouraria"),
        pl.when(pl.col("tesouraria").is_null()).then(pl.lit("tesouraria_nao_informada")).otherwise(pl.lit("")).alias("marca_tesouraria"))
    # Tesouraria acima de metade das emitidas ou negativa é erro de preenchimento da fonte: desconsiderada, com marca.
    absurda = (pl.col("tesouraria") > 0.5 * pl.col("emitidas")) | (pl.col("tesouraria") < 0)
    diario = diario.with_columns(pl.when(absurda).then(pl.lit("tesouraria_inconsistente_desconsiderada")).otherwise(pl.col("marca_tesouraria")).alias("marca_tesouraria"),
                                 pl.when(absurda).then(None).otherwise(pl.col("tesouraria")).alias("tesouraria"))
    diario = diario.with_columns((pl.col("emitidas") - pl.col("tesouraria").fill_null(0)).alias("circulacao")) \
        .select("company_id", "especie", "data", "emitidas", "tesouraria", "circulacao", "data_tes", "marca_tesouraria")
    diario = diario.filter(pl.col("emitidas").is_not_null())
    diario.write_parquet(DADOS / "acoes_diarias.parquet")
    conf.write_parquet(DADOS / "conferencia_ancoras.parquet")

    # Classes PN (PNA, PNB, ...): proporção do FRE em cada posição anual, a partir da data de entrega.
    cls = pl.read_parquet(DADOS / "fre_capital_classe.parquet")
    cls = cls.join(snap.select("ID_Capital_Social", "entrega"), on="ID_Capital_Social", how="inner") \
        .with_columns(pl.col("Tipo_Classe_Acao_Preferencial").str.extract(r"Classe ([A-H])").alias("_l"), num("Quantidade_Acoes").alias("q")) \
        .filter(pl.col("_l").is_not_null(), pl.col("q") > 0)
    cls = cls.with_columns((pl.lit("PN") + pl.col("_l")).alias("classe")) \
        .group_by("company_id", "entrega", "classe").agg(pl.col("q").max()) \
        .with_columns((pl.col("q") / pl.col("q").sum().over("company_id", "entrega")).alias("proporcao")) \
        .rename({"entrega": "data"}).sort("company_id", "classe", "data")
    cls.write_parquet(DADOS / "classes_pn.parquet")

    # Conferência com a quantidade atual informada pela B3 (coletas do projeto, out/2026).
    b3 = b3_atual()
    ult =diario.sort("data").group_by("company_id", "especie").agg(pl.col("emitidas").last(), pl.col("data").last().alias("ultima_data"))
    ult = ult.sort("company_id", "especie").pivot(on="especie", index="company_id", values="emitidas").rename({"ON": "on_serie", "PN": "pn_serie"}, strict=False)
    cmp = b3.join(ult, on="company_id", how="inner").with_columns(
        (pl.col("on_serie") / pl.col("on_b3")).log().alias("dif_log_on"),
        (pl.col("pn_serie") / pl.col("pn_b3")).log().alias("dif_log_pn") if "pn_serie" in ult.columns else pl.lit(None).alias("dif_log_pn"))
    cmp.sort("company_id").write_parquet(DADOS / "conferencia_b3_atual.parquet")

    print("séries companhia/espécie:", chaves.height, "| linhas diárias:", diario.height)
    print(conf.group_by("fonte", "tratamento").len().sort("fonte", "tratamento"))
    ok = cmp.filter(pl.col("dif_log_on").is_not_null())
    print("conferência B3 atual (ON): companhias", ok.height, "| |dif|<1%:", (ok["dif_log_on"].abs() < 0.01).sum(),
          "| |dif|<5%:", (ok["dif_log_on"].abs() < 0.05).sum())
    registrar("v2_06_acoes", [DADOS / f for f in ("cvm_composicao.parquet", "fre_capital.parquet", "fre_aumento.parquet", "fre_tesouraria.parquet",
                                               "fre_capital_classe.parquet", "eventos.parquet")],
              [DADOS / "acoes_diarias.parquet", DADOS / "classes_pn.parquet", DADOS / "conferencia_ancoras.parquet",
               DADOS / "conferencia_b3_atual.parquet"])


if __name__ == "__main__":
    main()
