"""Caminhos, travas e regras comuns da base viva refeita com a capitalização única (os scripts desta pasta o importam; executar sempre da raiz).

O mecanismo, em português simples. A base viva vigente (data/live/bases/viva_20261125_rodada3, release rodada3_base) leu o valor de mercado de cada linha da capitalização
da auditoria de 28/11/2026 (ff3_capitalizacao_auditoria_20261128). A capitalização única (ff3_capitalizacao_unica_20261203, partes A, B e C) parte dessa mesma tabela e muda
só me_documental de linhas mensais decididas, cada uma com a coluna de registro correcao_unica ("A:erro_provado", "B:recuo_fre", "B:NA:<causa>",
"C:NA:escala_contradiz_capital") e o valor anterior em me_documental_antes_unica. A formação lê da capitalização só me_documental do mês da formação, que vira
market_value (marketdata/services/market_signals.py, market_value); a preparação da base deriva dele ln_me, bm, ln_bm e bm_pl_total, as admissibilidades, os conjuntos
complete_mercado*, as cópias winsorizadas (limites por data, sobre a população elegível) e os cenários. Nada mais muda: painel, camadas, correções da v17, universo e
mercado são os da rodada3_base, conferidos pelo sha256 que o manifest dela registrou.

A capitalização ainda pode mudar (duas decisões pendentes do pesquisador, até 4 + 3 linhas). Por isso o sha256 dela não é fixado aqui: ele é lido do manifest.json da
curadoria no momento de rodar (capitalization), e o preflight grava o sha256 aprovado; todo passo seguinte para se a capitalização não for mais a aprovada.
"""
import json
import math
import os
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

# --- caminhos -----------------------------------------------------------------------------------------------------------------------------------
ROOT = Path.cwd()
O = Path(__file__).resolve().parent
R = ROOT / "data/research"
LIVE = ROOT / "data/live"
CATALOG = LIVE / "catalogo_live.json"
# a capitalização nova (lida, nunca escrita): o sha256 vem do manifest da curadoria no momento de rodar
CAP_DIR = R / "ff3_capitalizacao_unica_20261203"
CAPITALIZATION = CAP_DIR / "capitalizacao_documental_contemporanea.parquet"
CAP_MANIFEST = CAP_DIR / "manifest.json"
CAP_PARTS = ["A", "B", "C"]
# a capitalização que a rodada3_base leu (a da auditoria; é a origem da única)
OLD_CAPITALIZATION = R / "ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet"
OLD_CAP_SHA = "2b6d4b36bde2e7245874dba6d037b4d86efb5a97da4d8dd5e2b07eec0fa7246e"
# a cadeia da rodada3 (lida, nunca escrita)
OLD_LABEL = "rodada3_base"
OLD_FORMATION = Path("C:/motor_execucoes/rodada3_formacao")
OLD_RUN_BASE = Path("C:/motor_execucoes/rodada3_base")
OLD_LAYERS = R / "base_viva_rodada3_20261201"
OLD_BASE = LIVE / "bases/viva_20261125_rodada3"
# os sha256 de cada arquivo da viva_20261125_rodada3 depois do registro da rodada3_base (versionado na execução de 03/12/2026)
OLD_BASE_LIST = ROOT / "data/audits/receita_apresentacao_20261129/base_rodada3_execucao_20261203/viva_20261125_rodada3_depois_registro.sha256"
OLD_BASE_SHA = {"base_principal.parquet": "8bed65390628ae058aad77df6e33b387f59c3e58807bf453a14c394214785b11",
                "observacoes_auditadas.parquet": "691d3cb46a700a9cb40e3c6761463fb62a0f7a53299dfe86231e007ab27760e0",
                "config_used.json": "81be8ed3059422b2deffe62ce947d5126338b53248536ba23050469a2c892987",
                "base_rodada.json": "c20f4f0b79316e4f1e3df964bca13b35e1d0783794a33528115ac1b6d2d1ace0"}
