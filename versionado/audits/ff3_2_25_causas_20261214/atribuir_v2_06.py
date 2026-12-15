"""Causa de cada linha que a v2_06 da FF3 2.25 muda em relação à 2.24, a partir das variantes de ``variantes_v2_06.py``.

Para cada linha de acoes_diarias (companhia, espécie, data) que difere entre "2_25" e "2_24", uma regra "mexe" na linha se, com só ela
desligada, a linha volta a ser outra (difere da "2_25"). Causa única: uma regra só mexe. Conjunta: mais de uma. Nenhuma sozinha: a linha
só muda com duas ou mais regras juntas (nenhuma desligada sozinha a desfaz). O mesmo para as âncoras (conferencia_ancoras, pelo tratamento)
e para os eventos inferidos.

Uso: python atribuir_v2_06.py <pasta_variantes> <pasta_saida>
"""
import json
import sys
from pathlib import Path

import polars as pl

CHAVE = ["company_id", "especie", "data"]
VALORES = ["emitidas", "tesouraria", "circulacao", "data_tes", "marca_tesouraria"]


def texto(df: pl.DataFrame, cols: list, nome: str) -> pl.DataFrame:
    exprs = [(pl.col(c).round_sig_figs(12) if df.schema[c] in (pl.Float64, pl.Float32) else pl.col(c)).cast(pl.String).fill_null("<nulo>")
             for c in cols]
    return df.select(*[c for c in df.columns if c not in cols], pl.concat_str(exprs, separator="|").alias(nome))


def variantes(pasta: Path) -> list:
    return sorted(p.name for p in pasta.iterdir() if (p / "variante.json").exists() and p.name not in ("2_25", "2_24"))


def segmentos(df: pl.DataFrame) -> pl.DataFrame:
    """Dias seguidos (na ordem da série) da mesma companhia, espécie e causa viram um trecho."""
    df = df.sort(CHAVE).with_columns(
        (pl.col("causa") != pl.col("causa").shift(1).over(["company_id", "especie"])).fill_null(True).cum_sum().alias("_t"))
    return df.group_by("company_id", "especie", "_t", "causa").agg(
        pl.col("data").min().alias("inicio"), pl.col("data").max().alias("fim"), pl.len().alias("dias"),
        pl.col("v_2_24").first().alias("primeiro_2_24"), pl.col("v_2_25").first().alias("primeiro_2_25")).drop("_t").sort("company_id", "especie", "inicio")


def acoes(pasta: Path, nomes: list) -> pl.DataFrame:
    ler = lambda n: texto(pl.read_parquet(pasta / n / "acoes_diarias.parquet").select(CHAVE + VALORES), VALORES, f"v_{n}")
    base = ler("2_25").join(ler("2_24"), on=CHAVE, how="full", coalesce=True)
    mud = base.filter(pl.col("v_2_25").fill_null("<sem>") != pl.col("v_2_24").fill_null("<sem>"))
    for n in nomes:
        mud = mud.join(ler(n), on=CHAVE, how="left")
    mexe = [pl.when(pl.col(f"v_{n}").fill_null("<sem>") != pl.col("v_2_25").fill_null("<sem>")).then(pl.lit(n.removeprefix("sem_"))) for n in nomes]
    mud = mud.with_columns(pl.concat_list(mexe).list.drop_nulls().alias("_m"))
    mud = mud.with_columns(pl.when(pl.col("_m").list.len() == 0).then(pl.lit("nenhuma_sozinha"))
                           .when(pl.col("_m").list.len() == 1).then(pl.col("_m").list.first())
                           .otherwise(pl.lit("conjunta:") + pl.col("_m").list.sort().list.join("+")).alias("causa"))
    return mud.drop("_m")


def ancoras(pasta: Path, nomes: list) -> pl.DataFrame:
    k = ["company_id", "especie", "data", "fonte", "ancora"]

    def ler(n):
        d = pl.read_parquet(pasta / n / "conferencia_ancoras.parquet")
        return d.group_by(k).agg(pl.col("tratamento").sort().str.join("+").alias(f"t_{n}"))
    base = ler("2_25").join(ler("2_24"), on=k, how="full", coalesce=True)
    mud = base.filter(pl.col("t_2_25").fill_null("<ausente>") != pl.col("t_2_24").fill_null("<ausente>"))
    for n in nomes:
        mud = mud.join(ler(n), on=k, how="left")
    mexe = [pl.when(pl.col(f"t_{n}").fill_null("<ausente>") != pl.col("t_2_25").fill_null("<ausente>")).then(pl.lit(n.removeprefix("sem_"))) for n in nomes]
    mud = mud.with_columns(pl.concat_list(mexe).list.drop_nulls().list.sort().list.join("+").alias("regras_que_mexem"))
    return mud.select(k + ["t_2_24", "t_2_25", "regras_que_mexem"])


def inferidos(pasta: Path, nomes: list) -> list:
    ler = lambda n: {tuple(map(str, r)) for r in pl.read_parquet(pasta / n / "eventos_inferidos.parquet").rows()}
    a, b = ler("2_25"), ler("2_24")
    out = []
    for lado, conj in (("so_2_25", a - b), ("so_2_24", b - a)):
        for r in sorted(conj):
            out.append({"lado": lado, "evento": "|".join(r),
                        "regras_que_mexem": "+".join(n.removeprefix("sem_") for n in nomes if (r in ler(n)) != (r in a))})
    return out


def main() -> int:
    pasta, saida = Path(sys.argv[1]), Path(sys.argv[2])
    saida.mkdir(parents=True, exist_ok=True)
    nomes = variantes(pasta)
    mud = acoes(pasta, nomes)
    seg = segmentos(mud)
    seg.write_csv(saida / "acoes_diarias_trechos.csv")
    mud.select(CHAVE + ["causa"]).write_parquet(saida / "acoes_diarias_causas.parquet")
    anc = ancoras(pasta, nomes)
    anc.write_csv(saida / "ancoras_mudadas.csv")
    inf = inferidos(pasta, nomes)
    pl.DataFrame(inf, schema=["lado", "evento", "regras_que_mexem"]).write_csv(saida / "eventos_inferidos_mudados.csv")
    resumo = {
        "variantes": nomes,
        "linhas_mudadas": mud.height,
        "por_causa": {r["causa"]: {"linhas": r["linhas"], "companhias": r["companhias"]} for r in
                      mud.group_by("causa").agg(pl.len().alias("linhas"), pl.col("company_id").n_unique().alias("companhias"))
                      .sort("linhas", descending=True).iter_rows(named=True)},
        "trechos": seg.height,
        "ancoras_mudadas": anc.height,
        "ancoras_por_regra": {r["regras_que_mexem"] or "nenhuma_sozinha": r["len"] for r in anc.group_by("regras_que_mexem").len().sort("len", descending=True).iter_rows(named=True)},
        "eventos_inferidos": inf,
    }
    (saida / "resumo_causas_v2_06.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in resumo.items() if k != "eventos_inferidos"}, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
