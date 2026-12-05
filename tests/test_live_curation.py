"""Curation queue between releases: a stable detail, the registry of decisions and the carry of open findings (marketdata/live/curation.py).

Each of the three rules is a constant of curation.py; every test of a rule runs it with both values, so changing the researcher's answer changes only the constant."""
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import curation
from marketdata.utils.files import compute_file_sha256

ROOT = Path(__file__).resolve().parents[1]


def finding(document="d1", detector="comparativo_consolidado_zerado", company="A", date="2026-06-30", detail="x"):
    return {"company_id": company, "reference_date": date, "document_id": document, "detector": detector, "detalhe": detail}


def frame(rows, extra=None):
    schema = curation.COLUMNS | (extra or {})
    return pl.DataFrame(rows, schema=schema)


def decision(document="d1", detector="comparativo_consolidado_zerado", estado="revisado_sem_mudanca", prova="docs/operacao/ATUALIZACAO.md", company="A", date="2026-06-30"):
    return {"company_id": company, "reference_date": date, "document_id": document, "detector": detector, "estado": estado, "data": "2026-12-05", "release": "r1",
            "motivo": "teste", "prova": prova}


def registry(tmp_path, entries, rules=("R1",)):
    (tmp_path / "regras.json").write_text(json.dumps({"rules": [{"rule_id": r} for r in rules]}), encoding="utf8")
    (tmp_path / "decisoes.json").write_text(json.dumps({"decisoes": entries}), encoding="utf8")
    return curation.load_decisions(tmp_path / "decisoes.json", tmp_path / "regras.json")


DOCS = pl.Series(["d1", "d2"])


# 1. the detail is the same whatever the order of the rows

def accounts(rows):
    columns = ["company_id", "document_id", "document_key", "document_type", "reference_date", "statement_type", "consolidated", "currency", "scale", "account_code", "start_date", "end_date",
               "exercise_order", "equity_column", "quality_status", "analytic_value"]
    defaults = {"company_id": "A", "document_id": "n1", "document_key": "A|n1", "document_type": "ITR", "reference_date": "2026-06-30", "statement_type": "DRE", "currency": "REAL",
                "scale": "MIL", "account_code": "3.01", "exercise_order": "ÚLTIMO", "equity_column": None, "quality_status": "available", "start_date": "2026-04-01", "end_date": "2026-06-30"}
    return pl.DataFrame([{c: (defaults | r).get(c) for c in columns} for r in rows], schema_overrides={"analytic_value": pl.Float64, "equity_column": pl.String, "start_date": pl.String})


NEW = pl.DataFrame({"document_id": ["n1"], "company_id": ["A"], "reference_date": ["2026-06-30"]})
QUARTER, YEAR = {"start_date": "2026-04-01"}, {"start_date": "2026-01-01"}
LAST_QUARTER, LAST_YEAR = {"start_date": "2025-04-01", "end_date": "2025-06-30"}, {"start_date": "2025-01-01", "end_date": "2025-06-30"}


def shuffled(rows, seed):
    return accounts(rows).sample(fraction=1.0, shuffle=True, seed=seed)


def test_the_detail_of_a_consolidated_equal_to_individual_finding_reads_the_comparative_of_its_own_window():
    # Nexpe: the quarter and the year to date are both equal across scopes; each comparative is the same window one year earlier, with its own values
    rows = [QUARTER | {"consolidated": True, "analytic_value": 100.0}, QUARTER | {"consolidated": False, "analytic_value": 100.0},
            YEAR | {"consolidated": True, "analytic_value": 300.0}, YEAR | {"consolidated": False, "analytic_value": 300.0},
            LAST_QUARTER | {"exercise_order": "PENÚLTIMO", "consolidated": True, "analytic_value": 179.0},
            LAST_QUARTER | {"exercise_order": "PENÚLTIMO", "consolidated": False, "analytic_value": 150.0},
            LAST_YEAR | {"exercise_order": "PENÚLTIMO", "consolidated": True, "analytic_value": 513.0},
            LAST_YEAR | {"exercise_order": "PENÚLTIMO", "consolidated": False, "analytic_value": 400.0}]
    details = {curation.consolidated_equal_to_individual(shuffled(rows, seed), NEW)["detalhe"].item() for seed in range(12)}
    assert details == {"receita do período 300.0 nos dois escopos; comparativo 513.0 consolidado e 400.0 individual"}
    # a comparative of another window does not pair with the current one
    other = [r | {"start_date": "2024-01-01", "end_date": "2024-06-30"} if r.get("exercise_order") == "PENÚLTIMO" else r for r in rows]
    assert curation.consolidated_equal_to_individual(accounts(other), NEW).is_empty()


