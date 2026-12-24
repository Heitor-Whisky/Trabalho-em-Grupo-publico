"""E1: mede a regra da saída da bolsa (return_rules.delisting_corrections, decisões de 13/12/2026) contra o último fechamento.

Parte 1, sempre: para cada linha do registro que tem valor, roda a própria regra numa janela que entra no último pregão ``d`` da companhia
e sai no primeiro dia em que todos os ativos recebidos já negociam, com as barras cruas da COTAHIST (preço ajustado = fechamento, um
segmento). O retorno dessa janela é o valor que o acionista recebeu na troca dividido pelo último fechamento, menos 1: a régua da
validação de 13/12 (validacao_e1.txt), agora pela regra programada. A COTAHIST é por código: a troca de código da incorporadora no
meio da janela não aparece aqui (aparece na parte 2).

Parte 2, opcional (``--janelas`` e ``--series``): roda a regra nas janelas de 3 meses da formação com as séries B3 de retorno total da
rodada (com a linhagem de código), linha a linha, e lista o retorno de cada uma ou o motivo da recusa.

Uso:
  python -I -X utf8 medir_saida.py <registro.csv> <saida_dir> --cotahist <parquet> [<parquet> ...] [--janelas <parquet> --series <parquet>]
"""
import argparse
import sys
from datetime import date
from pathlib import Path

import polars as pl


def _pacote():
    raiz = Path(__file__).resolve().parents[4]
    sys.path.insert(0, str(raiz))
    from marketdata.services import return_rules
    return return_rules


def barras_cotahist(arquivos, tickers, de, ate):
    t = pl.concat([pl.scan_parquet(a).select("date", "ticker", "close_per_unit", "quantity")
                   .filter(pl.col("ticker").is_in(tickers)).collect().with_columns(pl.col("date").cast(pl.String).str.slice(0, 10).str.to_date())
                   for a in arquivos], how="diagonal_relaxed")
    t = t.filter(pl.col("date").is_between(de, ate)).unique(["ticker", "date"], keep="first").sort("ticker", "date")
    return t.select(pl.concat_str([pl.col("ticker"), pl.lit(".B3")]).alias("provider_symbol"), "date", pl.col("close_per_unit").alias("close"),
                    pl.col("close_per_unit").alias("adjusted_close"), pl.lit(0).alias("adjustment_segment"),
                    pl.lit(None, pl.String).alias("break_reason"), pl.col("quantity").cast(pl.Float64).alias("volume"), pl.lit(0.0).alias("cash_per_share"),
                    pl.col("ticker").alias("source_ticker"))


