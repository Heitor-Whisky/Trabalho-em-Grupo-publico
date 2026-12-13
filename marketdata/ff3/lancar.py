"""Roda uma etapa da FF3 (um script de ``etapas/`` ou ``camada/``) como o ``run_all.py`` do FF3 rodava: como programa principal, com a pasta do script
no começo do ``sys.path`` (``import comum`` acha o ``comum.py`` da mesma pasta), e com a vigia dos insumos ligada.

Este arquivo não importa o marketdata: a etapa roda no interpretador da configuração (o do FF3) sem carregar nada além do que o script do FF3 carregava.
O executor (``marketdata/ff3/executar.py``) põe no ambiente:

- ``MARKETDATA_FF3_CAMINHOS``: a configuração resolvida (JSON), que ``etapas/comum.py``, ``etapas/versao.py`` e ``camada/comum.py`` leem;
- ``MARKETDATA_FF3_VIGIA``: o arquivo da vigia (JSON; arquivo e não variável, porque a lista passa do limite de uma variável no Windows): ``declarados`` (arquivos e pastas que a etapa pode ler, além da pasta de saída), ``codigo`` (pastas de código,
  que não são insumo), ``registro`` (o CSV das aberturas) e ``exigir`` (parar na primeira abertura fora da declaração).

A vigia vê as aberturas por dois caminhos, como a da cadeia da base (``marketdata/cadeia_base/insumos.py``): o gancho de auditoria do Python (evento
"open": open, pathlib, zipfile, pandas) e os leitores do polars (``read_*`` e ``scan_*``), que abrem o arquivo fora do gancho. Abrir para gravar não é
insumo; reler o que a etapa gravou também não.

Uso (pelo executor): ``python lancar.py <script.py>``.
"""
import csv
import json
import os
import runpy
import sys
from pathlib import Path


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p))).replace("\\", "/").rstrip("/")


SISTEMA = ("/usr", "/lib", "/lib64", "/bin", "/sbin", "/etc", "/proc", "/sys", "/dev", "/run", "/System", "/Library")


def raizes_de_codigo() -> list:
    """As pastas de código deste interpretador (o das etapas): a instalação do Python, as bibliotecas e as pastas do sistema. Não são insumo."""
    import site
    import sysconfig
    out = [x for x in {sys.prefix, sys.base_prefix, sys.exec_prefix, *sysconfig.get_paths().values()} if x]
    try:
        out += site.getsitepackages() + [site.getusersitepackages()]
    except AttributeError:
        pass
    if os.environ.get("SystemRoot"):
        out.append(os.environ["SystemRoot"])
    if os.name != "nt":
        out += list(SISTEMA)
    return out


