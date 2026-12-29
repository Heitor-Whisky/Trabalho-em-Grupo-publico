"""O coletor do RAD (marketdata/live/rad_coletor.py), com um transporte falso: nenhum pedido sai daqui."""
import csv
import hashlib
import io
import zipfile
from argparse import Namespace

import httpx
import pytest

from marketdata.live import rad_coletor as rc

FRASE = b"Arquivo nao disponivel."


def pacote(texto="conteudo"):
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as z:
        z.writestr(zipfile.ZipInfo("FormularioDemonstracaoFinanceiraITR.xml"), texto * 50)  # data fixa: a do relógio muda os bytes
    return memoria.getvalue()


class Rad:
    """O site falso: respostas por número (a última se repete); o que não está no dicionário vem com o pacote."""

    def __init__(self, tmp_path, **respostas):
        self.saida, self.trava, self.lista = tmp_path / "saida", tmp_path / "trava.lock", tmp_path / "lista.csv"
        self.respostas = {k.strip("_"): list(v) if isinstance(v, list) else [v] for k, v in respostas.items()}
        self.pedidos, self.esperas, self.livre = [], [], 100 * 1024 ** 3

    def _responder(self, pedido):
        assert pedido.url.host == "www.rad.cvm.gov.br"
        n = pedido.url.params["NumeroSequencialDocumento"]
        self.pedidos.append(n)
        fila = self.respostas.get(n, [pacote(n)])
        r = fila.pop(0) if len(fila) > 1 else fila[0]
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, httpx.Response) else httpx.Response(200, content=r)

    def rodar(self, *numeros):
        self.lista.write_text("id_rad,empresa\n" + "".join(f"{n},x\n" for n in numeros), encoding="utf-8")
        self.pedidos.clear()
        return rc.coletar(self.lista, self.saida, transport=httpx.MockTransport(self._responder), dormir=self.esperas.append, livre=lambda p: self.livre, trava=self.trava)

    def registro(self):
        with open(self.saida / rc.REGISTRO, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))


def test_baixa_grava_o_sha256_e_nao_pede_de_novo(tmp_path, monkeypatch):
    monkeypatch.setattr(rc.time, "monotonic", lambda: 1000.0)  # relógio parado: a espera é a pausa inteira, por mais lenta que seja a máquina
    rad = Rad(tmp_path)
    resumo = rad.rodar(11, 12)
    assert (resumo["ok"], resumo["pendentes"], resumo["parou"]) == (2, 0, None)
    for linha in rad.registro():
        corpo = (rad.saida / linha["arquivo"]).read_bytes()
        assert linha["situacao"] == "ok" and linha["sha256"] == hashlib.sha256(corpo).hexdigest() and int(linha["bytes"]) == len(corpo)
    assert rad.esperas == [rc.PAUSA]  # a pausa entre os dois pedidos
    assert rad.rodar(11, 12, 13)["ok"] == 3 and rad.pedidos == ["13"]
    assert not rad.trava.exists() and not list(rad.saida.glob("*.parcial"))


def test_arquivo_que_sumiu_ou_mudou_e_baixado_de_novo_e_o_mudado_fica(tmp_path):
    rad = Rad(tmp_path)
    rad.rodar(11, 12, 13)
    (rad.saida / "11.zip").unlink()
    (rad.saida / "12.zip").write_bytes(pacote("outro"))
    assert rad.rodar(11, 12, 13)["ok"] == 3 and rad.pedidos == ["11", "12"]
    assert [p.read_bytes() for p in rad.saida.glob("12.mudou_*.zip")] == [pacote("outro")]
    assert (rad.saida / "12.zip").read_bytes() == pacote("12")


def test_queda_depois_do_arquivo_e_no_meio_da_linha_do_registro(tmp_path):
    rad = Rad(tmp_path)
    rad.rodar(11, 12)
    registro = rad.saida / rc.REGISTRO
    registro.write_bytes(registro.read_bytes() + b'13,falha_do_site,"ReadTimeout: x, y')
    (rad.saida / "14.zip").write_bytes(pacote("14"))  # gravado, sem linha
    resumo = rad.rodar(11, 12, 13, 14)
    assert resumo["ok"] == 4 and rad.pedidos == ["13"]
    assert [(r["id_rad"], r["situacao"]) for r in rad.registro()] == [("11", "ok"), ("12", "ok"), ("14", "ok"), ("13", "ok")]


@pytest.mark.parametrize("resposta", [
    httpx.Response(403), httpx.Response(429), httpx.Response(503), httpx.Response(302, headers={"location": "https://outro.example/"}),
    b"<html><script src='/captcha.js'></script></html>", "<html>Acesso Negado</html>".encode(), httpx.ProxyError("403 Forbidden")])
def test_recusa_para_na_hora_tambem_a_que_vem_como_pagina(tmp_path, resposta):
    rad = Rad(tmp_path, _12=resposta)
    resumo = rad.rodar(11, 12, 13)
    assert rad.pedidos == ["11", "12"] and "recusou" in resumo["parou"] and resumo["pendentes"] == 2
    assert rad.registro()[-1]["situacao"] == "recusa" and rad.registro()[-1]["causa"]
    rad.respostas.clear()
    assert rad.rodar(11, 12, 13)["ok"] == 3 and sorted(rad.pedidos) == ["12", "13"]  # a recusa não fecha o documento


