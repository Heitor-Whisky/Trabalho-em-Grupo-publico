"""e01: livro de eventos em ações por CLASSE (identidade, deduplicação, composição) e tabela de conversões entre classes.

Mudanças em relação à v22_01:
  * os eventos permanecem por classe (ON, PN, PNA, PNB, ...) em toda a reconstrução; a agregação em "ON/PN" da v2.2 multiplicava eventos de PNA e PNB como se incidissem sobre a
    mesma quantidade (UNIP/2018). A composição por classe (razão composta por empresa, classe e data ex) é mantida;
  * deduplicação entre fontes por identidade (empresa, classe, data ex, rótulo, razão) e verificação de quase-duplicatas (mesma razão, datas até 60 dias, fontes distintas);
  * conversões entre classes (PN→ON etc.) com razão documentada saem do encadeamento de sucessões como EVENTOS de quantidade (tabela conversoes_classe): a classe de origem
    é extinta na data de vigência e a quantidade (emitida e em tesouraria) passa à classe de destino pela razão k. Conversões sem razão documentada (só proximidade de preço)
    ficam registradas com k nulo e NÃO movem quantidade (a quantidade do destino só é conhecida por documento posterior à conversão).
Saídas (dados/): eventos_ledger, eventos_composicao, eventos_quase_duplicatas, conversoes_classe, eventos_simultaneos_teste
"""
import hashlib

import polars as pl

from comum import FONTES, Etapa, V22_DADOS, eventos_inferidos_documentados


def ident(*partes):
    return hashlib.sha1("|".join(map(str, partes)).encode()).hexdigest()[:16]


