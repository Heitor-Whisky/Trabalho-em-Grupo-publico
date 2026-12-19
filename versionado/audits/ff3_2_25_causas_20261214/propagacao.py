"""As tabelas depois da v2_06 e do e02 só propagam as mudanças deles: cada linha diferente (``conferir`` + ``linhas``) é explicada por uma linha de
acoes_diarias com causa (mesma companhia e data, ou mesmo mês), por um documento que o e02 mudou (acoes_docs_emitidas ou _temporal) da companhia, por um
evento inferido que trocou de lugar, ou por diferença só depois do 12º algarismo significativo (o fator de ajuste da camada da 2.24, já aceito no conferir).

Uso: python propagacao.py <pasta conferencia/linhas> <acoes_diarias_causas.parquet> <saida.csv>
"""
import sys
from pathlib import Path

import polars as pl

INFERIDOS = {"BR_CVM_016101", "BR_CVM_025232"}       # eventos inferidos que trocam de lugar (atribuicao/eventos_inferidos_mudados.csv)
TABELAS = {"camada__base_diaria": ("data", ["data", "ticker"]), "dados__base_mestre_diaria": ("data", ["data", "ticker"]),
           "camada__mktcap_mensal": ("ano_mes", None), "dados__capitalizacao_documental": ("ano_mes", None),
           "camada__conferencia_b3_atual": (None, None), "dados__acoes_docs_emitidas_temporal": (None, None),
           "dados__reconciliacao_quantidades": (None, None), "camada__eventos_aplicados": (None, None)}


def so_12_algarismos(df: pl.DataFrame, chave: list) -> pl.Series:
    """Par pacote/referência pela chave que só difere nos floats depois do 12º algarismo significativo."""
    cols = [c for c in df.columns if c not in chave + ["lado"]]
    t = df.with_columns([pl.col(c).round_sig_figs(12) for c in cols if df.schema[c] == pl.Float64])
    a = t.filter(pl.col("lado") == "so_no_pacote").drop("lado")
    b = t.filter(pl.col("lado") == "so_na_referencia").drop("lado")
    iguais = a.join(b, on=a.columns, how="semi", nulls_equal=True).select(chave).with_columns(pl.lit(True).alias("_12"))
    return df.join(iguais, on=chave, how="left")["_12"].fill_null(False)


def main() -> int:
    pasta, causas, saida = Path(sys.argv[1]), pl.read_parquet(sys.argv[2]), Path(sys.argv[3])
    dia = causas.select("company_id", "data").unique().with_columns(pl.lit(True).alias("_d"))
    mes = causas.select("company_id", pl.col("data").dt.strftime("%Y-%m").alias("ano_mes")).unique().with_columns(pl.lit(True).alias("_m"))
    e02 = set(pl.read_parquet(pasta / "dados__acoes_docs_emitidas.parquet")["company_id"]) | set(pl.read_parquet(pasta / "dados__acoes_docs_emitidas_temporal.parquet")["company_id"])
    ad = set(causas["company_id"])
    out = []
    for nome, (tempo, chave) in TABELAS.items():
        df = pl.read_parquet(pasta / f"{nome}.parquet")
        if "company_id" not in df.columns:                   # eventos_aplicados: pelo ticker dos inferidos que trocam de lugar
            df = df.with_columns(pl.lit("BR_CVM_016101").alias("company_id"))
        if tempo == "data":
            k = df.join(dia, on=["company_id", "data"], how="left")["_d"].fill_null(False)
        elif tempo == "ano_mes":
            k = df.join(mes, on=["company_id", "ano_mes"], how="left")["_m"].fill_null(False)
        else:
            k = df["company_id"].is_in(list(ad))
        e = df["company_id"].is_in(list(e02))
        i = df["company_id"].is_in(list(INFERIDOS))
        d12 = so_12_algarismos(df, chave) if chave else pl.Series([False] * df.height)
        sem = ~(k | e | i | d12)
        out.append({"tabela": nome, "linhas": df.height, "acoes_diarias": int(k.sum()), "e02": int(e.sum()), "inferido": int(i.sum()),
                    "so_12_algarismos": int(d12.sum()), "sem_explicacao": int(sem.sum()),
                    "companhias_sem_explicacao": ";".join(sorted(set(df.filter(sem)["company_id"])))})
    r = pl.DataFrame(out)
    r.write_csv(saida)
    print(r)
    return 0 if r["sem_explicacao"].sum() == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
