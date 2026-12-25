"""Live release: opening an unregistered folder, registering, expected new keys, the reader's tables and the curation detectors."""
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.fundamentals.release import ANCHOR, ANCHORS, ReleaseError, open_release
from marketdata.live import curation, incremental, release, tables, update
from marketdata.services.panel_release import release_guide
from marketdata.utils.code_identity import import_closure


def test_a_folder_with_release_json_opens_only_by_its_absolute_path(tmp_path):
    folder = tmp_path / "staging"
    folder.mkdir()
    files = dict.fromkeys(ANCHORS[ANCHOR], str(folder / "x.parquet"))
    (folder / "release.json").write_text(json.dumps({"nome": "20261116", "files": files}), encoding="utf8")
    opened = open_release(str(folder), tmp_path)
    assert opened.name == "20261116" and opened.files["panel"] == str(folder / "x.parquet")
    with pytest.raises(ReleaseError, match="desconhecido"):
        open_release("staging", tmp_path)
    (folder / "release.json").write_text(json.dumps({"nome": ANCHOR, "files": files}), encoding="utf8")
    with pytest.raises(ReleaseError, match="âncora"):
        open_release(str(folder), tmp_path)


def test_registering_makes_the_release_latest_and_keeps_the_others(tmp_path):
    for label in ("20261116", "20261216"):
        folder = tmp_path / "data/live" / label
        folder.mkdir(parents=True)
        (folder / "release.json").write_text(json.dumps({"nome": label, "files": dict.fromkeys(ANCHORS[ANCHOR], f"data/live/{label}/x.parquet")}), encoding="utf8")
        release.register(label, tmp_path)
    catalog = json.loads((tmp_path / "data/live/catalogo_live.json").read_text("utf8"))
    assert catalog["latest"] == "20261216" and set(catalog["releases"]) == {"20261116", "20261216"}
    assert open_release("latest", tmp_path).name == "20261216" and open_release("20261116", tmp_path).name == "20261116"


def test_only_a_company_with_a_new_input_may_bring_a_new_key():
    previous = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2026-06-30", "2026-06-30"]})
    run = pl.DataFrame({"company_id": ["A", "A", "B"], "reference_date": ["2026-06-30", "2026-09-30", "2026-06-30"]})
    assert release.expected_new_keys(run, previous, ["A"]).rows() == [("A", "2026-09-30")]
    with pytest.raises(release.PublishError, match="sem entrada nova"):
        release.expected_new_keys(run, previous, ["B"])


def test_a_reserved_label_is_refused(tmp_path):
    for label in ("v17", "latest"):
        with pytest.raises(release.PublishError, match="reservado"):
            release.build(label, root=tmp_path)


def test_the_accounting_run_does_not_import_the_live_layer():
    for module in incremental.CODE_MODULES:
        assert not any("live" in p.parts for p in import_closure(module))


def test_a_cell_is_known_from_its_latest_document_and_equity_children_follow_equity_total(tmp_path):
    lineage = pl.DataFrame({"company_id": ["A"] * 3, "reference_date": ["2026-06-30"] * 3, "variable": ["equity_total", "equity_controlling", "revenue_ttm"], "value": [1.0, 1.0, 2.0],
                            "knowledge_date": ["2026-08-10"] * 3, "result_available_from": [None, None, "2026-08-12"], "component_documents": [["d1", "d2"], ["d1"], ["d1"]]})
    lineage.write_parquet(tmp_path / "linhagem.parquet")
    pl.DataFrame({"document_key": ["d1", "d2"], "filing_date": ["2026-08-10", "2026-09-01"]}).write_parquet(tmp_path / "docs.parquet")
    known, cells, missing = tables.known_later(tmp_path / "linhagem.parquet", tmp_path / "docs.parquet")
    assert dict(zip(known["variable"], known["known_from"])) == {"equity_total": "2026-09-01", "equity_controlling": "2026-09-01", "revenue_ttm": "2026-08-12"}
    assert cells.height == 3 and missing.len() == 0
    pl.DataFrame({"document_key": ["d1"], "filing_date": ["2026-08-10"]}).write_parquet(tmp_path / "docs.parquet")
    assert tables.known_later(tmp_path / "linhagem.parquet", tmp_path / "docs.parquet")[2].to_list() == ["d2"]
    assert tables.known_later(tmp_path / "linhagem.parquet", tmp_path / "docs.parquet", ["d2"])[2].len() == 0
    # a replaced version found in the restated list (release.cited_documents): its filing date counts, and it is not missing
    known, _, missing = tables.known_later(tmp_path / "linhagem.parquet", tmp_path / "docs.parquet", extra={"d2": "2026-09-01"})
    assert missing.len() == 0 and dict(zip(known["variable"], known["known_from"]))["equity_total"] == "2026-09-01"


