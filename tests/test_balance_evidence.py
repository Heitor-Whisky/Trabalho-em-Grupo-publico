"""Caixa pela DFC e dívida pela soma das contas, com prova do próprio documento (marketdata/analytics/balance_evidence.py)."""
import csv
import importlib.util
import json
import re
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from marketdata.analytics import balance_evidence
from marketdata.analytics.advanced_indicators import AdvancedIndicators
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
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


OTHER = {**POLICY, "words": ["emprest", "financiament", "debentur", r"\bcri\b"], "exclude_words": ["relacionad", "arrendamento", "derivativ"]}


def other(lines, **policies):
    return stocks(lines, **{"debt_in_other_obligations": OTHER, **policies})


def test_o_emprestimo_lancado_em_outras_obrigacoes_entra_na_divida_do_mesmo_prazo():
    short = [line("BPP", "2.01.05.02", 700), line("BPP", "2.01.05.02.06", 185, "Empréstimos, financiamentos e debêntures"), line("BPP", "2.01.05.02.07", 500, "Dividendos a pagar")]
    long = [line("BPP", "2.02.01", 100, "emprestimos"), line("BPP", "2.02.02.02", 900), line("BPP", "2.02.02.02.03", 394, "Debêntures"), line("BPP", "2.02.02.02.03.01", 394, "Debêntures 1ª série"),
            line("BPP", "2.02.04.02", 50), line("BPP", "2.02.04.02.04", 50, "Financiamento RJ")]
    out = other(short + long)
    assert (out["debt_short"].value, out["debt_long"].value, out["gross_debt_reported"].value) == (185, 544, 729)
    assert out["debt_short"].calculation["lines"] == ["2.01.05.02.06 Empréstimos, financiamentos e debêntures"] and out["debt_short"].calculation["balance_value"] == "0"
    assert stocks(short + long)["gross_debt_reported"].value == 100  # desligada, a leitura de antes


@pytest.mark.parametrize("lines", [
    [line("BPP", "2.01.05.02", 700), line("BPP", "2.01.05.02.06", 185, "Empréstimos com partes relacionadas")],
    [line("BPP", "2.01.05.02", 700), line("BPP", "2.01.05.02.06", 185, "Financiamento por arrendamento")],
    [line("BPP", "2.01.05.02", 700), line("BPP", "2.01.05.01", 185, "Empréstimos")],  # débitos com partes relacionadas
    [line("BPP", "2.01.05.02", 700), line("BPP", "2.01.05.02.06", 185, "Obrigações por escritura")],
    [line("BPP", "2.01.03", 185, "Financiamento de tributos")],  # outra conta
    [line("BPP", "2.01.05.02", 100), line("BPP", "2.01.05.02.06", 50_000, "Empréstimos")],  # não cabe na conta que a contém
    [line("BPP", "2.01.05.02.06", 185, "Empréstimos")],  # sem a conta que a contém
    [line("BPP", "2.01.05.02", 700), line("BPP", "2.01.05.02.06", 185, "Empréstimos"), line("BPP", "2.01.04.01", 185, "e")],  # repete a conta da dívida
    [line("BPP", "2.01.05.02", 700), line("BPP", "2.01.05.02.06", 185, "Empréstimos"), line("BPP", "2.01.05.02.06.01", 100, "Empréstimos A"), line("BPP", "2.01.05.02.06.02", 85, "Empréstimos B"),
     line("BPP", "2.01.04.01", 185, "e")],  # e as filhas da repetida também
])
def test_o_que_nao_e_divida_ou_nao_tem_prova_fica_fora(lines):
    assert other(lines)["debt_short"].value == 0


def test_as_duas_leituras_da_divida_somam_sem_repetir():
    lines = [line("BPP", "2.02", 9_000_000), line("BPP", "2.02.01.01", 4_000_000, "e"), line("BPP", "2.02.02", 5_000_000), line("BPP", "2.02.02.02", 5_000_000), line("BPP", "2.02.02.02.03", 3_000_000, "Debêntures")]
    assert other(lines, debt_from_children=POLICY)["debt_long"].value == 7_000_000


def test_o_cache_leva_as_contas_da_prova_so_com_a_chave():
    assert projected is balance_evidence and balance_evidence.projection({}) == []
    both = {"cash_from_cash_flow": POLICY, "debt_from_children": POLICY}
    assert {p for _, p in balance_evidence.projection(both)} == {"6.05.02", "1.01.02", "2.01", "2.02"}
    assert balance_evidence.projection({"debt_in_other_obligations": OTHER}) == balance_evidence.projection({"debt_from_children": POLICY})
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
    periods = notes.policy()["notes"]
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


def test_o_periodo_do_caixa_nao_atravessa_janela_que_ninguem_leu():
    spec = importlib.util.spec_from_file_location("montar_notas", Path(__file__).resolve().parents[1] / "versionado/audits/caixa_divida_20261223/montar_notas.py")
    notes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notes)
    row = lambda data, tipo: {"company_id": "c", "data": data, "tipo": tipo, "confirma": "sim", "documento": tipo, "protocolo": data}
    spans = lambda rows, gaps: [(n["start"], n["end"]) for n in notes.periods(rows, gaps)]
    rows = [row("2017-12-31", "DFP"), row("2026-06-30", "ITR")]
    assert spans(rows, {("c", "2020-03-31")}) == [("2017-01-01", "2017-12-31"), ("2026-06-30", "2026-06-30")]
    assert spans(rows, {("outra", "2020-03-31")}) == [("2017-01-01", "2026-06-30")]
    # só parte o ano sem nenhuma leitura que confirme: um ITR do ano, ou a DFP dele, basta; a leitura que nega não
    window = lambda data: {"company_id": "c", "data": data}
    assert notes.unread_years([row("2024-06-30", "ITR")], [window("2024-03-31"), window("2023-03-31")]) == {("c", "2023-03-31")}
    assert notes.unread_years([row("2024-06-30", "ITR") | {"confirma": "nao"}], [window("2024-03-31")]) == {("c", "2024-03-31")}
    # sem leitura própria: nem da data, nem da DFP do exercício
    assert notes.unread([row("2024-06-30", "ITR"), row("2025-12-31", "DFP")], [window("2024-03-31"), window("2024-06-30"), window("2025-03-31")]) == {("c", "2024-03-31")}


def test_nenhum_ano_sem_leitura_fica_dentro_de_periodo_do_caixa():
    """Contra a conta completa: todas as janelas em que a chave trocaria o caixa, de todos os documentos."""
    spec = importlib.util.spec_from_file_location("montar_notas", Path(__file__).resolve().parents[1] / "versionado/audits/caixa_divida_20261223/montar_notas.py")
    notes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notes)
    rows, lines, spans = notes.readings(), notes.windows(), notes.policy()["notes"]
    inside = lambda k: any(n["company_id"] == k[0] and n["start"] <= k[1] <= n["end"] for n in spans)
    assert not [k for k in notes.unread_years(rows, lines) if inside(k)]
    # a lista tem as janelas lidas, as não lidas de fora e as de dentro: sem as de dentro, o teste passaria por construção
    todo = notes.unread(rows, lines)
    assert any(inside(k) for k in todo) and any(not inside(k) for k in todo)
    # as linhas da base em que a troca vale estão na lista
    assert {(r["company_id"], r["DT_REFER"]) for r in notes.replaced_lines() if inside((r["company_id"], r["DT_REFER"]))} <= {(w["company_id"], w["data"]) for w in lines}
    # sem a leitura da coluna de 2020, o período da Grazziotin se partiria ali
    fewer = [r for r in rows if (r["company_id"], r["data"][:4]) != ("BR_CVM_004537", "2020")]
    assert ("BR_CVM_004537", "2019-12-31") in {(n["company_id"], n["end"]) for n in notes.periods(fewer, notes.unread_years(fewer, lines))}


