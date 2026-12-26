"""Conferências no PC: uma por vez, com teto de memória, e o motor chamado pelo caminho de memória limitada.

Em 09/12/2026 três conferências passaram do teto de ~4 GB combinado com o pesquisador: a M2 (4,1 GB), a K2 (5,3 GB) e a K3 (5,2 GB, na
021067 reapresentada), e a K3 e a N4 rodaram juntas apesar do pedido de uma por vez. A causa não é o motor: os scripts chamavam
``apply_contract``, que monta a saída inteira em memória, segurando a partição de entrada (``frame0.clone()``) e os quatro contratos no mesmo
processo, e liam as partições inteiras, com a linhagem (``calculation_json``), para comparar quatro colunas. Numa partição sintética de 0,78 GB
esse jeito chega a 2,8 GB; ``apply_contract_to_parquet`` sem referência à entrada, como a reintegração da rodada (``reintegrate_panel._one``),
chega a 1,2 GB, com o mesmo resultado.

Este módulo dá três coisas:

- ``python -m marketdata conferir [--teto GB] [--esperar] [--log arquivo] script.py [args]``: roda o script num processo filho com o ambiente
  das rodadas (``POLARS_MAX_THREADS=2``), só depois de pegar a trava de trabalho pesado (``pesado.lock`` na pasta das execuções: a mesma que
  ``atualizar rodar`` pega, então uma conferência não começa durante uma rodada nem uma rodada durante uma conferência), e vigia a memória da
  árvore de processos do script. Acima do teto, encerra a árvore e sai com o código 4, dizendo o pico (o script recomeça de onde parou se
  gravar as saídas a cada passo, como fazem as conferências). Com ``--esperar``, espera a vez em vez de recusar: duas conferências pedidas em
  sequência rodam uma depois da outra.
- ``uma_por_vez``: a mesma trava, para quem roda o código em Python sem o comando.
- funções para os scripts: ``aplicar_contrato`` (o contrato numa partição, num processo novo, gravando em disco como a rodada; devolve o
  caminho), ``tarefa`` (qualquer função importável num processo novo, para que a memória volte ao sistema a cada companhia) e
  ``comparar_celulas`` (duas saídas comparadas célula a célula lendo só as colunas comparadas).

Nada aqui muda um número: ``aplicar_contrato`` grava as mesmas linhas, colunas e tipos que ``apply_contract`` (tests/test_conferencia.py).
Este módulo fica fora do fecho de imports da rodada (``marketdata/utils/code_identity.py``).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional, Sequence

ENGINE_ROOT = Path("C:/motor_execucoes")  # o mesmo de marketdata/live/update.py
TRAVA = "pesado.lock"
TRAVA_ENV = "MARKETDATA_TRAVA_PESADA"  # caminho da trava (os testes usam uma pasta temporária)
TETO_GB = 4.0
TETO_ENV = "MARKETDATA_TETO_CONFERENCIA_GB"
LOG = "conferencias.jsonl"
INTERVALO = 0.25  # segundos entre leituras da memória
ESPERA = 30.0  # segundos entre tentativas de pegar a trava com --esperar
PASSOU_DO_TETO, OCUPADO = 4, 3
# o ambiente documentado das rodadas (CLAUDE.md), com menos threads do polars: cada thread segura um bloco descomprimido
AMBIENTE = {"MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
            "POLARS_MAX_THREADS": "2"}
KEYS = ["company_id", "reference_date", "variable"]
COMPARADAS = ["value_decimal", "value", "status", "formula", "reasons"]


class Ocupado(RuntimeError):
    """Outra conferência ou uma rodada tem a trava de trabalho pesado."""


def caminho_da_trava() -> Path:
    return Path(os.environ.get(TRAVA_ENV) or ENGINE_ROOT / TRAVA)


def teto_gb() -> float:
    return float(os.environ.get(TETO_ENV) or TETO_GB)


def dono_da_trava(caminho: Optional[Path] = None) -> Optional[dict]:
    """Quem tem a trava agora (pid, início, o que roda), ou None quando está livre ou o dono morreu."""
    from marketdata.utils.files import process_alive

    caminho = Path(caminho or caminho_da_trava())
    try:
        dono = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return dono if isinstance(dono, dict) and process_alive(dono.get("pid"), dono.get("started_at")) else None


@contextmanager
def uma_por_vez(oque: str, esperar: bool = False, caminho: Optional[Path] = None, espera: float = ESPERA):
    """A trava de trabalho pesado: uma conferência ou uma rodada por vez no PC. Ocupado quando outro processo vivo a tem (com ``esperar``,
    tenta de novo a cada ``espera`` segundos). A trava de um processo que morreu é retomada (``acquire_pid_lock``)."""
    from marketdata.utils.files import acquire_pid_lock, process_started_at

    caminho = Path(caminho or caminho_da_trava())
    caminho.parent.mkdir(parents=True, exist_ok=True)
    avisado = False
    while True:
        try:
            acquire_pid_lock(caminho)
            break
        except FileExistsError:
            dono = dono_da_trava(caminho) or {}
            texto = f"trabalho pesado em curso: {dono.get('oque', '?')} (pid {dono.get('pid', '?')}, desde {dono.get('desde', '?')}); uma conferência ou rodada por vez"
            if not esperar:
                raise Ocupado(texto) from None
            if not avisado:
                print(f"[conferir {datetime.now():%H:%M:%S}] {texto}: esperando a vez", flush=True)
                avisado = True
            time.sleep(espera)
    pid = os.getpid()
    meu = {"pid": pid, "started_at": process_started_at(pid), "oque": oque, "desde": datetime.now().isoformat(timespec="seconds")}
    caminho.write_text(json.dumps(meu, ensure_ascii=False), encoding="utf-8")
    try:
        yield meu
    finally:
        try:
            if json.loads(caminho.read_text(encoding="utf-8")).get("pid") == pid:
                caminho.unlink(missing_ok=True)
        except (OSError, ValueError):
            pass


def trava_minha(caminho: Optional[Path] = None) -> bool:
    """Se quem tem a trava é este processo ou um ancestral dele (o ``conferir`` que chamou um comando pesado): o trabalho já está na vez."""
    dono = dono_da_trava(caminho)
    if not dono:
        return False
    if dono["pid"] == os.getpid():
        return True
    import psutil

    try:
        return dono["pid"] in {p.pid for p in psutil.Process().parents()}
    except psutil.Error:
        return False


@contextmanager
def na_vez(oque: str, esperar: bool = False, caminho: Optional[Path] = None):
    """A trava de trabalho pesado em volta de um comando pesado do pacote (etapas da ``cadeia-base``, ``formation``, ``prepare-estimation``). Se este
    processo ou um ancestral já a tem, segue sem pegar outra. Fora do PC (sem a pasta das execuções e sem ``MARKETDATA_TRAVA_PESADA``) não há trava."""
    caminho = Path(caminho or caminho_da_trava())
    if (not os.environ.get(TRAVA_ENV) and not caminho.parent.is_dir()) or trava_minha(caminho):
        yield None
        return
    with uma_por_vez(oque, esperar=esperar, caminho=caminho) as meu:
        yield meu


def memoria_da_arvore(pid: int) -> int:
    """Bytes residentes do processo e de todos os descendentes (no Windows, o working set de cada um)."""
    import psutil

    try:
        raiz = psutil.Process(pid)
        processos = [raiz, *raiz.children(recursive=True)]
    except psutil.Error:
        return 0
    total = 0
    for p in processos:
        try:
            total += p.memory_info().rss
        except psutil.Error:
            pass
    return total


class Vigia:
    """Lê a memória da árvore de ``pid`` a cada ``intervalo`` segundos; acima de ``teto_gb``, chama ``ao_passar(bytes)`` uma vez."""

    def __init__(self, pid: int, teto: float, ao_passar, intervalo: float = INTERVALO, ler=memoria_da_arvore):
        self.pid, self.teto, self.ao_passar, self.intervalo, self.ler = pid, teto, ao_passar, intervalo, ler
        self.pico, self.passou = 0, None
        self._parar = threading.Event()
        self._thread = threading.Thread(target=self._rodar, daemon=True)

    def _rodar(self):
        while not self._parar.is_set():
            agora = self.ler(self.pid)
            self.pico = max(self.pico, agora)
            if self.passou is None and agora > self.teto * 1e9:
                self.passou = agora
                self.ao_passar(agora)
            self._parar.wait(self.intervalo)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._parar.set()
        self._thread.join()


def _ambiente(extra: Optional[dict] = None) -> dict:
    env = {**os.environ, **AMBIENTE, **(extra or {})}
    # o filho importa o mesmo marketdata que quem chama (um worktree do PR, por exemplo), não o que estiver instalado
    pacote = str(Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = os.pathsep.join([pacote, *[p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != pacote]])
    return env


def conferir(script: Path, argumentos: Sequence[str] = (), teto: Optional[float] = None, esperar: bool = False, log: Optional[Path] = None,
             cwd: Optional[Path] = None) -> int:
    """Roda ``python script argumentos`` com a trava e o teto. Devolve o código de saída do script, ``PASSOU_DO_TETO`` quando a memória
    passou do teto (a árvore é encerrada) ou ``OCUPADO`` quando outra conferência ou rodada tem a trava (sem ``esperar``)."""
    from marketdata.utils.memory_watchdog import kill_tree

    script = Path(script).resolve()
    teto = teto_gb() if teto is None else float(teto)
    oque = f"conferir {script.name} {' '.join(argumentos)}".strip()
    try:
        with uma_por_vez(oque, esperar=esperar) as meu:
            inicio = time.perf_counter()
            processo = subprocess.Popen([sys.executable, str(script), *argumentos], cwd=str(cwd or Path.cwd()), env=_ambiente())

            def passou(bytes_):
                print(f"[conferir {datetime.now():%H:%M:%S}] memória do script {bytes_ / 1e9:.2f} GB acima do teto de {teto} GB: encerrando", flush=True)
                kill_tree(processo.pid)

            with Vigia(processo.pid, teto, passou) as vigia:
                codigo = processo.wait()
    except Ocupado as e:
        print(f"[conferir] recusado: {e}", flush=True)
        return OCUPADO
    codigo = PASSOU_DO_TETO if vigia.passou is not None else codigo
    registro = {"script": str(script), "argumentos": list(argumentos), "inicio": meu["desde"], "segundos": round(time.perf_counter() - inicio, 1),
                "pico_gb": round(vigia.pico / 1e9, 2), "teto_gb": teto, "codigo": codigo, "passou_do_teto": vigia.passou is not None}
    print(f"[conferir] fim: código {codigo}, pico {registro['pico_gb']} GB (teto {teto} GB), {registro['segundos']} s", flush=True)
    destino = Path(log) if log else caminho_da_trava().parent / LOG
    try:
        with destino.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return codigo


# ---- funções para os scripts de conferência -------------------------------------------------------------------------------------------------

def tarefa(modulo: str, funcao: str, argumentos: Optional[dict] = None, caminho: Optional[Path] = None, cwd: Optional[Path] = None) -> object:
    """``modulo.funcao(**argumentos)`` num processo Python novo, e o resultado (JSON). A memória do processo volta ao sistema quando ele
    termina, então uma companhia não carrega o pico da anterior. ``caminho``: pasta a pôr no começo do sys.path do filho (a do script, para
    uma função do próprio script em um módulo ao lado). Os argumentos e o resultado vão em JSON: caminhos como texto.
    ``cwd``: a pasta de trabalho do filho, para o que se lê por caminho relativo; o código continua o de quem chama, mesmo que ela tenha outro marketdata. O motor tira dali também o sha256
    de alguns dos seus arquivos, para a identidade: a que ele grava é a do marketdata da pasta."""
    with tempfile.TemporaryDirectory(prefix="conferir_") as pasta:
        entrada, saida = Path(pasta) / "entrada.json", Path(pasta) / "saida.json"
        entrada.write_text(json.dumps({"modulo": modulo, "funcao": funcao, "argumentos": argumentos or {}, "caminho": str(caminho) if caminho else None},
                                      ensure_ascii=False, default=str), encoding="utf-8")
        resultado = subprocess.run([sys.executable, "-m", "marketdata.live.conferencia", "_tarefa", str(entrada), str(saida)],
                                   cwd=str(cwd) if cwd else None, env=_ambiente({"PYTHONSAFEPATH": "1"} if cwd else None))
        if resultado.returncode != 0:
            raise RuntimeError(f"tarefa {modulo}.{funcao} falhou (código {resultado.returncode})")
        return json.loads(saida.read_text(encoding="utf-8"))["resultado"]


def _executar_tarefa(entrada: Path, saida: Path) -> None:
    import importlib

    pedido = json.loads(Path(entrada).read_text(encoding="utf-8"))
    if pedido.get("caminho"):
        sys.path.insert(0, pedido["caminho"])
    funcao = getattr(importlib.import_module(pedido["modulo"]), pedido["funcao"])
    resultado = funcao(**pedido["argumentos"])
    Path(saida).write_text(json.dumps({"resultado": resultado}, ensure_ascii=False, default=str), encoding="utf-8")


def _pico_do_processo_gb() -> Optional[float]:
    try:
        import psutil

        info = psutil.Process().memory_info()
        return round(getattr(info, "peak_wset", info.rss) / 1e9, 2)
    except Exception:
        return None


def _aplicar(origem: str, contrato: str, destino: str, mudancas: Optional[str] = None, linhas: int = 2048) -> dict:
    """O passo de ``reintegrate_panel._one``: a partição lida sem referência guardada, o contrato aplicado e gravado em disco enquanto é feito."""
    import polars as pl

    from marketdata.services.analytical_contract import apply_contract_to_parquet
    from marketdata.utils.files import replace_file

    alvo = Path(destino)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    parcial = alvo.with_suffix(".partial.parquet")
    inicio = time.perf_counter()
    total, mudou = apply_contract_to_parquet(pl.read_parquet(origem), contrato, parcial, rows=linhas)
    replace_file(parcial, alvo)
    if mudancas:
        mudou.write_parquet(mudancas)
    return {"destino": str(alvo), "linhas": total, "mudancas": mudancas, "linhas_mudancas": mudou.height,
            "segundos": round(time.perf_counter() - inicio, 1), "pico_gb": _pico_do_processo_gb()}


def aplicar_contrato(origem, contrato, destino, mudancas=None, linhas: int = 2048) -> dict:
    """O contrato (caminho ou dicionário) aplicado à partição ``origem`` num processo novo, como a reintegração da rodada: a saída vai a
    ``destino`` (parquet) e as mudanças a ``mudancas`` (opcional). Devolve linhas, segundos e o pico do processo. Leia a saída com
    ``pl.scan_parquet(destino).select(...)``, só com as colunas que a conferência usa. Mesmo resultado que ``apply_contract``."""
    with tempfile.TemporaryDirectory(prefix="conferir_contrato_") as pasta:
        if isinstance(contrato, dict):
            caminho = Path(pasta) / "contrato.json"
            caminho.write_text(json.dumps(contrato, ensure_ascii=False), encoding="utf-8")
            contrato = caminho
        return tarefa("marketdata.live.conferencia", "_aplicar", {"origem": str(origem), "contrato": str(contrato), "destino": str(destino),
                                                                  "mudancas": str(mudancas) if mudancas else None, "linhas": linhas})


def _normalizadas(caminho, chaves: list, colunas: list, filtro=None):
    import polars as pl

    lido = pl.scan_parquet(caminho)
    nomes = lido.collect_schema()
    lido = lido.select([c for c in chaves + colunas if c in nomes])
    if filtro is not None:
        lido = lido.filter(filtro)
    expressoes = []
    for c in colunas:
        if c not in nomes:
            expressoes.append(pl.lit(None, dtype=pl.String).alias(c))
        elif isinstance(nomes[c], pl.List):
            expressoes.append(pl.col(c).cast(pl.List(pl.String)).list.sort().list.join(";").alias(c))
        else:
            expressoes.append(pl.col(c).cast(pl.String).alias(c))
    return lido.with_columns(expressoes).collect()


def comparar_celulas(a, b, chaves: Sequence[str] = KEYS, colunas: Sequence[str] = COMPARADAS, filtro=None, exemplos: int = 5) -> dict:
    """Duas saídas (parquet) célula a célula, lendo só as chaves e as colunas comparadas (nunca a linhagem inteira). Listas são comparadas
    ordenadas; valores como texto. Devolve linhas de cada lado, células sem par, células diferentes por coluna e exemplos."""
    import polars as pl

    chaves, colunas = list(chaves), list(colunas)
    x, y = _normalizadas(a, chaves, colunas, filtro), _normalizadas(b, chaves, colunas, filtro)
    junto = x.join(y, on=chaves, how="full", coalesce=True, suffix="@b", nulls_equal=True)
    so_a = x.join(y, on=chaves, how="anti", nulls_equal=True).height
    so_b = y.join(x, on=chaves, how="anti", nulls_equal=True).height
    difere = {c: junto.filter(~pl.col(c).eq_missing(pl.col(c + "@b"))).height for c in colunas}
    alguma = junto.filter(pl.any_horizontal([~pl.col(c).eq_missing(pl.col(c + "@b")) for c in colunas]))
    return {"linhas_a": x.height, "linhas_b": y.height, "so_a": so_a, "so_b": so_b, "diferentes": alguma.height, "por_coluna": difere,
            "exemplos": alguma.head(exemplos).rows()}


def main(argv: Optional[Sequence[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["_tarefa"]:
        _executar_tarefa(Path(argv[1]), Path(argv[2]))
        return 0
    parser = argparse.ArgumentParser(prog="python -m marketdata conferir", description=__doc__.split("\n\n")[0])
    adicionar_argumentos(parser)
    return executar(parser.parse_args(argv))


def adicionar_argumentos(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("script", type=Path, help="o script da conferência")
    parser.add_argument("argumentos", nargs=argparse.REMAINDER, help="os argumentos do script")
    parser.add_argument("--teto", type=float, default=None, help=f"teto de memória da árvore do script, em GB (padrão {TETO_GB}, ou {TETO_ENV})")
    parser.add_argument("--esperar", action="store_true", help="esperar a vez quando outra conferência ou rodada tem a trava, em vez de recusar")
    parser.add_argument("--log", type=Path, default=None, help=f"arquivo jsonl do registro (padrão: {LOG} ao lado da trava)")


def executar(args) -> int:
    return conferir(args.script, args.argumentos, teto=args.teto, esperar=args.esperar, log=args.log)


if __name__ == "__main__":
    sys.exit(main())
