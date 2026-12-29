"""Escreve a coluna ``leitura`` da fila do mercado estendido com o que as séries canônicas da B3 provam.

    python -I ler_fila.py --fila fila_mercado.csv --series series_b3.parquet --registro registro_deslistagem.csv --lidas lidas.csv --saida fila_lida.csv

Só em ensaio, ``--nao-listado 2026-12`` escreve a causa nas quebras por provento do mês que a B3 ainda não listou. Na definitiva, não use: o mês já tem
de estar na coleta, e a quebra que sobrar é lida uma a uma.

O que a série não prova sai em branco e é listado: essas linhas são lidas por pessoa e escritas em ``lidas.csv`` (tipo, item, leitura). A cadeia para em linha
vazia, então nada passa sem leitura. Lê os arquivos e só grava ``--saida``.
"""
import argparse
from pathlib import Path

import polars as pl

POUCO = 60  # pregões nos doze meses até o corte: abaixo disso um mês sem negócio é comum


def argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for nome in ("fila", "series", "registro", "lidas", "saida"):
        p.add_argument(f"--{nome}", type=Path, required=True)
    p.add_argument("--nao-listado", metavar="AAAA-MM", default="")
    return p.parse_args()


def quebra(barras: pl.DataFrame, data) -> str:
    """O dia em que o número de distribuição mudou sem provento na série antiga."""
    dia = barras.filter(pl.col("date") == data)
    if dia.is_empty():
        return ""
    d = dia.row(0, named=True)
    if d["cash_event"] and not d["event_break"]:
        return f"Provento registrado na série canônica: R$ {d['cash_per_share']:.6f} por ação, ex em {data}. O retorno da cadeia sai dela."
    return ""


def parada(barras: pl.DataFrame, data, saida: list) -> str:
    """O símbolo sem pregão depois do corte."""
    ultimo = barras["date"].max()
    if ultimo > data:
        return ""
    if saida:
        return f"Saída já registrada em registro_deslistagem.csv, formação de {', '.join(saida)}. Último pregão em {ultimo}."
    n = barras.filter(pl.col("date").is_between(pl.lit(data).dt.offset_by("-12mo"), data)).height
    if n < POUCO:
        return f"Papel de pouco negócio: {n} pregões nos doze meses até {data}, o último em {ultimo}. A falta de pregão não prova saída da bolsa."
    return ""


def main() -> None:
    a = argumentos()
    if a.saida.exists():
        raise SystemExit(f"{a.saida} já existe")
    fila = pl.read_csv(a.fila, infer_schema_length=0)
    series = pl.read_parquet(a.series, columns=["provider_symbol", "date", "cash_event", "cash_per_share", "event_break"])
    registro = pl.read_csv(a.registro, infer_schema_length=0)
    lidas = {(t, i): texto for t, i, texto in pl.read_csv(a.lidas, infer_schema_length=0).select("tipo", "item", "leitura").iter_rows()}
    textos = []
    for tipo, item, data, achado in fila.select("tipo", "item", pl.col("data").str.to_date(), "achado").iter_rows():
        b3 = item.removesuffix(".SA").removesuffix(".B3") + ".B3"
        barras = series.filter(pl.col("provider_symbol") == b3)
        texto = lidas.get((tipo, b3), "")
        if not texto and not barras.is_empty():
            if tipo == "quebra_de_segmento":
                texto = quebra(barras, data)
            elif tipo == "sem_barra_nova":
                texto = parada(barras, data, registro.filter(pl.col("simbolo_b3") == b3)["formation_date"].to_list())
        if not texto and a.nao_listado and f"{data:%Y-%m}" == a.nao_listado and achado.startswith("unrecorded_cash_event"):
            texto = f"Ensaio: a B3 ainda não listou os proventos de {a.nao_listado}. O dia ex veio da letra do pregão, sem valor; a janela fica sem retorno da B3."
        textos.append(texto)
    saida = fila.with_columns(pl.Series("leitura", textos, dtype=pl.String))
    saida.write_csv(a.saida)
    vazias = saida.filter(pl.col("leitura") == "")
    print(f"{saida.height} linhas, {saida.height - vazias.height} lidas, {vazias.height} em branco")
    for linha in vazias.select("tipo", "item", "data").iter_rows():
        print("em branco:", *linha)


if __name__ == "__main__":
    main()
