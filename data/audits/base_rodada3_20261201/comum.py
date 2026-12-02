"""Caminhos, decisões e regras comuns da base viva refeita sobre o painel do release rodada3 (os scripts desta pasta o importam; executar sempre da raiz).

O mecanismo, em português simples. A base viva vigente (data/live/bases/viva_20261125_auditoria, release bloco8_3) foi preparada sobre o painel contábil do bloco8_1, que é
cópia byte a byte do bloco7_1 e do bloco8_3. O release rodada3 (publicado em 01/12/2026, anterior bloco8_3) traz um painel novo, e o painel novo difere do antigo só por:
- três regras do pesquisador, as mesmas para todas as companhias (data/live/regras_release): quebras_receita_20261130 (o TTM de receita que cruza uma quebra de apresentação
  passa à rota do acumulado ou fica vazio com causa, e as razões que leem essa receita seguem), ebitda_dfc_20261129 (EBITDA e D&A lidos da DFC) e caixa_aplicacoes_20261130
  (aplicações financeiras em variáveis novas; a dívida líquida antiga não muda);
- a Smart Fit (BR_CVM_024260), a única companhia com entrada nova: duas primeiras versões com erro provado saíram (data/live/versoes_fora.json, a DFP 2022 v1 124210 e o ITR 2T26
  v1 160180), e a reapresentação vale com a data em que foi entregue.
A cadeia muda na base só o que decorre disso. Cada célula que muda tem de ser cópia de uma célula do painel que mudou, e a célula do painel tem de ter causa: a regra do release
que a cobre (recalculada aqui com marketdata/live/rules.py, como release.py faz, porque o release não grava a regra por célula), a Smart Fit, o resumo que segue as regras, ou o
ruído abaixo de 1e-9 relativo que o próprio release aceitou ao travar o painel (rules.differs). Tudo o mais reprova.

Duas decisões do pesquisador (01/12/2026), com as duas alternativas implementadas (constantes abaixo):
- CORRECOES_V17: as correções de valor da v17 (inputs.value_corrections, correcoes_valor_v17.csv) põem NA ou um valor documentado numa célula (companhia, referência,
  variável) sem olhar o valor do painel (panel_inputs.apply_value_corrections). Algumas tratam o mesmo defeito que a regra das quebras agora trata no painel (TTM de receita que
  mistura bases). "so_sobre_valor_corrigido" (padrão): a correção vale só sobre o valor que ela corrigiu; onde a célula do painel da rodada3 difere da do bloco8_3 (comparação
  exata, nulo conta), a linha da correção sai, e a célula retirada tem de ter mudado por uma regra do release. "sempre": o arquivo da v17 fica como está.
- MARCAS_5C: True (padrão) liga FlagSources.documents nas marcas (marketdata/live/base.py), que cria três colunas de marca (PLAN_MARKS: ttm_perimetro_misto,
  exercicio_nao_civil e ttm_quebra_apresentacao; a chave liga as três juntas, e a terceira só acha algo numa trilha feita com a regra das quebras, como a da rodada3). Marcas só
  alimentam cenários e a exportação, nunca a amostra principal (panel_inputs.join_row_flags); as colunas novas são declaradas na trava e na comparação das camadas. False deixa as
  marcas como estão.
"""
import json
import os
from pathlib import Path

import polars as pl

from marketdata.live import rules as rule_files
from marketdata.utils.files import compute_file_sha256

# --- decisões (pesquisador, 01/12/2026) ---------------------------------------------------------------------------------------------------------
CORRECOES_V17 = "so_sobre_valor_corrigido"  # ou "sempre"
MARCAS_5C = True  # ou False
CORRECTION_MODES = ("so_sobre_valor_corrigido", "sempre")

