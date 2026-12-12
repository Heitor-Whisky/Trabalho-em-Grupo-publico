"""Os insumos declarados de cada etapa da cadeia, e a vigia que para a etapa quando ela abre arquivo fora da declaração.

Por que: até 12/12/2026 ninguém sabia, sem rodar, o que a cadeia lia. Scripts montavam caminhos por partes e carregavam scripts antigos por caminho de
arquivo; a reorganização de 12/12/2026 tirou do master pastas que a base lia e só a rodada descobriu (PRs 69 e 71). Aqui cada etapa declara o que
lê, por grupos com nome (``GRUPOS``), e a vigia confere cada abertura de arquivo da etapa contra essa lista.

O que conta como insumo: todo arquivo aberto para leitura dentro de data/, examples/ e config/ do projeto, ou dentro do motor (C:/motor_execucoes).
O código (marketdata, bibliotecas) não conta: ele entra pela identidade e pelo commit. As aberturas são vistas por dois caminhos: o gancho de auditoria
do Python (evento "open", que cobre open, pathlib e pandas) e as funções de leitura do polars, que abrem o arquivo em Rust, fora do gancho.

Com ``exigir=True`` (o padrão) uma abertura fora da declaração para a etapa com SystemExit; com ``exigir=False`` só registra. Em qualquer caso a lista
das aberturas vai para <recibos>/aberturas/<etapa>.csv (passo, via, caminho, declarado).
"""
import csv
import sys
from contextlib import contextmanager
from pathlib import Path

from marketdata.cadeia_base.comum import STAGES, read_json

POLARS_READERS = ("read_parquet", "scan_parquet", "read_csv", "scan_csv", "read_parquet_schema", "read_ipc", "scan_ipc")

