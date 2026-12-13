"""A versão Base X.Y de cada release viva: o número que diz a um estudo se duas releases podem ser comparadas sem rever o método.

Decisões do pesquisador: o esquema (decisão 2 do plano de implementação, 12/12/2026: X sobe quando muda regra ou método, Y quando só entram
documentos novos, cada versão ligada a uma tag de commit) e a regra do X (cartão de 13/12/2026, "Automático e conservador": X sobe sempre que muda
o código do cálculo, um arquivo de regra ou o método da base; Y só com documentos, provas de linha ou mercado novos; refatoração também sobe X).

O mecanismo, em português simples. Cada release guarda a impressão digital do seu método, em partes:
- do painel (``publicar``): a assinatura compartilhada da rodada (o que todas as companhias leem: configurações, dicionários e políticas que elas
  citam, o código do motor; é a mesma assinatura que decide se a rodada incremental reaproveita companhias, então ela só fica igual quando o
  cálculo é o mesmo), as regras curadas que o preparo aplicou aos controles, a política dos controles, a trava das quebras da receita ligada ou
  não, e o código que prepara e publica (marketdata/live);
- da base (``base``): a configuração da base sem os caminhos (as fórmulas, filtros, winsorização), o código do prepare-estimation e, quando a
  cadeia é dada (``--cadeia``), as escolhas de método da configuração da cadeia (a trava decidida, as fontes de marcas, a regra das correções)
  e o código do pacote cadeia_base.
Uma parte que não se conhece (release antiga, base sem a configuração da cadeia) conta como diferente: na dúvida, sobe o X.

A versão é do par painel e base. Uma release só de painel já recebe o número e fica ``completa: false``; a primeira base montada sobre esse
painel completa a mesma versão, salvo quando o método da base mudou e o painel não tinha subido o X (aí a base sobe o X). Uma regra nova passada
em ``publicar --regra`` sobe o X sempre. Mercado novo (``mercado``) é dado: sobe o Y, e a release fica sem base até a próxima.

A v17 é a Base 1.0 (tag v17-final). As releases anteriores ao esquema são reclassificadas pelo registro curado ``versionado/live/versoes_base.json``,
com o commit reconstruído do reflog do PC e a impressão digital que ainda se lê nas pastas das rodadas.

Cada versão aponta para um commit: o HEAD do checkout do código (não o da raiz dos dados) na hora do registro, com a marca de que o checkout
estava limpo. A tag (``base-X.Y``, ou ``base-X.Y-painel`` na release sem base) é criada por ``atualizar versao <rotulo> --marcar``, que recusa
checkout com mudança local, versão sem commit e tag que já aponta para outro commit.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Optional

from marketdata.utils.code_identity import code_identity

ANCHOR = "v17"
ANCHOR_VERSION = {"numero": "1.0", "x": 1, "y": 0, "completa": True, "anterior": None, "tag": "v17-final", "metodo": {}, "motivo": ["âncora acadêmica, congelada em 30/10/2026"]}
REGISTRY = Path("versionado/live/versoes_base.json")
PANEL_PARTS = ("assinatura_compartilhada", "regras_curadas", "politica_dos_controles", "quebras_receita", "codigo_do_motor_vivo")
BASE_PARTS = ("configuracao_da_base", "codigo_da_base", "cadeia")
LIVE_CODE = ("marketdata.live.update", "marketdata.live.release")
BASE_CODE = ("marketdata.services.estimation_preparation",)
CHAIN_CODE = "marketdata.cadeia_base.cli"
# na configuração da cadeia, o que é método; o resto (rótulos, pastas, contagens esperadas) muda a cada rodada sem mudar o cálculo
CHAIN_METHOD_KEYS = ("trava", "regra_da_trava", "correcoes_v17", "colunas_retiradas_da_formacao", "configuracao_da_linhagem")
NUMBER = re.compile(r"^(?:base[- _]?)?(\d+)\.(\d+)$", re.IGNORECASE)
CODE_ROOT = Path(__file__).resolve().parents[2]


class VersionError(RuntimeError):
    """A versão não pode ser dada ou marcada como pedido."""


def digest(value) -> Optional[str]:
    """sha256 de um valor JSON em forma canônica; None continua None (parte desconhecida)."""
    if value is None:
        return None
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf8")).hexdigest()


def _logical(path: str, root: Path) -> str:
    """Um caminho da assinatura sem a raiz do projeto e sem a raiz versionado/ (o arquivo que mudou de lugar em 13/12/2026 é o mesmo arquivo)."""
    text = path.replace("\\", "/")
    for prefix in {Path(root).as_posix() + "/", str(Path(root).resolve()).replace("\\", "/") + "/"}:
        if text.startswith(prefix):
            text = text[len(prefix):]
    return "data/" + text[len("versionado/"):] if text.startswith("versionado/") else text


def shared_part(work: Path, root: Path) -> Optional[str]:
    """A assinatura compartilhada da rodada (incremental.SHARED_SIGNATURE), sem o corte do reapresentado (que é safra, não método)."""
    from marketdata.live import incremental

    path = Path(work) / incremental.SHARED_SIGNATURE
    if not path.exists():
        return None
    shared = json.loads(path.read_text("utf8"))
    shared.pop(incremental.RESTATED_CUTOFF, None)
    shared["arquivos"] = {_logical(name, root): sha for name, sha in shared.get("arquivos", {}).items()}
    return digest(shared)


def panel_method(work: Path, root: Path, code: Optional[dict] = None) -> dict:
    """As partes do método do painel de uma rodada (pasta ``work``). ``code`` é a identidade do código vivo; por omissão, a de agora."""
    preparo_path = Path(work) / "preparo.json"
    preparo = json.loads(preparo_path.read_text("utf8")) if preparo_path.exists() else None
    curated = (preparo or {}).get("regras_curadas")
    policy = (preparo or {}).get("politica_dos_controles")
    return {"assinatura_compartilhada": shared_part(work, root),
            "regras_curadas": curated.get("sha256") if isinstance(curated, dict) else None,
            "politica_dos_controles": digest(policy.get("depois")) if isinstance(policy, dict) else None,
            "quebras_receita": None if preparo is None else digest(bool(preparo.get("quebras_receita"))),
            "codigo_do_motor_vivo": digest(code if code is not None else {m: code_identity(m) for m in LIVE_CODE})}


def base_method(base: Path, chain: Optional[Path] = None) -> dict:
    """As partes do método de uma base viva (pasta ``base`` com config_used.json) e, se dada, da configuração da cadeia que a montou."""
    config_path = Path(base) / "config_used.json"
    config = json.loads(config_path.read_text("utf8")) if config_path.exists() else None
    method = {k: v for k, v in config.items() if k not in ("inputs", "output")} if config is not None else None
    chain_part = None
    if chain is not None:
        raw = json.loads(Path(chain).read_text("utf8"))
        chain_part = digest({"config": {k: raw.get(k) for k in CHAIN_METHOD_KEYS}, "fontes_marcas": sorted((raw.get("fontes_marcas") or {})),
                             "codigo": _package_identity("marketdata.cadeia_base")})
    return {"configuracao_da_base": digest(method), "codigo_da_base": digest({m: code_identity(m) for m in BASE_CODE}), "cadeia": chain_part}


def _package_identity(package: str) -> dict:
    """A identidade de todos os módulos de um pacote (cada um pelo seu fecho de imports)."""
    folder = CODE_ROOT / Path(*package.split("."))
    names = sorted(f"{package}.{p.stem}" for p in folder.glob("*.py") if p.stem != "__init__")
    return {name: code_identity(name) for name in names}


def differences(new: dict, old: dict, parts: tuple) -> list:
    """As partes que mudaram, ou que não se conhecem de um dos lados (conta como mudança)."""
    out = []
    for part in parts:
        a, b = new.get(part), old.get(part)
        if a is None or b is None:
            out.append(f"{part}: desconhecida")
        elif a != b:
            out.append(f"{part}: mudou")
    return out


def catalog_versions(catalog: dict) -> dict:
    """As versões do catálogo, com a âncora."""
    return {ANCHOR: ANCHOR_VERSION, **(catalog.get("versoes") or {})}


def _max_x(versions: dict) -> int:
    return max(v["x"] for v in versions.values())


def _next_y(versions: dict, x: int) -> int:
    return max(v["y"] for v in versions.values() if v["x"] == x) + 1


def _number(x: int, y: int, complete: bool) -> dict:
    numero = f"{x}.{y}"
    return {"numero": numero, "x": x, "y": y, "completa": complete, "tag": f"base-{numero}" if complete else f"base-{numero}-painel"}


def _last_complete(versions: dict, label: str) -> dict:
    """A última versão completa na cadeia de anteriores que começa em ``label`` (a âncora, no fim)."""
    seen = set()
    while label is not None and label not in seen:
        seen.add(label)
        version = versions.get(label)
        if version is None:
            return ANCHOR_VERSION
        if version["completa"]:
            return version
        label = version.get("anterior")
    return ANCHOR_VERSION


def next_version(versions: dict, previous: str, kind: str, method: dict, new_rules: Optional[list] = None) -> dict:
    """A versão de uma release nova sobre ``previous``. ``kind``: painel (publicar), mercado ou base. ``method``: as partes do que ela traz
    (painel em publicar; base em base). ``new_rules``: os ids das regras passadas em publicar --regra."""
    if previous not in versions:
        raise VersionError(f"a release anterior {previous} não tem versão no catálogo: reclassifique antes (atualizar versao todas --reclassificar)")
    prev = versions[previous]
    old = prev.get("metodo") or {}
    top = _max_x(versions)
    if kind == "mercado":
        return {**_number(prev["x"], _next_y(versions, prev["x"]), False), "anterior": previous,
                "metodo": {p: old.get(p) for p in PANEL_PARTS}, "motivo": ["mercado novo (dado): sobe o Y; a base fica para a próxima release"]}
    if kind == "painel":
        why = differences(method, old, PANEL_PARTS) + [f"regra nova: {r}" for r in (new_rules or [])]
        number = _number(top + 1, 0, False) if why else _number(prev["x"], _next_y(versions, prev["x"]), False)
        return {**number, "anterior": previous, "metodo": {p: method.get(p) for p in PANEL_PARTS},
                "motivo": why or ["mesmo método do painel; só documentos, provas de linha ou mercado novos"]}
    if kind != "base":
        raise VersionError(f"tipo de release desconhecido: {kind}")
    full = {**{p: old.get(p) for p in PANEL_PARTS}, **{p: method.get(p) for p in BASE_PARTS}}
    if not prev["completa"]:
        ref = _last_complete(versions, prev.get("anterior"))
        why = differences(method, ref.get("metodo") or {}, BASE_PARTS)
        if not why or prev["x"] > ref["x"]:
            reason = ["completa a versão do painel " + previous] + ([f"base de método novo, dentro do X que o painel já subiu ({'; '.join(why)})"] if why else [])
            return {**_number(prev["x"], prev["y"], True), "anterior": previous, "metodo": full, "motivo": reason}
        return {**_number(top + 1, 0, True), "anterior": previous, "metodo": full, "motivo": why}
    why = differences(method, old, BASE_PARTS)
    number = _number(top + 1, 0, True) if why else _number(prev["x"], _next_y(versions, prev["x"]), True)
    return {**number, "anterior": previous, "metodo": full, "motivo": why or ["mesmo método; base refeita com dados novos"]}


def git_state(cwd: Path = CODE_ROOT) -> dict:
    """O commit do checkout do código e se ele está limpo (sem mudança local em arquivo rastreado). Sem git, commit None."""
    def run(*args):
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf8")
    head = run("rev-parse", "HEAD")
    if head.returncode:
        return {"commit": None, "limpo": False}
    status = run("status", "--porcelain", "--untracked-files=no")
    return {"commit": head.stdout.strip(), "limpo": status.returncode == 0 and not status.stdout.strip()}


def stamp(version: dict, state: Optional[dict] = None) -> dict:
    """A versão com o commit do código na hora do registro."""
    state = state if state is not None else git_state()
    return {**version, "commit": state["commit"], "checkout_limpo": state["limpo"]}


def find(versions: dict, name: str) -> Optional[str]:
    """O rótulo da release de um número (``3.0``, ``base-3.0``, ``Base 3.0``): a completa com esse número. None quando não é um número."""
    match = NUMBER.match(name.strip().replace("Base ", "base-").replace("base ", "base-"))
    if not match:
        return None
    numero = f"{int(match.group(1))}.{int(match.group(2))}"
    found = [label for label, v in versions.items() if v["numero"] == numero and v["completa"]]
    if not found:
        raise VersionError(f"nenhuma release completa com a versão Base {numero}")
    return found[0]


def check_registry(entries: dict) -> None:
    """O registro curado da reclassificação: cada entrada com número, completa, anterior, commit e motivo, e nenhum número completo repetido."""
    seen = {}
    for label, entry in entries.items():
        missing = [k for k in ("numero", "completa", "anterior", "commit", "motivo") if k not in entry]
        if missing:
            raise VersionError(f"{REGISTRY}: {label} sem {missing}")
        if not NUMBER.match(entry["numero"]):
            raise VersionError(f"{REGISTRY}: {label} com número inválido {entry['numero']}")
        key = (entry["numero"], bool(entry["completa"]))
        if key in seen:
            raise VersionError(f"{REGISTRY}: {label} e {seen[key]} com a mesma versão {entry['numero']}")
        seen[key] = label


def reclassify(catalog: dict, entries: dict, methods: dict) -> dict:
    """As versões das releases do catálogo pelo registro curado. ``methods``: rótulo -> partes do método lidas agora (None onde não se lê).
    Uma release do catálogo sem entrada no registro para tudo: o catálogo não fica com release sem versão."""
    check_registry(entries)
    loose = sorted(set(catalog.get("releases", {})) - set(entries))
    if loose:
        raise VersionError(f"releases do catálogo sem versão no registro {REGISTRY}: {loose}")
    out = {}
    for label in catalog["releases"]:
        e = entries[label]
        x, y = (int(p) for p in e["numero"].split("."))
        out[label] = {**_number(x, y, bool(e["completa"])), "anterior": e["anterior"], "metodo": methods.get(label) or {},
                      "motivo": [e["motivo"]], "commit": e["commit"], "checkout_limpo": None, "reclassificada": True,
                      **({"repositorio": e["repositorio"]} if e.get("repositorio") else {}), **({"origem_do_commit": e["origem_do_commit"]} if e.get("origem_do_commit") else {})}
    return out


def tag(version: dict, label: str, cwd: Path = CODE_ROOT, state: Optional[dict] = None) -> dict:
    """Cria a tag anotada da versão no commit registrado. Recusa versão sem commit, checkout com mudança local e tag que já aponta para outro commit.
    A tag é local: o envio (git push origin <tag>) fica com quem opera, como todo push."""
    if not version.get("commit"):
        raise VersionError(f"{label}: a versão {version['numero']} não tem commit registrado")
    state = state if state is not None else git_state(cwd)
    if not state["limpo"]:
        raise VersionError("o checkout do código tem mudança local: a tag de uma versão só sai de checkout limpo")
    name = version["tag"]
    existing = subprocess.run(["git", "rev-list", "-n", "1", name], cwd=cwd, capture_output=True, text=True, encoding="utf8")
    if existing.returncode == 0:
        if existing.stdout.strip() != version["commit"]:
            raise VersionError(f"a tag {name} já existe e aponta para {existing.stdout.strip()[:12]}, não para {version['commit'][:12]}")
        return {"tag": name, "commit": version["commit"], "criada": False}
    message = f"Base {version['numero']}{'' if version['completa'] else ' (só painel)'}: release {label}. " + " ".join(version.get("motivo") or [])
    done = subprocess.run(["git", "tag", "-a", name, version["commit"], "-m", message], cwd=cwd, capture_output=True, text=True, encoding="utf8")
    if done.returncode:
        raise VersionError(f"git tag falhou: {done.stderr.strip()}")
    return {"tag": name, "commit": version["commit"], "criada": True, "enviar": f"git push origin {name}"}
