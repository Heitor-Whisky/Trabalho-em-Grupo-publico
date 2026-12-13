"""Caminhos, travas e regras comuns da rodada4 (o painel vivo inteiro refeito) e da base viva sobre ela. Os scripts desta pasta o importam; execute sempre da raiz.

O mecanismo, em português simples. O latest é a capunica_base: o painel da rodada3 (01/12/2026), a base viva com a capitalização única e as marcas da regra b. A rodada4
refaz o painel inteiro com as mesmas entradas da rodada3 (a mesma safra, as mesmas versões retiradas, a mesma trava das quebras da receita), com quatro mudanças:
- a coluna ticker sai do painel (marketdata/live/release.py, DROPPED_COLUMNS), e a v10d_ticker, cópia dela, sai da formação e da base;
- a trava das quebras ganha 5 exceções (data/live/quebras_excecoes.json, versão quebras_excecoes_20261205; prova em
  data/audits/receita_ttm_011207_022012_20261205/prova.md): a receita TTM de 5 células da 011207 e da 022012 passa ao valor provado, e as razões que leem essa receita seguem;
- o preparo grava as linhas novas ordenadas (o texto do calculation_json pode mudar uma vez, só de ordem), e cada visão tem de sair com um único ttm_policy_sha256;
- a fila de curadoria passa a carregar os achados abertos e lê o registro de decisões (data/live/curadoria_decisoes.json, 11 decisões): as 4 escala_suspeita da Revee saem.
A rodada é inteira (sem --a-partir em rodar): panel_release.py e formation_panel.py mudaram, e o fecho de imports com eles.
Tudo o mais tem de sair igual ao da rodada3. Os scripts medem isso e param no que não for esperado.
"""
import json
import math
import os
import subprocess
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

# --- caminhos -----------------------------------------------------------------------------------------------------------------------------------
ROOT = Path.cwd()
O = Path(__file__).resolve().parent
R = ROOT / "data/research"
LIVE = ROOT / "data/live"
CATALOG = LIVE / "catalogo_live.json"
ENGINE = Path("C:/motor_execucoes")

LABEL = "rodada4"  # o release do painel
BASE_LABEL = "rodada4_base"  # o release da base viva sobre ele
PREVIOUS = "capunica_base"  # o latest de hoje, anterior da publicação (painel da rodada3, base com a capitalização única)
PANEL_OF_PREVIOUS = "rodada3"  # de quem é o painel do anterior
RUN = ENGINE / f"vivo_{LABEL}"  # update.Run("rodada4").work
OLD_RUN = ENGINE / "vivo_rodada3"
PUBLICATION = RUN / "publicacao"
STAGED = PUBLICATION / "release"  # o release montado por publicar --so-montar
SAFRAS = ROOT / "data/raw/safras"
SAFRA = SAFRAS / "20261124"  # a da rodada3; o preflight confere contra o preparo.json dela e para se houver safra mais nova (LEIA_ME, "Qual safra")

# --- as regras desta rodada -------------------------------------------------------------------------------------------------------------------
EXCEPTIONS = LIVE / "quebras_excecoes.json"
EXCEPTIONS_VERSION = "quebras_excecoes_20261205"
PROOF = "data/audits/receita_ttm_011207_022012_20261205/prova.md"
RULE_FILE = LIVE / "regras_release/quebras_excecoes_20261205.json"
RULE_ID = "quebras_excecoes_20261205"
VERSIONS = LIVE / "versoes_fora.json"
DECISIONS = LIVE / "curadoria_decisoes.json"
DECISIONS_COUNT = 11
REVEE = "BR_CVM_027650"
BASE_COMMIT = "1695c84"  # o master com as quatro mudanças (merge do PR 13); o commit que roda tem de descender dele
DROPPED = ["ticker"]
FORMATION_DROPPED = ["v10d_ticker"]  # a cópia de ticker na formação (formation_panel.py), e por isso na base

