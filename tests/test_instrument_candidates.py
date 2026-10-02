"""Candidate instruments from the reference workbook: class, receipts, validity, lineages, ids."""
from datetime import date

import polars as pl
import pytest

from marketdata.services.instrument_candidates import (apply_lineages, attach_ids, candidate_instrument_id, normalize_candidates,
                                                       propose_successors, share_class_of)


def sheet(rows):
    base = dict(codigo_cvm="94", nome_emissor_b3="PANATLANTICA", primeiro_pregao="2011-01-03 00:00:00", ultimo_pregao="2025-12-30 00:00:00")
    return pl.DataFrame([{**base, **r} for r in rows], infer_schema_length=None)


def test_share_class_uses_spec_token_then_suffix():
    assert share_class_of("PATI3", "ON      NM") == "ON" and share_class_of("PATI4", "PN  EJ  N1") == "PN"
    assert share_class_of("CMIG5", "PNA     N1") == "PNA" and share_class_of("TAEE11", "UNT     N2") == "UNT"
    assert share_class_of("XXXX3", None) == "ON" and share_class_of("XXXX11", "") == "UNT"


def test_normalize_keeps_shares_and_units_and_discards_receipts_and_mismatches():
    s = sheet([dict(ticker="PATI3", isin="BRPATIACNOR6", classe_b3="ON      NM"),
               dict(ticker="PATI4", isin="BRPATIACNPR3", classe_b3="PN"),
               dict(ticker="PATI11", isin="BRPATICDAM12", classe_b3="UNT     N2"),
               dict(ticker="JBDU11", isin="BRJBDUA03OR3", classe_b3="ON"),          # subscription receipt
               dict(ticker="PATI34", isin="BRPATIBDR001", classe_b3="DR3"),          # BDR
               dict(ticker="PATI5", isin="BRPATIACNOR6", classe_b3="PNA"),           # ON isin with PN class
               dict(ticker="OLDX3", isin="BROLDXACNOR1", classe_b3="ON", ultimo_pregao="2015-06-30 00:00:00", primeiro_pregao="2012-05-02 00:00:00"),
               dict(ticker="OTHER3", isin="BROTHRACNOR1", classe_b3="ON", codigo_cvm="999999")])
    cand, disc = normalize_candidates(s, {"BR_CVM_000094"})
    assert cand["ticker"].to_list() == ["OLDX3", "PATI11", "PATI3", "PATI4"]
    assert cand["share_class"].to_list() == ["ON", "UNT", "ON", "PN"]
    assert dict(zip(disc["ticker"], disc["discard_reason"])) == {"JBDU11": "isin_nao_e_acao_ou_unit", "PATI34": "isin_nao_e_acao_ou_unit", "PATI5": "classe_isin_divergente"}
    pati3 = cand.filter(pl.col("ticker") == "PATI3").row(0, named=True)
    assert pati3["valid_to"] is None and pati3["left_censored"] and pati3["provider_symbol"] == "PATI3.SA" and pati3["valid_from"] == date(2011, 1, 3)
    old = cand.filter(pl.col("ticker") == "OLDX3").row(0, named=True)
    assert old["valid_to"] == date(2015, 6, 30) and not old["left_censored"]
    assert "BR_CVM_999999" not in cand["company_id"].to_list()


def test_relisting_intervals_are_kept_and_overlaps_fail():
    s = sheet([dict(ticker="LUXM4", isin="BRLUXMACNPR4", classe_b3="PN", ultimo_pregao="2015-11-13 00:00:00"),
               dict(ticker="LUXM4", isin="BRLUXMACNPR4", classe_b3="PN", primeiro_pregao="2017-03-01 00:00:00")])
    cand, _ = normalize_candidates(s, {"BR_CVM_000094"})
    assert cand.height == 2 and cand["valid_to"].to_list() == [date(2015, 11, 13), None]
    bad = sheet([dict(ticker="LUXM4", isin="BRLUXMACNPR4", classe_b3="PN", ultimo_pregao="2017-05-13 00:00:00"),
                 dict(ticker="LUXM4", isin="BRLUXMACNPR4", classe_b3="PN", primeiro_pregao="2017-03-01 00:00:00")])
    with pytest.raises(ValueError, match="sobrepostos"):
        normalize_candidates(bad, {"BR_CVM_000094"})