# a cadeia nova, em C:/motor_execucoes (fora do OneDrive), e a base copiada
STAGING = Path("C:/motor_execucoes/vivo_capunica")
FORMATION = STAGING / "formacao"
RUN_BASE = STAGING / "base"
NEW_BASE = LIVE / "bases/viva_20261125_capunica"
NEW_LABEL = "capunica_base"  # o release, registrado só depois da aprovação do pesquisador (a rodada dele fica em C:/motor_execucoes/vivo_capunica_base)
# Pastas que nenhum script desta cadeia escreve. PROTECTED é a lista do pesquisador; READ_ONLY, as outras que a cadeia lê. O preflight tira um retrato (tamanho e data de
# modificação de cada arquivo, sem seguir junction) e a trava e a cópia conferem que nada mudou.
PROTECTED = (LIVE / "bloco8_3", LIVE / "bases/viva_20261125_auditoria", LIVE / "rodada3", OLD_BASE, Path("C:/motor_execucoes/vivo_rodada3"))
READ_ONLY = (OLD_FORMATION, OLD_RUN_BASE, OLD_LAYERS, LIVE / OLD_LABEL, CAP_DIR, OLD_CAPITALIZATION.parent)

KEY = ["company_id", "formation_date"]
PK = ["company_id", "reference_date"]
PANEL_TABLE = "painel_formacao.parquet"
FORMATION_FILES = {"panel": PANEL_TABLE, "returns": "retornos_formacao.parquet", "fallback_panel": "demonstracoes_anteriores.parquet"}
CAUSE_PREFIX = "capitalizacao_unica:"  # a causa de uma célula: capitalizacao_unica:<correcao_unica>
PROPAGATION = "propagacao:capitalizacao_unica"  # a causa de um efeito indireto (limite por data, cópia winsorizada de outra linha, cenário)
VALUE_TOLERANCE = 1e-12
# A regra da marca capitalizacao_viva_corrigida (LEIA_ME.md, "As marcas e uma decisão para o pesquisador"), igual para todas as companhias:
# "a": a marca cobre só as correções da auditoria (as camadas ficam as da rodada3, sem o passo marcas.py);
# "b": a marca cobre também toda linha da formação cujo mês tem correcao_unica que mudou o valor (o passo marcas.py refaz marcas.csv numa pasta nova do staging).
# A recomendada é "b"; a escolha é do pesquisador. Mudar a regra muda comum.py, e por isso a cadeia recomeça do preflight.py.
REGRA_MARCA = "b"
MARK = "capitalizacao_viva_corrigida"
MARK_CAUSE = "marca:capitalizacao_unica"  # a causa de uma célula da marca (e dos cenários que dependem dela)
MARKS = STAGING / "marcas"  # a camada nova de marcas (regra b): marcas.csv, log_marca.csv e marcas_novas.csv
MARKS_OUT = O / "marcas"  # o resumo versionável da camada (camada.json) e cópias do log e das linhas novas
AUDIT_LOG = OLD_CAPITALIZATION.parent / "correcoes_capitalizacao_auditoria.csv"  # as 22 linhas da auditoria, já marcadas na rodada3
AUDIT_LOG_SHA = "04fb36e215e882ecba217f31ecd35e6463d0464d7df17b80cdfc31ab724c76ea"  # o sha256 que data/research/base_viva_auditoria_20261128/manifest.json registrou
CHANGE = {"valor_valor": "valor -> valor", "na_valor": "ganha valor", "valor_na": "perde valor", "na_na": "continua vazio"}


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
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")


def day(frame: pl.DataFrame) -> pl.DataFrame:
    """Toda coluna de data (nome terminado em _date) como texto do dia."""
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in frame.columns if c.endswith("_date"))


def strings(value):
    """Todo texto de um JSON."""
    if isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)
    elif isinstance(value, str):
        yield value


# --- pastas que a cadeia não escreve -------------------------------------------------------------------------------------------------------------

def _inside(path, folder) -> bool:
    a, b = norm(plain(path)).rstrip("/"), norm(plain(folder)).rstrip("/")
    return a == b or a.startswith(b + "/")


def assert_writable(*paths) -> None:
    """Para antes de escrever dentro de uma pasta protegida ou só de leitura."""
    bad = [str(p) for p in paths for f in (*PROTECTED, *READ_ONLY) if _inside(p, f)]
    if bad:
        raise SystemExit(f"escrita recusada em pasta protegida ou só de leitura: {bad}")


