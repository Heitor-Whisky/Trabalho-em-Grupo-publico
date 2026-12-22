"""v2_05: eventos que mudam o número de ações (desdobramento, grupamento, bonificação) do universo v2. Mesma lógica da v1 (etapa 3),
com os eventos da B3 do projeto principal e da coleta nova (v2_02), a identidade da empresa pelo CNPJ e sem a fusão manual de
antecessoras (AMBV é empresa própria; a continuidade vem de continuidade.parquet).

Fontes:
- B3 (GetListedSupplementCompany, coletas do projeto): evento por ISIN, fator e última data "com".
  Razão (ações novas por ação antiga): desdobramento e bonificação = 1 + fator/100; grupamento = fator.
  Data ex = primeiro pregão da bolsa depois da data com.
- FRE 17.3 (desdobramentos, grupamentos e bonificações): quantidades antes/depois por espécie e classe.
  Evento do FRE sem correspondente na B3 (mesma companhia, classe e razão) entra como evento só do FRE;
  a data ex é o pregão, entre a aprovação e 180 dias depois, cujo salto de preço mais se aproxima de 1/razão
  (erro de até 0,10 em log). Sem salto compatível: status ex_nao_localizado (não ajusta preço).
Saídas (dados/): eventos.parquet, eventos_outros.parquet (incorporação, cisão, resgate: sem razão aplicável)
"""
from datetime import timedelta

import polars as pl

from comum import DADOS, EVENTOS_B, EVENTOS_DATA_EX, EVENTOS_NOVOS, br_num, registrar

EVENTOS = EVENTOS_B + [EVENTOS_NOVOS]

RAZAO = {"DESDOBRAMENTO": "pct", "BONIFICACAO": "pct", "GRUPAMENTO": "fator"}
JANELA_EX = 180
JANELA_CASAMENTO = 400
TOL_SALTO = 0.10  # erro máximo do salto em log; para razões pequenas, 25% de |log razão| (mínimo 0,02)
TOL_RAZAO = 0.01


def classe_fre(tipo):
    return pl.when(tipo.str.contains("Classe A")).then(pl.lit("PNA")).when(tipo.str.contains("Classe B")).then(pl.lit("PNB")) \
        .when(tipo.str.contains("Classe C")).then(pl.lit("PNC")).when(tipo.str.contains("Classe D")).then(pl.lit("PND")) \
        .otherwise(pl.lit("PN"))


def classe_isin(isin):
    """Espécie pelo ISIN brasileiro de ações: BRxxxxACNOR# = ON, ACNPR = PN, ACNPA = PNA, ..., CDAM = Unit."""
    s = isin.str.slice(6, 5)
    return pl.when(s == "ACNOR").then(pl.lit("ON")).when(s == "ACNPR").then(pl.lit("PN")) \
        .when(s.str.starts_with("ACNP")).then(pl.lit("PN") + s.str.slice(4, 1)) \
        .when(isin.str.slice(6, 4) == "CDAM").then(pl.lit("UNT")).otherwise(None)


def razao_redonda(r):
    """Razão plausível de desdobramento/grupamento/bonificação: r ou 1/r a até 0,2% de um número com 2 casas."""
    return (((r - r.round(2)).abs() / r) < 0.002) | (((1 / r - (1 / r).round(2)).abs() * r) < 0.002)


