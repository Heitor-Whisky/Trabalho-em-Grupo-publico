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
from marketdata.utils.files import compute_file_sha256, compute_text_sha256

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
# A célula da Smart Fit só é entrada nova com prova (smartfit_proof): a linhagem ou o painel da rodada3 cita, na mesma referência ou 12 meses antes (as derivadas de
# crescimento leem a referência de um ano antes), a substituta de uma versão retirada ou um documento ausente de bloco8_3/documentos.parquet.
SF_PROOF_MONTHS = (0, 12)
SF_OUT_PROOF = "a demonstração lia uma versão retirada no bloco8_3 (painel ou linhagem)"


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


def guard_published() -> None:
    """Depois de copiar.py (NEW_BASE) ou do release rodada3_base, nenhum script desta cadeia roda de novo: ele apagaria a evidência aprovada (preflight.json, comparacao.json,
    relatorio.json, trava.json) de uma base já publicada. Chamado no início de cada script, antes de qualquer arquivo apagado."""
    found = [rel(p) for p in (NEW_BASE, NEW_BASE.with_name(NEW_BASE.name + ".partial"), LIVE / NEW_RELEASE_LABEL) if p.exists()]
    if found:
        raise SystemExit(f"a base nova já foi copiada ou publicada ({found}): esta cadeia não roda de novo, para não apagar a evidência aprovada")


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


PROOF_SCHEMA = {"company_id": pl.String, "reference_date": pl.String, "prova": pl.String}


def proof_documents(new_documents: pl.DataFrame, old_documents: pl.DataFrame, entries: list, company: str = SMARTFIT) -> set:
    """Os documentos que provam a entrada nova da companhia, pela chave e pelo número: a substituta de cada versão retirada (versoes_fora.json) e todo documento da companhia
    na lista da rodada3 ausente da lista do bloco8_3."""
    new = new_documents.filter(pl.col("company_id") == company)
    old_keys = old_documents["document_key"].cast(pl.String).unique().to_list()
    fresh = new.filter(~pl.col("document_key").cast(pl.String).is_in(old_keys))
    out = {e["substituta"] for e in entries} | {e["substituta"].rsplit("|", 1)[-1] for e in entries}
    out |= set(fresh["document_key"].cast(pl.String).to_list())
    if "document_id" in fresh.columns:
        out |= set(fresh["document_id"].cast(pl.String).to_list())
    return {d for d in out if d}


def proven_references(panel: pl.DataFrame, lineage: pl.DataFrame, documents: set) -> pl.DataFrame:
    """(company_id, reference_date, prova): as demonstrações cuja observação no painel da rodada3, ou alguma célula da linhagem da rodada3 (component_documents ou
    observation_document), cita um dos ``documents`` (proof_documents). A prova nomeia o documento e onde ele é citado."""
    docs = sorted(documents)
    if not docs:
        return pl.DataFrame(schema=PROOF_SCHEMA)
    ref = pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("reference_date")
    a = panel.filter(pl.col("observation_document").cast(pl.String).is_in(docs)).select(
        "company_id", ref, pl.concat_str(pl.lit("painel da rodada3 observa "), pl.col("observation_document").cast(pl.String)).alias("prova"))
    cited = (pl.col("component_documents").fill_null(pl.lit([], dtype=pl.List(pl.String))).list.eval(pl.element().cast(pl.String))
             .list.eval(pl.element().filter(pl.element().is_in(docs))).list.first())
    observed = pl.when(pl.col("observation_document").cast(pl.String).is_in(docs)).then(pl.col("observation_document").cast(pl.String))
    b = lineage.with_columns(pl.coalesce(cited, observed).alias("@doc")).filter(pl.col("@doc").is_not_null()).select(
        "company_id", ref, pl.concat_str(pl.lit("linhagem da rodada3 ("), pl.col("variable"), pl.lit(") cita "), pl.col("@doc")).alias("prova"))
    return pl.concat([a.cast(PROOF_SCHEMA), b.cast(PROOF_SCHEMA)]).sort("company_id", "reference_date", "prova").unique(PK, keep="first", maintain_order=True)