def snapshot() -> dict:
    """{pasta: {arquivo: [tamanho, data de modificação em ns]}} das pastas protegidas e só de leitura, sem seguir junction nem link simbólico. Pasta ausente: None."""
    out = {}
    for folder in (*PROTECTED, *READ_ONLY):
        if not folder.exists():
            out[norm(folder)] = None
            continue
        if folder.is_file():
            s = folder.stat()
            out[norm(folder)] = {folder.name: [s.st_size, s.st_mtime_ns]}
            continue
        files = {}
        for top, dirs, names in os.walk(folder, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__" and not os.path.islink(os.path.join(top, d)) and not os.path.isjunction(os.path.join(top, d)))
            for n in sorted(names):
                p = os.path.join(top, n)
                if os.path.islink(p):
                    continue
                s = os.stat(p, follow_symlinks=False)
                files[Path(p).relative_to(folder).as_posix()] = [s.st_size, s.st_mtime_ns]
        out[norm(folder)] = files
    return out


SNAPSHOT = O / "preflight/protegidos.json"


def check_snapshot() -> dict:
    """O retrato de agora contra o do preflight: {pasta: arquivos novos, retirados ou alterados}. Vazio quando nada mudou."""
    before, now = read_json(SNAPSHOT), snapshot()
    out = {}
    for folder in sorted(set(before) | set(now)):
        a, b = before.get(folder), now.get(folder)
        if a == b:
            continue
        if a is None or b is None:
            out[folder] = {"antes": "ausente" if a is None else "presente", "agora": "ausente" if b is None else "presente"}
            continue
        changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        out[folder] = changed[:30]
    return out


def require_snapshot() -> None:
    changed = check_snapshot()
    if changed:
        raise SystemExit(f"uma pasta protegida ou só de leitura mudou depois do preflight: {changed}")


def guard_published() -> None:
    """Depois de copiar.py (NEW_BASE) ou do release capunica_base, nenhum script desta cadeia roda de novo: apagaria a evidência aprovada."""
    found = [rel(p) for p in (NEW_BASE, NEW_BASE.with_name(NEW_BASE.name + ".partial"), LIVE / NEW_LABEL) if p.exists()]
    if found:
        raise SystemExit(f"a base nova já foi copiada ou publicada ({found}): esta cadeia não roda de novo, para não apagar a evidência aprovada")


# --- a capitalização -----------------------------------------------------------------------------------------------------------------------------

def capitalization() -> dict:
    """O manifest da curadoria lido agora: o parquet tem de ter o sha256 de saidas_sha256, as partes têm de ser A, B e C, e a origem tem de ser a capitalização da auditoria
    que a rodada3_base leu (OLD_CAP_SHA). Devolve os sha256 de agora."""
    manifest = read_json(CAP_MANIFEST)
    recorded = (manifest.get("saidas_sha256") or {}).get(CAPITALIZATION.name)
    found = sha(CAPITALIZATION)
    problems = []
    if not recorded or found != recorded:
        problems.append(f"o parquet tem sha256 {found}, o manifest registra {recorded}")
    if manifest.get("partes") != CAP_PARTS:
        problems.append(f"partes {manifest.get('partes')} (esperado {CAP_PARTS})")
    if manifest.get("origem_sha256") != OLD_CAP_SHA or sha(OLD_CAPITALIZATION) != OLD_CAP_SHA:
        problems.append("a origem não é a capitalização da auditoria que a rodada3_base leu")
    if problems:
        raise SystemExit(f"capitalização única fora do manifest da curadoria: {problems}")
    return {"sha256": found, "manifest_sha256": sha(CAP_MANIFEST), "origem_sha256": OLD_CAP_SHA, "linhas": manifest.get("linhas"),
            "por_parte_e_mudanca": manifest.get("por_parte_e_mudanca")}


def approved_capitalization() -> dict:
    """capitalization(), só se for a mesma que o preflight aprovou: uma das decisões pendentes que mude o parquet recomeça a cadeia."""
    now = capitalization()
    approved = (approved_preflight().get("checagens", {}).get("capitalizacao") or {}).get("sha256")
    if now["sha256"] != approved:
        raise SystemExit(f"a capitalização única mudou depois do preflight ({approved} -> {now['sha256']}): recomece a cadeia pelo preflight.py")
    return now


CAP_COLUMNS = ["company_id", "ano_mes", "finalidade", "me_documental"]


def capitalization_diff() -> dict:
    """A capitalização única contra a da auditoria, todas as linhas e colunas: mesmas linhas na mesma ordem, colunas antigas iguais salvo me_documental, que só muda em linha
    mensal com correcao_unica não nula, com me_documental_antes_unica igual ao valor antigo (vazio só com vazio). As colunas novas têm de ser de registro (sufixo _unica)."""
    new, old = pl.read_parquet(CAPITALIZATION), pl.read_parquet(OLD_CAPITALIZATION)
    out = {"linhas": [old.height, new.height], "colunas_retiradas": [c for c in old.columns if c not in new.columns],
           "colunas_novas": [c for c in new.columns if c not in old.columns]}
    out["colunas_novas_fora_do_registro"] = [c for c in out["colunas_novas"] if not c.endswith("_unica")]
    if old.height != new.height or out["colunas_retiradas"]:
        out["ok"] = False
        return out
    same_keys = all(old[c].equals(new[c]) for c in ("company_id", "ano_mes", "finalidade"))
    other = {}
    for c in old.columns:
        if c in ("company_id", "ano_mes", "finalidade", "me_documental"):
            continue
        a, b = old[c], new[c]
        if not a.equals(b, check_dtypes=True, check_names=True, null_equal=True):
            other[c] = int((~a.eq_missing(b)).sum()) if a.dtype == b.dtype else -1
    a, b = old["me_documental"], new["me_documental"]
    moved = ~(a.eq_missing(b) | (a.is_nan() & b.is_nan()).fill_null(False))
    flagged = new["correcao_unica"].is_not_null()
    before_ok = new["me_documental_antes_unica"].eq_missing(a) | (~flagged)
    out |= {"chaves_iguais": same_keys, "outras_colunas_mudadas": other, "me_documental_mudadas": int(moved.sum()),
            "mudadas_sem_correcao_unica": int((moved & ~flagged).sum()), "mudadas_fora_da_linha_mensal": int((moved & (new["finalidade"] != "mensal")).sum()),
            "antes_unica_diferente_do_antigo": int((~before_ok).sum()), "correcao_unica_fora_da_linha_mensal": int((flagged & (new["finalidade"] != "mensal")).sum())}
    out["ok"] = (same_keys and not other and not out["mudadas_sem_correcao_unica"] and not out["mudadas_fora_da_linha_mensal"]
                 and not out["antes_unica_diferente_do_antigo"] and not out["correcao_unica_fora_da_linha_mensal"] and not out["colunas_novas_fora_do_registro"])
    return out


def change_kind(before: pl.Expr, after: pl.Expr) -> pl.Expr:
    na_a, na_b = before.is_null() | before.is_nan().fill_null(False), after.is_null() | after.is_nan().fill_null(False)
    return (pl.when(na_a & na_b).then(pl.lit("na_na")).when(na_a).then(pl.lit("na_valor")).when(na_b).then(pl.lit("valor_na"))
            .otherwise(pl.lit("valor_valor")))


def corrections() -> pl.DataFrame:
    """As linhas mensais com correcao_unica: company_id, ano_mes, correcao_unica, classe (capitalizacao_unica:<correcao_unica>), antes (me_documental_antes_unica), depois
    (me_documental) e mudanca (valor_valor, na_valor, valor_na, na_na). A formação casa a capitalização pelo mês da própria data de formação."""
    c = pl.read_parquet(CAPITALIZATION, columns=["company_id", "ano_mes", "finalidade", "me_documental", "me_documental_antes_unica", "correcao_unica"])
    c = c.filter((pl.col("finalidade") == "mensal") & pl.col("correcao_unica").is_not_null())
    if c.select("company_id", "ano_mes").is_duplicated().any():
        raise SystemExit("capitalização única com linha mensal repetida")
    return c.select("company_id", pl.col("ano_mes").cast(pl.String), "correcao_unica", (pl.lit(CAUSE_PREFIX) + pl.col("correcao_unica")).alias("classe"),
                    pl.col("me_documental_antes_unica").alias("antes"), pl.col("me_documental").alias("depois"),
                    change_kind(pl.col("me_documental_antes_unica"), pl.col("me_documental")).alias("mudanca")).sort("company_id", "ano_mes")


def on_formation(frame: pl.DataFrame, fixes: pl.DataFrame) -> pl.DataFrame:
    """As linhas de ``frame`` (company_id, formation_date) com a correção do mês da formação (join interno): as colunas de corrections()."""
    f = frame.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10).alias("formation_date"))
    return f.with_columns(pl.col("formation_date").str.slice(0, 7).alias("ano_mes")).join(fixes, on=["company_id", "ano_mes"], how="inner")


