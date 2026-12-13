"""Cópia das saídas e fontes do PC para o Google Drive, com índice sha256 versionado.

Decisão do pesquisador de 12/12/2026 (plano de implementação, item C2): o dado curado fica versionado em ``versionado/``; as saídas das
rodadas (``C:/motor_execucoes/vivo_*``, ``data/live``) e os documentos baixados ficam fora do git, guardados no Google Drive, e o que
prova que a cópia é a mesma é um índice com o sha256 de cada arquivo, que entra no git (``versionado/indices_drive/``).

O Drive é a pasta do app Google Drive para desktop (unidade ``G:``). O app envia em segundo plano e guarda no ``C:`` um cache do que ainda
não subiu; por isso a cópia anda em lotes e para quando o disco livre cai abaixo de um piso. Uma cópia nunca começa durante uma rodada
pesada (``pesado.lock``, a mesma trava de ``conferir`` e ``atualizar rodar``).

Comandos (``python -m marketdata backup ...``):

- ``inventario --origem rotulo=pasta [...] --saida indice.csv.gz``: um registro por arquivo (origem, caminho relativo, bytes, sha256,
  mtime, release, versao_base). Não segue junction nem link; com ``--repo`` pula o que o git rastreia (já está guardado no git).
- ``copiar indice --destino pasta``: copia o que falta ou difere, em lotes (``--lote-gb``), parando se o disco livre ficar abaixo de
  ``--piso-gb`` ou se aparecer a trava de trabalho pesado. Recomeça de onde parou: o que já está igual no destino é pulado.
- ``conferir indice --destino pasta``: relê cada arquivo do destino e compara bytes e sha256 com o índice. Sai com código 1 se houver
  diferença e grava a lista (ausente, tamanho, sha256).

Nada aqui apaga ou move arquivo de origem. Este módulo fica fora do fecho de imports da rodada (``marketdata/utils/code_identity.py``).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Iterator, Optional, Sequence

CAMPOS = ["origem", "caminho", "bytes", "sha256", "mtime", "release", "versao_base"]
BLOCO = 1 << 20
LOTE_GB = 3.0
PISO_GB = 20.0
ESPERA = 60.0  # segundos entre leituras do disco livre enquanto o app do Drive esvazia o cache
SEM_DIFERENCA, COM_DIFERENCA, PAUSADO = 0, 1, 3


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(BLOCO), b""):
            h.update(bloco)
    return h.hexdigest()


def _e_link(caminho: Path) -> bool:
    """Link simbólico ou junction do Windows (o CLAUDE.md proíbe segui-los)."""
    if caminho.is_symlink():
        return True
    teste = getattr(os.path, "isjunction", None)
    if teste and teste(caminho):
        return True
    try:
        atributos = os.lstat(caminho).st_file_attributes  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return False
    return bool(atributos & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def arquivos(raiz: Path) -> Iterator[Path]:
    """Os arquivos sob ``raiz``, em ordem, sem descer em link ou junction."""
    raiz = Path(raiz)
    if raiz.is_file():
        yield raiz
        return
    pilha = [raiz]
    while pilha:
        pasta = pilha.pop()
        filhos = sorted(pasta.iterdir(), key=lambda p: p.name)
        for filho in reversed(filhos):
            if _e_link(filho):
                continue
            if filho.is_dir():
                pilha.append(filho)
        for filho in filhos:
            if not _e_link(filho) and filho.is_file():
                yield filho


def rastreados(repo: Optional[Path]) -> set[str]:
    """Caminhos (absolutos, com /) que o git rastreia em ``repo``; vazio sem repositório."""
    if not repo:
        return set()
    repo = Path(repo).resolve()
    saida = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, check=True).stdout
    return {(repo / p).as_posix() for p in saida.decode("utf-8").split("\0") if p}


@dataclass(frozen=True)
class Origem:
    rotulo: str
    pasta: Path
    release: str = ""
    versao_base: str = ""

    @classmethod
    def ler(cls, texto: str) -> "Origem":
        """``rotulo=pasta`` ou ``rotulo=pasta=release=versao``."""
        partes = texto.split("=")
        if len(partes) not in (2, 4) or not partes[0] or not partes[1]:
            raise argparse.ArgumentTypeError(f"origem deve ser rotulo=pasta[=release=versao_base]: {texto!r}")
        return cls(partes[0], Path(partes[1]), *(partes[2:] or []))


def inventario(origens: Sequence[Origem], repo: Optional[Path] = None, sha: Callable[[Path], str] = sha256) -> list[dict]:
    """Um registro por arquivo das origens, fora o que o git rastreia em ``repo``."""
    rotulos = [o.rotulo for o in origens]
    if len(set(rotulos)) != len(rotulos):
        raise ValueError(f"rótulo de origem repetido: {rotulos}")
    no_git = rastreados(repo)
    linhas = []
    for o in origens:
        if not o.pasta.exists():
            raise FileNotFoundError(f"origem {o.rotulo}: {o.pasta} não existe")
        base = o.pasta if o.pasta.is_dir() else o.pasta.parent
        for arquivo in arquivos(o.pasta):
            if arquivo.resolve().as_posix() in no_git:
                continue
            info = arquivo.stat()
            linhas.append({"origem": o.rotulo, "caminho": arquivo.relative_to(base).as_posix(), "bytes": info.st_size,
                           "sha256": sha(arquivo), "mtime": datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat(timespec="seconds"),
                           "release": o.release, "versao_base": o.versao_base})
    return linhas


def _abrir(caminho: Path, modo: str):
    caminho = Path(caminho)
    if caminho.suffix == ".gz":
        return io.TextIOWrapper(gzip.GzipFile(caminho, modo[0] + "b", mtime=0), encoding="utf-8", newline="")
    return open(caminho, modo, encoding="utf-8", newline="")


def gravar_indice(linhas: Iterable[dict], caminho: Path) -> str:
    """Grava o índice (CSV, ou CSV.gz byte a byte reprodutível) e devolve o sha256 do arquivo."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with _abrir(caminho, "w") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, lineterminator="\n")
        w.writeheader()
        for linha in sorted(linhas, key=lambda r: (r["origem"], r["caminho"])):
            w.writerow(linha)
    return sha256(caminho)