def attach_proof(frame: pl.DataFrame, proven: pl.DataFrame, column: str = "@prova_sf", months=SF_PROOF_MONTHS) -> pl.DataFrame:
    """``frame`` (company_id, reference_date em texto do dia) com ``column``: a prova (proven_references) da mesma companhia na mesma referência ou ``months`` antes, ou
    nulo. A junção é feita no próprio quadro, sem série solta (a ordem de uma junção não é garantida)."""
    keys = frame.select(PK).unique().drop_nulls()
    right = proven.select("company_id", pl.col("reference_date").alias("_data"), pl.col("prova").alias(column))
    parts = [keys.with_columns(rule_files._shift(m)).join(right, on=["company_id", "_data"], how="inner").select(*PK, column) for m in months] if keys.height else []
    found = pl.concat(parts).sort(*PK, column).unique(PK, keep="first") if parts else pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, column: pl.String})
    return frame.join(found, on=PK, how="left", maintain_order="left")


def smartfit_proof() -> tuple:
    """(provas, documentos): proven_references da Smart Fit sobre o painel e a linhagem da rodada3, com os documentos de proof_documents."""
    documents = proof_documents(pl.read_parquet(DOCUMENTS, columns=["company_id", "document_key", "document_id"]),
                                pl.read_parquet(OLD_DOCUMENTS, columns=["document_key"]), withdrawn())
    panel = pl.scan_parquet(PANEL).filter(pl.col("company_id") == SMARTFIT).select("company_id", "reference_date", "observation_document").collect()
    return proven_references(panel, smartfit_lineage(LINEAGE), documents), documents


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
               "liberada": pl.Boolean, "classe": pl.String, "regra": pl.String, "prova": pl.String}


