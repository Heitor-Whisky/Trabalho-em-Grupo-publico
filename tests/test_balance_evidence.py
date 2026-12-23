"""Caixa pela DFC e dívida pela soma das contas, com prova do próprio documento (marketdata/analytics/balance_evidence.py)."""
import importlib.util
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from marketdata.analytics import balance_evidence
from marketdata.analytics.advanced_indicators import AdvancedIndicators
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.services.advanced_research import balance_evidence as projected
from test_knowledge_quarters import docs, row

END = "2023-12-31"
POLICY = {"enabled": True, "version": "t", "source": "t", "tolerance": "2000"}
NOTE = {"company_id": "C", "start": "2023-03-31", "end": "2023-12-31", "source": "nota 4 da DFP"}
CASH = {**POLICY, "notes": [NOTE]}


def line(statement, code, value, name="x", **kw):
    return row(END, "2023-01-01" if statement.startswith("DFC") else None, value, statement_type=statement, account_code=code, account_name=name, canonical_id=f"{statement}|{code}|{kw.get('document_key', '')}", **kw)


def stocks(lines, **policies):
    rows = [line("BPA", "1.01.01", 1_000_000, "caixa"), line("BPP", "2.01.04", 0, "emprestimos"), line("BPP", "2.02.01", 0, "emprestimos")]
    codes = {r["account_code"] for r in lines}
    rows = [r for r in rows if r["account_code"] not in codes] + lines
    component = lambda statement, code, name: dict(kind="stock", statements=[statement], names=[name], code=code, source="s", nonnegative=True)
    names = {"cash": ("BPA", "1.01.01", "caixa"), "debt_short": ("BPP", "2.01.04", "emprestimos"), "debt_long": ("BPP", "2.02.01", "emprestimos"),
             "lease_inside_short": ("BPP", "2.01.04.03", "arrendamento"), "lease_inside_long": ("BPP", "2.02.01.03", "arrendamento"), "equity": ("BPP", "2.03", "pl"),
             "loans_short": ("BPP", "2.01.04.01", "e"), "loans_long": ("BPP", "2.02.01.01", "e"), "debentures_short": ("BPP", "2.01.04.02", "d"),
             "debentures_long": ("BPP", "2.02.01.02", "d"), "lease_outside": ("BPP", "2.02.02.09", "a")}
    dictionary = dict(components={k: component(*v) for k, v in names.items()}, principal_debt_variant="without_leases", restricted_cash_words=["restrito"], **policies)
    return AdvancedIndicators(KnowledgeQuarters(rows, docs(rows), docs(rows)[0]), dictionary).stocks(END)


def cash(lines, on=True, policy=CASH):
    return stocks(lines, **({"cash_from_cash_flow": policy} if on else {}))["cash"]


def test_o_caixa_da_dfc_entra_so_quando_as_aplicacoes_explicam_a_diferenca():
    whole = [line("DFC_MI", "6.05.02", 321_000_000), line("BPA", "1.01.02", 320_000_000)]
    out = cash(whole)
    assert out.value == 321_000_000 and out.formula == balance_evidence.CASH and out.calculation["balance_value"] == "1000000"
    assert {"DFC_MI|6.05.02|", "BPA|1.01.02|", "BPA|1.01.01|"} == out.origins
    assert cash(whole, on=False).value == 1_000_000  # desligada, a leitura de antes
    parts = [line("DFC_MD", "6.05.02", 6_000_000), line("BPA", "1.01.02", 9_000_000), line("BPA", "1.01.02.01", 5_000_000), line("BPA", "1.01.02.02", 4_000_000)]
    assert cash(parts).calculation["investment_lines"] == ["1.01.02.01"]


@pytest.mark.parametrize("final, investments", [
    (8_000_000, 5_000_000),  # não cabe: caixa restrito ou de operação à venda
    (4_000_000, 5_000_000),  # cabe e não fecha
    (400_000, 5_000_000),  # menor: conta garantida
    (1_001_000, 1_000),  # arredondamento
])
def test_sem_prova_fica_o_caixa_do_balanco(final, investments):
    assert cash([line("DFC_MI", "6.05.02", final), line("BPA", "1.01.02", investments)]).value == 1_000_000


def test_sem_a_nota_lida_da_companhia_no_periodo_fica_o_balanco():
    lines = [line("DFC_MI", "6.05.02", 321_000_000), line("BPA", "1.01.02", 320_000_000)]
    assert cash(lines).calculation["note"] == NOTE["source"]
    for other in ({"company_id": "D"}, {"end": "2023-09-30"}, {"start": "2024-03-31"}, {"source": ""}):
        assert cash(lines, policy={**POLICY, "notes": [{**NOTE, **other}]}).value == 1_000_000
    assert cash(lines, policy=POLICY).value == 1_000_000  # ligada sem nota nenhuma, não troca nada