# --- caminhos -----------------------------------------------------------------------------------------------------------------------------------
ROOT = Path.cwd()
O = Path(__file__).resolve().parent
R = ROOT / "data/research"
LIVE = ROOT / "data/live"
RELEASE = LIVE / "rodada3"
OLD_RELEASE = LIVE / "bloco8_3"
OLD_LABEL = "bloco8_3"
PANEL, OLD_PANEL = RELEASE / "painel_fundamentos.parquet", OLD_RELEASE / "painel_fundamentos.parquet"
DOCUMENTS, OLD_DOCUMENTS = RELEASE / "documentos.parquet", OLD_RELEASE / "documentos.parquet"
LINEAGE, OLD_LINEAGE = RELEASE / "linhagem_pit.parquet", OLD_RELEASE / "linhagem_pit.parquet"
CHANGES = RELEASE / f"mudancas_vs_{OLD_LABEL}.parquet"
RULES_DIR = LIVE / "regras_release"
RULE_IDS = ("caixa_aplicacoes_20261130", "ebitda_dfc_20261129", "quebras_receita_20261130")
VERSIONS = LIVE / "versoes_fora.json"
CATALOG = LIVE / "catalogo_live.json"
SMARTFIT = "BR_CVM_024260"
# A rodada da rodada3 (C:/motor_execucoes/vivo_rodada3 = update.Run("rodada3").work), só lida: a trilha completa com calculation_json, as contas e o que a publicação deixou na pasta.
RUN = Path("C:/motor_execucoes/vivo_rodada3")
TRAIL = RUN / "pit/reintegrado/analytical_long.parquet"
RUN_PIT = RUN / "configs/run_pit.json"
PUBLICATION = RUN / "publicacao"
SOURCES_CHANGED = PUBLICATION / "fontes_mudadas.parquet"
REWRITES = PUBLICATION / "reescritas_por_regra.parquet"
GATE = PUBLICATION / "gate_pit_no_rewrite.json"
STAGES = ("basic", "legacy", "current")  # as etapas de run_pit.json cujas contas candidatas a regra B3 lê (base.scope_equivalence)
# A cadeia da auditoria (lida, nunca escrita) e a nova, em C:/motor_execucoes, fora do OneDrive.
OLD_FORMATION = Path("C:/motor_execucoes/auditoria_20261128_formacao")
FORMATION = Path("C:/motor_execucoes/rodada3_formacao")
OLD_RUN = Path("C:/motor_execucoes/auditoria_20261128_base")
RUN_BASE = Path("C:/motor_execucoes/rodada3_base")
OLD_LAYERS_B8 = R / "base_viva_bloco8_20261126"
OLD_LAYERS = R / "base_viva_auditoria_20261128"
LAYERS = R / "base_viva_rodada3_20261201"
OLD_BASE = LIVE / "bases/viva_20261125_auditoria"
NEW_BASE = LIVE / "bases/viva_20261125_rodada3"
AUDIT_LOG = R / "ff3_capitalizacao_auditoria_20261128/correcoes_capitalizacao_auditoria.csv"
V17_CORRECTIONS = ROOT / "data/audits/didatico_v17_20261030/correcoes_valor_v17.csv"
CORRECTIONS_NAME = "correcoes_valor_rodada3.csv"
REMOVED_CORRECTIONS = "correcoes_valor_retiradas.csv"
NEW_RELEASE_LABEL = "rodada3_base"
# sha256 dos protegidos, conferidos pelo preflight e de novo pela trava
PROTECTED = {"data/live/bloco8_3/painel_fundamentos.parquet": "47b3e2b6a723965289bec0ec5e17ae0e04a0980c10cc93acb101bd4a7627f0a4",
             "data/live/bases/viva_20261125_auditoria/base_principal.parquet": "02b74ab382a5f82d142445291ef3e7310badd6a88a661996c95e6a92468a5743"}
OLD_PANEL_SHA = PROTECTED["data/live/bloco8_3/painel_fundamentos.parquet"]
# textos que a configuração nova não pode citar (a cadeia antiga)
STALE = ("bloco8_1", "bloco8_formacao_2", "auditoria_20261128_formacao", "base_viva_bloco8_20261126", "base_viva_auditoria_20261128")

