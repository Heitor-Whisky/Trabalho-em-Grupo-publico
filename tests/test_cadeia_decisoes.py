"""B3 da fase F (cartão de 19/12/2026, "Dois passos, cada um com controle"): as decisões da base entram depois da trava, num passo com controle próprio."""
import json

import pytest
import polars as pl

from marketdata.cadeia_base import decisoes

CFG = {"inputs": {"fca_archives": ["fca_2020.zip"]}, "output": "x",
       "features": [{"name": "debt_assets_pct", "source": "financial_debt_identified", "denominator": "assets", "definition": "d"}],
       "sensitivity_scenarios": [["s", {"features": [{"name": "debt_assets_pct", "source": "financial_debt_identified", "denominator": "assets"}]}]]}


class C:
    def __init__(self, raw):
        self.raw = raw


def test_as_decisoes_ligadas_e_a_configuracao_que_elas_mudam():
    assert decisoes.ligadas(C({})) == [] and decisoes.ligadas(C({"decisoes_da_base": {"fca_situation": True, "debt_without_leases": False}})) == ["fca_situation"]
    with pytest.raises(SystemExit, match="não sabe ligar"):
        decisoes.ligadas(C({"decisoes_da_base": {"outra": True}}))
    new = decisoes.apply(CFG, ["debt_without_leases", "fca_situation"])
    assert new["features"][0]["source"] == "gross_debt_without_leases" and new["sensitivity_scenarios"][0][1]["features"][0]["source"] == "gross_debt_without_leases"
    assert new["quality_flags"] == {"fca_situation": True} and decisoes.changed_keys(CFG, new) == ["features", "quality_flags", "sensitivity_scenarios"]
    with pytest.raises(SystemExit, match="fca_archives"):
        decisoes.apply({"inputs": {}}, ["fca_situation"])


D = "2020-03-31"
CONF = {"winsorization": {"by": "formation_date", "na_inadmissible": True}, "exclude_mixed_scope_features": True}


def _side(debt, assets=(100.0, 100.0), included=(True, True), reasons=(None, None), new=True, limits=(0.0, 50.0), extra=None, companies=("A", "B")):
    """Um lado da conferência com duas linhas (A e B na mesma formação). ``debt`` é a dívida bruta (None = sem dado); a dívida/ativo é 100 × dívida/ativo."""
    n = len(companies)
    pct = [None if d is None else 100.0 * d / a for d, a in zip(debt, assets)]
    adm = [p is not None for p in pct]
    lo, hi = limits
    audited = pl.DataFrame({"company_id": list(companies), "formation_date": [D] * n, "reference_date": ["2019-12-31"] * n, "debt_assets_pct": pct,
                            "debt_assets_pct_admissible": adm, "debt_assets_pct_winsor": [None if p is None else min(max(p, lo), hi) for p in pct],
                            "roa_pct": [1.0] * n, "roa_pct_winsor": [1.0] * n, "assets": list(assets),
                            ("gross_debt_without_leases" if new else "financial_debt_identified"): list(debt),
                            "exclusion_reasons": [list(r) if r else [] for r in reasons], "primary_exclusion": [r[0] if r else None for r in reasons],
                            "included_main": list(included), "formation_eligible": list(included)} | (extra or {}),
                           schema_overrides={"exclusion_reasons": pl.List(pl.String), "primary_exclusion": pl.String, "debt_assets_pct": pl.Float64,
                                             "debt_assets_pct_winsor": pl.Float64})
    main = audited.filter(pl.col("included_main")).drop("exclusion_reasons", "primary_exclusion")
    limits_frame = pl.DataFrame({"variable": ["debt_assets_pct", "roa_pct"], "formation_date": [D, D], "lower": [lo, 1.0], "upper": [hi, 1.0]})
    return {"base_principal": main, "observacoes_auditadas": audited, "limites": {"_winsor": limits_frame},
            "manifest": {"inputs": {"painel": "x"}, "code_sha256": "c"},
            "sensibilidade": pl.DataFrame({"scenario": ["main"], "observations": [main.height]})}


