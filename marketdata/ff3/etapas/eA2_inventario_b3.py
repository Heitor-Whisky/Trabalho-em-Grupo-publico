"""eA2: INVENTÁRIO de negociações dos emissores da amostra, construído da COTAHIST SEM os filtros da base (BDI, mapeamento de ticker, liquidez).

v2.6 (PLANO_V2_6.md, def. 1 e 2): a fonte passa a ser `cotahist_bruto_amostra` (eB2: zips oficiais lidos pelo parser do MarketData, mercados 010, 017 e 020).
Negociação identificada (v2.6) = linha de ação/unit de emissor da amostra em qualquer BDI nos mercados 010 (vista), 017 (leilão) ou 020 (fracionário). Por ticker e dia,
UMA linha é a negociação do dia (prioridade: 010 > 017 > 020; dentro do 010, a regra de BDI da v2.5); as demais ficam marcadas (linha_duplicada_outro_bdi = outra linha do
mesmo ticker e dia, em outro BDI ou mercado). A definição da v2.5 (só 010) continua medida em `negociacao_identificada_v25` para comparação.

Definição pré-registrada (PLANO_V2_5.md, def. 1): negociação identificada = linha da COTAHIST mercado 010 cujo ISIN tem código de emissor de uma empresa da amostra
(452 não financeiras de tickers_v2) e tipo de instrumento AÇÃO (ACN) ou UNIT (UNT/CDA), em QUALQUER BDI. Direitos (D0x), recibos (R0x), bônus (N0x), BDRs, cotas e outros
entram no inventário com tipo próprio, mas não como ações faltantes. Fonte: parquets cotahist_vista_v11 (já restritos ao mercado 010; o fracionário 020 está fora do escopo,
declarado). Cada linha guarda source_file/source_line.
Intervalo mensal potencialmente calculável (def. 2): empresa-classe com preço observado no mês m e no mês m−1 (mesma empresa e classe; ticker pode mudar dentro da classe).
Se o último preço anterior é de antes de m−1, o intervalo é plurimensal (hiato), contado à parte.
v2.7: o mês anterior vem de todo o histórico identificado (antes da janela), de modo que julho/2011 tem junho/2011 como referência.
Saídas (dados/): inventario_negociacoes_dia, inventario_empresa_mes, inventario_intervalos_mensais, calendario_pregoes
"""
import io

import polars as pl

from comum import COTAHIST, Etapa

INI, FIM = "2011-07", "2026-06"
TIPOS = {"ACN": "acao", "UNT": "unit", "CDA": "unit", "BDR": "bdr"}


def tipo_instrumento(t):
    return (pl.when(t.is_in(list(TIPOS))).then(t.replace_strict(TIPOS, default=None))
            .when(t.str.starts_with("D")).then(pl.lit("direito_subscricao")).when(t.str.starts_with("R")).then(pl.lit("recibo_subscricao"))
            .when(t.str.starts_with("N")).then(pl.lit("bonus_subscricao")).otherwise(pl.lit("outro")))


def classe_isin(isin):
    s = isin.str.slice(6, 5)
    return (pl.when(s == "ACNOR").then(pl.lit("ON")).when(s == "ACNPR").then(pl.lit("PN")).when(s.str.starts_with("ACNP")).then(pl.lit("PN") + s.str.slice(4, 1))
            .when(s.str.slice(0, 3).is_in(["UNT", "CDA"])).then(pl.lit("UNT")).when(s.str.starts_with("BDR")).then(pl.lit("BDR")).otherwise(None))


