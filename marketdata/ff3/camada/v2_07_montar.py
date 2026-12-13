"""v2_07 (v1, etapa 5, universo v2): base diária por ticker (preços, volumes, preço ajustado, ações da classe, market cap), market cap mensal por
companhia, cadastro dos tickers e tabela de eventos aplicados.

Preço ajustado: preços históricos trazidos para a base de ações atual, dividindo o fechamento pelo produto das razões
(ações novas por antiga) dos eventos com data ex posterior ao pregão. Só eventos em ações (desdobramento, grupamento,
bonificação; da B3, do FRE ou inferidos por salto de preço); proventos em dinheiro não ajustam.
Ações da classe: circulação (emitidas - tesouraria) da espécie; PNA/PNB/... pela proporção do FRE. Units: vazio.
Market cap da classe no dia = fechamento sem ajuste x ações em circulação da classe (só em dias com negócio).
Saídas (dados/): base_diaria.parquet, mktcap_mensal.parquet, cadastro.parquet, eventos_aplicados.parquet
"""
from datetime import timedelta

import polars as pl

from comum import DADOS, V1, registrar

DIAS_PRECO_DEFASADO = 90  # na tabela mensal, preço mais antigo que isso não avalia a classe


def eventos_por_ticker(p):
    ev = pl.read_parquet(DADOS / "eventos.parquet").filter(pl.col("status").is_in(["ok", "ex_por_salto_de_preco"]))
    tick = p.select("company_id", "ticker", "isin", "classe").unique()
    # B3: pelo ISIN do evento
    b3 = ev.filter(pl.col("fonte") == "B3").join(tick.select("isin", "ticker"), on="isin", how="inner")
    # FRE: pela companhia e classe (PN agregado vale para PN, PNA, PNB...)
    # PN agregado vale para PN, PNA, PNB...; uma classe PNx do FRE vale para o ticker PNx e, se a companhia negocia uma
    # preferencial sem letra (PN), também para ele
    fre = ev.filter(pl.col("fonte") == "FRE").join(tick.rename({"classe": "classe_t"}).drop("isin"), on="company_id", how="inner") \
        .filter((pl.col("classe_t") == pl.col("classe")) | ((pl.col("classe") == "PN") & pl.col("classe_t").str.starts_with("PN"))
                | (pl.col("classe").str.starts_with("PN") & (pl.col("classe_t") == "PN"))) \
        .sort(pl.all()).unique(["ticker", "data_ex", "razao"], keep="first", maintain_order=True)
    # Unit acompanha evento do FRE que atinge ON e PN com a mesma razão e data, se a B3 não registrou evento da Unit
    ambos = ev.filter(pl.col("fonte") == "FRE").group_by("company_id", "data_ex", "razao", "label") \
        .agg(pl.col("classe").str.slice(0, 2).n_unique().alias("_n")).filter(pl.col("_n") >= 2)
    unt = ambos.join(tick.filter(pl.col("classe") == "UNT").select("company_id", "ticker"), on="company_id", how="inner")
    b3_unt = b3.filter(pl.col("classe") == "UNT").select("ticker", pl.col("data_ex").alias("_dx"))
    unt = unt.join(b3_unt, on="ticker", how="left").filter(
        pl.col("_dx").is_null() | ((pl.col("_dx") - pl.col("data_ex")).dt.total_days().abs() > 30)).drop("_dx") \
        .sort(pl.all()).unique(["ticker", "data_ex", "razao"], keep="first", maintain_order=True)
    # Inferidos (etapa 4): companhia e espécie
    inf = pl.read_parquet(DADOS / "eventos_inferidos.parquet").join(
        tick.filter(pl.col("classe") != "UNT").with_columns(
            pl.when(pl.col("classe") == "ON").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("especie")).select("company_id", "especie", "ticker"),
        on=["company_id", "especie"], how="inner")
    col = ["ticker", "data_ex", "razao", "label", "fonte"]
    out = pl.concat([b3.select(col), fre.select(col),
                     unt.select("ticker", "data_ex", "razao", "label", pl.lit("FRE (Unit)").alias("fonte")),
                     inf.select("ticker", "data_ex", "razao", pl.lit("INFERIDO").alias("label"), pl.lit("salto de preço").alias("fonte"))])
    return out.sort(pl.all()).unique(["ticker", "data_ex", "razao"], keep="first", maintain_order=True).sort("ticker", "data_ex", "razao")


