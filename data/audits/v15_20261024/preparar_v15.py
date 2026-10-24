"""Painel contábil v15: insumos novos e configurações das rodadas (plano v15 de 24/10/2026; nada das versões anteriores é editado).

Executar da raiz, um passo por vez:
    python data/audits/v15_20261024/preparar_v15.py fontes   # DFP 2026 (A7) das companhias da seleção, com a conferência do método

Passo "fontes" (A7): o arquivo dfp_cia_aberta_2026.zip dos dados abertos da CVM (baixado em 24/10/2026; até então só existia o ITR
2026) tratado pelo caminho do round5 (preparar_v11.treat: parser, identidade histórica, AccountingTreatment), com a referência da v12
(preparar_v12.reference_v12) e só as companhias da seleção v12. Antes, o mesmo código trata o ITR 2026 e tem de reproduzir o congelado
do round13 nas três companhias da conferência (GATE). Saída: data/research/round18/contabil_dfp_2026/accounting_released/dfp_2026.parquet.
Recibo: fontes_v15.json.
"""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V12 = ROOT / "data/audits/v12_20261016"
_spec = importlib.util.spec_from_file_location("preparar_v12", V12 / "preparar_v12.py")
P12 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P12)
P = P12.P
log = P.log
ROUND18 = ROOT / "data/research/round18"
SELECTION = ROOT / "data/research/round17/selecao_v12.parquet"


def fontes():
    selection = pl.read_parquet(SELECTION)["company_id"].to_list()
    receipt = {"conferencia": {}, "arquivos": {}}
    # method check: today's code reproduces the frozen ITR 2026 of the GATE companies
    itr = P.archive("itr", 2026)
    ref = P12.reference_v12(list(P.GATE))
    canonical = P.treat(itr, "itr", 2026, ref, "2026-01-01", "2026-12-31")
    old = pl.read_parquet(P.ROUND13 / "accounting_released/itr_2026.parquet").filter(pl.col("company_id").is_in(P.GATE))
    same = canonical.filter(pl.col("company_id").is_in(P.GATE)).select(old.columns).sort("canonical_id").equals(old.sort("canonical_id"))
    receipt["conferencia"]["itr_2026"] = dict(linhas=old.height, identicas=same)
    log("conferência itr_2026", old.height, same)
    if not same:
        raise ValueError("o método de hoje não reproduz o ITR 2026 congelado nas companhias da conferência")
    path = P.archive("dfp", 2026)
    receipt["arquivos"][str(path.relative_to(ROOT))] = P.compute_file_sha256(path)
    import zipfile, io
    meta = pl.read_csv(io.BytesIO(zipfile.ZipFile(path).read("dfp_cia_aberta_2026.csv")), separator=";", encoding="latin1", infer_schema=False)
    present = sorted({"BR_CVM_" + c.zfill(6) for c in meta["CD_CVM"].to_list()} & set(selection))
    ref = P12.reference_v12(present)
    canonical = P.treat(path, "dfp", 2026, ref, "2026-01-01", "2026-12-31")
    part = canonical.filter(pl.col("company_id").is_in(present))
    target = ROUND18 / "contabil_dfp_2026" / "accounting_released" / "dfp_2026.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not pl.read_parquet(target).sort("canonical_id").equals(part.sort("canonical_id")):
        raise ValueError(f"{target} existe com conteúdo diferente")
    if not target.exists():
        P.atomic_write_parquet(target, part)
    folder = target.parent.parent
    shutil.copyfile(P.ROUND5 / "delivery_manifest.json", folder / "delivery_manifest.json")
    included = pl.read_parquet(P.ROUND5 / "included_companies.parquet")
    sel = pl.read_parquet(SELECTION).filter(pl.col("company_id").is_in(present))
    sel.select(included.columns).cast(included.schema).sort("company_id").write_parquet(folder / "included_companies.parquet")
    docs = part.select("company_id", "document_id", "reference_date", "filing_version", "filing_date").unique().sort("company_id")
    receipt["dfp_2026"] = dict(linhas=part.height, companhias=present, documentos=docs.to_dicts(), sha256=P.compute_file_sha256(target))
    (OUT / "fontes_v15.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    log(json.dumps({"linhas": part.height, "companhias": len(present)}, ensure_ascii=False))


if __name__ == "__main__":
    {"fontes": fontes}[sys.argv[1]]()
