"""v15, fase 2: as versões baixadas do RAD (coletar.py) no formato das partições publicadas, para o motor PIT.

Cada versão anterior à sobrevivente vira linhas como as que os dados abertos da CVM teriam se a guardassem, pelo mesmo tratamento
(marketdata.services.accounting_treatment.AccountingTreatment): mesma chave, canonical_id, quality_status, analytic_value e flow_basis.
Os campos de origem apontam para o pacote reduzido do RAD (source_file, source_sha256) e a data de entrega da versão é a data da
listagem do RAD (filing_date). Ficam as janelas de um documento nos dados abertos: as que terminam na data de referência (ÚLTIMO) e as
comparativas de até um ano antes (PENÚLTIMO); o terceiro ano das DFPs antigas sai. DMPL fica de fora, como no leitor.

Conferência: a versão sobrevivente da amostra (validacao.parquet do coletar.py) passa pelo mesmo caminho e tem de reproduzir as
linhas publicadas do mesmo documento (mesmo canonical_id e mesmo valor). Diferenças são listadas por documento em conferencia.parquet;
um documento cuja sobrevivente não confere bloqueia os documentos da mesma empresa e do mesmo formato (antigo até 2023, novo a partir
de 2024) só se a diferença não for explicada (cabeçalhos zerados do LPA).

Saídas (pasta --saida, padrão C:/motor_execucoes/rad_versoes_20261024/contabil):
- accounting_released/rad_{dfp,itr}_{ano}.parquet: as linhas das versões anteriores, no esquema das partições publicadas;
- conferencia.parquet e montagem.json (recibo: pacotes, linhas, conferência).

Uso: python montar_versoes.py [--coleta PASTA] [--saida PASTA] [--registro ARQUIVO]
"""
import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from marketdata.services.accounting_treatment import AccountingTreatment  # noqa: E402
from marketdata.sources.cvm import rad_versions as rv  # noqa: E402
from marketdata.utils.files import atomic_write_parquet  # noqa: E402

COLLECTION = Path("C:/motor_execucoes/rad_versoes_20261024")
DOCUMENTS = ROOT / "data/audits/v12_20261016/documents_v12.parquet"
RELEASED = ROOT / "data/research/round5/accounting_released"
COMPARATIVE_DAYS = 400  # a comparative window ends one year before the reference; the DFP's third year (two years) stays out
STATEMENTS = set(rv.STATEMENT.values())


def raw_rows(parsed, record, cnpj, package, digest):
    """One version's parse as the raw frame of the CVM parser (the columns AccountingTreatment reads)."""
    ref = record["reference_date"]
    oldest = (date.fromisoformat(ref) - timedelta(days=COMPARATIVE_DAYS)).isoformat()
    xml = next(n for n in sorted(rv.zipfile.ZipFile(rv.io.BytesIO(package.read_bytes())).namelist())
               if rv.NEW_XML.search(n) or n == "InfoFinaDFin.xml")
    out = []
    for n, r in enumerate(parsed["rows"]):
        if r["end_date"] < oldest or r["end_date"] > ref:
            continue
        out.append({"company_id": record["company_id"], "cd_cvm": record["cd_cvm"], "cnpj": cnpj, "document_id": record["sequence"],
                    "document_type": record["document_type"], "period_type": "ANNUAL" if record["document_type"] == "DFP" else "QUARTERLY",
                    "reference_date": ref, "filing_version": int(record["version"]), "statement_type": r["statement_type"],
                    "consolidated": r["consolidated"], "account_code": r["account_code"], "start_date": r["start_date"],
                    "end_date": r["end_date"], "exercise_order": "ÚLTIMO" if r["end_date"] == ref else "PENÚLTIMO",
                    "equity_column": None, "currency": "REAL", "scale": parsed["scale"], "account_name": r["account_name"],
                    "fixed_account": None, "filing_date": record["filing_date"], "source_file": str(package), "source_sha256": digest,
                    "source_csv": xml, "source_row": n, "value_original_text": format(r["value"], "f")})
    return out


def treated(rows, schema):
    frame = pl.DataFrame(rows, schema_overrides={"filing_version": pl.Int32, "source_row": pl.Int64, "start_date": pl.String,
                                                  "equity_column": pl.String, "fixed_account": pl.String}, infer_schema_length=None)
    canonical = AccountingTreatment().transform(frame)["canonical"]
    return canonical.select(list(schema)).cast(schema)


def released_document(record, cache={}):
    """The released rows of the document, from round5 or the later rounds' folders (companies added after round5, 2010, 2026). Each
    released file is read once, keeping only the documents the registry's surviving versions need (``wanted``, set by main)."""
    name = f"{record['document_type'].lower()}_{record['reference_date'][:4]}.parquet"
    if name not in cache:
        frames = []
        for path in [RELEASED / name, *sorted((ROOT / "data/research").glob(f"round*/**/accounting_released/{name}"))]:
            if path.exists():
                frames.append(pl.scan_parquet(path).filter(pl.col("document_id").is_in(sorted(released_document.wanted))).collect())
        cache.clear()  # the registry is sorted by type and date: a file is never needed again once the next one is read
        cache[name] = frames
    for frame in cache[name]:
        rows = frame.filter((pl.col("cd_cvm") == record["cd_cvm"]) & (pl.col("reference_date") == record["reference_date"])
                            & (pl.col("document_id") == record["sequence"]))
        if rows.height:
            return rows
    return None


