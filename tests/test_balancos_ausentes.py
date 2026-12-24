"""Coletor dos ITR/DFP ausentes da FF3 (versionado/audits/ff3_balancos_ausentes_20261223): guarda só o quadro de capital, e o e02 o lê como o pacote original."""
import csv
import hashlib
import importlib.util
import io
import json
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASTA = ROOT / "versionado/audits/ff3_balancos_ausentes_20261223"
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


def test_pacote_inteiro_vai_para_o_backup(tmp_path):
    """O pacote é guardado como veio, conferível pelo sha256 do manifesto; se o backup não aceita a gravação, o documento conta como falha e volta na retomada."""
    c, pacote = _coletor(), _pacote()
    r = c.baixar(LINHA, tmp_path / "docs", 1, pedir=lambda _: pacote, pacotes=tmp_path / "drive")
    copia = tmp_path / "drive/2015/006211_2015-03-10_DFP_44877.zip"
    assert r["situacao"] == "ok" and hashlib.sha256(copia.read_bytes()).hexdigest() == r["sha256_pacote"]
    assert [p.name for p in copia.parent.iterdir()] == [copia.name]
    (tmp_path / "ocupado").write_bytes(b"")
    r = c.baixar(LINHA, tmp_path / "docs2", 1, pedir=lambda _: pacote, pacotes=tmp_path / "ocupado")
    assert r["situacao"].startswith("falhou: ") and not (tmp_path / "docs2").exists()
    livres, esperas = [9 * 1024 ** 3, 9 * 1024 ** 3, 11 * 1024 ** 3], []
    c.esperar_espaco(tmp_path, dormir=esperas.append, livre=lambda _: livres.pop(0))
    assert len(esperas) == 2 and not livres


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


def test_montar_insumos_declara_so_o_que_o_manifesto_confirma(tmp_path, monkeypatch, capsys):
    """O ensaio copia os primeiros da lista para pasta própria e declara cada um; arquivo alterado, documento que falta e divergente não passam calados."""
    espec = importlib.util.spec_from_file_location("montar_insumos", PASTA / "montar_insumos.py")
    m = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(m)
    baixados, sha = tmp_path / "baixados", lambda b: hashlib.sha256(b).hexdigest()
    (baixados / "docs").mkdir(parents=True)
    (baixados / "docs/a.zip").write_bytes(b"a")
    (baixados / "docs/c.zip").write_bytes(b"c")
    (baixados / "divergentes").mkdir()
    (baixados / "divergentes/d.zip").write_bytes(b"d")
    (baixados / "manifesto.csv").write_text("doc_id,company_id,situacao,divergencia,arquivo,sha256_arquivo\n1,,falhou: URLError,,,\n"
                                            f"1,,ok,,docs/a.zip,{sha(b'a')}\n2,BR_CVM_000001,divergente,company_id=BR_CVM_000001;data_ref=2011-12-31,divergentes/b.zip,{sha(b'b')}\n"
                                            f"3,,ok,,docs/c.zip,{sha(b'c')}\n4,BR_CVM_027740,divergente,company_id=BR_CVM_023493,divergentes/d.zip,{sha(b'd')}\n", "utf8")
    (tmp_path / "lista.csv").write_text("doc_id\n1\n2\n3\n4\n5\n", "utf8")
    monkeypatch.chdir(ROOT)
    copia, destino = tmp_path / "copia", tmp_path / "config"
    base = ["montar", "--lista", str(tmp_path / "lista.csv"), "--baixados", str(baixados), "--destino", str(destino), "--saida-ff3", "C:/saida", "--copia"]
    monkeypatch.setattr("sys.argv", base + [str(copia), "--primeiros", "4"])
    m.main()
    assert "fora ['2']" in capsys.readouterr().out
    novo = json.loads((destino / "v2_25_pacote.json").read_text("utf8"))
    atual = json.loads((ROOT / "config/ff3/v2_25_pacote.json").read_text("utf8"))
    assert {k for k in atual if atual[k] != novo[k]} == {"saida", "insumos_declarados", "documentos_extra"}
    assert novo["documentos_extra"][-1] == copia.as_posix() and sorted(p.name for p in (copia / "docs").iterdir()) == ["a.zip", "c.zip", "d.zip"]
    antes, depois = m.ler(ROOT / atual["insumos_declarados"]), m.ler(novo["insumos_declarados"])
    assert depois[:len(antes)] == antes and [(r["sha256"], r["bytes"]) for r in depois[len(antes):]] == [(sha(b"a"), "1"), (sha(b"c"), "1"), (sha(b"d"), "1")]
    monkeypatch.setattr("sys.argv", base + [str(tmp_path / "copia_2a"), "--primeiros", "1", "--config", str(destino / "v2_25_pacote.json")])
    m.main()
    segunda = json.loads((destino / "v2_25_pacote.json").read_text("utf8"))
    assert segunda["documentos_extra"] == novo["documentos_extra"] + [(tmp_path / "copia_2a").as_posix()]
    assert m.ler(segunda["insumos_declarados"])[:len(depois)] == depois and len(m.ler(segunda["insumos_declarados"])) == len(depois) + 1
    monkeypatch.setattr("sys.argv", base + [str(tmp_path / "copia2")])
    with pytest.raises(SystemExit, match="sem baixar"):
        m.main()
    (baixados / "docs/a.zip").write_bytes(b"x")
    with pytest.raises(SystemExit, match="diferente do manifesto"):
        m.conferir(m.escolher([{"doc_id": "1"}], m.ler(baixados / "manifesto.csv"))[0], baixados, tmp_path / "copia3")
