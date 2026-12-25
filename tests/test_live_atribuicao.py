"""Duas rodadas comparadas célula a célula (marketdata/live/atribuicao.py): a causa pela marca, pelo documento e pela célula lida, com partições sintéticas."""
import json
from pathlib import Path
from types import SimpleNamespace

import polars as pl
import pytest

from marketdata.live import atribuicao as at, conferencia, rules, update
from marketdata.services import accepted_quarters as aq

ROOT = Path(__file__).resolve().parents[1]
NOVAS = [f"versionado/live/regras_release/{n}.json" for n in (
    "veiculo_20261213b", "conflito_rotas_desempate_20261213", "zero_comparativo_20261214", "comparativo_copiado_20261214", "capex_obra_concessao_20261209b",
    "juiz_ebitda_divulgado_20261208")]
V1, V2, NOVO = "A|ITR|2020-03-31|1|10", "A|ITR|2020-03-31|2|20", "A|ITR|2020-09-30|1|30"
TEXTO = {"formula": pl.String, "calculation_route": pl.String, "status": pl.String, "value_decimal": pl.String, "calculation_json": pl.String, "hypotheses_json": pl.String,
         "observation_document": pl.String, "component_documents": pl.List(pl.String), "reasons": pl.List(pl.String), "calculation_warnings": pl.List(pl.String)}


def _celula(variavel, valor, data="2020-06-30", cia="A", **campos):
    return {"company_id": cia, "reference_date": data, "variable": variavel, "value_decimal": valor, "status": "available" if valor else "unavailable",
            "observation_document": V2, "component_documents": [V2], "reasons": [], "calculation_warnings": [], **campos}


def _rodada(raiz, rotulo, celulas, documentos, integracao=(), so_pit=True):
    pasta = raiz / f"vivo_{rotulo}"
    (pasta / "configs").mkdir(parents=True)
    pl.DataFrame({"document_key": documentos, "filing_date": ["2020-11-15"] * len(documentos)}).write_parquet(pasta / "documentos.parquet")
    for lado in update.VARIANTS:
        (pasta / "configs" / f"run_{lado}.json").write_text(json.dumps({"documents": str(pasta / "documentos.parquet"), "snapshot_cutoff": "2026-11-24"}), encoding="utf8")
        linhas = celulas if lado == "pit" else [_celula("cash", "1")]
        for destino, dadas in (("partitions", linhas), ("integration_partitions", integracao if lado == "pit" else [])):
            for cia in sorted({c["company_id"] for c in dadas}):
                alvo = pasta / lado / "reintegrado" / destino
                alvo.mkdir(parents=True, exist_ok=True)
                pl.DataFrame([{**{c: None for c in TEXTO}, **c} for c in dadas if c["company_id"] == cia], schema_overrides=TEXTO).write_parquet(alvo / f"{cia}.parquet")