def check(built, released):
    """Built surviving version against its released rows: same canonical_id and value (EPS header zeros the 2024+ XML leaves
    empty are counted apart; the released DMPL is not built)."""
    rel = released.filter(pl.col("statement_type").is_in(STATEMENTS) & pl.col("value_original_canonical").is_not_null())
    j = rel.select("canonical_id", "account_code", "value_original_canonical", "filing_date").join(
        built.select("canonical_id", pl.col("value_original_canonical").alias("built"), pl.col("filing_date").alias("built_date")),
        on="canonical_id", how="left")
    absent = j.filter(pl.col("built").is_null())
    zero_header = absent.filter(pl.col("value_original_canonical") == 0)
    extra = built.join(rel.select("canonical_id"), on="canonical_id", how="anti").filter(pl.col("value_original_canonical") != 0)
    return {"released": rel.height, "built": built.height, "absent": absent.height - zero_header.height, "absent_zero": zero_header.height,
            "different": j.filter(pl.col("built").is_not_null() & (pl.col("built") != pl.col("value_original_canonical"))).height,
            "extra_nonzero": extra.height,
            "filing_date_released": rel["filing_date"].unique().to_list()[:3], "filing_date_rad": built["filing_date"].unique().to_list()[:3],
            "examples": json.dumps({"absent": absent.filter(pl.col("value_original_canonical") != 0)["account_code"].head(5).to_list(),
                                    "extra": extra["account_code"].head(5).to_list()}, ensure_ascii=False)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--coleta", type=Path, default=COLLECTION)
    parser.add_argument("--saida", type=Path)
    parser.add_argument("--registro", type=Path, help="cópia do registro (a coleta em andamento regrava o dela)")
    args = parser.parse_args()
    out = args.saida or args.coleta / "contabil"
    (out / "accounting_released").mkdir(parents=True, exist_ok=True)
    for old in (out / "accounting_released").glob("rad_*.parquet"):
        old.unlink()  # a partition of an earlier assembly not rebuilt now would stay behind
    registry = pl.read_parquet(args.registro or args.coleta / "registro.parquet").filter(pl.col("error").is_null())
    cnpj = dict(pl.read_parquet(DOCUMENTS, columns=["cd_cvm", "cnpj"]).unique("cd_cvm").iter_rows())
    schema = pl.read_parquet_schema(RELEASED / "dfp_2015.parquet")
    checks, lines = [], {}
    released_document.wanted = set(registry.filter(pl.col("is_surviving"))["sequence"].to_list())
    pending_key, pending = None, []

    def flush():  # one partition (type and year) at a time: the registry is sorted by type and date, so a key never comes back
        if pending:
            atomic_write_parquet(out / "accounting_released" / f"rad_{pending_key[0]}_{pending_key[1]}.parquet",
                                 pl.concat(pending).sort("company_id", "document_id", "canonical_id"))
            lines[pending_key] = sum(f.height for f in pending)

    for record in registry.sort("document_type", "reference_date", "cd_cvm", "version").iter_rows(named=True):
        package = args.coleta / "pacotes" / f"{record['sequence']}.zip"
        if rv.sha256(package.read_bytes()) != record["reduced_sha256"]:
            raise ValueError(f"pacote alterado depois da coleta: {package}")
        parsed = rv.parse_package(package.read_bytes())
        built = treated(raw_rows(parsed, record, cnpj.get(record["cd_cvm"]), package, record["reduced_sha256"]), schema)
        if record["is_surviving"]:
            released = released_document(record)
            if released is not None and released.height:
                checks.append({"sequence": record["sequence"], "cd_cvm": record["cd_cvm"], "document_type": record["document_type"],
                               "reference_date": record["reference_date"], "version": record["version"],
                               "layout": "2024+" if rv._statements_xml(rv.zipfile.ZipFile(rv.io.BytesIO(package.read_bytes())).namelist()) else "ENET",
                               **check(built, released)})
            continue
        key = (record["document_type"].lower(), record["reference_date"][:4])
        if key != pending_key:
            flush()
            pending_key, pending = key, []
        pending.append(built)
    flush()
    conf = pl.DataFrame(checks, infer_schema_length=None) if checks else pl.DataFrame()
    if checks:
        conf.write_parquet(out / "conferencia.parquet")
    ok = conf.filter((pl.col("absent") == 0) & (pl.col("different") == 0) & (pl.col("extra_nonzero") == 0)).height if checks else 0
    receipt = {"pacotes": registry.height, "versoes_anteriores": int((~registry["is_surviving"]).sum()),
               "linhas": {f"rad_{k}_{y}": n for (k, y), n in sorted(lines.items())},
               "conferencia": {"documentos": len(checks), "identicos": ok,
                               "datas_iguais": sum(1 for c in checks if c["filing_date_released"] == c["filing_date_rad"])}}
    rv.save_json(out / "montagem.json", receipt)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