def test_successors_and_lineage_merge():
    s = sheet([dict(ticker="CCRO3", isin="BRCCROACNOR2", classe_b3="ON", ultimo_pregao="2025-04-25 00:00:00"),
               dict(ticker="MOTV3", isin="BRMOTVACNOR8", classe_b3="ON", primeiro_pregao="2025-04-28 00:00:00"),
               dict(ticker="CCRO4", isin="BRCCROACNPR9", classe_b3="PN", ultimo_pregao="2025-04-25 00:00:00")])
    cand, _ = normalize_candidates(s, {"BR_CVM_000094"})
    pairs = propose_successors(cand)
    assert pairs.select("old_ticker", "new_ticker", "gap_days", "new_open").rows() == [("CCRO3", "MOTV3", 3, True)]
    merged = apply_lineages(cand, pl.DataFrame([dict(company_id="BR_CVM_000094", old_ticker="CCRO3", new_ticker="MOTV3", new_isin=None, provider_symbol=None, still_listed="sim")]))
    row = merged.filter(pl.col("ticker") == "MOTV3").row(0, named=True)
    assert merged.height == 2 and row["valid_from"] == date(2011, 1, 3) and row["valid_to"] is None and row["predecessor_ticker"] == "CCRO3"
    assert row["isin"] == "BRMOTVACNOR8" and row["provider_symbol"] == "MOTV3.SA" and row["left_censored"]
    # Provider-only successor (not in the sheet): keeps the old row's isin, closes the end when not listed.
    only = apply_lineages(cand, pl.DataFrame([dict(company_id="BR_CVM_000094", old_ticker="CCRO4", new_ticker="NEWP4", new_isin="BRNEWPACNPR1", provider_symbol="NEWP4.SA", still_listed="nao")]))
    r = only.filter(pl.col("ticker") == "NEWP4").row(0, named=True)
    assert r["isin"] == "BRNEWPACNPR1" and r["valid_to"] == date(2025, 4, 25) and r["share_class"] == "PN"
    with pytest.raises(ValueError, match="sem ticker antigo"):
        apply_lineages(cand, pl.DataFrame([dict(company_id="BR_CVM_000094", old_ticker="NOPE3", new_ticker="MOTV3")]))


def test_chains_apply_from_origin_in_any_file_order():
    s = sheet([dict(ticker="SSBR3", isin="BRSSBRACNOR1", classe_b3="ON", ultimo_pregao="2019-08-05 00:00:00"),
               dict(ticker="ALSO3", isin="BRALSOACNOR5", classe_b3="ON", primeiro_pregao="2019-08-06 00:00:00", ultimo_pregao="2023-07-20 00:00:00"),
               dict(ticker="ALOS3", isin="BRALOSACNOR5", classe_b3="ON", primeiro_pregao="2023-07-21 00:00:00")])
    cand, _ = normalize_candidates(s, {"BR_CVM_000094"})
    pairs = [dict(company_id="BR_CVM_000094", old_ticker="ALSO3", new_ticker="ALOS3", still_listed="sim"),
             dict(company_id="BR_CVM_000094", old_ticker="SSBR3", new_ticker="ALSO3", still_listed="nao")]  # reversed on purpose
    merged = apply_lineages(cand, pl.DataFrame(pairs))
    assert merged.height == 1
    row = merged.row(0, named=True)
    assert row["ticker"] == "ALOS3" and row["predecessor_ticker"] == "SSBR3>ALSO3" and row["valid_from"] == date(2011, 1, 3) and row["valid_to"] is None
    with pytest.raises(ValueError, match="ciclo"):
        apply_lineages(cand, pl.DataFrame([dict(company_id="BR_CVM_000094", old_ticker="ALOS3", new_ticker="SSBR3"),
                                           dict(company_id="BR_CVM_000094", old_ticker="SSBR3", new_ticker="ALOS3")]))


def test_ids_are_deterministic():
    s = sheet([dict(ticker="PATI3", isin="BRPATIACNOR6", classe_b3="ON")])
    cand, _ = normalize_candidates(s, {"BR_CVM_000094"})
    out = attach_ids(cand)
    assert out["instrument_id"][0] == candidate_instrument_id("BR_CVM_000094", "PATI3", "BRPATIACNOR6") and len(out["instrument_id"][0]) == 64