KEY = ["company_id", "formation_date"]
PK = ["company_id", "reference_date"]
CELL = ["company_id", "reference_date", "variable"]
NOISE = 1e-9  # a trava do painel no release (panel_release.compare_previous, rules.differs)
RULE, SUMMARY, NOISE_CLASS = "regra", "resumo", "ruido_herdado_do_painel"
SF_NEW, SF_OUT = "smartfit_entrada_nova", "smartfit_versao_retirada"
NO_CAUSE = "sem_causa"
REFERENCE_CHANGE = "troca_de_referencia"  # a regra (o porquê) de uma linha da Smart Fit que escolhe outra demonstração
ACCEPTED = (RULE, SUMMARY, NOISE_CLASS, SF_NEW, SF_OUT)
# A variável da linhagem revenue_ttm_yoy (o motor) é revenue_ttm / revenue_ttm_prior_year_at_current_cutoff - 1 (basic_dictionary_v17.json), mas a regra das quebras lista como
# derivada só a coluna revenue_ttm_yoy_panel. Na linhagem ela segue a revenue_ttm da mesma data e de 12 meses antes, como as derivadas das regras (lineage_rules).
LINEAGE_DERIVED = {"revenue_ttm_yoy": {"fontes": ["revenue_ttm"], "meses": [0, 12]}}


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


def day(frame: pl.DataFrame) -> pl.DataFrame:
    """Toda coluna de data (nome terminado em _date) como texto do dia."""
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in frame.columns if c.endswith("_date"))


def read_json(path) -> dict:
    return json.loads(Path(path).read_text("utf8"))


def write_json(path, value) -> None:
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")


def strings(value):
    """Todo texto de um JSON (para recusar caminhos da cadeia antiga)."""
    if isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)
    elif isinstance(value, str):
        yield value


def stale(value) -> list:
    return sorted({s for s in strings(value) for word in STALE if word in norm(s)})


def decisions() -> dict:
    if CORRECOES_V17 not in CORRECTION_MODES or not isinstance(MARCAS_5C, bool):
        raise SystemExit(f"decisão inválida: CORRECOES_V17={CORRECOES_V17!r}, MARCAS_5C={MARCAS_5C!r}")
    return {"CORRECOES_V17": CORRECOES_V17, "MARCAS_5C": MARCAS_5C}


def receipt() -> dict:
    return read_json(RELEASE / "release.json")


def withdrawn() -> list:
    """As versões retiradas (data/live/versoes_fora.json): document_id, document_key e a substituta."""
    return read_json(VERSIONS)["versoes"]


def new_entry(release: dict = None) -> list:
    return list((release or receipt()).get("companhias_com_entrada_nova") or [])


def load_rules(release: dict = None) -> list:
    """As regras do release na ordem do recibo (a primeira que cobre uma célula vence, como em rules.attach), lidas dos arquivos de data/live/regras_release, cada uma com o
    sha256 que o recibo registrou."""
    release = release or receipt()
    recorded = release.get("regras") or []
    ids = [r["id"] for r in recorded]
    if sorted(ids) != sorted(RULE_IDS):
        raise SystemExit(f"regras do release rodada3 diferentes das esperadas: {ids}")
    loaded = rule_files.load([RULES_DIR / f"{i}.json" for i in ids], ROOT)
    bad = [r["id"] for r, x in zip(loaded, recorded) if r["sha256"] != x["sha256"]]
    if bad:
        raise SystemExit(f"arquivos de regra diferentes dos que o release rodada3 usou: {bad}")
    return loaded


def lineage_rules(rules: list) -> list:
    """As regras com LINEAGE_DERIVED acrescentado às derivadas de cada regra que nomeia uma fonte como direta: só para classificar a linhagem e as camadas, nunca o painel."""
    out = []
    for r in rules:
        extra = {n: spec for n, spec in LINEAGE_DERIVED.items() if any(rule_files.rule_of(s, [r], "variaveis") for s in spec["fontes"])}
        out.append({**r, "derivadas": {**r.get("derivadas", {}), **extra}} if extra else r)
    return out


def changed_sources() -> pl.DataFrame:
    """fontes_mudadas.parquet da publicação da rodada3 (company_id, reference_date, variable, mudou_valor), a mesma tabela que release.build passou a rules.summary_changes."""
    return pl.read_parquet(SOURCES_CHANGED).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))


def withdrawn_keys(entries: list) -> set:
    return {e["document_key"] for e in entries} | {str(e["document_id"]) for e in entries}