def test_the_document_where_a_company_printed_its_ebitda_is_dated_by_the_catalog_of_the_run(tmp_path):
    from types import SimpleNamespace

    run = SimpleNamespace(config=lambda name: tmp_path / f"{name}.json")
    (tmp_path / "current_config_v17.json").write_text("{}", encoding="utf8")
    assert release.disclosed_documents(run) == {}
    records = [{"document_key": "A|IPE|1", "filing_date": "2025-02-21"}, {"document_key": "A|IPE|1", "filing_date": "2025-02-21"}]
    (tmp_path / "catalogo.json").write_text(json.dumps({"records": records}), encoding="utf8")
    (tmp_path / "current_config_v17.json").write_text(json.dumps({"disclosed_ebitda_judge": str(tmp_path / "catalogo.json")}), encoding="utf8")
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2024-12-31"], "variable": ["ebitda_ttm"], "value": [1.0], "knowledge_date": ["2025-02-20"],
                  "result_available_from": ["2025-02-20"], "component_documents": [["A|IPE|1"]]}).write_parquet(tmp_path / "linhagem.parquet")
    pl.DataFrame({"document_key": ["d1"], "filing_date": ["2026-08-10"]}).write_parquet(tmp_path / "docs.parquet")
    known, _, missing = tables.known_later(tmp_path / "linhagem.parquet", tmp_path / "docs.parquet", extra=release.disclosed_documents(run))
    assert missing.len() == 0 and known["known_from"].to_list() == ["2025-02-21"]
    records[1]["filing_date"] = "2025-02-22"
    (tmp_path / "catalogo.json").write_text(json.dumps({"records": records}), encoding="utf8")
    with pytest.raises(release.PublishError, match="duas datas"):
        release.disclosed_documents(run)


def accounts(rows):
    columns = ["company_id", "document_id", "document_key", "document_type", "reference_date", "statement_type", "consolidated", "currency", "scale", "account_code", "start_date", "end_date",
               "exercise_order", "equity_column", "quality_status", "analytic_value"]
    defaults = {"company_id": "A", "document_type": "ITR", "reference_date": "2026-06-30", "statement_type": "DRE", "currency": "REAL", "scale": "MIL", "account_code": "3.01",
                "exercise_order": "ÚLTIMO", "equity_column": None, "quality_status": "available", "start_date": "2026-04-01", "end_date": "2026-06-30"}
    full = [defaults | {"document_key": f"A|{r.get('document_id', 'n1')}"} | r for r in rows]
    return pl.DataFrame([{c: r.get(c) for c in columns} for r in full], schema_overrides={"analytic_value": pl.Float64, "equity_column": pl.String, "start_date": pl.String})


NEW = pl.DataFrame({"document_id": ["n1"], "company_id": ["A"], "reference_date": ["2026-06-30"]})


def test_the_smart_fit_error_is_found_and_a_company_without_subsidiaries_is_not():
    comparative = {"exercise_order": "PENÚLTIMO", "start_date": "2025-04-01", "end_date": "2025-06-30"}  # the same window one year earlier
    smart_fit = accounts([{"document_id": "n1", "consolidated": True, "analytic_value": 702.8}, {"document_id": "n1", "consolidated": False, "analytic_value": 702.8},
                          comparative | {"document_id": "n1", "consolidated": True, "analytic_value": 1791.1},
                          comparative | {"document_id": "n1", "consolidated": False, "analytic_value": 603.0}])
    assert curation.consolidated_equal_to_individual(smart_fit, NEW)["detector"].to_list() == ["consolidado_igual_individual"]
    alone = smart_fit.with_columns(pl.when(pl.col("exercise_order") == "PENÚLTIMO").then(pl.lit(603.0)).otherwise("analytic_value").alias("analytic_value"))
    assert curation.consolidated_equal_to_individual(alone, NEW).is_empty()


def test_a_zeroed_consolidated_comparative_is_found_and_a_zero_individual_one_is_not():
    rows = [{"document_id": "n1", "consolidated": True, "analytic_value": 0.0, "exercise_order": "PENÚLTIMO"}, {"document_id": "n1", "consolidated": False, "analytic_value": 5.0, "exercise_order": "PENÚLTIMO"}]
    assert curation.zeroed_comparatives(accounts(rows), NEW).height == 1
    rows[1]["analytic_value"] = 0.0
    assert curation.zeroed_comparatives(accounts(rows), NEW).is_empty()


def test_a_change_of_cash_flow_method_is_found_against_the_previous_document():
    rows = [{"document_id": "o1", "reference_date": "2026-03-31", "statement_type": "DFC_MI", "consolidated": True, "analytic_value": 1.0},
            {"document_id": "n1", "statement_type": "DFC_MD", "consolidated": True, "analytic_value": 1.0}]
    found = curation.cash_flow_breaks(accounts(rows), NEW)
    assert found["document_id"].to_list() == ["n1"] and "direto depois de indireto" in found["detalhe"][0]
    rows[1]["statement_type"] = "DFC_MI"
    assert curation.cash_flow_breaks(accounts(rows), NEW).is_empty()


def test_the_engine_scale_guard_flags_a_new_document_a_thousand_times_off_on_a_balance_sheet():
    balance = {"statement_type": "BPA", "start_date": None, "end_date": "2025-12-31"}
    rows = [balance | {"document_id": "o1", "document_type": "DFP", "reference_date": "2025-12-31", "account_code": code, "consolidated": True, "analytic_value": value * 1000.0, "scale": "MIL"}
            for code, value in (("1", 37102.0), ("1.01", 9000.0))]
    rows += [balance | {"document_id": "n1", "account_code": code, "consolidated": True, "analytic_value": value, "scale": "UNIDADE", "exercise_order": "PENÚLTIMO"}
             for code, value in (("1", 37102.0), ("1.01", 9000.0))]
    found = curation.scale_contradictions(accounts(rows), NEW, {"version": "teste"})
    assert found["document_id"].to_list() == ["n1"] and json.loads(found["detalhe"][0])["escala_declarada"] == "UNIDADE"


