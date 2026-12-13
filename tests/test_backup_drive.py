"""Cópia das saídas ao Drive com índice sha256 (marketdata/live/backup_drive.py)."""
import argparse
import os
import subprocess
import sys

import pytest

from marketdata.live import backup_drive as b


def _arvore(raiz):
    (raiz / "a" / "b").mkdir(parents=True)
    (raiz / "a" / "x.parquet").write_bytes(b"x" * 10)
    (raiz / "a" / "b" / "y.json").write_text("{}", encoding="utf-8")
    (raiz / "z.csv").write_text("k\n1\n", encoding="utf-8")
    return raiz


def test_inventario_grava_e_le_o_mesmo_indice(tmp_path):
    origem = _arvore(tmp_path / "vivo")
    linhas = b.inventario([b.Origem("vivo_rodada5", origem, "rodada5", "3.0")])
    assert [r["caminho"] for r in sorted(linhas, key=lambda r: r["caminho"])] == ["a/b/y.json", "a/x.parquet", "z.csv"]
    assert {r["release"] for r in linhas} == {"rodada5"} and {r["versao_base"] for r in linhas} == {"3.0"}
    indice = tmp_path / "idx" / "saidas.csv.gz"
    sha1 = b.gravar_indice(linhas, indice)
    sha2 = b.gravar_indice(list(reversed(linhas)), indice)
    assert sha1 == sha2  # ordem e gzip reprodutíveis
    lidas = b.ler_indice(indice)
    assert [(r["caminho"], r["bytes"], r["sha256"]) for r in lidas] == sorted((r["caminho"], r["bytes"], r["sha256"]) for r in linhas)


def test_inventario_pula_o_que_o_git_rastreia(tmp_path):
    repo = _arvore(tmp_path / "repo")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "z.csv"], check=True)
    linhas = b.inventario([b.Origem("data", repo)], repo=repo)
    caminhos = {r["caminho"] for r in linhas}
    assert "z.csv" not in caminhos and "a/x.parquet" in caminhos


@pytest.mark.skipif(sys.platform == "win32", reason="link simbólico pede privilégio no Windows")
def test_inventario_nao_segue_link(tmp_path):
    origem = _arvore(tmp_path / "vivo")
    fora = _arvore(tmp_path / "fora")
    os.symlink(fora, origem / "atalho", target_is_directory=True)
    os.symlink(fora / "z.csv", origem / "atalho.csv")
    caminhos = {r["caminho"] for r in b.inventario([b.Origem("vivo", origem)])}
    assert not any(c.startswith("atalho") for c in caminhos)


def test_rotulo_repetido_e_origem_mal_escrita(tmp_path):
    origem = _arvore(tmp_path / "vivo")
    with pytest.raises(ValueError):
        b.inventario([b.Origem("x", origem), b.Origem("x", origem)])
    with pytest.raises(argparse.ArgumentTypeError):
        b.Origem.ler("so_rotulo")
    assert b.Origem.ler("r=C:/p=rodada4=2.0") == b.Origem("r", b.Path("C:/p"), "rodada4", "2.0")


def _copiar(linhas, origem, destino, **kw):
    padrao = dict(livre=lambda _: 100.0, ocupado=lambda: False, esperar=lambda _: None, avisar=lambda _: None)
    return b.copiar(linhas, {"vivo": origem}, destino, **{**padrao, **kw})


def test_copiar_conferir_e_recomecar(tmp_path):
    origem = _arvore(tmp_path / "vivo")
    linhas = b.inventario([b.Origem("vivo", origem)])
    destino = tmp_path / "G" / "saidas"
    feitos = _copiar(linhas, origem, destino)
    assert feitos["copiados"] == 3 and not feitos["pausado"]
    assert b.conferir(linhas, destino) == []
    assert _copiar(linhas, origem, destino)["ja_iguais"] == 3  # recomeça sem copiar de novo
    (destino / "vivo" / "z.csv").write_text("adulterado", encoding="utf-8")
    (destino / "vivo" / "a" / "x.parquet").write_bytes(b"y" * 10)  # mesmo tamanho, outro conteúdo
    (destino / "vivo" / "a" / "b" / "y.json").unlink()
    motivos = {d["caminho"]: d["motivo"] for d in b.conferir(linhas, destino)}
    assert motivos == {"z.csv": "tamanho", "a/x.parquet": "sha256", "a/b/y.json": "ausente"}
    assert _copiar(linhas, origem, destino)["copiados"] == 3
    assert b.conferir(linhas, destino) == []


def test_copiar_nao_leva_origem_que_mudou(tmp_path):
    origem = _arvore(tmp_path / "vivo")
    linhas = b.inventario([b.Origem("vivo", origem)])
    (origem / "z.csv").write_text("mudou depois do inventário", encoding="utf-8")
    feitos = _copiar(linhas, origem, tmp_path / "G")
    assert feitos["origem_mudou"] == ["vivo/z.csv"] and feitos["copiados"] == 2
    assert not (tmp_path / "G" / "vivo" / "z.csv").exists()


def test_copiar_para_na_trava_e_no_piso(tmp_path):
    origem = _arvore(tmp_path / "vivo")
    linhas = b.inventario([b.Origem("vivo", origem)])
    assert _copiar(linhas, origem, tmp_path / "G1", ocupado=lambda: True)["pausado"] == "trava de trabalho pesado"
    feitos = _copiar(linhas, origem, tmp_path / "G2", livre=lambda _: 5.0, espera_max=120)
    assert feitos["copiados"] == 0 and feitos["pausado"].startswith("disco abaixo")
    leituras = iter([5.0, 5.0, 30.0] + [30.0] * 20)  # o app do Drive esvazia o cache e a cópia segue
    feitos = _copiar(linhas, origem, tmp_path / "G3", livre=lambda _: next(leituras))
    assert feitos["copiados"] == 3 and not feitos["pausado"]


def test_comando_inteiro(tmp_path, capsys):
    origem = _arvore(tmp_path / "vivo")
    parser = argparse.ArgumentParser()
    b.adicionar_argumentos(parser)
    indice = tmp_path / "idx" / "saidas_teste.csv.gz"
    assert b.executar(parser.parse_args(["inventario", "--origem", f"vivo={origem}", "--saida", str(indice)])) == 0
    assert (tmp_path / "idx" / "saidas_teste.resumo.json").exists()
    destino = tmp_path / "G"
    args = parser.parse_args(["copiar", str(indice), "--origem", f"vivo={origem}", "--destino", str(destino), "--disco", str(tmp_path), "--piso-gb", "0"])
    b._trava_ocupada, antes = (lambda: False), b._trava_ocupada
    try:
        assert b.executar(args) == 0
    finally:
        b._trava_ocupada = antes
    assert b.executar(parser.parse_args(["conferir", str(indice), "--destino", str(destino)])) == 0
    (destino / "vivo" / "z.csv").unlink()
    assert b.executar(parser.parse_args(["conferir", str(indice), "--destino", str(destino)])) == 1
    assert "ausente" in (tmp_path / "idx" / "saidas_teste.conferencia.csv").read_text(encoding="utf-8")
