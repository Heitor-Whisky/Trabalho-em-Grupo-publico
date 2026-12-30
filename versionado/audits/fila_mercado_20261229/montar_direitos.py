"""Decide as linhas dos direitos de subscrição de dezembro de 2026 depois do pregão que fecha a janela de 30/09/2026.

    python montar_direitos.py --series series_b3.parquet --precos precos.parquet --cotahist <COTAHIST à vista .parquet> [mais arquivos] --saida pasta_nova

``direitos_dezembro.csv`` traz o que os avisos provam: relação, dia ex, código do direito e o provento do mesmo dia. Faltam o último fechamento do direito
até a saída (04/01/2027) e a diferença para o Yahoo, que só existem depois da coleta de janeiro. O comando os lê, passa cada companhia sozinha por
``return_rules.rights_corrections`` e separa:
- ``corrigir``: a linha entra em versionado/live/direitos_subscricao/direitos_subscricao.csv;
- ``suspender``: também entra, porque um tique do direito no preço mínimo vale mais de 1 ponto, ou o direito não teve negócio;
- ``fica_no_yahoo``: não entra. A diferença para o Yahoo é de até 1 ponto, e a etapa dos retornos para numa linha assim.

Para se a série não tem no dia ex o provento que a coluna ``provento_do_dia_ex`` diz. A quebra desse dia aparece como do direito, e nada mais acusaria a
falta: em 29/12, com dezembro ainda não listado pela B3, SMFT3, ASAI3 e PGMN3 davam de 3 a 7 pontos a menos. Não usa a rede e só grava ``--saida``.
"""
import argparse
import sys
from datetime import date
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from marketdata.services.return_rules import KEY, RIGHTS_BAND, RIGHTS_COLUMNS, RIGHTS_DIFFERENCE, RIGHTS_FACTOR, RIGHTS_TICK, rights_corrections, rights_quotes  # noqa: E402

COLUNAS = [*RIGHTS_COLUMNS, RIGHTS_FACTOR]
CENTAVO = 1e-6


