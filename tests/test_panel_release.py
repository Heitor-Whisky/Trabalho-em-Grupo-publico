"""Panel release locks: previous keys compared column by column by company; gap lock classes; ICPC 09 agreement; delivery columns."""
import polars as pl

from marketdata.services import panel_release as pr


def test_compare_previous_reports_changes_by_company_with_allowed_causes():
    old = pl.DataFrame(dict(company_id=["A", "A", "B"], reference_date=["2020-03-31", "2020-06-30", "2020-03-31"], x=[1.0, 2.0, 3.0], s=["a", "b", "c"]))
    new = old.with_columns(pl.when(pl.col("company_id") == "B").then(3.0 + 1e-12).otherwise(pl.col("x")).alias("x"),
                           pl.when((pl.col("company_id") == "A") & (pl.col("reference_date") == "2020-06-30")).then(pl.lit("z")).otherwise(pl.col("s")).alias("s"))
    new = pl.concat([new, pl.DataFrame(dict(company_id=["C"], reference_date=["2020-03-31"], x=[9.0], s=["n"]))])
    changes = pr.compare_previous(old, new, {"A": "documentada"})
    assert changes.to_dicts() == [dict(coluna="s", company_id="A", linhas=1, causa="documentada")]  # floats within 1e-9 relative are equal
    assert pr.compare_previous(old, new, {})["causa"].to_list() == ["INESPERADA"]


def test_gap_lock_accepts_new_companies_and_explained_counts_only():
    gate = pl.DataFrame(dict(failure=["key_universe_changed", "internal_count_increased_for_cause", "internal_count_increased_for_cause"],
                             company_id=["N", None, None], variable=["v", "v", "w"], cause=[None, "c", "c"], before=[None, 1, 1], after=[None, 2, 3]))
    cells = pl.DataFrame(dict(company_id=["N", "N"], variable=["v", "w"], primary_cause=["c", "c"], gap_state=["internal", "internal"]))
    classes = pr.classify_gate(gate, ["N"], cells)["classe"].to_list()
    assert classes == ["companhia_nova_ou_com_mudanca_documentada", "contagem_por_causa_explicada", "inesperada"]


def test_agreement_and_delivery_columns():
    frame = pl.DataFrame(dict(icpc=[None, 1.0, 1000.0, 1000.0], owners=[1.0, None, 4500.0, 9000.0]))
    assert frame.select(pr.agreement(pl.col("icpc"), pl.col("owners")).alias("a"))["a"].to_list() == ["sem_icpc09", "sem_oficial", "concorda", "diverge"]
    assert pr.delivery_column("revenue_ttm_restated") and pr.delivery_column("lease_regime") and not pr.delivery_column("revenue_ttm")


def test_v12_renamed_keys_allowed_columns_and_scale_explanations():
    old = pl.DataFrame(dict(company_id=["A", "A", "B"], reference_date=["2024-02-28", "2024-05-31", "2024-03-31"], x=[1.0, 2.0, 3.0],
                            policy=["v11", "v11", "v11"]))
    renamed = pr.rename_previous_keys(old, [{"company_id": "A", "from": "2024-02-28", "to": "2024-02-29"}])
    assert renamed["reference_date"].to_list() == ["2024-02-29", "2024-05-31", "2024-03-31"]
    for bad in ({"company_id": "A", "from": "2023-12-31", "to": "2024-01-31"}, {"company_id": "A", "from": "2024-02-28", "to": "2024-05-31"}):
        try:
            pr.rename_previous_keys(old, [bad])
            raise AssertionError("chave renomeada inválida aceita")
        except ValueError:
            pass
    new = renamed.with_columns(pl.lit("v12").alias("policy"))
    changes = pr.compare_previous(renamed, new, {}, {"policy": "nova versão da política"})
    assert set(changes["causa"]) == {"nova versão da política"} and changes["linhas"].sum() == 3
    suspect = pl.DataFrame(dict(company_id=["A", "B"], reference_date=["2024-02-29", "2024-03-31"], assets=[1.0, 2.0]))
    notes = pl.DataFrame(dict(company_id=["A"], reference_date=["2024-02-29"], explicacao=["valor_confirmado_pela_companhia"]))
    out = pr.scale_explanations(suspect, notes)
    assert out["sem_explicacao"] == 1 and out["explicadas_fora_do_portao"] == 0
    extra = pl.concat([notes, pl.DataFrame(dict(company_id=["B", "C"], reference_date=["2024-03-31", "2020-01-31"], explicacao=["x", "y"]))])
    out = pr.scale_explanations(suspect, extra)
    assert out["sem_explicacao"] == 0 and out["explicadas_fora_do_portao"] == 1


def test_release_guide_drops_version_history_and_puts_the_new_entry_first():
    previous = [{"assunto": "O que muda na v14.1", "orientacao": "x"}, {"assunto": "Retornos", "orientacao": "y"},
                {"assunto": "O que mudou nesta entrega", "orientacao": "z"}]
    cfg = {"assunto": "Painel v15", "orientacao": "{rows} linhas", "drop_subject_prefixes": ["O que muda na ", "O que mudou nesta entrega"]}
    guide = pr.release_guide(previous, cfg, rows=3, new_rows=0, companies=1)
    assert [g["assunto"] for g in guide] == ["Painel v15", "Retornos"] and guide[0]["orientacao"] == "3 linhas"
    assert pr.release_guide(previous, None) == previous
    assert len(pr.release_guide(previous, {"assunto": "a", "orientacao": "b"})) == 4  # without prefixes nothing is dropped


def test_release_guide_replaces_the_text_of_named_subjects_in_place():
    previous = [{"assunto": "Retornos", "orientacao": "y"}, {"assunto": "Ticker", "orientacao": "vazia em 7.653 linhas"}]
    cfg = {"assunto": "Release vivo x", "orientacao": "{rows} linhas", "replace_subjects": {"Ticker": "saiu do painel", "Ausente": "ignorado"}}
    guide = pr.release_guide(previous, cfg, rows=3, new_rows=0, companies=1)
    assert guide == [{"assunto": "Release vivo x", "orientacao": "3 linhas"}, {"assunto": "Retornos", "orientacao": "y"},
                     {"assunto": "Ticker", "orientacao": "saiu do painel"}]
    assert previous[1]["orientacao"] == "vazia em 7.653 linhas"  # the previous guide is not changed
    assert pr.release_guide(previous, {"assunto": "a", "orientacao": "b", "replace_subjects": {}})[1:] == previous


def test_new_keys_outside_new_companies_need_a_listed_cause():
    added = pl.DataFrame({"company_id": ["N", "A", "A"], "reference_date": ["2026-03-31", "2026-06-30", "2026-02-28"]})
    allowed = [{"company_id": "A", "reference_date": "2026-06-30", "cause": "dfp_2026"}]
    assert pr.unlisted_new_keys(added, ["N"], allowed) == [("A", "2026-02-28")]
    assert pr.unlisted_new_keys(added, ["N", "A"], []) == []  # a company flagged as new may add keys
    try:
        pr.unlisted_new_keys(added, ["N"], [{"company_id": "A", "reference_date": "2026-06-30"}])
    except ValueError:
        pass
    else:
        raise AssertionError("an allowed key without cause must fail")
