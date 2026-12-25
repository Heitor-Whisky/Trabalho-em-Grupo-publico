"""As regras SIGN_FLIP_ de regras_curadas.json (versionado/audits/sinal_trocado_20261224)."""
import importlib.util
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/sinal_trocado_20261224"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_sinal", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador):
    vazias = {c["documento"] for c in gerador.ler("contraditas_pela_dva.csv")}
    gravadas = [r for r in json.loads(gerador.REGRAS.read_text("utf8"))["rules"] if gerador.e_daqui(r, vazias)]
    assert gravadas == gerador.regras() + gerador.regras_de_vazio() + gerador.regras_de_vazio_pela_dva() and len({r["match"]["canonical_id"] for r in gravadas}) == len(gravadas) > 0


def test_a_demonstracao_corrigida_fecha_em_todas_as_somas(gerador):
    novo = {r["match"]["canonical_id"]: Decimal(r["corrected_value"]) for r in gerador.regras()}
    janelas = defaultdict(dict)
    for r in gerador.ler("linhas.csv"):
        if r["statement_type"] == "DRE" and not r["account_code"].startswith("3.11."):
            janelas[tuple(r[k] for k in ("document_id", "consolidated", "start_date", "end_date"))][r["account_code"]] = novo.get(r["canonical_id"], Decimal(r["analytic_value"]))
    inteiras = {chave: v for chave, v in janelas.items() if "3.11" in v}  # as outras trazem uma conta só, do acumulado que confirma a soma das partes
    assert len(inteiras) >= len(gerador.ler("casos.csv"))
    for chave, v in inteiras.items():
        for total, partes in {"3.03": ("3.01", "3.02"), "3.05": ("3.03", "3.04"), "3.07": ("3.05", "3.06"), "3.09": ("3.07", "3.08"), "3.11": ("3.09", "3.10")}.items():
            assert v.get(total, 0) == sum(v.get(p, 0) for p in partes), (chave, total)
        for conta in v:
            filhas = [x for c, x in v.items() if c.rpartition(".")[0] == conta]
            assert not filhas or conta in gerador.TOTAIS or v[conta] == sum(filhas), (chave, conta)


def test_sem_a_prova_o_gerador_para(gerador):
    linhas = gerador.ler("linhas.csv")
    caso = next(c for c in gerador.ler("casos.csv") if c["documento"] == "145381")
    dre = [r for r in gerador.janela(linhas, caso["documento"], caso["consolidado"], caso["inicio"], caso["fim"]) if r["statement_type"] == "DRE"]
    muda, tudo = gerador.corrigida(dre, caso["conta"])
    assert muda["3.11"] == Decimal("-32922000") and "'Lucro Líquido do Exercício'" in gerador.provar(caso, linhas, tudo)[0]
    with pytest.raises(SystemExit, match="a correção dá"):
        gerador.provar(caso, linhas, tudo | {"3.11": Decimal("292762000")})
    with pytest.raises(SystemExit, match="não está positiva"):
        gerador.corrigida(dre, "3.02")


def test_a_soma_das_partes_so_prova_com_a_conta_confirmada_em_outro_numero(gerador):
    linhas = gerador.ler("linhas.csv")
    caso = next(c for c in gerador.ler("casos.csv") if c["documento"] == "160968")
    dre = [r for r in gerador.janela(linhas, caso["documento"], caso["consolidado"], caso["inicio"], caso["fim"]) if r["statement_type"] == "DRE"]
    tudo = gerador.corrigida(dre, caso["conta"], espelhado=True)[1]
    assert tudo["3.11"] == Decimal("-28940000") and "R$ 6662 mil" in gerador.provar_pelas_partes(caso, linhas, tudo)[0]
    with pytest.raises(SystemExit, match="as partes do lucro somam"):
        gerador.provar_pelas_partes(caso, linhas, tudo | {"3.11": Decimal("-42264000")})
    with pytest.raises(SystemExit, match="o acumulado do ano"):
        gerador.provar_pelas_partes(caso, linhas, tudo | {"3.04.06": Decimal("-6662000")})
    anual = next(c for c in gerador.ler("casos.csv") if c["documento"] == "146202")
    dfp = gerador.corrigida([r for r in gerador.janela(linhas, "146202", "True", anual["inicio"], anual["fim"]) if r["statement_type"] == "DRE"], anual["conta"], espelhado=True)[1]
    assert gerador.provar_pelas_partes(anual, linhas, dfp)[1] == "2025-04-04"  # os quadros são do próprio documento, não da DFP seguinte
    with pytest.raises(SystemExit, match="os outros quadros"):
        gerador.provar_pelas_partes(anual, [r for r in linhas if r["account_code"] != "7.08.04"], dfp)
    fluxo = dre[0] | {"statement_type": "DFC_MI", "account_code": "6.01.01.01", "analytic_value": "1000000"}
    with pytest.raises(SystemExit, match="o fluxo de caixa desmente"):
        gerador.provar_pelas_partes(caso, [*linhas, fluxo], tudo)