def decidir(x: dict, barras: pl.DataFrame, precos: pl.DataFrame, pregoes: pl.DataFrame, entrada: date, saida: date) -> tuple:
    """(linha da tabela dos direitos, medida) de uma companhia de direitos_dezembro.csv."""
    ex, papel, previsto = date.fromisoformat(x["dia_ex"]), x["simbolo_b3"], float(x["provento_do_dia_ex"])
    acao = barras.filter((pl.col("provider_symbol") == papel) & pl.col("date").is_between(entrada, saida)).sort("date")
    if acao.is_empty() or acao["date"].min() != entrada or acao["date"].max() != saida:
        raise SystemExit(f"{papel}: a série não tem pregão em {entrada} e em {saida}")
    pago = acao.filter(pl.col("date") == ex)["cash_per_share"].to_list()
    if len(pago) != 1 or abs((pago[0] or 0.0) - previsto) > CENTAVO:
        raise SystemExit(f"{papel}: provento de {pago} na série em {ex}, e o esperado é R$ {previsto}; a coleta da B3 não traz o mês inteiro")
    yahoo = dict(precos.filter(pl.col("provider_symbol") == papel.replace(".B3", ".SA")).select("date", "adjusted_close").iter_rows())
    retorno_yahoo = yahoo[saida] / yahoo[entrada] - 1 if yahoo.get(entrada) and yahoo.get(saida) else None
    janela = pl.DataFrame([{**{k: x[k] for k in KEY}, "provider_symbol": papel.replace(".B3", ".SA"), "entry": entrada, "exit": saida, "return_yahoo_adj": None}],
                          schema={"company_id": pl.String, "formation_date": pl.String, "provider_symbol": pl.String, "entry": pl.Date, "exit": pl.Date, "return_yahoo_adj": pl.Float64}
                          ).with_columns(pl.col("formation_date").str.to_date())
    linha = {**{c: None for c in COLUNAS}, **{c: x[c] for c in COLUNAS if c in x}, "tipo": "direito"}
    medida = {"simbolo_b3": papel, "retorno_yahoo": retorno_yahoo, "retorno_regra": None, "diferenca_pontos": None, "tique_pontos": None}
    ultimo = pregoes.filter((pl.col("ticker") == x["direito"]) & pl.col("date").str.slice(0, 10).str.to_date().is_between(ex, saida)).sort("date").tail(1)
    if ultimo.is_empty():
        return {**linha, "decisao": "suspender", "motivo": f"o direito não teve negócio até a saída da janela; {x['motivo']}"}, {**medida, "destino": "suspender"}
    u = ultimo.row(0, named=True)
    preco, fator = u["close_raw"], u["quote_factor"]
    linha |= {"decisao": "corrigir", "preco_do_direito": f"{preco:g}", "preco_em": u["date"][:10], RIGHTS_FACTOR: None if fator == 1 else str(fator)}
    vespera = acao.filter(pl.col("date") < ex)["close"][-1]
    tique = float(x["novas_por_acao"]) * RIGHTS_TICK / fator / vespera if preco <= RIGHTS_TICK else 0.0
    medida["tique_pontos"] = 100 * tique
    if tique > RIGHTS_BAND:
        motivo = f"direito no preço mínimo da B3; um tique vale {100 * tique:.2f} pontos do retorno; {x['motivo']}".replace(".", ",", 1)
        return {**linha, "decisao": "suspender", "motivo": motivo}, {**medida, "destino": "suspender"}
    tabela = pl.DataFrame([linha], schema={c: pl.String for c in COLUNAS})
    if (errado := rights_quotes(tabela, janela, pregoes)).height:
        raise SystemExit(f"{papel}: o preço do direito não confere com a COTAHIST: {errado.rows()}")
    # sem o retorno do Yahoo a regra só recusa defeito da linha ou da série; a diferença se mede aqui
    valor = rights_corrections(tabela, janela, barras)["return"].item()
    longe = retorno_yahoo is None or abs(valor - retorno_yahoo) > RIGHTS_DIFFERENCE
    medida |= {"retorno_regra": valor, "diferenca_pontos": None if retorno_yahoo is None else 100 * (valor - retorno_yahoo), "destino": "corrigir" if longe else "fica_no_yahoo"}
    return linha, medida


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--series", type=Path, required=True)
    p.add_argument("--precos", type=Path, required=True)
    p.add_argument("--cotahist", type=Path, nargs="+", required=True)
    p.add_argument("--direitos", type=Path, default=Path(__file__).with_name("direitos_dezembro.csv"))
    p.add_argument("--entrada", type=date.fromisoformat, default=date(2026, 10, 1))
    p.add_argument("--pregao-de-saida", type=date.fromisoformat, default=date(2027, 1, 4))
    p.add_argument("--saida", type=Path, required=True)
    a = p.parse_args(argv)
    if a.saida.exists():
        raise SystemExit(f"{a.saida} já existe")
    lidos = pl.read_csv(a.direitos, infer_schema_length=0)
    barras = pl.scan_parquet(a.series).filter(pl.col("provider_symbol").is_in(lidos["simbolo_b3"].to_list())).collect()
    precos = pl.scan_parquet(a.precos).filter(pl.col("provider_symbol").is_in([s.replace(".B3", ".SA") for s in lidos["simbolo_b3"]])).collect()
    pregoes = pl.concat([pl.scan_parquet(f).filter(pl.col("ticker").is_in(lidos["direito"].to_list())).select(
        "ticker", pl.col("date").cast(pl.String), "close_raw", pl.col("quote_factor").cast(pl.Int64)).collect() for f in a.cotahist])
    feitas = [decidir(x, barras, precos, pregoes, a.entrada, a.pregao_de_saida) for x in lidos.iter_rows(named=True)]
    a.saida.mkdir(parents=True)
    medidas = pl.DataFrame([m for _, m in feitas], infer_schema_length=None)
    medidas.write_csv(a.saida / "medidas.csv")
    pl.DataFrame([l for l, m in feitas if m["destino"] != "fica_no_yahoo"], schema={c: pl.String for c in COLUNAS}).write_csv(a.saida / "linhas.csv")
    print(medidas)


if __name__ == "__main__":
    main()