class Vigia:
    def __init__(self, spec: dict):
        # um caminho declarado é um arquivo (conjunto, busca direta) ou uma pasta (o que termina em "/", ou existe como pasta)
        self.arquivos, self.pastas = set(), []
        for p in spec["declarados"]:
            (self.pastas.append if str(p).endswith(("/", "\\")) or os.path.isdir(p) else self.arquivos.add)(_norm(p))
        self.codigo = [_norm(p) for p in spec["codigo"] + raizes_de_codigo()]
        self.registro = Path(spec["registro"])
        self.exigir = bool(spec["exigir"])
        self.aberturas, self.fora, self.escritos = {}, [], set()
        self.ativa = True

    def _dentro(self, p: str, raizes) -> bool:
        return any(p == r or p.startswith(r + "/") for r in raizes)

    def ver(self, via: str, caminho) -> None:
        if not self.ativa or caminho is None or isinstance(caminho, int):
            return
        try:
            texto = os.fsdecode(caminho) if isinstance(caminho, (bytes, os.PathLike)) else str(caminho)
        except Exception:
            return
        if not texto or texto.startswith(("<", "http://", "https://")):
            return
        p = _norm(texto)
        if self._dentro(p, self.codigo) or os.path.isdir(texto):
            return
        ok = p in self.escritos or p in self.arquivos or self._dentro(p, self.pastas)
        self.aberturas.setdefault((via, p), ok)
        if not ok:
            self.fora.append(texto)
            if self.exigir:
                self.ativa = False
                raise SystemExit(f"a etapa abriu um arquivo fora dos insumos declarados: {texto} (marketdata/ff3/lancar.py)")

    def gravou(self, caminho) -> None:
        try:
            self.escritos.add(_norm(os.fsdecode(caminho) if isinstance(caminho, (bytes, os.PathLike)) else str(caminho)))
        except Exception:
            pass

    def gravar(self) -> None:
        self.registro.parent.mkdir(parents=True, exist_ok=True)
        with open(self.registro, "w", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(["via", "caminho", "declarado"])
            w.writerows(sorted((via, p, ok) for (via, p), ok in self.aberturas.items()))
        resumo = {"modo": "exigir" if self.exigir else "so_registrar", "aberturas": len(self.aberturas),
                  "fora": len({p for (_v, p), ok in self.aberturas.items() if not ok}), "limpa": self.exigir and not self.fora}
        self.registro.with_suffix(".json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1) + "\n", encoding="utf8")


def _escrita(mode, flags) -> bool:
    if mode is not None:
        return any(ch in str(mode) for ch in "wax+")
    return isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND))


def instalar(vigia: Vigia) -> None:
    def gancho(event, args):
        if event == "open" and vigia.ativa:
            caminho, mode, flags = args[0], args[1] if len(args) > 1 else "r", args[2] if len(args) > 2 else None
            if isinstance(caminho, int):
                return
            if _escrita(mode, flags):
                vigia.gravou(caminho)
            else:
                vigia.ver("python", caminho)
    sys.addaudithook(gancho)
    try:
        import polars as pl
    except ImportError:
        return
    for nome in sorted(n for n in dir(pl) if n.startswith(("read_", "scan_")) and callable(getattr(pl, n))):
        fn = getattr(pl, nome)

        def leitor(*args, _fn=fn, _nome=nome, **kwargs):
            fonte = args[0] if args else next((kwargs[k] for k in ("source", "file", "path") if k in kwargs), None)
            for item in (fonte if isinstance(fonte, (list, tuple)) else [fonte]):
                if isinstance(item, (str, Path)):
                    vigia.ver(f"polars.{_nome}", item)
            return _fn(*args, **kwargs)
        leitor.__name__ = nome
        setattr(pl, nome, leitor)
    for cls in (pl.DataFrame, pl.LazyFrame):
        for nome in [n for n in dir(cls) if n.startswith(("write_", "sink_")) and callable(getattr(cls, n))]:
            fn = getattr(cls, nome)

            def escritor(self, *args, _fn=fn, **kwargs):
                alvo = args[0] if args else next((kwargs[k] for k in ("file", "path", "target") if k in kwargs), None)
                if isinstance(alvo, (str, Path)):
                    vigia.gravou(alvo)
                return _fn(self, *args, **kwargs)
            escritor.__name__ = nome
            setattr(cls, nome, escritor)


def main(argv) -> int:
    script = Path(argv[1]).resolve()
    with open(os.environ["MARKETDATA_FF3_VIGIA"], encoding="utf8") as f:
        vigia = Vigia(json.load(f))
    instalar(vigia)
    sys.path[0] = str(script.parent)  # a pasta do script no lugar da deste lançador, como "python <script>"
    sys.argv = [str(script)]
    codigo = 0
    try:
        runpy.run_path(str(script), run_name="__main__")
    except SystemExit as e:
        codigo = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if e.code not in (None, 0):
            print(e.code if not isinstance(e.code, int) else f"saída {e.code}", file=sys.stderr)
    finally:
        vigia.ativa = False
        vigia.gravar()
    if vigia.fora and vigia.exigir and codigo == 0:
        codigo = 3  # a parada da vigia foi engolida no caminho: a etapa sai com erro mesmo assim
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv))