def withdrawn_rows(old_panel: pl.DataFrame, old_lineage: pl.DataFrame, entries: list) -> pl.DataFrame:
    """(company_id, reference_date) das demonstrações que liam uma versão retirada no release anterior: a observação do painel é a versão retirada, ou alguma célula da linhagem
    a cita (component_documents ou observation_document). É a prova, pela linhagem e pelo painel, de que a mudança da Smart Fit nessa linha vem da versão retirada."""
    gone = sorted(withdrawn_keys(entries))
    a = old_panel.filter(pl.col("observation_document").cast(pl.String).is_in(gone)).select(PK)
    cites = pl.col("component_documents").fill_null(pl.lit([], dtype=pl.List(pl.String))).list.eval(pl.element().is_in(gone)).list.any()
    b = old_lineage.filter(cites | pl.col("observation_document").cast(pl.String).is_in(gone)).select(PK)
    fix = lambda f: f.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    return pl.concat([fix(a), fix(b)]).unique().sort(PK)


def smartfit_lineage(path=OLD_LINEAGE) -> pl.DataFrame:
    """As células da linhagem publicada da Smart Fit (só as colunas que provam a leitura de um documento)."""
    return (pl.scan_parquet(path).filter(pl.col("company_id") == SMARTFIT).select("company_id", "reference_date", "variable", "observation_document", "component_documents")
            .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).collect())


# --- células do painel --------------------------------------------------------------------------------------------------------------------------

def _text(column: str, dtype) -> pl.Expr:
    if isinstance(dtype, pl.List):
        return pl.col(column).list.eval(pl.element().cast(pl.String)).list.join("|")
    return pl.col(column).cast(pl.String)


def canonical(expr: pl.Expr) -> pl.Expr:
    """Um texto de célula comparável entre o painel e a formação: uma data à meia-noite vira o dia (Date e Datetime gravam o mesmo dia de modos diferentes)."""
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


def relative(a: str, b: str, dtype_a, dtype_b) -> pl.Expr:
    if dtype_a.is_numeric() and dtype_b.is_numeric():
        u, v = pl.col(a).cast(pl.Float64), pl.col(b).cast(pl.Float64)
        return (u - v).abs() / pl.max_horizontal(u.abs(), v.abs())
    return pl.lit(None, pl.Float64)


def summary_columns(columns) -> set:
    return {c for n, extra in rule_files.SUMMARY.items() for c in (n, *extra) if c in columns}


CELL_SCHEMA = {"company_id": pl.String, "reference_date": pl.String, "coluna": pl.String, "antes": pl.String, "depois": pl.String, "rel": pl.Float64,
               "liberada": pl.Boolean, "classe": pl.String, "regra": pl.String}