def test_a_lista_de_janelas_nao_se_refaz_com_zip_faltando(tmp_path):
    spec = importlib.util.spec_from_file_location("montar_janelas", Path(__file__).resolve().parents[1] / "versionado/audits/caixa_divida_20261223/montar_janelas.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    for name in ("dfp_cia_aberta_2010.zip", "dfp_cia_aberta_2011.zip", "itr_cia_aberta_2011.zip"):
        (tmp_path / name).touch()
    assert build.missing(tmp_path, 2012) == ["itr_cia_aberta_2012.zip"]
    (tmp_path / "itr_cia_aberta_2012.zip").touch()
    assert build.missing(tmp_path, 2012) == []


def test_nenhum_periodo_do_caixa_contem_leitura_que_nega():
    spec = importlib.util.spec_from_file_location("montar_notas", Path(__file__).resolve().parents[1] / "versionado/audits/caixa_divida_20261223/montar_notas.py")
    notes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notes)
    assert notes.denied_inside(notes.policy()["notes"], notes.readings()) == []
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


def test_os_nomes_da_divida_em_outras_obrigacoes_e_a_medicao():
    folder = Path(__file__).resolve().parents[1] / "versionado/audits/divida_outras_obrigacoes_20261223"
    policy = {**POLICY, **json.loads((folder / "politica.json").read_text("utf8"))}
    read = lambda name: stocks([line("BPP", "2.01.05.02", 10), line("BPP", "2.01.05.02.06", 7, name)], debt_in_other_obligations=policy)["debt_short"].value
    for name in ("Empréstimos e financiamentos, CCI/CRI's e debêntures", "Notas Promissórias", "Obrigação por Emissão de CCB/CCI", "Títulos de dívida", "Bonds", "Financiamentos Braskem Idesa", "Cédula de crédito imobiliário", "Certificados de Recebíveis Imobiliários",
                 "Encargos sobre empréstimos", "Encargos de dívidas", "Encargos e dívidas", "Encargo das dívidas", "Antecipação de crédito imobiliário", "Bônus Perpétuo - Juros a Pagar", "Saques Cambiais", "Antecipação de Créditos Imobiliários", "Antecipações de créditos mobiliários", "Anteciapação de Créditos Imobiliários"):
        assert read(name) == 7, name
    for name in ("Empréstimos com partes relacionadas", "Mútuo de acionista não controlador na Braskem Idesa", "Financiamentos PESA", "Debêntures participativas", "Dividendos a pagar", "Escritórios a pagar",
                 "Financiamento por arrendamento", "Adiantamento de clientes", "Encargos sociais", "Encargos de dívidas com partes relacionadas",
                 "Empréstimos Concedidos pelos Sócios", "Perdas não realizadas em operações de hedge sobre debêntures", "Garantia Adicional de CRI", "Bônus de subscrição", "Financiamentos de Arrendamenos"):
        assert read(name) == 0, name
    rows = (folder / "linhas.csv").read_text("utf8").splitlines()[1:]
    assert len(rows) == 485 and len({r.split(",")[0] for r in rows}) == 26


def test_a_linha_de_nome_errado_sai_por_excecao_so_na_data_dela():
    lines = [line("BPP", "2.01.05.02", 900), line("BPP", "2.01.05.02.07", 185, "Empréstimos"), line("BPP", "2.01.05.02.08", 40, "Debêntures")]
    read = lambda **kw: other(lines, **({"debt_in_other_obligations": {**OTHER, "denied": [{"company_id": "C", "start": END, "end": END, "code": "2.01.05.02.07", "source": "t", **kw}]}}))["debt_short"].value
    assert read() == 40
    assert read(company_id="D") == read(start="2022-12-31", end="2022-12-31") == read(code="2.01.05.02.09") == 225


def test_a_chave_das_outras_obrigacoes_sai_dos_nomes_e_das_excecoes_e_tem_a_marca_da_publicacao():
    root = Path(__file__).resolve().parents[1]
    folder = root / "versionado/audits/divida_outras_obrigacoes_20261223"
    spec = importlib.util.spec_from_file_location("montar_chave", folder / "montar_chave.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    key = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))["debt_in_other_obligations"]
    config = json.loads((root / "config/fase_f/rodada6.json").read_text("utf8"))["f3_motor"]
    assert key == build.policy() == config["chaves_do_dicionario_novo"]["debt_in_other_obligations"] and key["enabled"]
    assert {(d["company_id"], d["start"]) for d in key["denied"]} >= {("BR_CVM_022454", "2025-06-30"), ("BR_CVM_020605", "2012-09-30")}
    assert all(re.search(r"RAD \d+ v\d+", d["source"]) for d in key["denied"])
    rule = json.loads((root / "versionado/live/regras_release/divida_outras_obrigacoes_20261223.json").read_text("utf8"))
    assert rule["marcas"] == [key["version"]]
    out = stocks([line("BPP", "2.02.02.02", 9_000_000), line("BPP", "2.02.02.02.03", 7_000_000, "Debêntures")], debt_in_other_obligations=key)
    marked = {name for name, cell in out.items() if key["version"] in str(cell.calculation)}
    assert out["debt_long"].value == 7_000_000 and out["debentures_long"].value != 7_000_000  # as parcelas ficam como estão
    assert {"debt_long", "gross_debt_reported", "net_debt", "invested_capital"} <= marked <= set(rule["variaveis"])


def test_a_divida_de_outras_obrigacoes_vai_para_a_parcela_que_o_nome_diz():
    root = Path(__file__).resolve().parents[1]
    dictionary = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))
    config = json.loads((root / "config/fase_f/rodada6.json").read_text("utf8"))["f3_motor"]["chaves_do_dicionario_novo"]
    key, words = dictionary["debt_parts_by_name"], dictionary["debt_in_other_obligations"]["words"]
    assert key["enabled"] and key == config["debt_parts_by_name"]
    plain = {w.replace("(?! conversiv)", "") for w in key["loans"] + key["debentures"] + key["unnamed"]}
    split = {"encargos? (de|da|das|e|sobre) (emprest|financ)", "encargos? (de|da|das|e|sobre) divida"}  # o padrão dos encargos, aberto pelo que o nome diz
    assert plain - split == {w for w in words if "encargos" not in w} and split <= plain  # toda linha somada tem destino
    rule = json.loads((root / "versionado/live/regras_release/divida_parcelas_pelo_nome_20261229.json").read_text("utf8"))
    assert {key["version"], balance_evidence.MIXED_NAME, balance_evidence.UNNAMED, balance_evidence.OTHER_DOCUMENT} == set(rule["marcas"])
    own = [line("BPP", "2.01.04", 100, "emprestimos"), line("BPP", "2.01.04.01", 60, "e"), line("BPP", "2.01.04.02", 40, "d"), line("BPP", "2.01.05.02", 90)]
    policies = {"debt_in_other_obligations": {**OTHER, "words": words}, "debt_parts_by_name": key}

    def read(*named, **kw):
        out = stocks(own + [line("BPP", f"2.01.05.02.0{i}", v, name) for i, (name, v) in enumerate(named, 4)], **{**policies, **kw})
        return tuple(None if out[n].value is None else int(out[n].value) for n in ("debt_short", "loans_short", "debentures_short")), out

    assert read(("Empréstimos e Financiamentos - RJ", 7))[0] == (107, 67, 40)
    assert read(("Debêntures conversíveis", 7))[0] == (107, 60, 47)
    assert read(("Instrumentos de dívida conversíveis", 7))[0] == (107, 60, 47)  # Azul: o ITR 03/2024 a traz em debêntures
    for name in ("Encargos de dívidas", "Encargos de Dívida - moeda nacional", "Encargos e dívidas", "Encargo das dívidas", "Títulos de dívida", "Instrumentos de dívida"):
        values, out = read((name, 7), ("Debêntures a pagar", 5))  # o nome não diz de qual dívida é
        assert values == (112, None, None) and out["loans_short"].reasons == out["debentures_short"].reasons == {balance_evidence.UNNAMED}
    for name in ("Encargos sobre empréstimos", "Encargos de financiamentos"):
        assert read((name, 7))[0] == (107, 67, 40)
    assert read(("Notas promissórias", 7), ("Debêntures a pagar", 5))[0] == (112, 67, 45)
    values, out = read(("Empréstimos, financiamentos e debêntures", 7))
    assert values == (107, None, None) and out["loans_short"].reasons == {balance_evidence.MIXED_NAME}
    assert read(("Adiantamentos", 7))[0] == (100, 60, 40)
    assert read(("Debêntures a pagar", 7), debt_parts_by_name={**key, "enabled": False})[0] == (107, 60, 40)
    before, after = read(("Debêntures a pagar", 7), debt_parts_by_name={**key, "enabled": False})[1], read(("Debêntures a pagar", 7))[1]
    assert {n for n in after if after[n].value != before[n].value} == {"debentures_short"} and key["version"] in str(after["debentures_short"].calculation)