# As 5 exceções novas, como a prova as fixou (valor em R$; a chave é companhia, consolidado e referência, uma por célula). Valem nas duas visões, salvo a 011207 2011-09,
# que a prova fixou só na reapresentada ("visoes": ["reapresentado"]; no PIT a célula continua vazia, como na rodada3).
NEW_EXCEPTIONS = [
    {"company_id": "BR_CVM_011207", "consolidated": True, "reference_date": "2013-09-30", "action": "proven_value", "value": 9178000},
    {"company_id": "BR_CVM_011207", "consolidated": False, "reference_date": "2011-09-30", "action": "keep_sum", "visoes": ["reapresentado"]},
    {"company_id": "BR_CVM_022012", "consolidated": True, "reference_date": "2019-06-30", "action": "keep_sum"},
    {"company_id": "BR_CVM_022012", "consolidated": False, "reference_date": "2018-09-30", "action": "proven_value", "value": 306832000},
    {"company_id": "BR_CVM_022012", "consolidated": False, "reference_date": "2013-09-30", "action": "proven_value", "value": 809724000},
]
# As células do painel que a prova fixou, em R$ (o painel pode estar em outra unidade: unit_factor a mede numa célula que não muda). "muda" diz se a célula tem de mudar
# contra a rodada3; as que não mudam já tinham o valor provado (prova.md: a visão reapresentada hoje tem 314.676 e 809.724). A exceção só age onde a trava de quebras age: na
# reapresentada da 022012 2018-09 vale a reapresentação da companhia, 306.834 (decisão de 06/12/2026, depois do 4a da retomada).
EXPECTED = [
    {"company_id": "BR_CVM_011207", "reference_date": "2013-09-30", "coluna": "revenue_ttm", "valor": 9178000, "muda": True},
    {"company_id": "BR_CVM_011207", "reference_date": "2013-09-30", "coluna": "revenue_ttm_restated", "valor": 9178000, "muda": True},
    {"company_id": "BR_CVM_011207", "reference_date": "2011-09-30", "coluna": "revenue_ttm_restated", "valor": 101655000, "muda": True},
    {"company_id": "BR_CVM_022012", "reference_date": "2019-06-30", "coluna": "revenue_ttm", "valor": 314676000, "muda": True},
    {"company_id": "BR_CVM_022012", "reference_date": "2019-06-30", "coluna": "revenue_ttm_restated", "valor": 314676000, "muda": False},
    {"company_id": "BR_CVM_022012", "reference_date": "2018-09-30", "coluna": "revenue_ttm", "valor": 306832000, "muda": True},
    {"company_id": "BR_CVM_022012", "reference_date": "2018-09-30", "coluna": "revenue_ttm_restated", "valor": 306834000, "muda": False},  # a reapresentada não passa pela trava: vale a reapresentação da companhia (decisão de 06/12/2026)
    {"company_id": "BR_CVM_022012", "reference_date": "2013-09-30", "coluna": "revenue_ttm", "valor": 809724000, "muda": True},
    {"company_id": "BR_CVM_022012", "reference_date": "2013-09-30", "coluna": "revenue_ttm_restated", "valor": 809724000, "muda": False},
]
UNIT_ANCHOR = EXPECTED[4]  # 022012 2019-06-30 reapresentada: 314.676 mil na rodada3, e não muda
# round7__revenue_ttm é outra coluna direta da regra; na célula de uma exceção ela só pode mudar para o valor novo de revenue_ttm (a mesma visão, PIT).
FOLLOWS = {"round7__revenue_ttm": "revenue_ttm"}

# --- pastas protegidas -----------------------------------------------------------------------------------------------------------------------------
# A lista do pesquisador. Os globos (vivo_rodada3*, auditoria_20261128_*) são resolvidos pelo preflight, que grava a lista que achou.
PROTECTED = [LIVE / "bloco8_3", LIVE / "bases/viva_20261125_auditoria", LIVE / "rodada3", LIVE / "bases/viva_20261125_rodada3", LIVE / "bases/viva_20261125_capunica",
             ENGINE / "vivo_rodada3*", ENGINE / "rodada3_formacao", ENGINE / "rodada3_base", ENGINE / "auditoria_20261128_*", ENGINE / "ebitda_divulgado_20261129",
             ROOT / "data/audits/ebitda_divulgado_calibracao_20261129"]
# As outras pastas que a cadeia lê e não escreve. vivo_capunica e vivo_capunica_base foram apagadas em 05/12/2026 (autorizado): ficam na lista para o retrato as registrar
# ausentes; se uma delas voltar a existir, todo passo para (require_snapshot). Nenhum passo as lê (a formação da capunica é a refeita, OLD_FORMATION).
READ_ONLY = [LIVE / PREVIOUS, LIVE / "rodada3_base", ENGINE / "vivo_capunica", ENGINE / "vivo_capunica_base", ENGINE / "vivo_base_v17", R / "base_viva_rodada3_20261201",
             R / "ff3_capitalizacao_unica_20261203", R / "ff3_capitalizacao_auditoria_20261128", SAFRA]

# --- a base viva sobre o painel novo ----------------------------------------------------------------------------------------------------------------
OLD_BASE = LIVE / "bases/viva_20261125_capunica"
NEW_BASE = LIVE / "bases/viva_20261125_rodada4"
# A formação A/B da capunica. A original (C:/motor_execucoes/vivo_capunica/formacao) foi apagada em 05/12/2026; o passo 7a (refazer_formacao_capunica.py) a refaz aqui, com a
# configuração e os insumos da capunica, e prova que é a mesma (base_viva/capunica_refeita/prova.json): painel_formacao.parquet com o sha256 que
# base_capunica_20261204/formacao/comparacao.json gravou, os outros arquivos iguais byte a byte aos da rodada3_formacao, como a comparação da capunica achou. A pasta fica fora do
# retrato das protegidas (o 7a a cria depois do preflight): cada passo que a lê confere o sha256 de cada arquivo contra a prova (base_comum.approved_refeita), e
# assert_writable recusa escrita nela fora do 7a.
OLD_FORMATION = ENGINE / "vivo_capunica_refeita/formacao"
DELETED_CAPUNICA = ENGINE / "vivo_capunica"  # o staging apagado; a configuração da base da capunica (base_rodada.json) ainda cita a formação B e a camada de marcas dele
R3_FORMATION = ENGINE / "rodada3_formacao"  # a formação de onde a capunica partiu (protegida); a capunica mudou nela só a capitalização
CAP_CAPITALIZATION = R / "ff3_capitalizacao_unica_20261203/capitalizacao_documental_contemporanea.parquet"  # a capitalização única que a formação da capunica leu
STALE_STAGING = "vivo_capunica"  # nenhuma configuração nova (formação B, base) pode citar o staging da capunica: o apagado nem a formação refeita
OLD_LAYERS = R / "base_viva_rodada3_20261201"  # metadados, revisões e catálogo B3 que a capunica_base leu (os da rodada3)
OLD_MARKS = OLD_BASE / "marcas.csv"  # a camada de marcas que a capunica_base leu (regra b), copiada para a base por copiar.py
CAPUNICA = ROOT / "data/audits/base_capunica_20261204"
CAP_LOG = CAPUNICA / "marcas/log_marca.csv"  # o log da marca capitalizacao_viva_corrigida da regra b (única + auditoria)
AUDIT_LOG = R / "ff3_capitalizacao_auditoria_20261128/correcoes_capitalizacao_auditoria.csv"
BASE_STAGING = ENGINE / f"vivo_{BASE_LABEL}"  # atualizar base rodada4_base usa a subpasta publicacao; a cadeia usa as outras
FORMATION = BASE_STAGING / "formacao"
LAYERS = BASE_STAGING / "camadas"
RUN_BASE = BASE_STAGING / "base"
KEY = ["company_id", "formation_date"]
PK = ["company_id", "reference_date"]
CELL = ["company_id", "reference_date", "variable"]
PANEL_TABLE = "painel_formacao.parquet"
FORMATION_FILES = {"panel": PANEL_TABLE, "returns": "retornos_formacao.parquet", "fallback_panel": "demonstracoes_anteriores.parquet"}
# A decisão do pesquisador de 01/12/2026 (base_rodada3): a correção da v17 vale só sobre o valor que ela corrigiu. Mantida aqui.
CORRECOES_V17 = "so_sobre_valor_corrigido"
CORRECTIONS_NAME = "correcoes_valor_rodada4.csv"
REMOVED_CORRECTIONS = "correcoes_valor_retiradas.csv"

