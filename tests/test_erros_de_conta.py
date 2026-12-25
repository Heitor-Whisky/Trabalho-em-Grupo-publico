"""As regras STATEMENT_PROOF_ de regras_curadas.json (versionado/audits/erros_de_conta_20261224)."""
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/erros_de_conta_20261224"


@pytest.fixture(scope="module")
def gerador():
    spec = importlib.util.spec_from_file_location("gerar_regras_erros", PASTA / "gerar_regras.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def tratadas(gerador):
    """As linhas da demonstração do resultado e do fluxo de caixa depois dos controles do motor, com a política da v17 e as regras: {canonical_id: linha}."""
    politica = json.loads((ROOT / "versionado/audits/v17_20261030/policy_B_v17.json").read_text("utf8"))
    politica |= json.loads((ROOT / "versionado/live/politica_controles_provas.json").read_text("utf8"))["provas"][0]["para"]
    linhas = [r | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True", "equity_column": None, "analytic_value": Decimal(r["analytic_value"]),
                   "value_original_canonical": Decimal(r["analytic_value"]) / (1000 if r["scale"] == "MIL" else 1), "document_type": "ITR", "reference_date": r["end_date"]}
              for r in gerador.ler("linhas.csv") if r["statement_type"] not in ("DMPL", "DVA")]
    contas = AccountingControls({"rules": gerador.regras()}, politica).transform(pl.DataFrame(linhas, infer_schema_length=None))["accounts"]
    return {r["canonical_id"]: r for r in contas.to_dicts()}


def test_as_regras_gravadas_sao_as_que_saem_das_linhas(gerador):
    gravadas = [r for r in json.loads(gerador.REGRAS.read_text("utf8"))["rules"] if r["rule_id"].startswith(gerador.PREFIXO)]
    assert gravadas == gerador.regras() and len(gravadas) > 0


def test_o_valor_provado_passa_pelos_controles_do_motor(gerador, tratadas):
    """Corrigir só o lucro abriria uma divergência com as contas acima dele, e o motor esvaziaria o valor certo."""
    linhas = gerador.ler("linhas.csv")
    casos = [(c, "3.11", Decimal(c["lucro_certo"])) for c in gerador.ler("casos_lucro.csv") if c["forma"] not in ("", "lucro_de_outro_periodo")]
    casos += [(c, "3.01", None) for c in gerador.ler("casos_receita.csv")] + [(c, "6.01", None) for c in gerador.ler("casos_caixa.csv")]
    certos = {r["match"]["canonical_id"]: Decimal(r["corrected_value"]) for r in gerador.regras() if r["action"] == "correct"}
    for caso, conta, valor in casos:
        r = next(r for r in gerador.janela(linhas, caso) if r["account_code"] == conta and r["statement_type"][:3] in ("DRE", "DFC"))
        assert certos[r["canonical_id"]] == (valor if valor is not None else certos[r["canonical_id"]])
        assert tratadas[r["canonical_id"]]["quality_status"] == "available" and Decimal(str(tratadas[r["canonical_id"]]["analytic_value"])) == certos[r["canonical_id"]], caso


def test_toda_regra_encontra_a_linha_dela(gerador, tratadas):
    for r in gerador.regras():
        linha, posterior = tratadas[r["match"]["canonical_id"]], r["evidence_available_date"]
        assert linha["applied_rule_ids"] == [r["rule_id"]] and posterior >= next(x["filing_date"] for x in [linha])
        assert linha["quality_status"] == ("documentary_restriction" if r["action"] == "restrict" else "available"), r["rule_id"]


def test_so_a_conta_acima_do_lucro_espera_documento_posterior(gerador):
    entregue = {r["document_id"]: r["filing_date"] for r in gerador.ler("linhas.csv")}
    adiadas = {r["match"]["account_code"] for r in gerador.regras() if r["evidence_available_date"] > entregue[r["match"]["document_id"]]}
    assert adiadas == {"3.02", "3.03", "3.05"}