def test_a_conferencia_aceita_so_o_que_as_decisoes_explicam():
    a = _side([10.0, 20.0], new=False)
    b = _side([8.0, 20.0], limits=(0.0, 40.0), extra={"situacao_emissor_fca_na_data": ["x", "y"]})
    out = decisoes.compare({"a": a, "b": b}, ["debt_without_leases", "fca_situation"], CONF)
    assert out["tudo_ok"], out
    main = out["tabelas"]["base_principal"]
    assert main["colunas_novas"] == ["gross_debt_without_leases", "situacao_emissor_fca_na_data"] and main["colunas_retiradas"] == ["financial_debt_identified"]
    # a lista exclusion_reasons é comparada (revisão do PR 116, A1) e outra coluna que muda reprova
    bad = _side([8.0, 20.0], limits=(0.0, 40.0))
    bad["base_principal"] = bad["base_principal"].with_columns(pl.lit(2.0).alias("roa_pct"))
    out = decisoes.compare({"a": a, "b": bad}, ["debt_without_leases"], CONF)
    assert not out["tudo_ok"] and out["tabelas"]["base_principal"]["colunas_mudadas_fora_das_decisoes"] == {"roa_pct": 2}
    # coluna nova sem a decisão ligada reprova
    assert not decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)["tudo_ok"]


def test_linha_que_sai_so_com_a_divida_que_deixou_de_ser_admissivel():
    a = _side([10.0, 20.0], new=False)
    gone = ("missing_or_invalid_feature",)
    b = _side([8.0, None], included=(True, False), reasons=(None, gone))
    out = decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)
    assert out["tudo_ok"], out
    assert out["tabelas"]["base_principal"]["linhas"]["sairam"] == 1 and out["elegibilidade"]["por_causa"] == {"virada_propria": 1}
    # a linha sai por motivo que não é de regressora: sem prova
    b = _side([8.0, None], included=(True, False), reasons=(None, ("insufficient_return_window",)))
    out = decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)
    assert not out["tudo_ok"] and out["elegibilidade"]["sem_prova"][0][:2] == ["B", D]
    # direção trocada: a dívida segue admissível e a linha sai pela regressora (A3)
    b = _side([8.0, 15.0], included=(True, False), reasons=(None, gone))
    b["observacoes_auditadas"] = b["observacoes_auditadas"].with_columns(pl.Series("debt_assets_pct_winsor", [8.0, 14.0]))
    assert not decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)["tudo_ok"]
    # a situação do FCA só marca: nenhuma linha sai
    assert not decisoes.compare({"a": a, "b": _side([8.0, None], included=(True, False), reasons=(None, gone))}, ["fca_situation"], CONF)["tudo_ok"]


def test_winsorizacao_e_divida_recalculadas_e_limites_so_onde_a_populacao_mudou():
    a = _side([10.0, 20.0], new=False)
    b = _side([8.0, 20.0], limits=(0.0, 40.0))
    b["base_principal"] = b["base_principal"].with_columns(pl.Series("debt_assets_pct_winsor", [8.0, 35.0]))  # fora do limite gravado
    out = decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)
    assert not out["tudo_ok"] and out["winsorizacao"]["fora_dos_limites"] == {"debt_assets_pct_winsor": 1}
    b = _side([8.0, 20.0], limits=(0.0, 40.0))
    b["limites"]["_winsor"] = b["limites"]["_winsor"].with_columns(pl.Series("upper", [40.0, 2.0]))  # roa mudou sem população mudada
    b["base_principal"] = b["base_principal"].with_columns(pl.lit(1.0).alias("roa_pct_winsor"))
    assert not decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)["winsorizacao"]["limites_mudados_sem_populacao"] == {}
    b = _side([8.0, 20.0], limits=(0.0, 40.0))
    b["base_principal"] = b["base_principal"].with_columns(pl.Series("debt_assets_pct", [8.0, 21.0]))  # fora da fórmula
    assert not decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)["divida"]["ok"]
    panel = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2019-12-31"] * 2, "gross_debt_without_leases": [8.0, 19.0], "assets": [100.0, 100.0]})
    out = decisoes.debt_value_check(_side([8.0, 20.0])["base_principal"], panel)
    assert not out["ok"] and out["fora_do_painel"] == 1