def test_o_balanco_que_so_traz_o_total_deixa_as_parcelas_vazias_com_causa():
    root = Path(__file__).resolve().parents[1]
    dictionary = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))
    config = json.loads((root / "config/fase_f/rodada6.json").read_text("utf8"))["f3_motor"]["chaves_do_dicionario_novo"]
    key, cause = dictionary["debt_parts_not_reported"], balance_evidence.TOTAL_WITHOUT_PARTS
    assert key["enabled"] and key == config["debt_parts_not_reported"]
    assert json.loads((root / "versionado/live/regras_release/divida_so_no_total_20261229.json").read_text("utf8"))["marcas"] == [cause]
    others = {"debt_in_other_obligations": {**OTHER, "words": dictionary["debt_in_other_obligations"]["words"]}, "debt_parts_by_name": dictionary["debt_parts_by_name"]}

    def read(total, loans, debentures, lease, *extra, **kw):
        lines = [line("BPP", f"2.01.04{s}", v, n) for s, v, n in (("", total, "emprestimos"), (".01", loans, "e"), (".02", debentures, "d"), (".03", lease, "arrendamento"))]
        out = stocks(lines + list(extra), **{"debt_parts_not_reported": key, **kw})
        return tuple(None if out[n].value is None else int(out[n].value) for n in ("debt_short", "loans_short", "debentures_short", "lease_inside_short")), out

    values, out = read(100, 0, 0, 0)
    assert values == (100, None, None, None) and out["loans_short"].reasons == out["debentures_short"].reasons == {cause}
    assert read(0, 0, 0, 0)[0] == (0, 0, 0, 0)  # sem dívida, o zero é zero
    assert read(100, 100, 0, 0)[0] == (100, 100, 0, 0) and read(100, 0, 0, 100)[0] == (100, 0, 0, 100)  # o documento diz de que tipo é
    assert read(100, 0, 0, 0, line("BPP", "2.01.04.01.01", 100, "moeda nacional"))[0] == (100, 0, 0, 0)  # há conta preenchida abaixo
    assert read(100, 0, 0, 0, debt_parts_not_reported={**key, "enabled": False})[0] == (100, 0, 0, 0)
    cri = (line("BPP", "2.01.05.02", 90), line("BPP", "2.01.05.02.04", 7, "Certificado de recebíveis imobiliários"))
    assert read(100, 0, 0, 0, *cri, **others)[0] == (107, None, None, None)  # a parte de fora tem nome, a da conta-mãe não
    assert read(0, 0, 0, 0, *cri, **others)[0] == (7, 7, 0, 0)

    # uma parcela já vazia por outro motivo (025550, 12/2021) mantém a causa, e a outra não fica em zero
    blank = [line("BPP", "2.01.04", 100, "emprestimos"), line("BPP", "2.01.04.02", 0, "d")]
    off, on = stocks(blank), stocks(blank, debt_parts_not_reported=key)
    assert off["loans_short"].value is None and off["debentures_short"].value == 0
    assert on["loans_short"].reasons == off["loans_short"].reasons != {cause} and on["debentures_short"].reasons == {cause}


def test_o_arrendamento_em_zero_do_balanco_que_so_traz_o_total_fica_vazio_se_nenhuma_conta_o_mostra():
    root, cause = Path(__file__).resolve().parents[1], balance_evidence.TOTAL_WITHOUT_PARTS
    dictionary = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))
    policies = {k: dictionary[k] for k in ("debt_parts_not_reported", "lease_outside_absence")}
    off = {**policies, "debt_parts_not_reported": {**policies["debt_parts_not_reported"], "enabled": False}}
    term = lambda code, total, *parts: [line("BPP", code, total, "emprestimos")] + [line("BPP", f"{code}.0{i}", v, n) for i, (v, n) in enumerate(zip(parts, ("e", "d", "arrendamento")), 1)]
    both = term("2.01.04", 100, 0, 0, 0) + term("2.02.01", 50, 0, 0, 0)
    empty = ("lease_inside", "gross_debt_without_leases", "net_debt_without_leases", "lease_total")

    def check(lines, *vazias):
        before, out = stocks(lines, **off), stocks(lines, **policies)
        changed = {n for n in before if before[n].value != out[n].value}
        assert not changed & {"debt_short", "debt_long", "gross_debt_reported", "gross_debt_with_leases", "net_debt_with_leases", "lease_outside", "cash"}
        assert {n for n in changed if n in empty or n.startswith("lease")} == set(vazias) and all(cause in out[n].reasons and out[n].value is None for n in changed)
        return out

    out = check(both, "lease_inside_short", "lease_inside_long", *empty)  # nenhuma conta de arrendamento no passivo
    assert out["lease_outside"].value == 0 and out["gross_debt_with_leases"].value == 150  # o zero por hipótese não é prova
    check(both + [line("BPP", "2.02.02.09", 0, "a")], "lease_inside_short", "lease_inside_long", *empty)  # conta sem valor também não
    assert check(both + [line("BPP", "2.02.02.09", 30, "a")])["gross_debt_without_leases"].value == 150  # outra conta mostra o arrendamento
    check(both + [line("BPP", "2.02.02.02.07", 30, "Passivos de arrendamentos a pagar")])  # também com nome que o dicionário não lista
    check(term("2.01.04", 100, 0, 0, 0) + term("2.02.01", 50, 50, 0, 0), "lease_inside_short", *empty)  # só o curto prazo traz apenas o total
    check(term("2.01.04", 100, 0, 0, 0) + term("2.02.01", 50, 20, 0, 30), "lease_inside_short", *empty)  # o longo prazo mostra que o arrendamento fica dentro da dívida
    check(term("2.01.04", 100, 100, 0, 0) + term("2.02.01", 50, 20, 0, 30))


