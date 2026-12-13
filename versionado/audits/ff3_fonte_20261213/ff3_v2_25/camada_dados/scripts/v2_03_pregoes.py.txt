"""v2_03: pregões de todos os papéis do universo v2 (COTAHIST à vista) e continuidade entre tickers.

Pregões: preço sem ajuste, volume e negócios, como vieram da COTAHIST (fator de cotação aplicado). Um mesmo ticker-dia em dois BDI fica
com o BDI padrão; o BDI 58 ("Outros") entra marcado.
Continuidade (ticker -> ticker sucessor), por ordem de evidência:
  1. decisões do projeto principal: cadeias de predecessores dos candidatos da v11.1 e a tabela E19 (com documento e proporção);
  2. incorporação entre CNPJs distintos documentada no censo (vinculos_divergentes.csv): Brisanet Participações -> Brisanet Serviços;
  3. automática: mesma empresa (CNPJ), o novo ticker começa em até 10 pregões do último do antigo, mesma classe quando houver, e nenhum dos
     dois já ligado (renomeação de código, conversão de classes). Marcada como 'automatica'.
tipo_relacao: renomeacao_ou_conversao (mesmo CNPJ) | incorporacao_entre_cnpj (CNPJs diferentes: a relação de troca NÃO está documentada no
material local; o retorno da junção fica desconhecido, salvo se o salto de preço na junção for compatível com uma renomeação).
Saídas (dados/): pregoes.parquet, continuidade.parquet
"""
import polars as pl

from comum import ANO_FIM, ANO_INI, BDI_ACEITOS, COTAHIST, DADOS, E19, PROJ, ex_marks, registrar

CANDIDATOS = __import__("comum").RESTAURADOS_V224 / "data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv"      # v2.24: restaurado do git
JANELA_PREGOES = 10