def test_a_divida_da_celula_com_correcao_documentada_se_confere_contra_a_correcao():
    panel = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2019-12-31"] * 2, "gross_debt_without_leases": [8.0, 0.0], "assets": [100.0, 100.0]})
    fix = lambda **k: pl.DataFrame([{"company_id": "B", "reference_date": "2019-12-31", "variable": "gross_debt_without_leases", "action": "documented_value", "new_value": "20.0"} | k])
    frame = _side([8.0, 20.0])["base_principal"]
    assert decisoes.debt_value_check(frame, panel)["fora_do_painel"] == 1
    assert decisoes.debt_value_check(frame, decisoes.corrected_panel(panel, fix()))["ok"]
    # a correção não cobre outro valor, outra data nem coluna que o painel conferido não tem
    for other in (fix(new_value="21.0"), fix(reference_date="2020-12-31"), fix(variable="net_debt"), fix(action="na", new_value=None)):
        assert decisoes.debt_value_check(frame, decisoes.corrected_panel(panel, other))["fora_do_painel"] == 1
    with pytest.raises(SystemExit, match="repetida"):
        decisoes.corrected_panel(panel, pl.concat([fix(), fix()]))


def test_gretl_sensibilidade_filtros_e_manifest():
    a = _side([10.0, 20.0], new=False)
    b = _side([8.0, 20.0], limits=(0.0, 40.0))
    b["manifest"] = {"inputs": {"painel": "outro"}, "code_sha256": "c"}
    assert not decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)["manifest"]["ok"]
    b = _side([8.0, 20.0], limits=(0.0, 40.0))
    b["sensibilidade"] = pl.DataFrame({"scenario": ["main"], "observations": [3]})
    assert not decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)["sensibilidade"]["ok"]
    loss = lambda n: pl.DataFrame({"step": ["sem_preco", "missing_or_invalid_feature"], "removed": [n, 0], "remaining": [10 - n, 10 - n]})
    a["filtros_perdas"], b = loss(1), _side([8.0, 20.0], limits=(0.0, 40.0))
    b["filtros_perdas"] = loss(2)
    assert not decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)["sensibilidade"]["filtros_antes_das_regressoras_iguais"]
    b = _side([8.0, 20.0], limits=(0.0, 40.0))
    b["filtros_perdas"] = loss(1)
    gretl = lambda side, roa: side["base_principal"].select(pl.col("company_id").alias("empresa"), pl.col("debt_assets_pct").alias("div_at"),
                                                            pl.lit(roa).alias("roa"))
    a["base_gretl"], b["base_gretl"] = gretl(a, 1.0), gretl(b, 1.0)
    cfg = CONF | {"gretl_export": {"columns": {"company_id": "empresa", "debt_assets_pct": "div_at", "roa_pct": "roa"}}}
    assert decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], cfg)["tudo_ok"]
    b["base_gretl"] = gretl(b, 2.0)
    assert decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], cfg)["gretl"]["colunas_fora"] == ["roa"]


def test_ligadas_so_com_booleano_e_configuracao_so_com_a_divida():
    with pytest.raises(SystemExit, match="só true ou false"):
        decisoes.ligadas(C({"decisoes_da_base": {"fca_situation": "true"}}))
    with pytest.raises(SystemExit, match="debt_without_leases"):
        decisoes.apply(decisoes.apply(CFG, ["debt_without_leases"]), ["debt_without_leases"])  # M1: a decisão não entra duas vezes
    other = json.loads(json.dumps(CFG))
    other["features"].append({"name": "roa_pct", "source": "x"})
    changed = json.loads(json.dumps(other))
    changed["features"][1]["source"] = "y"
    assert decisoes.other_features_changed(other, changed) and not decisoes.other_features_changed(other, decisoes.apply(other, ["debt_without_leases"]))


def test_o_portao_da_copia_recusa_sem_conferencia_e_com_arquivo_mudado_depois(tmp_path, monkeypatch):
    """Revisão do PR 116, M4: a cópia só leva a base com as decisões que a conferência aprovou, byte a byte."""
    from marketdata.cadeia_base import comum

    class Fake:
        O = tmp_path / "recibos"
        BASE_STAGING = tmp_path / "staging"

    def approved(c, name, identity_files=()):
        path = c.O / name
        result = json.loads(path.read_text("utf8")) if path.exists() else {}
        if not result.get("tudo_ok"):
            raise SystemExit(f"{name} não aprovou: rode a etapa que o grava")
        return result

    monkeypatch.setattr(decisoes, "approved", approved)
    c = Fake()
    result = decisoes.folder(c) / "resultado"
    result.mkdir(parents=True)
    (result / "base_principal.parquet").write_bytes(b"a")
    (decisoes.folder(c) / "base.json").write_text("{}", "utf8")
    with pytest.raises(SystemExit, match="não aprovou"):
        decisoes.approved_decisions(c)
    c.O.mkdir()
    (c.O / "decisoes").mkdir()
    receipt = {"tudo_ok": True, "sha256": {"base_principal.parquet": comum.sha(result / "base_principal.parquet"), "base.json": comum.sha(decisoes.folder(c) / "base.json")}}
    (c.O / "decisoes/conferencia.json").write_text(json.dumps(receipt), "utf8")
    assert decisoes.approved_decisions(c)["tudo_ok"]
    (result / "base_principal.parquet").write_bytes(b"b")
    with pytest.raises(SystemExit, match="não é a que a conferência aprovou"):
        decisoes.approved_decisions(c)