def close(x, y) -> bool:
    """Dois valores de mercado iguais (vazio só com vazio, NaN como vazio) a VALUE_TOLERANCE relativo."""
    nx = x is None or (isinstance(x, float) and math.isnan(x))
    ny = y is None or (isinstance(y, float) and math.isnan(y))
    if nx or ny:
        return nx and ny
    return math.isclose(float(x), float(y), rel_tol=VALUE_TOLERANCE, abs_tol=0.0)


def mark_log() -> pl.DataFrame:
    """O log da marca na regra b, no formato que marketdata/live/base.row_flags lê em live_capitalization (company_id, ano_mes, pelo mês da data do valor de mercado), com a
    origem de cada linha: as linhas mensais com correcao_unica cujo me_documental mudou (me_documental diferente de me_documental_antes_unica: ganha, perde ou troca de
    valor; um vazio que continua vazio não muda, nem um valor igual a VALUE_TOLERANCE) e as 22 linhas da auditoria (AUDIT_LOG, que já marcavam a rodada3)."""
    if sha(AUDIT_LOG) != AUDIT_LOG_SHA:
        raise SystemExit(f"o log da auditoria ({AUDIT_LOG}) difere do sha256 registrado")
    fixes = corrections()
    same = fixes.select(pl.struct("antes", "depois").map_elements(lambda r: close(r["antes"], r["depois"]), return_dtype=pl.Boolean)).to_series()
    unica = fixes.filter(~same).select("company_id", "ano_mes", (pl.lit("unica:") + pl.col("correcao_unica")).alias("origem"), "mudanca")
    audit = pl.read_csv(AUDIT_LOG, infer_schema_length=0).select("company_id", "ano_mes", pl.lit("auditoria_20261128").alias("origem"),
                                                                  pl.lit(None, pl.String).alias("mudanca"))
    return pl.concat([unica, audit]).sort("company_id", "ano_mes", "origem")