def test_sem_a_prova_o_gerador_para(gerador):
    linhas, vizinhos = gerador.ler("linhas.csv"), gerador.ler("vizinhos.csv")
    casos = {(c["documento"], c["coluna"]): c for c in gerador.ler("casos_lucro.csv")}
    login = casos["114707", "do próprio período"]
    assert {(c, a) for c, a, *_ in gerador.corrigir_lucro(login, linhas, vizinhos)[2]} >= {("3.11", "correct"), ("3.07", "restrict"), ("3.05", "correct")}
    with pytest.raises(SystemExit, match="quadro traz o lucro"):
        gerador.corrigir_lucro(login | {"lucro_certo": "50000000"}, linhas, vizinhos)
    with pytest.raises(SystemExit, match="antes dos impostos"):
        gerador.corrigir_lucro(login | {"forma": "antes_dos_impostos"}, linhas, vizinhos)
    helbor = casos["92138", "do próprio período"]
    with pytest.raises(SystemExit, match="não explica a diferença"):
        gerador.corrigir_lucro(helbor | {"conta": "3.10.01"}, linhas, vizinhos)
    receita = gerador.ler("casos_receita.csv")[0]
    with pytest.raises(SystemExit, match="não é um custo"):
        gerador.corrigir_receita(receita | {"conta": "3.01.01"}, linhas)
    caixa = gerador.ler("casos_caixa.csv")[0]
    with pytest.raises(SystemExit, match="não fecha a variação"):
        gerador.corrigir_caixa(caixa, [r | {"analytic_value": "0"} if r["account_code"] == "6.02" else r for r in linhas])


def test_o_lucro_de_outro_periodo_fica_vazio(gerador):
    linhas, vizinhos, lidas = gerador.ler("linhas.csv"), gerador.ler("vizinhos.csv"), gerador.ler("repeticoes.csv")
    casos = [c for c in gerador.ler("casos_lucro.csv") if c["forma"] == "lucro_de_outro_periodo"]
    assert {c["documento"] for c in casos} == {"8744", "50964"}
    for caso in casos:
        mudancas = gerador.corrigir_lucro(caso, linhas, vizinhos)[2]
        assert {a for _, a, *_ in mudancas} == {"restrict"} and "3.05" not in {c for c, *_ in mudancas} and "3.11" in {c for c, *_ in mudancas}
        with pytest.raises(SystemExit, match="repete o de outra janela"):
            gerador.conferir_repeticoes([caso | {"forma": "conta_sem_prova"}], linhas, vizinhos, lidas)
    with pytest.raises(SystemExit, match="repete o de outra janela"):
        gerador.conferir_repeticoes(gerador.ler("casos_lucro.csv"), linhas, vizinhos, [])


def test_o_acumulado_do_trimestre_anterior_nao_e_prova(gerador):
    """CCX 09/2011: os outros quadros ficaram no semestre, e a demonstração do resultado fecha com ele mais o trimestre."""
    caso, anteriores = next(c for c in gerador.ler("casos_lucro.csv") if c["documento"] == "12721"), gerador.ler("acumulado_anterior.csv")
    assert not caso["forma"] and not [r for r in gerador.regras() if r["match"]["document_id"] == "12721"]
    with pytest.raises(SystemExit, match="vale a publicada"):
        gerador.conferir_semestre_velho(caso, Decimal(caso["lucro_publicado"]), anteriores)


def test_o_periodo_reapresentado_fica_como_publicado(gerador):
    """Bombril 03/2016 no ITR 03/2017: só a demonstração do resultado foi atualizada, e o ITR 06/2017 a confirma."""
    caso = next(c for c in gerador.ler("casos_lucro.csv") if c["documento"] == "65799")
    assert not caso["forma"] and not [r for r in gerador.regras() if r["match"]["document_id"] == "65799"]
    with pytest.raises(SystemExit, match="vale a publicada"):
        gerador.conferir_reapresentacao(caso, Decimal(caso["lucro_publicado"]), gerador.ler("acumulado_seguinte.csv"))