def test_gretl_com_linha_que_sai_compara_as_linhas_comuns_pela_chave():
    """Segunda conferência do PR 116, B1 (sonda G1): com altura diferente, os valores das linhas comuns ainda são comparados."""
    a = _side([10.0, 20.0], new=False)
    gone = ("missing_or_invalid_feature",)
    b = _side([8.0, None], included=(True, False), reasons=(None, gone))
    cfg = CONF | {"gretl_export": {"columns": {"company_id": "empresa", "formation_date": "data", "debt_assets_pct": "div_at", "roa_pct": "roa"}}}
    gretl = lambda side, roa: side["base_principal"].select(pl.col("company_id").alias("empresa"), pl.col("formation_date").alias("data"),
                                                            pl.col("debt_assets_pct").alias("div_at"), pl.lit(roa).alias("roa"))
    a["base_gretl"], b["base_gretl"] = gretl(a, 1.0), gretl(b, 1.0)
    out = decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], cfg)
    assert out["tudo_ok"] and out["gretl"]["linhas_comparadas"] == 1, out["gretl"]
    b["base_gretl"] = gretl(b, 2.0)
    out = decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], cfg)
    assert not out["tudo_ok"] and out["gretl"]["colunas_fora"] == ["roa"]
    # sem a chave na exportação e com outra altura, não casa: reprova
    cfg = CONF | {"gretl_export": {"columns": {"debt_assets_pct": "div_at"}}}
    a["base_gretl"], b["base_gretl"] = (s["base_principal"].select(pl.col("debt_assets_pct").alias("div_at")) for s in (a, b))
    assert not decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], cfg)["gretl"]["ok"]


def test_coluna_winsor_sem_limites_gravados_nao_passa_calada():
    """Segunda conferência do PR 116, B2 (sonda G2)."""
    a = _side([10.0, 20.0], new=False, extra={"x": [1.0, 2.0], "x_winsor_antigo": [1.0, 2.0]})
    b = _side([8.0, 20.0], limits=(0.0, 40.0), extra={"x": [1.0, 2.0], "x_winsor_antigo": [50.0, 60.0]})
    out = decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], CONF)
    assert not out["tudo_ok"] and "x_winsor_antigo" in out["tabelas"]["base_principal"]["colunas_mudadas_fora_das_decisoes"]