def test_caixa_restrito_nas_linhas_da_prova_recusa_a_troca():
    final, total = line("DFC_MI", "6.05.02", 6_000_000), line("BPA", "1.01.02", 5_000_000)
    held = line("BPA", "1.01.02.01", 5_000_000, "Aplicações vinculadas - Caixa Restrito")
    assert cash([final, total, held]).value == 1_000_000  # abaixo da linha inteira
    assert cash([final, line("BPA", "1.01.02", 9_000_000), held]).value == 1_000_000  # a própria subconta
    child = line("BPA", "1.01.02.01.01", 5_000_000)
    assert cash([final, line("BPA", "1.01.02", 9_000_000), line("BPA", "1.01.02.01", 7_000_000, "caixa restrito"), child]).value == 1_000_000  # acima da usada
    empty = line("BPA", "1.01.02.02", 0, "caixa restrito")
    apart = line("BPA", "1.01.02.03", 4_000_000, "caixa restrito")
    assert cash([final, total, empty]).value == 6_000_000  # conta vazia não impede
    assert cash([final, line("BPA", "1.01.02", 9_000_000), line("BPA", "1.01.02.01", 5_000_000), apart]).value == 6_000_000  # nem a que a prova não usa


def test_a_conta_e_a_filha_dela_nao_se_somam_e_dois_saldos_da_dfc_nao_provam():
    nested = [line("DFC_MI", "6.05.02", 7_000_000), line("BPA", "1.01.02", 9_000_000), line("BPA", "1.01.02.01", 3_000_000), line("BPA", "1.01.02.01.01", 3_000_000)]
    assert cash(nested).value == 1_000_000
    two = [line("DFC_MI", "6.05.02", 6_000_000), line("DFC_MD", "6.05.02", 7_000_000), line("BPA", "1.01.02", 5_000_000)]
    assert cash(two).value == 1_000_000


def debt(lines):
    return stocks(lines, debt_from_children=POLICY)


def test_a_mae_zerada_le_as_contas_de_baixo_quando_o_passivo_so_fecha_com_elas():
    lines = [line("BPP", "2.02", 9_000_000), line("BPP", "2.02.01.01", 0, "e"), line("BPP", "2.02.01.01.01", 1_000_000), line("BPP", "2.02.01.02", 4_000_000, "d"),
             line("BPP", "2.02.01.03", 0, "arrendamento"), line("BPP", "2.02.01.03.01", 2_000_000), line("BPP", "2.02.02", 0), line("BPP", "2.02.02.01", 2_000_000)]
    out = debt(lines)
    assert [out[k].value for k in ("debt_long", "loans_long", "debentures_long", "lease_inside_long")] == [7_000_000, 1_000_000, 4_000_000, 2_000_000]
    assert out["debt_short"].value == 0  # sem conta de baixo, o zero fica
    assert stocks(lines)["debt_long"].value == 0
    open_section = [r if r["account_code"] != "2.02" else line("BPP", "2.02", 9_500_000) for r in lines]
    assert debt(open_section)["debt_long"].value == 0  # o passivo não fecha
    without = [r if r["account_code"] != "2.02" else line("BPP", "2.02", 2_000_000) for r in lines]
    assert debt(without)["debt_long"].value == 0  # fecha sem elas: o zero é de verdade


def test_a_mae_preenchida_vale_mesmo_com_filha_diferente():
    lines = [line("BPP", "2.02", 5_000_000), line("BPP", "2.02.01", 5_000_000, "emprestimos"), line("BPP", "2.02.01.01", 5_000_000, "e"), line("BPP", "2.02.01.02", 3_000_000, "d")]
    assert debt(lines)["debt_long"].value == 5_000_000


def test_o_cache_leva_as_contas_da_prova_so_com_a_chave():
    assert projected is balance_evidence and balance_evidence.projection({}) == []
    both = {"cash_from_cash_flow": POLICY, "debt_from_children": POLICY}
    assert {p for _, p in balance_evidence.projection(both)} == {"6.05.02", "1.01.02", "2.01", "2.02"}
    assert Decimal(POLICY["tolerance"]) == 2000


def test_a_chave_da_rodada6_e_a_regra_da_publicacao_tem_a_mesma_marca():
    root = Path(__file__).resolve().parents[1]
    key = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))["debt_from_children"]
    rule = json.loads((root / "versionado/live/regras_release/divida_pelas_filhas_20261223.json").read_text("utf8"))
    assert key["enabled"] and rule["marcas"] == [key["version"]]
    lines = [line("BPP", "2.02", 7_000_000), line("BPP", "2.02.01.01", 7_000_000, "e")]
    out = stocks(lines, debt_from_children=key)
    marked = {name for name, cell in out.items() if key["version"] in str(cell.calculation)}
    assert {"debt_long", "gross_debt_reported", "net_debt", "invested_capital"} <= marked <= set(rule["variaveis"])