def test_a_chave_do_risco_sacado_tem_a_marca_da_publicacao_e_nao_muda_outra_coluna():
    root = Path(__file__).resolve().parents[1]
    folder = root / "versionado/audits/risco_sacado_20261223"
    key = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))["supplier_finance"]
    config = json.loads((root / "config/fase_f/rodada6.json").read_text("utf8"))["f3_motor"]
    assert key == config["chaves_do_dicionario_novo"]["supplier_finance"] and key["enabled"]
    assert json.loads((folder / "politica.json").read_text("utf8")).items() <= key.items()
    rule = json.loads((root / "versionado/live/regras_release/risco_sacado_20261223.json").read_text("utf8"))
    assert rule["marcas"] == [key["version"]] and set(rule["variaveis"]) == {"supplier_finance_short", "supplier_finance_long"}
    with open(folder / "linhas.csv", encoding="utf8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert (len(rows), len({r["company_id"] for r in rows})) == (1110, 74)
    lines = [line("BPP", "2.01.02", 900), line("BPP", "2.01.02.01.02", 300, "Fornecedores - Risco Sacado")]
    before, after = stocks(lines), stocks(lines, supplier_finance=key)
    assert after["supplier_finance_short"].value == 300 and set(after) - set(before) <= set(rule["variaveis"])
    assert all(after[name] == cell for name, cell in before.items())
    named = lambda name: stocks([line("BPP", "2.01.02", 900), line("BPP", "2.01.02.01.02", 300, name)], supplier_finance=key)["supplier_finance_short"].value
    for name in ("Cessão de créditos por fornecedores", "Cessão com credito fornecedores", "Cessão de Créditos de Fornecedores com Terceiros", "Fornecedores - reverse factoring", "Fornecedores conveniados", "Fornecedores Factoring",
                 "Acordos de financiamento de fornecedores", 'Veículos "Floor Plan"', "Financiamento de fornecimento de produtos", "Operações com Forfait e Cartas de Crédito", "Cessão de Créditos no País", "Fornecedores - FIDC", "Fornecedores Nacionais - FIDC", "Fornecedores FIDC", 'Veículos "Floor Pan"', "Passivos com Cotistas Seniores - FIDC"):
        assert named(name) == 300, name
    other = stocks([line("BPP", "2.01.05.02", 900), line("BPP", "2.01.05.02.06", 300, "Passivos com Cotistas Seniores - FIDC")], supplier_finance=key)
    assert other["supplier_finance_short"].value is None  # nome comum demais fora de fornecedores
    for name in ("Obrigações com conveniadas", "Fornecedores e risco sacado", "Cessão de créditos", "Fornecedores nacionais", "Obrigações com cotistas seniores na Natura Pay FIDC"):
        assert named(name) is None, name


READ = {**POLICY, "notes": [{"company_id": "C", "start": "2023-01-01", "end": END, "name": "^cessao de recebiveis$", "source": "nota 8 da DFP"}]}


def test_o_recebivel_vendido_soma_so_com_a_nota_lida():
    lines = [line("BPP", "2.01.05.02", 900), line("BPP", "2.01.05.02.05", 500, "Cessão de Recebíveis"), line("BPP", "2.01.05.02.05.01", 200, "Cessão de Recebíveis"), line("BPP", "2.01.05.02.06", 90, "Dividendos")]
    read = lambda **kw: stocks(lines, debt_by_note={**READ, "notes": [{**READ["notes"][0], **kw}]})
    out = read()
    assert out["debt_short"].value == 500 and out["gross_debt_reported"].value == 500 and out["debt_short"].formula == balance_evidence.NOTE
    assert out["debt_long"].value == 0
    assert read(company_id="D")["debt_short"].value == read(end="2023-09-30")["debt_short"].value == read(source="")["debt_short"].value == read(name="fidc")["debt_short"].value == 0
    assert stocks(lines)["debt_short"].value == 0
    # a conta com dois valores no mesmo documento, ou a célula de dois documentos: não há um balanço só para ler, e a dívida fica como estava
    twice = [*lines, {**line("BPP", "2.01.05.02.07", 10, "Outros"), "canonical_id": "a"}, {**line("BPP", "2.01.05.02.07", 20, "Outros"), "canonical_id": "b"}]
    assert stocks(twice, debt_by_note=READ)["debt_short"].value == 0
    two = Cell(Decimal(7), set(), {"a", "b"}, set(), "sum", {})
    engine = SimpleNamespace(observation={"company_id": "C"}, rows=[{**line("BPP", "2.01.04.01", 3), "canonical_id": "a"}, {**line("BPP", "2.01.04.02", 4, document_key="outro"), "canonical_id": "b"}])
    assert balance_evidence.debt_by_note(engine, two, "2.01.04", READ) is two


def test_a_nota_alcanca_o_passivo_ligado_a_ativo_a_venda():
    # a Tenda lança parte da carteira cedida em 2.02.05; o nome sozinho não alcança essa conta
    lines = [line("BPP", "2.02.05", 900), line("BPP", "2.02.05.01", 900), line("BPP", "2.02.05.01.01", 410, "Cessão de Recebíveis"), line("BPP", "2.02.05.01.02", 90, "Empréstimos")]
    assert stocks(lines, debt_by_note=READ)["debt_long"].value == 410
    assert stocks(lines, debt_in_other_obligations=OTHER)["debt_long"].value == 0
    # e o curto prazo dentro das provisões (2.01.06.01.06)
    assert stocks([line("BPP", "2.01.06.01", 99), line("BPP", "2.01.06.01.06", 78, "Cessão de Recebíveis")], debt_by_note=READ)["debt_short"].value == 78


def test_a_medicao_acusa_conta_de_nome_parecido_que_ninguem_leu():
    folder = Path(__file__).resolve().parents[1] / "versionado/audits/divida_pela_nota_20261224"
    spec = importlib.util.spec_from_file_location("medir_nota", folder / "medir.py")
    measure = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(measure)
    rows = [("2.01.05.02.05", "Obrigações com Cessão de Créditos", 5.0), ("2.02.02.02.06", "Obrigações com Cessão de Crédito", 7.0), ("2.01.05.02.08", "Cotas seniores e Mezanino", 9.0),
            ("2.01.04.03", "Desconto de recebíveis", 3.0), ("2.01.05.02.09", "Cessão de crédito por fornecedores", 2.0), ("2.01.05.02.10", "Dividendos", 1.0), ("2.01.05.02.11", "Adiantamento de contratos de câmbio", 4.0), ("2.01.05.02.12", "Saques cambiais", 6.0)]
    assert [r[0] for r in measure.unread(rows, ["2.01.05.02.05"])] == ["2.02.02.02.06", "2.01.05.02.08", "2.01.05.02.11"]  # os saques cambiais já contam pelo nome
    # as cotas de um fundo são risco sacado só dentro de fornecedores; em outras obrigações, alguém tem de ler a nota
    quotas = lambda code: [r[0] for r in measure.unread([(code, "Passivos com cotistas seniores - FIDC", 1.0)], [])]
    assert quotas("2.01.02.01.03") == [] and quotas("2.01.05.02.09") == ["2.01.05.02.09"]
    # nome quase igual ao de uma conta lida na mesma companhia
    typo = [("2.01.06.02.05", "Obrigações com FIIDC", 8.0), ("2.02.02.02.03", "Obrigações com FIDC", 1.0), ("2.01.05.02.04", "Obrigações sociais", 3.0)]
    assert [r[0] for r in measure.misspelled(typo, {"Obrigações com FIDC"})] == ["2.01.06.02.05"] and measure.misspelled(typo, set()) == []
    inside, _ = measure.counted(rows, "2016-12-31", "BR_CVM_016101")
    assert [r[0] for r in inside] == ["2.01.05.02.05", "2.02.02.02.06"]  # a Gafisa escreve o longo prazo no singular


def test_a_chave_da_divida_pela_nota_sai_das_leituras():
    root = Path(__file__).resolve().parents[1]
    folder = root / "versionado/audits/divida_pela_nota_20261224"
    spec = importlib.util.spec_from_file_location("montar_chave_nota", folder / "montar_chave.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    key = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))["debt_by_note"]
    config = json.loads((root / "config/fase_f/rodada6.json").read_text("utf8"))["f3_motor"]
    assert key == build.policy() == config["chaves_do_dicionario_novo"]["debt_by_note"] and key["enabled"]
    rule = json.loads((root / "versionado/live/regras_release/divida_pela_nota_20261224.json").read_text("utf8"))
    assert rule["marcas"] == [key["version"]]
    readings, letters, lines = build.table("leituras.csv"), build.table("letras_carrefour.csv"), build.table("linhas.csv")
    assert all(re.fullmatch(r"[0-9a-f]{64}", r["sha256"]) and r["id_rad"].isdigit() for r in readings + letters)
    # nenhuma leitura que nega, ou que não decide, cai dentro de um período, e todo ano com linha tem leitura
    sold = [n for n in key["notes"] if "amounts" not in n]
    inside = lambda company, day: any(n["company_id"] == company and n["start"] <= day <= n["end"] for n in sold)
    assert [r for r in readings if r["ainda_responde"] != "sim" and inside(r["company_id"], r["reference_date"])] == []
    read = {(r["company_id"], r["reference_date"][:4]) for r in readings if r["ainda_responde"] == "sim"} | {(r["company_id"], r["reference_date"][:4]) for r in letters}
    assert {(r["company_id"], r["reference_date"][:4]) for r in lines} <= read
    assert (len(lines), len({r["company_id"] for r in lines})) == (490, 29)
    # conta de nome parecido que ninguém leu: nunca em companhia cuja nota já confirma, e sempre na lista do que falta ler (a Pomifrutas está decidida em outra pasta)
    unknown = build.table("sem_leitura.csv")
    missing = {r["company_id"] for r in unknown}
    assert {r["company_id"] for r in unknown if r["formation_date"]} & {n["company_id"] for n in key["notes"]} == set()
    assert missing - {r["company_id"] for r in build.table("ler_antes_da_rodada.csv")} == {"BR_CVM_019658"}
    # o que soma é o principal em circulação menos a parte que já está em empréstimos
    for r in letters:
        assert int(r["soma_curto"]) + int(r["soma_longo"]) == sum(int(r[c]) for c in ("letras_curto", "letras_longo")) - sum(int(r[c]) for c in ("em_emprestimos_curto", "em_emprestimos_longo"))
    # a conta de cartões do Carrefour na DFP de 2023: só as letras financeiras, e tudo que muda está na regra da publicação
    card = [line("BPP", "2.01.05.02", 13_000_000_000), line("BPP", "2.01.05.02.07", 12_300_000_000, "Operação Com Cartão de Crédito"),
            line("BPP", "2.02.02.02", 2_000_000_000), line("BPP", "2.02.02.02.03", 1_577_000_000, "Operações Com Cartão de Crédito")]
    note = next(n for n in key["notes"] if n["company_id"] == "BR_CVM_024171" and n["end"] == "2023-12-31")
    out = stocks(card, debt_by_note={**key, "notes": [{**note, "company_id": "C", "start": "2023-01-01", "end": END}]})
    assert (out["debt_short"].value, out["debt_long"].value) == (950_000_000, 1_012_000_000)
    marked = {name for name, cell in out.items() if key["version"] in str(cell.calculation)}
    assert {"debt_long", "gross_debt_reported", "net_debt", "invested_capital"} <= marked <= set(rule["variaveis"])


def test_da_conta_mista_entra_so_o_valor_que_a_nota_separa():
    lines = [line("BPP", "2.01.05.02", 900), line("BPP", "2.01.05.02.07", 800, "Operação com cartão de crédito"), line("BPP", "2.02.02.02", 300), line("BPP", "2.02.02.02.03", 300, "Operação com cartão de crédito")]
    read = lambda amounts: stocks(lines, debt_by_note={**READ, "notes": [{**READ["notes"][0], "name": "cartao de credito", "amounts": amounts}]})
    assert [read({"short": "114", "long": "250"})[f"debt_{t}"].value for t in ("short", "long")] == [114, 250]
    assert [read({"long": "250"})[f"debt_{t}"].value for t in ("short", "long")] == [0, 250]
    assert read({"short": "801"})["debt_short"].value == 0  # não cabe na conta
    # o valor da nota é um só: com duas contas do mesmo nome no prazo, não se sabe de qual é, e nada entra
    lines.append(line("BPP", "2.01.05.02.08", 90, "Cartão de crédito a repassar"))
    assert [read({"short": "114", "long": "250"})[f"debt_{t}"].value for t in ("short", "long")] == [0, 250]


def test_a_mesma_conta_nao_soma_pelo_nome_e_pela_nota():
    lines = [line("BPP", "2.01.05.02", 900), line("BPP", "2.01.05.02.05", 500, "Empréstimos"), line("BPP", "2.01.05.02.05.01", 200, "Cessão de Recebíveis"), line("BPP", "2.01.05.02.06", 100, "Cessão de Recebíveis")]
    assert stocks(lines, debt_in_other_obligations=OTHER, debt_by_note=READ)["debt_short"].value == 600
    # a conta que repete um valor já dentro da dívida não soma de novo
    inside = [line("BPP", "2.01.04", 100, "emprestimos"), line("BPP", "2.01.04.01", 100, "Cessão de Recebíveis"), line("BPP", "2.01.05.02", 900), line("BPP", "2.01.05.02.06", 100, "Cessão de Recebíveis")]
    assert stocks(inside, debt_by_note=READ)["debt_short"].value == 100


def test_o_risco_sacado_fica_fora_da_divida_em_coluna_propria():
    policy = {**POLICY, "words": ["risco +sacado", "forfait"], "exclude_words": ["^fornecedores e "]}
    lines = [line("BPP", "2.01.02.01.02", 300, "Fornecedores - Risco Sacado"), line("BPP", "2.01.05.02.04", 40, "Forfait"), line("BPP", "2.01.04.01", 70, "Risco sacado"), line("BPP", "2.01.02.01.03", 9, "Fornecedores e operações de risco sacado")]
    out = stocks(lines, supplier_finance=policy)
    assert out["supplier_finance_short"].value == 340 and out["debt_short"].value == 0 and out["gross_debt_reported"].value == 0
    # sem conta com esse nome o valor é ausente, com causa, e não zero
    assert out["supplier_finance_long"].value is None and out["supplier_finance_long"].formula == "supplier_finance_not_shown_in_balance"
    assert "supplier_finance_short" not in stocks(lines)
    # a conta que existe e só aparece zerada tem outra causa
    zeroed = stocks([line("BPP", "2.01.02", 900), line("BPP", "2.01.02.01.02", 0, "Fornecedores - Risco Sacado")], supplier_finance=policy)["supplier_finance_short"]
    assert zeroed.value is None and zeroed.formula == "supplier_finance_shown_as_zero"


LATEST = {"enabled": True, "version": "t", "source": "t", "components": ["lease_outside"], "related": {"lease_outside": "arrendament"}}


def leases(lines, on=True, restated=False, stocks=None, inside=0):
    """O arrendamento fora da dívida, achado pelo nome, com um documento por data de referência em ``lines`` (o segundo traz END como comparativo)."""
    debt = [line("BPP", "2.01.04", 100, "emprestimos", ref=r) for r in sorted({x["reference_date"] for x in lines})]
    for r in debt + lines:
        r["canonical_id"] = f"{r['document_key']}|{r['account_code']}"
    rule = lambda **kw: dict(kind="stock", statements=["BPP"], source="s", nonnegative=True, sum_disjoint=True, **kw)
    dictionary = dict(components={"lease_outside": rule(names=["Arrendamento"], code=None, prefix="2.", exclude_prefixes=["2.01.04", "2.02.01"])},
                      **({"latest_document_lines": LATEST} if on else {}))
    documents = docs(debt + lines)
    observation = max(documents, key=lambda d: d["reference_date"]) | ({"vintage_mode": "latest_known"} if restated else {})
    if stocks:
        fixed = lambda code: dict(kind="stock", statements=["BPP"], source="s", names=["emprestimos"], code=code)
        dictionary["components"] |= {n: fixed(f"x.{n}") for n in ("debt_long", "lease_inside_short", "lease_inside_long", "cash", "equity", "loans_short", "loans_long", "debentures_short", "debentures_long")}
        dictionary["components"]["debt_short"] = fixed("2.01.04")
        calculator = AdvancedIndicators(KnowledgeQuarters(debt + lines, documents, observation), dictionary | stocks)
        component = calculator.component
        fixed_cell = lambda name: Cell(Decimal(inside if name == "lease_inside_long" else 0), signatures=component("debt_short", END).signatures)
        calculator.component = lambda name, end, *a, **k: component(name, end) if name in ("debt_short", "lease_outside") else fixed_cell(name)
        return calculator.stocks(END)
    return AdvancedIndicators(KnowledgeQuarters(debt + lines, documents, observation), dictionary).component("lease_outside", END)


@pytest.mark.parametrize("restated", [False, True])
def test_a_linha_que_mudou_de_codigo_entre_documentos_conta_uma_vez(restated):
    old = [line("BPP", "2.01.05.02.09", 10, "Arrendamento", ref=END), line("BPP", "2.02.02.02.09", 90, "Arrendamento", ref=END)]
    new = [line("BPP", "2.01.05.02.10", 10, "Arrendamento", ref="2024-12-31"), line("BPP", "2.02.02.02.14", 90, "Arrendamento", ref="2024-12-31"),
           line("BPP", "2.01.05.02.09", 7, "Debêntures", ref="2024-12-31")]
    assert leases(old + new[:2], on=False, restated=restated).value == 200  # a leitura de antes: 10 + 10 + 90 + 90
    out = leases(old + new, restated=restated)
    assert out.value == 100 and out.calculation["latest_document_lines"] == {"version": "t", "superseded_codes": ["2.01.05.02.09", "2.02.02.02.09"]}


def test_sem_mudanca_de_codigo_a_leitura_nao_muda_nem_leva_a_marca():
    both = [line("BPP", "2.02.02.02.09", 90, "Arrendamento", ref=r) for r in (END, "2024-12-31")]
    out = leases(both)
    assert out.value == 90 == leases(both, on=False).value and "latest_document_lines" not in out.calculation


def test_a_linha_que_o_documento_mais_recente_nao_traz_so_sai_quando_o_arrendamento_foi_para_a_divida():
    absence = {"enabled": True, "version": "t", "hypothesis": "zero", "statements": ["BPP"], "prefix": "2.", "exclude_prefixes": ["2.01.04", "2.02.01"], "pattern": "arrendament"}
    old = [line("BPP", code, 90, "Arrendamento", ref=ref) for code, ref in (("2.02.02.02.09", END), ("2.02.02.02.11", "2024-03-31"))]
    renamed, gone = (line("BPP", "2.02.02.02.10", 90, name, ref="2024-12-31") for name in ("Arrendamentos diversos", "Provisões"))
    assert leases(old + [renamed]).value == 90  # um documento só, o mais recente com a linha; antes, 180
    dictionary = dict(restricted_cash_words=["restrito"], principal_debt_variant="with_leases", lease_outside_absence=absence)
    assert leases(old + [renamed], stocks=dictionary)["lease_outside"].value == 90
    assert leases(old + [gone], stocks=dictionary)["lease_outside"].value == 90  # some do balanço, e o documento antigo prova que existe
    out = leases(old + [gone], stocks=dictionary, inside=90)["lease_outside"]
    assert out.value == 0 and out.calculation["latest_document_lines"]["superseded_codes"] == ["2.02.02.02.11"]
    assert leases(old + [gone], on=False, stocks=dictionary)["lease_outside"].value == 180


def test_a_parcela_que_o_documento_novo_mostra_dentro_da_divida_nao_conta_tambem_fora():
    """O documento novo ainda traz a de longo prazo fora; a de curto prazo passou para dentro da dívida, com o mesmo valor (025470)."""
    old = [line("BPP", "2.01.05.02.05", 7, "Arrendamento", ref=END), line("BPP", "2.02.02.02.09", 90, "Arrendamento", ref=END)]
    new = line("BPP", "2.02.02.02.09", 90, "Arrendamento", ref="2024-12-31")
    inside = lambda value, code="2.01.04.03": line("BPP", code, value, "Arrendamento financeiro", ref="2024-12-31")
    out = leases([*old, new, inside(7)])
    assert out.value == 90 and out.calculation["latest_document_lines"]["superseded_codes"] == ["2.01.05.02.05"]
    assert leases([*old, new, inside(8)]).value == leases([*old, new, inside(7, "2.02.01.03")]).value == 97  # outro valor ou outro prazo: fica


def test_a_linha_antiga_que_fica_nao_depende_das_outras_contas_do_cache():
    """No documento novo o código antigo já é de outra conta; com ou sem essa conta no cache, vale a linha do documento que a traz (000701)."""
    old = [line("BPP", "2.01.05.02.05", 7, "Arrendamento", ref=END), line("BPP", "2.02.02.02.09", 90, "Arrendamento", ref=END)]
    new, other = line("BPP", "2.02.02.02.09", 90, "Arrendamento", ref="2024-12-31"), line("BPP", "2.01.05.02.05", 500, "Dividendos", ref="2024-12-31")
    assert leases([*old, new]).value == leases([*old, new, other]).value == 97
    renamed = line("BPP", "2.01.05.02.05", 7, "Arrendamentos e serviços", ref="2024-12-31")
    assert leases([*old, new, renamed]).reasons >= {"account_definition_not_verified"}  # nome parecido que ninguém aprovou: segue sem definição
    assert leases([*old, other]).value == 97  # e quando o documento novo não traz linha nenhuma de arrendamento (024112, 017973)


def test_na_visao_da_epoca_a_propria_data_le_so_o_proprio_documento():
    """O ITR seguinte entregue no mesmo dia (026026, 28/06/2021) não tira a linha do documento da observação."""
    same_day = "2024-06-28"
    own, following = (line("BPP", code, 90, "Arrendamento", ref=ref, receipt=same_day) for code, ref in (("2.01.05.02.05", END), ("2.01.05.02.06", "2024-03-31")))
    debt = [line("BPP", "2.01.04", 100, "emprestimos", ref=ref, receipt=same_day) for ref in (END, "2024-03-31")]
    rows = [own, following, *debt]
    for r in rows:
        r["canonical_id"] = f"{r['document_key']}|{r['account_code']}"
    rule = dict(kind="stock", statements=["BPP"], source="s", sum_disjoint=True, names=["Arrendamento"], code=None, prefix="2.")
    observation = next(d for d in docs(rows) if d["reference_date"] == END)
    cell = AdvancedIndicators(KnowledgeQuarters(rows, docs(rows), observation), dict(components={"lease_outside": rule}, latest_document_lines=LATEST)).component("lease_outside", END)
    assert cell.value == 90 and cell.origins == {own["canonical_id"]}


def test_a_chave_da_linha_repetida_da_rodada6_tem_a_marca_da_regra_de_publicacao():
    root = Path(__file__).resolve().parents[1]
    key = json.loads((root / "versionado/live/dicionario_rodada6.json").read_text("utf8"))["latest_document_lines"]
    config = json.loads((root / "config/fase_f/rodada6.json").read_text("utf8"))["f3_motor"]
    path = "versionado/live/regras_release/linha_documento_recente_20261224.json"
    assert key["enabled"] and key == config["chaves_do_dicionario_novo"]["latest_document_lines"] and path in config["regras_release_novas"]
    assert json.loads((root / path).read_text("utf8"))["marcas"] == [key["version"], *(proof["version"] for proof in key["lines_only_before"].values())]


def depreciation(rows, on=True, end="2023-03-31"):
    rule = dict(kind="flow", statements=["DFC_MI"], source="s", sum_disjoint=True, names=["Depreciação", "Exaustão", "Amortização"], code=None, prefix="6.01.01.")
    for r in rows:
        r.update(statement_type="DFC_MI", canonical_id=f"{r['document_key']}|{r['account_code']}|{r['end_date']}")
    policy = {"latest_document_lines": {**LATEST, "components": ["dda_dfc_candidate"]}} if on else {}
    documents = docs(rows)
    engine = KnowledgeQuarters(rows, documents, max(documents, key=lambda d: d["reference_date"]))
    return AdvancedIndicators(engine, dict(components={"dda_dfc_candidate": rule}, **policy)).component("dda_dfc_candidate", end)


def test_a_depreciacao_da_dfc_que_mudou_de_codigo_tambem_conta_uma_vez():
    first = lambda code, ref, end="2023-03-31": row(end, "2023-01-01", 10, ref=ref, account_code=code, account_name="Depreciação")
    both = [first("6.01.01.02", "2023-03-31"), first("6.01.01.05", "2024-03-31")]
    assert depreciation(both, on=False).value == 20
    out = depreciation(both)
    assert out.value == 10 and out.calculation["latest_document_lines"]["superseded_codes"] == ["6.01.01.02"]


@pytest.mark.parametrize("newer, value", [
    ([("6.01.01.02", 15, "Depreciação")], 31),  # 005770: o documento novo parou de mostrar a exaustão; ela fica
    ([("6.01.01.02", 15, "Depreciação"), ("6.01.01.07", 18, "Amortização")], 33),  # a linha nova sem par é a antiga reapresentada
    ([("6.01.01.02", 15, "Depreciação"), ("6.01.01.07", 16, "Amortização")], 31),  # mesmo valor com outro nome: a mesma linha
    ([("6.01.01.02", 31, "Depreciação")], 31),  # 016292: o documento novo juntou as duas linhas com o nome de uma delas
])
def test_a_linha_antiga_so_fica_quando_o_documento_novo_nao_a_traz(newer, value):
    read = lambda ref, lines: [row("2023-03-31", "2023-01-01", v, ref=ref, account_code=code, account_name=name) for code, v, name in lines]
    rows = read("2023-03-31", [("6.01.01.02", 15, "Depreciação"), ("6.01.01.03", 16, "Exaustão")]) + read("2024-03-31", newer)
    assert depreciation(rows).value == value


def test_o_codigo_antigo_do_fluxo_nao_sai_quando_o_novo_nao_fecha_o_trimestre():
    line_ = lambda code, ref, end, value: row(end, "2023-01-01", value, ref=ref, account_code=code, account_name="Depreciação")
    rows = [line_("6.01.01.02", "2023-03-31", "2023-03-31", 10), line_("6.01.01.02", "2023-06-30", "2023-06-30", 25), line_("6.01.01.05", "2024-06-30", "2023-06-30", 25)]
    out, before = (depreciation(rows, on, "2023-06-30") for on in (True, False))
    assert out.origins == before.origins and "latest_document_lines" not in out.calculation  # as duas ficam à vista, como antes


def test_o_trimestre_da_linha_juntada_so_no_acumulado_do_ano_tira_as_duas_linhas_do_anterior(monkeypatch):
    """020257, 12/2023: a DFP seguinte junta as duas linhas, e o acumulado de nove meses continua com as duas: 17.924 menos 10.473 e 2.321."""
    line_ = lambda code, ref, end, value, name: row(end, "2023-01-01", value, ref=ref, account_code=code, account_name=name)
    rows = [line_("6.01.01.03", ref, "2023-09-30", 10473, "Depreciação") for ref in ("2023-09-30", "2024-09-30")]
    rows += [line_("6.01.01.19", "2023-09-30", "2023-09-30", 2321, "Amortização"), line_("6.01.01.18", "2024-09-30", "2023-09-30", 2321, "Amortização")]
    rows += [line_("6.01.01.03", "2023-12-31", "2023-12-31", 15248, "Depreciação"), line_("6.01.01.19", "2023-12-31", "2023-12-31", 2676, "Amortização")]
    rows += [line_("6.01.01.03", "2024-12-31", "2023-12-31", 17924, "Depreciação")]
    monkeypatch.setattr(KnowledgeQuarters, "check_basis", lambda self, mapping, cells, derived: derived)  # as linhas de prova da base contábil não estão aqui
    out = depreciation(rows, end="2023-12-31")
    assert out.value == 5130 and out.calculation["latest_document_lines"]["superseded_codes"] == ["6.01.01.19"]


LOST = {"6.01.01.03": "Depreciação", "6.01.01.19": "Amortização"}

WITNESSED = dict(
    components={"dda_dfc_candidate": dict(kind="flow", statements=["DFC_MI"], source="s", sum_disjoint=True, names=list(LOST.values()), code=None, prefix="6.01.01."),
                "dda_dva": dict(kind="flow", statements=["DVA"], source="s", names=["Depreciação, Amortização e Exaustão"], code="7.04.01", prefix=None)},
    latest_document_lines={**LATEST, "components": ["dda_dfc_candidate"], "lines_only_before": {"dda_dfc_candidate": {"version": "t2", "component": "dda_dva", "tolerance_relative": "0.01"}}})


def with_witness(rows, dva, end, monkeypatch, on=True):
    """A D&A da DFC com a prova da DVA ligada; ``dva`` é a lista de acumulados (fim, valor) ou None."""
    monkeypatch.setattr(KnowledgeQuarters, "check_basis", lambda self, mapping, cells, derived: derived)
    rows = [row(stop, f"{stop[:4]}-01-01", value, ref=stop, account_code=code, account_name=LOST[code]) for stop, code, value in rows]
    for r in rows:
        r.update(statement_type="DFC_MI", canonical_id=f"{r['document_key']}|{r['account_code']}|{r['end_date']}")
    proof = [row(stop, f"{stop[:4]}-01-01", value, ref=stop, account_code="7.04.01", account_name="Depreciação, Amortização e Exaustão") for stop, value in dva]
    for r in proof:
        r.update(statement_type="DVA", canonical_id=f"{r['document_key']}|DVA|{r['end_date']}")
    rows += proof
    documents = docs(rows)
    engine = KnowledgeQuarters(rows, documents, next(d for d in documents if d["reference_date"] == end))
    dictionary = WITNESSED if on else {**WITNESSED, "latest_document_lines": {k: v for k, v in WITNESSED["latest_document_lines"].items() if k != "lines_only_before"}}
    indicators = AdvancedIndicators(engine, dictionary)
    return lambda ttm=False: indicators.component("dda_dfc_candidate", end, ttm)


@pytest.mark.parametrize("nine, year, value, selected", [
    (300, 400, 100, "whole_accumulations"),  # 023248: o ano juntou as duas linhas; a perdida tem de sair do trimestre
    (300, 520, 220, "by_code"),  # a companhia só parou de mostrar a linha: a conta por código já é o trimestre
    (300, 400.5, 100, "whole_accumulations"),  # 0,5% da DVA: vale a mais próxima, no limite de 1%
    (300, 900, None, None),  # 005770: nenhuma das duas contas bate com a DVA
])
def test_a_linha_que_so_existe_no_acumulado_anterior_sai_do_trimestre_com_prova(monkeypatch, nine, year, value, selected):
    rows = [("2023-09-30", "6.01.01.03", 180), ("2023-09-30", "6.01.01.19", 120), ("2023-12-31", "6.01.01.03", 400)]
    dva = [("2023-09-30", nine), ("2023-12-31", year)]
    assert with_witness(rows, dva, "2023-12-31", monkeypatch, on=False)().value == 220
    out = with_witness(rows, dva, "2023-12-31", monkeypatch)()
    assert out.value == value and out.calculation["lines_only_before"]["selected"] == selected
    assert value is not None or out.reasons >= {"line_only_in_another_accumulation_without_proof", "known_DVA_DFC_scope_divergence"}
    without = with_witness(rows, [], "2023-12-31", monkeypatch)()
    assert without.value is None and "known_DVA_DFC_scope_divergence" not in without.reasons and without.calculation["lines_only_before"]["proof"] is None


def test_os_doze_meses_trazem_a_linha_que_o_ano_anterior_tinha_e_o_acumulado_nao(monkeypatch):
    """018465, 06/2023: a linha do ano anterior soma, e a do acumulado do ano anterior sai."""
    rows = [("2022-06-30", "6.01.01.03", 50), ("2022-06-30", "6.01.01.19", 20), ("2022-12-31", "6.01.01.03", 110), ("2022-12-31", "6.01.01.19", 45), ("2023-06-30", "6.01.01.03", 80)]
    dva = [("2022-06-30", 70), ("2022-12-31", 155), ("2023-06-30", 80)]
    assert with_witness(rows, dva, "2023-06-30", monkeypatch, on=False)(ttm=True).value == 140
    out = with_witness(rows, dva, "2023-06-30", monkeypatch)(ttm=True)
    assert out.value == 165 and out.calculation["lines_only_before"]["selected"] == "whole_accumulations"


def test_sem_linha_perdida_a_prova_nao_e_consultada(monkeypatch):
    rows = [("2023-09-30", "6.01.01.03", 180), ("2023-09-30", "6.01.01.19", 120), ("2023-12-31", "6.01.01.03", 230), ("2023-12-31", "6.01.01.19", 170)]
    out = with_witness(rows, [], "2023-12-31", monkeypatch)()
    assert out.value == 100 and "lines_only_before" not in out.calculation


def test_a_linha_que_mudou_de_codigo_no_acumulado_anterior_nao_sai_duas_vezes(monkeypatch):
    """022365, 06/2014: o ITR seguinte traz março em outro código e com valor novo; o trimestre é a diferença dos dois acumulados inteiros."""
    monkeypatch.setattr(KnowledgeQuarters, "check_basis", lambda self, mapping, cells, derived: derived)
    line_ = lambda code, ref, end, value: row(end, "2014-01-01", value, ref=ref, account_code=code, account_name="Depreciação") | {"statement_type": "DFC_MI"}
    rows = [line_("6.01.01.02", "2014-03-31", "2014-03-31", 28961), line_("6.01.01.03", "2015-03-31", "2014-03-31", 30617)]
    rows += [line_("6.01.01.02", "2014-06-30", "2014-06-30", 58050), line_("6.01.01.02", "2015-06-30", "2014-06-30", 60888)]
    dva = [row(end, "2014-01-01", value, ref="2015-06-30", account_code="7.04.01", account_name="Depreciação, Amortização e Exaustão") | {"statement_type": "DVA"}
           for end, value in (("2014-03-31", 30617), ("2014-06-30", 60831))]
    for r in rows + dva:
        r["canonical_id"] = f"{r['document_key']}|{r['account_code']}|{r['end_date']}"
    documents = docs(rows + dva)
    engine = KnowledgeQuarters(rows + dva, documents, max(documents, key=lambda d: d["reference_date"]))
    out = AdvancedIndicators(engine, WITNESSED).component("dda_dfc_candidate", "2014-06-30")
    assert out.value == 30271 and out.calculation["lines_only_before"]["selected"] == "whole_accumulations"


def investment(monkeypatch, at, ttm=True, **read):
    """002429: a aplicação em propriedade de 2015 só existe na DFP; ``read`` troca o alcance da leitura dos documentos."""
    monkeypatch.setattr(KnowledgeQuarters, "check_basis", lambda self, mapping, cells, derived: derived)
    names = {"6.02.02": "Aquisição de ativo biológico", "6.02.11": "Aplicações em propriedade para investimento"}
    values = [("2015-03-31", "6.02.02", -1070), ("2015-12-31", "6.02.02", -6509), ("2015-12-31", "6.02.11", -10404), ("2016-03-31", "6.02.02", -1833)]
    rows = [row(stop, f"{stop[:4]}-01-01", value, ref=stop, account_code=code, account_name=names[code]) | {"statement_type": "DFC_MI"} for stop, code, value in values]
    for r in rows:
        r["canonical_id"] = f"{r['document_key']}|{r['account_code']}|{r['end_date']}"
    proof = {"company_id": "C", "window": "ttm", "start": "2016-03-31", "end": "2016-09-30", "source": "ITR 03/2016"} | read
    rule = dict(kind="flow", statements=["DFC_MI"], source="s", sum_disjoint=True, names=list(names.values()), code=None, prefix="6.02.", sign=-1)
    policy = {**LATEST, "components": ["capex_extended_items"], "lines_only_before": {"capex_extended_items": {"version": "t3", "documents": [proof]}}}
    documents = docs(rows)
    engine = KnowledgeQuarters(rows, documents, next(d for d in documents if d["reference_date"] == at))
    return AdvancedIndicators(engine, dict(components={"capex_extended_items": rule}, latest_document_lines=policy)).component("capex_extended_items", at, ttm)


def test_a_linha_que_o_documento_lido_prova_zero_entra_nos_doze_meses(monkeypatch):
    out = investment(monkeypatch, "2016-03-31")
    assert out.value == 1833 + 6509 + 10404 - 1070
    assert out.calculation["lines_only_before"] == {"version": "t3", "documents": ["ITR 03/2016"], "selected": "whole_accumulations", "codes": ["6.02.11"],
                                                    "by_code": "7272", "whole_accumulations": "17676"}


@pytest.mark.parametrize("read", [{"company_id": "OUTRA"}, {"window": "quarter"}, {"start": "2016-06-30"}, {"end": "2015-12-31"}])
def test_a_prova_do_documento_so_vale_na_companhia_na_janela_e_nas_datas_lidas(monkeypatch, read):
    out = investment(monkeypatch, "2016-03-31", **read)
    assert out.value == 7272 and "lines_only_before" not in out.calculation


def test_as_duas_contas_quase_iguais_dispensam_a_prova(monkeypatch):
    rows = [("2023-09-30", "6.01.01.03", 180000), ("2023-09-30", "6.01.01.19", 100), ("2023-12-31", "6.01.01.03", 240000)]
    out = with_witness(rows, [], "2023-12-31", monkeypatch)()
    assert out.value == 60000 and "lines_only_before" not in out.calculation


def test_o_codigo_que_no_acumulado_anterior_e_de_outra_conta_nao_entra_na_conta(monkeypatch):
    """022357, 06/2019: em março o código antigo da linha era de outra conta; ele não esvazia o trimestre."""
    monkeypatch.setattr(KnowledgeQuarters, "check_basis", lambda self, mapping, cells, derived: derived)
    line_ = lambda code, ref, end, value, name="Depreciação": row(end, "2019-01-01", value, ref=ref, account_code=code, account_name=name)
    rows = [line_("6.01.01.02", ref, "2019-03-31", 22) for ref in ("2019-03-31", "2020-03-31")] + [line_("6.01.01.05", "2019-03-31", "2019-03-31", 9, "Juros")]
    rows += [line_("6.01.01.05", "2019-06-30", "2019-06-30", 165), line_("6.01.01.02", "2020-06-30", "2019-06-30", 76)]
    assert depreciation(rows, end="2019-06-30").value == 54