def parte1(rr, reg, arquivos):
    reg = rr._load(reg)
    # o direito de subscrição do ativo recebido e o dia em que ele passa a valer vêm depois do dia medido aqui: só a parte 2 os lê
    reg = reg.with_columns(pl.lit(None, pl.String).alias(c) for c in reg.columns if c.startswith(("direito_", "ativo_desde")))
    simbolos = set(reg["simbolo_b3"]) | set(reg["simbolo_incorporadora"].drop_nulls()) | set(reg["simbolo_incorporadora_2"].drop_nulls())
    tickers = sorted(s.removesuffix(".B3") for s in simbolos if s)
    barras = barras_cotahist(arquivos, tickers, date(2008, 1, 1), date(2100, 1, 1))
    linhas = []
    for x in reg.iter_rows(named=True):
        base = {"company_id": x["company_id"], "simbolo_b3": x["simbolo_b3"], "tipo": x["tipo"]}
        if x["tipo"] == "sem_documento":
            linhas.append({**base, "situacao": "NA com causa"})
            continue
        # a janela sai no primeiro pregão a partir do fim do trimestre seguinte: um pregão depois disso já é de outra companhia no mesmo código (a JSL
        # nova, JSLG3 desde 11/2020)
        ate = pl.lit(x["formation_date"]).dt.offset_by("3mo").dt.month_end() + pl.duration(days=7)
        proprio = barras.filter((pl.col("provider_symbol") == x["simbolo_b3"]) & (pl.col("date") > x["formation_date"]) & (pl.col("date") <= ate)).sort("date")
        if not proprio.height:
            linhas.append({**base, "situacao": "sem pregão da companhia na COTAHIST depois da formação"})
            continue
        d = proprio["date"][-1]
        ativos = [s for s in (x["simbolo_incorporadora"], x["simbolo_incorporadora_2"]) if s] if x["tipo"] == "troca" else []
        saida = d
        for s in ativos:
            seguinte = barras.filter((pl.col("provider_symbol") == s) & (pl.col("date") >= d))["date"]
            saida = max(saida, seguinte.min()) if seguinte.len() else saida
        dias = barras.filter(pl.col("date") >= saida).group_by("date").agg(pl.col("provider_symbol")).sort("date")
        dias = dias.filter(pl.col("provider_symbol").list.set_intersection(pl.lit(ativos)).list.len() == len(ativos)) if ativos else dias
        saida = dias["date"][0] if dias.height else saida
        janela = pl.DataFrame([{"company_id": x["company_id"], "formation_date": x["formation_date"], "provider_symbol": x["simbolo_b3"],
                                "entry": d, "exit": saida}])
        b = barras.filter(~((pl.col("provider_symbol") == x["simbolo_b3"]) & (pl.col("date") > d)) & (pl.col("date") <= saida))
        # a janela de medição sai um dia depois do dia do valor (os ativos recebidos repetem a barra desse dia), para a companhia não
        # contar como "ainda negocia na saída"
        b = pl.concat([b, b.filter((pl.col("date") == saida) & (pl.col("provider_symbol") != x["simbolo_b3"]))
                       .with_columns(pl.col("date") + pl.duration(days=1))])
        janela = janela.with_columns(pl.col("exit") + pl.duration(days=1))
        if x.get("data_externo") and not ativos:
            # ativo só em outra bolsa (C1): a cotação de fora é a da saída da janela da formação, e a medição sai nesse dia
            janela = janela.with_columns(pl.lit(date.fromisoformat(x["data_externo"][:10])).alias("exit"))
        try:
            c = rr.delisting_corrections(reg.filter(pl.col("company_id") == x["company_id"]), janela, b).row(0, named=True)
            linhas.append({**base, "ultimo_pregao": str(d), "ultimo_fechamento": proprio["close"][-1], "dia_do_valor": str(saida), "dias_ate_o_valor": (saida - d).days,
                           "valor_recebido": c["exit_adjusted"], "razao": c["exit_adjusted"] / c["entry_adjusted"], "situacao": "ok",
                           "evidencia": c["evidence"]})
        except ValueError as e:
            linhas.append({**base, "ultimo_pregao": str(d), "ultimo_fechamento": proprio["close"][-1], "situacao": f"recusada: {e}"})
    return pl.DataFrame(linhas, infer_schema_length=None)


def parte2(rr, reg, janelas, series):
    w = pl.read_parquet(janelas)
    b = pl.read_parquet(series)
    reg = rr._load(reg)
    linhas = []
    for x in reg.iter_rows(named=True):
        base = {"company_id": x["company_id"], "formation_date": str(x["formation_date"]), "tipo": x["tipo"]}
        try:
            c = rr.delisting_corrections(reg.filter(pl.col("company_id") == x["company_id"]), w, b).row(0, named=True)
            linhas.append({**base, "correction_type": c["correction_type"], "retorno": c["return"], "situacao": "ok", "evidencia": c["evidence"]})
        except ValueError as e:
            linhas.append({**base, "situacao": f"recusada: {e}"})
    return pl.DataFrame(linhas, infer_schema_length=None)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("registro")
    p.add_argument("saida")
    p.add_argument("--cotahist", nargs="+", required=True)
    p.add_argument("--janelas")
    p.add_argument("--series")
    a = p.parse_args()
    rr = _pacote()
    reg = pl.read_csv(a.registro, infer_schema=False)
    out = Path(a.saida)
    out.mkdir(parents=True, exist_ok=True)
    pend = rr.registry_pending(reg)
    pend.write_csv(out / "pendencias_registro.csv")
    m = parte1(rr, reg, a.cotahist)
    m.write_csv(out / "medicao_ultimo_fechamento.csv")
    print(f"pendências do registro: {pend.height}")
    print(m.group_by("situacao").len().sort("len", descending=True))
    if "razao" in m.columns:
        fora = m.filter((pl.col("situacao") == "ok") & ((pl.col("razao") - 1).abs() > 0.04)).select("company_id", "simbolo_b3", "tipo", "razao")
        print("fora de ±4% do último fechamento:")
        print(fora)
    if a.janelas and a.series:
        j = parte2(rr, reg, a.janelas, a.series)
        j.write_csv(out / "medicao_janelas_rodada.csv")
        print(j.group_by("situacao").len().sort("len", descending=True))


if __name__ == "__main__":
    main()