def main():
    t = pl.read_parquet(DADOS / "tickers_v2.parquet").filter(pl.col("incluido"))
    anos = [COTAHIST / f"COTAHIST_VISTA_{a}.parquet" for a in range(ANO_INI, ANO_FIM + 1)]
    p = (pl.scan_parquet(anos)
         .filter(pl.col("ticker").is_in(t["ticker"].implode()), pl.col("bdi_code").is_in(BDI_ACEITOS))
         .select(pl.col("date").str.to_date().alias("data"), "ticker", "isin", "share_spec", "bdi_code", "short_name", "dist_number", "open", "high",
                 "low", "average", "close_raw", "quote_factor", "close_per_unit", "trades_count", "quantity", "volume", "source_file", "source_line")
         .join(t.select("ticker", "company_id", "classe").lazy(), on="ticker")
         .with_columns(ex_marks(pl.col("share_spec")).alias("marca_ex"), pl.col("company_id").alias("entidade_id"))
         .sort("ticker", "data", pl.col("bdi_code") == "58").collect())
    n0 = p.height
    p = p.unique(["ticker", "data"], keep="first", maintain_order=True)
    print(f"pregões {p.height} (duplicados por BDI removidos: {n0 - p.height}) | tickers {p['ticker'].n_unique()}")
    p.write_parquet(DADOS / "pregoes.parquet")

    # --- continuidade ---
    vida = p.group_by("ticker").agg(pl.col("company_id").first(), pl.col("classe").first(), pl.col("data").min().alias("ini"),
                                    pl.col("data").max().alias("fim"), pl.col("volume").sum().alias("volume"))
    cal = p.select("data").unique().sort("data").with_row_index("i")
    vida = vida.join(cal.rename({"data": "ini", "i": "i_ini"}), on="ini").join(cal.rename({"data": "fim", "i": "i_fim"}), on="fim")
    ultimo_dia = cal["i"].max()
    existe = set(vida["ticker"])
    elos = []
    cand = pl.read_csv(CANDIDATOS, infer_schema_length=0).filter(pl.col("predecessor_ticker").is_not_null())
    for r in cand.select("ticker", "predecessor_ticker").unique().iter_rows():
        cadeia = r[1].split(">") + [r[0]]
        for a, b in zip(cadeia[:-1], cadeia[1:]):
            elos.append({"ticker": a, "ticker_sucessor": b, "fonte": "projeto_principal_candidatos_v11_1", "documento": None, "proporcao": None})
    e19 = pl.read_csv(E19 / "sucessoes_v11_1.csv", infer_schema_length=0)
    for r in e19.iter_rows(named=True):
        elos.append({"ticker": r["ticker_antigo"], "ticker_sucessor": r["ticker_novo"], "fonte": "projeto_principal_E19",
                     "documento": r["documento"], "proporcao": float(r["proporcao"]) if r["proporcao"] else None})
    elos.append({"ticker": "BRIT3", "ticker_sucessor": "BRST3", "fonte": "censo_universo_486 (vinculos_divergentes)",
                 "documento": "FCA 2025-2026; cadastro CVM (026085 cancelada em 04/12/2024, BRST3 desde 05/12/2024)", "proporcao": None})
    e = pl.DataFrame(elos, schema={"ticker": pl.String, "ticker_sucessor": pl.String, "fonte": pl.String, "documento": pl.String,
                                   "proporcao": pl.Float64}).unique(["ticker", "ticker_sucessor"], keep="first", maintain_order=True)
    e = e.filter(pl.col("ticker").is_in(list(existe)), pl.col("ticker_sucessor").is_in(list(existe)))
    # automática: mesma empresa, início em até 10 pregões do fim do antigo, mesma classe primeiro
    ligados_a, ligados_b = set(e["ticker"]), set(e["ticker_sucessor"])
    v = vida.to_dicts()
    auto = []
    for velho in v:
        if velho["ticker"] in ligados_a or velho["i_fim"] >= ultimo_dia - JANELA_PREGOES:
            continue
        cands = [n for n in v if n["company_id"] == velho["company_id"] and n["ticker"] != velho["ticker"] and n["ticker"] not in ligados_b
                 and 0 <= n["i_ini"] - velho["i_fim"] <= JANELA_PREGOES]
        if not cands:
            continue
        cands.sort(key=lambda n: (n["classe"] != velho["classe"], n["classe"] != "ON", -n["volume"]))
        novo = cands[0]
        auto.append({"ticker": velho["ticker"], "ticker_sucessor": novo["ticker"], "fonte": "automatica", "documento": None, "proporcao": None})
        ligados_a.add(velho["ticker"]); ligados_b.add(novo["ticker"])
    e = pl.concat([e, pl.DataFrame(auto, schema=e.schema)])
    # tipo da relação, datas e salto de preço na junção
    px = p.select("ticker", "data", "close_per_unit").sort("ticker", "data")
    e = (e.join(vida.select("ticker", pl.col("company_id").alias("empresa_antiga"), pl.col("fim").alias("ultimo_pregao_antigo")), on="ticker")
         .join(vida.select(pl.col("ticker").alias("ticker_sucessor"), pl.col("company_id").alias("empresa_nova"), pl.col("ini").alias("primeiro_pregao_novo")),
               on="ticker_sucessor"))
    ult = px.join(e.select("ticker", pl.col("ultimo_pregao_antigo").alias("data")), on=["ticker", "data"]).select("ticker", pl.col("close_per_unit").alias("preco_antigo"))
    pri = px.join(e.select(pl.col("ticker_sucessor").alias("ticker"), pl.col("primeiro_pregao_novo").alias("data")), on=["ticker", "data"]) \
        .select(pl.col("ticker").alias("ticker_sucessor"), pl.col("close_per_unit").alias("preco_novo"))
    e = e.join(ult, on="ticker", how="left").join(pri, on="ticker_sucessor", how="left").with_columns(
        (pl.col("preco_antigo") / pl.col("preco_novo")).alias("razao_estimada_por_preco"),
        (pl.col("preco_novo") / pl.col("preco_antigo")).log().alias("ln_salto_juncao"),
        pl.when(pl.col("empresa_antiga") == pl.col("empresa_nova")).then(pl.lit("renomeacao_ou_conversao"))
        .otherwise(pl.lit("incorporacao_entre_cnpj")).alias("tipo_relacao"))
    e = e.with_columns(
        (pl.col("proporcao").is_not_null()).alias("razao_documentada"),
        (pl.col("ln_salto_juncao").abs() <= 0.105).alias("salto_compativel_com_renomeacao"))
    e.sort("ticker").write_parquet(DADOS / "continuidade.parquet")
    print(e.group_by("fonte", "tipo_relacao").len().sort("fonte", "tipo_relacao"))
    print("elos:", e.height, "| entre CNPJ:", e.filter(pl.col("tipo_relacao") == "incorporacao_entre_cnpj").height)
    registrar("v2_03_pregoes", [DADOS / "tickers_v2.parquet", CANDIDATOS, E19 / "sucessoes_v11_1.csv"] + anos,
              [DADOS / "pregoes.parquet", DADOS / "continuidade.parquet"], {"pregoes": p.height, "elos": e.height})


if __name__ == "__main__":
    main()
