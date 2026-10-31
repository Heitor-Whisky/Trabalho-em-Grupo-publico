"""Duas tabelas que a camada de leitura usa para responder sem informação futura. A leitura não as gera: vêm daqui, uma vez por release.

Executar da raiz: python data/audits/instrumento_20261031/gerar_colunas_e_conhecimento.py
- colunas_v17.csv: a classe de cada coluna do painel (marketdata/fundamentals/columns.py), lendo da linhagem quais variáveis têm célula contábil;
- conhecimento_celulas_v17.parquet: as células contábeis conhecidas depois do knowledge_date da linha. known_from é o máximo entre result_available_from e a data de entrega de cada documento da
  célula em documents_v16. A segunda fonte não depende da coluna de disponibilidade: ela acha o que a coluna não marca (a conta 2.03.09 da v17 entrou depois da linhagem).
  equity_controlling e equity_noncontrolling_gate herdam a data de equity_total, porque saem dele e a linhagem deles não cita os documentos do operando.
Só lê. Falha se um documento citado na linhagem não estiver em documents_v16, fora dos dois em SUBSTITUIDOS: versões anteriores de ITR, trocadas por RAD na v15, que só aparecem como componentes de
trimestres seguintes. Entregues antes deles, não limitam a data da célula.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.fundamentals.columns import classify
from marketdata.fundamentals.release import open_release

O = Path(__file__).resolve().parent
DOCUMENTS = Path("data/audits/v16_20261028/documents_v16.parquet")
KEY = ["company_id", "reference_date", "variable"]
SUBSTITUIDOS = {"BR_CVM_005410|ITR|2018-03-31|1|73346", "BR_CVM_004170|ITR|2019-06-30|2|85973"}
EQUITY_CHILDREN = ["equity_controlling", "equity_noncontrolling_gate"]


def main():
    release = open_release("v17")
    lineage = pl.scan_parquet(release.path("lineage"))
    variables = set(lineage.select("variable").unique().collect()["variable"].to_list())
    columns = list(pl.read_parquet_schema(release.path("panel")))
    classes = pl.DataFrame({"coluna": columns, "classe": [classify(c, variables) for c in columns]})
    classes.write_csv(O / "colunas_v17.csv")
    documents = pl.read_parquet(DOCUMENTS, columns=["document_key", "filing_date"]).with_columns(pl.col("filing_date").cast(pl.String).str.slice(0, 10))
    cells = (lineage.filter(pl.col("value").is_not_null()).select(*KEY, "knowledge_date", "result_available_from", "component_documents")
             .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("knowledge_date").cast(pl.String).str.slice(0, 10), pl.col("result_available_from").cast(pl.String).str.slice(0, 10)).collect())
    used = cells.select(*KEY, "component_documents").explode("component_documents").drop_nulls("component_documents").rename({"component_documents": "document_key"})
    joined = used.join(documents, on="document_key", how="left")
    missing = joined.filter(pl.col("filing_date").is_null() & ~pl.col("document_key").is_in(sorted(SUBSTITUIDOS)))["document_key"].unique()
    latest = joined.group_by(KEY).agg(pl.col("filing_date").max().alias("documents_filed"))
    known = (cells.join(latest, on=KEY, how="left").with_columns(pl.max_horizontal("knowledge_date", "result_available_from", "documents_filed").alias("known_from"))
             .filter(pl.col("known_from") > pl.col("knowledge_date")).select(*KEY, "known_from"))
    inherited = [known.filter(pl.col("variable").str.starts_with("equity_total")).with_columns(pl.col("variable").str.replace("equity_total", child, literal=True)) for child in EQUITY_CHILDREN]
    known = pl.concat([known, *inherited]).filter(pl.col("variable").is_in(sorted(variables))).group_by(KEY).agg(pl.col("known_from").max()).sort(KEY)
    known.write_parquet(O / "conhecimento_celulas_v17.parquet")
    availability = pl.read_parquet("data/exports/v17_20261030/disponibilidade_temporal.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    summary = {"colunas": dict(classes.group_by("classe").len().sort("classe").iter_rows()), "celulas_com_valor": cells.height, "celulas_conhecidas_depois": known.height,
               "variaveis_afetadas": known["variable"].n_unique(), "companhias_afetadas": known["company_id"].n_unique(), "documentos_sem_data": missing.len(),
               "na_tabela_de_disponibilidade": availability.height, "fora_dela": known.join(availability, on=KEY, how="anti").height,
               "fora_dela_por_variavel": dict(known.join(availability, on=KEY, how="anti").group_by("variable").len().sort("len", descending=True).head(14).iter_rows())}
    (O / "resumo_colunas_e_conhecimento.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))
    if missing.len():
        raise SystemExit(f"{missing.len()} documentos da linhagem fora de documents_v16: {missing.head(4).to_list()}")


if __name__ == "__main__":
    main()
