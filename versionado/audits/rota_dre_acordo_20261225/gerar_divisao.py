"""Lista as janelas em que a divisão do lucro foi corrigida e as em que o publicado dá todo o lucro aos controladores, para o acordo da rota única não juntar as duas.

Uso:
    python versionado/audits/rota_dre_acordo_20261225/gerar_divisao.py [--gravar]
    python versionado/audits/rota_dre_acordo_20261225/gerar_divisao.py --ler <contas_na_data.parquet> <contas_reapresentadas.parquet> <controles.parquet>

Sem argumento, confere que a chave ``agreement.owner_split`` de ``versionado/live/rota_dre.json`` é a que sai de ``divisao.csv``; ``--gravar`` a escreve. ``--ler`` refaz ``divisao.csv``
com as contas da etapa ``basic`` nas duas visões e os controles da prova B1. O mecanismo e o critério estão em LEIA_ME.md.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRA = RAIZ / "versionado/live/rota_dre.json"
CSV = PASTA / "divisao.csv"
FOLGA, RELATIVA = 4000, 0.001  # reais e fração: a folga do acordo
TAMANHO = 20  # caracteres do canonical_id, como nas regras
CLASSES = {"corrigida": "corrected", "sem divisão": "undivided"}


def ler(contas, reapresentadas, controles):
    """Grava divisao.csv: as janelas das duas classes, só das companhias que têm as duas."""
    import polars as pl
    janela = ["company_id", "document_id", "filing_version", "start_date", "end_date"]
    linhas = pl.concat([pl.scan_parquet(f).filter((pl.col("statement_type") == "DRE") & pl.col("account_code").is_in(["3.11", "3.11.01"]))
                        .select("canonical_id", *janela, "consolidated", "account_code", pl.col("analytic_value").cast(pl.Float64).alias("publicado")).collect()
                        for f in (contas, reapresentadas)]).unique("canonical_id")
    tratadas = {"canonical_id": [], "tratado": []}
    for ident, historico in (pl.scan_parquet(controles).filter(pl.col("canonical_id").is_in(linhas["canonical_id"].implode()))
                             .select("canonical_id", "treatment_timeline").collect().iter_rows()):
        ultimo = max(json.loads(historico), key=lambda x: x["available_date"])
        vale = ultimo["analytic_value"] is not None and ultimo["quality_status"] == "available" and not ultimo["control_restrictions"]
        tratadas["canonical_id"].append(ident)
        tratadas["tratado"].append(float(ultimo["analytic_value"]) if vale else None)
    tratadas = pl.DataFrame(tratadas, schema={"canonical_id": pl.String, "tratado": pl.Float64}).with_columns(tem=True)
    linhas = linhas.join(tratadas, on="canonical_id", how="left").with_columns(valor=pl.when(pl.col("tem")).then("tratado").otherwise("publicado"))

    def conta(consolidado, codigo, nome):
        return (linhas.filter((pl.col("consolidated") == consolidado) & (pl.col("account_code") == codigo))
                .select(*janela, pl.col("canonical_id").alias("id_" + nome), pl.col("publicado").alias(nome + "_publicado"), pl.col("valor").alias(nome)))
    tabela = (conta(True, "3.11.01", "controladores").join(conta(True, "3.11", "total"), on=janela, how="left").join(conta(False, "3.11", "individual"), on=janela, how="left"))

    def difere(a, b):
        return (pl.col(a) - pl.col(b)).abs() > pl.max_horizontal(pl.lit(float(FOLGA)), RELATIVA * pl.max_horizontal(pl.col(a).abs(), pl.col(b).abs()))
    mudou = pl.col("controladores") != pl.col("controladores_publicado")
    tabela = tabela.with_columns(classe=pl.when(mudou & ~difere("controladores", "individual")).then(pl.lit("corrigida"))
                                 .when(~mudou & ((pl.col("controladores") - pl.col("total")).abs() <= FOLGA) & difere("controladores", "individual")).then(pl.lit("sem divisão"))).drop_nulls("classe")
    tabela = tabela.filter(pl.col("classe").n_unique().over("company_id") == 2).sort(*janela)
    campos = ["classe", *janela, "id_controladores", "controladores_publicado", "controladores", "total", "individual"]
    with open(CSV, "w", encoding="utf8", newline="") as f:
        saida = csv.writer(f, lineterminator="\n")
        saida.writerow(campos)
        saida.writerows([format(v, ".0f") if isinstance(v, float) else v for v in linha] for linha in tabela.select(campos).iter_rows())
    print(tabela.group_by("classe").len().sort("classe").rows(), tabela["company_id"].n_unique(), "companhias")


def divisao():
    """{companhia: {corrected, undivided}} com os primeiros caracteres de cada linha dos controladores."""
    saida = defaultdict(lambda: {v: set() for v in CLASSES.values()})
    with open(CSV, encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            saida[r["company_id"]][CLASSES[r["classe"]]].add(r["id_controladores"][:TAMANHO])
    return {c: {k: sorted(v) for k, v in sorted(x.items())} for c, x in sorted(saida.items())}


def main(argumentos):
    if argumentos[:1] == ["--ler"]:
        ler(*argumentos[1:])
        return
    texto = REGRA.read_text("utf8")
    regra = json.loads(texto)
    esperada = divisao()
    if argumentos == ["--gravar"]:
        regra["agreement"]["owner_split"] = esperada
        REGRA.write_text(json.dumps(regra, ensure_ascii=False, indent=1), "utf8")
        return
    if regra["agreement"].get("owner_split") != esperada:
        raise SystemExit("rota_dre.json não é o que divisao.csv dá: rode com --gravar")
    print(len(esperada), "companhias, igual")


if __name__ == "__main__":
    main(sys.argv[1:])