# cada etapa: os grupos de insumos que ela pode ler (além dos próprios recibos e do que ela mesma gravou, sempre)
ETAPAS = {
    "preflight": ["catalogo", "paineis", "recibos_dos_paineis", "base_anterior", "cadeia_anterior", "rodada", "curadas", "linhagem_da_cadeia"],
    "celulas-painel": ["catalogo", "congelados", "paineis", "recibos_dos_paineis", "regras", "rodada_publicacao"],
    "configurar-formacao": ["catalogo", "congelados", "paineis", "cadeia_anterior", "insumos_da_formacao_anterior", "saida_da_formacao"],
    "comparar-formacao": ["catalogo", "congelados", "paineis", "cadeia_anterior", "staging"],
    "controle-marcas": ["catalogo", "congelados", "cadeia_anterior", "rodada_anterior", "curadas", "linhagem_da_cadeia"],
    "camadas": ["catalogo", "congelados", "paineis", "recibos_dos_paineis", "regras", "rodada", "cadeia_anterior", "staging", "curadas", "linhagem_da_cadeia"],
    "configurar-base": ["catalogo", "congelados", "paineis", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior"],
    "trava": ["catalogo", "congelados", "paineis", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior"],
    "copiar": ["catalogo", "congelados", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior"],
}


def _paths(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _paths(v)
    elif isinstance(value, list):
        for v in value:
            yield from _paths(v)
    elif isinstance(value, str) and ("/" in value or "\\" in value):
        yield value


def grupos(c) -> dict:
    """{grupo: (arquivos, pastas)}: os caminhos de cada grupo, tirados da configuração da cadeia e dos documentos que ela já aprovou (o recibo do
    painel, as configurações da rodada, a configuração da formação e da base anteriores)."""
    def cfg_inputs(path):
        if not Path(path).exists():
            return []
        return [c.path(p) for p in _paths(read_json(path).get("inputs", {}))]
    out = {
        "catalogo": ([c.CATALOG], []),
        "paineis": ([c.PANEL, c.OLD_PANEL, c.DOCUMENTS, c.LINEAGE, c.CHANGES, c.DICTIONARY], []),
        "recibos_dos_paineis": ([c.RECEIPT, c.LIVE / c.PREVIOUS / "release.json"], []),
        "regras": ([], [c.LIVE / "regras_release", c.LIVE / "regras_curadas.json"]),
        "base_anterior": ([], [c.OLD_BASE]),
        "cadeia_anterior": ([], [c.OLD_CHAIN, c.OLD_STAGING]),
        "rodada": ([], [c.RUN]),
        "rodada_publicacao": ([], [c.PUBLICATION]),
        "rodada_anterior": ([c.LIVE / c.OLD_RUN_LABEL / "documentos.parquet", c.LIVE / c.OLD_RUN_LABEL / "linhagem_pit.parquet"],
                            [c.OLD_RUN / "pit/reintegrado"]),
        "staging": ([], [c.BASE_STAGING]),
        "saida_da_formacao": ([], [c.FORMATION]),
        "curadas": (c.curated_files(), []),
        "linhagem_da_cadeia": ([c.LINEAGE_CONFIG], []),
        "insumos_da_formacao_anterior": ([p for r in ("A", "B") for p in cfg_inputs(c.OLD_FORMATION / r / "formacao.json")], []),
        "insumos_da_base_anterior": (cfg_inputs(c.OLD_BASE / "base_rodada.json"), []),
    }
    pre = c.O / "preflight.json"
    frozen = list(read_json(pre).get("checagens", {}).get("congelados", {}).get("sha256", {})) if pre.exists() else []
    out["congelados"] = ([c.path(p) for p in frozen], [])
    # o que a rodada aponta fora da própria pasta: a lista de documentos do reapresentado e as contas candidatas
    if c.RUN_RESTATED.exists():
        out["rodada"][0].append(c.path(read_json(c.RUN_RESTATED)["documents"]))
    if c.RUN_PIT.exists():
        out["rodada"][0].extend(c.path(s["accounts"]) for s in read_json(c.RUN_PIT)["stages"] if s.get("name") in STAGES)
    return out


def _norm(path) -> str:
    return str(Path(path).resolve()).replace("\\", "/").casefold().rstrip("/")


class Vigia:
    """O que uma etapa pode ler, e o registro do que ela leu."""

    def __init__(self, c, etapa: str, exigir: bool = True):
        if etapa not in ETAPAS:
            raise SystemExit(f"etapa desconhecida: {etapa} (conhecidas: {sorted(ETAPAS)})")
        self.c, self.etapa, self.exigir, self.ativa = c, etapa, exigir, False
        g = grupos(c)
        files, folders = [], [c.O]
        for name in ETAPAS[etapa]:
            f, d = g[name]
            files += f
            folders += d
        self.files = {_norm(p) for p in files}
        self.folders = [_norm(p) for p in folders]
        # dados do projeto (data, examples, config) e o motor; o resto do projeto é código, mesmo quando o projeto está dentro do motor
        self.watched = [_norm(c.ROOT / d) for d in ("data", "examples", "config")]
        self.engine, self.root = _norm(c.ENGINE), _norm(c.ROOT)
        self.aberturas, self.fora = [], []
        self.escritos = set()  # o que a etapa gravou por open(): reler a própria saída não é insumo

    def declarado(self, path) -> bool:
        p = _norm(path)
        return p in self.files or any(p == d or p.startswith(d + "/") for d in self.folders)

    def vigiado(self, path) -> bool:
        p = _norm(path)
        inside = lambda roots: any(p == d or p.startswith(d + "/") for d in roots)
        if inside(self.watched):
            return True
        # no motor e no projeto ao mesmo tempo: vale a pasta mais funda (projeto dentro do motor = código; motor dentro do projeto = dado)
        return inside([self.engine]) and (not inside([self.root]) or len(self.engine) > len(self.root))

    def ver(self, via: str, path) -> None:
        if not self.ativa or path is None or isinstance(path, int):
            return
        try:
            text = str(path if not isinstance(path, bytes) else path.decode())
        except Exception:
            return
        if not text or text.startswith(("<", "http://", "https://")) or not self.vigiado(text):
            return
        ok = self.declarado(text) or _norm(text) in self.escritos
        self.aberturas.append((self.etapa, via, Path(text).resolve().as_posix(), ok))
        if not ok:
            self.fora.append(text)
            if self.exigir:
                self.ativa = False  # a parada não deve disparar a vigia de novo
                raise SystemExit(f"a etapa {self.etapa} abriu um arquivo fora dos insumos declarados: {text} (marketdata/cadeia_base/insumos.py)")

    def gravar(self) -> Path:
        out = self.c.O / "aberturas" / f"{self.etapa}.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = sorted(set(self.aberturas))
        with open(out, "w", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(["etapa", "via", "caminho", "declarado"])
            w.writerows(rows)
        return out


_ATUAL = []  # a vigia ativa (o gancho de auditoria não se remove: ele consulta esta lista)


def _gancho(event, args):
    if event == "open" and _ATUAL and _ATUAL[-1].ativa:
        path, mode = args[0], args[1] if len(args) > 1 else "r"
        if mode is None or not any(ch in str(mode) for ch in "wax+"):
            _ATUAL[-1].ver("python", path)
        elif not isinstance(path, int):
            try:
                _ATUAL[-1].escritos.add(_norm(path if not isinstance(path, bytes) else path.decode()))
            except Exception:
                pass


_GANCHO = []


@contextmanager
def vigiar(c, etapa: str, exigir: bool = True):
    """Roda o corpo com a vigia da etapa ligada; grava aberturas/<etapa>.csv no fim, aprovado ou não."""
    import polars as pl

    if not _GANCHO:
        sys.addaudithook(_gancho)
        _GANCHO.append(True)
    vigia = Vigia(c, etapa, exigir)
    originals = {}
    for name in POLARS_READERS:
        fn = getattr(pl, name, None)
        if fn is None:
            continue
        originals[name] = fn

        def wrapped(source, *args, _fn=fn, _name=name, **kwargs):
            for item in (source if isinstance(source, (list, tuple)) else [source]):
                if isinstance(item, (str, Path)):
                    vigia.ver(f"polars.{_name}", item)
            return _fn(source, *args, **kwargs)
        setattr(pl, name, wrapped)
    _ATUAL.append(vigia)
    vigia.ativa = True
    try:
        yield vigia
    finally:
        vigia.ativa = False
        _ATUAL.remove(vigia)
        for name, fn in originals.items():
            setattr(pl, name, fn)
        vigia.gravar()
