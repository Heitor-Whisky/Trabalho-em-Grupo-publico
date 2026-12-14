"""Stage key contradicted_zero_comparative_rules (decisão de 14/12/2026, cartão "O valor do próprio período"): o zero do comparativo desmentido
pelo próprio período sai da disputa, e vale a linha do documento do próprio período conhecida no corte."""
import json
from pathlib import Path

from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.live import zero_comparativo as zc
from tests.test_knowledge_quarters import docs, row

ROOT = Path(__file__).resolve().parents[1]
PREFIX = zc.validate(json.loads((ROOT / zc.RULE).read_text("utf8")))["prefix"]
ASSETS = {"variable": "assets", "kind": "stock", "statements": ["BPA"], "code": "1", "names": ["Defined total"]}


def _rows(own=882_600, rule=PREFIX + "14734_abc"):
    """DFP 2010 (own period, filed 2011-03-30) and DFP 2011 (filed 2012-03-29) whose comparative of 2010 is zero, marked by the rule."""
    own_row = row("2010-12-31", None, own, "2011-03-30", statement_type="BPA", account_code="1")
    marked = row("2010-12-31", None, None, "2012-03-29", ref="2011-12-31", statement_type="BPA", account_code="1",
                 quality_status="documented_window_not_reported", applied_rule_ids=[rule], control_restrictions=["documented_window_not_reported"])
    current = row("2011-12-31", None, 990_000, "2012-03-29", statement_type="BPA", account_code="1")
    return [own_row, marked, current]


def _cell(rows, latest_known, **kw):
    d = docs(rows)
    obs = next(x for x in d if x["reference_date"] == "2011-12-31") | ({"vintage_mode": "latest_known"} if latest_known else {})
    return KnowledgeQuarters(rows, d, obs, **kw).quarter(ASSETS, "2010-12-31")


def test_without_the_key_the_marked_zero_stays_na():
    for latest in (False, True):
        cell = _cell(_rows(), latest)
        assert cell.value is None and cell.reasons == {"documented_window_not_reported"}


def test_with_the_key_the_own_period_value_stands_in_both_views():
    for latest in (False, True):
        cell = _cell(_rows(), latest, contradicted_zero_rules=(PREFIX,))
        assert cell.value == 882_600 and not cell.reasons
        assert [r["applied_rule_ids"] for r in cell.calculation["contradicted_zero_replaced_by_own_period"]] == [[PREFIX + "14734_abc"]]


def test_the_own_period_confirming_zero_gives_zero():
    """Revisão do PR 104, N1: a conta que o próprio período confirma em zero fica zero, não NA."""
    cell = _cell(_rows(own=0), True, contradicted_zero_rules=(PREFIX,))
    assert cell.value == 0 and not cell.reasons


def test_other_rules_and_a_marked_zero_alone_are_left_alone():
    """As janelas zeradas da v17 (outro prefixo) continuam NA; sem a linha do próprio período, continua documented_window_not_reported."""
    cell = _cell(_rows(rule="MECHANICAL_ZERO_WINDOW_14734_abc"), True, contradicted_zero_rules=(PREFIX,))
    assert cell.value is None and cell.reasons == {"documented_window_not_reported"}
    alone = [r for r in _rows() if r["filing_date"] != "2011-03-30"]
    cell = _cell(alone, True, contradicted_zero_rules=(PREFIX,))
    assert cell.value is None and cell.reasons == {"documented_window_not_reported"}


def test_the_latest_own_version_known_at_the_cutoff_stands():
    v2 = row("2010-12-31", None, 900_000, "2011-06-01", version=2, statement_type="BPA", account_code="1")
    cell = _cell(_rows() + [v2], True, contradicted_zero_rules=(PREFIX,))
    assert cell.value == 900_000


def test_the_preparation_writes_the_key_in_every_stage_configuration(tmp_path, monkeypatch):
    """Revisão do PR 107, A1: update._contradicted_zero grava a chave em toda configuração de estágio, acrescenta o prefixo uma vez só à chave da v16
    quando ela existe, não a cria quando não existe, e para sem configuração de estágio."""
    import shutil

    import pytest

    from marketdata.live import update

    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    root = tmp_path / "projeto"
    (root / zc.RULE).parent.mkdir(parents=True)
    shutil.copyfile(ROOT / zc.RULE, root / zc.RULE)
    run = update.Run("r", root)
    run.configs.mkdir(parents=True)
    (run.configs / "basic_config_v17.json").write_text(json.dumps({"prior_year_balance_zero_comparative_rules": ["MECHANICAL_ZERO_WINDOW_"]}), encoding="utf8")
    (run.configs / "current_config_v17_reapresentado.json").write_text(json.dumps({"x": 1}), encoding="utf8")
    (run.configs / "run_pit.json").write_text(json.dumps({"y": 1}), encoding="utf8")
    for _ in range(2):  # twice: the prefix is not added again
        receipt = update._contradicted_zero(run)
    replaced = [PREFIX, "MECHANICAL_ZERO_COMPARATIVE_", "MECHANICAL_ZERO_WINDOW_", "MECHANICAL_COMPARATIVE_COPY_"]  # E9l; review of PR 109, A1
    assert receipt["prefixo"] == PREFIX and receipt["prefixos_trocados"] == replaced and receipt["configuracoes"] == ["basic_config_v17.json", "current_config_v17_reapresentado.json"]
    basic = json.loads((run.configs / "basic_config_v17.json").read_text("utf8"))
    assert basic["contradicted_zero_comparative_rules"] == replaced
    assert basic["prior_year_balance_zero_comparative_rules"] == ["MECHANICAL_ZERO_WINDOW_", PREFIX]
    current = json.loads((run.configs / "current_config_v17_reapresentado.json").read_text("utf8"))
    assert current == {"x": 1, "contradicted_zero_comparative_rules": replaced}
    assert json.loads((run.configs / "run_pit.json").read_text("utf8")) == {"y": 1}
    for p in run.configs.glob("*_config_v17*.json"):
        p.unlink()
    with pytest.raises(ValueError, match="nenhuma configuração de estágio"):
        update._contradicted_zero(run)
    (root / zc.RULE).unlink()
    assert update._contradicted_zero(run) is None