def test_o_caixa_da_rodada6_sai_da_tabela_das_notas_lidas():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("montar_notas", root / "versionado/audits/caixa_divida_20261223/montar_notas.py")
    notes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notes)
    key = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))["cash_from_cash_flow"]
    assert key == notes.policy() and key["enabled"]
    covered = lambda r: any(n["company_id"] == r["company_id"] and n["start"] <= r["data"] <= n["end"] for n in key["notes"])
    readings = notes.readings()
    assert all(covered(r) for r in readings if r["confirma"] == "sim") and not any(covered(r) for r in readings if r["confirma"] == "nao")
    # a prova de cada leitura é o protocolo, a versão do documento e o trecho; o sha256 é do arquivo da companhia dentro do pacote (o pacote muda a cada pedido)
    assert all(r["leitura"].strip() and r["escopo"] in ("consolidado", "individual") and r["protocolo"].isdigit() for r in readings)
    assert all(re.fullmatch(r"(DFP|ITR) \d{4}-\d{2}-\d{2} v\d+", r["documento"]) for r in readings)
    assert all(re.fullmatch(r"[0-9a-f]{64}", r["sha256_arquivo_interno"]) for r in readings if r["sha256_arquivo_interno"])


def test_cada_ano_com_linha_trocada_tem_uma_leitura_que_confirma():
    spec = importlib.util.spec_from_file_location("montar_notas", Path(__file__).resolve().parents[1] / "versionado/audits/caixa_divida_20261223/montar_notas.py")
    notes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notes)
    readings, lines = notes.readings(), notes.replaced_lines()
    periods = notes.periods(readings)
    assert lines and notes.years_without_reading(periods, readings, lines) == []
    # Inepar 2019: sem a leitura do meio, o ano aparece
    assert notes.years_without_reading(periods, [r for r in readings if (r["company_id"], r["data"][:4]) != ("BR_CVM_007595", "2019")], lines) == [("BR_CVM_007595", "2019")]


def test_a_nota_de_um_exercicio_vale_para_os_trimestres_dele_e_o_nao_corta_o_periodo():
    spec = importlib.util.spec_from_file_location("montar_notas", Path(__file__).resolve().parents[1] / "versionado/audits/caixa_divida_20261223/montar_notas.py")
    notes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notes)
    row = lambda data, tipo, confirma: {"company_id": "c", "data": data, "tipo": tipo, "confirma": confirma, "documento": tipo, "protocolo": data}
    out = notes.periods([row("2012-12-31", "DFP", "sim"), row("2013-12-31", "DFP", "ilegivel"), row("2014-12-31", "DFP", "sim"), row("2015-12-31", "DFP", "nao"),
                         row("2016-03-31", "ITR", "sim")])
    assert [(n["start"], n["end"]) for n in out] == [("2012-01-01", "2014-12-31"), ("2016-03-31", "2016-03-31")]
    # o ITR lido antes não encurta o exercício que a DFP confirma
    out = notes.periods([row("2012-03-31", "ITR", "sim"), row("2012-12-31", "DFP", "sim")])
    assert [(n["start"], n["end"]) for n in out] == [("2012-01-01", "2012-12-31")]


def test_nenhum_periodo_do_caixa_contem_leitura_que_nega():
    spec = importlib.util.spec_from_file_location("montar_notas", Path(__file__).resolve().parents[1] / "versionado/audits/caixa_divida_20261223/montar_notas.py")
    notes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notes)
    assert notes.denied_inside(notes.periods(notes.readings()), notes.readings()) == []
    # o ITR nega e a DFP do mesmo exercício confirma: o início recua até antes do "nao", e o programa para
    row = lambda data, tipo, confirma: {"company_id": "c", "data": data, "tipo": tipo, "confirma": confirma, "documento": tipo, "protocolo": data}
    rows = [row("2012-03-31", "ITR", "nao"), row("2012-12-31", "DFP", "sim")]
    assert notes.denied_inside(notes.periods(rows), rows) == [("c", "2012-03-31")]


def test_a_regra_da_publicacao_do_caixa_cobre_tudo_o_que_leva_a_marca():
    root = Path(__file__).resolve().parents[1]
    key = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))["cash_from_cash_flow"]
    rule = json.loads((root / "versionado/live/regras_release/caixa_pela_dfc_20261223.json").read_text("utf8"))
    assert rule["marcas"] == [key["version"]]
    out = stocks([line("BPA", "1.01.02", 9_000_000), line("DFC_MI", "6.05.02", 10_000_000)], cash_from_cash_flow={**key, "notes": [NOTE]})
    marked = {name for name, cell in out.items() if key["version"] in str(cell.calculation)}
    assert {"cash", "eligible_cash", "net_debt", "invested_capital"} <= marked <= set(rule["variaveis"])