@pytest.mark.parametrize("resposta, situacao", [(FRASE, "sem_documento"), (b"", "sem_documento"), (httpx.Response(404), "sem_documento"),
                                                (httpx.Response(302, headers={"location": "/ENETCONSULTA/Shared/Login.aspx"}), "sem_documento"),
                                                (pacote()[:-30], "zip_invalido"), (pacote().replace(b"conteudo", b"xonteudo", 1), "zip_invalido")])
def test_documento_que_nao_vem_fecha_na_terceira_execucao_com_a_causa(tmp_path, resposta, situacao):
    rad = Rad(tmp_path, _12=resposta)
    for pendentes in (1, 1, 0):
        resumo = rad.rodar(11, 12)
        assert rad.pedidos.count("12") == 1 and resumo["pendentes"] == pendentes
    assert resumo["sem_documento"] == ["12"] and not (rad.saida / "12.zip").exists() and not list(rad.saida.glob("*.parcial"))
    assert {r["situacao"] for r in rad.registro() if r["id_rad"] == "12"} == {situacao} and all(r["causa"] for r in rad.registro() if r["id_rad"] == "12")
    rad.rodar(11, 12)
    assert rad.pedidos == []


def test_falha_do_site_nao_conta_contra_o_documento(tmp_path):
    indisponivel = b"<html>DownloadDocumento.svc is unavailable</html>"
    rad = Rad(tmp_path, _11=[indisponivel, httpx.Response(500), httpx.ReadTimeout("t"), httpx.RemoteProtocolError("cortada"), pacote()])
    for _ in range(4):
        assert rad.rodar(11)["pendentes"] == 1
    assert {r["situacao"] for r in rad.registro()} == {"falha_do_site"}
    assert rad.rodar(11)["ok"] == 1


def test_tres_respostas_ruins_seguidas_param_e_a_execucao_seguinte_comeca_pelos_nao_pedidos(tmp_path):
    rad = Rad(tmp_path, _1=FRASE, _2=FRASE, _3=FRASE)
    resumo = rad.rodar(1, 2, 3, 4, 5)
    assert rad.pedidos == ["1", "2", "3"] and "seguidas" in resumo["parou"]
    resumo = rad.rodar(1, 2, 3, 4, 5)
    assert rad.pedidos == ["4", "5", "1", "2", "3"] and resumo["parou"] is None and resumo["pendentes"] == 3
    assert rad.rodar(1, 2, 3, 4, 5)["sem_documento"] == ["1", "2", "3"]


def test_disco_cheio_para_antes_de_pedir(tmp_path):
    rad = Rad(tmp_path)
    rad.livre = rc.LIVRE_MINIMO - 1
    assert "livres" in rad.rodar(11)["parou"] and rad.pedidos == []


def test_um_coletor_por_maquina(tmp_path):
    rad = Rad(tmp_path)
    rc.acquire_pid_lock(rad.trava)
    with pytest.raises(rc.Parou, match="outro coletor"):
        rad.rodar(11)
    assert rad.pedidos == [] and rad.trava.exists()


@pytest.mark.parametrize("texto, esperado", [("162643\n0121442\n162643\n", ["162643", "121442"]), ("\ufeffDoc_ID;x\n7;a\n8;b\n", ["7", "8"]), ("x,sequencia\na,9\n\n", ["9"])])
def test_le_a_lista(tmp_path, texto, esperado):
    (tmp_path / "l.csv").write_text(texto, encoding="utf-8")
    assert rc.ler_lista(tmp_path / "l.csv") == esperado


@pytest.mark.parametrize("texto", ["", "id_rad\n", "protocolo\n5\n", "id_rad,doc_id\n1,2\n", "id_rad\n12\nabc\n", "id_rad,x\n,a\n", "id_rad\n../5\n"])
def test_lista_que_nao_serve_para_antes_de_pedir(tmp_path, texto):
    (tmp_path / "l.csv").write_text(texto, encoding="utf-8")
    with pytest.raises(ValueError):
        rc.ler_lista(tmp_path / "l.csv")


def test_registro_de_outro_coletor_nao_e_misturado(tmp_path):
    rad = Rad(tmp_path)
    rad.saida.mkdir()
    (rad.saida / rc.REGISTRO).write_text("doc_id,sha256\n1,x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="não é um registro"):
        rad.rodar(11)
    assert (rad.saida / rc.REGISTRO).read_text(encoding="utf-8") == "doc_id,sha256\n1,x\n" and rad.pedidos == []


@pytest.mark.parametrize("resumo, codigo", [({"pendentes": 0, "parou": None}, 0), ({"pendentes": 1, "parou": None}, 1), ({"pendentes": 1, "parou": "x"}, 3)])
def test_codigo_de_saida_pelo_comando(monkeypatch, tmp_path, resumo, codigo):
    from marketdata import cli

    monkeypatch.setattr(rc, "coletar", lambda lista, saida: {"lista": 1, "ok": 0, "sem_documento": [], "registro": ""} | resumo)
    monkeypatch.setattr("sys.argv", ["marketdata", "fontes", "rad", "--lista", str(tmp_path / "l.csv"), "--saida", str(tmp_path)])
    with pytest.raises(SystemExit) as fim:
        cli.main()
    assert fim.value.code == codigo


def test_comando_sem_lista_ou_com_lista_ausente(tmp_path):
    assert rc.executar(Namespace(lista=None, saida=tmp_path)) == 2
    assert rc.executar(Namespace(lista=tmp_path / "nao.csv", saida=tmp_path)) == 2
