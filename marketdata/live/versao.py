"""A versão Base X.Y de cada release viva: o número que diz a um estudo se duas releases podem ser comparadas sem rever o método.

Decisões do pesquisador: o esquema (decisão 2 do plano de implementação, 12/12/2026: X sobe quando muda regra ou método, Y quando só entram
documentos novos, cada versão ligada a uma tag de commit) e a regra do X (cartão de 13/12/2026, "Automático e conservador": X sobe sempre que muda
o código do cálculo, um arquivo de regra ou o método da base; Y só com documentos, provas de linha ou mercado novos; refatoração também sobe X).

O mecanismo, em português simples. Cada release guarda a impressão digital do seu método, em partes:
- do painel (``publicar``): a assinatura compartilhada da rodada (o que todas as companhias leem: configurações, dicionários e políticas que elas
  citam, o código do motor; é a mesma assinatura que decide se a rodada incremental reaproveita companhias), as regras curadas que o preparo
  aplicou aos controles, a política dos controles, a trava das quebras da receita, as regras de contrato (o conteúdo dos arquivos de
  ``RULE_FILES``, que o preparo grava nos contratos da pasta da rodada, onde a assinatura não lê: revisão independente do PR 83, A1) com a versão
  de cada uma por contrato, e o código que prepara e publica (marketdata/live), como estava no preparo e na publicação;
- da base (``base``): a configuração da base sem os caminhos e sem as datas até onde o mercado vai (as fórmulas, filtros, winsorização), o código do prepare-estimation e da formação
  (``BASE_CODE``; a formação roda por ``python -m marketdata formation``, fora do fecho da cadeia: A2) e, quando a cadeia é dada (``--cadeia``),
  as escolhas de método da configuração da cadeia (a trava decidida, as fontes de marcas, a regra das correções), o conteúdo sem caminhos da
  configuração da linhagem e das formações A e B do staging, o código do pacote cadeia_base e o método dos passos próprios (``step_method``: a
  capitalização, o mercado, os retornos novos e os sinais pela B3), que a cópia grava em partida.json e a cadeia seguinte herda no que não refaz;
- do mercado (``mercado``): o código que monta os símbolos (``MARKET_CODE``).
Ficam fora de propósito, porque são prova de linha ou dado (sobem só o Y): ``quebras_excecoes.json``, ``versoes_fora.json``,
``politica_controles_provas.json``, ``curadoria_decisoes.json``, o registro da capitalização e as correções que as fontes de marcas listam.
Uma parte que não se conhece (release antiga, base sem a configuração da cadeia) conta como diferente: na dúvida, sobe o X.

A versão é do par painel e base. Uma release só de painel já recebe o número e fica ``completa: false``; a primeira base montada sobre esse
painel completa a mesma versão, salvo quando o método da base mudou e o painel não tinha subido o X (aí a base sobe o X). Uma regra nova passada
em ``publicar --regra`` sobe o X sempre. Mercado novo (``mercado``) é dado: sobe o Y (o X, se o código do mercado mudou), e a release fica sem
base até a próxima. Um número completo nunca se repete: uma segunda base sobre o mesmo painel sobe o Y (mesmo método) ou o X.

A v17 é a Base 1.0 (tag v17-final). As releases anteriores ao esquema são reclassificadas pelo registro curado ``versionado/live/versoes_base.json``,
com o commit reconstruído do reflog do PC e a impressão digital que ainda se lê nas pastas das rodadas.

Cada versão aponta para um commit: o HEAD do checkout do código (não o da raiz dos dados) na hora do registro, com a marca de que o checkout
estava limpo (arquivo novo não rastreado em marketdata/ conta como mudança). A tag (``base-X.Y``, ou ``base-X.Y-painel`` na release sem base) é
criada por ``atualizar versao <rotulo> --marcar``, que recusa versão registrada com checkout sujo, versão sem commit e tag que já aponta para outro
commit. Uma release reclassificada leva o commit do reflog e, quando a cadeia da base rodou de outro checkout, ``commit_da_cadeia``.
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
PANEL_PARTS = ("assinatura_compartilhada", "regras_curadas", "politica_dos_controles", "quebras_receita", "regras_de_contrato", "codigo_do_motor_vivo")
BASE_PARTS = ("configuracao_da_base", "codigo_da_base", "cadeia")
MARKET_PARTS = ("codigo_do_mercado",)
LIVE_CODE = ("marketdata.live.update", "marketdata.live.release")
BASE_CODE = ("marketdata.services.estimation_preparation", "marketdata.services.formation_panel", "marketdata.services.liquidity", "marketdata.services.return_rules",
             "marketdata.services.instrument_candidates", "marketdata.services.trading_calendar", "marketdata.analytics.event_adjustments")
MARKET_CODE = ("marketdata.live.symbols", "marketdata.live.market", "marketdata.live.market_sources", "marketdata.live.sources")
# as regras de contrato que o preparo grava nos contratos da pasta da rodada (update.py e concession.py); regras_curadas.json entra também
RULE_FILES = ("versionado/live/veiculo.json", "versionado/live/identidade_lucro.json", "versionado/live/conflito_rotas.json", "versionado/live/rota_dre.json",
              "versionado/live/versao_substituida.json", "versionado/live/acumulado_contraditado.json", "versionado/live/conflito_rotas_desempate.json",
              "versionado/live/capex_obra_concessao.json",
              "versionado/live/regras_curadas.json", "versionado/live/datas_de_prova.json", "versionado/live/versao1.json", "versionado/live/zero_comparativo.json",
              "versionado/live/comparativo_copiado.json", "versionado/live/bases_misturadas.json", "versionado/live/razoes_da_linha.json")
PATH_LIKE = re.compile(r"(^([A-Za-z]:)?[/\\])|\\|\.(parquet|csv|json|txt|zip|xlsx|inp|log)$", re.IGNORECASE)
# na configuração da cadeia, o que é método; o resto (rótulos, pastas, contagens esperadas) muda a cada rodada sem mudar o cálculo
CHAIN_METHOD_KEYS = ("correcoes_v17", "colunas_retiradas_da_formacao", "configuracao_da_linhagem")
LOCK_METHOD_KEYS = ("so_elegibilidade", "motivos_proprios", "nome_pela_trilha")  # da trava, as escolhas; pastas, sufixos, notas e o nome da regra são da rodada
# na configuração da base, até onde vai o mercado: é safra, e a extensão do mercado as avança
BASE_DATA_KEYS = ("inputs", "output", "market_coverage_end", "assessment_date")
# os passos próprios da cadeia; dos arquivos de regra da capitalização, os que são método (os outros são prova de linha)
CHAIN_STEPS = ("capitalizacao_nova", "mercado_estendido", "retornos_novos", "sinais_b3")
CAPITALIZATION_RULES = ("regras.json", "liquidez_classe.json")
NUMBER = re.compile(r"^(\d+)\.(\d+)$")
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


def live_code() -> str:
    """O digest da identidade do código que prepara e publica (fecho de ``LIVE_CODE``); o preparo o grava em preparo.json (codigo_vivo)."""
    return digest({m: code_identity(m) for m in LIVE_CODE})


def live_rules(root: Path) -> dict:
    """O sha256 de cada arquivo de ``RULE_FILES`` como está agora (None quando não existe); o preparo o grava em preparo.json (regras_vivas)."""
    from marketdata.utils.files import compute_file_sha256
    from marketdata.utils.paths import localizar

    out = {}
    for name in RULE_FILES:
        path = localizar(name, root)
        out[name] = compute_file_sha256(path) if Path(path).is_file() else None
    return out


def _contract_versions(preparo: dict) -> Optional[dict]:
    """As versões das regras de contrato por contrato (texto), sem as contagens e o sha256 do contrato, que dependem dos documentos."""
    contracts = (preparo.get("quebras_receita") or {}).get("contratos") if isinstance(preparo.get("quebras_receita"), dict) else None
    if not isinstance(contracts, dict):
        return None
    return {name: {k: v for k, v in entry.items() if isinstance(v, str) and k != "sha256"} for name, entry in contracts.items() if isinstance(entry, dict)}


def _curated_rules(work: Path, preparo: Optional[dict]) -> Optional[str]:
    """O sha256 do registro das regras curadas da rodada: o que o preparo gravou ou, na rodada que só copiou o registro da anterior (``--versao1``), o do
    próprio registro, ao lado dos controles. A cópia é byte a byte, e os dois dão o mesmo sha256."""
    from marketdata.live.vintage import APPLIED_RULES
    from marketdata.utils.files import compute_file_sha256

    curated = (preparo or {}).get("regras_curadas")
    if isinstance(curated, dict) and curated.get("sha256"):
        return curated["sha256"]
    ledger = Path(work) / "insumos" / APPLIED_RULES
    return compute_file_sha256(ledger) if preparo is not None and ledger.is_file() else None


def panel_method(work: Path, root: Path, code: Optional[dict] = None) -> dict:
    """As partes do método do painel de uma rodada (pasta ``work``). ``code`` é a identidade do código vivo; por omissão, a de agora, somada à que o
    preparo gravou (as duas têm de ser a mesma para duas releases darem o mesmo digest). As regras de contrato vêm do preparo quando ele as gravou
    (regras_vivas), senão do estado de agora."""
    preparo_path = Path(work) / "preparo.json"
    preparo = json.loads(preparo_path.read_text("utf8")) if preparo_path.exists() else None
    policy = (preparo or {}).get("politica_dos_controles")
    breaks = (preparo or {}).get("quebras_receita")
    now = digest(code) if code is not None else live_code()
    rules = None
    if preparo is not None:
        rules = digest({"conteudo": preparo.get("regras_vivas") or live_rules(root), "por_contrato": _contract_versions(preparo),
                        "registradas": preparo.get("regras_de_contrato")})
    return {"assinatura_compartilhada": shared_part(work, root),
            "regras_curadas": _curated_rules(work, preparo),
            "politica_dos_controles": digest(policy.get("depois")) if isinstance(policy, dict) else None,
            "quebras_receita": None if preparo is None else digest(bool(breaks)),
            "regras_de_contrato": rules,
            "codigo_do_motor_vivo": digest({"preparo": (preparo or {}).get("codigo_vivo"), "publicacao": now})}


def without_paths(value):
    """Um valor JSON sem os textos que são caminho de arquivo ou pasta (mudam a cada rodada sem mudar o método)."""
    if isinstance(value, dict):
        return {k: without_paths(v) for k, v in value.items() if not (isinstance(v, str) and PATH_LIKE.search(v))}
    if isinstance(value, list):
        return [without_paths(v) for v in value if not (isinstance(v, str) and PATH_LIKE.search(v))]
    return value


def _json_or_none(path) -> Optional[dict]:
    return json.loads(Path(path).read_text("utf8")) if path is not None and Path(path).is_file() else None


def step_method(raw: dict, previous: Optional[dict] = None, table: Optional[dict] = None, market: Optional[dict] = None) -> dict:
    """{passo: método} dos passos próprios de uma cadeia (``raw``: a configuração dela), sobre o que a cadeia anterior deixou (``previous``): um passo desligado
    não muda o que a base já traz. ``table``: o manifest da tabela da capitalização; ``market``: o da montagem do mercado. O código é o que cada manifest
    gravou quando o insumo foi feito (na cópia, o checkout já pode ser outro); sem ele, o passo fica None, desconhecido. As tabelas, a safra, o registro da
    saída da bolsa e os documentos são dado, e ficam fora."""
    out, table, market = dict(previous or {}), table or {}, market or {}
    if raw.get("capitalizacao_nova") is not None:
        rules, known = table.get("regras") or {}, table.get("codigo") and table.get("codigo_ff3")
        out["capitalizacao_nova"] = digest({"regras": {n: (rules.get(n) or {}).get("sha256") for n in CAPITALIZATION_RULES}, "codigo": table["codigo"],
                                            "ff3": without_paths(table["codigo_ff3"])}) if known else None
    if raw.get("mercado_estendido") is not None:
        cfg = market.get("configuracao") or {}
        recipes = sorted({json.dumps(v, sort_keys=True) for v in (cfg.get("series") or {}).values()})
        out["mercado_estendido"] = digest({"formula_dia_ex": cfg.get("formula_dia_ex"), "receitas": recipes, "codigo": market["codigo"]}) if market.get("codigo") else None
    if raw.get("retornos_novos") is not None:  # as regras são o código: a cadeia e BASE_CODE (return_rules)
        out["retornos_novos"] = "ligado com os direitos de subscrição" if "direitos" in raw["retornos_novos"] else "ligado"
    if raw.get("sinais_b3") is not None:  # como nos retornos, a regra é o código (market_signals)
        out["sinais_b3"] = "B3 em todo mês completo"
    return out


def _step_part(raw: dict, root: Path) -> tuple:
    """(conhecido, método dos passos) da cadeia, do partida.json que a cópia gravou. Sem ele, só se sabe que não há passo quando a cadeia não liga nenhum e a
    anterior não deixou nenhum. Um passo sem método (None) também é desconhecido."""
    read = lambda key: _json_or_none(Path(root) / raw[key] / "partida.json") if raw.get(key) else None
    receipt = read("recibos")
    if receipt is None:
        inherited = (read("recibos_anterior") or {}).get("metodo_dos_passos")
        return not inherited and not any(raw.get(k) is not None for k in CHAIN_STEPS), {}
    steps = receipt.get("metodo_dos_passos") or {}
    return None not in steps.values(), steps


def _without_step_options(formation: dict, steps: dict) -> dict:
    """A configuração da formação sem a chave que o passo ``sinais_b3`` liga: o método dele já a conta, e a cadeia seguinte a herda na formação de partida."""
    event = ((formation or {}).get("market_signals") or {}).get("event_corrections")
    if "sinais_b3" not in steps or not event:
        return formation
    event = {k: v for k, v in event.items() if k != "b3_complete_months"}
    return {**formation, "market_signals": {**formation["market_signals"], "event_corrections": event}}


def base_method(base: Path, chain: Optional[Path] = None, root: Optional[Path] = None) -> dict:
    """As partes do método de uma base viva (pasta ``base`` com config_used.json) e, se dada, da configuração da cadeia que a montou."""
    config_path = Path(base) / "config_used.json"
    config = json.loads(config_path.read_text("utf8")) if config_path.exists() else None
    method = without_paths({k: v for k, v in config.items() if k not in BASE_DATA_KEYS}) if config is not None else None
    chain_part = None
    if chain is not None:
        from marketdata.utils.paths import localizar

        raw = json.loads(Path(chain).read_text("utf8"))
        root = Path(root) if root is not None else CODE_ROOT
        lineage = _json_or_none(localizar(raw["configuracao_da_linhagem"], root)) if raw.get("configuracao_da_linhagem") else None
        staging = Path(raw["staging"]) if raw.get("staging") else None
        formations = {run: _json_or_none(staging / "formacao" / run / "formacao.json") if staging else None for run in ("A", "B")}
        known, steps = _step_part(raw, root)
        parts = {"config": without_paths({k: raw.get(k) for k in CHAIN_METHOD_KEYS} | {"trava": {k: (raw.get("trava") or {}).get(k) for k in LOCK_METHOD_KEYS}}),
                 "fontes_marcas": sorted((raw.get("fontes_marcas") or {})),
                 "linhagem": without_paths(lineage), "formacoes": {k: without_paths(_without_step_options(v, steps)) for k, v in formations.items()},
                 "codigo": _package_identity("marketdata.cadeia_base")}
        if steps:
            parts["passos"] = steps
        # uma parte que não se lê (linhagem ou formação ausente, passo sem o recibo da cópia ou sem o código com que o insumo foi feito) deixa a cadeia desconhecida: na dúvida, sobe o X
        chain_part = None if not known or lineage is None or None in formations.values() else digest(parts)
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
        why = differences(method, old, MARKET_PARTS)
        number = _number(top + 1, 0, False) if why else _number(prev["x"], _next_y(versions, prev["x"]), False)
        return {**number, "anterior": previous, "metodo": {p: old.get(p) for p in PANEL_PARTS} | {p: method.get(p) for p in MARKET_PARTS},
                "motivo": why or ["mercado novo (dado): sobe o Y; a base fica para a próxima release"]}
    if kind == "painel":
        why = differences(method, old, PANEL_PARTS) + [f"regra nova: {r}" for r in (new_rules or [])]
        number = _number(top + 1, 0, False) if why else _number(prev["x"], _next_y(versions, prev["x"]), False)
        return {**number, "anterior": previous, "metodo": {p: method.get(p) for p in PANEL_PARTS} | {p: old.get(p) for p in MARKET_PARTS},
                "motivo": why or ["mesmo método do painel; só documentos, provas de linha ou mercado novos"]}
    if kind != "base":
        raise VersionError(f"tipo de release desconhecido: {kind}")
    full = {**{p: old.get(p) for p in PANEL_PARTS + MARKET_PARTS}, **{p: method.get(p) for p in BASE_PARTS}}
    if not prev["completa"]:
        taken = [v for v in versions.values() if v["completa"] and v["numero"] == prev["numero"]]
        if taken:  # o painel já foi completado por outra base: o número completo não se repete (revisão do PR 83, M2)
            why = differences(method, taken[-1].get("metodo") or {}, BASE_PARTS)
            number = _number(top + 1, 0, True) if why else _number(prev["x"], _next_y(versions, prev["x"]), True)
            return {**number, "anterior": previous, "metodo": full, "motivo": why or [f"outra base sobre o painel {previous}, com o mesmo método da Base {prev['numero']}"]}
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
    tracked = run("status", "--porcelain", "--untracked-files=no")
    loose = run("status", "--porcelain", "--untracked-files=all", "--", "marketdata")  # um .py novo do pacote, não rastreado, entra no import
    clean = tracked.returncode == 0 and loose.returncode == 0 and not tracked.stdout.strip() and not loose.stdout.strip()
    return {"commit": head.stdout.strip(), "limpo": clean}


def stamp(version: dict, state: Optional[dict] = None) -> dict:
    """A versão com o commit do código na hora do registro."""
    state = state if state is not None else git_state()
    return {**version, "commit": state["commit"], "checkout_limpo": state["limpo"]}


def find(versions: dict, name: str) -> Optional[str]:
    """O rótulo da release de um número (``3.0``, ``base-3.0``, ``Base 3.0``): a completa com esse número, pela leitura
    (marketdata.fundamentals.release.by_version, a mesma regra). None quando não é um número."""
    from marketdata.fundamentals.release import ReleaseError, by_version_in

    try:
        return by_version_in(versions, name)
    except ReleaseError as error:
        raise VersionError(str(error)) from error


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
    extra = ("repositorio", "origem_do_commit", "commit_da_cadeia", "repositorio_da_cadeia", "origem_do_commit_da_cadeia")
    for label in catalog["releases"]:
        e = entries[label]
        x, y = (int(p) for p in e["numero"].split("."))
        out[label] = {**_number(x, y, bool(e["completa"])), "anterior": e["anterior"], "metodo": methods.get(label) or {},
                      "motivo": [e["motivo"]], "commit": e["commit"], "checkout_limpo": None, "reclassificada": True, **{k: e[k] for k in extra if e.get(k)}}
    return out


def tag(version: dict, label: str, cwd: Path = CODE_ROOT, state: Optional[dict] = None) -> dict:
    """Cria a tag anotada da versão no commit registrado. Recusa versão sem commit, checkout com mudança local e tag que já aponta para outro commit.
    A tag é local: o envio (git push origin <tag>) fica com quem opera, como todo push."""
    if not version.get("commit"):
        raise VersionError(f"{label}: a versão {version['numero']} não tem commit registrado")
    if version.get("checkout_limpo") is not True and not version.get("reclassificada"):
        # a tag vai no commit gravado: só descreve o código que rodou se o checkout estava limpo no registro (revisão do PR 83, M3)
        raise VersionError(f"{label}: a versão {version['numero']} foi registrada com mudança local no checkout; o commit não é o código que rodou")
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