def main():
    with Etapa(__file__) as E:
        ev = E.ler_v2("eventos").filter(pl.col("classe").is_not_null(), pl.col("classe") != "UNT", ~pl.col("outro_papel").fill_null(False))
        ev = ev.filter(pl.col("status").is_in(["ok", "ex_por_salto_de_preco"]), pl.col("razao").is_not_null(), pl.col("data_ex").is_not_null())
        cad = E.ler_v2("cadastro").select("ticker", "company_id", "classe")
        rl = E.ler_v21("eventos_realinhados").join(cad, on="ticker", how="left").select(
            "company_id", "classe", pl.col("data_ex_v2").alias("_ex_antiga"), pl.col("data_ex_v21").alias("_ex_nova"), pl.col("razao").round(9).alias("_r"))
        ev = ev.with_columns(pl.col("razao").round(9).alias("_r")).join(rl.unique(["company_id", "classe", "_ex_antiga", "_r"]), left_on=["company_id", "classe", "data_ex", "_r"],
                                                                          right_on=["company_id", "classe", "_ex_antiga", "_r"], how="left")
        ev = ev.with_columns(pl.col("_ex_nova").is_not_null().alias("data_ex_realinhada"), pl.coalesce("_ex_nova", "data_ex").alias("data_ex_final"))
        # v2.5: data ESTIMADA por salto de preço corrigida pela data documentada (eA5, regra E8): o evento é movido, não duplicado
        ra_arq = FONTES / "recuperacoes_v25" / "aplicar" / "eventos_realinhar_v25.csv"
        if ra_arq.exists():
            r25 = E.ler_csv(ra_arq, infer_schema_length=0).select("company_id", "classe", pl.col("data_ex_estimada").str.to_date().alias("_d0"),
                                                                  pl.col("data_ex_documentada").str.to_date().alias("_d1"), pl.col("razao").cast(pl.Float64).round(9).alias("_r"))
            ev = ev.join(r25.unique(["company_id", "classe", "_d0", "_r"]), left_on=["company_id", "classe", "data_ex_final", "_r"], right_on=["company_id", "classe", "_d0", "_r"],
                         how="left", maintain_order="left")
            ev = ev.with_columns((pl.col("data_ex_realinhada") | pl.col("_d1").is_not_null()).alias("data_ex_realinhada"), pl.coalesce("_d1", "data_ex_final").alias("data_ex_final")).drop("_d1")
        # eventos CURADOS (documentados em fontes/, ausentes das fontes automáticas): entram no ledger e, portanto, nas quantidades e nos retornos
        cu_arq = FONTES / "brpr3_2023" / "eventos_curados.csv"
        if cu_arq.exists():
            cu = E.ler_csv(cu_arq, infer_schema_length=0)
            # v2.5: eventos recuperados por documento (eA5, fontes/recuperacoes_v25/aplicar)
            cu25 = FONTES / "recuperacoes_v25" / "aplicar" / "eventos_curados_v25.csv"
            if cu25.exists():
                cu = pl.concat([cu, E.ler_csv(cu25, infer_schema_length=0)], how="diagonal_relaxed")
            cu = cu.with_columns(pl.col("data_ex").str.to_date(), pl.col("razao").cast(pl.Float64))
            cu = cu.select("company_id", "classe", pl.col("data_ex").alias("data_ex"), "label", "razao", pl.lit("CURADO").alias("fonte"), pl.lit("ok").alias("status"), pl.lit(None, pl.Date).alias("data_aprovacao"), pl.lit(None, pl.String).alias("isin"))
            ev = pl.concat([ev.select("company_id", "classe", "data_ex", "label", "razao", "fonte", "status", "data_aprovacao", "isin", "_r", "data_ex_realinhada", "data_ex_final"),
                            cu.with_columns(pl.col("razao").round(9).alias("_r"), pl.lit(False).alias("data_ex_realinhada"), pl.col("data_ex").alias("data_ex_final"))]) if False else ev
            ev_cu = cu.with_columns(pl.col("razao").round(9).alias("_r"), pl.lit(False).alias("data_ex_realinhada"), pl.col("data_ex").alias("data_ex_final"))
            ev = pl.concat([ev.select(ev_cu.columns), ev_cu], how="vertical_relaxed")
        ev = ev.with_columns(pl.struct("company_id", "classe", "data_ex_final", "label", "_r").map_elements(lambda s: ident(s["company_id"], s["classe"], s["data_ex_final"], s["label"], s["_r"]),
                                                                                                           return_dtype=pl.String).alias("evento_id"))
        led = ev.group_by("evento_id").agg(
            pl.col("company_id").first(), pl.col("classe").first(), pl.col("data_ex_final").first().alias("data_ex"), pl.col("label").first(), pl.col("razao").first(),
            pl.col("fonte").unique().sort().str.join("+").alias("fontes"), pl.col("status").unique().sort().str.join("+").alias("status_data_ex"),
            pl.col("data_aprovacao").min().alias("data_aprovacao"), pl.col("isin").drop_nulls().unique().sort().str.join(",").alias("isins"),
            pl.col("data_ex_realinhada").any().alias("data_ex_realinhada"), pl.len().alias("linhas_de_origem"))
        # v2.10 (PLANO_V2_10.md, P4; corrige o R5 da v2.9, que não alcançava o razão): os eventos inferidos por salto de preço existem só na base diária
        # (eventos_aplicados da v2), não no razão. O resultado documental 'confirma'/'diverge' aceito entra no razão como evento DOCUMENTADO (razão e data ex
        # documentadas; confirma sem data documentada: o pregão do salto), salvo se o razão já tem a mesma razão (1e-6 relativo) a até 10 dias dessa data (E8: não duplicar).
        led = led.with_columns(pl.lit(None, pl.String).alias("resultado_documental_v29"))
        ei = eventos_inferidos_documentados(E)
        if ei is not None:
            cadt = E.ler_v2("cadastro").select("ticker", "company_id", "classe").unique("ticker")
            ei = ei.filter(pl.col("aceito_pela_regra_r5"), pl.col("resultado").is_in(["confirma", "diverge"])).join(cadt, on="ticker", how="inner")
            ei = ei.with_columns(pl.coalesce("data_ex_documentada", "data").alias("_dx"), pl.col("razao_documentada").alias("_rx"))
            ja = ei.join(led.select("company_id", "classe", pl.col("data_ex").alias("_dl"), pl.col("razao").alias("_rl")), on=["company_id", "classe"], how="inner").filter(
                ((pl.col("_rl") / pl.col("_rx")) - 1).abs() < 1e-6, (pl.col("_dl") - pl.col("_dx")).dt.total_days().abs() <= 10).select("ticker", "data").unique()
            novos = ei.join(ja, on=["ticker", "data"], how="anti")
            if novos.height:
                nov = novos.select("company_id", "classe", pl.col("_dx").alias("data_ex"), pl.lit("DOCUMENTADO_R5").alias("label"), pl.col("_rx").alias("razao"),
                                   pl.concat_str([pl.lit("documento ("), pl.col("lote"), pl.lit(")")]).alias("fontes"), pl.lit("ok").alias("status_data_ex"),
                                   pl.lit(None, pl.Date).alias("data_aprovacao"), pl.lit("").alias("isins"), pl.lit(False).alias("data_ex_realinhada"), pl.lit(1, pl.UInt32).alias("linhas_de_origem"),
                                   pl.col("resultado").alias("resultado_documental_v29"))
                nov = nov.with_columns(pl.struct("company_id", "classe", "data_ex", "label", "razao").map_elements(
                    lambda s_: ident(s_["company_id"], s_["classe"], s_["data_ex"], s_["label"], round(s_["razao"], 9)), return_dtype=pl.String).alias("evento_id"))
                led = pl.concat([led, nov.select(led.columns)], how="vertical_relaxed")
            E.gravar(ei.select("ticker", "data", "resultado", "lote", pl.col("_dx").alias("data_ex_documentada"), pl.col("_rx").alias("razao_documentada"))
                     .join(ja.with_columns(pl.lit(True).alias("ja_no_razao")), on=["ticker", "data"], how="left").with_columns(pl.col("ja_no_razao").fill_null(False))
                     .sort("ticker", "data"), "eventos_inferidos_no_razao")
            print("R5/P4 no razão: incluídos", novos.height, "| já presentes (E8):", ja.height)
        # v2.11 (PLANO_V2_11.md, T1.1–T1.3): eventos documentados para TODAS as classes abrangidas pelo documento.
        #   (a) lote documental da v2.11 (fontes/recuperacoes_v211/eventos), uma linha por documento com classes_abrangidas explícitas e trecho conferido por script;
        #   (b) classes adicionais da coleta da v2.5 (eA5, regra T1.1).
        # Data ex = data DOCUMENTADA (a partir da qual se negocia ex); o e06 aplica no primeiro negócio da classe em/depois dela. Não duplica (E8): mesma classe, mesma razão
        # (1e-6 relativo) a até 10 dias já no razão -> registrado como já presente.
        led = led.with_columns(pl.lit(None, pl.Date).alias("data_ex_documentada"), pl.lit(None, pl.Date).alias("documento_entregue_em"))
        cand = []
        lote = FONTES / "recuperacoes_v211" / "eventos" / "eventos_documentados_v211.csv"
        conf = FONTES / "recuperacoes_v211" / "eventos" / "conferencia_trechos_v211.csv"
        if lote.exists():
            x = E.ler_csv(lote, infer_schema_length=0).fill_null("")
            ok_c = set(E.ler_csv(conf, infer_schema_length=0).filter(pl.col("conferencia") == "conferido")["caso"].to_list()) if conf.exists() else set()
            for r in x.iter_rows(named=True):
                for c in [c.strip() for c in r["classes_abrangidas"].split(";") if c.strip()]:
                    cand.append({"company_id": r["company_id"], "classe": c, "data_ex": r["data_ex_documentada"], "label": "DOCUMENTADO_V211", "razao": float(r["razao"]),
                                 "fontes": "documento (recuperacoes_v211)", "documento_entregue_em": r["documento_data_entrega"], "caso": r["caso"], "conferido": r["caso"] in ok_c})
        # v2.13 (PLANO_V2_13.md, R1): eventos CONFIRMADOS pelo lote documental da v2.13 (veredito evento_confirmado, trecho conferido) que faltam no razão
        lote13 = FONTES / "recuperacoes_v213" / "fila_residual" / "eventos" / "lote_eventos_v213.csv"
        conf13 = lote13.parent / "conferencia_trechos_v213.csv"
        if lote13.exists():
            ok13 = set(E.ler_csv(conf13, infer_schema_length=0).filter(pl.col("conferencia") == "conferido")["caso"].to_list()) if conf13.exists() else set()
            for r in E.ler_csv(lote13, infer_schema_length=0).fill_null("").filter(pl.col("veredito") == "evento_confirmado", pl.col("razao") != "").iter_rows(named=True):
                for c in [c.strip() for c in r["classes_abrangidas"].split(";") if c.strip()]:
                    cand.append({"company_id": r["company_id"], "classe": c, "data_ex": r["data_ex_documentada"], "label": "DOCUMENTADO_V213", "razao": float(r["razao"]),
                                 "fontes": "documento (recuperacoes_v213)", "documento_entregue_em": r["documento_data_entrega"][:10], "caso": r["caso"], "conferido": r["caso"] in ok13})
        adic = FONTES / "recuperacoes_v25" / "aplicar" / "eventos_classes_adicionais_v211.csv"
        if adic.exists():
            for r in E.ler_csv(adic, infer_schema_length=0).fill_null("").iter_rows(named=True):
                cand.append({"company_id": r["company_id"], "classe": r["classe"], "data_ex": r["data_ex"], "label": "CLASSE_ADICIONAL_V211", "razao": float(r["razao"]),
                             "fontes": "CURADO_CLASSE_ADICIONAL", "documento_entregue_em": r["documento_entregue_em"], "caso": r["caso_evidencia"], "conferido": True})
        reg_c = []
        for r in cand:
            dx = pl.Series([r["data_ex"]]).str.to_date()[0]
            if not r["conferido"]:
                reg_c.append({**r, "decisao": "nao_aplicado_trecho_nao_conferido", "evento_existente": None})
                continue
            # v2.13: o lote da v2.13 compara com o PRODUTO das razões da classe na data (evento composto, ex.: CTAX 50:1 e 1:200) e a até 180 dias (a mudança de data é
            # feita pelo realinhamento E8 do eA5, não por um segundo evento)
            jan = 180 if r["label"] == "DOCUMENTADO_V213" else 10
            led_p = led.group_by("company_id", "classe", "data_ex").agg(pl.col("razao").sort().product(), pl.col("fontes").sort().first()) if r["label"] == "DOCUMENTADO_V213" else led
            ja = led_p.filter(pl.col("company_id") == r["company_id"], pl.col("classe").str.slice(0, 2) == r["classe"][:2] if r["label"] == "DOCUMENTADO_V213" else pl.col("classe") == r["classe"],
                              ((pl.col("razao") / r["razao"]) - 1).abs() < 1e-6, (pl.col("data_ex") - dx).dt.total_days().abs() <= jan)
            if ja.height:
                reg_c.append({**r, "decisao": "ja_no_razao_E8", "evento_existente": f"{ja['data_ex'][0]} {ja['fontes'][0]}"})
                continue
            de = pl.Series([r["documento_entregue_em"] or None], dtype=pl.String).str.to_date(strict=False)[0]
            novo = pl.DataFrame([{"company_id": r["company_id"], "classe": r["classe"], "data_ex": dx, "label": r["label"], "razao": r["razao"], "fontes": r["fontes"], "status_data_ex": "ok",
                                  "data_aprovacao": None, "isins": "", "data_ex_realinhada": False, "linhas_de_origem": 1, "resultado_documental_v29": None, "data_ex_documentada": dx,
                                  "documento_entregue_em": de}], schema={k: led.schema[k] for k in led.columns if k != "evento_id"})
            novo = novo.with_columns(pl.lit(ident(r["company_id"], r["classe"], dx, r["label"], round(r["razao"], 9))).alias("evento_id")).select(led.columns)
            led = pl.concat([led, novo], how="vertical_relaxed")
            reg_c.append({**r, "decisao": "incluido_no_razao", "evento_existente": None})
        E.gravar(pl.DataFrame(reg_c, schema={"company_id": pl.String, "classe": pl.String, "data_ex": pl.String, "label": pl.String, "razao": pl.Float64, "fontes": pl.String,
                                             "documento_entregue_em": pl.String, "caso": pl.String, "conferido": pl.Boolean, "decisao": pl.String, "evento_existente": pl.String})
                 .sort("company_id", "classe", "data_ex", "label"), "eventos_classes_abrangidas_no_razao")
        print("T1.1–T1.3 classes abrangidas:", pl.DataFrame(reg_c)["decisao"].value_counts().to_dicts() if reg_c else "nenhum candidato")
        led = led.with_columns((pl.col("status_data_ex").str.contains("ex_por_salto_de_preco")).alias("data_ex_estimada_por_salto_de_preco"),
                               pl.when(pl.col("classe") == "ON").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("especie")).sort("company_id", "classe", "data_ex", "label")
        # quase-duplicatas: mesma empresa, classe, rótulo e razão (1e-6 relativo), datas até 60 dias, fontes diferentes
        a = led.select("evento_id", "company_id", "classe", "label", "razao", "data_ex", "fontes")
        pares = a.join(a, on=["company_id", "classe", "label"], suffix="_b").filter(pl.col("evento_id") < pl.col("evento_id_b"), ((pl.col("razao") / pl.col("razao_b")) - 1).abs() < 1e-6,
                                                                                    (pl.col("data_ex") - pl.col("data_ex_b")).dt.total_days().abs() <= 60, pl.col("fontes") != pl.col("fontes_b"))
        # v2.4 (reprodução): ordem determinística das linhas antes de agregar; sem isso a ordem dos componentes (e o produto das razões em ponto flutuante) variava entre rodadas
        led = led.sort("company_id", "classe", "data_ex", "evento_id")
        E.gravar(led, "eventos_ledger")
        E.gravar(pares, "eventos_quase_duplicatas")
        comp = led.group_by("company_id", "classe", "data_ex", maintain_order=True).agg(
            pl.col("razao").sort().product().alias("razao_composta"), pl.len().alias("n_eventos_distintos"), pl.col("label").str.join("+").alias("rotulos"), pl.col("razao").cast(pl.String).str.join("*").alias("razoes"),
            pl.col("evento_id").str.join(",").alias("evento_ids"), pl.col("data_ex_estimada_por_salto_de_preco").any().alias("data_ex_estimada"), pl.col("fontes").first()).sort("company_id", "classe", "data_ex")
        E.gravar(comp, "eventos_composicao")
        cas = comp.join(cad.unique("company_id").select("company_id", "ticker"), on="company_id", how="left").filter(pl.col("n_eventos_distintos") > 1)
        E.gravar(cas, "eventos_simultaneos_teste")

        # conversões entre classes (sucessões de v22 com mesma empresa e classes distintas ou conversões documentadas em papel existente)
        c = E.ler_v22("continuidade_v22")
        cad2 = cad.select("ticker", "classe", "company_id")
        c = c.join(cad2.rename({"ticker": "ticker_sucessor", "classe": "_cn", "company_id": "_company_n2"}), on="ticker_sucessor", how="left").join(cad2.rename({"classe": "_ca", "company_id": "_company_a2"}), on="ticker", how="left")
        conv = c.filter((pl.col("_company_a2") == pl.col("_company_n2")) & (pl.col("_ca") != pl.col("_cn"))).select(
            pl.col("_company_a2").alias("company_id"), pl.col("_ca").alias("classe_origem"), pl.col("_cn").alias("classe_destino"), pl.col("ticker").alias("ticker_origem"), pl.col("ticker_sucessor").alias("ticker_destino"),
            pl.col("ultimo_pregao_antigo"), pl.col("primeiro_pregao_novo"), "prova", pl.col("k_juncao").alias("k"), "modo_juncao", "fontes_oficiais", "documento", "ticker")
        conv = conv.with_columns(pl.when(pl.col("k").is_not_null() & pl.col("prova").is_in(["documentada_oficial", "documentada_E19"])).then(pl.lit("razao_documentada")).otherwise(pl.lit("razao_nao_documentada")).alias("situacao_razao")).drop("ticker")
        # a conversão VALE5/VIVT4 já vem com classes nulas no cadastro de sucessões de v22 (modo conversão em papel existente): preencher pelo cadastro
        ult = E.ler_v2("cadastro").select(pl.col("ticker").alias("ticker_origem"), pl.col("ultimo_pregao").alias("_ult_cad"))
        conv = conv.join(ult, on="ticker_origem", how="left").with_columns(pl.coalesce("ultimo_pregao_antigo", "_ult_cad").alias("ultimo_pregao_antigo")).drop("_ult_cad")
        conv = conv.with_columns((pl.col("ultimo_pregao_antigo") + pl.duration(days=1)).alias("data_vigencia"))      # classe de origem extinta a partir do dia seguinte ao último pregão
        conv = conv.filter(~pl.col("classe_origem").is_in(["UNT"]) & ~pl.col("classe_destino").is_in(["UNT"]))        # units não são espécie: a conversão de unit é junção de preço, não movimento de espécie
        E.gravar(conv, "conversoes_classe")
        bo = E.ler_v21("bonificacoes_outro_papel")
        acr = bo.select("company_id", pl.col("classe").alias("classe_beneficiada"), "data_ex", "ativo_emitido", "ticker_emitido", "q_novas_por_antiga", "data_aprovacao", "preco_emitido").join(
            cad.select(pl.col("ticker").alias("ticker_emitido"), pl.col("classe").alias("classe_emitida")).unique("ticker_emitido"), on="ticker_emitido", how="left")
        E.gravar(acr, "eventos_acrescimos_outro_papel")
        with pl.Config(tbl_rows=30, tbl_width_chars=200):
            print("eventos:", led.height, "| composições:", comp.height, "| quase-duplicatas:", pares.height, "| conversões entre classes:", conv.height)
            print(conv.select("company_id", "ticker_origem", "ticker_destino", "ultimo_pregao_antigo", "prova", "k", "situacao_razao"))


if __name__ == "__main__":
    main()