def data_ex_documentada(so_fre, arquivo):
    """marketdata (chave "eventos_data_ex" da configuração): a data ex escrita em documento da época vale para o evento do FRE 17.3 da mesma companhia, data de aprovação
    e razão (1%), no lugar da procurada pelo salto de preço. O salto não acha o evento que coincide com a troca de código (021440, LLIS3 -> VSTE3: o salto é medido dentro
    de cada código) nem o que cai no dia de outro provento (021091). A razão do documento ("razao_documento"),
    quando escrita, vale no lugar da do FRE, que pode misturar o cancelamento de ações (020125). Linha do arquivo sem evento do FRE para a rodada."""
    if arquivo is None:
        return so_fre
    doc = pl.read_csv(arquivo, infer_schema_length=0)
    if "razao_documento" not in doc.columns:
        doc = doc.with_columns(pl.lit(None, pl.String).alias("razao_documento"))
    doc = doc.select("company_id", pl.col("data_aprovacao_fre").str.to_date().alias("data_aprovacao"),
                                                             pl.col("razao").cast(pl.Float64).alias("_rz"), pl.col("data_ex").str.to_date().alias("_dx"),
                     pl.col("razao_documento").replace("", None).cast(pl.Float64).alias("_rd")).with_row_index("_i")
    m = so_fre.with_row_index("_k").join(doc, on=["company_id", "data_aprovacao"], how="inner").filter((pl.col("razao").log() - pl.col("_rz").log()).abs() < TOL_RAZAO)
    falta = doc.join(m.select("_i").unique(), on="_i", how="anti")
    if falta.height or m["_k"].is_duplicated().any():
        raise SystemExit(f"eventos_data_ex: linha sem evento do FRE, ou duas para o mesmo evento: {falta.rows()}")
    print("eventos do FRE com data ex documentada:", m.height)
    return so_fre.with_row_index("_k").join(m.select("_k", "_dx", "_rd"), on="_k", how="left", maintain_order="left").with_columns(
        pl.coalesce("_dx", "data_ex").alias("data_ex"), pl.coalesce("_rd", "razao").alias("razao"), *[pl.when(pl.col("_dx").is_null()).then(pl.col(c)).alias(c) for c in ("erro_salto", "ticker_salto", "sinal_cotahist")]).drop("_k", "_dx", "_rd")