# Classes das células do painel (conferir_painel.py), lidas pela formação e pela trava.
RULE, SUMMARY, COMPANION, NOISE, NO_CAUSE = "regra", "resumo", "companheira", "ruido", "inesperada"
DIRECT, DERIVED, FOLLOW = "excecao", "derivada", "acompanha"
ACCEPTED = (DIRECT, DERIVED, COMPANION, SUMMARY, FOLLOW)


def sha(path) -> str:
    return compute_file_sha256(Path(path))


def plain(path) -> str:
    """Caminho absoluto sem seguir junction (como market.derive_configuration grava)."""
    return os.path.normpath(os.path.abspath(str(path)))


def norm(path) -> str:
    """Um caminho comparável, qualquer que seja a barra ou a caixa com que foi gravado."""
    return str(path).replace("\\", "/").casefold()


def rel(path) -> str:
    p = Path(path)
    return p.relative_to(ROOT).as_posix() if p.is_absolute() and p.is_relative_to(ROOT) else str(p).replace("\\", "/")


def read_json(path) -> dict:
    return json.loads(Path(path).read_text("utf8"))


def write_json(path, value) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")


def day(frame: pl.DataFrame) -> pl.DataFrame:
    """Toda coluna de data (nome terminado em _date) como texto do dia."""
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in frame.columns if c.endswith("_date"))


def strings(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)
    elif isinstance(value, str):
        yield value


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf8").stdout.strip()


# --- pastas que a cadeia não escreve ---------------------------------------------------------------------------------------------------------------

def folders(patterns) -> list:
    """As pastas de uma lista com globos (vivo_rodada3* acha vivo_rodada3 e as irmãs), sem repetir. Um globo sem pasta fica como está, para o retrato dizer 'ausente'."""
    out = []
    for p in patterns:
        if any(ch in p.name for ch in "*?["):
            found = sorted(x for x in p.parent.glob(p.name) if x.is_dir()) if p.parent.exists() else []
            out += found or [p]
        else:
            out.append(p)
    return list(dict.fromkeys(out))


def _inside(path, folder) -> bool:
    a, b = norm(plain(path)).rstrip("/"), norm(plain(folder)).rstrip("/")
    if any(ch in b for ch in "*?["):
        from fnmatch import fnmatchcase

        return fnmatchcase(a, b) or fnmatchcase(a, b + "/*")  # o * do fnmatch atravessa a barra: a segunda forma cobre toda subpasta
    return a == b or a.startswith(b + "/")


def assert_writable(*paths) -> None:
    """Para antes de escrever dentro de uma pasta protegida ou só de leitura (globos incluídos), ou da formação refeita da capunica (só o passo 7a a escreve)."""
    bad = [str(p) for p in paths for f in (*PROTECTED, *READ_ONLY, OLD_FORMATION) if _inside(p, f)]
    if bad:
        raise SystemExit(f"escrita recusada em pasta protegida ou só de leitura: {bad}")


def snapshot(patterns=None) -> dict:
    """{pasta: {arquivo: [tamanho, data de modificação em ns]}}, sem seguir junction nem link simbólico e sem __pycache__. Pasta ausente: None."""
    out = {}
    for folder in folders(patterns if patterns is not None else [*PROTECTED, *READ_ONLY]):
        if not folder.exists():
            out[norm(folder)] = None
            continue
        if folder.is_file():
            s = folder.stat()
            out[norm(folder)] = {folder.name: [s.st_size, s.st_mtime_ns]}
            continue
        files = {}
        for top, dirs, names in os.walk(folder, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__" and not os.path.islink(os.path.join(top, d))
                             and not (hasattr(os.path, "isjunction") and os.path.isjunction(os.path.join(top, d))))
            for n in sorted(names):
                p = os.path.join(top, n)
                if os.path.islink(p):
                    continue
                s = os.stat(p, follow_symlinks=False)
                files[Path(p).relative_to(folder).as_posix()] = [s.st_size, s.st_mtime_ns]
        out[norm(folder)] = files
    return out


SNAPSHOT = O / "preflight/protegidos.json"