@pytest.fixture
def rodadas(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    monkeypatch.setenv(conferencia.TRAVA_ENV, str(tmp_path / "pesado.lock"))

    def montar(antes, depois, docs_antes=(V2,), docs_depois=(V2,), **extra):
        _rodada(tmp_path, "r5", antes, list(docs_antes))
        _rodada(tmp_path, "r6", depois, list(docs_depois), **extra)
        recibo = at.executar("r6", "r5", NOVAS, root=ROOT)
        celulas = pl.read_parquet(tmp_path / "vivo_r6/atribuicao_r5/celulas_pit.parquet")
        return recibo, {(r["variable"], r["reference_date"]): r for r in celulas.iter_rows(named=True)}
    return montar


def test_as_regras_vem_dos_arquivos_da_publicacao_e_a_familia_fica_com_a_mais_recente():
    regras = at.carregar_regras(ROOT, NOVAS)
    assert "data_tardia_herdada_20261224" not in {r["id"] for r in regras + at.carregar_regras(ROOT, ["versionado/live/regras_release/data_tardia_herdada_20261224.json"])}  # só move data
    ids = [r["id"] for r in regras]
    assert [r["id"] for r in regras if r["nova"]] == [Path(n).stem for n in NOVAS] and not any(i.startswith("veiculo_20261208") for i in ids)
    assert ids.index("primeiro_trimestre") < ids.index("acumulado_contraditado_20261209") < ids.index("rota_dre_20261208") < ids.index("conflito_rotas_20261208")
    marcas = {r["id"]: r["marcas"] for r in regras}
    assert "conflito_rotas_desempate_20261213" not in marcas["conflito_rotas_desempate_20261213"]  # a versão vai em todo conflito, também no que não mudou
    assert not any("first_quarter" in m for m in marcas["acumulado_contraditado_20261209"])
    with pytest.raises(rules.RuleError, match="sem marcas"):
        at.carregar_regras(ROOT, ["versionado/live/regras_release/caixa_aplicacoes_20261130.json"])


@pytest.mark.parametrize("campos, causa", [
    ({"calculation_route": aq.CONFLICT_ROUTE}, "conflito_rotas_20261208"),
    ({"calculation_warnings": [aq.CONFLICT_ROUTE]}, "conflito_rotas_20261208"),
    ({"calculation_json": '{"dre_single_route": {"version": "rota_dre_20261208"}}'}, "rota_dre_20261208"),
    ({"reasons": [aq.SUPERSEDED]}, "versao_substituida_20261209"),
    ({"reasons": [aq.CONTRADICTED]}, "acumulado_contraditado_20261209"),
    ({"calculation_route": aq.FIRST_IMPLIED, "calculation_json": '{"accumulated_contradiction_guard": "acumulado_contraditado_20261209"}'}, "primeiro_trimestre"),
    ({"calculation_json": '{"applied_rule_ids": ["DVA_CONTRADICTS_162721_08"]}'}, "dva_contradiz_20261211"),
    ({"calculation_json": '{"vehicle": {"rule": "veiculo_20261213b"}}'}, "veiculo_20261213b"),
    ({"calculation_warnings": [aq.NEXT_DOCUMENT_SUM]}, "conflito_rotas_desempate_20261213"),
    ({"calculation_json": '{"contradicted_zero_replaced_by_own_period": [{"applied_rule_ids": ["MECHANICAL_ZERO_WINDOW_1"]}]}'}, "zero_comparativo_20261214"),
    ({"calculation_json": '{"contradicted_zero_replaced_by_own_period": [{"applied_rule_ids": ["MECHANICAL_COMPARATIVE_COPY_1"]}]}'}, "comparativo_copiado_20261214"),
    ({"hypotheses_json": '[{"hypothesis": "dda_source_DFC_selected_by_disclosed_EBITDA"}]'}, "juiz_ebitda_divulgado_20261208"),
    ({"formula": "externally_disclosed_exact_period"}, "juiz_ebitda_divulgado_20261208"),
    ({"hypotheses_json": '[{"hypothesis": "capex_includes_concession_works_in_contract_asset"}]'}, "capex_obra_concessao_20261209b"),
])
def test_cada_marca_leva_a_sua_regra(rodadas, campos, causa):
    recibo, celulas = rodadas([_celula("revenue_ttm", "10"), _celula("cash", "1")], [_celula("revenue_ttm", "11", **campos), _celula("cash", "1")])
    assert len(celulas) == 1 and recibo["ok"]
    (celula,) = celulas.values()
    assert (celula["causa"], celula["derivada"], celula["tipo"]) == (causa, False, "valor_mudou")


def test_a_celula_sem_causa_reprova_e_a_marca_que_ja_estava_e_so_pista(rodadas, tmp_path, capsys):
    marca = {"calculation_route": aq.CONFLICT_ROUTE}
    recibo, celulas = rodadas([_celula("ebit_ttm", "10", **marca), _celula("cash", "1")], [_celula("ebit_ttm", "12", **marca), _celula("cash", "2")])
    assert not recibo["ok"] and recibo["sem_causa"] == 2 and recibo["pit"]["mudadas"] == 2 and recibo["restated"]["mudadas"] == 0
    assert celulas["ebit_ttm", "2020-06-30"]["marcas_nas_duas"] == [aq.CONFLICT_ROUTE]
    sem = pl.read_csv(tmp_path / "vivo_r6/atribuicao_r5/sem_causa_por_rota.csv")
    assert set(sem["company_id"]) == {"A"} and sem["celulas"].sum() == 2 and aq.CONFLICT_ROUTE in sem["rota_depois"].to_list()
    args = SimpleNamespace(acao="atribuir", rotulo="r6", a_partir="r5", regra=None, saida=tmp_path / "saida")
    with pytest.raises(SystemExit) as saida:
        update.run(args)
    assert saida.value.code == 1 and (tmp_path / "saida/sem_causa.csv").exists() and '"sem_causa": 2' in capsys.readouterr().out


def test_o_crescimento_de_painel_herda_a_causa_da_data_anterior(rodadas):
    yoy = {"formula": "ebit_ttm(t)/ebit_ttm(t-4q)-1", "calculation_route": "cross_row_panel_ratio"}
    fixas = [_celula("ebit_ttm", "30", data="2021-06-30")]
    antes = [_celula("ebit_ttm", "10"), _celula("ebit_ttm_yoy_panel", "2", data="2021-06-30", **yoy), _celula("ebit_ttm_yoy_panel", "5", data="2022-06-30", **yoy), *fixas]
    depois = [_celula("ebit_ttm", "15", calculation_route=aq.CONFLICT_ROUTE), _celula("ebit_ttm_yoy_panel", "1", data="2021-06-30", **yoy),
              _celula("ebit_ttm_yoy_panel", "6", data="2022-06-30", **yoy), *fixas]
    recibo, celulas = rodadas(antes, depois)
    herdada = celulas["ebit_ttm_yoy_panel", "2021-06-30"]
    assert (herdada["causa"], herdada["derivada"], herdada["fonte"]) == ("conflito_rotas_20261208", True, "ebit_ttm@2020-06-30")
    assert celulas["ebit_ttm_yoy_panel", "2022-06-30"]["causa"] is None and recibo["sem_causa"] == 1  # nada do que ela lê mudou: a R5 lhe daria a causa da data


def test_a_cadeia_de_receitas_e_a_soma_dos_aceitos_seguem_a_fonte(rodadas):
    marca = {"calculation_route": aq.FIRST_IMPLIED}
    soma = {"formula": at.ACEITOS, "calculation_route": at.ACEITOS}
    receita = lambda f: {"formula": f, "calculation_route": "integrated_explicit_dependency_recipe"}
    monta = lambda q, t, m, n, r: [_celula("ebit_quarter", q, data="2020-03-31", **(marca if q == "2" else {})), _celula("ebit_ttm", t, **soma),
                                   _celula("ebit_margin_ttm", m, **receita("ebit_ttm/revenue_ttm")), _celula("tax_rate_proxy", n, formula="codigo_sem_nomes"),
                                   _celula("roa_ttm", r, **receita("net_income_total_ttm/assets_average"))]
    _, celulas = rodadas(monta("1", "4", "0.4", "0.1", "0.2"), monta("2", "5", "0.5", "0.2", "0.3"))
    causas = {v: (c["causa"], c["derivada"], c["fonte"]) for (v, _), c in celulas.items()}
    assert causas["ebit_quarter"] == ("primeiro_trimestre", False, None) and causas["ebit_ttm"] == ("primeiro_trimestre", True, "ebit_quarter@2020-03-31")
    assert causas["ebit_margin_ttm"] == ("primeiro_trimestre", True, "ebit_ttm@2020-06-30")
    assert causas["tax_rate_proxy"] == ("primeiro_trimestre", True, "ebit_ttm@2020-06-30")  # a fórmula em código usa a tabela derivadas das regras
    assert causas["roa_ttm"][0] is None  # a receita diz o que lê: o EBIT que a tabela larga daria não vale


def test_a_depreciacao_escolhida_herda_a_causa_das_candidatas_que_compara(rodadas):
    codigo = lambda f: {"formula": f, "calculation_route": f}
    dva = [_celula("dda_dva_quarter", "2", data="2020-03-31"), _celula("dda_dva_quarter", "2"), _celula("dda_dva_ttm", "8")]
    monta = lambda dfc, q, t, f, g, **m: [*dva, _celula("dda_dfc_candidate_quarter", dfc, data="2020-03-31", **m), _celula("dda_income_quarter", q, data="2020-03-31", **codigo(f)),
                                          _celula("dda_estimated_ttm", t, **codigo(g)), _celula("dda_estimated_quarter", q, data="2021-06-30", **codigo(g))]
    # a DFC somava a mesma linha duas vezes: 4 contra 2 da DVA; corrigida, a divergência acaba e a conta passa a ter valor
    _, celulas = rodadas(monta("4", None, None, "known_DVA_DFC_scope_divergence", "estimated_DDA_known_DVA_DFC_disagreement"),
                         monta("2", "2", "8", "DVA_result_DDA_primary_with_statement_scope_checks", "estimated_DDA_selected_single_source", calculation_route=aq.CONFLICT_ROUTE))
    causas = {(v, d): (c["causa"], c["derivada"], c["fonte"]) for (v, d), c in celulas.items()}
    assert causas["dda_income_quarter", "2020-03-31"] == ("conflito_rotas_20261208", True, "dda_dfc_candidate_quarter@2020-03-31")
    assert causas["dda_estimated_ttm", "2020-06-30"][:2] == ("conflito_rotas_20261208", True)  # o trimestre anterior da janela segurava os doze meses
    assert causas["dda_estimated_quarter", "2021-06-30"][0] is None  # nada do que ela compara mudou


def test_a_copia_herda_a_causa_da_celula_que_repete(rodadas):
    razao = {"formula": "ratio(net_debt_identified,ebitda_ttm)", "calculation_route": "integrated_explicit_dependency_recipe"}
    copia = {"formula": "explicit_alias_net_debt_ebitda_identified", "calculation_route": "integrated_explicit_dependency_recipe"}
    monta = lambda v, **m: [_celula("ebitda_ttm", v, **m), _celula("net_debt_ebitda_identified", v, **razao), _celula("net_debt_ebitda", v, **copia)]
    recibo, celulas = rodadas(monta("1"), monta("2", calculation_route=aq.CONFLICT_ROUTE))
    causas = {v: (c["causa"], c["derivada"], c["fonte"]) for (v, _), c in celulas.items()}
    assert recibo["ok"] and causas["net_debt_ebitda"] == ("conflito_rotas_20261208", True, "net_debt_ebitda_identified@2020-06-30")


def test_a_variavel_nova_tem_por_causa_a_regra_que_a_declara(rodadas):
    nova = _celula("supplier_finance_short", None, formula="supplier_finance_not_shown_in_balance", calculation_route="supplier_finance_not_shown_in_balance")
    recibo, celulas = rodadas([_celula("cash", "1")], [_celula("cash", "1"), nova, _celula("sem_regra", None)])
    assert recibo["pit"]["variaveis_novas"] == ["sem_regra", "supplier_finance_short"]
    assert celulas["supplier_finance_short", "2020-06-30"]["causa"] == "risco_sacado_20261223"
    assert celulas["sem_regra", "2020-06-30"]["causa"] is None and recibo["sem_causa"] == 1  # nenhuma regra a declara


def test_a_variavel_que_ja_existia_noutra_companhia_nao_e_nova(rodadas):
    recibo, celulas = rodadas([_celula("cash", "1"), _celula("supplier_finance_short", "3", cia="B")],
                              [_celula("cash", "1"), _celula("supplier_finance_short", "2"), _celula("supplier_finance_short", "3", cia="B")])
    assert recibo["pit"]["variaveis_novas"] == [] and celulas["supplier_finance_short", "2020-06-30"]["causa"] is None


def test_o_documento_novo_a_versao_1_e_o_que_saiu(rodadas):
    antes = [_celula("cash", "1"), _celula("revenue_ttm", "5"), _celula("assets", "7", component_documents=["A|DFP|2019-12-31|1|5"])]
    depois = [_celula("cash", "2", component_documents=[V1]), _celula("revenue_ttm", "6", component_documents=["30"], calculation_warnings=[aq.CONFLICT_ROUTE]),
              _celula("assets", None), _celula("cash", "9", data="2020-09-30", observation_document=NOVO, hypotheses_json="capex_includes_concession_works_in_contract_asset")]
    recibo, celulas = rodadas(antes, depois, docs_antes=(V2, "A|DFP|2019-12-31|1|5"), docs_depois=(V1, V2, NOVO))
    assert recibo["ok"] and {(v, d): c["causa"] for (v, d), c in celulas.items()} == {
        ("cash", "2020-06-30"): at.VERSAO1, ("revenue_ttm", "2020-06-30"): at.DOCUMENTO, ("assets", "2020-06-30"): at.RETIRADO, ("cash", "2020-09-30"): at.DOCUMENTO}
    assert celulas["revenue_ttm", "2020-06-30"]["causas"] == [at.DOCUMENTO, "conflito_rotas_20261208"]  # a marca antiga é efeito do documento novo
    assert celulas["cash", "2020-09-30"]["tipo"] == "so_nova" and celulas["assets", "2020-06-30"]["tipo"] == "valor_para_NA"


def test_a_versao_1_que_o_calculo_pesa_explica_a_celula_sem_outra_causa(rodadas):
    pesa = lambda chave: json.dumps({"accounting_basis": {"revisions": [{"old_document": chave}]}})
    antes = [_celula(v, "1") for v in ("ebit_quarter", "cfo_quarter", "assets", "cash")] + [_celula("ebit_margin", "3", formula="ratio(ebit_quarter,revenue_quarter)")]
    sem_prova = {"reasons": ["accounting_basis_unproven_after_restatement"]}
    depois = [_celula("ebit_quarter", None, calculation_json=pesa(V1), **sem_prova), _celula("cfo_quarter", None, calculation_json=pesa(V1 + "7"), **sem_prova),
              _celula("cash", "2", calculation_json=pesa(V1)),  # a base continua provada: a versão citada não explica
              _celula("assets", None, calculation_json=pesa(V1), reasons=[aq.SUPERSEDED]), _celula("ebit_margin", None, formula="ratio(ebit_quarter,revenue_quarter)")]
    _, celulas = rodadas(antes, depois, docs_depois=(V1, V2))
    assert {v: c["causa"] for (v, _), c in celulas.items()} == {"ebit_quarter": at.VERSAO1, "ebit_margin": at.VERSAO1, "cfo_quarter": None, "cash": None, "assets": "versao_substituida_20261209"}


def test_o_motivo_que_so_ficou_na_integracao_conta(rodadas):
    integracao = [_celula("net_income_owners_ttm", None, reasons=["dre_routes_without_common_route"])]
    _, celulas = rodadas([_celula("net_income_owners_ttm", "-613")], [_celula("net_income_owners_ttm", "-611")], integracao=integracao)
    assert celulas["net_income_owners_ttm", "2020-06-30"]["causa"] == "rota_dre_20261208"


def test_os_tipos_de_mudanca():
    casos = {("1", "2"): "valor_mudou", ("1", None): "valor_para_NA", (None, "1"): "NA_para_valor", ("1", "1"): "so_status", (None, None): "so_status"}
    assert all(at.tipo(a, d, True, True) == t for (a, d), t in casos.items())
    assert at.tipo(None, "1", False, True) == "so_nova" and at.tipo("1", None, True, False) == "so_anterior"


def test_o_comando_pede_a_rodada_anterior():
    with pytest.raises(SystemExit, match="--a-partir"):
        update.attribute(SimpleNamespace(a_partir=None))


def test_as_tabelas_do_r5b_acham_a_causa_dos_crescimentos_de_painel():
    """As 1.117 cross_row_panel_ratio que a R5b deixou sem marca: com a causa das outras células mudadas, só 12 seguem abertas (leem receita sem causa)."""
    tabela = pl.read_parquet(ROOT / "versionado/audits/conferencia_20261209/pc/parte_r5b/celulas_reatribuidas.parquet")
    marca = {"primeiro_trimestre": "first_quarter", "acumulado_contraditado": aq.CONTRADICTED, "versao_substituida": aq.SUPERSEDED, "rota_unica_dre": "rota_dre_20261208",
             "conflito_rotas": aq.CONFLICT_ROUTE, "veiculo": "veiculo_20261213b", "dva_162721": "DVA_CONTRADICTS_"}
    regras, contas = at.carregar_regras(ROOT), {}
    todas = {m for r in regras for m in r["marcas"]}
    no_texto = lambda r, lado: {m for m in todas if m in f"{r['formula_' + lado]} {r['calculation_route_' + lado]}"}
    for (lado, _), grupo in tabela.group_by("lado", "company_id"):
        celulas = [{"reference_date": r["reference_date"], "variable": r["variable"], "tipo": r["tipo"], "formula_antes": r["formula_r4"], "formula_depois": r["formula_r5"],
                    "rota_antes": r["calculation_route_r4"], "rota_depois": r["calculation_route_r5"], "_antes": no_texto(r, "r4"),
                    "_depois": no_texto(r, "r5") | ({marca[r["regra_final"]]} if r["regra_final"] in marca else set()), "_documentos": [set(), set()],
                    "r5b": r["regra_final"]} for r in grupo.iter_rows(named=True)]
        for c in at.atribuir(celulas, regras):
            if c["r5b"] == "sem_marca" and c["rota_depois"] == "cross_row_panel_ratio":
                contas[lado, c["causa"] is not None] = contas.get((lado, c["causa"] is not None), 0) + 1
                assert c["causa"] is None or c["derivada"]
    assert contas == {("pit", True): 555, ("pit", False): 7, ("restated", True): 550, ("restated", False): 5}