def test_a_new_company_is_proposed_only_if_no_decision_covers_it_and_it_is_not_financial():
    from marketdata.live import companies

    index = pl.DataFrame({"cd_cvm": ["1", "2", "3", "4", "5", "5"], "reference_date": ["2026-06-30"] * 5 + ["2026-09-30"]})
    cadastre = pl.DataFrame({"cd_cvm": ["000001", "000002", "000003", "000004", "000005"], "DENOM_SOCIAL": ["JA AVALIADA", "BANCO", "SO DEBENTURE", "CANCELADA", "NOVA"],
                             "SETOR_ATIV": ["Alimentos", "Bancos", "Alimentos", "Alimentos", "Alimentos"], "CATEG_REG": ["Categoria A", "Categoria A", "Categoria B", "Categoria A", "Categoria A"],
                             "SIT": ["ATIVO", "ATIVO", "ATIVO", "CANCELADA", "ATIVO"], "TP_MERC": ["BOLSA"] * 5, "CNPJ_CIA": ["x"] * 5})
    found = companies.propose(index, cadastre, {"000001"})
    assert found["nome"].to_list() == ["NOVA"] and found["documentos"].item() == 2 and found["ultima_referencia"].item() == "2026-09-30"


def test_the_live_releases_follow_the_anchor_newest_first(tmp_path):
    from marketdata.fundamentals.release import list_releases

    assert list_releases(tmp_path) == [ANCHOR]
    (tmp_path / "data/live").mkdir(parents=True)
    (tmp_path / "data/live/catalogo_live.json").write_text(json.dumps({"latest": "20261216", "releases": {"20261116": {}, "20261216": {}}}), encoding="utf8")
    assert list_releases(tmp_path) == [ANCHOR, "20261216", "20261116"]
    (tmp_path / "data/live/catalogo_live.json").write_text(json.dumps({"latest": "replay_dez", "releases": {"safra_nov": {}, "replay_dez": {}, "a_jan": {}}}), encoding="utf8")
    assert list_releases(tmp_path) == [ANCHOR, "replay_dez", "a_jan", "safra_nov"]  # latest of the catalog first, then the order of registration, not the alphabet


def test_a_moved_restated_cutoff_lets_change_only_the_restated_columns_of_the_companies_it_reaches():
    documents = pl.DataFrame({"company_id": ["A", "B", "C", "D"], "document_id": ["1", "2", "3", "4"], "filing_date": ["2026-08-24", "2026-08-31", "2026-11-03", "2026-09-10"]})
    assert release.seen_by_the_cutoff(documents, "2026-08-24", "2026-11-02", changed=["D"]) == {"B": ["2"]}
    changes = pl.DataFrame({"coluna": ["revenue_ttm_restated", "revenue_ttm_yoy_single_basis__basis", "revenue_ttm", "revenue_ttm"], "company_id": ["B", "B", "D", "B"]})
    assert release.outside_restated(changes, ["B"]).rows() == [("revenue_ttm", "B")]


def test_the_universe_rule_needs_an_exchange_share_traded_in_the_standard_lot_before_the_vintage_year():
    from marketdata.live import companies

    proposed = pl.DataFrame({"cd_cvm": ["1", "2", "3", "4", "5", "6"], "nome": list("ABCDEF"), "setor": ["x"] * 6, "mercado": ["BOLSA"] * 6,
                             "cnpj": ["11.111.111/0001-11", "22", "33", "44", "55", "66"], "pais": ["BRASIL", "BRASIL", "BRASIL", "BRASIL", "EGITO", None]})
    tickers = pl.DataFrame({"cnpj_digitos": ["11111111000111", "33", "44", "66"], "ticker": ["AAAA3", "CCCC3", "DDDD3", "FFFF4"]})
    trading = pl.DataFrame({"ticker": ["AAAA3", "DDDD3", "FFFF4"], "primeiro_pregao": ["2015-01-02", "2026-03-02", "2011-01-03"], "ultimo_pregao": ["2026-10-01"] * 3, "pregoes": [900, 100, 10]},
                           schema_overrides={"pregoes": pl.UInt32})
    ruled = companies.apply_rule(proposed, tickers, trading, 2026)
    assert dict(zip(ruled["cd_cvm"], ruled["motivo"])) == {"1": None, "2": "sem ação no FCA", "3": "sem pregão no lote padrão desde 2011", "4": "estreia em 2026",
                                                            "5": "emissor estrangeiro", "6": None}
    assert ruled.filter("atende_regra")["cd_cvm"].to_list() == ["1", "6"]
    otc = companies.apply_rule(proposed.with_columns(pl.lit("BALCÃO ORGANIZADO").alias("mercado")), tickers, trading, 2026)
    assert set(otc["motivo"].drop_nulls()) >= {"negociação só em balcão"} and not otc["atende_regra"].any()


