"""Leva ao registro dos controles de estresse só as causas propostas que ainda valem na base nova.

    python versionado/audits/causas_estresse_20261223/registrar_causas.py <pasta de --saida do quality-gate> [--gravar <registro.json>]

As causas de causas_propostas.csv foram lidas sobre a v17. Uma causa só entra se a saída do portão tem o caso com o mesmo controle, a mesma companhia, a mesma
data e o mesmo valor (dentro de ``tolerancia``, na unidade do controle): um valor que mudou na rodada é outro caso e precisa de leitura nova. Escreve na pasta do
portão causas_que_nao_batem.csv, com o motivo, e casos_sem_causa.csv. Sem ``--gravar``, só conta. ``--gravar`` acrescenta ao registro, sem trocar causa que já está nele."""
import argparse
import json
from pathlib import Path

import polars as pl

from marketdata.validation.stress_controls import load_causes

PROPOSTAS = Path(__file__).with_name("causas_propostas.csv")
CASO = ["controle", "company_id", "data"]


def casos_do_portao(pasta: Path) -> pl.DataFrame:
    """Todos os casos das tabelas ``*_estresse_<controle>.parquet`` do portão: controle, company_id, data, valor (texto), causa."""
    partes = [pl.read_parquet(p).select(pl.lit(p.stem.split("_estresse_", 1)[1]).alias("controle"), "company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("data"),
                                        pl.col("valor").cast(pl.String) if "valor" in pl.read_parquet_schema(p) else pl.lit(None, pl.String).alias("valor"), pl.col("causa").cast(pl.String))
              for p in sorted(Path(pasta).glob("*_estresse_*.parquet"))]
    if not partes:
        raise SystemExit(f"sem tabelas dos controles de estresse em {pasta}")
    return pl.concat(partes)


def mesmo_valor(proposto: str, atual, tolerancia: float) -> bool:
    if atual is None:
        return False
    try:
        return abs(float(proposto) - float(atual)) <= tolerancia
    except ValueError:  # data de conhecimento
        return proposto[:10] == atual[:10]


def separar(propostas: pl.DataFrame, casos: pl.DataFrame) -> tuple:
    """(causas que valem, causas que não batem com o motivo, casos que seguem sem causa)."""
    junto = propostas.join(casos.select(*CASO, pl.col("valor").alias("valor_atual"), pl.lit(True).alias("_ha")), on=CASO, how="left", validate="1:1")
    motivo = [None if r["_ha"] and mesmo_valor(r["valor"], r["valor_atual"], float(r["tolerancia"])) else "o valor mudou" if r["_ha"] else "o caso não existe mais" for r in junto.iter_rows(named=True)]
    junto = junto.drop("_ha").with_columns(pl.Series("motivo", motivo, dtype=pl.String))
    valem = junto.filter(pl.col("motivo").is_null())
    return valem, junto.filter(pl.col("motivo").is_not_null()), casos.filter(pl.col("causa").is_null()).join(valem, on=CASO, how="anti")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("portao", type=Path)
    p.add_argument("--gravar", type=Path)
    a = p.parse_args()
    valem, fora, abertos = separar(pl.read_csv(PROPOSTAS, infer_schema=False), casos_do_portao(a.portao))
    fora.write_csv(a.portao / "causas_que_nao_batem.csv")
    abertos.write_csv(a.portao / "casos_sem_causa.csv")
    novas = 0
    if a.gravar:
        registro = json.loads(a.gravar.read_text("utf8"))
        ja = {(c["controle"], c["company_id"], str(c["data"])[:10]) for c in load_causes(a.gravar)}
        entram = [r for r in valem.select(*CASO, "causa", "documento").iter_rows(named=True) if tuple(r[c] for c in CASO) not in ja]
        registro["causas"] = registro.get("causas", []) + entram
        a.gravar.write_text(json.dumps(registro, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        load_causes(a.gravar)
        novas = len(entram)
    print(json.dumps({"propostas": valem.height + fora.height, "valem": valem.height, "nao_batem": fora.height, "casos_sem_causa": abertos.height, "gravadas": novas}))


if __name__ == "__main__":
    main()