def snapshot_changes(before: dict, now: dict) -> dict:
    """{pasta: arquivos novos, retirados ou alterados} entre dois retratos. Vazio quando nada mudou."""
    out = {}
    for folder in sorted(set(before) | set(now)):
        a, b = before.get(folder), now.get(folder)
        if a == b:
            continue
        if a is None or b is None:
            out[folder] = {"antes": "ausente" if a is None else "presente", "agora": "ausente" if b is None else "presente"}
            continue
        out[folder] = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))[:30]
    return out


def require_snapshot() -> None:
    changed = snapshot_changes(read_json(SNAPSHOT), snapshot())
    if changed:
        raise SystemExit(f"uma pasta protegida ou só de leitura mudou depois do preflight: {changed}")


def approved(name: str, identity_files=()) -> dict:
    """Um resultado JSON desta pasta aprovado (tudo_ok) e, quando ``identity_files`` são dados, ainda com o sha256 que ele gravou deles."""
    path = O / name
    result = read_json(path) if path.exists() else {}
    if not result.get("tudo_ok"):
        raise SystemExit(f"{name} não aprovou: rode o passo que o grava (LEIA_ME.md)")
    recorded = result.get("identidade") or {}
    for p in identity_files:
        if recorded.get(rel(p)) != (sha(p) if Path(p).exists() else None):
            raise SystemExit(f"{rel(p)} mudou depois de {name}: rode de novo o passo que grava {name}")
    return result


def identity(*paths) -> dict:
    return {rel(p): sha(p) if Path(p).exists() else None for p in paths}


# O que um preflight aprovado tem de continuar valendo em todo passo. O catálogo fica fora: o registro da rodada4 o muda no meio da cadeia, e cada passo confere o latest.
PREFLIGHT_IDENTITY = (O / "comum.py", O / "preflight.py", EXCEPTIONS, DECISIONS, VERSIONS, RULE_FILE)
# O fecho do motor: o que, mudado entre o commit aprovado e o HEAD, muda o que a rodada calcula. Um commit fora dele (documentação, um script de conferência) não invalida
# o preflight; um script desta pasta com mudança local não commitada, sim (WATCHED).
ENGINE_PATHS = ["marketdata", "data/live/quebras_excecoes.json", "data/live/curadoria_decisoes.json", "data/live/versoes_fora.json", "data/live/regras_curadas.json",
                "data/live/regras_release"]
WATCHED = [*ENGINE_PATHS, f"{rel(O)}/*.py"]  # os scripts desta pasta (não os resultados nem a documentação)


def local_changes() -> list:
    """Mudanças locais (não commitadas, inclusive arquivo novo não ignorado) no fecho do motor e nos scripts desta pasta."""
    return [line for line in git("status", "--porcelain", "--", *WATCHED).splitlines() if line.strip()]


def engine_changed_since(commit: str) -> list:
    """Os arquivos do fecho do motor que diferem entre ``commit`` e o HEAD (vazio: o motor é o mesmo)."""
    done = subprocess.run(["git", "diff", "--name-only", commit, "HEAD", "--", *ENGINE_PATHS], cwd=ROOT, capture_output=True, text=True, encoding="utf8")
    if done.returncode:
        return [f"git diff falhou: {done.stderr.strip()}"]
    return [line for line in done.stdout.splitlines() if line.strip()]


def approved_preflight() -> dict:
    result = approved("preflight.json", PREFLIGHT_IDENTITY)
    if not SNAPSHOT.exists() or sha(SNAPSHOT) != result.get("protegidos_sha256"):
        raise SystemExit("o retrato das pastas protegidas não é o que o preflight gravou: rode o preflight.py de novo")
    changed = engine_changed_since(result["checagens"]["git"]["commit"])
    if changed:
        raise SystemExit(f"o fecho do motor mudou depois do commit que o preflight aprovou ({changed[:10]}): rode o preflight.py de novo")
    dirty = local_changes()
    if dirty:
        raise SystemExit(f"mudança local não commitada no motor ou nos scripts desta pasta ({dirty[:10]}): commit ou desfaça antes de seguir")
    return result


def keep_approved(name: str, result: dict) -> str:
    """O nome em que gravar um resultado de preflight: o próprio, salvo se ele reprovou e o arquivo atual é um preflight aprovado (então <nome>_reprovado.json, para não
    destruir a aprovação que os passos seguintes leem)."""
    path = O / name
    if result.get("tudo_ok") or not path.exists():
        return name
    try:
        current = read_json(path)
    except ValueError:
        return name
    return name.replace(".json", "_reprovado.json") if current.get("tudo_ok") else name


def cells_name(saida: str) -> str:
    """O CSV de células de uma conferência do painel, derivado do nome da saída (conferencia_painel.json -> celulas_painel.csv; conferencia_painel_registrado.json ->
    celulas_painel_registrado.csv): a conferência do registrado não sobrescreve a evidência da do staging."""
    stem = Path(saida).name.removesuffix(".json")
    return f"celulas_{stem.removeprefix('conferencia_')}.csv"


def catalog_latest() -> str:
    return read_json(CATALOG).get("latest")


# --- funções puras (testadas em tests/test_rodada4.py) --------------------------------------------------------------------------------------------