def main():
    p = pl.read_parquet(DADOS / "pregoes.parquet")
    em = pl.read_parquet(DADOS / "tickers_v2.parquet").filter(pl.col("incluido")).select(pl.col("codigo").alias("code"), "company_id").unique("code")
    pregoes_bolsa = p.select("data").unique().sort("data")
    isin_cls = p.select("isin", "classe", "company_id").unique()
    assert isin_cls["isin"].is_unique().all(), "ISIN com mais de uma classe/companhia"

    # --- B3 ---
    bruto = pl.concat([pl.read_parquet(d / "eventos_acoes.parquet") for d in EVENTOS], how="diagonal_relaxed").unique()
    bruto = bruto.join(em.select("code", "company_id"), on="code", how="inner")
    bruto = bruto.with_columns(br_num("factor").alias("fator"), pl.col("lastDatePrior").str.to_date("%d/%m/%Y").alias("data_com"),
                               pl.col("approvedOn").str.to_date("%d/%m/%Y", strict=False).alias("data_aprovacao"))
    outros = bruto.filter(~pl.col("label").is_in(list(RAZAO)))
    b3 = bruto.filter(pl.col("label").is_in(list(RAZAO))).with_columns(
        pl.when(pl.col("label") == "GRUPAMENTO").then(pl.col("fator")).otherwise(1 + pl.col("fator") / 100).alias("razao"),
        (pl.col("assetIssued").fill_null("").ne("") & pl.col("assetIssued").ne(pl.col("isinCode"))).alias("outro_papel"))
    b3 = (b3.join(isin_cls.select("isin", "classe"), left_on="isinCode", right_on="isin", how="left")
          .with_columns(pl.coalesce("classe", classe_isin(pl.col("isinCode"))).alias("classe"))
          .sort(pl.all()).unique(["company_id", "isinCode", "label", "fator", "data_com"], keep="first", maintain_order=True))
    b3 = b3.sort("data_com").join_asof(pregoes_bolsa.rename({"data": "data_ex"}), left_on="data_com", right_on="data_ex",
                                        strategy="forward", allow_exact_matches=False, tolerance="30d")
    b3 = b3.with_columns((pl.col("data_com") < pregoes_bolsa["data"].min()).alias("anterior_ao_periodo"))
    b3 = b3.select("company_id", pl.col("isinCode").alias("isin"), "classe", "label", "fator", "razao", "data_aprovacao", "data_com",
                   "data_ex", pl.col("assetIssued").alias("ativo_emitido"), "outro_papel", pl.lit("B3").alias("fonte"), "anterior_ao_periodo")

    # --- FRE 17.3 ---
    d = pl.read_parquet(DADOS / "fre_desdobramento.parquet")
    dc = pl.read_parquet(DADOS / "fre_desdobramento_classe.parquet")
    q = lambda c: pl.col(c).cast(pl.Float64, strict=False)
    esp = pl.concat([
        d.select("company_id", "ID_Capital_Social_Desdobramento", "Data_Aprovacao", "Tipo_Evento", "data_entrega",
                 pl.lit("ON").alias("classe"), q("Quantidade_Acoes_Ordinarias_Antes_Aprovacao").alias("antes"),
                 q("Quantidade_Acoes_Ordinarias_Depois_Aprovacao").alias("depois")),
        d.select("company_id", "ID_Capital_Social_Desdobramento", "Data_Aprovacao", "Tipo_Evento", "data_entrega",
                 pl.lit("PN").alias("classe"), q("Quantidade_Acoes_Preferenciais_Antes_Aprovacao").alias("antes"),
                 q("Quantidade_Acoes_Preferenciais_Depois_Aprovacao").alias("depois"))])
    tipo = d.select("ID_Capital_Social_Desdobramento", "company_id", "Data_Aprovacao", "Tipo_Evento", "data_entrega").unique()
    cls = dc.select("company_id", "ID_Capital_Social_Desdobramento", classe_fre(pl.col("Tipo_Classe_Acao_Preferencial")).alias("classe"),
                    q("Quantidade_Acoes_Antes_Aprovacao").alias("antes"), q("Quantidade_Acoes_Depois_Aprovacao").alias("depois")) \
        .join(tipo, on=["ID_Capital_Social_Desdobramento", "company_id"], how="inner")
    fre = pl.concat([esp, cls.select(esp.columns)])
    fre = (fre.filter((pl.col("antes") > 0) & (pl.col("depois") > 0))
           .with_columns((pl.col("depois") / pl.col("antes")).alias("razao"), pl.col("Data_Aprovacao").str.to_date(strict=False).alias("data_aprovacao"))
           .filter((pl.col("razao").log().abs() > 0.001) & pl.col("data_aprovacao").is_not_null())
           .sort(pl.all()).sort("data_entrega", maintain_order=True)
           .unique(["company_id", "classe", "data_aprovacao", "razao"], keep="last", maintain_order=True)
           .with_columns(pl.col("Tipo_Evento").str.to_uppercase().str.replace("Ç", "C").str.replace("Ã", "A").alias("label")))
    # Empresas com classes PNA/PNB: a linha "PN" agregada do FRE só vale se não houver linhas por classe no mesmo evento.
    tem_cls = fre.filter(pl.col("classe").is_in(["PNA", "PNB", "PNC", "PND"])).select("company_id", "data_aprovacao").unique()
    fre = pl.concat([fre.filter(pl.col("classe") != "PN"),
                     fre.filter(pl.col("classe") == "PN").join(tem_cls, on=["company_id", "data_aprovacao"], how="anti")])

    # Casamento FRE x B3: mesma companhia, mesma classe (PN agregado casa com qualquer PN*), razão igual (1%), com até
    # 30 dias antes e 365 depois da aprovação.
    b3k = b3.filter(~pl.col("outro_papel")).select("company_id", pl.col("classe").alias("classe_b3"), pl.col("razao").alias("razao_b3"),
                                                     "data_com", "data_ex", "isin")
    cand = fre.join(b3k, on="company_id", how="inner").filter(
        ((pl.col("classe") == pl.col("classe_b3")) | ((pl.col("classe") == "PN") & pl.col("classe_b3").str.starts_with("PN"))),
        (pl.col("razao").log() - pl.col("razao_b3").log()).abs() < TOL_RAZAO,
        (pl.col("data_com") - pl.col("data_aprovacao")).dt.total_days().abs() <= JANELA_CASAMENTO)
    casados = cand.select("company_id", "classe", "data_aprovacao", "razao").unique()
    so_fre = fre.join(casados, on=["company_id", "classe", "data_aprovacao", "razao"], how="anti")
    # Razões "quebradas" no FRE (ex.: 1,0056) vêm de quantidades antes/depois mal preenchidas: descartadas, com registro.
    descartados = so_fre.filter(~razao_redonda(pl.col("razao")))
    so_fre = so_fre.filter(razao_redonda(pl.col("razao")))
    # Evento da B3 da mesma companhia com razão parecida (até 15%) a até 120 dias: o do FRE é o mesmo evento com
    # quantidades arredondadas/imprecisas, não outro.
    dup = so_fre.select("company_id", "classe", "data_aprovacao", "razao").join(
        b3k.select("company_id", "razao_b3", "data_com"), on="company_id", how="inner").filter(
        (pl.col("razao").log() - pl.col("razao_b3").log()).abs() < 0.15,
        (pl.col("data_com") - pl.col("data_aprovacao")).dt.total_days().abs() <= 120).select(
        "company_id", "classe", "data_aprovacao", "razao").unique()
    descartados = pl.concat([descartados.with_columns(pl.lit("razao_quebrada").alias("motivo")),
                             so_fre.join(dup, on=["company_id", "classe", "data_aprovacao", "razao"], how="semi")
                             .with_columns(pl.lit("duplicata_de_evento_b3").alias("motivo"))], how="diagonal_relaxed")
    so_fre = so_fre.join(dup, on=["company_id", "classe", "data_aprovacao", "razao"], how="anti")
    # O mesmo evento aparece em FREs de anos seguidos, às vezes com datas de aprovação diferentes: um por companhia,
    # classe e razão a cada 60 dias.
    so_fre = (so_fre.with_columns(pl.col("razao").log().round(3).alias("_lr")).sort(pl.all()).sort("company_id", "classe", "_lr", "data_aprovacao", maintain_order=True)
              .with_columns((pl.col("data_aprovacao").diff().over("company_id", "classe", "_lr").dt.total_days().fill_null(9999) > 60)
                            .cum_sum().over("company_id", "classe", "_lr").alias("_grupo"))
              .unique(["company_id", "classe", "_lr", "_grupo"], keep="first", maintain_order=True).drop("_grupo"))
    # Evento da companhia: mesma razão e aprovação a até 60 dias entre as classes -> mesma data ex.
    so_fre = (so_fre.sort("company_id", "_lr", "data_aprovacao")
              .with_columns((pl.col("data_aprovacao").diff().over("company_id", "_lr").dt.total_days().fill_null(9999) > 60)
                            .cum_sum().over("company_id", "_lr").alias("_ev"))
              .with_columns(pl.format("{}|{}|{}", "company_id", "_lr", "_ev").alias("evento_id"),
                            pl.col("data_aprovacao").min().over("company_id", "_lr", "_ev").alias("_aprov_ev")))

    # Data ex dos eventos só do FRE: pregão de qualquer ticker das classes do evento (ou Unit) entre a aprovação e
    # 180 dias depois, com salto compatível com 1/razão. Têm prioridade os pregões com sinal de evento na COTAHIST
    # (marca ex B, G ou X, ou mudança do número de distribuição), aceitos com erro até 0,10; sem sinal, o erro tem de
    # ficar abaixo de 25% de |log razão| (mínimo 0,02).
    p2 = (p.sort("ticker", "data").select("company_id", "ticker", "classe", "data", "close_per_unit", "marca_ex", "dist_number")
          .with_columns((pl.col("close_per_unit") / pl.col("close_per_unit").shift().over("ticker")).log().alias("lr"),
                        ((pl.col("dist_number") != pl.col("dist_number").shift().over("ticker")).fill_null(False)
                         | pl.col("marca_ex").str.contains("[BGX]")).alias("sinal")))
    classes_ev = so_fre.group_by("evento_id").agg(pl.col("classe").unique().alias("classes"))
    loc = (so_fre.select("evento_id", "company_id", "_aprov_ev", "razao").sort(pl.all()).unique("evento_id", keep="first", maintain_order=True).join(classes_ev, on="evento_id")
           .join(p2.rename({"classe": "classe_t"}), on="company_id", how="inner")
           .filter(pl.col("classes").list.contains(pl.col("classe_t")) | (pl.col("classe_t") == "UNT")
                   | (pl.col("classes").list.contains("PN") & pl.col("classe_t").str.starts_with("PN")),
                   pl.col("data") > pl.col("_aprov_ev") - timedelta(days=5),
                   pl.col("data") <= pl.col("_aprov_ev") + timedelta(days=JANELA_EX))
           .with_columns((pl.col("lr") + pl.col("razao").log()).abs().alias("erro"),
                         pl.max_horizontal(pl.lit(0.02), 0.25 * pl.col("razao").log().abs()).alias("tol")))
    # Razão pequena (|log| < 0,2: bonificações de até ~22%) se confunde com dividendos e oscilações: exige a marca B, G
    # ou X da COTAHIST e erro abaixo de 0,03.
    pequena = pl.col("razao").log().abs() < 0.2
    marca = pl.col("marca_ex").str.contains("[BGX]")
    melhor = (loc.filter(pl.when(pequena).then(marca & (pl.col("erro") < 0.03))
                         .otherwise((pl.col("sinal") & (pl.col("erro") < TOL_SALTO)) | (pl.col("erro") < pl.min_horizontal(pl.col("tol"), pl.lit(TOL_SALTO)))))
              .sort(pl.col("sinal"), pl.col("erro"), descending=[True, False]).group_by("evento_id")
              .agg(pl.col("data").first().alias("data_ex"), pl.col("erro").first().alias("erro_salto"),
                   pl.col("ticker").first().alias("ticker_salto"), pl.col("sinal").first().alias("sinal_cotahist")))
    so_fre = data_ex_documentada(so_fre.join(melhor, on="evento_id", how="left"), EVENTOS_DATA_EX)
    # Data com = pregão anterior à data ex
    so_fre = so_fre.sort("data_ex").join_asof(pregoes_bolsa.rename({"data": "data_com"}), left_on="data_ex", right_on="data_com",
                                              strategy="backward", allow_exact_matches=False)
    fre_ev = so_fre.select("company_id", pl.lit(None, pl.String).alias("isin"), "classe", "label", pl.lit(None, pl.Float64).alias("fator"),
                           "razao", "data_aprovacao", "data_com", "data_ex", pl.lit(None, pl.String).alias("ativo_emitido"),
                           pl.lit(False).alias("outro_papel"), pl.lit("FRE").alias("fonte"), "erro_salto", "ticker_salto",
                           "sinal_cotahist")

    b3 = b3.join(cand.select("company_id", "isin", "data_com", pl.lit(True).alias("confirmado_fre")).unique(),
                 on=["company_id", "isin", "data_com"], how="left")
    ev = pl.concat([b3.with_columns(pl.lit(None, pl.Float64).alias("erro_salto"), pl.lit(None, pl.String).alias("ticker_salto")),
                    fre_ev.with_columns(pl.lit(None, pl.Boolean).alias("confirmado_fre"))], how="diagonal_relaxed")
    ev = ev.with_columns(
        pl.when(pl.col("anterior_ao_periodo").fill_null(False)).then(pl.lit("anterior_ao_periodo"))
        .when(pl.col("outro_papel")).then(pl.lit("bonificacao_em_outro_papel"))
        .when(pl.col("data_ex").is_null()).then(pl.lit("ex_nao_localizado"))
        .when(pl.col("fonte") == "FRE").then(pl.lit("ex_por_salto_de_preco"))
        .otherwise(pl.lit("ok")).alias("status"),
        pl.col("confirmado_fre").fill_null(False))
    ev = ev.sort(pl.all()).sort("company_id", "data_ex", "classe", maintain_order=True)
    ev.write_parquet(DADOS / "eventos.parquet")
    outros.select("company_id", pl.col("isinCode").alias("isin"), "label", "fator", "data_aprovacao", "data_com",
                  pl.col("assetIssued").alias("ativo_emitido")).sort(pl.all()).sort("company_id", "data_com", maintain_order=True).write_parquet(DADOS / "eventos_outros.parquet")
    descartados.select("company_id", "classe", "label", "razao", "data_aprovacao", "antes", "depois", "data_entrega", "motivo") \
        .sort(pl.all()).sort("company_id", "data_aprovacao", maintain_order=True).write_parquet(DADOS / "eventos_fre_descartados.parquet")
    with pl.Config(tbl_rows=30):
        print(ev.with_columns((pl.col("data_aprovacao").dt.year() < 2010).alias("antes_2010"))
              .group_by("fonte", "status", "antes_2010").len().sort("fonte", "status", "antes_2010"))
    print("FRE descartados:", descartados.group_by("motivo").len().rows())
    print("B3 confirmados pelo FRE:", b3["confirmado_fre"].sum(), "de", b3.height)
    registrar("v2_05_eventos", [d / "eventos_acoes.parquet" for d in EVENTOS] + [DADOS / "fre_desdobramento.parquet", DADOS / "pregoes.parquet"],
              [DADOS / "eventos.parquet", DADOS / "eventos_outros.parquet"])


if __name__ == "__main__":
    main()