def test_exchange_tickers_come_from_shares_on_the_exchange_without_the_over_the_counter_suffix(tmp_path):
    import zipfile

    from marketdata.live import companies

    body = ("CNPJ_Companhia;Valor_Mobiliario;Codigo_Negociacao;Mercado\n11.111.111/0001-11;Ações Ordinárias;AAAA3;Bolsa\n11.111.111/0001-11;Debêntures;AAAA11;Bolsa\n"
            "22.222.222/0001-22;Ações Ordinárias;BBBB3B;Bolsa\n33.333.333/0001-33;Ações Preferenciais;CCCC4;Balcão Organizado\n").encode("latin1")
    with zipfile.ZipFile(tmp_path / "fca_cia_aberta_2026.zip", "w") as archive:
        archive.writestr("fca_cia_aberta_valor_mobiliario_2026.csv", body)
    assert companies.exchange_tickers([tmp_path / "fca_cia_aberta_2026.zip"]).rows() == [("11111111000111", "AAAA3"), ("33333333000133", "CCCC4")]  # the self-declared market is not read


def test_a_vintage_covers_seven_years_of_archives():
    import datetime as dt

    from marketdata.live import sources

    assert sources.cvm_years(dt.date(2026, 11, 16)) == list(range(2020, 2027))


def test_the_rewrite_gate_reads_any_two_lineages(tmp_path):
    from marketdata.live import update

    old = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2026-03-31", "2026-06-30"], "variable": ["x", "x"], "value": [1.0, 2.0], "result_available_from": [None, None]},
                       schema_overrides={"result_available_from": pl.String})
    old.write_parquet(tmp_path / "old.parquet")
    pl.DataFrame({"filing_date": ["2026-08-10"]}).write_parquet(tmp_path / "docs.parquet")
    old.with_columns(pl.when(pl.col("reference_date") == "2026-03-31").then(9.0).otherwise("value").alias("value")).write_parquet(tmp_path / "new.parquet")
    gate = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet")
    assert not gate["ok"] and gate["reescritas"] == 1 and gate["celulas_conferidas"] == 2


def test_a_new_company_comes_from_the_vintage_only_when_its_whole_history_is_in_it(tmp_path):
    from marketdata.live import vintage

    (tmp_path / "cad").mkdir()
    (tmp_path / "cad/cad_cia_aberta.csv").write_text("CD_CVM;DT_REG;DT_INI_SIT\n27693;2024-11-05;2024-11-05\n1234;2019-05-02;2019-05-02\n", encoding="latin1")
    seven = set(range(2020, 2027))
    assert vintage.whole_history(tmp_path, tmp_path, seven, ["027693", "001234"]) == (["027693"], ["001234"])
    assert vintage.whole_history(tmp_path, tmp_path, {2025, 2026}, ["027693"]) == ([], ["027693"])  # a two-year vintage misses the DFP 2023 of the registration
    assert vintage.whole_history(tmp_path, tmp_path, seven - {2022}, ["027693"]) == ([], ["027693"])  # a year missing proves nothing
    assert vintage.whole_history(tmp_path, tmp_path, seven, []) == ([], [])


def _reference(*rows):
    columns = ["internal_company_id", "nome_empresarial", "tickers_observados", "codigo_cvm", "cnpj_digits", "setor_atividade_cvm", "situacao_registro_cvm"]
    return pl.DataFrame([dict(zip(columns, r)) for r in rows], schema={c: pl.String for c in columns})


def test_a_new_company_enters_the_companies_table_from_the_reference_and_the_others_keep_their_rows():
    previous = pl.DataFrame({"name": ["ALFA", "BRISANET PARTICIPAÇÕES"], "company_id": ["A", "BR_CVM_026085"], "ticker": ["ALFA3", "BRST3"], "codigo_cvm": ["000001", "026085"],
                             "cnpj": ["1", "19796586000170"], "sector": ["Energia", "Telecom"], "situacao": ["Ativo", "Ativo"], "observations": [10, 16]},
                            schema_overrides={"observations": pl.UInt32})
    counts = pl.DataFrame({"company_id": ["A", "BR_CVM_026085", "BR_CVM_027693"], "observations": [11, 16, 11]}, schema_overrides={"observations": pl.UInt32})
    reference = _reference(("BR_CVM_027693", "BRISANET SERVIÇOS", "BRST3", "027693", "04601397000128", "Telecomunicações", "Ativo"),
                           ("A", "ALFA RENOMEADA", "ALFA3", "000001", "1", "Energia", "Ativo"), (None, "EXCLUÍDA", None, "009999", "9", "Bancos", "Ativo"))
    sheet = release.company_sheet(previous, counts, reference)
    assert sheet.schema == previous.schema
    assert sheet.filter(pl.col("company_id") == "BR_CVM_027693").rows() == [("BRISANET SERVIÇOS", "BR_CVM_027693", "BRST3", "027693", "04601397000128", "Telecomunicações", "Ativo", 11)]
    assert sheet.filter(pl.col("company_id") == "A").rows() == [("ALFA", "A", "ALFA3", "000001", "1", "Energia", "Ativo", 11)]  # an old row keeps its text and only counts again
    assert release.company_sheet(previous, counts.head(2), reference).height == 2