def test_a_marked_later_row_does_not_drop_the_warm_up_own_period():
    """Prova E9j (020540): a DFP 2011 zerada e marcada não tira da história a DFP 2010, que é o próprio período; sem a chave, tira como antes."""
    from marketdata.services.quarterly_research import drop_superseded_warmup

    rows = _rows()
    own = [r for r in rows if r["filing_date"] == "2011-03-30"]
    kept = drop_superseded_warmup(rows, "2012-03-29", "2011-01-01", (PREFIX,))
    assert own[0] in kept
    assert own[0] not in drop_superseded_warmup(rows, "2012-03-29", "2011-01-01")
    other = _rows(rule="MECHANICAL_ZERO_WINDOW_14734_abc")
    assert [r for r in other if r["filing_date"] == "2011-03-30"][0] not in drop_superseded_warmup(other, "2012-03-29", "2011-01-01", (PREFIX,))
    # the rule known only through the treatment timeline counts from its date
    timeline = json.dumps([{"available_date": "2012-03-29", "quality_status": "documented_window_not_reported", "applied_rule_ids": [PREFIX + "x"],
                            "control_restrictions": ["documented_window_not_reported"], "analytic_value": None}])
    raw = [r | ({"quality_status": "available", "applied_rule_ids": [], "raw_analytic_value": 0, "raw_quality_status": "available",
                 "treatment_timeline": timeline} if r["quality_status"] != "available" else {}) for r in rows]
    assert own[0] in drop_superseded_warmup(raw, "2012-03-29", "2011-01-01", (PREFIX,))


def test_the_legacy_and_current_stages_pass_the_key_to_the_engine():
    """Prova E9j: as etapas legacy e current (AdvancedResearch.factory) não recebiam a chave."""
    from types import SimpleNamespace

    from marketdata.services.advanced_research import AdvancedResearch

    seen = {}

    class Stop(Exception):
        pass

    def engine(*args, **kwargs):
        seen.update(kwargs)
        raise Stop

    stub = SimpleNamespace(cfg={"contradicted_zero_comparative_rules": [PREFIX], "observation_start": "2011-01-01"}, controlled_rows=lambda r: r,
                           documentary_accounts=SimpleNamespace(augment_documents=lambda d, c, f: d), breaks=[], documentary_evidence=None,
                           comparability_policy=None, engine_class=engine)
    rows = _rows()
    d = docs(rows)
    try:
        AdvancedResearch.transform(stub, rows, d, d[-1])
    except Stop:
        pass
    assert seen["contradicted_zero_rules"] == (PREFIX,) or seen["contradicted_zero_rules"] == [PREFIX]


def test_the_rule_extends_only_to_the_older_zero_marks():
    """E9l: own_period_also aceita só os prefixos das marcas antigas de zero (v16 e v17), sem repetir; sem a chave, só o prefixo da regra."""
    import pytest

    rule = json.loads((ROOT / zc.RULE).read_text("utf8"))
    assert zc.replaced_prefixes(zc.validate(dict(rule))) == [PREFIX, "MECHANICAL_ZERO_COMPARATIVE_", "MECHANICAL_ZERO_WINDOW_", "MECHANICAL_COMPARATIVE_COPY_"]
    assert zc.replaced_prefixes(zc.validate({k: v for k, v in rule.items() if k != "own_period_also"})) == [PREFIX]
    for bad in (["MECHANICAL_ZERO_"], ["MECHANICAL_ZERO_WINDOW_", "MECHANICAL_ZERO_WINDOW_"], "MECHANICAL_ZERO_WINDOW_"):
        with pytest.raises(ValueError, match="own_period_also"):
            zc.validate(rule | {"own_period_also": bad})


def test_the_older_zero_marks_are_replaced_when_the_key_lists_them():
    """PR 108 (cartões de 14/12/2026 19:20 UTC): com os prefixos antigos na chave, o zero das janelas da v17 e dos comparativos da v16 também dá lugar ao
    próprio período; sem a linha própria, continua NA."""
    keys = tuple(zc.replaced_prefixes(zc.validate(json.loads((ROOT / zc.RULE).read_text("utf8")))))
    for old in ("MECHANICAL_ZERO_WINDOW_14734_abc", "MECHANICAL_ZERO_COMPARATIVE_14734_abc", "MECHANICAL_COMPARATIVE_COPY_14734_abc"):
        cell = _cell(_rows(rule=old), True, contradicted_zero_rules=keys)
        assert cell.value == 882_600 and not cell.reasons
        assert [r["applied_rule_ids"] for r in cell.calculation["contradicted_zero_replaced_by_own_period"]] == [[old]]
        alone = [r for r in _rows(rule=old) if r["filing_date"] != "2011-03-30"]
        cell = _cell(alone, True, contradicted_zero_rules=keys)
        assert cell.value is None and cell.reasons == {"documented_window_not_reported"}