def ler_indice(caminho: Path) -> list[dict]:
    with _abrir(caminho, "r") as f:
        linhas = list(csv.DictReader(f))
    for linha in linhas:
        linha["bytes"] = int(linha["bytes"])
    chaves = [(r["origem"], r["caminho"]) for r in linhas]
    if len(set(chaves)) != len(chaves):
        raise ValueError(f"{caminho}: origem/caminho repetido no índice")
    return linhas


def resumo(linhas: Sequence[dict], indice: Path, destino: str = "") -> dict:
    por_origem: dict[str, dict] = {}
    for r in linhas:
        o = por_origem.setdefault(r["origem"], {"arquivos": 0, "bytes": 0, "release": r["release"], "versao_base": r["versao_base"]})
        o["arquivos"] += 1
        o["bytes"] += int(r["bytes"])
    return {"indice": Path(indice).name, "sha256_indice": sha256(indice), "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "destino": destino, "arquivos": len(linhas), "bytes": sum(int(r["bytes"]) for r in linhas), "origens": por_origem}


def _no_destino(destino: Path, linha: dict) -> Path:
    return Path(destino) / linha["origem"] / linha["caminho"]


def _igual(alvo: Path, linha: dict, sha: Callable[[Path], str]) -> bool:
    return alvo.is_file() and alvo.stat().st_size == int(linha["bytes"]) and sha(alvo) == linha["sha256"]


def livre_gb(pasta: Path) -> float:
    return shutil.disk_usage(pasta).free / 1e9


def _trava_ocupada() -> bool:
    from marketdata.live.conferencia import dono_da_trava

    return dono_da_trava() is not None


def copiar(linhas: Sequence[dict], origens: dict[str, Path], destino: Path, lote_gb: float = LOTE_GB, piso_gb: float = PISO_GB,
           disco: Path = Path("C:/"), livre: Callable[[Path], float] = livre_gb, ocupado: Optional[Callable[[], bool]] = None,
           esperar: Callable[[float], None] = time.sleep, espera_max: float = 6 * 3600, sha: Callable[[Path], str] = sha256,
           avisar: Callable[[str], None] = print) -> dict:
    """Copia o que falta ou difere; entre lotes espera o disco voltar acima do piso (o app do Drive esvazia o cache).

    Devolve contagens; ``pausado`` diz por que parou antes do fim (trava pesada, ou o disco não voltou acima do piso em ``espera_max``).
    A origem é conferida contra o índice antes de copiar: arquivo de origem que mudou desde o inventário não é copiado.
    """
    ocupado = ocupado or _trava_ocupada
    feitos = {"copiados": 0, "ja_iguais": 0, "origem_mudou": [], "bytes_copiados": 0, "pausado": ""}
    no_lote = 0.0
    for linha in linhas:
        alvo = _no_destino(destino, linha)
        if _igual(alvo, linha, sha):
            feitos["ja_iguais"] += 1
            continue
        if ocupado():
            feitos["pausado"] = "trava de trabalho pesado"
            return feitos
        if no_lote >= lote_gb or no_lote == 0.0:
            esperado, agora = 0.0, livre(disco)
            while agora < piso_gb:
                if esperado >= espera_max:
                    feitos["pausado"] = f"disco abaixo de {piso_gb} GB por {espera_max / 3600:.1f} h"
                    return feitos
                avisar(f"backup: {agora:.1f} GB livres, abaixo do piso de {piso_gb} GB; esperando o app do Drive")
                esperar(ESPERA)
                esperado += ESPERA
                agora = livre(disco)
            no_lote = 0.0
        fonte = Path(origens[linha["origem"]])
        fonte = fonte / linha["caminho"] if fonte.is_dir() else fonte
        if not _igual(fonte, linha, sha):
            feitos["origem_mudou"].append(f"{linha['origem']}/{linha['caminho']}")
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        provisorio = alvo.with_name(alvo.name + ".parcial")
        shutil.copyfile(fonte, provisorio)
        os.replace(provisorio, alvo)
        feitos["copiados"] += 1
        feitos["bytes_copiados"] += int(linha["bytes"])
        no_lote += int(linha["bytes"]) / 1e9
    return feitos


def conferir(linhas: Sequence[dict], destino: Path, sha: Callable[[Path], str] = sha256) -> list[dict]:
    """Uma linha por arquivo do índice que no destino falta, tem outro tamanho ou outro sha256."""
    diferencas = []
    for linha in linhas:
        alvo = _no_destino(destino, linha)
        if not alvo.is_file():
            motivo = "ausente"
        elif alvo.stat().st_size != int(linha["bytes"]):
            motivo = "tamanho"
        elif sha(alvo) != linha["sha256"]:
            motivo = "sha256"
        else:
            continue
        diferencas.append({"origem": linha["origem"], "caminho": linha["caminho"], "motivo": motivo})
    return diferencas


def adicionar_argumentos(parser: argparse.ArgumentParser) -> None:
    sub = parser.add_subparsers(dest="acao", required=True)
    inv = sub.add_parser("inventario", help="Índice sha256 das origens (não segue junction; pula o que o git rastreia com --repo)")
    inv.add_argument("--origem", action="append", type=Origem.ler, required=True, help="rotulo=pasta[=release=versao_base]")
    inv.add_argument("--saida", type=Path, required=True)
    inv.add_argument("--repo", type=Path)
    inv.add_argument("--destino", default="", help="Onde a cópia vai ficar (só anotado no resumo)")
    cop = sub.add_parser("copiar", help="Copia ao destino em lotes, fora de rodada pesada e acima do piso de disco livre")
    cop.add_argument("indice", type=Path)
    cop.add_argument("--origem", action="append", type=Origem.ler, required=True)
    cop.add_argument("--destino", type=Path, required=True)
    cop.add_argument("--lote-gb", type=float, default=LOTE_GB)
    cop.add_argument("--piso-gb", type=float, default=PISO_GB)
    cop.add_argument("--disco", type=Path, default=Path("C:/"), help="Disco do cache do app do Drive")
    con = sub.add_parser("conferir", help="Relê o destino e compara bytes e sha256 com o índice")
    con.add_argument("indice", type=Path)
    con.add_argument("--destino", type=Path, required=True)
    con.add_argument("--saida", type=Path, help="CSV das diferenças (padrão: ao lado do índice)")


def executar(args: argparse.Namespace) -> int:
    if args.acao == "inventario":
        linhas = inventario(args.origem, args.repo)
        gravar_indice(linhas, args.saida)
        info = resumo(linhas, args.saida, args.destino)
        args.saida.with_name(args.saida.name.split(".")[0] + ".resumo.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({k: info[k] for k in ("indice", "sha256_indice", "arquivos", "bytes")}, ensure_ascii=False))
        return SEM_DIFERENCA
    linhas = ler_indice(args.indice)
    if args.acao == "copiar":
        feitos = copiar(linhas, {o.rotulo: o.pasta for o in args.origem}, args.destino, args.lote_gb, args.piso_gb, args.disco)
        print(json.dumps({**feitos, "origem_mudou": len(feitos["origem_mudou"])}, ensure_ascii=False))
        if feitos["origem_mudou"]:
            print("origem mudou desde o inventário (não copiados):", *feitos["origem_mudou"][:20], sep="\n  ")
        return PAUSADO if feitos["pausado"] else (COM_DIFERENCA if feitos["origem_mudou"] else SEM_DIFERENCA)
    diferencas = conferir(linhas, args.destino)
    saida = args.saida or args.indice.with_name(args.indice.name.split(".")[0] + ".conferencia.csv")
    with open(saida, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["origem", "caminho", "motivo"], lineterminator="\n")
        w.writeheader()
        w.writerows(diferencas)
    print(json.dumps({"arquivos": len(linhas), "diferencas": len(diferencas), "lista": str(saida)}, ensure_ascii=False))
    return COM_DIFERENCA if diferencas else SEM_DIFERENCA