def test_a_demonstracao_desmentida_so_fica_vazia_se_o_fluxo_de_caixa_a_desmente(gerador, monkeypatch):
    regras = gerador.regras_de_vazio()
    assert {(r["match"]["document_id"], r["match"]["start_date"]) for r in regras} == {("153389", "2025-01-01"), ("153389", "2025-07-01")}
    assert {r["action"] for r in regras} == {"restrict"} and not {r["match"]["canonical_id"] for r in regras} & {r["match"]["canonical_id"] for r in gerador.regras()}
    ler = gerador.ler
    certas = [r | {"analytic_value": "-290538"} if r["document_id"] == "153389" and r["account_code"] == "3.11" else r for r in ler("linhas.csv")]
    monkeypatch.setattr(gerador, "ler", lambda nome: certas if nome == "linhas.csv" else ler(nome))
    with pytest.raises(SystemExit, match="confirma o lucro"):
        gerador.regras_de_vazio()


def test_a_soma_das_partes_pelo_valor_adicionado_corrige_tambem_a_parte_trocada(gerador):
    linhas = gerador.ler("linhas.csv")
    caso = next(c for c in gerador.ler("casos.csv") if c["prova_contas"] == "valor_adicionado")
    dre = [r for r in gerador.janela(linhas, caso["documento"], caso["consolidado"], caso["inicio"], caso["fim"]) if r["statement_type"] == "DRE"]
    tudo = gerador.corrigida(dre, caso["conta"])[1]
    assert tudo["3.11"] == Decimal("-4414101000")
    assert gerador.provar_pelo_valor_adicionado(caso, linhas, tudo)[1:] == ("2026-03-31", {"3.11.01": Decimal("-4312258000")})
    with pytest.raises(SystemExit, match="a DVA traz lucro"):
        gerador.provar_pelo_valor_adicionado(caso, linhas, tudo | {"3.11": Decimal("-4343371000")})
    with pytest.raises(SystemExit, match="não são as da DVA"):
        gerador.provar_pelo_valor_adicionado(caso, [r | {"analytic_value": "1000000"} if r["account_code"] == "3.11.02" else r for r in linhas], tudo)
    with pytest.raises(SystemExit, match="faltam as linhas"):
        gerador.provar_pelo_valor_adicionado(caso, [r for r in linhas if r["account_code"] != "7.08.04.03"], tudo)


def test_a_dva_desmente_so_o_que_a_conta_trocada_alcanca(gerador, monkeypatch):
    regras, ler = gerador.regras_de_vazio_pela_dva(), gerador.ler
    contas = {d: {r["match"]["account_code"] for r in regras if r["match"]["document_id"] == d} for d in ("151454", "160871", "157567")}
    lucro = {"3.06", "3.06.02", "3.07", "3.09", "3.11", "3.11.01", "3.11.02"}
    assert contas == {"151454": lucro, "160871": lucro, "157567": lucro | {"3.04", "3.04.05", "3.05"}} and {r["action"] for r in regras} == {"restrict"}
    for valor, texto in (("1937473000", "a DVA confirma"), ("-1968485000", "a correção tem prova")):
        trocadas = [r | {"analytic_value": valor} if r["document_id"] == "151454" and r["account_code"] == "7.08.04" else r for r in ler("linhas.csv")]
        monkeypatch.setattr(gerador, "ler", lambda nome, trocadas=trocadas: trocadas if nome == "linhas.csv" else ler(nome))
        with pytest.raises(SystemExit, match=texto):
            gerador.regras_de_vazio_pela_dva()
