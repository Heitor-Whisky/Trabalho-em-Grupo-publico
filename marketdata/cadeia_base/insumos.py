"""Os insumos declarados de cada etapa da cadeia, e a vigia que para a etapa quando ela abre arquivo fora da declaração.

Por que: até 12/12/2026 ninguém sabia, sem rodar, o que a cadeia lia. Scripts montavam caminhos por partes e carregavam scripts antigos por caminho de
arquivo; a reorganização de 12/12/2026 tirou do master pastas que a base lia e só a rodada descobriu (PRs 69 e 71). Aqui cada etapa declara o que
lê, por grupos com nome (``GRUPOS``), e a vigia confere cada abertura de arquivo da etapa contra essa lista.

O que conta como insumo: todo arquivo aberto para leitura que não é código (regra invertida, revisão independente do PR 74: antes só data/, examples/,
config/ e o motor eram vigiados, e um arquivo em outra pasta passava sem registro). Código é o checkout do projeto e o do código fora de data/,
versionado/ (o dado rastreado, antes em data/; 13/12/2026), examples/ e config/, a instalação do Python e as bibliotecas (prefixos e sys.path) e as pastas do sistema; ele entra pela identidade e pelo commit.
Quando um arquivo está em mais de uma dessas pastas vale a mais funda (projeto dentro do motor = código; motor dentro do projeto = dado). As aberturas
são vistas por dois caminhos: o gancho de auditoria do Python (evento "open", que cobre open, pathlib e pandas) e os leitores do polars (todo read_* e
scan_*) e do pyarrow.parquet, que abrem o arquivo fora do gancho. Não são vistos: duckdb e subprocessos. As duas etapas do motor (``formation`` e
``prepare-estimation``) rodam fora da vigia: os insumos delas valem pelo manifest que o motor grava.

Com ``exigir=True`` (o padrão) uma abertura fora da declaração para a etapa com SystemExit, e o comando sai com erro mesmo se a parada for engolida no
caminho; com ``exigir=False`` (``--so-registrar``) só registra. Em qualquer caso a lista das aberturas vai para <recibos>/aberturas/<etapa>.csv (passo,
via, caminho, declarado) e o resumo para <recibos>/aberturas/<etapa>.json (modo, fora, limpa); recontar-cenarios grava um registro por lado (<etapa>-a, <etapa>-b). A cópia recusa a base se alguma etapa não está limpa.
"""
import csv
import json
import sys
from contextlib import contextmanager
from pathlib import Path

from marketdata.cadeia_base.comum import STAGES, read_json



def polars_readers(pl) -> list:
    """Todo leitor do polars (read_* e scan_*), pelo prefixo: um leitor novo de uma versão do polars entra sozinho (revisão independente do PR 74, M3)."""
    return sorted(n for n in dir(pl) if n.startswith(("read_", "scan_")) and callable(getattr(pl, n)))


# leitores do pyarrow que não passam pelo open() do Python (C++): (módulo, função)
PYARROW_READERS = (("pyarrow.parquet", "read_table"), ("pyarrow.parquet", "read_schema"), ("pyarrow.parquet", "read_metadata"))

