"""Unit tests for standalone quarterly calculation vs. accumulated (YTD) logic."""

from pathlib import Path
import polars as pl
import pytest

from marketdata.pipeline.gold import GoldPipeline


@pytest.mark.parametrize("reconciled_context", [False, True])
def test_quarterly_standalone_derivation(temp_env, reconciled_context):
    cfg = temp_env
    # Create sample silver financial_statements parquet
    silver_file = cfg.storage.silver_dir / "financial_statements.parquet"

    # Simulate flow accounts (DRE revenue) across Q1, Q2, Q3 and Full Year (DFP)
    records = [
        # Q1: YTD = 100
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2023-03-31",
            "fiscal_year": 2023,
            "quarter": 1,
            "period_type": "QUARTERLY",
            "statement_type": "DRE",
            "consolidated": True,
            "account_code": "3.01",
            "account_name": "Receita de Venda",
            "value": 100.0,
            "value_normalized": 100.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2023-05-10",
            "start_date": "2023-01-01",
            "end_date": "2023-03-31",
            "source": "CVM_ENET",
            "source_file": "itr_cia_aberta_2023.zip",
            "ingestion_timestamp": "2023-05-10T12:00:00",
        },
        # Q2: YTD = 220
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2023-06-30",
            "fiscal_year": 2023,
            "quarter": 2,
            "period_type": "QUARTERLY",
            "statement_type": "DRE",
            "consolidated": True,
            "account_code": "3.01",
            "account_name": "Receita de Venda",
            "value": 220.0,
            "value_normalized": 220.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2023-08-10",
            "start_date": "2023-01-01",
            "end_date": "2023-06-30",
            "source": "CVM_ENET",
            "source_file": "itr_cia_aberta_2023.zip",
            "ingestion_timestamp": "2023-08-10T12:00:00",
        },
        # Q3: YTD = 350
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2023-09-30",
            "fiscal_year": 2023,
            "quarter": 3,
            "period_type": "QUARTERLY",
            "statement_type": "DRE",
            "consolidated": True,
            "account_code": "3.01",
            "account_name": "Receita de Venda",
            "value": 350.0,
            "value_normalized": 350.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2023-11-10",
            "start_date": "2023-01-01",
            "end_date": "2023-09-30",
            "source": "CVM_ENET",
            "source_file": "itr_cia_aberta_2023.zip",
            "ingestion_timestamp": "2023-11-10T12:00:00",
        },
        # Q4 / Annual (DFP): YTD = 500
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2023-12-31",
            "fiscal_year": 2023,
            "quarter": 4,
            "period_type": "ANNUAL",
            "statement_type": "DRE",
            "consolidated": True,
            "account_code": "3.01",
            "account_name": "Receita de Venda",
            "value": 500.0,
            "value_normalized": 500.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2024-03-08",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "source": "CVM_ENET",
            "source_file": "dfp_cia_aberta_2023.zip",
            "ingestion_timestamp": "2024-03-08T12:00:00",
        },
        # Stock account (BPA Ativo Total): should not be subtracted
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2023-06-30",
            "fiscal_year": 2023,
            "quarter": 2,
            "period_type": "QUARTERLY",
            "statement_type": "BPA",
            "consolidated": True,
            "account_code": "1",
            "account_name": "Ativo Total",
            "value": 1000.0,
            "value_normalized": 1000.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2023-08-10",
            "start_date": None,
            "end_date": "2023-06-30",
            "source": "CVM_ENET",
            "source_file": "itr_cia_aberta_2023.zip",
            "ingestion_timestamp": "2023-08-10T12:00:00",
        },
    ]

    if reconciled_context:
        # Synthetic independently reported overlaps, not an assertion that every
        # CVM ITR contains the preceding quarter's YTD. Equal periods/values
        # connect each pair of documents without treating silence as evidence.
        records.extend([
            records[i] | {
                "end_date": records[i - 1]["end_date"],
                "value": records[i - 1]["value"],
                "value_normalized": records[i - 1]["value_normalized"],
            }
            for i in range(1, 4)
        ])
    pl.DataFrame(records).write_parquet(silver_file)

    gold = GoldPipeline(cfg)
    out = gold.build_quarterly_financials()

    assert out.exists()
    res = pl.read_parquet(out)

    # Check DRE quarterly values
    dre_rows = res.filter(res["statement_type"] == "DRE").sort("quarter").to_dicts()
    assert len(dre_rows) == 4

    # Q1: standalone = 100, YTD = 100
    assert dre_rows[0]["quarter"] == 1
    assert dre_rows[0]["value_quarter"] == 100.0
    assert dre_rows[0]["value_ytd"] == 100.0

    # Q2: standalone = 220 - 100 = 120, YTD = 220
    assert dre_rows[1]["quarter"] == 2
    assert dre_rows[1]["value_quarter"] == (120.0 if reconciled_context else None)
    assert dre_rows[1]["value_ytd"] == 220.0

    # Q3: standalone = 350 - 220 = 130, YTD = 350
    assert dre_rows[2]["quarter"] == 3
    assert dre_rows[2]["value_quarter"] == (130.0 if reconciled_context else None)
    assert dre_rows[2]["value_ytd"] == 350.0

    # Q4: standalone = 500 - 350 = 150, YTD = 500
    assert dre_rows[3]["quarter"] == 4
    assert dre_rows[3]["value_quarter"] == (150.0 if reconciled_context else None)
    assert dre_rows[3]["value_ytd"] == 500.0
    for row in dre_rows[1:]:
        if not reconciled_context:
            assert "accounting_basis_context_insufficient" in row["transformation"]
            assert row["value_normalized"] == row["value_ytd"]
        else:
            assert "reconciled_period_bridges" in row["accounting_basis_evidence"]

    # Check Balance Sheet stock account: value_quarter == value_ytd == 1000
    bpa_row = res.filter(res["statement_type"] == "BPA").to_dicts()[0]
    assert bpa_row["value_quarter"] == 1000.0
    assert bpa_row["value_ytd"] == 1000.0


@pytest.mark.parametrize("reported", [120.0, 0.0, -12.0])
def test_reported_quarter_does_not_require_cross_document_bridge(temp_env, reported):
    from tests.test_regressions import row

    records = [
        row("2023-03-31", 100, filing_date="2023-05-10"),
        row("2023-06-30", 220, filing_date="2023-08-10"),
        row("2023-06-30", reported, start_date="2023-04-01",
            filing_date="2023-08-10", source_row=3),
    ]
    pl.DataFrame(records).write_parquet(
        temp_env.storage.silver_dir / "financial_statements.parquet"
    )
    out = pl.read_parquet(GoldPipeline(temp_env).build_quarterly_financials())
    q2 = out.filter(pl.col("quarter") == 2).to_dicts()
    assert len(q2) == 1
    assert q2[0]["selected_value"] == reported
    assert q2[0]["value_ytd"] == 220