def test_linha_que_deixa_de_ser_completa_sem_sair_da_amostra():
    """Ensaio da base de 29/12/2026 (Sansuy): sem a dívida nova, a linha fica na principal e sai só da amostra comum; a contagem da companhia e os cenários que
    contam linhas completas mudam, e só são aceitos quando batem com a recontagem."""
    cfg = CONF | {"feature_sets": {"ampliado": ["roa_pct", "debt_assets_pct"]}, "minimum_observation_scenarios": {"thresholds": [1], "common_set": "ampliado"},
                  "sensitivity_scenarios": [["ampliado_obrigatorio", {"features": [{"name": "roa_pct"}, {"name": "debt_assets_pct"}, {"name": "ln_me", "required": False}]}], ["outro", {"minimum_presence": 1}]]}

    def side(debt, new, full, count, required, outro=2):
        out = _side(debt, new=new, extra={"complete_ampliado": full, "company_rows_common": count})
        out["sensibilidade"] = pl.DataFrame({"scenario": ["main", "ampliado_obrigatorio", "minimo_1_obs_comum", "outro"],
                                             "observations": [2, required, sum(f and n >= 1 for f, n in zip(full, count)), outro]})
        return out

    a = side([10.0, 20.0], False, [True, True], [1, 1], 2)
    run = lambda b: decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], cfg)
    out = run(side([10.0, None], True, [True, False], [1, 0], 1))
    assert out["tudo_ok"], out
    assert out["completas"]["companhias"] == ["B"] and out["completas"]["conjuntos"]["ampliado"]["deixam"] == 1
    assert out["sensibilidade"]["pela_recontagem"] == {"ampliado_obrigatorio": [2, 1], "minimo_1_obs_comum": [2, 1]}
    # contagem gravada errada, cenário que não bate com a recontagem e cenário que não conta linhas completas
    assert run(side([10.0, None], True, [True, False], [1, 1], 1))["completas"]["contagem_errada"] == 1
    assert run(side([10.0, None], True, [True, False], [1, 0], 0))["sensibilidade"]["fora"] == {"ampliado_obrigatorio": [2, 0]}
    assert run(side([10.0, None], True, [True, False], [1, 0], 1, outro=1))["sensibilidade"]["fora"] == {"outro": [2, 1]}
    minimum = side([10.0, None], True, [True, False], [1, 0], 1)
    minimum["sensibilidade"] = minimum["sensibilidade"].with_columns(pl.Series("observations", [2, 1, 0, 2]))
    assert run(minimum)["sensibilidade"]["fora"] == {"minimo_1_obs_comum": [2, 0]}
    # a linha deixa de ser completa com a dívida ainda admissível: sem prova, nada disso é aceito
    out = run(side([10.0, 20.0], True, [True, False], [1, 0], 1))
    assert not out["tudo_ok"] and out["completas"]["companhias"] == [] and set(out["sensibilidade"]["fora"]) == {"ampliado_obrigatorio", "minimo_1_obs_comum"}


def test_marca_de_linha_completa_e_minimo_que_nao_acompanham():
    """Revisão do PR 275, A2, A3 e M2: complete_<conjunto> é refeita pela regra do motor, e os mínimos valem só pela recontagem, também quando alguma linha sai com prova."""
    cfg = CONF | {"feature_sets": {"basico": ["roa_pct"], "ampliado": ["roa_pct", "debt_assets_pct"]},
                  "minimum_observation_scenarios": {"thresholds": [2, 1], "common_set": "ampliado"}}
    names = ["main", "minimo_1_obs", "minimo_2_obs", "minimo_1_obs_comum", "minimo_2_obs_comum"]

    def side(debt, new, full, observed, basic=(True,) * 3, included=(True,) * 3, reasons=(None,) * 3):
        out = _side(debt, assets=(100.0,) * 3, included=included, reasons=reasons, new=new, companies=("A", "B", "C"),
                    extra={"complete_basico": list(basic), "complete_ampliado": list(full), "company_rows_common": [int(x) for x in full], "company_rows_main": [1] * 3})
        out["sensibilidade"] = pl.DataFrame({"scenario": names, "observations": observed})
        return out

    a = side([10.0, 20.0, 30.0], False, [True] * 3, [3, 3, 0, 3, 0])
    run = lambda b: decisoes.compare({"a": a, "b": b}, ["debt_without_leases"], cfg)
    assert run(side([10.0, None, 30.0], True, [True, False, True], [3, 3, 0, 2, 0]))["tudo_ok"]
    # o conjunto sem a dívida deixa de ser completo na linha que perdeu a dívida
    out = run(side([10.0, None, 30.0], True, [True, False, True], [3, 3, 0, 2, 0], basic=(True, False, True)))
    assert not out["tudo_ok"] and out["completas"]["marca_errada"] == {"basico": 1}
    # a dívida some e a linha segue marcada como completa
    out = run(side([10.0, None, 30.0], True, [True] * 3, [3, 3, 0, 3, 0]))
    assert not out["tudo_ok"] and out["completas"]["marca_errada"] == {"ampliado": 1}
    # uma linha sai com prova: os mínimos têm de acompanhar
    leaves = dict(included=(True, True, False), reasons=(None, None, ("missing_or_invalid_feature",)))
    assert run(side([10.0, 20.0, None], True, [True, True, False], [2, 2, 0, 2, 0], **leaves))["tudo_ok"]
    for observed, wrong in (([2, 2, 0, 3, 0], {"minimo_1_obs_comum": [3, 3]}), ([2, 3, 0, 2, 0], {"minimo_1_obs": [3, 3]})):
        out = run(side([10.0, 20.0, None], True, [True, True, False], observed, **leaves))
        assert not out["tudo_ok"] and out["sensibilidade"]["fora"] == wrong
