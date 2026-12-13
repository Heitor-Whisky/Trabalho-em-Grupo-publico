"""The reading's market files of a live release: the market folder, a release that inherits the previous market, and a new market over the previous panel."""
import json

import polars as pl
import pytest

from marketdata.fundamentals.release import ANCHOR, ANCHORS, open_release
from marketdata.live import release, update
from marketdata.live.symbols import MARKET, MarketError, read_market, reading_symbols, write_market
from marketdata.utils.files import compute_file_sha256


def _market(root):
    folder = root / "data/research/simbolos"
    folder.mkdir(parents=True)
    for key in MARKET:
        (folder / f"{key}.csv").write_text(f"{key}\n1\n", encoding="utf8")
    write_market(root, folder, {key: folder / f"{key}.csv" for key in MARKET})
    return folder


def test_a_market_folder_gives_project_paths_and_refuses_a_file_changed_after_it_was_written(tmp_path):
    folder = _market(tmp_path)
    assert read_market(tmp_path, folder) == {key: f"data/research/simbolos/{key}.csv" for key in MARKET}
    assert read_market(tmp_path, "data/research/simbolos") == read_market(tmp_path, folder)
    (folder / "symbol_dates.csv").write_text("symbol_dates\n2\n", encoding="utf8")
    with pytest.raises(MarketError, match="mudou"):
        read_market(tmp_path, folder)
    with pytest.raises(MarketError, match="faltam|sem"):
        write_market(tmp_path, folder, {"instruments": folder / "instruments.csv"})


def test_the_reading_symbols_are_the_instruments_chains_windows_companies_labels_and_measured_symbol():
    instruments = pl.DataFrame({"ticker": ["NOVO3", "OUTR4"], "predecessor_ticker": ["VELH3>MEIO3", None]})
    windows = pl.DataFrame({"ticker": ["JANE3"]})
    companies = pl.DataFrame({"ticker": ["CADA3, CADA4", None]})
    panel = pl.DataFrame({"ticker": ["ROTU3", None], "provider_symbol": ["MEDI3.SA", "SERI4.B3"]})
    assert reading_symbols(instruments, windows, companies, panel) == ["CADA3", "CADA4", "JANE3", "MEDI3", "MEIO3", "NOVO3", "OUTR4", "ROTU3", "SERI4", "VELH3"]


def test_the_reading_symbols_of_a_panel_without_the_ticker_column_leave_out_only_its_labels():
    instruments = pl.DataFrame({"ticker": ["NOVO3", "OUTR4"], "predecessor_ticker": ["VELH3>MEIO3", None]})
    windows = pl.DataFrame({"ticker": ["JANE3"]})
    companies = pl.DataFrame({"ticker": ["CADA3, CADA4", None]})
    panel = pl.DataFrame({"provider_symbol": ["MEDI3.SA", "SERI4.B3"]})
    assert reading_symbols(instruments, windows, companies, panel) == ["CADA3", "CADA4", "JANE3", "MEDI3", "MEIO3", "NOVO3", "OUTR4", "SERI4", "VELH3"]


def _live_release(root, label, market=None):
    folder = root / "data/live" / label
    (folder / "qualidade").mkdir(parents=True)
    names = {"panel": "painel_fundamentos.parquet", "companies": "empresas.parquet", "signatures": "assinaturas.parquet"}
    for name in names.values():
        pl.DataFrame({"company_id": ["A"]}).write_parquet(folder / name)
    (folder / "qualidade/qualidade.json").write_text("{}", encoding="utf8")
    (folder / "conferencias").mkdir()
    (folder / "conferencias/conferencia_leitura.json").write_text("{}", encoding="utf8")
    files = {key: f"data/live/{label}/painel_fundamentos.parquet" for key in [*ANCHORS[ANCHOR], "gap_cells", "documents"]} | {key: f"data/live/{label}/{name}" for key, name in names.items()}
    files |= market or {key: ANCHORS[ANCHOR][key] for key in MARKET}
    digests = {p.relative_to(folder).as_posix(): compute_file_sha256(p) for p in sorted(folder.rglob("*")) if p.is_file()}
    receipt = {"nome": label, "anterior": ANCHOR, "rodada": "C:/motor_execucoes/vivo_x", "corte_reapresentado": "2026-11-02", "arquivos": {k: v.rsplit("/", 1)[1] for k, v in files.items() if k not in MARKET},
               "mercado": {key: files[key] for key in MARKET}, "sha256": digests, "files": files}
    (folder / "release.json").write_text(json.dumps(receipt), encoding="utf8")
    (root / "data/live/catalogo_live.json").write_text(json.dumps({"latest": label, "releases": {label: files}, "versoes": {label: {"numero": "2.0", "x": 2, "y": 0, "completa": False, "anterior": "v17", "metodo": {}}}}), encoding="utf8")
    return folder


def test_a_release_takes_the_market_of_the_previous_one_and_not_the_anchor_market(tmp_path):
    market = read_market(tmp_path, _market(tmp_path))
    folder = _live_release(tmp_path, "bloco8_1", market)
    receipt = json.loads((folder / "release.json").read_text("utf8")) | {"mercado_de": "data/research/simbolos"}
    (folder / "release.json").write_text(json.dumps(receipt), encoding="utf8")
    previous = release.previous_release("latest", tmp_path)
    assert previous["nome"] == "bloco8_1" and previous["mercado"] == market and previous["mercado_de"] == "data/research/simbolos"
    assert "data/research/simbolos" in release.market_note(previous) and release.V17_MARKET_NOTE not in release.market_note(previous)
    assert release.market_note({"mercado_de": ANCHOR}) == release.V17_MARKET_NOTE


def test_a_new_market_copies_the_previous_release_byte_for_byte_and_swaps_only_the_market_files(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    _live_release(tmp_path, "bloco7_1")
    folder = _market(tmp_path)
    receipt = release.build_with_market("bloco8_1", folder, "latest", tmp_path)
    staging = tmp_path / "motor/vivo_bloco8_1/publicacao/release"
    source = tmp_path / "data/live/bloco7_1"
    copied = sorted(p.relative_to(staging).as_posix() for p in staging.rglob("*") if p.is_file() and p.name != "release.json")
    assert copied == ["assinaturas.parquet", "empresas.parquet", "painel_fundamentos.parquet", "qualidade/qualidade.json"]  # the old checks are made again
    assert all(compute_file_sha256(staging / name) == compute_file_sha256(source / name) for name in copied)
    assert receipt["mercado"] == read_market(tmp_path, folder) and receipt["mercado_de"] == "data/research/simbolos"
    assert receipt["anterior"] == "bloco7_1" and receipt["painel_de"] == "bloco7_1" and receipt["corte_reapresentado"] == "2026-11-02" and "sha256" not in receipt
    opened = open_release(str(staging), tmp_path)
    assert opened.name == "bloco8_1" and opened.files["instruments"] == "data/research/simbolos/instruments.csv" and opened.path("panel") == staging / "painel_fundamentos.parquet"
    with pytest.raises(release.PublishError, match="reservado"):
        release.build_with_market("latest", folder, "bloco7_1", tmp_path)


def test_a_new_market_refuses_a_previous_file_changed_after_it_was_published(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    source = _live_release(tmp_path, "bloco7_1")
    pl.DataFrame({"company_id": ["B"]}).write_parquet(source / "empresas.parquet")
    with pytest.raises(release.PublishError, match="mudou depois de publicado"):
        release.build_with_market("bloco8_1", _market(tmp_path), "latest", tmp_path)