def new_exceptions(document: dict) -> tuple:
    """(as entradas de quebras_excecoes.json provadas em PROOF, problemas): a versão tem de ser EXCEPTIONS_VERSION e as entradas com essa prova têm de ser exatamente
    NEW_EXCEPTIONS (companhia, consolidado, referência, ação, valor e visoes; sem 'visoes', nas duas visões)."""
    problems = []
    if document.get("versao") != EXCEPTIONS_VERSION:
        problems.append(f"versão {document.get('versao')!r}, esperada {EXCEPTIONS_VERSION!r}")
    found = [e for e in document.get("excecoes", []) if e.get("proof") == PROOF]
    got = sorted((e["company_id"], bool(e["consolidated"]), e["reference_date"], e["action"], e.get("value"), tuple(sorted(e.get("visoes") or ()))) for e in found)
    want = sorted((e["company_id"], e["consolidated"], e["reference_date"], e["action"], e.get("value"), tuple(sorted(e.get("visoes") or ()))) for e in NEW_EXCEPTIONS)
    if got != want:
        problems.append(f"entradas com a prova {PROOF}: {got}, esperadas {want}")
    return found, problems


def unit_factor(value) -> float:
    """O fator entre o valor em R$ da prova e a unidade do painel, medido na célula âncora (UNIT_ANCHOR, que não muda): 1 (R$) ou 0,001 (R$ mil). Outra coisa para."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        raise SystemExit("a célula âncora da unidade (022012 2019-06-30 revenue_ttm_restated) está vazia no painel anterior")
    for factor in (1.0, 1e-3):
        if math.isclose(float(value), UNIT_ANCHOR["valor"] * factor, rel_tol=1e-9):
            return factor
    raise SystemExit(f"a célula âncora vale {value}, nem {UNIT_ANCHOR['valor']} (R$) nem {UNIT_ANCHOR['valor'] / 1000} (R$ mil): confira a unidade do painel")


def schema_check(old_columns: list, new_columns: list, dropped: list) -> dict:
    """As colunas do painel novo: as do anterior menos ``dropped``, na mesma ordem, sem coluna nova."""
    gone = [c for c in old_columns if c not in new_columns]
    added = [c for c in new_columns if c not in old_columns]
    order = [c for c in old_columns if c in new_columns] == [c for c in new_columns if c in old_columns]
    return {"retiradas": gone, "novas": added, "ordem_igual": order, "ok": sorted(gone) == sorted(dropped) and not added and order}


def _float(text):
    try:
        return None if text is None or text == "" else float(text)
    except ValueError:
        return None


def close(x, y, tol: float = 1e-9) -> bool:
    """Dois números iguais a ``tol`` relativo (vazio só com vazio, NaN como vazio)."""
    nx = x is None or (isinstance(x, float) and math.isnan(x))
    ny = y is None or (isinstance(y, float) and math.isnan(y))
    if nx or ny:
        return nx and ny
    return math.isclose(float(x), float(y), rel_tol=tol, abs_tol=0.0)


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


CELL_SCHEMA = {"company_id": pl.String, "reference_date": pl.String, "coluna": pl.String, "antes": pl.String, "depois": pl.String, "liberada": pl.Boolean,
               "classe": pl.String, "regra": pl.String, "prova": pl.String}


def panel_cells(old: pl.DataFrame, new: pl.DataFrame, rule: dict, keys: pl.DataFrame, factor: float) -> pl.DataFrame:
    """Toda célula das chaves do painel anterior que difere, exatamente, no painel novo (fora das colunas retiradas), com a classe. ``rule``: o arquivo de regra carregado
    (rules.load); ``keys``: as (company_id, reference_date) das exceções novas; ``factor``: unit_factor. Classes, nesta ordem:
    - ruido: diferença que rules.differs não conta (números a 1e-9 relativo, com piso 1), como o release;
    - excecao: coluna direta da regra numa chave de exceção, com o valor de EXPECTED (vezes ``factor``) quando a célula está lá; fora de EXPECTED, a coluna de FOLLOWS
      (acompanha) tem de ir ao valor novo da coluna que ela segue na mesma linha;
    - derivada: coluna derivada da regra (colunas_derivadas) cuja fonte mudou na mesma companhia, na mesma data ou nos meses da regra;
    - companheira: X__gap, X__gap_cause, X__gap_operand, X__route_class de uma coluna X com célula excecao ou derivada na mesma linha;
    - resumo: coluna de resumo (rules.SUMMARY) numa linha com célula excecao ou derivada;
    - inesperada: o resto, inclusive coluna direta fora das chaves de exceção ou com valor diferente do provado.
    Uma chave nova ou retirada para a execução."""
    from marketdata.live import rules as rule_files

    if old.join(new, on=PK, how="anti").height or new.join(old, on=PK, how="anti").height:
        raise SystemExit("o painel novo tem chave nova ou retirada: a rodada4 não traz documento novo")
    common = [c for c in old.columns if c in new.columns and c not in PK]
    both = old.select(PK + common).join(new.select(PK + common), on=PK, how="inner", suffix="@novo")
    parts = []
    for c in common:
        d = both.filter(exact_differs(c, f"{c}@novo", old.schema[c], new.schema[c]))
        if d.height:
            parts.append(d.select(*PK, pl.lit(c).alias("coluna"), _text(c, old.schema[c]).alias("antes"), _text(f"{c}@novo", new.schema[c]).alias("depois"),
                                  rule_files.differs(c, old.schema).alias("liberada")))
    if not parts:
        return pl.DataFrame(schema=CELL_SCHEMA)
    cells = pl.concat(parts)
    rules = [rule]
    names = cells["coluna"].unique().to_list()
    is_direct = {n: rule_files.rule_of(n, rules, "colunas") is not None and rule_files.base_name(n) == n for n in names}
    is_companion = {n: rule_files.base_name(n) != n for n in names}
    exception_rows = keys.select(PK).unique().with_columns(pl.lit(True).alias("@chave"))
    cells = cells.join(exception_rows, on=PK, how="left").with_columns(pl.col("@chave").fill_null(False))
    expected = pl.DataFrame([{"company_id": e["company_id"], "reference_date": e["reference_date"], "coluna": e["coluna"], "@esperado": float(e["valor"]) * factor}
                             for e in EXPECTED], schema={"company_id": pl.String, "reference_date": pl.String, "coluna": pl.String, "@esperado": pl.Float64})
    cells = cells.join(expected, on=[*PK, "coluna"], how="left")
    # FOLLOWS: o valor novo da coluna seguida, na mesma linha
    follow = []
    for col, target in FOLLOWS.items():
        if target in new.columns:
            follow.append(new.select(*PK, pl.lit(col).alias("coluna"), pl.col(target).cast(pl.Float64).alias("@segue")))
    if follow:
        cells = cells.join(pl.concat(follow), on=[*PK, "coluna"], how="left")
    else:
        cells = cells.with_columns(pl.lit(None, pl.Float64).alias("@segue"))
    depois = pl.col("depois").cast(pl.Float64, strict=False)
    rel_ok = lambda target: ((depois - target).abs() <= 1e-9 * pl.max_horizontal(depois.abs(), target.abs(), pl.lit(1.0))).fill_null(False)
    direct_names = [n for n, v in is_direct.items() if v]
    direct_ok = (pl.col("coluna").is_in(direct_names) & pl.col("@chave")
                 & pl.when(pl.col("@esperado").is_not_null()).then(rel_ok(pl.col("@esperado")))
                 .when(pl.col("coluna").is_in(list(FOLLOWS))).then(rel_ok(pl.col("@segue"))).otherwise(pl.lit(False)))
    follow_ok = pl.col("coluna").is_in(list(FOLLOWS)) & pl.col("@esperado").is_null()
    # derivadas, linha a linha (a fonte mudou na mesma companhia, na mesma data ou nos meses da regra)
    moved = {}

    def changed_rows(column):
        if column not in moved:
            moved[column] = both.filter(rule_files.differs(column, old.schema)).select(PK) if column in common else both.clear().select(PK)
        return moved[column]

    cells = cells.with_columns(pl.lit(False).alias("@derivada"))
    for name in names:
        if is_companion[name]:
            continue
        spec = rule_files.derived_spec(name, rule, "colunas")
        if spec is None:
            continue
        hits = pl.concat([changed_rows(s).with_columns(rule_files._shift(-m)) for s in spec["fontes"] for m in spec.get("meses", [0])]).select(
            "company_id", pl.col("_data").alias("reference_date")).unique().with_columns(pl.lit(True).alias("@hit"))
        cells = cells.join(hits, on=PK, how="left", maintain_order="left")
        cells = cells.with_columns(((pl.col("coluna") == name) & pl.col("@hit").fill_null(False) | pl.col("@derivada")).alias("@derivada")).drop("@hit")
    base_cls = (pl.when(~pl.col("liberada")).then(pl.lit(NOISE)).when(direct_ok).then(pl.lit(DIRECT)).when(pl.col("@derivada")).then(pl.lit(DERIVED))
                .otherwise(pl.lit(None, pl.String)))
    cells = cells.with_columns(base_cls.alias("@classe"))
    # companheiras e resumo seguem as células excecao/derivada da mesma linha
    owners = cells.filter(pl.col("@classe").is_in([DIRECT, DERIVED])).select(*PK, pl.col("coluna").alias("@dona")).unique()
    cells = cells.with_columns(pl.col("coluna").map_elements(rule_files.base_name, return_dtype=pl.String).alias("@dona"))
    cells = cells.join(owners.with_columns(pl.lit(True).alias("@tem_dona")), on=[*PK, "@dona"], how="left")
    rows_with_rule = owners.select(PK).unique().with_columns(pl.lit(True).alias("@linha_regra"))
    cells = cells.join(rows_with_rule, on=PK, how="left")
    summary = sorted({c for n, extra in rule_files.SUMMARY.items() for c in (n, *extra)})
    cls = (pl.when(pl.col("@classe").is_not_null()).then(pl.col("@classe"))
           .when(pl.col("coluna").map_elements(lambda n: is_companion.get(n, False), return_dtype=pl.Boolean) & pl.col("@tem_dona").fill_null(False)).then(pl.lit(COMPANION))
           .when(pl.col("coluna").is_in(summary) & pl.col("@linha_regra").fill_null(False)).then(pl.lit(SUMMARY))
           .otherwise(pl.lit(NO_CAUSE)))
    cls = pl.when((cls == DIRECT) & follow_ok).then(pl.lit(FOLLOW)).otherwise(cls)
    prova = (pl.when(pl.col("coluna").is_in(direct_names) & ~pl.col("@chave")).then(pl.lit("coluna direta da regra fora das chaves das exceções"))
             .when(pl.col("coluna").is_in(direct_names) & pl.col("@esperado").is_not_null() & ~rel_ok(pl.col("@esperado")))
             .then(pl.concat_str(pl.lit("valor diferente do provado: esperado "), pl.col("@esperado").cast(pl.String)))
             .when(pl.col("coluna").is_in(direct_names) & pl.col("@esperado").is_null() & ~pl.col("coluna").is_in(list(FOLLOWS)))
             .then(pl.lit("coluna direta numa chave de exceção fora das células provadas (EXPECTED): confira contra a prova antes de concluir"))
             .when(cls == DIRECT).then(pl.lit(PROOF)).otherwise(pl.lit(None, pl.String)))
    regra = pl.when(cls.is_in([DIRECT, DERIVED, COMPANION, FOLLOW])).then(pl.lit(RULE_ID)).when(cls == SUMMARY).then(pl.lit(rule_files.SUMMARY_RULE)).otherwise(pl.lit(None, pl.String))
    return cells.with_columns(cls.alias("classe"), regra.alias("regra"), prova.alias("prova")).select(list(CELL_SCHEMA)).sort(PK + ["coluna"])


def expected_check(new: pl.DataFrame, old: pl.DataFrame, factor: float) -> list:
    """Cada célula de EXPECTED no painel novo, com o valor provado (vezes ``factor``) e, se 'muda', diferente do anterior. Devolve as linhas, com ok."""
    out = []
    for e in EXPECTED:
        get = lambda f: f.filter((pl.col("company_id") == e["company_id"]) & (pl.col("reference_date") == e["reference_date"]))
        a, b = get(old), get(new)
        before = a[e["coluna"]][0] if a.height == 1 and e["coluna"] in a.columns else None
        after = b[e["coluna"]][0] if b.height == 1 and e["coluna"] in b.columns else None
        target = e["valor"] * factor
        ok = b.height == 1 and close(after, target) and (not e["muda"] or not close(before, after))
        out.append({**e, "esperado_na_unidade_do_painel": target, "antes": before, "depois": after, "ok": bool(ok)})
    return out


def single_ttm(per_view: dict) -> dict:
    """{visão: [hashes]} -> ok só com um hash por visão (nulo conta como valor, como a exportação)."""
    mixed = {k: v for k, v in per_view.items() if len(v) != 1}
    return {"por_visao": per_view, "visoes_com_mais_de_um": mixed, "ok": bool(per_view) and not mixed}


FINDING = ["company_id", "reference_date", "document_id", "detector"]


def queue_check(old: pl.DataFrame, new: pl.DataFrame, receipt: dict, decisions: list) -> dict:
    """A fila nova contra a anterior. Esperado: as escala_suspeita decididas da Revee fora (estado decidido no registro) e contadas em fora_por_decisao; decisoes_sem_achado
    vazio; as outras escala_suspeita iguais às da fila anterior (o detector relê o painel inteiro); nenhum achado novo de documento (a rodada4 não tem documento novo)."""
    key = lambda f: f.select([pl.col(c).cast(pl.String) for c in FINDING])
    revee = [d for d in decisions if d["company_id"] == REVEE and d["detector"] == "escala_suspeita" and d["estado"] in ("revisado_sem_mudanca", "regra")]
    revee_keys = pl.DataFrame([{c: (None if d.get(c) in (None, "") else str(d[c])) for c in FINDING} for d in revee], schema=dict.fromkeys(FINDING, pl.String))
    in_new = key(new).join(revee_keys, on=FINDING, how="semi", nulls_equal=True)
    in_old = key(old).join(revee_keys, on=FINDING, how="semi", nulls_equal=True)
    # Independente da chave: se o documento ou a data da fila não casarem com os do registro, in_new dá 0 por não casar. Por isso a fila nova não pode ter nenhuma
    # escala_suspeita da Revee, e a anterior tinha de ter as 4 pela chave do registro (prova de que a chave casa).
    revee_new = new.filter((pl.col("company_id").cast(pl.String) == REVEE) & (pl.col("detector").cast(pl.String) == "escala_suspeita")).height
    scale = lambda f: key(f).filter(pl.col("detector") == "escala_suspeita").unique()
    expected_scale = scale(old).join(revee_keys, on=FINDING, how="anti", nulls_equal=True)
    extra = scale(new).join(expected_scale, on=FINDING, how="anti", nulls_equal=True)
    missing = expected_scale.join(scale(new), on=FINDING, how="anti", nulls_equal=True)
    cur = receipt.get("curadoria") or {}
    unmatched = cur.get("decisoes_sem_achado")
    docs_new = key(new).filter(~pl.col("detector").is_in(["escala_suspeita", "linha_nova"])).join(key(old), on=FINDING, how="anti", nulls_equal=True)
    every = pl.DataFrame([{c: (None if d.get(c) in (None, "") else str(d[c])) for c in FINDING} for d in decisions], schema=dict.fromkeys(FINDING, pl.String))
    # Só informativo: curation.carry confere decisoes_sem_achado só para as decisões lidas na fila do release anterior (campo release igual a ele); as 11 de hoje foram
    # lidas na fila do bloco7, então a lista sai vazia por construção. Esta contagem mostra quantas chaves do registro a fila anterior ainda tinha.
    out = {"decisoes_na_fila_anterior": key(old).join(every, on=FINDING, how="semi", nulls_equal=True).height,
           "releases_em_que_as_decisoes_foram_lidas": sorted({str(d.get("release")) for d in decisions}),
           "revee_decididas": len(revee), "revee_na_fila_anterior": in_old.height, "revee_na_fila_nova": in_new.height,
           "revee_escala_suspeita_na_fila_nova": revee_new,
           "fora_por_decisao": cur.get("fora_por_decisao"), "decisoes_sem_achado": unmatched, "novos": cur.get("novos"), "carregados": cur.get("carregados"),
           "escala_suspeita_a_mais": extra.rows(), "escala_suspeita_a_menos": missing.rows(), "achados_de_documento_novos": docs_new.rows(),
           "linhas": [old.height, new.height], "por_estado": cur.get("por_estado")}
    if in_old.height != len(revee):
        out["motivo"] = (f"a fila anterior tem {in_old.height} das {len(revee)} chaves da Revee do registro: a chave do registro não casa com a da fila (documento ou data); "
                         "a saída das 4 não pode ser provada pela chave")
    elif revee_new:
        out["motivo"] = f"a fila nova ainda tem {revee_new} escala_suspeita da Revee"
    out["ok"] = (len(revee) == 4 and in_old.height == len(revee) and in_new.height == 0 and revee_new == 0 and unmatched == [] and (cur.get("fora_por_decisao") or 0) >= len(revee)
                 and not extra.height and not missing.height and not docs_new.height)
    return out


def _sorted_json(value):
    if isinstance(value, dict):
        return {k: _sorted_json(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        items = [_sorted_json(v) for v in value]
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False, default=str))
    return value


HASH_LEAVES = ("version", "contract", "guard_version")  # campos-folha de identidade; um contract que é dicionário é comparado por dentro


def _drop_hashes(value):
    """O JSON sem os campos de hash (nome terminado em sha256) e sem os campos-folha de versão e de identidade de contrato (o hash da convenção do TTM muda com a versão da
    trava, em toda célula, sem mudar valor). Um dicionário ou lista sob version, contract ou guard_version continua comparado, sem os seus campos de hash."""
    if isinstance(value, dict):
        return {k: _drop_hashes(v) for k, v in value.items()
                if not (k.endswith("sha256") or (k in HASH_LEAVES and not isinstance(v, (dict, list))))}
    if isinstance(value, list):
        return [_drop_hashes(v) for v in value]
    return value


def calc_change(a, b) -> str:
    """Como dois textos de calculation_json diferem: igual, so_ordem (as mesmas listas noutra ordem), so_identidade (também campos de hash ou de versão do contrato) ou
    conteudo. Um texto que não é JSON só é igual a si mesmo."""
    if a == b:
        return "igual"
    try:
        x, y = json.loads(a), json.loads(b)
    except (TypeError, ValueError):
        return "conteudo"
    if _sorted_json(x) == _sorted_json(y):
        return "so_ordem"
    if _sorted_json(_drop_hashes(x)) == _sorted_json(_drop_hashes(y)):
        return "so_identidade"
    return "conteudo"


def order_only(a, b, sep: str = "|") -> bool:
    """Dois textos de lista (itens separados por ``sep``) com os mesmos itens noutra ordem."""
    if a is None or b is None or a == b:
        return False
    return sorted(a.split(sep)) == sorted(b.split(sep))


def retire_corrections(corrections: pl.DataFrame, cells: pl.DataFrame) -> tuple:
    """(mantidas, retiradas): CORRECOES_V17 = so_sobre_valor_corrigido. Uma correção da v17 (company_id, reference_date, variable) cuja célula do painel mudou na rodada4
    (``cells``: conferir_painel, colunas coluna e classe) sai; a retirada guarda a classe da célula, que tem de ser aceita (ACCEPTED)."""
    c = cells.select(*PK, pl.col("coluna").alias("variable"), "classe").unique(subset=[*PK, "variable"])
    marked = corrections.join(c, on=[*PK, "variable"], how="left")
    return marked.filter(pl.col("classe").is_null()).drop("classe"), marked.filter(pl.col("classe").is_not_null())


def limit_proven(values_a: dict, values_b: dict, recorded_a: tuple, recorded_b: tuple, quantiles: tuple, caused: set) -> dict:
    """A prova de um limite de winsorização que mudou (como a trava da capunica): os quantis recalculados sobre a população de A e a de B (dicts chave -> valor admissível ou
    None) são os gravados, e as duas populações só diferem em chaves de ``caused`` (linhas com causa direta). Devolve o resultado com as listas."""
    import pandas as pd

    lo, hi = quantiles
    qa = pd.Series([v for v in values_a.values()], dtype="float64")
    qb = pd.Series([v for v in values_b.values()], dtype="float64")
    rec_a = (float(qa.quantile(lo)), float(qa.quantile(hi)))
    rec_b = (float(qb.quantile(lo)), float(qb.quantile(hi)))
    same_a = close(rec_a[0], recorded_a[0], 1e-12) and close(rec_a[1], recorded_a[1], 1e-12)
    same_b = close(rec_b[0], recorded_b[0], 1e-12) and close(rec_b[1], recorded_b[1], 1e-12)
    keys = set(values_a) | set(values_b)
    differs = sorted(k for k in keys if not close(values_a.get(k), values_b.get(k), 1e-12))
    outside = [k for k in differs if k not in caused]
    return {"recalculado_igual_a": same_a, "recalculado_igual_b": same_b, "linhas_que_mudaram": differs, "linhas_sem_causa": outside,
            "provada": bool(same_a and same_b and differs and not outside)}


def capunica_source(path):
    """De onde ler hoje um insumo que a configuração da base da capunica (base_rodada.json) cita no staging apagado (DELETED_CAPUNICA): a formação passa à refeita
    (OLD_FORMATION, mesmo caminho relativo) e a camada de marcas à cópia que copiar.py da capunica pôs na base (OLD_MARKS). Outro caminho fica como está. O sha256 de quem
    responde tem de ser o que o manifest da base da capunica registrou para o caminho citado (configurar_base.py)."""
    text = str(path).replace("\\", "/")
    formation = norm(DELETED_CAPUNICA / "formacao") + "/"
    if text.casefold().startswith(formation):
        return OLD_FORMATION / text[len(formation):]
    if text.casefold() == norm(DELETED_CAPUNICA / "marcas/marcas.csv"):
        return OLD_MARKS
    return Path(path)
