"""eA4: BASE MESTRE DIÁRIA de negociações (todas as classes, todas as negociações identificadas do inventário) + instrumentos de continuidade documentada.

v2.6: as negociações dos mercados 017 (leilão) e 020 (fracionário) em dias sem negócio no 010 entram como linhas novas (recuperado_por = mercado_017 / mercado_020): TODO dia
negociado tem registro; `preco_usado_no_retorno` = o preço entra no retorno principal (só o 010); `mes_sem_negocio_no_010` marca os ticker-meses só com 017/020, base do
complemento APROXIMADO do painel amplo (eA6b);
toda linha carrega `mercado_do_preco` (vista_010, leilao_017, fracionario_020). Uma linha por ticker e dia (prioridade 010 > 017 > 020).

= base diária da v2 (ff3_v2/dados/base_diaria, 2010-2026, valores originais preservados) + linhas do inventário (eA2) de AÇÃO/UNIT dos emissores da amostra que não estavam nela
(PPLA11 em BDI 35; COBE6B em balcão) + BDR que sucede ação da amostra quando a sucessão está documentada (JBSS3 -> JBSS32, fontes/recuperacoes_v25/saidas). Cada linha nova tem
recuperado_por (bdi_35_unit, ticker_mapeado, sucessao_bdr). Mesmas colunas da base da v2 (preço sem ajuste, fator de cotação aplicado, marca ex da especificação); dist_number incluído.
As etapas e03 (instrumentos) e e06 (retornos) leem ESTA base no lugar da base da v2.
Saída (dados/): base_mestre_diaria
"""
import polars as pl

from comum import FONTES, Etapa

BDR_SUCESSAO = {"JBSS32": ("BR_CVM_020575", "JBSS_2025")}     # ticker BDR -> (empresa da amostra sucedida, caso de evidência)


def ex_marks(spec):
    """Letras da marca ex na especificação ('ON EDJ NM' -> 'DJ'), mesma regra da v2 (ff3_v2/scripts/comum.py)."""
    return (spec.str.split(" ").list.eval(pl.element().filter(pl.element().str.contains(r"^\*?E[DJRBGSCX]+$")).str.replace(r"^\*", "").str.slice(1)).list.join(""))


def main():
    with Etapa(__file__) as E:
        b = E.ler_v2("base_diaria")
        dist = E.ler_v2("pregoes", columns=["ticker", "data", "dist_number"])
        b = b.join(dist, on=["ticker", "data"], how="left").with_columns(pl.lit("acao_ou_unit").alias("tipo_instrumento"), pl.lit(None, pl.String).alias("recuperado_por"),
                                                                         pl.lit("vista_010").alias("mercado_do_preco"), pl.lit(True).alias("preco_usado_no_retorno"), pl.lit(False).alias("mes_sem_negocio_no_010"))
        inv = E.ler_dado("inventario_negociacoes_dia")
        bdr_ok = []
        arq = FONTES / "recuperacoes_v25" / "saidas" / "saidas_v25_evidencias.csv"
        if arq.exists():
            ev = E.ler_csv(arq, infer_schema_length=0)
            for tk, (cid, caso) in BDR_SUCESSAO.items():
                if ev.filter(pl.col("ticker_ou_ativo_recebido").fill_null("").str.contains(tk) & (pl.col("documento_tipo") != "NAO_LOCALIZADO")).height:
                    bdr_ok.append(tk)
        novos = inv.filter(~pl.col("na_base_v24"), ~pl.col("linha_duplicada_outro_bdi"),
                           pl.col("negociacao_identificada") | pl.col("ticker").is_in(bdr_ok))
        # v2.6 (desvio declarado do PLANO_V2_6.md, def. 2): o preço do fracionário/leilão entra SÓ em ticker-mês sem nenhum negócio no 010. Com a regra diária, 3.043
        # observações mensais que já eram válidas mudavam porque o último negócio do mês passava a ser um lote fracionário depois do último pregão do 010 — troca de preço do
        # lote-padrão por preço de lote fracionário, não observação adicional
        com_010 = inv.filter(pl.col("market_type_code") == "010", pl.col("negociacao_identificada")).select("ticker", "ano_mes").unique().with_columns(pl.lit(True).alias("_mes_com_010"))
        # v2.6 (desvio declarado, depois de ver AELP3: 10 ações a R$ 0,27 no fracionário contra ~R$ 14 no lote-padrão): o preço do fracionário/leilão NÃO entra no retorno
        # principal (nem na 2x3); fica registrado na base mestre e alimenta só o complemento APROXIMADO do painel amplo (eA6b)
        novos = novos.join(com_010, on=["ticker", "ano_mes"], how="left").with_columns(
            (pl.col("market_type_code") == "010").alias("preco_usado_no_retorno"), pl.col("_mes_com_010").is_null().alias("mes_sem_negocio_no_010")).drop("_mes_com_010")
        novos = novos.with_columns(
            pl.when(pl.col("market_type_code") == "017").then(pl.lit("mercado_017")).when(pl.col("market_type_code") == "020").then(pl.lit("mercado_020"))
            .when(pl.col("ticker").is_in(bdr_ok)).then(pl.lit("sucessao_bdr")).when(pl.col("bdi_code") == "35").then(pl.lit("bdi_35_unit")).otherwise(pl.lit("ticker_mapeado")).alias("recuperado_por"),
            pl.col("classe_isin").alias("classe"), pl.col("company_id").alias("entidade_acoes"), ex_marks(pl.col("share_spec")).alias("marca_ex"))
        novos = novos.select("data", "company_id", "entidade_acoes", "ticker", "classe", "isin", "share_spec", "bdi_code", "short_name", pl.col("open").alias("abertura"), pl.col("high").alias("maxima"),
                             pl.col("low").alias("minima"), pl.col("average").alias("media"), "fechamento", "quote_factor", pl.col("trades_count").alias("negocios"), pl.col("quantity").alias("quantidade"),
                             pl.col("volume").alias("volume_rs"), "marca_ex", "source_file", "source_line", "dist_number", pl.col("tipo_instrumento"), "recuperado_por",
                             pl.col("mercado").alias("mercado_do_preco"), "preco_usado_no_retorno", "mes_sem_negocio_no_010")
        m = pl.concat([b, novos], how="diagonal_relaxed").sort("ticker", "data")
        assert m.select(pl.struct("ticker", "data").is_duplicated().sum()).item() == 0
        E.gravar(m, "base_mestre_diaria")
        print("base mestre:", m.height, "linhas | novas:", novos.height, novos.group_by("ticker", "recuperado_por").len().to_dicts(), "| BDR de sucessão documentada:", bdr_ok)


if __name__ == "__main__":
    main()