def test_the_detail_of_a_zeroed_comparative_and_of_a_cash_flow_break_does_not_depend_on_the_order():
    zero = [window | {"exercise_order": "PENÚLTIMO", "consolidated": scope, "analytic_value": 0.0 if scope else 5.0} for window in (LAST_QUARTER, LAST_YEAR) for scope in (True, False)]
    assert {curation.zeroed_comparatives(shuffled(zero, seed), NEW)["detalhe"].item() for seed in range(12)} == {"janela 2025-01-01 a 2025-06-30: consolidado todo zero, individual não"}
    flows = [{"document_id": d, "document_key": f"A|{d}", "reference_date": date, "statement_type": kind, "consolidated": scope, "analytic_value": 1.0}
             for d, date, kind in (("o1", "2026-03-31", "DFC_MI"), ("n1", "2026-06-30", "DFC_MD")) for scope in (True, False)]
    assert {curation.cash_flow_breaks(shuffled(flows, seed), NEW)["detalhe"].item() for seed in range(12)} == {"direto depois de indireto (consolidado: false)"}


# 2. the registry

def test_the_registry_checks_states_duplicates_and_the_rule_a_decision_cites(tmp_path):
    assert registry(tmp_path, [decision(), decision("d2", estado="regra", prova="R1"), decision("d3", estado="pendente", prova=None)]).height == 3
    with pytest.raises(ValueError, match="rule_id"):
        registry(tmp_path, [decision(estado="regra", prova="R9")])
    with pytest.raises(ValueError, match="mais de uma decisão"):
        registry(tmp_path, [decision(), decision(estado="pendente")])
    with pytest.raises(ValueError, match="estado 'resolvido'"):
        registry(tmp_path, [decision(estado="resolvido")])
    with pytest.raises(ValueError, match="faltam"):
        registry(tmp_path, [decision(prova=None)])
    assert curation.load_decisions(tmp_path / "nao_existe.json").is_empty()


def test_the_registry_in_the_project_is_valid():
    assert curation.load_decisions(ROOT / curation.DECISIONS, ROOT / curation.RULES).columns == list(curation.DECISION_FIELDS)


# 3. the carry

def test_an_open_finding_not_found_again_passes_on_and_keeps_the_release_where_it_first_appeared():
    previous = frame([finding("d1"), finding("d2", "quebra_fco")], {"estado": pl.String, "desde": pl.String}).with_columns(pl.lit("pendente").alias("estado"), pl.lit("r0").alias("desde"))
    receipt = {}
    queue = curation.carry(frame([finding("d2", "quebra_fco", detail="novo")]), previous, None, DOCS, "r2", "r1", receipt)
    assert queue.select("document_id", "estado", "desde", "detalhe").rows() == [("d1", "pendente", "r0", "x"), ("d2", "pendente", "r0", "novo")]
    assert receipt["novos"] == 1 and receipt["carregados"] == 1 and receipt["por_estado"] == {"pendente": 2}
    # a queue written before estado and desde existed: the finding dates from the previous release
    assert curation.carry(frame([]), frame([finding("d1")]), None, DOCS, "r2", "r1")["desde"].to_list() == ["r1"]
    # a new finding dates from this release
    assert curation.carry(frame([finding("d1")]), None, None, DOCS, "r2", "r1")["desde"].to_list() == ["r2"]


def test_a_reviewed_finding_and_a_finding_that_became_a_rule_do_not_come_back(tmp_path):
    decisions = registry(tmp_path, [decision("d1"), decision("d2", estado="regra", prova="R1")])
    previous = frame([finding("d1"), finding("d2")])
    receipt = {}
    assert curation.carry(frame([finding("d2")]), previous, decisions, DOCS, "r2", "r1", receipt).is_empty()
    assert receipt["fora_por_decisao"] == 2
    # a decision still pending keeps the finding, with that state
    pending = registry(tmp_path, [decision("d1", estado="pendente", prova=None)])
    assert curation.carry(frame([]), previous.head(1), pending, DOCS, "r2", "r1")["estado"].to_list() == ["pendente"]


def test_the_detail_is_not_part_of_the_key_of_a_decision(tmp_path):
    decisions = registry(tmp_path, [decision("d1")])
    assert curation.carry(frame([finding("d1", detail="outro texto")]), None, decisions, DOCS, "r2", "r1").is_empty()