def test_a_new_company_without_a_single_reference_row_stops_the_release():
    previous = pl.DataFrame({"name": ["ALFA"], "company_id": ["A"], "ticker": ["ALFA3"], "codigo_cvm": ["000001"], "cnpj": ["1"], "sector": ["Energia"], "situacao": ["Ativo"],
                             "observations": [10]}, schema_overrides={"observations": pl.UInt32})
    counts = pl.DataFrame({"company_id": ["A", "N"], "observations": [10, 3]}, schema_overrides={"observations": pl.UInt32})
    with pytest.raises(release.PublishError, match=r"faltam \['N'\]"):
        release.company_sheet(previous, counts, _reference())
    twice = _reference(("N", "NOVA", None, "000002", "2", "Energia", "Ativo"), ("N", "NOVA S.A.", None, "000002", "2", "Energia", "Ativo"))
    with pytest.raises(release.PublishError, match=r"repetidas \['N'\]"):
        release.company_sheet(previous, counts, twice)


def test_the_release_universe_flags_new_only_the_companies_the_previous_release_lacks():
    selection = pl.DataFrame({"company_id": ["B", "A", "N"]})
    universe = release.release_universe(selection, ["A", "B"])
    assert universe.rows() == [("A", False), ("B", False), ("N", True)]
    assert universe.columns == ["company_id", release.NEW_FLAG]


def test_the_companies_reference_has_one_row_for_each_company_of_the_live_selection():
    from marketdata.fundamentals.release import project_root
    from marketdata.live import ingest

    root = project_root()
    reference = pl.read_parquet(root / ingest.REFERENCE, columns=["internal_company_id"])["internal_company_id"].drop_nulls()
    selection = pl.read_parquet(root / ingest.SELECTION, columns=["company_id"])["company_id"]
    assert reference.is_duplicated().sum() == 0
    assert set(selection.to_list()) <= set(reference.to_list())


def test_the_release_configuration_drops_the_panel_ticker_and_rewrites_its_guide_entry(tmp_path):
    """PENDENCIAS_PROXIMA_VERSAO.md, 0i: the live releases leave the panel's ``ticker`` out (deliver tolerates a previous panel without it), and the guide's
    "Ticker" entry, inherited from v17, says where the symbol is now read."""
    class FakeRun:
        root, work = Path(__file__).resolve().parents[1], tmp_path / "vivo_x"
        configs = work / "configs"

        def config(self, name):
            return self.configs / f"{name}.json"

    run = FakeRun()
    run.configs.mkdir(parents=True)
    run.config("run_pit").write_text(json.dumps({"stages": [{"name": "current", "accounts": "contas.parquet"}], "documents": "d.parquet", "selection": "s.parquet"}), encoding="utf8")
    run.config("basic_config_v17").write_text(json.dumps({"account_controls": "controles.csv"}), encoding="utf8")
    previous = {"entrega": tmp_path / "anterior", "lacunas": tmp_path / "celulas.parquet", "nome": "anterior", "corte_reapresentado": "2026-11-02", "mercado_de": ANCHOR}
    previous["entrega"].mkdir()
    pl.DataFrame({"company_id": ["A"]}).write_parquet(previous["entrega"] / "painel_fundamentos.parquet")
    cfg = release.release_config("x", run, previous, tmp_path / "saida", tmp_path / "lacunas", [], pl.DataFrame({"company_id": [], "reference_date": []}), tmp_path / "u.parquet")
    assert cfg["dropped_columns"] == ["ticker"] and cfg["guide"]["replace_subjects"] == {"Ticker": release.TICKER_GUIDE}
    v17_guide = json.loads((run.root / "versionado/exports/v17_20261030/orientacoes.json").read_text(encoding="utf8"))
    ticker = [g for g in release_guide(v17_guide, cfg["guide"], rows=1, new_rows=0, companies=1) if g["assunto"] == "Ticker"]
    assert ticker == [{"assunto": "Ticker", "orientacao": release.TICKER_GUIDE}] and "ticker_at" in release.TICKER_GUIDE and "7.653" not in release.TICKER_GUIDE


# release.build end to end, with the engine's heavy steps replaced: the curation key of the previous release, the carry and the receipt

