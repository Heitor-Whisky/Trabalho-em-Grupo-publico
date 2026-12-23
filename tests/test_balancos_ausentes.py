"""Coletor dos ITR/DFP ausentes da FF3 (versionado/audits/ff3_balancos_ausentes_20261223): guarda só o quadro de capital, e o e02 o lê como o pacote original."""
import csv
import hashlib
import importlib.util
import io
import zipfile
from pathlib import Path

import pytest

PASTA = Path(__file__).resolve().parents[1] / "versionado/audits/ff3_balancos_ausentes_20261223"
COMPOSICAO = (b"<C><CodigoEscalaQuantidade>2</CodigoEscalaQuantidade><QuantidadeAcaoOrdinariaCapitalIntegralizado>124974</QuantidadeAcaoOrdinariaCapitalIntegralizado>"
              b"<QuantidadeAcaoOrdinariaTesouraria>3000</QuantidadeAcaoOrdinariaTesouraria></C>")
LINHA = {"doc_id": "44877", "company_id": "BR_CVM_006211", "tipo_doc": "DFP", "versao": "1", "data_ref": "2014-12-31", "entrega": "2015-03-10"}


def _coletor():
    spec = importlib.util.spec_from_file_location("baixar_balancos", PASTA / "baixar_balancos.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _zip(arquivos):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for nome, conteudo in arquivos:
            z.writestr(nome, conteudo)
    return b.getvalue()


FORMULARIO = (b"<F><CodigoCvm>00621-1</CodigoCvm><DataReferenciaDocumento>2014-12-31T00:00:00</DataReferenciaDocumento></F>")


def _pacote(com_quadro=True, formulario=FORMULARIO):
    dentro = [("InfoFinaDFin.xml", b"x" * 1000)] + ([("ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml", COMPOSICAO)] if com_quadro else [])
    return _zip([("FormularioDemonstracaoFinanceiraDFP.xml", formulario), ("relatorio.pdf", b"%PDF"), ("006211.dfp", _zip(dentro))])


def test_guarda_so_o_quadro_e_registra_o_pacote(tmp_path):
    c, pacote = _coletor(), _pacote()
    r = c.baixar(LINHA, tmp_path / "docs", 1, pedir=lambda _: pacote)
    assert r["situacao"] == "ok" and r["sha256_pacote"] == hashlib.sha256(pacote).hexdigest() and r["arquivo"] == "docs/006211_2015-03-10_DFP_44877.zip"
    guardado = (tmp_path / "docs/006211_2015-03-10_DFP_44877.zip").read_bytes()
    assert hashlib.sha256(guardado).hexdigest() == r["sha256_arquivo"]
    with zipfile.ZipFile(io.BytesIO(guardado)) as z:
        assert z.namelist() == ["006211.dfp", "FormularioDemonstracaoFinanceiraDFP.xml"]
        with zipfile.ZipFile(io.BytesIO(z.read("006211.dfp"))) as y:
            assert y.namelist() == ["ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml"] and y.read(y.namelist()[0]) == COMPOSICAO


def test_falha_tenta_de_novo_e_quadro_ausente_fica_marcado(tmp_path):
    c, respostas = _coletor(), [b"<html>fora do ar</html>", _pacote()]
    r = c.baixar(LINHA, tmp_path, 2, pedir=lambda _: respostas.pop(0), dormir=lambda _: None)
    assert (r["situacao"], r["tentativas"]) == ("ok", 2)
    r = c.baixar(LINHA, tmp_path, 1, pedir=lambda _: b"nada")
    assert r["situacao"] == "falhou: BadZipFile" and not r["arquivo"]
    assert c.baixar(LINHA, tmp_path, 1, pedir=lambda _: _pacote(False))["situacao"] == "sem_composicao"


def test_documento_de_outra_companhia_fica_fora_da_pasta_lida(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    r = _coletor().baixar(LINHA, docs, 1, pedir=lambda _: _pacote(formulario=FORMULARIO.replace(b"00621-1", b"00622-0")))
    assert (r["situacao"], r["divergencia"]) == ("divergente", "company_id=BR_CVM_006220")
    assert r["arquivo"] == "divergentes/006211_2015-03-10_DFP_44877.zip" and (tmp_path / r["arquivo"]).exists() and not list(docs.iterdir())


def test_zip_guardado_e_o_mesmo_em_qualquer_maquina(monkeypatch):
    c = _coletor()
    guardados = set()
    for sistema in ("win32", "linux"):
        monkeypatch.setattr("sys.platform", sistema)
        guardados.add(c.compactar(c.xmls(_pacote())))
    assert len(guardados) == 1
    with zipfile.ZipFile(io.BytesIO(guardados.pop())) as z:
        assert all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist())


def test_lista_autorizada():
    c, lista = _coletor(), PASTA / "lista_7687.csv"
    linhas = c.ler_lista(lista, "199a33372af1be68cf10bf923ed3ec00f618d3f2c5ae31bfbdd2046789d92a70")
    assert len(linhas) == 7687 and len(list(csv.DictReader(io.StringIO(lista.read_text("utf8"))))) == 7687
    with pytest.raises(SystemExit):
        c.ler_lista(lista, "0" * 64)