def main():
    p = pl.read_parquet(DADOS / "pregoes.parquet").with_columns(
        pl.col("company_id").alias("cia_v11"),
        (pl.col("open") / pl.col("quote_factor")).alias("abertura"), (pl.col("high") / pl.col("quote_factor")).alias("maxima"),
        (pl.col("low") / pl.col("quote_factor")).alias("minima"), (pl.col("average") / pl.col("quote_factor")).alias("media"))
    emp = pl.read_parquet(DADOS / "empresas_v2.parquet")
    acoes = pl.read_parquet(DADOS / "acoes_diarias.parquet")
    cls_pn = pl.read_parquet(DADOS / "classes_pn.parquet")

    # --- preço ajustado ---
    ev = eventos_por_ticker(p)
    ev.write_parquet(DADOS / "eventos_aplicados.parquet")
    cum = ev.with_columns(pl.col("razao").log().cum_sum().over("ticker").alias("_cum"),
                          pl.col("razao").log().sum().over("ticker").alias("_tot")).sort("data_ex")
    p = p.sort("data").join_asof(cum.select("ticker", pl.col("data_ex").alias("data"), "_cum", "_tot"), on="data", by="ticker", strategy="backward")
    tot = cum.group_by("ticker").agg(pl.col("_tot").first().alias("_tot2"))
    p = p.join(tot, on="ticker", how="left").with_columns(
        (pl.col("_tot2").fill_null(0) - pl.col("_cum").fill_null(0)).exp().alias("fator_ajuste"))
    ev_dia = ev.group_by("ticker", "data_ex").agg(pl.col("razao").product().alias("razao_evento_dia"),
                                                  pl.col("label").unique().sort().str.join("+").alias("evento_dia"))
    # o evento vale no primeiro pregão do ticker a partir da data ex
    pd = p.select("ticker", "data").sort("data")
    ev_dia = ev_dia.sort("data_ex").join_asof(pd.rename({"data": "data_pregao"}), left_on="data_ex", right_on="data_pregao",
                                              by="ticker", strategy="forward")
    # evento anterior à existência do ticker (sem pregão anterior) não vale no primeiro pregão: seria um evento de antes da listagem
    ant = pd.sort("ticker", "data").with_columns(pl.col("data").shift().over("ticker").alias("_data_ant")).rename({"data": "data_pregao"})
    ev_dia = ev_dia.join(ant, on=["ticker", "data_pregao"], how="left").filter(pl.col("_data_ant").is_not_null() & (pl.col("data_ex") > pl.col("_data_ant")))
    ev_dia = ev_dia.group_by("ticker", "data_pregao").agg(pl.col("razao_evento_dia").product(), pl.col("evento_dia").str.join("+"))
    p = p.join(ev_dia.rename({"data_pregao": "data"}), on=["ticker", "data"], how="left")
    p = p.with_columns((pl.col("close_per_unit") / pl.col("fator_ajuste")).alias("fechamento_ajustado"))

    # --- ações da classe ---
    p = p.with_columns(pl.when(pl.col("classe") == "ON").then(pl.lit("ON")).when(pl.col("classe") == "UNT").then(None)
                       .otherwise(pl.lit("PN")).alias("especie"))
    p = p.join(acoes.select("company_id", "especie", "data", "circulacao", "emitidas", "tesouraria", "marca_tesouraria"),
               on=["company_id", "especie", "data"], how="left")
    # proporção da classe PN (PNA, PNB...) pela posição do FRE vigente
    p = p.sort("data").join_asof(cls_pn.select("company_id", pl.col("classe").alias("classe"), "data", "proporcao").sort("data"),
                                 on="data", by=["company_id", "classe"], strategy="backward")
    tem_div = cls_pn.select("company_id").unique().with_columns(pl.lit(True).alias("_div"))
    p = p.join(tem_div, on="company_id", how="left")
    # sem divisão do FRE para PNA/PNB: a primeira proporção conhecida (para trás) ou, sem nenhuma, a PN inteira no ticker PN* mais negociado
    primeira = cls_pn.sort("data").group_by("company_id", "classe").agg(pl.col("proporcao").first().alias("_prop0"))
    p = p.join(primeira, on=["company_id", "classe"], how="left")
    pn_tick = p.filter(pl.col("classe").str.starts_with("PN")).group_by("company_id", "ticker").agg(pl.col("trades_count").sum()) \
        .sort("trades_count", descending=True).unique("company_id", keep="first").select("company_id", pl.col("ticker").alias("_pn_principal"))
    n_pn = p.filter(pl.col("classe").str.starts_with("PN")).group_by("company_id").agg(pl.col("classe").n_unique().alias("_n_pn"))
    p = p.join(pn_tick, on="company_id", how="left").join(n_pn, on="company_id", how="left")
    multi = pl.col("classe").is_in(["PNA", "PNB", "PNC", "PND"])
    p = p.with_columns(
        pl.when(pl.col("especie").is_null()).then(None)
        .when(~multi).then(pl.col("circulacao"))
        .when(pl.col("proporcao").is_not_null()).then(pl.col("circulacao") * pl.col("proporcao"))
        .when(pl.col("_prop0").is_not_null()).then(pl.col("circulacao") * pl.col("_prop0"))
        .when((pl.col("_n_pn") == 1) | (pl.col("ticker") == pl.col("_pn_principal"))).then(pl.col("circulacao"))
        .otherwise(None).alias("acoes_circulacao_classe"),
        pl.when(pl.col("especie").is_null()).then(pl.lit("unit_nao_entra_no_mktcap"))
        .when(~multi).then(pl.lit(""))
        .when(pl.col("proporcao").is_not_null()).then(pl.lit("classe_pn_pelo_fre"))
        .when(pl.col("_prop0").is_not_null()).then(pl.lit("classe_pn_pela_primeira_posicao_fre"))
        .when((pl.col("_n_pn") == 1) | (pl.col("ticker") == pl.col("_pn_principal"))).then(pl.lit("pn_sem_divisao_toda_neste_ticker"))
        .otherwise(pl.lit("pn_sem_divisao_sem_acoes")).alias("marca_acoes"))
    p = p.with_columns((pl.col("close_per_unit") * pl.col("acoes_circulacao_classe")).alias("mktcap_classe"))

    base = p.select(
        "data", pl.col("cia_v11").alias("company_id"), pl.col("entidade_id").alias("entidade_acoes"),
        "ticker", "classe", "isin", "share_spec", "bdi_code", "short_name",
        "abertura", "maxima", "minima", "media", pl.col("close_per_unit").alias("fechamento"), "quote_factor",
        pl.col("trades_count").alias("negocios"), pl.col("quantity").alias("quantidade"), pl.col("volume").alias("volume_rs"),
        "razao_evento_dia", "evento_dia", "fator_ajuste", "fechamento_ajustado",
        "emitidas", "tesouraria", "acoes_circulacao_classe", "mktcap_classe", "marca_acoes", "marca_tesouraria",
        pl.when(pl.col("bdi_code") == "58").then(pl.lit("bdi_58_outros")).otherwise(pl.lit("")).alias("marca_bdi"),
        "marca_ex", "source_file", "source_line").sort("ticker", "data")
    base.write_parquet(DADOS / "base_diaria.parquet")

    # --- cadastro (continuidade entre tickers: v2_03) ---
    cont = pl.read_parquet(DADOS / "continuidade.parquet")
    suc = cont.select("ticker", "ticker_sucessor")
    resumo = base.group_by("ticker").agg(
        pl.col("company_id").first(), pl.col("entidade_acoes").first(), pl.col("classe").first(), pl.col("isin").unique().sort().str.join(","),
        pl.col("short_name").last().alias("nome_pregao"), pl.col("data").min().alias("primeiro_pregao"),
        pl.col("data").max().alias("ultimo_pregao"), pl.len().alias("pregoes"), pl.col("volume_rs").sum().alias("volume_total_rs"),
        (pl.col("bdi_code") == "58").sum().alias("pregoes_bdi58"))
    ult = base.sort("data").group_by("ticker").agg(pl.col("fechamento").last().alias("_ult"), pl.col("isin").last().alias("_isin_ult"))
    pri = base.sort("data").group_by("ticker").agg(pl.col("fechamento").first().alias("_pri"), pl.col("data").first().alias("_d_pri"),
                                                   pl.col("isin").first().alias("_isin_pri"))
    cad = resumo.join(cont.select("ticker", "ticker_sucessor", "fonte", "tipo_relacao", "razao_documentada", "proporcao", "razao_estimada_por_preco",
                                  "ln_salto_juncao", "salto_compativel_com_renomeacao", "primeiro_pregao_novo"), on="ticker", how="left")         .join(emp.select("company_id", "cvm_code", "company_name", pl.col("setor_cvm").alias("sector"), "situacao_cvm", "dt_cancelamento", "motivo_cancelamento"),
              on="company_id", how="left")
    # fator de troca: proporção documentada; senão 1 se o salto de preço é compatível com renomeação; senão a razão estimada pelo preço
    cad = cad.with_columns(
        pl.when(pl.col("ticker_sucessor").is_null()).then(None).when(pl.col("proporcao").is_not_null()).then(pl.col("proporcao"))
        .when(pl.col("salto_compativel_com_renomeacao")).then(pl.lit(1.0)).otherwise(pl.col("razao_estimada_por_preco")).alias("fator_troca"),
        pl.col("primeiro_pregao_novo").alias("data_sucessao"),
        pl.when(pl.col("ticker_sucessor").is_null()).then(None).when(pl.col("tipo_relacao") == "incorporacao_entre_cnpj")
        .then(pl.lit("incorporacao entre CNPJs: razao nao documentada")).when(pl.col("proporcao").is_not_null()).then(pl.lit("troca documentada (E19)"))
        .when(pl.col("salto_compativel_com_renomeacao")).then(pl.lit("renomeacao (1 por 1)"))
        .otherwise(pl.lit("troca/conversao: razao estimada pelo preco")).alias("tipo_sucessao"))
    v1 = pl.read_parquet(__import__("comum").INSUMOS_V224 / "v1_cadastro" / "cadastro.parquet").select("ticker").unique().with_columns(pl.lit(True).alias("ticker_na_v1"))
    cad = cad.join(v1, on="ticker", how="left").with_columns(pl.col("ticker_na_v1").fill_null(False))
    cad = cad.select("ticker", "company_id", "cvm_code", "company_name", "sector", "situacao_cvm", "dt_cancelamento", "motivo_cancelamento",
                     "entidade_acoes", "classe", "isin", "nome_pregao", "primeiro_pregao", "ultimo_pregao", "pregoes", "volume_total_rs",
                     "pregoes_bdi58", "ticker_na_v1", "ticker_sucessor", "fonte", "tipo_relacao", "data_sucessao", "tipo_sucessao", "fator_troca",
                     "razao_documentada", "salto_compativel_com_renomeacao").sort("ticker")
    cad.write_parquet(DADOS / "cadastro.parquet")

    # --- market cap mensal por companhia ---
    cal = base.select("data").unique().sort("data").with_columns(pl.col("data").dt.strftime("%Y-%m").alias("mes"))
    fim_mes = cal.group_by("mes").agg(pl.col("data").max().alias("data_mes")).sort("data_mes")
    # ticker representante de cada classe no mês: mais negócios nos 3 meses até o fim do mês
    neg = base.filter(pl.col("classe") != "UNT").with_columns(pl.col("data").dt.strftime("%Y-%m").alias("mes")) \
        .group_by("company_id", "classe", "ticker", "mes").agg(pl.col("negocios").sum())
    meses = fim_mes.with_row_index("_m")
    neg = neg.join(meses.select("mes", "_m"), on="mes")
    jan = pl.concat([neg.with_columns((pl.col("_m") + k).alias("_mref")) for k in range(3)])
    rep = jan.group_by("company_id", "classe", "_mref", "ticker").agg(pl.col("negocios").sum()) \
        .sort(pl.all()).sort("negocios", descending=True, maintain_order=True).unique(["company_id", "classe", "_mref"], keep="first", maintain_order=True) \
        .join(meses.select(pl.col("_m").alias("_mref"), "data_mes"), on="_mref").select("company_id", "classe", "data_mes", "ticker")
    # último preço até o fim do mês
    ult_preco = base.filter(pl.col("classe") != "UNT").select("ticker", "data", "fechamento").sort("data")
    rep = rep.sort("data_mes").join_asof(ult_preco.rename({"data": "data_preco"}), left_on="data_mes", right_on="data_preco",
                                         by="ticker", strategy="backward")
    rep = rep.with_columns((pl.col("data_mes") - pl.col("data_preco")).dt.total_days().alias("dias_desde_ultimo_negocio"))
    # ações da classe no fim do mês (mesma regra da base diária, pela espécie/proporção), pela entidade dona do papel
    E = "entidade_acoes"
    rep = rep.join(base.select("ticker", E).unique("ticker"), on="ticker")
    ac = acoes.select(pl.col("company_id").alias(E), "especie", pl.col("data").alias("data_mes"), "circulacao")
    rep = rep.with_columns(pl.when(pl.col("classe") == "ON").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("especie")) \
        .join(ac, on=[E, "especie", "data_mes"], how="left")
    rep = rep.sort("data_mes").join_asof(cls_pn.select(pl.col("company_id").alias(E), "classe", pl.col("data").alias("data_mes"), "proporcao")
                                         .sort("data_mes"), on="data_mes", by=[E, "classe"], strategy="backward")
    rep = rep.join(primeira.rename({"company_id": E}), on=[E, "classe"], how="left")
    rep = rep.join(n_pn.rename({"company_id": E}), on=E, how="left").with_columns(
        pl.when(~pl.col("classe").is_in(["PNA", "PNB", "PNC", "PND"])).then(pl.col("circulacao"))
        .when(pl.col("proporcao").is_not_null()).then(pl.col("circulacao") * pl.col("proporcao"))
        .when(pl.col("_prop0").is_not_null()).then(pl.col("circulacao") * pl.col("_prop0"))
        .when(pl.col("_n_pn") == 1).then(pl.col("circulacao")).otherwise(None).alias("acoes"))
    # Classe PN com uma só classe negociada mas várias PN* distintas sem divisão: a PN inteira fica nela (marcada)
    rep = rep.with_columns(pl.when(pl.col("acoes").is_null() & pl.col("classe").str.starts_with("PN"))
                           .then(pl.col("circulacao")).otherwise(pl.col("acoes")).alias("acoes"))
    rep = rep.with_columns(pl.when(pl.col("dias_desde_ultimo_negocio") <= DIAS_PRECO_DEFASADO).then(pl.col("fechamento")).alias("preco_valido"))
    rep = rep.with_columns((pl.col("preco_valido") * pl.col("acoes")).alias("mktcap"))
    # PN agregada (ex.: PNA+PNB representadas por proporção) + ON. Espécie sem ticker com preço válido -> avaliada pelo preço
    # da classe mais líquida da companhia no mês (estimativa, marcada).
    mais_liq = rep.filter(pl.col("preco_valido").is_not_null()).join(
        neg.join(meses.select("mes", "data_mes"), on="mes").group_by("company_id", "ticker", "data_mes").agg(pl.col("negocios").sum()),
        on=["company_id", "ticker", "data_mes"], how="left").sort(pl.all()).sort("negocios", descending=True, nulls_last=True, maintain_order=True) \
        .unique(["company_id", "data_mes"], keep="first", maintain_order=True).select("company_id", "data_mes", pl.col("preco_valido").alias("preco_mais_liquida"),
                                                                 pl.col("ticker").alias("ticker_mais_liquido"), E)
    # Companhia-mês sem nenhuma classe ON/PN com preço válido, mas com Unit negociada: preço por ação = fechamento da
    # Unit / ações por Unit (estimadas pela mediana de Unit / classe nos dias em que ambas negociam, arredondada).
    unt = base.filter(pl.col("classe") == "UNT").select("company_id", pl.col("ticker").alias("unit"), "data", pl.col("fechamento").alias("p_unit"), E)
    cls_px = base.filter(pl.col("classe") != "UNT").select("company_id", "data", pl.col("fechamento").alias("p_cls"))
    k_unit = unt.join(cls_px, on=["company_id", "data"]).group_by("unit").agg((pl.col("p_unit") / pl.col("p_cls")).median().round(0).alias("acoes_por_unit")) \
        .filter(pl.col("acoes_por_unit") >= 1)
    # sem dias em comum (só a Unit negociava): razão de preços na junção Unit -> ação sucessora (Cadastro)
    k_junc = cad.filter(pl.col("classe") == "UNT", pl.col("fator_troca").is_not_null()).select(
        pl.col("ticker").alias("unit"), pl.col("fator_troca").round(0).alias("acoes_por_unit")).filter(pl.col("acoes_por_unit") >= 1)
    k_unit = pl.concat([k_unit, k_junc.join(k_unit, on="unit", how="anti")])
    up = unt.join(k_unit, on="unit").sort("data")
    up_mes = fim_mes.select("data_mes").sort("data_mes").join(up.select("unit").unique(), how="cross").sort("data_mes") \
        .join_asof(up.rename({"data": "data_preco"}).sort("data_preco"), left_on="data_mes", right_on="data_preco", by="unit", strategy="backward") \
        .filter(pl.col("p_unit").is_not_null(), (pl.col("data_mes") - pl.col("data_preco")).dt.total_days() <= DIAS_PRECO_DEFASADO)
    via_unit = up_mes.join(mais_liq.select("company_id", "data_mes"), on=["company_id", "data_mes"], how="anti") \
        .sort(pl.all()).sort("data_preco", descending=True, maintain_order=True).unique(["company_id", "data_mes"], keep="first", maintain_order=True) \
        .select("company_id", "data_mes", (pl.col("p_unit") / pl.col("acoes_por_unit")).alias("preco_mais_liquida"),
                pl.col("unit").alias("ticker_mais_liquido"), E)
    mais_liq = pl.concat([mais_liq, via_unit])
    k_unit.sort("unit").write_parquet(DADOS / "acoes_por_unit.parquet")
    # no mês, a companhia é avaliada pela entidade do ticker mais líquido (antes de uma incorporação, a antecessora)
    rep = rep.join(mais_liq.select("company_id", "data_mes", pl.col(E).alias("_ent_mes")), on=["company_id", "data_mes"], how="inner") \
        .filter(pl.col(E) == pl.col("_ent_mes")).drop("_ent_mes")
    esp_cot = rep.filter(pl.col("mktcap").is_not_null()).group_by("company_id", "data_mes", "especie").agg(
        pl.col("mktcap").sum().alias("mktcap_esp"), pl.col("acoes").sum().alias("acoes_cotadas"))
    todas = acoes.filter(pl.col("circulacao") > 0).select(pl.col("company_id").alias(E), "especie", pl.col("data").alias("data_mes"), "circulacao") \
        .join(fim_mes.select("data_mes"), on="data_mes")
    todas = todas.join(mais_liq, on=[E, "data_mes"], how="inner") \
        .join(esp_cot, on=["company_id", "data_mes", "especie"], how="left")
    # parte da espécie sem classe cotada (espécie inteira ou, p.ex., a PNB quando só a PNA tem preço)
    sem = (pl.col("circulacao") - pl.col("acoes_cotadas").fill_null(0)).clip(lower_bound=0)
    todas = todas.with_columns(pl.when(sem > 0.005 * pl.col("circulacao")).then(sem).otherwise(0.0).alias("_sem")) \
        .with_columns((pl.col("_sem") * pl.col("preco_mais_liquida")).alias("mktcap_estimado_esp"))
    comp = todas.group_by("company_id", "data_mes").agg(
        pl.col("mktcap_esp").sum().alias("mktcap_classes_negociadas"),
        pl.col("mktcap_estimado_esp").sum().alias("mktcap_classes_sem_cotacao_estimado"),
        pl.col("especie").filter(pl.col("_sem") > 0).str.join(",").alias("especies_sem_cotacao"),
        pl.col("ticker_mais_liquido").first(), pl.col("preco_mais_liquida").first(), pl.col("_sem").sum().alias("acoes_sem_cotacao"))
    comp = comp.with_columns((pl.col("mktcap_classes_negociadas") + pl.col("mktcap_classes_sem_cotacao_estimado")).alias("mktcap_total"))
    det = rep.filter(pl.col("acoes").is_not_null()).select("company_id", "data_mes", "classe", "ticker", "fechamento", "data_preco",
                                                           "dias_desde_ultimo_negocio", "acoes", "mktcap")
    largo = det.pivot(on="classe", index=["company_id", "data_mes"], values=["ticker", "fechamento", "dias_desde_ultimo_negocio", "acoes", "mktcap"])
    mens = comp.join(largo, on=["company_id", "data_mes"], how="left").join(emp.select("company_id", "cvm_code", "company_name"), on="company_id")
    marca_tes = acoes.join(fim_mes.select(pl.col("data_mes").alias("data")), on="data").group_by(pl.col("company_id").alias(E), pl.col("data").alias("data_mes")) \
        .agg(pl.col("marca_tesouraria").filter(pl.col("marca_tesouraria") != "").unique().sort().str.join(",").alias("marca_tesouraria")) \
        .join(mais_liq.select("company_id", "data_mes", E), on=[E, "data_mes"]).drop(E)
    mens = mens.join(marca_tes, on=["company_id", "data_mes"], how="left").with_columns(
        pl.concat_str([pl.when(pl.col("especies_sem_cotacao") != "").then(pl.lit("especie_sem_cotacao_estimada_pela_mais_liquida(") + pl.col("especies_sem_cotacao") + pl.lit(")")),
                       pl.when(pl.col("marca_tesouraria") != "").then(pl.col("marca_tesouraria")),
                       pl.when(pl.col("ticker_mais_liquido").is_in(k_unit["unit"].implode())).then(pl.lit("avaliada_pelo_preco_da_unit"))], separator="; ", ignore_nulls=True).alias("marcas"))
    # meses fora da vida em bolsa (sem nenhum preço válido) já ficam de fora pelo inner join com mais_liq
    mens = mens.join(mais_liq.select("company_id", "data_mes", E), on=["company_id", "data_mes"], how="left")
    mens = mens.with_columns(pl.col("data_mes").dt.strftime("%Y-%m").alias("ano_mes"))
    lead = ["ano_mes", "data_mes", "company_id", "cvm_code", "company_name", E, "mktcap_total", "mktcap_classes_negociadas",
            "mktcap_classes_sem_cotacao_estimado", "acoes_sem_cotacao", "preco_mais_liquida", "ticker_mais_liquido", "marcas"]
    outros = [c for cl in ["ON", "PN", "PNA", "PNB", "PNC", "PND"] for c in
              (f"ticker_{cl}", f"fechamento_{cl}", f"dias_desde_ultimo_negocio_{cl}", f"acoes_{cl}", f"mktcap_{cl}") if c in mens.columns]
    mens = mens.select(lead + outros).sort("company_id", "data_mes")
    mens.write_parquet(DADOS / "mktcap_mensal.parquet")
    print(f"base diária {base.height} | tickers {cad.height} | eventos aplicados {ev.height} | mktcap mensal {mens.height} linhas, "
          f"{mens['company_id'].n_unique()} companhias")
    print(base["marca_acoes"].value_counts())
    registrar("v2_07_montar", [DADOS / f for f in ("pregoes.parquet", "acoes_diarias.parquet", "classes_pn.parquet", "eventos.parquet",
                                               "eventos_inferidos.parquet", "continuidade.parquet", "empresas_v2.parquet")],
              [DADOS / f for f in ("base_diaria.parquet", "mktcap_mensal.parquet", "cadastro.parquet", "eventos_aplicados.parquet")])


if __name__ == "__main__":
    main()