@pytest.mark.parametrize("ends", [True, False])
def test_a_finding_ends_when_its_document_leaves_the_release_only_under_the_rule(monkeypatch, ends):
    monkeypatch.setattr(curation, "ENCERRA_QUANDO_DOCUMENTO_SAI", ends)
    previous = frame([finding("d1"), finding("v1")])  # v1: the first version, replaced by a new one (another document) or left out by versoes_fora
    receipt = {}
    queue = curation.carry(frame([]), previous, None, DOCS, "r2", "r1", receipt)
    assert queue["document_id"].to_list() == (["d1"] if ends else ["d1", "v1"])
    assert receipt["encerrados_por_documento"] == (1 if ends else 0)


@pytest.mark.parametrize("passes", [False, True])
def test_a_new_key_passes_on_only_under_the_rule(monkeypatch, passes):
    monkeypatch.setattr(curation, "LINHA_NOVA_PASSA_ADIANTE", passes)
    previous = frame([finding("d1", "linha_nova", detail="chave nova, sem regra feita à mão"), finding(None, "linha_nova", date="2026-09-30")])
    queue = curation.carry(frame([]), previous, None, DOCS, "r2", "r1")
    assert queue.height == (2 if passes else 0)


@pytest.mark.parametrize("leaves", [True, False])
def test_a_reviewed_suspected_scale_leaves_the_queue_or_stays_as_reviewed_under_the_rule(tmp_path, monkeypatch, leaves):
    monkeypatch.setattr(curation, "ESCALA_REVISADA_SAI_DA_FILA", leaves)
    # Revee: escala_suspeita reads the whole panel and is found again in every release
    found = frame([finding("d1", "escala_suspeita", company="BR_CVM_027650"), finding("d2", "escala_suspeita", company="BR_CVM_027650")])
    decisions = registry(tmp_path, [decision("d1", "escala_suspeita", company="BR_CVM_027650")])
    queue = curation.carry(found, found, decisions, DOCS, "r2", "r1")
    expected = [("d2", "pendente")] if leaves else [("d1", "revisado_sem_mudanca"), ("d2", "pendente")]
    assert queue.select("document_id", "estado").rows() == expected


def test_the_queue_carries_a_finding_of_a_company_without_new_input_and_never_rewrites_the_previous_queue(tmp_path):
    class Run:
        def config(self, name):
            return tmp_path / "run_pit.json"

    documents = pl.DataFrame({"document_key": ["B|d1", "A|n1"], "document_id": ["d1", "n1"], "company_id": ["B", "A"], "document_type": ["ITR", "ITR"],
                              "reference_date": ["2026-06-30", "2026-09-30"], "filing_date": ["2026-08-10", "2026-11-10"]})
    documents.write_parquet(tmp_path / "documentos.parquet")
    documents.filter(pl.col("company_id") == "B").write_parquet(tmp_path / "documentos_anteriores.parquet")
    accounts([{"document_id": "n1", "reference_date": "2026-09-30", "statement_type": "BPA", "consolidated": True, "analytic_value": 1.0}]).write_parquet(tmp_path / "contas.parquet")
    (tmp_path / "politica.json").write_text("{}", encoding="utf8")
    (tmp_path / "run_pit.json").write_text(json.dumps({"documents": str(tmp_path / "documentos.parquet"), "comparability_policy": str(tmp_path / "politica.json"),
                                                       "stages": [{"name": "current", "accounts": str(tmp_path / "contas.parquet")}]}), encoding="utf8")
    staging = tmp_path / "release"
    staging.mkdir()
    pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2026-09-30", "2026-06-30"], "observation_document": ["n1", "d1"]}).write_parquet(staging / "painel_fundamentos.parquet")
    (tmp_path / "explicacoes.csv").write_text("company_id,reference_date\n", encoding="utf8")
    frame([finding("d1", company="B")]).write_parquet(tmp_path / "fila_anterior.parquet")  # a published queue, written before estado and desde
    before = compute_file_sha256(tmp_path / "fila_anterior.parquet")
    new_keys = pl.DataFrame({"company_id": ["A"], "reference_date": ["2026-09-30"]})
    queue = curation.queue(Run(), staging, ["A"], new_keys, tmp_path / "documentos_anteriores.parquet", tmp_path / "explicacoes.csv",
                           previous_queue=tmp_path / "fila_anterior.parquet", decisions=None, label="r2", previous_name="r1")
    assert queue.select("company_id", "detector", "estado", "desde").rows() == [("A", "linha_nova", "pendente", "r2"), ("B", "comparativo_consolidado_zerado", "pendente", "r1")]
    assert compute_file_sha256(tmp_path / "fila_anterior.parquet") == before