# --- aprovações dos passos -------------------------------------------------------------------------------------------------------------------------

def preflight_identity() -> dict:
    """O que um preflight aprovado tem de continuar valendo: o código desta pasta, o manifest da curadoria e o catálogo."""
    files = [O / "comum.py", O / "preflight.py", CAP_MANIFEST, CATALOG]
    return {rel(p): sha(p) if p.exists() else None for p in files}


def approved_preflight() -> dict:
    path = O / "preflight.json"
    result = read_json(path) if path.exists() else {}
    if not result.get("tudo_ok") or result.get("identidade") != preflight_identity() or not SNAPSHOT.exists() \
            or sha(SNAPSHOT) != result.get("protegidos_sha256"):
        raise SystemExit("preflight.py não aprovou este estado (código, manifest da capitalização ou catálogo mudaram): rode-o de novo")
    return result


FORMATION_OUTPUTS = ("celulas_A.csv", "celulas_B.csv")


def formation_digests() -> dict:
    out = {n: sha(O / "formacao" / n) for n in FORMATION_OUTPUTS if (O / "formacao" / n).exists()}
    for run in ("A", "B"):
        path = FORMATION / run / "resultado" / PANEL_TABLE
        if path.exists():
            out[f"painel_{run}"] = sha(path)
    return out


def approved_formation() -> dict:
    """formacao/comparacao.json de comparar_formacao.py, só se aprovou estas formações e estas tabelas, com a capitalização aprovada."""
    cap = approved_capitalization()
    path = O / "formacao/comparacao.json"
    result = read_json(path) if path.exists() else {}
    if not result.get("tudo_ok") or not result.get("sha256") or result["sha256"] != formation_digests() or result.get("capitalizacao_sha256") != cap["sha256"]:
        raise SystemExit("comparar_formacao.py não aprovou estas formações com esta capitalização: rode-o de novo")
    return result


def old_base_inputs() -> dict:
    """{caminho normalizado: sha256} dos insumos que a rodada3_base leu (manifest da viva_20261125_rodada3)."""
    return {norm(k): v for k, v in read_json(OLD_BASE / "manifest.json")["inputs"].items()}