def _parquet(path, frame=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    (frame if frame is not None else pl.DataFrame({"x": [1]})).write_parquet(path)
    return path


def _build_fixture(tmp_path, monkeypatch, *, queue=True, decisions=None, hashes=("h1",)):
    """A previous live release r1 (its queue: a finding on version 1 of B's ITR 2T26 and an escala_suspeita of A) and a finished run r2 in which B filed version 2.
    Returns the project root."""
    from marketdata.live import update
    from marketdata.services import panel_release

    root, engine = tmp_path / "projeto", tmp_path / "motor"
    monkeypatch.setattr(update, "ENGINE_ROOT", engine)
    files = {key: f"data/live/r1/{key}.parquet" for key in [*ANCHORS[ANCHOR], "signatures", "gap_cells"]} | {"documents": "data/live/r1/documentos.parquet",
                                                                                                         "panel": "data/live/r1/painel_fundamentos.parquet"}
    if queue:
        files["curation"] = "data/live/r1/curadoria_pendente.parquet"
    for name in files.values():
        _parquet(root / name)
    previous_docs = pl.DataFrame({"document_key": ["B|v1", "A|a1"], "document_id": ["v1", "a1"], "company_id": ["B", "A"], "document_type": ["ITR", "ITR"],
                                  "reference_date": ["2026-06-30", "2026-03-31"], "filing_date": ["2026-08-10", "2026-05-10"], "filing_version": [1, 1]})
    _parquet(root / files["documents"], previous_docs)
    _parquet(root / files["panel"], pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2026-03-31", "2026-06-30"]}))
    if queue:
        old = pl.DataFrame([{"company_id": "B", "reference_date": "2026-06-30", "document_id": "v1", "detector": "consolidado_igual_individual", "detalhe": "x", "estado": "pendente", "desde": "r1"},
                            {"company_id": "A", "reference_date": "2026-03-31", "document_id": "a1", "detector": "escala_suspeita", "detalhe": "y", "estado": "pendente", "desde": "r1"},
                            {"company_id": "A", "reference_date": "2026-03-31", "document_id": "a1", "detector": "quebra_fco", "detalhe": "z", "estado": "pendente", "desde": "r1"}],
                           schema=curation.QUEUE_COLUMNS)
        _parquet(root / files["curation"], old)
    (root / "data/live/r1/release.json").write_text(json.dumps({"nome": "r1", "files": files, "corte_reapresentado": "2026-08-31"}), encoding="utf8")
    (root / "data/live/catalogo_live.json").write_text(json.dumps({"latest": "r1", "releases": {"r1": files}, "versoes": {"r1": {"numero": "2.0", "x": 2, "y": 0, "completa": False, "anterior": "v17", "metodo": {}}}}), encoding="utf8")
    _parquet(root / release.ingest.REFERENCE)
    if decisions is not None:
        (root / curation.DECISIONS).parent.mkdir(parents=True, exist_ok=True)
        (root / curation.DECISIONS).write_text(json.dumps({"decisoes": decisions}), encoding="utf8")

    run = update.Run("r2", root)
    for needed in ("pit/reintegrado/manifest.json", "restated/reintegrado/manifest.json", "icpc09/regeneracao/regeneration_manifest.json"):
        (run.work / needed).parent.mkdir(parents=True, exist_ok=True)
        (run.work / needed).write_text("{}", encoding="utf8")
    _parquet(run.work / "restated/lacunas/celulas.parquet")
    _parquet(run.work / "pit/lacunas_final/celulas.parquet")
    for variant in ("pit", "restated"):
        _parquet(run.work / variant / "reintegrado/analytical_long.parquet", pl.DataFrame({"company_id": ["A"] * len(hashes), "ttm_policy_sha256": list(hashes)}))
    _parquet(run.work / "pit/reintegrado/analytical_wide.parquet",
             pl.DataFrame({"company_id": ["A", "B", "A"], "reference_date": ["2026-03-31", "2026-06-30", "2026-06-30"]}))
    documents = pl.concat([previous_docs, pl.DataFrame({"document_key": ["B|v2", "A|n1"], "document_id": ["v2", "n1"], "company_id": ["B", "A"], "document_type": ["ITR", "ITR"],
                                                         "reference_date": ["2026-06-30", "2026-06-30"], "filing_date": ["2026-09-01", "2026-08-12"], "filing_version": [2, 1]})])
    _parquet(run.work / "documentos.parquet", documents)
    _parquet(run.work / "contas.parquet", accounts([{"document_id": "n1", "document_key": "A|n1", "statement_type": "BPA", "consolidated": True, "analytic_value": 1.0}]))
    _parquet(run.work / "selecao.parquet", pl.DataFrame({"company_id": ["A", "B"]}))
    run.configs.mkdir(parents=True)
    (run.work / "politica.json").write_text("{}", encoding="utf8")
    (run.config("run_pit")).write_text(json.dumps({"documents": str(run.work / "documentos.parquet"), "selection": str(run.work / "selecao.parquet"),
                                                   "comparability_policy": str(run.work / "politica.json"), "stages": [{"name": "current", "accounts": str(run.work / "contas.parquet")}]}), encoding="utf8")
    (run.config("run_restated")).write_text(json.dumps({"documents": str(run.work / "documentos.parquet"), "snapshot_cutoff": "2026-11-30"}), encoding="utf8")
    (run.config("lacunas_pit_final")).write_text("{}", encoding="utf8")
    (run.work / "preparo.json").write_text("{}", encoding="utf8")
    (tmp_path / "explicacoes.csv").write_text("company_id,reference_date\n", encoding="utf8")

    def deliver(config):
        staging = Path(config).parent / "release"
        _parquet(staging / "painel_fundamentos.parquet", pl.DataFrame({"company_id": ["A", "B", "A"], "reference_date": ["2026-03-31", "2026-06-30", "2026-06-30"],
                                                                       "observation_document": ["a1", "v2", "n1"]}))
        _parquet(staging / "mudancas_vs_r1.parquet", pl.DataFrame(schema={"coluna": pl.String, "company_id": pl.String, "linhas": pl.Int64, "causa": pl.String}))
        return {"rows": 3, "companies": 2}

    def audit_gaps(*args, **kwargs):
        _parquet(run.work / "publicacao/lacunas/celulas.parquet")

    monkeypatch.setattr(update, "_inputs", lambda r: {})
    monkeypatch.setattr(update, "_controls", lambda r: None)
    monkeypatch.setattr(incremental, "company_signatures", lambda inputs: pl.DataFrame({"company_id": ["A"], "fonte": ["controles"], "sha256": ["s"]}))
    monkeypatch.setattr(release, "input_changes", lambda earlier, current: (["A", "B"], []))
    monkeypatch.setattr(update, "rewrite_gate", lambda *a, **k: {"ok": True, "celulas_conferidas": 0, "reescritas": 0})
    monkeypatch.setattr(release.subprocess, "run", audit_gaps)
    monkeypatch.setattr(release, "release_config", lambda *a, **k: {"quality_gate": {"scale_explanations": str(tmp_path / "explicacoes.csv")}, "labels": {"previous": "r1"},
                                                                     "allowed_changes": {}, "guide": {"orientacao": ""}})
    monkeypatch.setattr(release, "company_sheet", lambda *a: pl.DataFrame({"company_id": ["A", "B"]}))
    monkeypatch.setattr(panel_release, "deliver", deliver)
    monkeypatch.setattr(release, "_slim_lineage", lambda *a, **k: [])
    monkeypatch.setattr(tables, "column_classes", lambda *a: pl.DataFrame({"coluna": ["x"]}))
    monkeypatch.setattr(tables, "known_later", lambda *a, **k: (pl.DataFrame({"x": [1]}), pl.DataFrame({"x": [1]}), pl.Series([], dtype=pl.String)))
    return root


def test_build_carries_the_previous_queue_and_writes_the_curation_receipt(tmp_path, monkeypatch):
    stray = {"company_id": "B", "reference_date": "2026-06-30", "document_id": "v9", "detector": "quebra_fco", "estado": "revisado_sem_mudanca", "data": "2026-12-05",
             "release": "r1", "motivo": "teste", "prova": "docs/operacao/ATUALIZACAO.md"}
    root = _build_fixture(tmp_path, monkeypatch, decisions=[stray])
    receipt = release.build("r2", root=root)
    staging = update.Run(receipt["rodada"], root).work / "publicacao/release"
    queue = pl.read_parquet(staging / "curadoria_pendente.parquet")
    # v1's finding ends with version 2 still listed next to it; escala_suspeita is never carried; quebra_fco of a1 passes on; A's new key is this release's
    assert queue.select("company_id", "document_id", "detector", "desde").rows() == [("A", "a1", "quebra_fco", "r1"), ("A", "n1", "linha_nova", "r2")]
    assert receipt["curadoria_pendente"] == 2 and receipt["arquivos"]["curation"] == "curadoria_pendente.parquet"
    carried = receipt["curadoria"]
    assert (carried["novos"], carried["carregados"], carried["encerrados_por_versao_nova"], carried["painel_inteiro_nao_carregado"], carried["encerrados_por_documento"]) == (1, 1, 1, 1, 0)
    assert carried["decisoes_sem_achado"] == [{k: stray[k] for k in curation.FINDING}] and carried["por_estado"] == {"pendente": 2}
    assert receipt["curadoria_decisoes"]["decisoes"] == 1 and len(receipt["curadoria_decisoes"]["sha256"]) == 64
    assert json.loads((staging / "release.json").read_text("utf8"))["files"]["curation"] == str(staging / "curadoria_pendente.parquet")


def test_build_hands_the_new_texts_of_the_dictionary_to_the_delivery_and_records_the_file(tmp_path, monkeypatch):
    root = _build_fixture(tmp_path, monkeypatch)
    (root / "textos.json").write_text(json.dumps({"painel": {"substitui": {"cash": {"definition": "pela DFC"}}}}), encoding="utf8")
    receipt = release.build("r2", root=root, texts=Path("textos.json"))
    assert receipt["textos_do_dicionario"]["variaveis"] == ["cash"] and len(receipt["textos_do_dicionario"]["sha256"]) == 64
    config = json.loads((update.Run(receipt["rodada"], root).work / "publicacao/release_panel.json").read_text("utf8"))
    assert config["dictionary_texts"] == {"cash": {"definition": "pela DFC"}}
    assert "textos_do_dicionario" not in release.build("r2", root=root)


def test_build_dates_cells_by_a_replaced_version_the_pit_lineage_cites_and_lists_it_in_the_receipt(tmp_path, monkeypatch):
    root = _build_fixture(tmp_path, monkeypatch)
    replaced = [{"chave": "A|DFP|2025-12-31|1|v1", "entrega": "2026-04-04", "substituta": "A|DFP|2025-12-31|2|v2"}]
    calls, extras = [], []
    monkeypatch.setattr(release, "_slim_lineage", lambda source, target, documents=None, fallback=None: calls.append((Path(target).name, fallback)) or (replaced if fallback else []))
    monkeypatch.setattr(tables, "known_later", lambda *a, **k: extras.append(k.get("extra")) or (pl.DataFrame({"x": [1]}), pl.DataFrame({"x": [1]}), pl.Series([], dtype=pl.String)))
    receipt = release.build("r2", root=root)
    from marketdata.live import update

    restated = json.loads(update.Run("r2", root).config("run_restated").read_text("utf8"))["documents"]
    assert calls == [("linhagem_pit.parquet", Path(restated)), ("linhagem_reapresentado.parquet", None)]  # only the point-in-time lineage takes the restated list as fallback
    assert extras == [{"A|DFP|2025-12-31|1|v1": "2026-04-04"}] and receipt["versoes_substituidas_citadas"] == replaced


def test_build_without_a_previous_queue_key_starts_one_and_a_queue_missing_on_disk_stops(tmp_path, monkeypatch):
    root = _build_fixture(tmp_path / "sem_chave", monkeypatch, queue=False)
    assert release.previous_release("latest", root)["curadoria"] is None
    receipt = release.build("r2", root=root)
    assert receipt["curadoria"]["carregados"] == 0 and receipt["curadoria_decisoes"] is None and receipt["versoes_substituidas_citadas"] is None
    root = _build_fixture(tmp_path / "ausente", monkeypatch)
    (root / "data/live/r1/curadoria_pendente.parquet").unlink()  # not synced by OneDrive: the open findings would vanish
    with pytest.raises(ReleaseError, match="arquivo ausente"):
        release.build("r2", root=root)


def test_build_refuses_a_run_with_two_ttm_policies_in_a_view(tmp_path, monkeypatch):
    root = _build_fixture(tmp_path, monkeypatch, hashes=("h1", "h2"))
    with pytest.raises(release.PublishError, match="mais de um ttm_policy_sha256"):
        release.build("r2", root=root)


def test_the_receipt_names_the_run_and_the_documents_by_sha256(tmp_path, monkeypatch):
    """12/12/2026: release.json carries no staging folder: the run by its label, its documents by the copy in the release and their sha256."""
    root = _build_fixture(tmp_path, monkeypatch)
    receipt = release.build("r2", root=root)
    assert receipt["rodada"] == "r2" and set(receipt["documentos_da_rodada"]) == {"arquivo", "sha256"} and len(receipt["documentos_da_rodada"]["sha256"]) == 64


def test_the_release_configuration_reads_the_run_relative_to_its_folder(tmp_path):
    """12/12/2026: deliver resolves the configuration's paths from <run>/publicacao, so the run's files go relative to it and the manifest names no machine."""
    class FakeRun:
        root, work = Path(__file__).resolve().parents[1], tmp_path / "vivo_x"
        configs = work / "configs"

        def config(self, name):
            return self.configs / f"{name}.json"

    run = FakeRun()
    run.configs.mkdir(parents=True)
    run.config("run_pit").write_text(json.dumps({"stages": [{"name": "current", "accounts": "contas.parquet"}], "documents": str(run.work / "insumos/d.parquet"),
                                                 "selection": str(tmp_path / "s.parquet")}), encoding="utf8")
    run.config("basic_config_v17").write_text(json.dumps({"account_controls": "controles.csv"}), encoding="utf8")
    previous = {"entrega": tmp_path / "anterior", "lacunas": tmp_path / "celulas.parquet", "nome": "anterior", "corte_reapresentado": "2026-11-02", "mercado_de": ANCHOR}
    previous["entrega"].mkdir()
    pl.DataFrame({"company_id": ["A"]}).write_parquet(previous["entrega"] / "painel_fundamentos.parquet")
    work = run.work / "publicacao"
    cfg = release.release_config("x", run, previous, work / "release", work / "lacunas", [], pl.DataFrame({"company_id": [], "reference_date": []}), work / "u.parquet")
    assert (cfg["output"], cfg["universe"], cfg["documents"], cfg["runs"]["pit"], cfg["runs"]["pit_gaps"]) == (
        "release", "u.parquet", "../insumos/d.parquet", "../pit/reintegrado", "lacunas")
    assert cfg["selection"] == str(tmp_path / "s.parquet") and cfg["previous_delivery"] == str(previous["entrega"])


def test_the_first_versions_are_those_of_the_preparation_that_the_previous_release_lacked(tmp_path, monkeypatch):
    run = update.Run("r9", tmp_path)
    monkeypatch.setattr(type(run), "work", property(lambda self: tmp_path / "r9"), raising=False)
    (tmp_path / "r9").mkdir()
    keys = lambda *k: pl.DataFrame({"document_key": list(k)})
    keys("S|ITR|2021-09-30|2|51", "S|ITR|2021-09-30|1|50", "S|ITR|2021-06-30|1|40", "S|ITR|2026-09-30|1|90").write_parquet(tmp_path / "agora.parquet")
    keys("S|ITR|2021-09-30|2|51", "S|ITR|2021-06-30|1|40").write_parquet(tmp_path / "antes.parquet")
    keys("S|DFP|2020-12-31|1|60", "S|DFP|2019-12-31|1|61", "S|DFP|2020-12-31|2|62").write_parquet(tmp_path / "reapresentada.parquet")
    monkeypatch.setattr(release, "pit_documents", lambda r: str(tmp_path / "agora.parquet"))
    monkeypatch.setattr(release, "restated_documents", lambda r: str(tmp_path / "reapresentada.parquet"))
    assert release.first_versions(run, tmp_path / "antes.parquet") == []  # a run prepared without --versao1
    (tmp_path / "r9/preparo.json").write_text(json.dumps({"por_versao": {"50": {}, "40": {}, "77": {}, "60": {}, "61": {"causa": "ja_na_rodada"}}}), encoding="utf8")
    # the DFP of 2020 entered only the restated list; the one of 2019 was already in the earlier run
    assert release.first_versions(run, tmp_path / "antes.parquet") == ["S|DFP|2020-12-31|1|60", "S|ITR|2021-09-30|1|50"]
