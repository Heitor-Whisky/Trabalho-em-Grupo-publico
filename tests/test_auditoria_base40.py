"""As conferências independentes da Base 4.0 (versionado/audits/auditoria_base40_20261224) acusam o defeito plantado nos recibos e nos casos conhecidos."""
import json
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/auditoria_base40_20261224"


@pytest.fixture
def modulos(monkeypatch):
    monkeypatch.syspath_prepend(str(PASTA))
    import casos_conhecidos
    import testar_conferencias

    yield casos_conhecidos, testar_conferencias
    for nome in ("casos_conhecidos", "testar_conferencias", "conferir_base", "conferir_recibos", "comparar_bases", "betas_e_quantidade", "comum"):
        sys.modules.pop(nome, None)


def test_cada_defeito_plantado_nos_recibos_reprova(modulos, tmp_path):
    if subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True).returncode:
        pytest.skip("sem git: a conferência da versão lê o commit")
    assert modulos[1].prova_recibos(Namespace(repositorio=str(ROOT), base=str(tmp_path)), tmp_path) == []


def test_casos_conhecidos(modulos):
    confere = modulos[0].confere
    assert confere({"teste": "igual", "valor": "2015-03-31"}, "2015-03-31T00:00:00") and not confere({"teste": "igual", "valor": "2015-03-31"}, "2014-12-31")
    assert confere({"teste": "vazio"}, float("nan")) and not confere({"teste": "vazio"}, 0.0)
    assert not confere({"teste": "igual", "valor": 10.0}, None)
    assert confere({"teste": "diferente_de", "valor": 10.0, "aceita_vazio": True}, None) and not confere({"teste": "diferente_de", "valor": 10.0}, 10.0)
    assert confere({"teste": "faixa", "valor": [6, 8]}, 7) and not confere({"teste": "faixa", "valor": [6, 8]}, 9)
    for caso in json.loads((PASTA / "casos_conhecidos.json").read_text("utf8"))["casos"]:
        assert caso["fonte"] and caso["tabela"] in ("base", "painel", "reapresentado")


def test_caso_ja_lido_so_volta_se_devia_ter_sumido(modulos, tmp_path):
    import comum
    import pandas as pd

    lidos = pd.DataFrame({"conferencia": "x", "company_id": ["A", "B"], "signal_date": "2015-03-31", "ticker": "", "na_4_0": ["fica", "some"], "leitura": ["motivo", "defeito"]})
    lidos.to_csv(tmp_path / "lidos.csv", index=False)
    r = comum.Relatorio(tmp_path, tmp_path / "lidos.csv")
    r.grava("x", "?", 3, pd.DataFrame({"company_id": ["A", "B", "C"], "signal_date": pd.Timestamp("2015-03-31")}))
    assert pd.read_csv(tmp_path / "x.csv")["novo"].tolist() == [False, True, True] and r.linhas[0]["novos"] == 2


def test_leituras_sem_repeticao_e_com_causa():
    import pandas as pd

    lidos = pd.read_csv(PASTA / "leituras_rodada5.csv", dtype=str, keep_default_na=False)
    assert not lidos.duplicated(["conferencia", "company_id", "signal_date"]).any()
    assert lidos["na_4_0"].isin(["some", "fica", "pode ficar"]).all() and lidos["leitura"].ne("").all()
