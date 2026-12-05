"""Live release: opening an unregistered folder, registering, expected new keys, the reader's tables and the curation detectors."""
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.fundamentals.release import ANCHOR, ANCHORS, ReleaseError, open_release
from marketdata.live import curation, incremental, release, tables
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
    v17_guide = json.loads((run.root / "data/exports/v17_20261030/orientacoes.json").read_text(encoding="utf8"))
    ticker = [g for g in release_guide(v17_guide, cfg["guide"], rows=1, new_rows=0, companies=1) if g["assunto"] == "Ticker"]
    assert ticker == [{"assunto": "Ticker", "orientacao": release.TICKER_GUIDE}] and "ticker_at" in release.TICKER_GUIDE and "7.653" not in release.TICKER_GUIDE