def panel_cells(old: pl.DataFrame, new: pl.DataFrame, rules: list, sources: pl.DataFrame, entry: list, out_rows: pl.DataFrame) -> tuple:
    """(células, colunas novas, chaves novas): toda célula das chaves do painel anterior que difere, exatamente, no painel novo, com a classe e a regra.

    ``old`` e ``new``: os painéis com reference_date em texto do dia. ``sources``: fontes_mudadas.parquet. ``entry``: companhias com entrada nova (a Smart Fit).
    ``out_rows``: withdrawn_rows. Classes, nesta ordem:
    - smartfit_versao_retirada / smartfit_entrada_nova: célula de companhia com entrada nova, conforme a demonstração lia ou não uma versão retirada;
    - ruido_herdado_do_painel: diferença que rules.differs não conta (números a 1e-9 relativo, com piso 1): o release não a viu como mudança;
    - regra: a primeira regra que nomeia a coluna como direta, ou, para coluna derivada, a regra cuja fonte mudou na mesma companhia, na mesma data ou nos ``meses`` antes
      (rules.attach_columns, refeito linha a linha porque o release grava só a contagem por companhia; conferido com attach_columns em check_against_release);
    - resumo: coluna de resumo (rules.SUMMARY) cuja mudança na companhia rules.summary_changes cobre;
    - sem_causa: o resto.
    Uma chave só no painel novo tem de ser de companhia com entrada nova, e nenhuma chave antiga pode sumir (panel_release.compare_previous)."""
    if old.join(new, on=PK, how="anti").height:
        raise SystemExit("chave do painel anterior ausente no painel novo")
    new_keys = new.join(old.select(PK), on=PK, how="anti").select(PK)
    stray = new_keys.filter(~pl.col("company_id").is_in(entry))
    if stray.height:
        raise SystemExit(f"chave nova no painel em companhia sem entrada nova: {stray.head(5).rows()}")
    gone = [c for c in old.columns if c not in new.columns]
    if gone:
        raise SystemExit(f"colunas do painel anterior ausentes no novo: {gone}")
    added = [c for c in new.columns if c not in old.columns]
    common = [c for c in old.columns if c not in PK]
    both = old.join(new.select(PK + common), on=PK, how="inner", suffix="@novo")
    parts = []
    for c in common:
        d = both.filter(exact_differs(c, f"{c}@novo", old.schema[c], new.schema[c]))
        if d.height:
            parts.append(d.select(*PK, pl.lit(c).alias("coluna"), _text(c, old.schema[c]).alias("antes"), _text(f"{c}@novo", new.schema[c]).alias("depois"),
                                  relative(c, f"{c}@novo", old.schema[c], new.schema[c]).alias("rel"), rule_files.differs(c, old.schema).alias("liberada")))
    empty = {k: v for k, v in CELL_SCHEMA.items() if k not in ("classe", "regra")}
    cells = pl.concat(parts) if parts else pl.DataFrame(schema=empty)
    moved = {}

    def changed_rows(column):
        if column not in moved:
            moved[column] = both.filter(rule_files.differs(column, old.schema)).select(PK) if column in common else both.clear().select(PK)
        return moved[column]

    names = cells["coluna"].unique().to_list()
    direct = pl.DataFrame({"coluna": names, "@direta": [rule_files.rule_of(n, rules, "colunas") for n in names]}, schema={"coluna": pl.String, "@direta": pl.String})
    cells = cells.join(direct, on="coluna", how="left").with_columns(pl.lit(None, pl.String).alias("@derivada"))
    for name in names:
        for rule in rules:
            spec = rule_files.derived_spec(rule_files.base_name(name), rule, "colunas")
            if spec is None:
                continue
            hits = pl.concat([changed_rows(s).with_columns(rule_files._shift(-m)) for s in spec["fontes"] for m in spec.get("meses", [0])]).select(
                "company_id", "_data").unique().with_columns(pl.lit(True).alias("@hit"))
            hit = cells.select("company_id", pl.col("reference_date").alias("_data")).join(hits, on=["company_id", "_data"], how="left")["@hit"].fill_null(False)
            cells = cells.with_columns(pl.when((pl.col("coluna") == name) & pl.col("@derivada").is_null() & hit).then(pl.lit(rule["id"]))
                                       .otherwise(pl.col("@derivada")).alias("@derivada"))
    summary = (rule_files.summary_changes(old, new, rules, PK, sources).filter(pl.col("regra") == rule_files.SUMMARY_RULE).select("coluna", "company_id").unique()
               .with_columns(pl.lit(True).alias("@resumo")))
    cells = cells.join(summary, on=["coluna", "company_id"], how="left")
    cells = cells.join(out_rows.select(PK).unique().with_columns(pl.lit(True).alias("@retirada")), on=PK, how="left")
    rule = pl.coalesce("@direta", "@derivada")
    company = pl.col("company_id").is_in(entry)
    cls = (pl.when(company & pl.col("@retirada").fill_null(False)).then(pl.lit(SF_OUT)).when(company).then(pl.lit(SF_NEW))
           .when(~pl.col("liberada")).then(pl.lit(NOISE_CLASS)).when(rule.is_not_null()).then(pl.lit(RULE))
           .when(pl.col("@resumo").fill_null(False)).then(pl.lit(SUMMARY)).otherwise(pl.lit(NO_CAUSE)))
    regra = pl.when(cls == RULE).then(rule).when(cls == SUMMARY).then(pl.lit(rule_files.SUMMARY_RULE)).otherwise(pl.lit(None, pl.String))
    cells = cells.with_columns(cls.alias("classe"), regra.alias("regra")).select(list(CELL_SCHEMA)).sort(PK + ["coluna"])
    return cells, added, new_keys