def panel_cells(old: pl.DataFrame, new: pl.DataFrame, rules: list, sources: pl.DataFrame, entry: list, out_rows: pl.DataFrame, proven: pl.DataFrame) -> tuple:
    """(células, colunas novas, chaves novas): toda célula das chaves do painel anterior que difere, exatamente, no painel novo, com a classe, a regra e a prova.

    ``old`` e ``new``: os painéis com reference_date em texto do dia. ``sources``: fontes_mudadas.parquet. ``entry``: companhias com entrada nova (a Smart Fit).
    ``out_rows``: withdrawn_rows. ``proven``: proven_references (as referências que citam a substituta ou um documento novo). Classes, nesta ordem:
    - smartfit_versao_retirada: célula de companhia com entrada nova cuja demonstração lia uma versão retirada (``out_rows``);
    - smartfit_entrada_nova: célula de companhia com entrada nova com prova documental na referência ou 12 meses antes (attach_proof); sem essa prova, a célula segue as
      classes abaixo como a de qualquer companhia (uma regra do release vale também para a Smart Fit) e, sem nenhuma, fica sem_causa;
    - ruido_herdado_do_painel: diferença que rules.differs não conta (números a 1e-9 relativo, com piso 1): o release não a viu como mudança;
    - regra: a primeira regra que nomeia a coluna como direta, ou, para coluna derivada, a regra cuja fonte mudou na mesma companhia, na mesma data ou nos ``meses`` antes
      (rules.attach_columns, refeito linha a linha porque o release grava só a contagem por companhia; conferido com attach_columns em check_against_release);
    - resumo: célula de coluna de resumo (rules.SUMMARY) que summary_rows_covered cobre na própria linha (a regra de rules.summary_changes, aplicada linha a linha);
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
    empty = {k: v for k, v in CELL_SCHEMA.items() if k not in ("classe", "regra", "prova")}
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
                "company_id", pl.col("_data").alias("reference_date")).unique().with_columns(pl.lit(True).alias("@hit"))
            cells = cells.join(hits, on=PK, how="left", maintain_order="left")  # no próprio quadro: uma série solta dependeria da ordem da junção
            hit = pl.col("@hit").fill_null(False)
            cells = cells.with_columns(pl.when((pl.col("coluna") == name) & pl.col("@derivada").is_null() & hit).then(pl.lit(rule["id"]))
                                       .otherwise(pl.col("@derivada")).alias("@derivada")).drop("@hit")
    summary = summary_rows_covered(old, new, rules, PK, sources).with_columns(pl.lit(True).alias("@resumo"))
    cells = cells.join(summary, on=["coluna", *PK], how="left", maintain_order="left")
    cells = cells.join(out_rows.select(PK).unique().with_columns(pl.lit(True).alias("@retirada")), on=PK, how="left")
    cells = attach_proof(cells, proven.filter(pl.col("company_id").is_in(entry)))
    rule = pl.coalesce("@direta", "@derivada")
    company = pl.col("company_id").is_in(entry)
    cls = (pl.when(company & pl.col("@retirada").fill_null(False)).then(pl.lit(SF_OUT)).when(company & pl.col("@prova_sf").is_not_null()).then(pl.lit(SF_NEW))
           .when(~pl.col("liberada")).then(pl.lit(NOISE_CLASS)).when(rule.is_not_null()).then(pl.lit(RULE))
           .when(pl.col("@resumo").fill_null(False)).then(pl.lit(SUMMARY)).otherwise(pl.lit(NO_CAUSE)))
    regra = pl.when(cls == RULE).then(rule).when(cls == SUMMARY).then(pl.lit(rule_files.SUMMARY_RULE)).otherwise(pl.lit(None, pl.String))
    prova = pl.when(cls == SF_OUT).then(pl.lit(SF_OUT_PROOF)).when(cls == SF_NEW).then(pl.col("@prova_sf")).otherwise(pl.lit(None, pl.String))
    cells = cells.with_columns(cls.alias("classe"), regra.alias("regra"), prova.alias("prova")).select(list(CELL_SCHEMA)).sort(PK + ["coluna"])
    return cells, added, new_keys



def summary_rows_covered(old: pl.DataFrame, new: pl.DataFrame, rules: list, key: list, cells: pl.DataFrame) -> pl.DataFrame:
    """(coluna, company_id, reference_date) das linhas de colunas de resumo cobertas, com o mesmo critério de rules.summary_changes, mas linha a linha.

    rules.summary_changes decide por (coluna, companhia): a companhia inteira passa só se toda linha mudada for coberta. O release excluiu dela a Smart Fit (entrada nova),
    cujas outras linhas mudam por versão retirada ou documento novo; aqui a Smart Fit entra, e uma linha de 2017 que mudou só porque uma regra do release (o EBITDA) deu valor
    a uma variável conhecida depois ficaria sem causa por causa das linhas de 2022. Linha a linha: a coluna-lista é coberta quando toda variável que entrou ou saiu dela é
    coberta (célula da linhagem mudada e nomeada por uma regra, ou derivada cuja fonte mudou); uma coluna calculada da lista, quando a lista mudou e foi coberta, ou, se a
    lista não mudou, quando alguma variável da lista é coberta. Nas companhias em que rules.summary_changes cobre tudo, o resultado é o mesmo."""
    names = [c for c in rule_files.SUMMARY if c in old.columns]
    schema = {"coluna": pl.String, **{k: pl.String for k in key}}
    if not names:
        return pl.DataFrame(schema=schema)
    wanted = [c for n in names for c in (n, *rule_files.SUMMARY[n])]
    both = old.select(*key, *[c for c in wanted if c in old.columns]).join(new.select(*key, *[c for c in wanted if c in new.columns]), on=key, suffix="@novo")
    cells = cells.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    empty = pl.lit([], dtype=pl.List(pl.String))

    def covered(frame, column):
        exploded = frame.select(*key, pl.col(column).alias("variable")).explode("variable").drop_nulls("variable").unique()
        if not exploded.height:
            return frame.select(*key).with_columns(pl.lit(False).alias("_ok"))
        found = cells.join(exploded, on=["company_id", "reference_date", "variable"], how="semi").select("company_id", "reference_date", "variable").with_columns(
            pl.lit(True).alias("_mudou"))
        marked = rule_files.attach_cells(exploded.join(found, on=["company_id", "reference_date", "variable"], how="left").with_columns(pl.col("_mudou").fill_null(False)),
                                         rules, cells.filter("mudou_valor"))
        derived = [n for n in marked["variable"].unique().to_list() if any(rule_files.derived_spec(n, r, "variaveis") for r in rules)]
        marked = marked.with_columns((pl.col("regra").is_not_null() & (pl.col("_mudou") | pl.col("variable").is_in(derived))).alias("_ok"))
        return frame.select(*key).join(marked.group_by(key).agg(pl.col("_ok").all()), on=key, how="left").with_columns(pl.col("_ok").fill_null(False))

    rows = []
    for name in names:
        a, b = pl.col(name).cast(pl.List(pl.String)).fill_null(empty), pl.col(f"{name}@novo").cast(pl.List(pl.String)).fill_null(empty)
        moved = both.with_columns(pl.concat_list(a.list.set_difference(b), b.list.set_difference(a)).alias("_saiu_entrou")).filter(pl.col("_saiu_entrou").list.len() > 0)
        ok = covered(moved, "_saiu_entrou")
        still = both.join(moved.select(key), on=key, how="anti").with_columns(b.alias("_lista"))
        kept = covered(still.filter(pl.col("_lista").list.len() > 0), "_lista").rename({"_ok": "_ok_lista"})
        for column in (name, *[c for c in rule_files.SUMMARY[name] if c in old.columns and f"{c}@novo" in both.columns]):
            if column == name:
                diff = ok.select(*key, "_ok")
            else:
                x, y = pl.col(column), pl.col(f"{column}@novo")
                diff = (both.filter(x.cast(pl.String).ne_missing(y.cast(pl.String))).select(key).join(ok.select(*key, "_ok"), on=key, how="left")
                        .join(kept, on=key, how="left").with_columns(pl.coalesce("_ok", "_ok_lista", pl.lit(False)).alias("_ok")))
            rows.append(diff.filter(pl.col("_ok")).select(pl.lit(column).alias("coluna"), *[pl.col(k).cast(pl.String) for k in key]))
    return pl.concat(rows).unique() if rows else pl.DataFrame(schema=schema)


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


LAYER_FORMATION_KEYS = ("painel_A", "painel_B", "celulas_B.csv", "linhas_B.csv")


def source_path(recorded: str) -> Path:
    """O caminho de uma fonte como manifest.json de montar.py o grava (comum.rel: relativo à raiz quando dentro dela)."""
    p = Path(recorded)
    return p if p.is_absolute() else ROOT / p


def approved_layers() -> dict:
    """O relatório de montar.py (data/research/base_viva_rodada3_20261201), só se aprovou, com as decisões de agora, sobre a formação aprovada agora (chave a chave), com
    cada fonte do manifest com o sha256 gravado e as saídas as do manifest."""
    path = LAYERS / "relatorio.json"
    report = read_json(path) if path.exists() else {}
    manifest = read_json(LAYERS / "manifest.json") if (LAYERS / "manifest.json").exists() else {}
    outputs = manifest.get("saidas", {})
    if not report.get("tudo_ok") or not outputs or any(not (LAYERS / n).exists() or sha(LAYERS / n) != v["sha256"] for n, v in outputs.items()):
        raise SystemExit("montar.py das camadas não aprovou estas saídas: rode-o de novo")
    if report.get("decisoes") != decisions():
        raise SystemExit("as camadas foram montadas com outras decisões: rode montar.py de novo")
    formation = approved_formation()["sha256"]
    if report.get("formacao_aprovada") != {k: formation.get(k) for k in LAYER_FORMATION_KEYS}:
        raise SystemExit("as camadas foram montadas sobre outra formação aprovada: rode montar.py de novo")
    sources = manifest.get("fontes") or {}
    bad = [k for k, v in sources.items() if not source_path(v["caminho"]).exists() or sha(source_path(v["caminho"])) != v["sha256"]]
    if not sources or bad:
        raise SystemExit(f"fontes das camadas diferentes do manifest de montar.py: {bad}: rode montar.py de novo")
    return report


def approved_base_config() -> dict:
    """base/configuracao.json de configurar_base.py, só se a configuração e os insumos que a base B leu são os aprovados:
    - RUN_BASE/base.json tem o sha256 gravado (arquivo) e o manifest da base B o configuration_sha256 dele (texto com fim de linha LF, como a preparação calcula);
    - cada insumo do manifest da base B, pelo caminho que a preparação resolve: os trocados com o sha256 de ``trocados`` (e as camadas com o do manifest de montar.py, a
      formação com o da formação aprovada); os mantidos com o do manifest da viva_20261125_auditoria;
    - as correções (as duas cópias do CSV filtrado e o das retiradas) com o sha256 gravado em configuracao.json."""
    path = O / "base/configuracao.json"
    summary = read_json(path) if path.exists() else {}
    config = RUN_BASE / "base.json"
    if not summary or not config.exists() or sha(config) != summary.get("configuracao_sha256") or summary.get("decisoes") != decisions():
        raise SystemExit("configurar_base.py não gravou esta configuração (ou as decisões mudaram): rode a cadeia de novo a partir dele")
    manifest = read_json(RUN_BASE / "resultado/manifest.json")
    if manifest.get("configuration_sha256") != compute_text_sha256(config):
        raise SystemExit("a base B foi preparada com outra configuração (configuration_sha256 do manifest)")
    cfg = read_json(config)
    used = {norm(k): v for k, v in manifest["inputs"].items()}
    kept = {norm(k): v for k, v in read_json(OLD_BASE / "manifest.json")["inputs"].items()}
    layers = read_json(LAYERS / "manifest.json")["saidas"]
    formation = approved_formation()["sha256"]
    layer_names = {"lineage": "metadados.parquet", "scope_equivalence": "equivalencia_escopo_b3.csv", "row_flags": "marcas.csv"}
    trocados = summary.get("trocados") or {}
    bad = []
    for name, value in cfg["inputs"].items():
        for p in (value if isinstance(value, list) else [value]):
            digest = used.get(norm(Path(p).resolve())) or used.get(norm(p))
            if digest is None or digest != sha(p):
                bad.append(f"{name}: {p} (não lido pela base B com o sha256 de agora)")
            elif name in trocados:
                expected = [trocados[name]["sha256"]]
                if name in layer_names:
                    expected.append(layers[layer_names[name]]["sha256"])
                if name == "panel":
                    expected.append(formation["painel_B"])
                if any(e != digest for e in expected) or norm(trocados[name]["depois"]) != norm(p):
                    bad.append(f"{name}: {p} (trocado, diferente do aprovado)")
            elif (kept.get(norm(p)) or kept.get(norm(Path(p).resolve()))) != digest:
                bad.append(f"{name}: {p} (mantido, diferente do manifest da viva_20261125_auditoria)")
    missing = sorted(set(trocados) - set(cfg["inputs"]))
    corrections = summary.get("correcoes_v17") or {}
    if corrections.get("modo") != CORRECOES_V17:
        bad.append("correcoes_v17: modo diferente da decisão")
    if CORRECOES_V17 == "so_sobre_valor_corrigido":
        files = {RUN_BASE / CORRECTIONS_NAME: corrections.get("sha256"), O / "base" / CORRECTIONS_NAME: corrections.get("sha256"),
                 O / "base" / REMOVED_CORRECTIONS: corrections.get("retiradas_sha256")}
        bad += [f"{rel(p)} (sha256 diferente de configuracao.json)" for p, digest in files.items() if not digest or not p.exists() or sha(p) != digest]
    if bad or missing:
        raise SystemExit(f"a base B não leu a configuração e os insumos aprovados: {bad + missing}")
    return summary
