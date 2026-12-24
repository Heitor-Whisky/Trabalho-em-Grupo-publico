"""Funções da cadeia da base, cópia fiel de data/audits/rodada5_base_20261212/comum.py (a cadeia da rodada5), com as constantes da rodada trocadas
pelos campos da configuração (``config.Cadeia``). As funções que dependem de caminho recebem a cadeia ``c``.

Os manifests do motor gravam o caminho relativo ao projeto (marketdata/utils/paths.py, desde 12/12/2026); toda busca num manifest usa ``key``, que
lê as duas formas (absoluta, com barra normal ou invertida, e relativa). As configurações do motor resolvem caminho relativo contra a pasta da
própria configuração, não contra a raiz: por isso as configurações em C:/motor_execucoes citam o projeto por caminho absoluto (``absolute``).
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import polars as pl

from marketdata.utils.code_identity import _sha256 as code_identity_sha
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.paths import localizar, portable

PACKAGE = Path(__file__).resolve().parent

KEY = ["company_id", "formation_date"]
PK = ["company_id", "reference_date"]
CELL = ["company_id", "reference_date", "variable"]
PANEL_TABLE = "painel_formacao.parquet"
FORMATION_FILES = {"panel": PANEL_TABLE, "returns": "retornos_formacao.parquet", "fallback_panel": "demonstracoes_anteriores.parquet"}
LAYER_FILES = {"lineage": "metadados.parquet", "scope_equivalence": "equivalencia_escopo_b3.csv", "row_flags": "marcas.csv"}
LAYER_OUTPUTS = ("metadados.parquet", "revisoes_conhecidas_por_linha.csv", "equivalencia_escopo_b3.csv", "equivalencia_escopo_b3_teste.csv", "marcas.csv")
REMOVED_CORRECTIONS = "correcoes_valor_retiradas.csv"
ADDED_CORRECTIONS = "correcoes_valor_acrescentadas.csv"
# as marcas que um passo próprio acrescenta (retornos.MARK): não saem das fontes curadas, e a cadeia seguinte as leva da base anterior
CARRIED_MARKS = ("retorno_yahoo_sem_serie_b3",)
# a marca da prova posterior ao mês (capitalizacao.PROOF): depende só da tabela de capitalização, então vai da base anterior sem pedir outro passo
CAPITALIZATION_MARKS = ("capitalizacao_prova_posterior",)
START = "partida.json"
STAGES = ("basic", "legacy", "current")

# Classes das células do painel (celulas_painel)
RULE, NEW_DOCS, NOISE, NO_CAUSE = "regra", "documento_novo", "ruido", "inesperada"
ACCEPTED = (RULE, NEW_DOCS)
RULE_CAUSE_PREFIX = "mudança de regra:"
# Classes das diferenças das camadas
LAYER_RULE, LAYER_META, LAYER_INHERITED, LAYER_ORDER, LAYER_NEW_DOCS = "regra", "metadado_da_regra", "herdada", "so_ordem", "documento_novo"
LAYER_ACCEPTED = (LAYER_RULE, LAYER_META, LAYER_INHERITED, LAYER_ORDER, LAYER_NEW_DOCS)
TTM_MARKS = ("ttm_rotas_divergentes", "ttm_quebra_apresentacao", "ttm_perimetro_misto")

# O fecho que, mudado, invalida a cadeia: o motor (com esta cadeia, que mora nele) e as regras.
WATCHED = ["marketdata", "versionado/live/regras_release", "versionado/live/regras_curadas.json", "versionado/live/datas_de_prova.json"]


def module(name: str) -> Path:
    """O arquivo de um módulo desta cadeia (entra na identidade dos recibos, como os scripts entravam)."""
    return PACKAGE / f"{name}.py"


def real(path, root=None) -> Path:
    """Onde está o arquivo que uma configuração ou um manifest gravado cita: o rastreado foi de data/ para versionado/ em 13/12/2026 (C2) e o lido
    de pasta datada para versionado/insumos/ (C1, mapa "movidos"); ``utils.paths.localizar``. Absoluto fora do projeto (o motor) e relativo que não
    começa por data/ ou versionado/ voltam iguais; "C:/..." fora do Windows também (não é relativo à raiz)."""
    text = str(path)
    p = Path(text)
    if not p.is_absolute() and (re.match(r"^[A-Za-z]:[/\\]", text) or p.parts[:1] not in (("data",), ("versionado",))):
        return p
    return localizar(p, root)


def sha(path) -> str:
    return compute_file_sha256(real(path))


def key(c, path) -> str:
    """O caminho como os manifests o gravam hoje (relativo ao projeto dentro dele, absoluto com barra normal fora), em caixa baixa: lê igual a forma absoluta com
    barra invertida dupla que os manifests anteriores a 12/12/2026 gravaram e a relativa dos de agora."""
    text = str(path).replace("\\", "/")
    p = Path(text) if Path(text).is_absolute() else c.ROOT / text
    # o caminho de hoje: um manifest anterior a 13/12/2026 cita data/x de um arquivo que agora está em versionado/ (ou em versionado/insumos/)
    p = localizar(p, c.ROOT) if not re.match(r"^[A-Za-z]:[/\\]", text) or p.is_absolute() else p
    return portable(p, c.ROOT).casefold()


def lookup(c, table: dict, path):
    """O sha256 de ``path`` num dicionário de insumos de manifest, qualquer que seja a forma com que o caminho foi gravado."""
    keyed = {key(c, k): v for k, v in table.items()}
    return keyed.get(key(c, path))


def absolute(c, path) -> str:
    """Caminho absoluto, com barra normal, para as configurações do motor (que resolvem relativo contra a pasta da configuração)."""
    p = Path(str(path))
    return (p if p.is_absolute() else c.ROOT / p).resolve().as_posix()


def rel(c, path) -> str:
    return portable(path, c.ROOT)


def read_json(path) -> dict:
    return json.loads(Path(path).read_text("utf8"))


def write_json(path, value) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")


def write_csv(frame: pl.DataFrame, path) -> Path:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    frame.write_csv(path)
    return Path(path)


def strings(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)
    elif isinstance(value, str):
        yield value


def git(c, *args, cwd=None) -> str:
    """git na raiz dos dados (as regras curadas) ou, com ``cwd``, em outro checkout (o do código: CODE_ROOT)."""
    return subprocess.run(["git", *args], cwd=cwd or c.ROOT, capture_output=True, text=True, encoding="utf8").stdout.strip()


def assert_writable(c, *paths) -> None:
    """Para antes de escrever fora do que a cadeia escreve (``c.WRITABLE``)."""
    norm = lambda p: str(Path(p).resolve()).replace("\\", "/").casefold().rstrip("/")
    bad = [str(p) for p in paths if not any(norm(p) == norm(w) or norm(p).startswith(norm(w) + "/") for w in c.WRITABLE)]
    if bad:
        raise SystemExit(f"escrita recusada fora da cadeia: {bad}")


CODE_ROOT = Path(__file__).resolve().parents[2]  # o checkout do código (pode ser outro que o dos dados, com MARKETDATA_ROOT)


def code_rel(c, path) -> str:
    """O caminho de um arquivo de código ou da configuração da cadeia, relativo ao checkout do código (senão, à raiz dos dados)."""
    resolved = Path(path).resolve()
    return portable(path, CODE_ROOT) if resolved.is_relative_to(CODE_ROOT) else rel(c, path)


def code_sha(path) -> str:
    """O sha256 de um arquivo da identidade: o código com fim de linha LF (como code_identity), para um checkout Windows (CRLF) e um Unix darem o mesmo."""
    return code_identity_sha(Path(path)) if Path(path).suffix == ".py" else sha(path)


def identity(c, *paths) -> dict:
    """O sha256 dos arquivos que fazem um recibo: os módulos da cadeia que o gravaram e a configuração da cadeia."""
    return {code_rel(c, p): code_sha(p) if Path(p).exists() else None for p in (*paths, c.arquivo)}


def approved(c, name: str, identity_files=()) -> dict:
    """Um recibo JSON da cadeia aprovado (tudo_ok) e, com ``identity_files``, ainda com o sha256 que ele gravou deles (e da configuração)."""
    path = c.O / name
    result = read_json(path) if path.exists() else {}
    if not result.get("tudo_ok"):
        raise SystemExit(f"{name} não aprovou: rode a etapa que o grava")
    recorded = result.get("identidade") or {}
    for p in (*identity_files, c.arquivo) if identity_files else ():
        if recorded.get(code_rel(c, p)) != (code_sha(p) if Path(p).exists() else None):
            raise SystemExit(f"{code_rel(c, p)} mudou depois de {name}: rode de novo a etapa que grava {name}")
    return result


def previous_approval(c) -> dict:
    """O que a cadeia anterior aprovou e esta lê: {"base": {arquivo: sha256}, "formacao": {"A", "B"}, "camadas": {arquivo: sha256}, "fonte"}.

    A cópia grava partida.json: a base copiada pode ser a de um passo próprio (capitalização, mercado, retornos, decisões), que a trava não viu, e a
    formação dela é a do último passo com formação. Uma cadeia de antes dele (rodada4_base, rodada5_base) tem só os recibos das etapas: a trava é a de
    ``trava_anterior`` na configuração (rodada5_base: trava_aceitar_com_motivos_proprios.json; por omissão, trava.json)."""
    path = c.OLD_CHAIN / START
    if path.exists():
        start = read_json(path)
        if not start.get("tudo_ok"):
            raise SystemExit(f"{path} não aprovou a partida")
        if absolute(c, start["staging"]) != absolute(c, c.OLD_STAGING) or absolute(c, start["base_nova"]) != absolute(c, c.OLD_BASE):
            raise SystemExit(f"a cadeia anterior manda partir de {start['staging']} e {start['base_nova']}, e a configuração traz staging_anterior {c.OLD_STAGING} e "
                             f"base_anterior {c.OLD_BASE}")
        return {**{k: start[k] for k in ("base", "formacao", "camadas")}, "fonte": START}
    lock = c.raw.get("trava_anterior", "trava.json")
    found = {n: read_json(c.OLD_CHAIN / n) if (c.OLD_CHAIN / n).exists() else {} for n in (lock, "formacao/comparacao.json", "camadas/relatorio.json")}
    refused = [n for n, r in found.items() if not r.get("tudo_ok")]
    if refused:
        raise SystemExit(f"recibos da cadeia anterior ausentes ou reprovados em {c.OLD_CHAIN}: {refused} (sem {START}, a trava que vale é a de trava_anterior)")
    base, formation, layers = (r["sha256"] for r in found.values())
    return {"base": base, "formacao": {r: formation[f"painel_{r}"] for r in ("A", "B")}, "camadas": {n: layers[n] for n in LAYER_OUTPUTS}, "fonte": lock}


def guard_published(c) -> None:
    """Depois da cópia ou do registro, nenhuma etapa da cadeia roda de novo: apagaria a evidência aprovada."""
    candidates = (c.NEW_BASE, c.NEW_BASE.with_name(c.NEW_BASE.name + ".partial"), *(() if c.PROVA else (c.LIVE / c.BASE_LABEL,)))
    found = [rel(c, p) for p in candidates if p.exists()]
    if found:
        raise SystemExit(f"a base nova já foi copiada ou publicada ({found}): esta cadeia não roda de novo")


def same_checkout(c) -> bool:
    return Path(c.ROOT).resolve() == CODE_ROOT


def code_commit(c) -> str:
    """O commit do código que roda (o checkout de marketdata), que pode ser outro que o dos dados (worktree com MARKETDATA_ROOT)."""
    return git(c, "rev-parse", "HEAD", cwd=CODE_ROOT)


def local_changes(c) -> list:
    """Mudança não commitada no motor (no checkout do código) ou nas regras curadas (na raiz dos dados)."""
    code = [w for w in WATCHED if w == "marketdata"]
    rules = [w for w in WATCHED if w != "marketdata"]
    lines = git(c, "status", "--porcelain", "--", *code, cwd=CODE_ROOT).splitlines() + git(c, "status", "--porcelain", "--", *rules).splitlines()
    return [line for line in lines if line.strip()]


def engine_changed_since(c, commit: str) -> list:
    done = subprocess.run(["git", "diff", "--name-only", commit, "HEAD", "--", "marketdata"], cwd=CODE_ROOT, capture_output=True, text=True, encoding="utf8")
    if done.returncode:
        return [f"git diff falhou: {done.stderr.strip()}"]
    return [line for line in done.stdout.splitlines() if line.strip()]


def preflight_identity() -> tuple:
    return (module("comum"), module("config"), module("insumos"), module("preflight"))


def approved_preflight(c) -> dict:
    """preflight.json aprovado, com o mesmo motor e sem mudança local; o catálogo, o painel e os insumos congelados ainda os conferidos."""
    result = approved(c, "preflight.json", preflight_identity())
    changed = engine_changed_since(c, result["checagens"]["git"]["commit"])
    if changed:
        raise SystemExit(f"o motor mudou depois do commit que o preflight aprovou ({changed[:10]}): rode o preflight de novo")
    dirty = local_changes(c)
    if dirty:
        raise SystemExit(f"mudança local não commitada no motor ou nas regras ({dirty[:10]})")
    if read_json(c.CATALOG).get("latest") not in (c.LABEL, c.BASE_LABEL):
        raise SystemExit(f"o latest do catálogo não é mais {c.LABEL}")
    for name, digest in result["checagens"]["congelados"]["sha256"].items():
        if (sha(c.ROOT / name) if (c.ROOT / name).exists() else None) != digest:
            raise SystemExit(f"{name} mudou depois do preflight")
    return result


# --- funções puras ------------------------------------------------------------------------------------------------------------------------------

def _text(column: str, dtype) -> pl.Expr:
    if isinstance(dtype, pl.List):
        return pl.col(column).list.eval(pl.element().cast(pl.String)).list.join("|")
    return pl.col(column).cast(pl.String)


def canonical(expr: pl.Expr) -> pl.Expr:
    """Um texto de célula comparável: uma data à meia-noite vira o dia."""
    return expr.str.replace(r"^(\d{4}-\d{2}-\d{2})[ T]00:00:00(\.0+)?$", "$1")


def exact_differs(a: str, b: str, dtype_a, dtype_b) -> pl.Expr:
    """Diferença exata entre duas colunas: nulo conta, NaN só é igual a NaN; números sem tolerância."""
    x, y = pl.col(a), pl.col(b)
    if dtype_a.is_numeric() and dtype_b.is_numeric():
        u, v = x.cast(pl.Float64), y.cast(pl.Float64)
        return ~((u.is_null() & v.is_null()) | (u.is_nan() & v.is_nan()).fill_null(False) | (u == v).fill_null(False))
    if isinstance(dtype_a, pl.List) or isinstance(dtype_b, pl.List):
        return _text(a, dtype_a).ne_missing(_text(b, dtype_b)) if dtype_a != dtype_b else x.ne_missing(y)
    return canonical(x.cast(pl.String)).ne_missing(canonical(y.cast(pl.String)))


def is_order_only(a, b) -> bool:
    """Dois textos de lista (itens separados por |) com os mesmos itens noutra ordem."""
    if a is None or b is None or a == b or "|" not in a:
        return False
    return sorted(a.split("|")) == sorted(b.split("|"))


def field_diff(old: pl.DataFrame, new: pl.DataFrame, key_: list) -> pl.DataFrame:
    """Uma linha por (chave, campo) que difere entre duas tabelas lidas como texto (lista = itens separados por |): campo, antes, depois; 'linha nova' e
    'linha retirada' para a chave só num lado. As colunas têm de ser as mesmas, na mesma ordem."""
    if list(old.columns) != list(new.columns):
        raise SystemExit(f"a camada mudou de colunas: só na antiga {[c for c in old.columns if c not in new.columns]}, só na nova {[c for c in new.columns if c not in old.columns]}")
    text = lambda f: f.with_columns(*[(pl.col(c).list.eval(pl.element().cast(pl.String)).list.join("|") if isinstance(t, pl.List) else pl.col(c).cast(pl.String))
                                      for c, t in f.schema.items()])
    old, new = text(old), text(new)
    columns = [c for c in old.columns if c not in key_]
    j = old.with_columns(pl.lit(True).alias("@a")).join(new.with_columns(pl.lit(True).alias("@b")), on=key_, how="full", coalesce=True, suffix="@novo", nulls_equal=True)
    schema = {**{k: pl.String for k in key_}, "campo": pl.String, "antes": pl.String, "depois": pl.String}
    parts = [j.filter(pl.col("@a").is_null()).select(*key_, pl.lit("linha nova").alias("campo"), pl.lit(None, pl.String).alias("antes"), pl.lit(None, pl.String).alias("depois")),
             j.filter(pl.col("@b").is_null()).select(*key_, pl.lit("linha retirada").alias("campo"), pl.lit(None, pl.String).alias("antes"),
                                                     pl.lit(None, pl.String).alias("depois"))]
    both = j.filter(pl.col("@a").is_not_null() & pl.col("@b").is_not_null())
    parts += [both.filter(pl.col(c).ne_missing(pl.col(f"{c}@novo"))).select(*key_, pl.lit(c).alias("campo"), pl.col(c).alias("antes"), pl.col(f"{c}@novo").alias("depois"))
              for c in columns]
    return pl.concat([p.cast(schema) for p in parts]).sort(key_ + ["campo"])


def panel_sources(formation_columns: list, panel_columns: list) -> dict:
    """{coluna da formação: coluna do painel de onde ela é copiada, ou None}: com candidatos, as colunas de mercado do painel (e as que colidem com a seleção) entram
    como v10d_<coluna>, e a coluna sem prefixo vem da seleção."""
    panel, formation = set(panel_columns), set(formation_columns)
    out = {}
    for c in formation_columns:
        if c.startswith("v10d_") and c[5:] in panel:
            out[c] = c[5:]
        elif f"v10d_{c}" in formation or c not in panel or c in ("company_id", "formation_date"):
            out[c] = None
        else:
            out[c] = c
    return out


def free_gb(path) -> float:
    return shutil.disk_usage(path).free / 1e9


def environment_ok() -> dict:
    want = {"MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1"}
    got = {k: os.environ.get(k) for k in want}
    return {"variaveis": got, "ok": got == want}


def modules(*names) -> tuple:
    return tuple(module(n) for n in names)