def check_against_release(cells: pl.DataFrame, old: pl.DataFrame, new: pl.DataFrame, rules: list, changes: pl.DataFrame, release: dict, entry: list) -> dict:
    """As células liberadas (as que rules.differs conta) contra o que o release gravou, e recalculado como ele:
    - por (coluna, companhia), as linhas de mudancas_vs_bloco8_3.parquet (a trava do painel, panel_release.compare_previous), e a causa: documentos novos para a Smart Fit,
      rules.cause para as demais;
    - por (coluna, companhia, regra), rules.attach_columns sobre as mesmas mudanças, fora da entrada nova e das colunas de resumo;
    - por regra, linhas_de_colunas_mudadas do recibo; por coluna de resumo, colunas_de_resumo do recibo."""
    released = cells.filter(pl.col("liberada"))
    mine = released.group_by("coluna", "company_id").agg(pl.len().cast(pl.UInt32).alias("linhas"))
    theirs = changes.select("coluna", "company_id", pl.col("linhas").cast(pl.UInt32))
    diff = mine.join(theirs, on=["coluna", "company_id"], how="full", coalesce=True, suffix="@release").filter(pl.col("linhas").ne_missing(pl.col("linhas@release")))
    cause = rule_files.cause(rules)
    wrong_cause = changes.filter(pl.when(pl.col("company_id").is_in(entry)).then(~pl.col("causa").str.contains("documentos novos", literal=True))
                                 .otherwise(pl.col("causa") != cause))
    summary = sorted(summary_columns(old.columns))
    others = mine.filter(~pl.col("company_id").is_in(entry) & ~pl.col("coluna").is_in(summary))
    attached = (rule_files.attach_columns(others.select("coluna", "company_id", "linhas"), rules, old, new, PK) if others.height else
                others.with_columns(pl.lit(None, pl.String).alias("regra"))).group_by("coluna", "company_id", "regra").agg(pl.col("linhas").sum().cast(pl.UInt32))
    by_row = released.filter(~pl.col("company_id").is_in(entry) & ~pl.col("coluna").is_in(summary)).group_by("coluna", "company_id", "regra").agg(
        pl.len().cast(pl.UInt32).alias("linhas"))
    split = attached.join(by_row, on=["coluna", "company_id", "regra"], how="full", coalesce=True, nulls_equal=True, suffix="@linha").filter(
        pl.col("linhas").ne_missing(pl.col("linhas@linha")))
    per_rule = {r["id"]: int(by_row.filter(pl.col("regra") == r["id"])["linhas"].sum()) for r in rules}
    recorded = {r["id"]: r.get("linhas_de_colunas_mudadas") for r in release.get("regras") or []}
    own = released.filter(~pl.col("company_id").is_in(entry) & (pl.col("classe") == SUMMARY))
    summary_rows = {c: int(n) for c, n in own.group_by("coluna").len().sort("coluna").iter_rows()}
    out = {"mudancas_diferentes": diff.sort("coluna", "company_id").head(30).rows(), "mudancas_com_causa_inesperada": wrong_cause.head(30).rows(),
           "attach_columns_diferente": split.sort("coluna", "company_id").head(30).rows(), "linhas_por_regra": per_rule, "linhas_por_regra_no_recibo": recorded,
           "colunas_de_resumo": summary_rows, "colunas_de_resumo_no_recibo": release.get("colunas_de_resumo") or {}}
    out["ok"] = not diff.height and not wrong_cause.height and not split.height and per_rule == recorded and summary_rows == (release.get("colunas_de_resumo") or {})
    return out


def read_panels() -> tuple:
    """Os painéis do bloco8_3 e da rodada3, reference_date em texto do dia."""
    fix = lambda f: f.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    return fix(pl.read_parquet(OLD_PANEL)), fix(pl.read_parquet(PANEL))


# --- correções de valor da v17 -------------------------------------------------------------------------------------------------------------------

REMOVED_COLUMNS = ["company_id", "reference_date", "variable", "action", "reason", "valor_painel_bloco8_3", "valor_painel_rodada3", "classe", "regra"]


