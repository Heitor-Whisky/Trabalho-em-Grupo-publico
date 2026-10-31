"""Dated vintages of outside series: nothing is overwritten and an unchanged file creates nothing."""
from datetime import date

import httpx
import polars as pl
import pytest

from marketdata.live import sources

HEADER = '"","Date","Rm_minus_Rf","SMB","HML","WML","IML","Risk_Free"\n'


def transport(body):
    return httpx.MockTransport(lambda request: httpx.Response(200, content=body.encode()))


def renew(root, body, day):
    return sources.renew_nefin(root, day, transport=transport(body))


def test_a_changed_file_is_a_new_vintage_and_the_old_one_stays(tmp_path):
    first = renew(tmp_path, HEADER + '"1",2026-09-08,1,2,3,4,5,6\n', date(2026, 10, 18))
    second = renew(tmp_path, HEADER + '"1",2026-09-08,1,2,3,4,5,6\n"2",2026-09-09,1,2,3,4,5,6\n', date(2026, 11, 1))
    assert first["novo"] and second["novo"] and second["fim"] == "2026-09-09" and second["anterior"].endswith("nefin_20261018")
    assert (tmp_path / "data/research/nefin_20261018/nefin_factors.csv").exists() and (tmp_path / "data/research/nefin_20261101/manifest.json").exists()


def test_the_same_file_creates_no_vintage(tmp_path):
    body = HEADER + '"1",2026-09-08,1,2,3,4,5,6\n'
    renew(tmp_path, body, date(2026, 10, 18))
    again = renew(tmp_path, body, date(2026, 11, 1))
    assert not again["novo"] and not (tmp_path / "data/research/nefin_20261101").exists() and not (tmp_path / "data/research/nefin_20261101.partial").exists()


def test_an_existing_vintage_is_never_overwritten(tmp_path):
    day = date(2026, 10, 18)
    renew(tmp_path, HEADER + '"1",2026-09-08,1,2,3,4,5,6\n', day)
    with pytest.raises(FileExistsError):
        renew(tmp_path, HEADER + '"1",2026-09-09,1,2,3,4,5,6\n', day)


def test_a_file_in_another_format_is_refused(tmp_path):
    with pytest.raises(ValueError, match="fora do formato"):
        renew(tmp_path, "a,b\n1,2\n", date(2026, 10, 18))
    assert not list((tmp_path / "data/research").glob("nefin_*"))


def test_a_cdi_vintage_is_saved_with_its_date(tmp_path):
    handler = lambda request: httpx.Response(200, json=[{"data": "02/01/2026", "valor": "0.05"}])
    out = sources.renew_cdi(tmp_path, date(2026, 1, 3), 2026, transport=httpx.MockTransport(handler))
    assert out["novo"] and pl.read_parquet(tmp_path / "data/research/cdi_bcb_20260103/cdi_diario.parquet").height == 1
