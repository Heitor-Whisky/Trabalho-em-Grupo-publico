"""5b: versões com erro de preenchimento provado em todo o histórico de uma rodada (marketdata/live/versions.proven). Só lê; não muda entrada nem painel.

    python buscar_versoes.py <rotulo da rodada, ex. bloco8_3>

Lê o inventário de documentos e as contas candidatas da etapa current do PIT da rodada (configuração run_pit) e grava, nesta pasta,
versoes_provadas.csv: uma linha por versão cuja coluna consolidada repete a individual na receita do período, com a versão posterior que corrige.
A lista de data/live/versoes_fora.json sai daqui, depois de uma pessoa conferir cada linha.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from marketdata.live import curation, update, versions  # noqa: E402

run = update.Run(sys.argv[1], ROOT)
pit = json.loads(run.config("run_pit").read_text("utf8"))
documents = pl.read_parquet(pit["documents"], columns=["document_key", "document_id", "company_id", "document_type", "reference_date", "filing_version", "filing_date"])
current = next(stage["accounts"] for stage in pit["stages"] if stage["name"] == "current")
accounts = (pl.scan_parquet(current).filter((pl.col("statement_type") == "DRE") & (pl.col("account_code") == curation.REVENUE)).select(curation.ACCOUNT_COLUMNS).collect()
            .with_columns(pl.col("document_id").cast(pl.String), pl.col("reference_date").cast(pl.String).str.slice(0, 10)))
found = versions.proven(accounts, documents)
out = Path(__file__).parent / "versoes_provadas.csv"
found.write_csv(out)
print(json.dumps({"rodada": sys.argv[1], "documentos": documents.height, "versoes_provadas": found["document_id"].n_unique() if found.height else 0,
                  "companhias": found["company_id"].n_unique() if found.height else 0, "arquivo": str(out)}, ensure_ascii=False))
print(found.select("company_id", "document_type", "reference_date", "document_id", "filing_date", "substituta", "entrega_substituta", "consolidado_v1", "consolidado_substituta"))
