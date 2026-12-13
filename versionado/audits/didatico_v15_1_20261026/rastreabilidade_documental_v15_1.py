"""Rastreabilidade documental da base v15.1 (resposta à auditoria independente da v15, item das cinco referências de FCO/ativo da Vale e
da WEG não encontradas nos inventários consultados; o relatório da auditoria dizia Gerdau, mas o documento 73346, CVM 005410, é da
WEG: docstring corrigida em 26/10/2026, na v15.2, sem mudança de código).

Executar da raiz, depois de preparar_metadados_v15_1.py: python data/audits/didatico_v15_1_20261026/rastreabilidade_documental_v15_1.py
Cada documento citado na linhagem das regressoras da base (metadados_v15_1.parquet: component_documents) tem de estar no inventário do
painel v15.1 (documents_v15_1.parquet) ou no catálogo documental revisado que as rodadas leem (documentary_accounts das configurações
das etapas: data/audits/consistencia_series_B_20260926/documentary_accounts_reviewed.json). O catálogo traz contas de versões
históricas revisadas à mão; a montagem do RAD deixa de fora os documentos que ele já traz (mesma document_key), e por isso eles não
entram no inventário. Para cada documento só do catálogo, as linhas do catálogo são conferidas com o pacote do RAD do mesmo documento,
lido pelo leitor do projeto (marketdata/sources/cvm/rad_versions.parse_package): mesma demonstração, escopo, conta e janela, mesmo valor.
Falha se uma referência não for achada em nenhuma das duas fontes ou se um valor do catálogo divergir do pacote.
Saídas: documentos_complementares_v15_1.csv (um documento por linha, com a fonte e a conferência) e rastreabilidade_documental_v15_1.json.
"""
import json
from decimal import Decimal
from pathlib import Path

import polars as pl

from marketdata.sources.cvm.rad_versions import parse_package
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
LINEAGE = O / "metadados_v15_1.parquet"
DOCS = ROOT / "data/audits/v15_1_20261026/documents_v15_1.parquet"
STAGE = ROOT / "data/audits/v15_1_20261026/basic_config_v15_1.json"
PACKAGES = Path("C:/motor_execucoes/rad_versoes_20261024/pacotes")


def main():
    catalog_path = Path(json.loads(STAGE.read_text("utf8"))["documentary_accounts"])
    catalog = json.loads(catalog_path.read_text("utf8"))["records"]
    by_doc = {}
    for r in catalog:
        by_doc.setdefault(r["document_key"], []).append(r)
    meta = pl.read_parquet(LINEAGE, columns=["company_id", "reference_date", "variable", "component_documents"])
    refs = meta.explode("component_documents").drop_nulls("component_documents")
    inventory = set(pl.read_parquet(DOCS, columns=["document_key"])["document_key"])
    cited = refs.group_by("component_documents").agg(pl.len().alias("referencias"), pl.col("variable").unique().sort().str.join(",").alias("variaveis"),
                                                     pl.struct("company_id", "reference_date").n_unique().alias("observacoes"))
    missing = cited.filter(~pl.col("component_documents").is_in(sorted(inventory)))
    rows = []
    for r in missing.iter_rows(named=True):
        key = r["component_documents"]
        records = by_doc.get(key, [])
        check, worst = None, None
        package = PACKAGES / f"{key.rsplit('|', 1)[1]}.zip"
        if records and package.exists():
            parsed = parse_package(package.read_bytes())
            got = {(x["statement_type"], x["consolidated"], x["account_code"], x["start_date"], x["end_date"]): x["value"] for x in parsed["rows"]}
            diffs = []
            for c in records:
                v = got.get((c["statement_type"], c["consolidated"], c["account_code"], c["start_date"], c["end_date"]))
                diffs.append(None if v is None else abs(v - Decimal(c["value_original"])))
            check = "igual" if diffs and all(d == 0 for d in diffs) else "divergente"
            worst = max((d for d in diffs if d is not None), default=None)
        rows.append({"document_key": key, "referencias": r["referencias"], "observacoes": r["observacoes"], "variaveis": r["variaveis"],
                     "fonte": "catalogo_documental_revisado" if records else "nao_encontrado",
                     "registros_no_catalogo": ";".join(c["id"] for c in records) or None,
                     "status_no_catalogo": ";".join(sorted({c.get("status", "") for c in records})) or None,
                     "pacote_rad": package.name if package.exists() else None, "conferencia_com_o_pacote": check,
                     "maior_diferenca_na_escala_do_documento": None if worst is None else str(worst)})
    out = pl.DataFrame(rows, schema={"document_key": pl.String, "referencias": pl.UInt32, "observacoes": pl.UInt32, "variaveis": pl.String,
                                     "fonte": pl.String, "registros_no_catalogo": pl.String, "status_no_catalogo": pl.String,
                                     "pacote_rad": pl.String, "conferencia_com_o_pacote": pl.String,
                                     "maior_diferenca_na_escala_do_documento": pl.String})
    out.write_csv(O / "documentos_complementares_v15_1.csv")
    summary = {"referencias_da_linhagem": refs.height, "documentos_citados": cited.height, "no_inventario": cited.height - missing.height,
               "so_no_catalogo_documental": out.filter(pl.col("fonte") == "catalogo_documental_revisado").height,
               "nao_encontrados": out.filter(pl.col("fonte") == "nao_encontrado").height,
               "conferidos_com_o_pacote_iguais": out.filter(pl.col("conferencia_com_o_pacote") == "igual").height,
               "divergentes": out.filter(pl.col("conferencia_com_o_pacote") == "divergente").height,
               "catalogo": {"arquivo": str(catalog_path.relative_to(ROOT)), "sha256": compute_file_sha256(catalog_path)},
               "inventario": {"arquivo": str(DOCS.relative_to(ROOT)), "sha256": compute_file_sha256(DOCS)}}
    (O / "rastreabilidade_documental_v15_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))
    if summary["nao_encontrados"] or summary["divergentes"]:
        raise SystemExit("referência documental sem fonte ou valor do catálogo divergente do pacote")


if __name__ == "__main__":
    main()