def approved_base_config() -> dict:
    """base/configuracao.json de configurar_base.py, só se a base B leu a configuração e os insumos aprovados: base.json com o sha256 gravado e o configuration_sha256 do
    manifest de B; os três arquivos da formação B com o sha256 da formação aprovada; na regra b, row_flags com o marcas.csv aprovado por marcas.py (approved_marks); todo
    outro insumo com o sha256 do manifest da viva_20261125_rodada3."""
    from marketdata.utils.files import compute_text_sha256

    path = O / "base/configuracao.json"
    summary = read_json(path) if path.exists() else {}
    config = RUN_BASE / "base.json"
    if not summary or not config.exists() or sha(config) != summary.get("configuracao_sha256"):
        raise SystemExit("configurar_base.py não gravou esta configuração: rode a cadeia de novo a partir dele")
    manifest = read_json(RUN_BASE / "resultado/manifest.json")
    if manifest.get("configuration_sha256") != compute_text_sha256(config):
        raise SystemExit("a base B foi preparada com outra configuração (configuration_sha256 do manifest)")
    cfg = read_json(config)
    used = {norm(k): v for k, v in manifest["inputs"].items()}
    kept = old_base_inputs()
    approved = approved_formation()["sha256"]["painel_B"]
    marks = approved_marks()
    swapped = {**FORMATION_FILES, **({"row_flags": "marcas.csv"} if marks else {})}
    bad = []
    if summary.get("regra_marca") != REGRA_MARCA or sorted(summary.get("trocados") or {}) != sorted(swapped):
        bad.append(f"configuração gravada com outra regra da marca ({summary.get('regra_marca')}, agora {REGRA_MARCA}) ou outros insumos trocados")
    for name, value in cfg["inputs"].items():
        for p in (value if isinstance(value, list) else [value]):
            digest = used.get(norm(Path(p).resolve())) or used.get(norm(p))
            if digest is None or digest != sha(p):
                bad.append(f"{name}: {p} (não lido pela base B com o sha256 de agora)")
            elif name in swapped:
                expected = summary["trocados"][name]["sha256"]
                if (digest != expected or (name == "panel" and digest != approved) or norm(summary["trocados"][name]["depois"]) != norm(p)
                        or (name == "row_flags" and (digest != marks["sha256"]["marcas.csv"] or norm(p) != norm(MARKS / "marcas.csv")))):
                    bad.append(f"{name}: {p} (trocado, diferente do aprovado)")
            elif (kept.get(norm(p)) or kept.get(norm(Path(p).resolve()))) != digest:
                bad.append(f"{name}: {p} (mantido, diferente do manifest da viva_20261125_rodada3)")
    if bad:
        raise SystemExit(f"a base B não leu a configuração e os insumos aprovados: {bad}")
    return summary


MARKS_FILES = ("marcas.csv", "log_marca.csv", "marcas_novas.csv")


def approved_marks():
    """Na regra a, None. Na regra b, marcas/camada.json de marcas.py, só se aprovou esta camada (os três arquivos de MARKS com o sha256 gravado, e as cópias desta pasta
    iguais) sobre a formação e a capitalização aprovadas."""
    if REGRA_MARCA == "a":
        return None
    if REGRA_MARCA != "b":
        raise SystemExit(f"REGRA_MARCA tem de ser \"a\" ou \"b\": {REGRA_MARCA!r}")
    formation = approved_formation()
    path = MARKS_OUT / "camada.json"
    result = read_json(path) if path.exists() else {}
    recorded = result.get("sha256") or {}
    now = {n: sha(MARKS / n) if (MARKS / n).exists() else None for n in MARKS_FILES}
    copies = {n: sha(MARKS_OUT / n) if (MARKS_OUT / n).exists() else None for n in MARKS_FILES if n != "marcas.csv"}
    if (not result.get("tudo_ok") or result.get("regra") != REGRA_MARCA or recorded != now or any(copies[n] != now[n] for n in copies)
            or result.get("capitalizacao_sha256") != formation.get("capitalizacao_sha256") or result.get("painel_B") != formation["sha256"].get("painel_B")):
        raise SystemExit("marcas.py não aprovou esta camada de marcas com esta formação e esta capitalização: rode-o de novo (depois de apagar a pasta de staging das marcas, "
                         "com autorização)")
    return result