def main():
    with Etapa(__file__) as E:
        t = E.ler_v2("tickers_v2").filter(pl.col("incluido"))
        emis = t.with_columns(pl.col("isin").str.slice(2, 4).alias("emissor")).group_by("emissor").agg(pl.col("company_id").unique().alias("_cids"))
        amb = emis.filter(pl.col("_cids").list.len() > 1)
        assert amb.height == 0, f"código de emissor ambíguo: {amb}"
        emis = emis.with_columns(pl.col("_cids").list.first().alias("company_id")).drop("_cids")
        r = E.ler_dado("cotahist_bruto_amostra", columns=["date", "bdi_code", "ticker", "isin", "share_spec", "short_name", "market_type_code", "open", "high", "low", "average",
                                                         "close_raw", "quote_factor", "trades_count", "quantity", "volume", "dist_number", "source_file", "source_line", "source_sha256"])  # noqa
        r = r.with_columns(pl.col("date").str.to_date().alias("data")).drop("date")
        # código de negociação: o fracionário (020) usa o ticker com sufixo F e o leilão (017) com sufixo L (PETR4F, CPFE3L); o papel é o mesmo (mesmo ISIN) — o ticker
        # é normalizado e o código original fica em ticker_negociado
        r = r.with_columns(pl.col("ticker").alias("ticker_negociado"))
        r = r.with_columns(pl.when((pl.col("market_type_code") == "020") & pl.col("ticker").str.ends_with("F")).then(pl.col("ticker").str.slice(0, pl.col("ticker").str.len_chars() - 1))
                           .when((pl.col("market_type_code") == "017") & pl.col("ticker").str.ends_with("L")).then(pl.col("ticker").str.slice(0, pl.col("ticker").str.len_chars() - 1))
                           .otherwise(pl.col("ticker")).alias("ticker"))
        assert set(r["market_type_code"].unique().to_list()) <= {"010", "017", "020"}
        # calendário de pregões = dias com negócio no mercado à vista (010) — como na v2.5 (os mercados 017/020 não criam pregões novos)
        cal = r.filter(pl.col("market_type_code") == "010").select("data").unique().sort("data").with_columns(pl.col("data").dt.strftime("%Y-%m").alias("ano_mes"))
        E.gravar(cal, "calendario_pregoes")
        r = r.with_columns(pl.col("isin").str.slice(2, 4).alias("emissor"), pl.col("isin").str.slice(6, 3).alias("tipo_isin")).join(emis, on="emissor", how="inner")
        r = r.with_columns(pl.col("market_type_code").replace_strict({"010": "vista_010", "017": "leilao_017", "020": "fracionario_020"}).alias("mercado"))
        r = r.with_columns(tipo_instrumento(pl.col("tipo_isin")).alias("tipo_instrumento"), classe_isin(pl.col("isin")).alias("classe_isin"),
                           (pl.col("close_raw") / pl.col("quote_factor")).alias("fechamento"), pl.col("data").dt.strftime("%Y-%m").alias("ano_mes"))
        r = r.with_columns(pl.col("tipo_instrumento").is_in(["acao", "unit"]).alias("negociacao_identificada"),
                           ((pl.col("ano_mes") >= INI) & (pl.col("ano_mes") <= FIM)).alias("na_janela"))
        base = E.ler_v2("base_diaria", columns=["ticker", "data", "bdi_code"]).rename({"bdi_code": "bdi_na_base_v2"}).with_columns(pl.lit(True).alias("na_base_v24"))
        r = r.join(base, on=["ticker", "data"], how="left").with_columns(pl.col("na_base_v24").fill_null(False))
        # mesma ação no mesmo dia em dois BDI ou mercados: prioridade 010 > 017 > 020; no 010, a linha da base (ou a de maior volume); as demais ficam marcadas
        r = r.with_columns(pl.col("market_type_code").replace_strict({"010": 0, "017": 1, "020": 2}, return_dtype=pl.Int8).alias("_prio"))
        r = r.sort("ticker", "data", "_prio", pl.col("bdi_code") == pl.col("bdi_na_base_v2"), "volume", "source_line", descending=[False, False, False, True, True, False]).drop("_prio")
        r = r.with_columns((pl.col("ticker").cum_count().over("ticker", "data") > 1).alias("linha_duplicada_outro_bdi"))
        # definição da v2.5 (só 010) para comparação: negociação do 010 que não é duplicata de BDI DENTRO do 010
        r = r.with_columns((pl.col("negociacao_identificada") & (pl.col("market_type_code") == "010")).alias("negociacao_identificada_v25"),
                           ((pl.col("market_type_code") == "010") & (pl.col("ticker").cum_count().over("ticker", "data", "market_type_code") > 1)).alias("duplicata_bdi_no_010"))
        E.gravar(r.drop("emissor"), "inventario_negociacoes_dia")
        n = r.filter(pl.col("na_janela"))
        print("inventário (janela):", n.height, "linhas |", n.group_by("tipo_instrumento").agg(pl.len(), pl.col("ticker").n_unique().alias("tickers")).sort("len", descending=True).to_dicts())
        neg = n.filter(pl.col("negociacao_identificada"), ~pl.col("linha_duplicada_outro_bdi"))
        print("negociações identificadas (ação/unit, sem duplicata de BDI):", neg.height, "| fora da base v2.4:", neg.filter(~pl.col("na_base_v24")).height,
              neg.filter(~pl.col("na_base_v24")).group_by("ticker", "bdi_code").len().to_dicts())
        em = neg.group_by("company_id", "ano_mes").agg(pl.len().alias("pregoes_negociados"), pl.col("data").n_unique().alias("dias_com_negociacao"), pl.col("ticker").unique().sort().str.join(";").alias("tickers"),
                                                     pl.col("classe_isin").n_unique().alias("classes"), pl.col("volume").sort().sum().alias("volume_rs"), pl.col("na_base_v24").all().alias("todas_na_base_v24"))
        E.gravar(em, "inventario_empresa_mes")
        # intervalos mensais por empresa-classe (def. 2): último preço do mês m e do último mês anterior com preço
        # v2.7 (PLANO_V2_7.md, regra 1): o mês anterior é calculado sobre TODO o histórico identificado e só depois a janela é aplicada — junho/2011 é a referência de
        # julho/2011 (na v2.6 o histórico era cortado antes e todo julho/2011 virava 'primeiro_preco_da_classe', fora do denominador)
        neg_hist = r.filter(pl.col("negociacao_identificada"), ~pl.col("linha_duplicada_outro_bdi"))
        cm = neg_hist.filter(pl.col("classe_isin").is_not_null()).group_by("company_id", "classe_isin", "ano_mes").agg(pl.col("data").max().alias("ultimo_pregao_mes"), pl.col("data").min().alias("primeiro_pregao_mes"))
        cm = cm.sort("company_id", "classe_isin", "ano_mes").with_columns(pl.col("ano_mes").shift().over("company_id", "classe_isin").alias("mes_anterior_com_preco"))
        mprev = (pl.col("ano_mes").str.to_date("%Y-%m").dt.offset_by("-1mo").dt.strftime("%Y-%m"))
        cm = cm.with_columns(pl.when(pl.col("mes_anterior_com_preco").is_null()).then(pl.lit("primeiro_preco_da_classe"))
                             .when(pl.col("mes_anterior_com_preco") == mprev).then(pl.lit("mensal_calculavel")).otherwise(pl.lit("plurimensal_hiato")).alias("tipo_intervalo"))
        cmj = cm.filter(pl.col("ano_mes") >= INI, pl.col("ano_mes") <= FIM)
        E.gravar(cmj, "inventario_intervalos_mensais")      # janela jul/2011–jun/2026; mes_anterior_com_preco pode ser anterior à janela
        emc = cmj.group_by("company_id", "ano_mes").agg((pl.col("tipo_intervalo") == "mensal_calculavel").any().alias("calc"))
        print("empresa-meses negociados (janela):", em.filter(pl.col("ano_mes") >= INI, pl.col("ano_mes") <= FIM).height, "| com intervalo mensal calculável:", int(emc["calc"].sum()),
              "| intervalos por tipo (empresa-classe):", cmj["tipo_intervalo"].value_counts().to_dicts())


if __name__ == "__main__":
    main()