def split_corrections(corrections: pl.DataFrame, cells: pl.DataFrame) -> tuple:
    """(mantidas, retiradas): as correções (todas as colunas em texto, na ordem do arquivo) cuja célula (company_id, reference_date, variable) do painel não mudou, e as que
    mudou, com o valor antigo, o novo, a classe e a regra. ``cells``: as células do painel que diferem, exatamente, entre bloco8_3 e rodada3 (panel_cells, de
    formacao/celulas_painel.csv). Toda retirada tem de ser de célula mudada por uma regra do release: outra causa (Smart Fit, ruído, resumo, sem causa) para a execução,
    porque então a correção cairia sem que uma regra tivesse tratado o defeito que ela corrigia."""
    c = corrections.with_row_index("@linha").with_columns(pl.col("reference_date").str.slice(0, 10).alias("@ref"))
    panel = cells.select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("@ref"), pl.col("coluna").alias("variable"),
                         pl.col("antes").alias("valor_painel_bloco8_3"), pl.col("depois").alias("valor_painel_rodada3"), "classe", "regra")
    if panel.select("company_id", "@ref", "variable").is_duplicated().any():
        raise SystemExit("célula do painel repetida em celulas_painel.csv")
    j = c.join(panel, on=["company_id", "@ref", "variable"], how="left")
    if j.height != c.height:
        raise SystemExit("correção repetida")
    removed = j.filter(pl.col("classe").is_not_null())
    bad = removed.filter(pl.col("classe") != RULE)
    if bad.height:
        raise SystemExit(f"correção da v17 sobre célula que mudou sem regra do release: {bad.select('company_id', 'reference_date', 'variable', 'classe').rows()}")
    kept = c.join(removed.select("@linha"), on="@linha", how="anti").sort("@linha").drop("@linha", "@ref")
    return kept, removed.sort("@linha").select(REMOVED_COLUMNS)


# --- aprovações dos passos -------------------------------------------------------------------------------------------------------------------------

def preflight_identity() -> dict:
    """O que um preflight aprovado tem de continuar valendo: os textos pequenos da rodada3, as regras, as versões retiradas, o catálogo, o código e as decisões."""
    files = [RELEASE / "release.json", VERSIONS, CATALOG, O / "comum.py", O / "preflight.py", *[RULES_DIR / f"{i}.json" for i in RULE_IDS]]
    return {"arquivos": {rel(p): sha(p) for p in files}, "decisoes": decisions()}


def approved_preflight() -> dict:
    path = O / "preflight.json"
    result = read_json(path) if path.exists() else {}
    if not result.get("tudo_ok") or result.get("identidade") != preflight_identity():
        raise SystemExit("preflight.py não aprovou este estado (release, regras, catálogo, código ou decisões mudaram): rode-o de novo")
    return result


FORMATION_OUTPUTS = ("celulas_painel.csv", "celulas_A.csv", "celulas_B.csv", "linhas_A.csv", "linhas_B.csv")


def formation_digests() -> dict:
    out = {n: sha(O / "formacao" / n) for n in FORMATION_OUTPUTS if (O / "formacao" / n).exists()}
    for run in ("A", "B"):
        path = FORMATION / run / "resultado/painel_formacao.parquet"
        if path.exists():
            out[f"painel_{run}"] = sha(path)
    return out


def approved_formation() -> dict:
    """O comparacao.json de comparar_formacao.py, só se aprovou estas formações e estas tabelas: os passos seguintes não andam sobre uma formação não travada."""
    approved_preflight()
    path = O / "formacao/comparacao.json"
    result = read_json(path) if path.exists() else {}
    recorded = result.get("sha256", {})
    if not result.get("tudo_ok") or not recorded or recorded != formation_digests():
        raise SystemExit("comparar_formacao.py não aprovou estas formações: rode-o de novo")
    return result


def approved_layers() -> dict:
    """O relatório de montar.py (data/research/base_viva_rodada3_20261201), só se aprovou, com as decisões de agora, e se as saídas são as do manifest dele."""
    path = LAYERS / "relatorio.json"
    report = read_json(path) if path.exists() else {}
    manifest = read_json(LAYERS / "manifest.json") if (LAYERS / "manifest.json").exists() else {}
    outputs = manifest.get("saidas", {})
    if not report.get("tudo_ok") or not outputs or any(not (LAYERS / n).exists() or sha(LAYERS / n) != v["sha256"] for n, v in outputs.items()):
        raise SystemExit("montar.py das camadas não aprovou estas saídas: rode-o de novo")
    if report.get("decisoes") != decisions():
        raise SystemExit("as camadas foram montadas com outras decisões: rode montar.py de novo")
    return report