# cada etapa: os grupos de insumos que ela pode ler (além dos próprios recibos e do que ela mesma gravou, sempre)
ETAPAS = {
    "preflight": ["catalogo", "paineis", "recibos_dos_paineis", "base_anterior", "cadeia_anterior", "rodada", "curadas", "linhagem_da_cadeia"],
    "celulas-painel": ["catalogo", "congelados", "paineis", "recibos_dos_paineis", "regras", "rodada_publicacao"],
    "configurar-formacao": ["catalogo", "congelados", "paineis", "cadeia_anterior", "insumos_da_formacao_anterior", "saida_da_formacao"],
    "comparar-formacao": ["catalogo", "congelados", "paineis", "cadeia_anterior", "staging"],
    "controle-marcas": ["catalogo", "congelados", "cadeia_anterior", "rodada_anterior", "curadas", "linhagem_da_cadeia"],
    "camadas": ["catalogo", "congelados", "paineis", "recibos_dos_paineis", "regras", "rodada", "cadeia_anterior", "staging", "curadas", "linhagem_da_cadeia"],
    "configurar-base": ["catalogo", "congelados", "paineis", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior", "correcoes_novas"],
    "recontar-cenarios": ["catalogo", "congelados", "paineis", "base_anterior", "staging", "insumos_da_base_anterior", "insumos_da_base_nova", "capturas",
                          "causas_do_estresse"],
    "recalcular-marcas": ["catalogo", "congelados", "paineis", "recibos_dos_paineis", "regras", "rodada", "rodada_publicacao", "rodada_anterior", "base_anterior",
                          "cadeia_anterior", "staging", "capturas"],
    "trava": ["catalogo", "congelados", "paineis", "recibos_dos_paineis", "regras", "rodada_publicacao", "rodada_anterior", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior"],
    "configurar-capitalizacao": ["catalogo", "congelados", "paineis", "rodada_publicacao", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior",
                                 "insumos_da_formacao_anterior", "capitalizacao_nova"],
    "conferir-formacao-capitalizacao": ["catalogo", "congelados", "staging", "insumos_da_formacao_anterior", "capitalizacao_nova"],
    "conferir-capitalizacao": ["catalogo", "congelados", "staging", "insumos_da_formacao_anterior", "capitalizacao_nova"],
    "configurar-mercado": ["catalogo", "congelados", "paineis", "rodada_publicacao", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior",
                           "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido"],
    "conferir-formacao-mercado": ["catalogo", "congelados", "staging", "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido"],
    "conferir-mercado": ["catalogo", "congelados", "staging", "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido"],
    "configurar-retornos": ["catalogo", "congelados", "paineis", "rodada_publicacao", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior",
                            "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido", "retornos_novos"],
    "conferir-formacao-retornos": ["catalogo", "congelados", "staging", "insumos_da_base_anterior", "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido", "retornos_novos"],
    "conferir-retornos": ["catalogo", "congelados", "staging", "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido", "retornos_novos"],
    "configurar-sinais": ["catalogo", "congelados", "paineis", "rodada_publicacao", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior",
                          "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido", "retornos_novos"],
    "conferir-formacao-sinais": ["catalogo", "congelados", "staging", "insumos_da_base_anterior", "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido", "retornos_novos"],
    "conferir-sinais": ["catalogo", "congelados", "staging", "insumos_da_formacao_anterior", "capitalizacao_nova", "mercado_estendido", "retornos_novos"],
    "configurar-decisoes": ["catalogo", "congelados", "paineis", "rodada_publicacao", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior", "capitalizacao_nova",
                            "mercado_estendido", "retornos_novos", "textos_do_dicionario"],
    "conferir-decisoes": ["catalogo", "congelados", "paineis", "rodada_publicacao", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior",
                          "capitalizacao_nova", "mercado_estendido", "retornos_novos", "textos_do_dicionario"],
    "copiar": ["catalogo", "congelados", "base_anterior", "cadeia_anterior", "staging", "insumos_da_base_anterior", "saida_da_copia", "capitalizacao_nova",
               "mercado_estendido", "retornos_novos"],
}
# as etapas que só rodam com a chave delas na configuração da cadeia (capitalizacao_nova, mercado_estendido, retornos_novos, sinais_b3, decisoes_da_base)
ETAPAS_CAPITALIZACAO = ("configurar-capitalizacao", "conferir-formacao-capitalizacao", "conferir-capitalizacao")
ETAPAS_MERCADO = ("configurar-mercado", "conferir-formacao-mercado", "conferir-mercado")
ETAPAS_RETORNOS = ("configurar-retornos", "conferir-formacao-retornos", "conferir-retornos")
ETAPAS_SINAIS = ("configurar-sinais", "conferir-formacao-sinais", "conferir-sinais")
ETAPAS_DECISOES = ("configurar-decisoes", "conferir-decisoes")


def _paths(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _paths(v)
    elif isinstance(value, list):
        for v in value:
            yield from _paths(v)
    elif isinstance(value, str) and ("/" in value or "\\" in value):
        yield value


def _capturas(c) -> Path:
    from marketdata.cadeia_base.recalcular_marcas import capture_folder
    return capture_folder(c)


def _causas_do_estresse() -> tuple:
    from marketdata.validation.research_gate import _causes_registry
    path = _causes_registry(None)
    return ([path] if path else [], [])


def _capitalizacao_nova(c) -> list:
    from marketdata.cadeia_base.capitalizacao import DIFFERENCES, RULES, ligada
    files = list(ligada(c).values())
    if not files:
        return []
    manifest = files[0].parent / "manifest.json"
    rules = ((read_json(manifest).get("regras") or {}).get(RULES) or {}).get("caminho") if manifest.exists() else None
    return [*files, manifest, files[0].parent / DIFFERENCES, *([c.path(rules)] if rules else [])]


def _mercado_estendido(c) -> list:
    from marketdata.cadeia_base.mercado import declared_files
    return declared_files(c)


def _retornos_novos(c) -> list:
    from marketdata.cadeia_base.retornos import ligada
    files = ligada(c)
    return [files[k] for k in ("registro", "declaracao", "parcelas", "direitos") if k in files] + files.get("series_b3", [])


def grupos(c) -> dict:
    """{grupo: (arquivos, pastas)}: os caminhos de cada grupo, tirados da configuração da cadeia e dos documentos que ela já aprovou (o recibo do
    painel, as configurações da rodada, a configuração da formação e da base anteriores)."""
    def cfg_inputs(path):
        if not Path(path).exists():
            return []
        found = [c.path(p) for p in _paths(read_json(path).get("inputs", {}))]
        # a preparação lê o dicionário do release ao lado dos documentos que a configuração cita (lado A da recontagem: data/live/rodada4), e o portão de
        # qualidade, o que está ao lado do painel (scale_panel)
        return found + [p.with_name("dicionario.parquet") for p in found if p.name in ("documentos.parquet", "painel_fundamentos.parquet")]
    out = {
        "catalogo": ([c.CATALOG], []),
        "paineis": ([c.PANEL, c.OLD_PANEL, c.DOCUMENTS, c.LINEAGE, c.CHANGES, c.DICTIONARY], []),
        "recibos_dos_paineis": ([c.RECEIPT, c.LIVE / c.PREVIOUS / "release.json"], []),
        "regras": ([c.CURATED_LIVE / "versao_substituida.json"], [c.CURATED_LIVE / "regras_release", c.CURATED_LIVE / "regras_curadas.json", c.CURATED_LIVE / "datas_de_prova.json"]),
        "base_anterior": ([], [c.OLD_BASE]),
        "correcoes_novas": ([c.NEW_CORRECTIONS] if c.NEW_CORRECTIONS else [], []),
        "cadeia_anterior": ([], [c.OLD_CHAIN, c.OLD_STAGING]),
        "rodada": ([], [c.RUN]),
        "rodada_publicacao": ([], [c.PUBLICATION]),
        "rodada_anterior": ([c.LIVE / c.OLD_RUN_LABEL / "documentos.parquet", c.LIVE / c.OLD_RUN_LABEL / "linhagem_pit.parquet"],
                            [c.OLD_RUN / "pit/reintegrado"]),
        "staging": ([], [c.BASE_STAGING]),
        "saida_da_formacao": ([], [c.FORMATION]),
        # a cópia relê o que copiou para conferir o sha256; no Windows o copytree grava pelo sistema (CopyFile), fora do gancho de auditoria
        "saida_da_copia": ([], [c.NEW_BASE, c.NEW_BASE.with_name(c.NEW_BASE.name + ".partial")]),
        "curadas": (c.curated_files(), []),
        "linhagem_da_cadeia": ([c.LINEAGE_CONFIG], []),
        "insumos_da_formacao_anterior": ([p for r in ("A", "B") for p in cfg_inputs(c.OLD_FORMATION / r / "formacao.json")], []),
        "insumos_da_base_anterior": (cfg_inputs(c.OLD_BASE / "base_rodada.json"), []),
        "insumos_da_base_nova": (cfg_inputs(c.RUN_BASE / "base.json"), []),
        "capturas": ([], [_capturas(c)]),
        # o portão de qualidade, no fim da preparação, lê o registro das causas dos controles de estresse
        "causas_do_estresse": _causas_do_estresse(),
        "capitalizacao_nova": (_capitalizacao_nova(c), []),
        "mercado_estendido": (_mercado_estendido(c), []),
        "retornos_novos": (_retornos_novos(c), []),
        "textos_do_dicionario": ([c.path(c.raw["textos_do_dicionario"])] if c.raw.get("textos_do_dicionario") else [], []),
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


SISTEMA = ("/usr", "/lib", "/lib64", "/bin", "/sbin", "/etc", "/proc", "/sys", "/dev", "/run", "/System", "/Library")  # e, no Windows, %SystemRoot%


def rotulos(c) -> list:
    """[(pasta, é_dado)]: o que a vigia sabe de cada pasta. Dado: data/, versionado/, examples/ e config/ do projeto e do checkout do código, e o motor. Código: o
    resto dos dois checkouts, o Python e as bibliotecas (prefixos, site-packages, sys.path) e as pastas do sistema."""
    import os
    import site
    import sysconfig

    from marketdata.cadeia_base.comum import CODE_ROOT

    roots = [Path(c.ROOT), CODE_ROOT]
    data = [r / d for r in roots for d in ("data", "versionado", "examples", "config")] + [Path(c.ENGINE)]
    code = list(roots) + [Path(x) for x in {sys.prefix, sys.base_prefix, sys.exec_prefix, *sysconfig.get_paths().values()} if x]
    try:
        code += [Path(x) for x in site.getsitepackages() + [site.getusersitepackages()]]
    except AttributeError:  # virtualenv antigo sem getsitepackages
        pass
    if os.environ.get("SystemRoot"):
        code.append(Path(os.environ["SystemRoot"]))
    if os.name != "nt":
        code += [Path(x) for x in SISTEMA]
    # sys.path também é código, menos o que contém o projeto ou o motor inteiro (um "" ou "/" no caminho apagaria a vigia)
    anchors = [_norm(p) for p in data]
    for entry in sys.path:
        if entry:
            e = _norm(entry)
            if not any(a == e or a.startswith(e + "/") for a in anchors):
                code.append(Path(entry))
    out = {}
    for p, dado in [(p, False) for p in code] + [(p, True) for p in data]:  # dado depois: na mesma pasta, dado vence
        out[_norm(p)] = dado
    return sorted(out.items())


class Vigia:
    """O que uma etapa pode ler, e o registro do que ela leu."""

    def __init__(self, c, etapa: str, exigir: bool = True, registro: str = None):
        if etapa not in ETAPAS:
            raise SystemExit(f"etapa desconhecida: {etapa} (conhecidas: {sorted(ETAPAS)})")
        self.c, self.etapa, self.exigir, self.ativa = c, etapa, exigir, False
        self.registro = registro or etapa  # o nome do registro: a etapa, ou a etapa e o lado (recontar-cenarios-a, -b)
        g = grupos(c)
        files, folders = [c.arquivo], [c.O]  # a configuração da cadeia entra na identidade de todo recibo
        for name in ETAPAS[etapa]:
            f, d = g[name]
            files += f
            folders += d
        self.files = {_norm(p) for p in files}
        self.folders = [_norm(p) for p in folders]
        # pastas com rótulo (dado ou código); a mais funda que contém o arquivo decide, e arquivo fora de todas é dado
        self.rotulos = rotulos(c)
        self.aberturas, self.fora = [], []
        self.escritos = set()  # o que a etapa gravou por open(): reler a própria saída não é insumo

    def declarado(self, path) -> bool:
        p = _norm(path)
        return p in self.files or any(p == d or p.startswith(d + "/") for d in self.folders)

    def vigiado(self, path) -> bool:
        p = _norm(path)
        hits = [(len(d), dado) for d, dado in self.rotulos if p == d or p.startswith(d + "/")]
        return max(hits)[1] if hits else True

    def gravou(self, path) -> None:
        """O que a etapa grava (open para escrever, ou um escritor do polars) ela pode reler: não é insumo."""
        try:
            self.escritos.add(_norm(path if not isinstance(path, bytes) else path.decode()))
        except Exception:
            pass

    def ver(self, via: str, path) -> None:
        if not self.ativa or path is None or isinstance(path, int):
            return
        try:
            text = str(path if not isinstance(path, bytes) else path.decode())
        except Exception:
            return
        if not text or text.startswith(("<", "http://", "https://")) or not self.vigiado(text):
            return
        if Path(text).is_dir():  # abrir uma pasta (listar, apagar uma pasta temporária) não é ler um arquivo
            return
        ok = self.declarado(text) or _norm(text) in self.escritos
        self.aberturas.append((self.registro, via, Path(text).resolve().as_posix(), ok))
        if not ok:
            self.fora.append(text)
            if self.exigir:
                self.ativa = False  # a parada não deve disparar a vigia de novo
                raise SystemExit(f"a etapa {self.registro} abriu um arquivo fora dos insumos declarados: {text} (marketdata/cadeia_base/insumos.py)")

    def gravar(self) -> Path:
        """aberturas/<etapa>.csv (o que a etapa leu) e aberturas/<etapa>.json (o modo da vigia e quantas aberturas ficaram fora), que a cópia confere."""
        out = self.c.O / "aberturas" / f"{self.registro}.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = sorted(set(self.aberturas))
        with open(out, "w", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(["etapa", "via", "caminho", "declarado"])
            w.writerows(rows)
        summary = {"etapa": self.registro, "modo": "exigir" if self.exigir else "so_registrar", "aberturas": len(rows),
                   "fora": len({r[2] for r in rows if not r[3]}), "limpa": self.exigir and not self.fora}
        out.with_suffix(".json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        return out


def registros(etapas) -> list:
    """Os registros da vigia que as etapas deixam: recontar-cenarios roda uma vez por lado e deixa um registro por lado (revisão do PR 75, M1)."""
    out = []
    for etapa in etapas:
        out += [f"{etapa}-{lado}" for lado in POR_LADO[etapa]] if etapa in POR_LADO else [etapa]
    return out


POR_LADO = {"recontar-cenarios": ("a", "b")}


def vigia_limpa(c, etapas) -> list:
    """As etapas sem aberturas/<etapa>.json, rodadas com --so-registrar ou com abertura fora da declaração: a cópia recusa a base se houver alguma."""
    bad = []
    for etapa in etapas:
        f = c.O / "aberturas" / f"{etapa}.json"
        summary = read_json(f) if f.exists() else {}
        if not summary.get("limpa"):
            bad.append(f"{etapa}: " + ("sem registro da vigia" if not summary else f"modo {summary.get('modo')}, {summary.get('fora')} fora"))
    return bad


_ATUAL = []  # a vigia ativa (o gancho de auditoria não se remove: ele consulta esta lista)


def _escrita(mode, flags) -> bool:
    """Abertura para escrever: o modo de open() ("w", "a", "x", "+") ou, no os.open (modo None), as flags."""
    import os

    if mode is not None:
        return any(ch in str(mode) for ch in "wax+")
    return isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND))


def _gancho(event, args):
    if event == "open" and _ATUAL and _ATUAL[-1].ativa:
        path, mode, flags = args[0], args[1] if len(args) > 1 else "r", args[2] if len(args) > 2 else None
        if isinstance(path, int):
            return
        if not _escrita(mode, flags):
            _ATUAL[-1].ver("python", path)
        else:
            _ATUAL[-1].gravou(path)


_GANCHO = []


@contextmanager
def vigiar(c, etapa: str, exigir: bool = True, registro: str = None):
    """Roda o corpo com a vigia da etapa ligada; grava aberturas/<registro>.csv no fim, aprovado ou não (registro = a etapa, ou a etapa e o lado)."""
    import polars as pl

    if not _GANCHO:
        sys.addaudithook(_gancho)
        _GANCHO.append(True)
    vigia = Vigia(c, etapa, exigir, registro)
    import importlib

    targets = [(pl, name, f"polars.{name}") for name in polars_readers(pl)]
    for mod_name, name in PYARROW_READERS:
        try:
            mod = importlib.import_module(mod_name)
        except ImportError:
            continue
        if callable(getattr(mod, name, None)):
            targets.append((mod, name, f"{mod_name}.{name}"))
    # os escritores do polars (DataFrame.write_*, LazyFrame.sink_*) gravam fora do gancho: o que eles gravam a etapa pode reler
    writers = [(cls, name) for cls in (pl.DataFrame, pl.LazyFrame) for name in dir(cls) if name.startswith(("write_", "sink_")) and callable(getattr(cls, name))]
    originals = []
    for cls, name in writers:
        fn = getattr(cls, name)
        originals.append((cls, name, fn))

        def writer(self, *args, _fn=fn, **kwargs):
            target = args[0] if args else next((kwargs[k] for k in ("file", "path", "target") if k in kwargs), None)
            if isinstance(target, (str, Path)):
                vigia.gravou(target)
            return _fn(self, *args, **kwargs)
        writer.__name__ = name
        setattr(cls, name, writer)
    for mod, name, label in targets:
        fn = getattr(mod, name)
        originals.append((mod, name, fn))

        def wrapped(*args, _fn=fn, _label=label, **kwargs):
            source = args[0] if args else next((kwargs[k] for k in ("source", "file", "where", "path") if k in kwargs), None)
            for item in (source if isinstance(source, (list, tuple)) else [source]):
                if isinstance(item, (str, Path)):
                    vigia.ver(_label, item)
            return _fn(*args, **kwargs)
        wrapped.__name__ = name
        setattr(mod, name, wrapped)
    _ATUAL.append(vigia)
    vigia.ativa = True
    try:
        yield vigia
    finally:
        vigia.ativa = False
        _ATUAL.remove(vigia)
        for mod, name, fn in originals:
            setattr(mod, name, fn)
        vigia.gravar()
