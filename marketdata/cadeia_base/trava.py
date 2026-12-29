"""Etapa da trava: a base nova contra a anterior, pela trava-mestra (marketdata/validation/delivery_lock.py). Cópia fiel da trava que registrou a rodada5_base
(data/audits/rodada5_base_20261212/trava.py da 3ª revisão independente, cópia em data/audits/conferencia_20261209/pc/parte_r5f/trava.py.txt no repositório
privado, commit bed99965), com o que ela lia de comum.py e do Bloco 8 vindo da configuração da cadeia (``_bind``) e as três chaves decididas por Heitor em
``trava`` na configuração (so_elegibilidade, motivos_proprios, nome_pela_trilha; sufixo_da_pasta = _r3 na rodada5).

Executar depois de prepare-estimation, recontar-cenarios a e b e recalcular-marcas: python -m marketdata cadeia-base <config> trava
A = <base_anterior>, B = <staging>/base/resultado. Antes de tudo, B tem de ter lido a configuração e os insumos aprovados
(configurar_base.approved_base_config).

Colunas: nenhuma sai. Entra só a coluna nova do painel que celulas_painel.py aceitou (coberta por regra do recibo), declarada como nova; qualquer outra coluna nova ou
retirada reprova.

Causas, na ordem em que a trava-mestra as tenta (a primeira que admite a célula dentro do limite fica com ela). Toda causa chega à coluna da base pelo column_map da v17
(o do Bloco 8, mais EXTRA_SOURCES):
- correcoes_novas: as correções documentadas que esta base acrescenta (chave correcoes_novas da configuração); vem antes das outras (with_added_corrections);
- painel_regra e painel_documento_novo: as células da formação B que diferem da da rodada4_base, cópias fiéis de células do painel com causa no release
  (formacao/celulas_B.csv). Limite 2,0 relativo (não limita: são cópias provadas);
- camadas_linhagem, camadas_escopo (classe regra ou documento_novo) e camadas_marcas (classe herdada ou documento_novo), de camadas/diferencas_camadas.csv;
- correcoes_retiradas: as correções da v17 cuja célula do painel mudou (configurar_base.py);
- camadas_linhagem_metadado, camadas_escopo_metadado (metadado_da_regra e so_ordem): um metadado não muda valor; depois da trava-mestra, uma célula numérica valor -> valor
  com estas causas reprova, salvo se a linha tem célula forte;
- ruido (por último): limite 1e-8 relativo ou 1e-7 absoluto, só valor -> valor numérico.
Linhas que mudam (decisão do pesquisador de 12/12/2026, "Aceitar com prova por linha"; ver prove): uma linha entra ou sai da main, ou muda de elegibilidade da formação
ou de motivos, só com prova por linha: motivo de elegibilidade da própria base e, para cada regressora cujo teste mudou, célula do painel com causa forte entre as origens
dela, na mesma companhia e data, com nome de regra (a causa do release sozinha não prova: 2ª e 3ª revisões independentes) ou, quando a causa é documento novo, com o
nome do documento ou da regra de conta que alcança a célula exata (provas_documento.py). A linha que só existe num lado, ou que trocou de demonstração, prova-se pela
demonstração em vigor, se ela mesma é um documento novo. Controles negativos (coluna alheia, motivo fora da lista, sem as células) sobre todas as provadas.
Efeitos indiretos, cada um com prova (<pasta da variante>/causas): limite de winsorização que muda (quantis recalculados iguais aos gravados, na população do limite:
formation_eligible ou, para os retornos, a amostra principal; população diferente só em linhas com causa forte ou provadas); main e Gretl = A − retiradas provadas +
novas provadas; cada cenário de sensibilidade recontado pelo motor (recontar_cenarios.py) com o mesmo conjunto exato; prior_eligible_formations recontada pela função do
motor. A amostra de A tem de ser a que a trava da rodada4_base aprovou (11.771 linhas, 353 companhias).
Variante (argumento): aceitar (padrão) ou recusar a linha que muda só de elegibilidade da formação.
Depois da trava-mestra: as marcas de base_principal e observacoes_auditadas iguais às da camada; observacoes_auditadas célula a célula com causa; a exportação do Gretl
com as mesmas colunas (mais a nova declarada, se exportada) e linhas com causa; os manifests citam a formação, o painel e os documentos aprovados.
Saídas: trava_<variante>_r3/ (configuração, mestra, causas) e trava_<variante>.json. copiar_base.py aceita só trava_aceitar_com_motivos_proprios.json (as chaves
decididas por Heitor), com a identidade de trava.py e comum.py e o sha256 das evidências iguais aos atuais; o trava.json de 12/12 e as pastas sem _r3 são histórico.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import polars as pl

from marketdata.cadeia_base import base as _base, comum, formacao as _formacao, mapa_colunas, provas_documento
from marketdata.cadeia_base.celulas_painel import IDENTITY as CELLS_IDENTITY
from marketdata.cadeia_base.comum import (KEY, LAYER_INHERITED, LAYER_META, LAYER_NEW_DOCS, LAYER_ORDER, LAYER_RULE, NEW_DOCS, NOISE, PANEL_TABLE, PK,
                                          ADDED_CORRECTIONS, REMOVED_CORRECTIONS, RULE, module, modules, read_json, sha, strings, write_json)
from marketdata.live.base import LIVE_MARKS, PLAN_MARKS
from marketdata.services.preparation.common import return_steps
from marketdata.services.preparation.winsor import admissible
from marketdata.validation.delivery_lock import _differs, _text, run

IDENTITY = ("comum", "config", "mapa_colunas", "provas_documento", "trava")
VARIANTS = {"aceitar": True, "recusar": False}
BASE_FILES = ("manifest.json", "config_used.json", "base_principal.parquet", "observacoes_auditadas.parquet")
SUFFIXES = {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}
NOISE_LIMIT = {"relative": 1e-8, "absolute": 1e-7}
STRONG = [RULE, NEW_DOCS]
LAYER_NAMES = {"metadados": "camadas_linhagem", "equivalencia_escopo_b3": "camadas_escopo", "marcas": "camadas_marcas"}
TRUE = {"true", "1"}


def cause(name: str, source: dict, limit: float = 1.0, absolute=None) -> dict:
    """Uma causa da trava-mestra (Bloco 8, ``cause``)."""
    out = {"name": name, "source": source, "max_relative_change": limit, "exceptions": []}
    if absolute is not None:
        out["max_absolute_change"] = absolute
    return out


def day(frame: pl.DataFrame) -> pl.DataFrame:
    """As colunas de data (``*_date``) como o dia em texto (Bloco 8, ``day``)."""
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in frame.columns if c.endswith("_date"))


# o que a trava lia do Bloco 8 (versionado/audits/bloco8_20261126/base/trava.py) pelo objeto ``m``
BLOCO8 = SimpleNamespace(cause=cause, day=day, TOLERANCE={"relative": 1e-12, "absolute": 1e-14}, SCENARIO_TOLERANCE={"observations": 15, "companies": 2})

# o que a trava lia de comum.py e definia a partir da pasta dos recibos: preenchido por _bind com a configuração da cadeia
_C = None
O = B_O = OUT = CAUSES = B = CELLS = LAYER_DIFF = REMOVED = ADDED = SCEN = RECALC = None
OLD_BASE = RUN_BASE = LAYERS = PANEL = DOCUMENTS = CHANGES = PUBLICATION = None
BASE_LABEL = LABEL = RULE_ID = None
FORMATION_DROPPED, STALE, EXPECTED_SAMPLE, LOCK_LABELS = [], (), {}, {}
TRAIL_NAMES = True  # chave do nome pela marca na trilha (main)


def _bind(c) -> None:
    global _C, O, B_O, OUT, CAUSES, B, CELLS, LAYER_DIFF, REMOVED, ADDED, SCEN, RECALC, OLD_BASE, RUN_BASE, LAYERS, PANEL, DOCUMENTS, CHANGES, PUBLICATION
    global BASE_LABEL, LABEL, RULE_ID, FORMATION_DROPPED, STALE, EXPECTED_SAMPLE, LOCK_LABELS
    _C = c
    O = B_O = c.O
    OUT = B_O / "trava_aceitar"  # main() escolhe a pasta pela variante
    CAUSES = OUT / "causas"
    OLD_BASE, RUN_BASE, LAYERS, PANEL, DOCUMENTS, CHANGES, PUBLICATION = c.OLD_BASE, c.RUN_BASE, c.LAYERS, c.PANEL, c.DOCUMENTS, c.CHANGES, c.PUBLICATION
    B = RUN_BASE / "resultado"
    CELLS = B_O / "formacao/celulas_B.csv"
    LAYER_DIFF = B_O / "camadas/diferencas_camadas.csv"
    REMOVED = B_O / "base" / REMOVED_CORRECTIONS
    ADDED = B_O / "base" / ADDED_CORRECTIONS
    SCEN, RECALC = B_O / "cenarios", B_O / "recalculo_marcas"
    BASE_LABEL, LABEL, RULE_ID = c.BASE_LABEL, c.LABEL, c.RULE_ID
    FORMATION_DROPPED, STALE, EXPECTED_SAMPLE, LOCK_LABELS = list(c.FORMATION_DROPPED), tuple(c.STALE), dict(c.EXPECTED_SAMPLE), dict(c.LOCK_LABELS)


# as funções de comum.py como a trava as chamava (sem a configuração, que _bind guardou)
def approved(name: str, identity_files=()) -> dict:
    return comum.approved(_C, name, identity_files)


def assert_writable(*paths) -> None:
    comum.assert_writable(_C, *paths)


def guard_published() -> None:
    comum.guard_published(_C)


def identity(*paths) -> dict:
    return comum.identity(_C, *paths)


def key(path) -> str:
    return comum.key(_C, path)


def lookup(table: dict, path):
    return comum.lookup(_C, table, path)


def approved_formation() -> dict:
    return _formacao.approved_formation(_C)


def approved_base_config() -> dict:
    return _base.approved_base_config(_C)


def close(x, y, tol: float = 1e-9) -> bool:
    import math
    nx = x is None or (isinstance(x, float) and math.isnan(x))
    ny = y is None or (isinstance(y, float) and math.isnan(y))
    if nx or ny:
        return nx and ny
    return math.isclose(float(x), float(y), rel_tol=tol, abs_tol=0.0)


def cell_kind(cls: str) -> str:
    """forte (admite mudança de valor), metadado (não admite mudança numérica sem célula forte na linha) ou ruido."""
    if cls == NOISE:
        return "ruido"
    if cls in (LAYER_META, LAYER_ORDER):
        return "metadado"
    return "forte"


def gretl_changed(old_columns: list, new_columns: list, removed: list, added: list) -> dict:
    gone = sorted(c for c in old_columns if c not in new_columns)
    new = sorted(c for c in new_columns if c not in old_columns)
    return {"retiradas": gone, "novas": new, "esperadas_retiradas": sorted(removed), "novas_admitidas": sorted(added),
            "ok": gone == sorted(c for c in removed if c in old_columns) and set(new) <= set(added)}

def column_map(m, cfg: dict, columns: list) -> dict:
    """O mapa de colunas da trava (mapa_colunas.column_map: o da v17 pelo Bloco 8, mais as fontes extras da rodada). A coluna value_corrections, que cita a
    variável corrigida, vem também das variáveis das correções que esta base retira e acrescenta (a v17 só corrigia três)."""
    origin = mapa_colunas.column_map(cfg, columns)
    if "value_corrections" in origin:
        own = [v for f in (REMOVED, ADDED) if f is not None and f.exists() for v in pl.read_csv(f, infer_schema_length=0)["variable"].to_list()]
        origin["value_corrections"] = list(dict.fromkeys([*origin["value_corrections"], *own]))
    return origin


def write(frame: pl.DataFrame, name: str) -> Path:
    path = CAUSES / name
    frame.unique().sort(frame.columns).write_csv(path)
    return path


def long(path: Path, key: list, where, field: str = "coluna") -> dict:
    out = {"kind": "long", "path": str(path), "key": key, "column_field": field}
    if where:
        out["where"] = where
    return out


def winsor_variable(column: str) -> str:
    for suffix in sorted(SUFFIXES, key=len, reverse=True):
        if column.endswith(suffix):
            return column[: -len(suffix)]
    return column


def causes(m) -> tuple:
    """(causas, extras): as causas da docstring, com os arquivos em trava/causas, e os quadros por linha (KEY) e por demonstração (PK) com a origem e o tipo (forte,
    metadado, ruido) de cada célula com causa."""
    cells = pl.read_csv(CELLS, infer_schema_length=0)
    if cells.filter(~pl.col("classe").is_in([*STRONG, NOISE])).height:
        raise SystemExit("formacao/celulas_B.csv tem célula sem causa: rode comparar_formacao.py")
    out = [m.cause(f"painel_{c}", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": c}), limit=2.0) for c in STRONG]
    layers = pl.read_csv(LAYER_DIFF, infer_schema_length=0)
    meta = []
    for layer, name in LAYER_NAMES.items():
        part = layers.filter(pl.col("camada") == layer)
        if layer == "marcas":
            value = write(part.filter(pl.col("classe").is_in([LAYER_INHERITED, LAYER_NEW_DOCS])).select(*KEY, pl.col("campo").alias("coluna")), f"{name}.csv")
            out.append(m.cause(name, long(value, KEY, None), limit=2.0))
            continue
        value = write(part.filter(((pl.col("classe") == LAYER_RULE) & (pl.col("campo") == "value")) | (pl.col("classe") == LAYER_NEW_DOCS)).select(*PK, "variable"),
                      f"{name}.csv")
        only_meta = write(part.filter(pl.col("classe").is_in([LAYER_META, LAYER_ORDER])).select(*PK, "variable"), f"{name}_metadado.csv")
        out.append(m.cause(name, long(value, PK, None, "variable"), limit=2.0))
        meta.append(m.cause(f"{name}_metadado", long(only_meta, PK, None, "variable"), limit=2.0))
    removed = pl.read_csv(REMOVED, infer_schema_length=0) if REMOVED.exists() else pl.DataFrame(schema={c: pl.String for c in [*PK, "variable"]})
    corrections = None
    if removed.height:
        r = removed.select(*PK, "variable")
        corrections = write(pl.concat([r, r.select(PK).join(pl.DataFrame({"variable": ["value_corrections"]}), how="cross")]), "correcoes_retiradas.csv")
        out.append(m.cause("correcoes_retiradas", long(corrections, PK, None, "variable"), limit=2.0))
    out += meta
    out.append(m.cause(NOISE, long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": NOISE}), limit=NOISE_LIMIT["relative"], absolute=NOISE_LIMIT["absolute"]))
    formation = cells.filter(pl.col("tabela") == PANEL_TABLE)
    by_row = pl.concat([formation.select(*KEY, pl.col("coluna").alias("@origem"), pl.col("classe").map_elements(cell_kind, return_dtype=pl.String).alias("tipo")),
                        layers.filter((pl.col("camada") == "marcas") & pl.col("classe").is_in([LAYER_INHERITED, LAYER_NEW_DOCS])).select(*KEY, pl.col("campo").alias("@origem"),
                                                                                                                         pl.lit("forte").alias("tipo"))])
    statement = layers.filter(pl.col("camada").is_in(["metadados", "equivalencia_escopo_b3"]) & pl.col("classe").is_in([LAYER_RULE, LAYER_META, LAYER_ORDER, LAYER_NEW_DOCS]))
    by_statement = statement.select(*PK, pl.col("variable").alias("@origem"),
                                    pl.when(((pl.col("classe") == LAYER_RULE) & (pl.col("campo") == "value")) | (pl.col("classe") == LAYER_NEW_DOCS)).then(pl.lit("forte"))
                                    .otherwise(pl.lit("metadado")).alias("tipo"))
    if corrections is not None:
        by_statement = pl.concat([by_statement, pl.read_csv(corrections, infer_schema_length=0).select(*PK, pl.col("variable").alias("@origem"), pl.lit("forte").alias("tipo"))])
    return out, {"por_linha": by_row.unique(), "por_demonstracao": by_statement.unique(), "retiradas": removed.height}


def with_added_corrections(m, out: list, extras: dict) -> tuple:
    """As causas e as origens de ``causes`` mais as correções documentadas que esta base acrescenta (base/correcoes_valor_acrescentadas.csv): a causa vem primeiro,
    porque é a da própria célula. Sem a chave ``correcoes_novas`` na configuração, nada muda."""
    added = pl.read_csv(ADDED, infer_schema_length=0) if ADDED.exists() else None
    if added is None or not added.height:
        return out, extras
    r = added.select(*PK, "variable")
    file = write(pl.concat([r, r.select(PK).unique(maintain_order=True).join(pl.DataFrame({"variable": ["value_corrections"]}), how="cross")]), "correcoes_novas.csv")
    cells = pl.read_csv(file, infer_schema_length=0).select(*PK, pl.col("variable").alias("@origem"), pl.lit("forte").alias("tipo"))
    return ([m.cause("correcoes_novas", long(file, PK, None, "variable"), limit=2.0), *out],
            extras | {"por_demonstracao": pl.concat([extras["por_demonstracao"], cells]).unique(), "acrescentadas": added.height})


def strong_rows(extras: dict, rows: pl.DataFrame) -> pl.DataFrame:
    """As linhas (company_id, formation_date) de ``rows`` (com reference_date) que têm célula forte, por linha ou pela demonstração."""
    a = rows.join(extras["por_linha"].filter(pl.col("tipo") == "forte").select(KEY).unique(), on=KEY, how="semi")
    b = rows.join(extras["por_demonstracao"].filter(pl.col("tipo") == "forte").select(PK).unique(), on=PK, how="semi")
    return pl.concat([a.select(KEY), b.select(KEY)]).unique()


def sample_columns(cfg: dict, columns: list) -> list:
    required = [f["name"] for f in cfg["features"] if f.get("required", True)]
    sets = [f"complete_{k}" for k, v in (cfg.get("feature_sets") or {}).items() if sorted(v) == sorted(required)]
    flags = [c for f in cfg.get("exclusion_flags") or [] for c in ([f["column"]] if isinstance(f["column"], str) else f["column"])]
    return [c for c in dict.fromkeys([*required, *sets, *(cfg.get("positive_denominators") or []), *flags, "statement_age_days"]) if c in columns]


def row_causes(m, map_: dict, deciding: list, extras: dict) -> tuple:
    a, b = (m.day(pl.read_parquet(p / "base_principal.parquet", columns=[*KEY, "reference_date"])) for p in (OLD_BASE, B))
    origins = sorted({s for c in deciding for s in [c, *(map_.get(c) or [])]})
    out, info = [], {}
    for direction, frame in (("nova", b.join(a, on=KEY, how="anti")), ("retirada", a.join(b, on=KEY, how="anti"))):
        r = frame.join(extras["por_linha"].filter((pl.col("tipo") == "forte") & pl.col("@origem").is_in(origins)), on=KEY, how="inner").select(*KEY, "@origem")
        s = frame.join(extras["por_demonstracao"].filter((pl.col("tipo") == "forte") & pl.col("@origem").is_in(origins)), on=PK, how="inner").select(*KEY, "@origem")
        hit = pl.concat([r, s]).rename({"@origem": "coluna_origem"})
        path = write(hit, f"linhas_base_{direction}.csv")
        out.append({"name": f"linha_base_{direction}", "direction": direction, "source": {"path": str(path)}})
        info[direction] = {"linhas": frame.height, "com_causa": hit.select(KEY).n_unique()}
    return out, info


# Decisão do pesquisador de 12/12/2026 (cartão "Aceitar com prova por linha"): uma linha muda na amostra principal, ou na elegibilidade da formação, só se
# (a) o motivo de exclusão do lado em que ela está fora é uma regra de elegibilidade da própria base e (b) uma célula do painel que alimenta essa decisão, na mesma
# companhia e data de formação, mudou com causa de regra do release (ou documento novo). As consequências (limites, cenário main, Gretl, contagem de formações
# elegíveis anteriores) só passam com prova.
ELIGIBILITY_REASONS = {"missing_or_invalid_feature", "feature_not_known_at_signal", "core_internal_gap_in_feature", "mixed_scope_feature", "invalid_denominator"}
ELIGIBILITY_COLUMNS = ("formation_eligible", "included_main", "exclusion_reasons", "primary_exclusion")
KNOWN_LATER = "variables_known_later"


def reason_features(cfg: dict) -> dict:
    """Para cada motivo de elegibilidade, as regressoras (ou denominadores, ou variáveis de lacuna) que o produzem e, por regressora, a expressão do teste do
    motor (frame.py) e as colunas do painel que decidem esse teste."""
    required = [f["name"] for f in cfg["features"] if f.get("required", True)]
    finite = lambda c: pl.col(c).cast(pl.Float64, strict=False).is_finite().fill_null(False)
    out = {"missing_or_invalid_feature": {f: (~finite(f), [f]) for f in required},
           "feature_not_known_at_signal": {f: (~pl.col(f"{f}_known_at_signal").fill_null(False), [f, KNOWN_LATER]) for f in required},
           "mixed_scope_feature": {f: (pl.col(f"{f}_mixed_scope").fill_null(False), [f]) for f in required},
           "invalid_denominator": {c: (~finite(c) | (pl.col(c).cast(pl.Float64, strict=False) <= 0).fill_null(True), [c])
                                   for c in cfg.get("positive_denominators") or []},
           "core_internal_gap_in_feature": {v: (pl.col(f"{v}__internal_gap").fill_null(False), [v, f"{v}__gap"])
                                            for v in (cfg.get("internal_gap_policy") or {}).get("variables", [])}}
    return out


# Motivos próprios de cenário que são propriedade da demonstração em vigor (a data, a versão, a entrega, as contas): quando ela passou a ser um documento novo, o
# motivo muda com ela. As marcas de mercado (preco_abaixo_1, volume_baixo), a maturação e as janelas de retorno ficam fora.
STATEMENT_REASONS = {"stale_statement", "outside_reference_period", "salto_ativo", "entrega_atrasada", "patrimonio_negativo", "receita_negativa",
                     "primeira_versao_ausente", "revisao_conhecida_nao_usada", "ttm_rotas_divergentes", "ativo_anterior_individual"}
# Com a mesma data de referência, e outra versão da demonstração, a idade e o período não mudam, e salto_ativo, revisao_conhecida_nao_usada e ttm_rotas_divergentes
# têm o recálculo da marca (recalcular_marcas): pela demonstração, só o que ele não refaz.
SAME_DATE_REASONS = {"entrega_atrasada", "primeira_versao_ausente", "patrimonio_negativo", "receita_negativa", "ativo_anterior_individual"}
COMPANIONS = ("__gap", "__gap_cause", "__route_class")  # as companheiras de uma variável que a prova aceita como dela (revisão independente, item 5)
FOREIGN = "@coluna_alheia"  # controle negativo: a célula com causa vai para uma coluna que não é origem de nenhuma regressora


def rule_names() -> tuple:
    """As marcas de regra das fontes, por (companhia, data de referência, variável), da publicação da rodada5 (fontes_mudadas, visão PIT; _restated pela reapresentada,
    como celulas_painel.py), e a causa do release por (coluna, companhia) (mudancas_vs_rodada4_base)."""
    marks = {}
    for name, suffix in (("fontes_mudadas.parquet", ""), ("fontes_mudadas_reapresentado.parquet", "_restated")):
        f = pl.read_parquet(PUBLICATION / name).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
        for co, ref, var, m in f.select("company_id", "reference_date", "variable", "_marcas").iter_rows():
            v = var if not suffix or var.endswith(suffix) else var + suffix
            marks.setdefault((co, ref, v), set()).update(m or [])
    dates = {}
    for co, ref, v in marks:
        dates.setdefault((co, v), []).append(ref)
    dates = {k: sorted(v) for k, v in dates.items()}
    release = {(c, co): cause for c, co, cause in pl.read_parquet(CHANGES).select("coluna", "company_id", "causa").unique().iter_rows()}
    return marks, dates, release


def name_cell(co: str, ref: str, column: str, cell_rules, names: tuple) -> tuple:
    """(nomes de regra, origem do nome, causa do release) de uma célula da prova: as regras gravadas na célula; senão a marca da fonte da variável (sem a companheira)
    na mesma companhia e data; para variables_known_later, as marcas da linha; para a lacuna (__gap, __gap_cause), a marca da variável na data seguinte da companhia,
    que fecha (ou abre) a lacuna."""
    marks, dates, release = names
    cause = release.get((column, co))
    if cell_rules:
        return sorted({r.strip() for part in cell_rules.split(",") for r in part.split("|") if r.strip()}), "celula", cause
    base = column
    for s in COMPANIONS:
        if column.endswith(s):
            base = column[: -len(s)]
    found = marks.get((co, ref, base)) or set()
    origin = "fonte_mesma_data"
    if not found and column == KNOWN_LATER:
        found = set().union(*[m for (c, r, _), m in marks.items() if c == co and r == ref]) if marks else set()
        origin = "fontes_da_linha"
    if not found and column.endswith(("__gap", "__gap_cause")):
        later = [d for d in dates.get((co, base), []) if d > ref]
        if later:
            found, origin = marks[(co, later[0], base)], f"fonte_data_seguinte:{later[0]}"
    return sorted(found), (origin if found else None), cause


def proof_cells(drop_cells: pl.DataFrame = None, foreign: bool = False) -> dict:
    cells = pl.read_csv(CELLS, infer_schema_length=0).filter((pl.col("tabela") == PANEL_TABLE) & pl.col("classe").is_in(STRONG))
    if drop_cells is not None:
        cells = cells.join(drop_cells, on=KEY, how="anti")
    if foreign:
        cells = cells.with_columns(pl.lit(FOREIGN).alias("coluna"))
    by_key = {}
    for k1, k2, ref, col, rule, cls in cells.select(*KEY, "reference_date", "coluna", "regras", "classe").iter_rows():
        by_key.setdefault((k1, k2), []).append((col, ref, rule, cls))
    return by_key


def prove(cfg: dict, map_: dict, a: pl.DataFrame, b: pl.DataFrame, by_key: dict, names: tuple, accept_eligibility_only: bool = True,
          extra_reason: str = None, own: dict = None, docs=None) -> pl.DataFrame:
    """A prova por linha sobre duas auditorias (A e B) com a mesma configuração. Colunas: KEY, reference_date, formation_eligible, incluida, exclusion_reasons e os
    testes por regressora. Uma linha muda (inclusão, elegibilidade da formação ou motivos) e fica provada se:
    (a) os motivos que decidem a mudança são todos de elegibilidade da base, e há pelo menos um: com a linha incluída num lado, todos os motivos do lado em que ela está
        fora; com a linha elegível num lado só, os motivos de informação da formação (fora dos return_steps do motor) do lado não elegível; com a linha fora dos dois
        lados, os motivos que entraram ou saíram;
    (b) para cada motivo que mudou, as regressoras cujo teste mudou de resultado, e cada uma com célula do painel com causa forte entre as suas próprias origens (a
        coluna ou uma companheira dela: __gap, __gap_cause, __route_class), na mesma companhia e data de formação, e com nome de regra (célula ou marca da fonte);
        a causa do release sozinha não basta (2ª revisão independente, item 2). A célula de classe documento_novo sem marca de regra tem nome quando ``docs``
        (provas_documento.Provas) acha o documento, ou a regra de conta, que a alcança;
    (c) ou a linha só existe num dos lados, ou trocou de demonstração, e a demonstração em vigor é um documento novo (``docs.demonstracao``). A linha de um lado só
        não tem motivo do outro para comparar: quem a prova é a demonstração.
    ``accept_eligibility_only=False`` recusa a linha que muda só de elegibilidade da formação (chave da configuração da trava; decisão do pesquisador).
    ``extra_reason`` (controle negativo) põe um motivo a mais no lado excluído."""
    by_reason = reason_features(cfg)
    steps = return_steps(cfg)
    tests = {(r, f): expr for r, fs in by_reason.items() for f, (expr, _) in fs.items()}
    a, b = (x.with_columns(*[e.alias(f"@t|{r}|{f}") for (r, f), e in tests.items() if all(c in x.columns for c in e.meta.root_names())]) for x in (a, b))
    sort_ = lambda c: pl.col(c).list.sort().list.join(",")
    a, b = a.with_columns(pl.lit(True).alias("@existe")), b.with_columns(pl.lit(True).alias("@existe"))
    j = a.join(b, on=KEY, how="full", coalesce=True, suffix="@b").filter(
        pl.col("formation_eligible").ne_missing(pl.col("formation_eligible@b")) | pl.col("incluida").ne_missing(pl.col("incluida@b"))
        | sort_("exclusion_reasons").ne_missing(sort_("exclusion_reasons@b")))
    records = []
    for r in j.iter_rows(named=True):
        ra, rb = set(r["exclusion_reasons"] or []), set(r["exclusion_reasons@b"] or [])
        inc_a, inc_b = bool(r["incluida"]), bool(r["incluida@b"])
        one_sided = not (r["@existe"] and r["@existe@b"])
        in_force = docs.demonstracao(r["company_id"], r["reference_date"], r["reference_date@b"]) if docs else []
        statement = in_force if r["reference_date"] != r["reference_date@b"] else []  # com a mesma data, a célula tem de citar o documento (docs.nome)
        el_a, el_b = bool(r["formation_eligible"]), bool(r["formation_eligible@b"])
        if inc_a != inc_b:
            direction, deciding = ("retirada" if inc_a else "nova"), (rb if inc_a else ra)
            if extra_reason:
                deciding = deciding | {extra_reason}
        elif el_a != el_b:
            direction, deciding = "so_elegibilidade", ((rb if el_a else ra) - steps)
            if extra_reason:
                deciding = deciding | {extra_reason}
        else:
            direction, deciding = "so_motivos", ra ^ rb
            # frame.py só aplica insufficient_prior_history a linhas do pool (sem motivo de informação da formação): se ela some de um lado porque esse lado ganhou
            # motivo de informação, a saída dela é consequência da mudança de pool, provada pelos motivos que a causaram
            gone = [x for x, y in ((ra, rb), (rb, ra)) if "insufficient_prior_history" in x and "insufficient_prior_history" not in y and (y - steps)]
            if gone:
                deciding = deciding - {"insufficient_prior_history"}
            if extra_reason:
                deciding = deciding | {extra_reason}
        if one_sided:  # sem o outro lado não há motivo que mudou: decide a demonstração em vigor
            deciding = {extra_reason} if extra_reason else set()
        allowed, extra_proofs, own_ok = set(ELIGIBILITY_REASONS), [], set()
        if own:  # variante dos motivos próprios do cenário (chave da trava): cada um só com a sua prova
            own_ok = own_reasons_proven(own, r, deciding, extra_proofs, in_force)
            allowed |= own_ok
        reasons_ok = (bool(deciding) or (one_sided and bool(statement))) and deciding <= allowed and (accept_eligibility_only or direction != "so_elegibilidade")
        changed = [] if one_sided else sorted(ra ^ rb)
        tied, used, rules, origins_, causes_, classes, loose = [], set(), set(), set(), set(), set(), []
        for reason in changed:
            if reason not in by_reason:
                continue
            flipped = [f for f in by_reason[reason] if r.get(f"@t|{reason}|{f}") != r.get(f"@t|{reason}|{f}@b")]
            if not flipped:
                loose.append(f"{reason}:nenhuma_regressora_mudou")
            for f in flipped:
                own_cols = {o for c in by_reason[reason][f][1] for o in [c, *(map_.get(c) or [])]}
                hits = [h for h in by_key.get((r["company_id"], r["formation_date"]), [])
                        if h[0] in own_cols or any(h[0].endswith(s) and h[0][: -len(s)] in own_cols for s in COMPANIONS)]
                named = []
                for col, ref, rule, cls in hits:
                    n, where, cause = name_cell(r["company_id"], ref, col, rule, names)
                    # 2ª revisão independente (item 2): a causa do release é uma frase única com todas as regras e não nomeia a célula; só o nome da regra prova
                    if not n and docs and cls == NEW_DOCS:
                        n, where = (statement, "demonstracao") if statement else docs.nome(r["company_id"], ref, col, own_cols, COMPANIONS, KNOWN_LATER)
                    if n:
                        named.append((col, cls, n, where, cause))
                tied.append(f"{reason}:{f}")
                if named:
                    used |= {h[0] for h in named}
                    classes |= {h[1] for h in named}
                    rules |= {x for h in named for x in h[2]}
                    origins_ |= {h[3] for h in named if h[3]}
                    causes_ |= {h[4] for h in named if h[4]}
                else:
                    loose.append(f"{reason}:{f}")
        if one_sided and statement:
            used, rules, origins_, classes = {"observation_document"}, set(statement), {"demonstracao"}, {NEW_DOCS}
        own_needed = {c for c in deciding if c not in by_reason and c not in ELIGIBILITY_REASONS}
        records.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "reference_date": r["reference_date"] or r.get("reference_date@b"),
                        "direcao": direction, "motivos_que_decidem": ",".join(sorted(deciding)), "motivos_que_mudaram": ",".join(changed),
                        "motivo_de_elegibilidade": reasons_ok, "regressoras_que_mudaram": ",".join(tied), "sem_celula": ",".join(loose),
                        # motivo que decide sem regressora (motivo próprio do cenário) só conta com a sua prova (own_reasons_proven)
                        "celula_com_causa": (bool(tied) or bool(own_needed) or (one_sided and bool(statement))) and not loose and own_needed <= own_ok, "celulas_que_decidem": ",".join(sorted(used)) or None,
                        "regras": ",".join(sorted(rules)) or None, "origem_do_nome": ",".join(sorted(origins_)) or None,
                        "so_causa_do_release": " | ".join(sorted(causes_)) or None, "classes": ",".join(sorted(classes)) or None,
                        "provas_de_motivo_proprio": ";".join(extra_proofs) or None})
    schema = {"company_id": pl.String, "formation_date": pl.String, "reference_date": pl.String, "direcao": pl.String, "motivos_que_decidem": pl.String,
              "motivos_que_mudaram": pl.String, "motivo_de_elegibilidade": pl.Boolean, "regressoras_que_mudaram": pl.String, "sem_celula": pl.String,
              "celula_com_causa": pl.Boolean, "celulas_que_decidem": pl.String, "regras": pl.String, "origem_do_nome": pl.String, "so_causa_do_release": pl.String,
              "classes": pl.String, "provas_de_motivo_proprio": pl.String}
    out = pl.DataFrame(records, schema=schema)
    return out.with_columns((pl.col("motivo_de_elegibilidade") & pl.col("celula_com_causa")).alias("provada")).sort(KEY)


def own_layer_causes() -> dict:
    """As causas das camadas que podem provar uma marca de exclusão de cenário: a marca mudada na camada de marcas (diferencas_camadas, camada marcas, por companhia,
    data de formação e marca, com classe e regra) e a linha da equivalência de escopo B3 mudada (camada equivalencia_escopo_b3 exata, não a _teste; por companhia e
    data de referência, com a regra; ou o metadado accepted_series_source_scopes mudado por regra nomeada na mesma referência)."""
    d = pl.read_csv(LAYER_DIFF, infer_schema_length=0)
    marks = {}
    for co, fd, ref, f, cls, rule in d.filter(pl.col("camada") == "marcas").select("company_id", "formation_date", "reference_date", "campo", "classe",
                                                                                   "regra").iter_rows():
        marks.setdefault((co, fd, f), set()).add((ref, f"{cls}/{rule or '-'}"))
    scope = {}
    for co, ref, rule in d.filter(pl.col("camada") == "equivalencia_escopo_b3").select("company_id", "reference_date", "regra").iter_rows():
        scope.setdefault((co, ref), set()).add(rule)
    # a marca de escopo equivalente também nasce da série aceita com escopos diferentes: o metadado accepted_series_source_scopes mudado por regra nomeada
    for co, ref, rule in (d.filter((pl.col("camada") == "metadados") & (pl.col("campo") == "accepted_series_source_scopes") & pl.col("regra").is_not_null())
                          .select("company_id", "reference_date", "regra").iter_rows()):
        scope.setdefault((co, ref), set()).add(f"metadados:accepted_series_source_scopes:{rule}")
    # recalcular_marcas.py (2ª revisão independente, item 5): a marca recalculada pela função do motor que a produz, em todas as linhas em que mudou, com a troca só
    # das células de entrada que mudaram e o nome da regra na célula exata. É a única prova de marca; a associação acima fica como informação
    f, info = RECALC / "provas.csv", read_json(RECALC / "resumo.json") if (RECALC / "resumo.json").exists() else {}
    script = module("recalcular_marcas")
    if not f.exists() or info.get("script", {}).get("sha256") != sha(script) or info.get("provas_csv_sha256") != sha(f):
        raise SystemExit("recalculo_marcas/provas.csv ausente ou de outra versão de recalcular_marcas: rode a etapa recalcular-marcas antes da trava")
    recalc = {}
    for co, fd, mark, cells, rules in (pl.read_csv(f, infer_schema_length=0).filter(pl.col("provada") == "true")
                                       .select("company_id", "formation_date", "marca", "celulas_que_decidem", "regras").iter_rows()):
        if not TRAIL_NAMES and "trilha:" in (rules or ""):  # chave do nome pela trilha desligada: essa prova não vale
            continue
        recalc[(co, fd, mark)] = f"recalculo:{cells}={rules}"
    return {"marcas": marks, "escopo": scope, "recalculo": recalc}


def own_context(cfg: dict, layers: dict, by_key: dict, names: tuple, maturity: dict) -> dict:
    """O contexto da prova dos motivos próprios de um cenário: as marcas de exclusão dele (código -> colunas), as causas das camadas, as células fortes da formação
    (para o nome da regra) e as linhas cuja maturação mudou por elegibilidade provada (maturity_proof)."""
    flags = {f["code"]: ([f["column"]] if isinstance(f["column"], str) else list(f["column"])) for f in cfg.get("exclusion_flags") or []}
    sources = {}
    for (co, ref, _), m in names[0].items():
        if m:
            sources.setdefault((co, ref), set()).update(m)
    return {"flags": flags, **layers, "by_key": by_key, "names": names, "maturidade": maturity, "fontes": sources}


def own_reasons_proven(own: dict, r: dict, deciding: set, proofs: list, statement: list = ()) -> set:
    """Os motivos próprios do cenário provados nesta linha:
    - marca de exclusão do cenário: só pelo recálculo da marca (recalcular_marcas.py) na própria linha e na própria marca; a mudança na camada de marcas (ou na
      equivalência de escopo B3) vai junto como informação, sem provar nada (2ª revisão independente, item 5);
    - insufficient_prior_history: a contagem de formações elegíveis anteriores mudou e a mudança vem de elegibilidade provada só por motivos da lista, na
      companhia ou na antecessora, na mesma data ou antes (maturity_proof);
    - motivo que é propriedade da demonstração (STATEMENT_REASONS; com a mesma data de referência, só SAME_DATE_REASONS), que só um dos lados tem, numa linha em que a demonstração em vigor passou a ser um documento novo
      (``statement``, de Provas.demonstracao): a troca de células de recalcular_marcas não se aplica, porque a linha inteira é de outra demonstração."""
    of_statement = STATEMENT_REASONS if r["reference_date"] != r.get("reference_date@b") else SAME_DATE_REASONS
    moved = set(r["exclusion_reasons"] or []) ^ set(r["exclusion_reasons@b"] or [])
    co, fd, ref = r["company_id"], r["formation_date"], r["reference_date"] or r.get("reference_date@b")
    ok = set()
    for code in deciding - ELIGIBILITY_REASONS:
        if code in own["flags"]:
            for col in own["flags"][code]:
                if (co, fd, col) in own.get("recalculo", {}):
                    layer = own["marcas"].get((co, fd, col)) or ({(ref, f"regra/{x}") for x in own["escopo"].get((co, ref), ())}
                                                                 if col == "escopo_equivalente_b3" else set())
                    ok.add(code)
                    proofs.append(f"{code}:{own['recalculo'][(co, fd, col)]}" + (f":info_camada={'|'.join(sorted(x for _, x in layer))}" if layer else ""))
                    break
        elif code == "insufficient_prior_history" and (co, fd) in own["maturidade"]:
            ok.add(code)
            proofs.append(f"{code}:{own['maturidade'][(co, fd)]}")
        if code not in ok and statement and own.get("demonstracao", True) and code in of_statement and code in moved:
            ok.add(code)
            proofs.append(f"{code}:demonstracao:{'|'.join(statement)}")
    return ok


def maturity_proof(cfg: dict, frames: list, first: pl.DataFrame) -> tuple:
    """A maturação do cenário recontada pela função do motor (frame.prior_eligible_formations, com maturity_predecessors do cenário) nos dois lados, igual à
    capturada; cada linha cuja contagem mudou é explicada por uma mudança de pool provada na primeira passada (motivos da lista ou marca recalculada, nunca a própria
    maturação: a primeira passada não a tem), na mesma companhia ou na antecessora, na mesma data ou antes (a mesma regra de prior_count_proof). Toda mudança de
    pool tem de estar provada (pool_mudado_sem_prova; 2ª revisão independente, item 4). Devolve {(companhia, formação): prova} e o resumo."""
    from marketdata.services.preparation.frame import prior_eligible_formations

    counts, same, pools = {}, {}, {}
    for side, f in zip("ab", frames):
        d = f.select(*KEY, "signal_date", "exclusion_reasons", "prior_eligible_formations").to_pandas()
        d["company_id"] = d.company_id.astype(object)  # a função do motor erra com StringDtype do pandas; com object, igual
        # o pool do motor (frame.py) é anterior à maturação: motivos só de retorno; insufficient_prior_history é o último passo e não entra nele
        steps = return_steps(cfg) | {"insufficient_prior_history"}
        pool = d.exclusion_reasons.map(lambda x: not set(x if x is not None else []) - steps).astype(bool)
        recount = prior_eligible_formations(d, pool, cfg.get("maturity_predecessors"))
        rec = pl.Series(recount.astype("float").to_numpy()).cast(pl.Int64, strict=False)
        stored = f["prior_eligible_formations"].cast(pl.Int64, strict=False)
        same[side] = bool(rec.eq_missing(stored).all())
        counts[side] = f.select(KEY).with_columns(rec.alias(side))
        pools[side] = f.select(KEY).with_columns(pl.Series(pool.to_numpy()).alias(side))
    changed = counts["a"].join(counts["b"], on=KEY).filter(pl.col("a").ne_missing(pl.col("b")))
    # as mudanças que mexem na contagem são as do pool (antes da maturação), provadas na primeira passada só com motivos da lista
    # a linha que só um lado tem está fora do pool do outro
    pool_changed = pools["a"].join(pools["b"], on=KEY, how="full", coalesce=True).filter(pl.col("a").fill_null(False) != pl.col("b").fill_null(False)).select(KEY)
    # 2ª revisão (item 4): vale a mudança de pool provada por marca recalculada; a maturação nunca prova maturação (a primeira passada roda sem ela)
    pure = first.filter(pl.col("provada") & ~pl.col("provas_de_motivo_proprio").fill_null("").str.contains("insufficient_prior_history:")).join(
        pool_changed, on=KEY, how="semi")
    flips = {}
    for co, fd in pure.select(KEY).iter_rows():
        flips.setdefault(co, []).append(fd)
    heirs = {}
    for pair in cfg.get("maturity_predecessors") or []:
        heirs.setdefault(pair["company_id"], []).append(pair["predecessor"])
    out = {}
    for co, fd, a, b in changed.iter_rows():
        before = [(c, d) for c in [co, *heirs.get(co, [])] for d in flips.get(c, ()) if d <= fd]
        if before:
            c, d = max(before, key=lambda x: x[1])
            out[(co, fd)] = f"contagem {a}->{b}, elegibilidade provada em {c} {d}"
    unproven_pool = pool_changed.join(pure, on=KEY, how="anti").height
    return out, {"recontagem_igual": same, "contagens_mudadas": changed.height, "explicadas": len(out), "pool_mudado": pool_changed.height,
                 "pool_mudado_sem_prova": unproven_pool}


def audit_frames(cfg: dict) -> tuple:
    by_reason = reason_features(cfg)
    needed = sorted({c for fs in by_reason.values() for f in fs for c in (f, f"{f}_known_at_signal", f"{f}_mixed_scope", f"{f}__internal_gap")})
    schema = pl.read_parquet_schema(OLD_BASE / "observacoes_auditadas.parquet")
    wanted = [*KEY, "reference_date", "formation_eligible", "included_main", "exclusion_reasons", *[c for c in needed if c in schema]]
    return tuple(pl.read_parquet(f / "observacoes_auditadas.parquet", columns=wanted).with_columns(
        *[pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("formation_date", "reference_date")]).rename({"included_main": "incluida"}) for f in (OLD_BASE, B))


def sample_proofs(cfg: dict, map_: dict, names: tuple, frames: tuple, drop_cells: pl.DataFrame = None, foreign: bool = False, extra_reason: str = None,
                  accept_eligibility_only: bool = True, docs=None) -> pl.DataFrame:
    """A prova por linha da amostra principal (observacoes_auditadas de A e de B)."""
    return prove(cfg, map_, *frames, proof_cells(drop_cells, foreign), names, accept_eligibility_only, extra_reason, docs=docs)


def negative_controls(cfg: dict, map_: dict, names: tuple, frames: tuple, proven: pl.DataFrame, accept: bool, docs=None) -> dict:
    """Quatro controles sobre todas as linhas provadas: (i) as células da prova numa coluna alheia às regressoras, e os documentos novos em outra companhia; (ii) um
    motivo fora da lista de elegibilidade no lado excluído; (iii) sem as células nem os documentos da prova; (iv) nas linhas que só o documento prova, com as células
    no lugar e os documentos de outra companhia. Em cada um, nenhuma linha provada pode continuar provada."""
    keys = proven.filter(pl.col("provada")).select(KEY)
    alien = docs.alheias() if docs else None
    without = sample_proofs(cfg, map_, names, frames, accept_eligibility_only=accept).filter(pl.col("provada")).select(KEY)
    by_document = keys.join(without, on=KEY, how="anti")
    out = {}
    for name, rows, kwargs in (("coluna_alheia", keys, {"foreign": True, "docs": alien}), ("motivo_fora_da_lista", keys, {"extra_reason": "liquidity_below_threshold", "docs": docs}),
                               ("sem_as_celulas", keys, {"drop_cells": keys}), ("documento_de_outra_companhia", by_document, {"docs": alien})):
        again = sample_proofs(cfg, map_, names, frames, accept_eligibility_only=accept, **kwargs).join(rows, on=KEY)
        still = again.filter(pl.col("provada"))
        out[name] = {"linhas": again.height, "ainda_provadas": still.select(KEY).head(10).rows(), "ok": again.height == rows.height and still.height == 0}
    out["ok"] = all(v["ok"] for v in out.values())
    return out


def exact_moves(sample: pl.DataFrame) -> dict:
    """A main e o Gretl mudam exatamente pelo conjunto provado: chaves de B = chaves de A − retiradas provadas + novas provadas, nas duas tabelas; e toda
    mudança de formation_eligible está no conjunto provado."""
    def keys(folder: Path, table: str) -> pl.DataFrame:
        return pl.read_parquet(folder / table, columns=KEY).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)).unique()
    ret = sample.filter(pl.col("provada") & (pl.col("direcao") == "retirada")).select(KEY)
    new = sample.filter(pl.col("provada") & (pl.col("direcao") == "nova")).select(KEY)
    out = {}
    for name, table in (("base_principal", "base_principal.parquet"), ("base_gretl", "base_gretl.parquet")):
        ka, kb = keys(OLD_BASE, table), keys(B, table)
        expected = pl.concat([ka.join(ret, on=KEY, how="anti"), new]).unique().sort(KEY)
        out[name] = {"a": ka.height, "b": kb.height, "b_esperada": expected.height, "igual": expected.equals(kb.sort(KEY)),
                     "sobra_em_b": kb.join(expected, on=KEY, how="anti").head(10).rows(), "falta_em_b": expected.join(kb, on=KEY, how="anti").head(10).rows()}
        if name == "base_principal":
            out["_ka"], out["_kb"] = ka, kb
    elig = sample.filter(pl.col("direcao") != "so_motivos")
    out["mudancas_de_elegibilidade_todas_provadas"] = bool(elig["provada"].all()) if elig.height else True
    out["ok"] = out["base_principal"]["igual"] and out["base_gretl"]["igual"] and out["mudancas_de_elegibilidade_todas_provadas"]
    return out


def prior_count_proof(cfg: dict, proven: pl.DataFrame) -> dict:
    """prior_eligible_formations recontada em A e em B pela função do motor (frame.prior_eligible_formations, com as antecessoras de maturity_predecessors) igual à
    gravada, e toda célula cuja contagem mudou com uma mudança de elegibilidade provada na mesma companhia (ou na antecessora) na mesma data ou antes."""
    from marketdata.services.preparation.frame import prior_eligible_formations

    out, counts = {}, {}
    for side, folder in (("a", OLD_BASE), ("b", B)):
        d = pl.read_parquet(folder / "observacoes_auditadas.parquet", columns=[*KEY, "signal_date", "formation_eligible", "prior_eligible_formations"]).with_columns(
            pl.col("formation_date").cast(pl.String).str.slice(0, 10))
        frame = d.to_pandas()
        pool = frame.formation_eligible.eq(True)  # a função do motor, com as sucessoras de maturity_predecessors
        recount = prior_eligible_formations(frame, pool, cfg.get("maturity_predecessors"))
        full = d.with_columns(pl.Series("@recontada", recount.astype("float").to_numpy()).cast(pl.Int64, strict=False))
        bad = full.filter(pl.col("@recontada").cast(pl.Int64).ne_missing(pl.col("prior_eligible_formations").cast(pl.Int64)))
        out[f"recontagem_igual_{side}"] = bad.height == 0
        out[f"diferencas_recontagem_{side}"] = bad.head(5).rows()
        counts[side] = full.select(*KEY, "signal_date", pl.col("prior_eligible_formations").cast(pl.Int64).alias(side))
    changed = counts["a"].join(counts["b"].drop("signal_date"), on=KEY).filter(pl.col("a").ne_missing(pl.col("b")))
    # a mudança de elegibilidade provada na mesma data (a contagem da própria linha fica nula ou volta) ou antes, na companhia ou na antecessora dela
    flips = proven.filter(pl.col("provada") & (pl.col("direcao") != "so_motivos")).select("company_id", pl.col("formation_date").alias("@flip"))
    pairs = cfg.get("maturity_predecessors") or []
    if pairs:
        heirs = pl.DataFrame({"company_id": [p["predecessor"] for p in pairs], "@herdeira": [p["company_id"] for p in pairs]})
        flips = pl.concat([flips, flips.join(heirs, on="company_id").select(pl.col("@herdeira").alias("company_id"), "@flip")])
    explained = changed.join(flips, on="company_id", how="left").group_by(KEY).agg((pl.col("@flip") <= pl.col("formation_date")).any().fill_null(False).alias("@antes"))
    loose = changed.join(explained.filter(pl.col("@antes")), on=KEY, how="anti")
    out |= {"celulas_mudadas": changed.height, "sem_mudanca_de_elegibilidade_anterior_provada": loose.select(KEY).head(20).rows(), "ok": out["recontagem_igual_a"]
            and out["recontagem_igual_b"] and loose.height == 0}
    out["_mudadas"] = changed.select(KEY)
    return out


def population(folder: Path, cfg: dict, variables: list, realized: bool = False) -> pd.DataFrame:
    by = cfg["winsorization"]["by"]
    table = "base_principal.parquet" if realized else "observacoes_auditadas.parquet"  # winsor.py: population realized_returns = a amostra principal
    columns = list(pl.read_parquet_schema(folder / table))
    wanted = [c for c in dict.fromkeys([*KEY, by, "formation_eligible", *[f"{v}{s}" for v in variables for s in ("", "_known_at_signal", "_components_consistent",
                                                                                                                       "_mixed_scope")]]) if c in columns]
    frame = pl.read_parquet(folder / table, columns=wanted).with_columns(
        *[pl.col(c).cast(pl.String).str.slice(0, 10) for c in dict.fromkeys([*KEY[1:], by])]).to_pandas()
    if not realized:
        frame = frame.loc[frame.formation_eligible.eq(True)].copy()
    for v in variables:
        if v in frame.columns:
            frame[v] = frame[v].where(admissible(frame, v, cfg))
    return frame


def winsor_specs(cfg: dict) -> dict:
    w = cfg["winsorization"]
    specs = {"_winsor": (SUFFIXES["_winsor"], list(w["quantiles"]))}
    for alt in cfg.get("winsorization_alternatives") or []:
        specs["_winsor_" + alt["label"]] = (f"limites_winsorizacao_{alt['label']}.parquet", list(alt["quantiles"]))
    if {k: v[0] for k, v in specs.items()} != SUFFIXES:
        raise SystemExit(f"winsorização da configuração diferente da esperada: {specs}")
    return specs


def limit_proofs(cfg: dict, caused: set) -> tuple:
    """(provas, exceções): cada limite (variável, data, arquivo) que difere entre A e B, provado pelo recálculo (docstring do módulo). ``caused``: (company_id,
    formation_date) com causa forte."""
    specs, by = winsor_specs(cfg), cfg["winsorization"]["by"]
    frames = {s: [pl.read_parquet(f / file).with_columns(pl.col("signal_date").cast(pl.String).str.slice(0, 10)) for f in (OLD_BASE, B)] for s, (file, _) in specs.items()}
    rows, changed = [], []
    for suffix, (file, q) in specs.items():
        la, lb = frames[suffix]
        j = la.select("variable", "signal_date", "lower", "upper", "population").join(lb.select("variable", "signal_date", "lower", "upper"),
                                                                                           on=["variable", "signal_date"], how="full", coalesce=True, suffix="@b")
        for r in j.iter_rows(named=True):
            if not (close(r["lower"], r["lower@b"], 1e-12) and close(r["upper"], r["upper@b"], 1e-12)):
                changed.append((suffix, file, q, r))
    variables = sorted({r["variable"] for *_, r in changed})
    pa, pb = (population(f, cfg, variables) for f in (OLD_BASE, B)) if changed else (None, None)
    ra, rb = (population(f, cfg, variables, realized=True) for f in (OLD_BASE, B)) if changed else (None, None)
    for suffix, file, (lo, hi), r in changed:
        v, d = r["variable"], r["signal_date"]
        proof = {"arquivo": file, "variable": v, "signal_date": d, "lower_a": r["lower"], "lower_b": r["lower@b"], "upper_a": r["upper"], "upper_b": r["upper@b"]}
        if r.get("population") == "realized_returns":
            pa_, pb_ = ra, rb
        else:
            pa_, pb_ = pa, pb
        if v not in pa_.columns or v not in pb_.columns:
            rows.append(proof | {"provada": False, "motivo": "variável fora de observacoes_auditadas"})
            continue
        sa, sb = (p.loc[p[by].eq(d), [*KEY, v]].set_index(KEY)[v] for p in (pa_, pb_))
        rec_a, rec_b = (float(sa.quantile(lo)), float(sa.quantile(hi))), (float(sb.quantile(lo)), float(sb.quantile(hi)))
        same_a = close(rec_a[0], r["lower"], 1e-12) and close(rec_a[1], r["upper"], 1e-12)
        same_b = close(rec_b[0], r["lower@b"], 1e-12) and close(rec_b[1], r["upper@b"], 1e-12)
        both = pd.concat({"a": sa, "b": sb}, axis=1)
        differs = [k for k, x, y in zip(both.index, both["a"], both["b"]) if not close(None if pd.isna(x) else x, None if pd.isna(y) else y, 1e-12)]
        outside = [k for k in differs if tuple(k) not in caused]
        ok = same_a and same_b and bool(differs) and not outside
        reason = (f"propagacao:{RULE_ID}: limites de {v}{suffix} em {d} ({r['lower']} -> {r['lower@b']}, {r['upper']} -> {r['upper@b']}); quantis recalculados na "
                  f"população elegível iguais aos gravados em A e em B; a população só difere nas linhas com causa: {'; '.join(f'{k[0]} {k[1]}' for k in differs[:20])}")
        rows.append(proof | {"provada": ok, "recalculado_igual_a": same_a, "recalculado_igual_b": same_b, "linhas_que_mudaram": len(differs),
                             "linhas_sem_causa": "; ".join(f"{k[0]} {k[1]}" for k in outside[:20]), "motivo": reason if ok else "sem prova"})
    schema = {"arquivo": pl.String, "variable": pl.String, "signal_date": pl.String, "provada": pl.Boolean, "motivo": pl.String}
    proofs = pl.DataFrame(rows, infer_schema_length=None) if rows else pl.DataFrame(schema=schema)
    proven = proofs.filter(pl.col("provada")) if proofs.height else proofs
    exceptions = [{"variable": v, "signal_date": d, "reason": " | ".join(sorted(set(g["motivo"].to_list())))}
                  for (v, d), g in proven.group_by("variable", "signal_date", maintain_order=True)] if proven.height else []
    return proofs, exceptions


def scenario_proofs(cfg: dict, map_: dict, origins: set, in_base: pl.DataFrame, sample: pl.DataFrame = None) -> tuple:
    sa, sb = (pl.read_parquet(f / "sensibilidade.parquet") for f in (OLD_BASE, B))
    if sorted(sa["scenario"].to_list()) != sorted(sb["scenario"].to_list()):
        raise SystemExit("cenários novos ou retirados: o painel não cria nem retira cenário")
    patches = {name: patch for name, patch in cfg.get("sensitivity_scenarios") or []}
    patches |= {label: {"exclusion_flags": (cfg.get("exclusion_flags") or []) + [{"column": column}]} for label, column, _ in cfg.get("scenario_flags") or []
                if label not in patches}
    columns = [c for c in sa.columns if c in sb.columns and c != "scenario"]
    n_rows, n_companies = in_base.height, in_base["company_id"].n_unique() if in_base.height else 0
    rows = []
    for r in sa.join(sb, on="scenario", suffix="@b").iter_rows(named=True):
        moved = {c: [r[c], r[c + "@b"]] for c in columns if str(r[c]) != str(r[c + "@b"])}
        if not moved:
            continue
        name = r["scenario"]
        c = {**cfg, **patches.get(name, {})}
        deciding = [f["name"] for f in c.get("features") or [] if f.get("required", True)] + list(c.get("positive_denominators") or [])
        deciding += [col for flag in c.get("exclusion_flags") or [] for col in ([flag["column"]] if isinstance(flag["column"], str) else flag["column"])]
        reads = sorted({col for col in deciding if {col, *(map_.get(col) or [])} & origins})
        d_obs = abs((r.get("observations@b") or 0) - (r.get("observations") or 0))
        d_comp = abs((r.get("companies@b") or 0) - (r.get("companies") or 0))
        ok = name != "main" and bool(reads) and d_obs <= n_rows and d_comp <= n_companies
        text = f"propagacao:{RULE_ID}: o cenário exige {reads}; mudou {moved}, dentro das {n_rows} linhas e {n_companies} companhias com causa"
        if name == "main" and sample is not None:  # a main muda exatamente pelas linhas provadas que entram e saem
            moved_rows = sample.filter(pl.col("direcao").is_in(["nova", "retirada"]))
            net = moved_rows.filter(pl.col("direcao") == "nova").height - moved_rows.filter(pl.col("direcao") == "retirada").height
            ok = (bool(moved_rows.height) and bool(moved_rows["provada"].all()) and (r.get("observations@b") or 0) - (r.get("observations") or 0) == net
                  and set(moved) <= {"observations", "companies", "reference_start", "reference_end", "signal_start", "signal_end"})
            # 2ª revisão independente (item 6): a main não é provada por teto de linhas; o texto diz a prova que vale, a do conjunto exato
            text = (f"propagacao:{RULE_ID}: a main muda exatamente pelas {moved_rows.height} linhas provadas que entram ou saem "
                    f"(saldo {net:+d}); mudou {moved}")
        rows.append({"scenario": name, "mudou": json.dumps(moved, default=str, ensure_ascii=False), "colunas_com_origem_mudada": ", ".join(reads),
                     "linhas_admitidas": n_rows, "provada": ok,
                     "motivo": text if ok else "sem prova"})
    schema = {"scenario": pl.String, "mudou": pl.String, "colunas_com_origem_mudada": pl.String, "linhas_admitidas": pl.Int64, "provada": pl.Boolean, "motivo": pl.String}
    proofs = pl.DataFrame(rows, schema=schema) if rows else pl.DataFrame(schema=schema)
    return proofs, {r["scenario"]: r["motivo"] for r in proofs.filter(pl.col("provada")).iter_rows(named=True)}




def canonical(c: dict) -> str:
    return json.dumps({k: v for k, v in c.items() if k not in ("inputs", "output")}, sort_keys=True, default=str, ensure_ascii=False)


def document_proofs(cfg: dict, map_: dict, names: tuple) -> provas_documento.Provas:
    """As provas pelo documento, com a linhagem das variáveis que decidem alguma regressora, denominador ou lacuna da base."""
    gaps = list((cfg.get("internal_gap_policy") or {}).get("variables", []))
    own = {o for f in cfg["features"] for c in [f["name"], f["source"]] for o in [c, *(map_.get(c) or [])]}
    own |= {o for c in cfg.get("positive_denominators") or [] for o in [c, *(map_.get(c) or [])]} | set(gaps)
    return provas_documento.carregar(_C, own, gaps, names[0])


def complete_flip_proofs(cfg: dict, map_: dict, set_name: str, by_key: dict, names: tuple, docs=None) -> pl.DataFrame:
    """Linhas cuja marca complete_<conjunto> muda entre A e B (frame.py: toda regressora do conjunto finita, conhecida no sinal, consistente e, com
    exclude_mixed_scope_features, sem escopo misto), com a prova: as regressoras cujo teste mudou, cada uma com célula com causa forte e nome entre as suas origens."""
    feats = cfg["feature_sets"][set_name]
    schema = pl.read_parquet_schema(OLD_BASE / "observacoes_auditadas.parquet")
    cols = [c for f in feats for c in (f, f"{f}_known_at_signal", f"{f}_components_consistent", f"{f}_mixed_scope") if c in schema]
    finite = lambda c: pl.col(c).cast(pl.Float64, strict=False).is_finite().fill_null(False)
    def test(f):
        t = finite(f)
        for suffix in ("_known_at_signal", "_components_consistent"):
            if f + suffix in schema:
                t = t & pl.col(f + suffix).fill_null(False)
        if cfg.get("exclude_mixed_scope_features") and f + "_mixed_scope" in schema:
            t = t & ~pl.col(f + "_mixed_scope").fill_null(False)
        return t.alias(f"@t|{f}")
    a, b = (pl.read_parquet(x / "observacoes_auditadas.parquet", columns=[*KEY, "reference_date", f"complete_{set_name}", *cols])
            .with_columns(*[pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("formation_date", "reference_date")], *[test(f) for f in feats]) for x in (OLD_BASE, B))
    for side, f in (("a", a), ("b", b)):  # a regra reimplementada tem de refazer a marca gravada em toda linha
        rebuilt = pl.all_horizontal([pl.col(f"@t|{x}") for x in feats])
        bad = f.filter(rebuilt != pl.col(f"complete_{set_name}").cast(pl.Boolean).fill_null(False)).height
        if bad:
            raise SystemExit(f"complete_{set_name} reimplementado difere do gravado no lado {side} em {bad} linhas")
    j = a.join(b, on=KEY, suffix="@b").filter(pl.col(f"complete_{set_name}").ne_missing(pl.col(f"complete_{set_name}@b")))
    out = []
    for r in j.iter_rows(named=True):
        flipped = [f for f in feats if r[f"@t|{f}"] != r[f"@t|{f}@b"]]
        loose, used = [], set()
        for f in flipped:
            own = {o for o in [f, *(map_.get(f) or [])]}
            hits = [h for h in by_key.get((r["company_id"], r["formation_date"]), [])
                    if h[0] in own or any(h[0].endswith(s) and h[0][: -len(s)] in own for s in COMPANIONS)]
            # 3ª revisão independente (item 1): só o nome de regra (índice 0); a causa do release não prova
            statement = docs.demonstracao(r["company_id"], r["reference_date"], r["reference_date@b"]) if docs and r["reference_date"] != r["reference_date@b"] else []
            named = [h for h in hits if name_cell(r["company_id"], h[1], h[0], h[2], names)[0]
                     or (docs and h[3] == NEW_DOCS and (statement or docs.nome(r["company_id"], h[1], h[0], own, COMPANIONS, KNOWN_LATER)[0]))]
            used |= {h[0] for h in named}
            if not named:
                loose.append(f)
        out.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "regressoras": ",".join(flipped), "sem_celula": ",".join(loose),
                    "celulas": ",".join(sorted(used)), "provada": bool(flipped) and not loose})
    return pl.DataFrame(out, schema={"company_id": pl.String, "formation_date": pl.String, "regressoras": pl.String, "sem_celula": pl.String,
                                     "celulas": pl.String, "provada": pl.Boolean})


def swapped_controls(scen_cfg: dict, map_: dict, frames: list, by_key: dict, names: tuple, accept: bool, layers: dict, maturity: dict,
                     proofs: pl.DataFrame, docs=None) -> dict:
    """Controles negativos da prova por recálculo (2ª revisão independente, item 6): as provas de recalculo_marcas postas em outra marca da mesma linha (marca
    trocada, rodízio entre as colunas de marca do cenário) ou na formação seguinte da mesma companhia (linha trocada). Uma linha provada por recálculo não pode
    continuar provada, salvo quando a troca, por coincidência, lhe entrega a mesma marca que ela já tinha provada (essas não contam: não são aplicáveis)."""
    recalc = layers["recalculo"]
    used = proofs.filter(pl.col("provada") & pl.col("provas_de_motivo_proprio").fill_null("").str.contains("recalculo:"))
    marks = sorted({m for _, _, m in recalc})
    out = {}
    for kind in ("marca", "linha"):
        if kind == "marca":
            nxt = {m: marks[(i + 1) % len(marks)] for i, m in enumerate(marks)}
            moved = {(co, fd, nxt[m]): v for (co, fd, m), v in recalc.items()} if len(marks) > 1 else {}
        else:
            dates = {}
            for co, fd in frames[1].select(KEY).unique().sort(KEY).iter_rows():
                dates.setdefault(co, []).append(fd)
            after = {(co, d[i]): d[i + 1] for co, d in dates.items() for i in range(len(d) - 1)}
            moved = {(co, after[(co, fd)], m): v for (co, fd, m), v in recalc.items() if (co, fd) in after}
        applicable = used.filter(pl.struct(KEY).map_elements(lambda k: not any((k["company_id"], k["formation_date"], m) in recalc
                                                                                and (k["company_id"], k["formation_date"], m) in moved for m in marks),
                                                             return_dtype=pl.Boolean))
        if not applicable.height:
            out[kind] = (0, 0)
            continue
        ctx = own_context(scen_cfg, {**layers, "recalculo": moved}, by_key, names, maturity) | {"demonstracao": False}  # aqui só a prova por recálculo é posta à prova
        again = prove(scen_cfg, map_, *(f.join(applicable.select(KEY), on=KEY, how="semi") for f in frames), by_key, names, accept, own=ctx, docs=docs)
        out[kind] = (applicable.height, int(again["provada"].sum()))
    return out


def scenario_recount(cfg: dict, map_: dict, names: tuple, accept: bool, main_proofs: pl.DataFrame, own_mode: bool, docs=None) -> tuple:
    """Cada cenário de sensibilidade recontado pelo conjunto de linhas (revisão independente, item 4; coordenação, 12/12 13:36: os 13 sem conjunto também, nada por
    teto). recontar_cenarios.py rodou o prepare-estimation do motor nos dois lados, refez base_principal, observacoes_auditadas e sensibilidade byte a byte e guardou,
    de cada chamada a prepare_frame, a amostra e a auditoria. O conjunto de cada cenário:
    - remendo de configuração (sensitivity_scenarios, automáticos, de qualidade): a chamada com a configuração do lado mais o remendo;
    - demonstracao_anterior_R1/R2 (statement_fallback_rows): as chamadas feitas de scenarios.py, sobre o painel com a demonstração anterior;
    - minimo_k_obs (minimum_observation_scenarios): as linhas da base_principal com company_rows_main >= k; _comum: complete_<conjunto comum> e company_rows_common >= k;
    - linhas adicionais (extra_row_scenarios): a base_principal mais as linhas do cenário em cenarios_linhas_adicionais (substituídas: a base_principal).
    A contagem tem de ser a gravada em sensibilidade, e B tem de ser A menos as linhas que saem e mais as que entram, cada uma provada: pela regra da main com a
    configuração do cenário (prepare_frame); por ser linha provada da main ou mudança provada de complete_<conjunto> (derivados); ou, nos mínimos, por a companhia
    ter mudança provada no conjunto contado (a contagem ex post atravessa o limite). ``own_mode`` liga a prova dos motivos próprios do cenário (marcas de exclusão
    pelo recálculo da marca; maturação pela elegibilidade anterior provada)."""
    from marketdata.services.preparation.scenarios import auto_scenarios, quality_scenarios

    sides = {}
    for s, folder in (("a", OLD_BASE), ("b", B)):
        info = read_json(SCEN / f"{s}.json") if (SCEN / f"{s}.json").exists() else {}
        if not info.get("tudo_ok"):
            raise SystemExit(f"recontar_cenarios.py {s} não refez o lado: rode-o antes da trava")
        calls = [canonical(c) for c in json.loads((SCEN / f"{s}_chamadas.json").read_text("utf8"))]
        reference = max(set(calls), key=calls.count)
        main = (pl.read_parquet(folder / "base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)))
        extra = pl.read_parquet(folder / "cenarios_linhas_adicionais.parquet").with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
        raw = json.loads((SCEN / f"{s}_chamadas.json").read_text("utf8"))
        # minimum_observation_scenarios recontado pelas chaves da base_principal: as contagens por companhia gravadas têm de ser as recontadas
        mc = (base_cfg_side := read_json(folder / "config_used.json")).get("minimum_observation_scenarios") or {}
        n_main = main.group_by("company_id").len("@n")
        chk = main.join(n_main, on="company_id").filter(pl.col("company_rows_main") != pl.col("@n")).height
        if mc.get("common_set"):
            cs = f"complete_{mc['common_set']}"
            n_com = main.filter(pl.col(cs).cast(pl.Boolean)).group_by("company_id").len("@c")
            chk += main.join(n_com, on="company_id", how="left").filter(pl.col("company_rows_common") != pl.col("@c").fill_null(0)).height
        if chk:
            raise SystemExit(f"lado {s}: company_rows_main/common gravadas diferem da recontagem pelas chaves da base_principal ({chk} linhas)")
        del base_cfg_side
        subs_file = SCEN / f"{s}_substituicoes.json"
        sides[s] = {"subs": json.loads(subs_file.read_text("utf8")) if subs_file.exists() else [], "calls": calls, "reference": reference, "fallback": [i for i, c in enumerate(raw) if c.get("@modulo") == "scenarios"],
                    "members": pl.read_parquet(SCEN / f"{s}_membros.parquet"), "audit": pl.read_parquet(SCEN / f"{s}_auditoria.parquet"),
                    "sens": pl.read_parquet(folder / "sensibilidade.parquet"), "cfg": read_json(folder / "config_used.json"), "main": main, "extra": extra}
    base_cfg = sides["b"]["cfg"]
    listed = list(base_cfg.get("sensitivity_scenarios") or [])
    listed += auto_scenarios(base_cfg, {lab for lab, _ in listed})
    listed += quality_scenarios(base_cfg, {lab for lab, _ in listed})
    patches = {}
    for lab, patch in listed:
        patches.setdefault(lab, patch)
    fallback = {f"demonstracao_anterior_{rule}": i for i, rule in enumerate((base_cfg.get("statement_fallback") or {}).get("scenarios") or [])}
    minimum = base_cfg.get("minimum_observation_scenarios") or {}
    common = minimum.get("common_set")
    extra_labels = set(sides["b"]["extra"]["scenario"].unique().to_list()) | set(sides["a"]["extra"]["scenario"].unique().to_list())
    by_key = proof_cells()
    layers = own_layer_causes() if own_mode else None
    main_moved = main_proofs.filter(pl.col("direcao").is_in(["nova", "retirada"]))
    complete = complete_flip_proofs(base_cfg, map_, common, by_key, names, docs) if common else None
    rows, exceptions, own_controls = [], {}, []
    sa, sb = (sides[s]["sens"] for s in ("a", "b"))
    for r in sa.join(sb, on="scenario", suffix="@b").iter_rows(named=True):
        lab = r["scenario"]
        moved_fields = {c: [r[c], r[c + "@b"]] for c in sa.columns if c != "scenario" and c + "@b" in r and str(r[c]) != str(r[c + "@b"])}
        if not moved_fields or lab == "main":
            continue
        out = {"scenario": lab, "mudou": json.dumps(moved_fields, default=str, ensure_ascii=False)}
        member, found, kind, proofs = {}, {}, None, None
        if lab in patches or lab in fallback:
            kind = "prepare_frame"
            for s in ("a", "b"):
                if lab in patches:
                    want = canonical({**json.loads(sides[s]["reference"]), **patches[lab]})
                    idx = [i for i, c in enumerate(sides[s]["calls"]) if c == want]
                    found[s] = idx[-1] if idx else None
                else:  # as chamadas de statement_fallback_rows (scenarios.py), na ordem de statement_fallback.scenarios
                    fb = sides[s]["fallback"]
                    found[s] = fb[fallback[lab]] if len(fb) == len(fallback) else None
                member[s] = sides[s]["members"].filter(pl.col("chamada") == found[s]).select(KEY) if found[s] is not None else None
            if found["a"] is None or found["b"] is None:
                rows.append(out | {"tipo": kind, "chamada_a": found["a"], "chamada_b": found["b"], "saem": None, "entram": None, "provadas": None, "provada": False,
                                   "motivo": "sem prova: a chamada do cenário não foi achada"})
                continue
            frames = []
            for s in ("a", "b"):
                aud = sides[s]["audit"].filter(pl.col("chamada") == found[s]).drop("chamada")
                frames.append(aud.join(member[s].with_columns(pl.lit(True).alias("incluida")), on=KEY, how="left").with_columns(pl.col("incluida").fill_null(False)))
            scen_cfg = {**base_cfg, **patches.get(lab, {})}
            extra_fields_ok = True
            if lab in fallback:  # os campos de statement_fallback_rows além de observations: rows_with_fallback e substituted_rows
                for s, side_r in (("a", ""), ("b", "@b")):
                    used = frames["ab".index(s)].filter(pl.col("incluida"))["statement_fallback_used"].cast(pl.Boolean).sum() \
                        if "statement_fallback_used" in frames["ab".index(s)].columns else None
                    subs = sides[s]["subs"][fallback[lab]]["substituted_rows"] if len(sides[s]["subs"]) == len(fallback) else None
                    extra_fields_ok &= used == r.get("rows_with_fallback" + side_r) and subs == r.get("substituted_rows" + side_r)
            if own_mode:  # primeira passada sem maturação; a maturação se prova pela recontagem e pelas mudanças de elegibilidade puras dessa passada
                first = prove(scen_cfg, map_, frames[0], frames[1], by_key, names, accept, own=own_context(scen_cfg, layers, by_key, names, {}), docs=docs)
                maturity, mat_info = maturity_proof(scen_cfg, frames, first)
                own = own_context(scen_cfg, layers, by_key, names, maturity)
                proofs = prove(scen_cfg, map_, frames[0], frames[1], by_key, names, accept, own=own, docs=docs)
                extra_fields_ok &= all(mat_info["recontagem_igual"].values())
                uses_maturity = proofs.filter(pl.col("provada") & pl.col("provas_de_motivo_proprio").fill_null("").str.contains("insufficient_prior_history:")).height
                mat_info["usa_maturacao"] = uses_maturity
                if uses_maturity and mat_info["pool_mudado_sem_prova"]:  # 2ª revisão (item 4)
                    extra_fields_ok = False
                # controles negativos do caminho novo: sem as causas das camadas e sem a maturação, nenhuma linha que usou motivo próprio continua provada
                used = proofs.filter(pl.col("provas_de_motivo_proprio").is_not_null() & pl.col("provada")).select(KEY)
                if used.height:
                    bare = own_context(scen_cfg, {"marcas": {}, "escopo": {}, "recalculo": {}}, {}, (names[0], names[1], {}), {})
                    bare["fontes"] = {}
                    neg = prove(scen_cfg, map_, frames[0], frames[1], by_key, names, accept, own=bare).join(used, on=KEY, how="semi")
                    swaps = swapped_controls(scen_cfg, map_, frames, by_key, names, accept, layers, maturity, proofs, docs)
                    alien = docs.alheias() if docs else None  # a demonstração de outra companhia não prova o motivo desta
                    by_statement = proofs.filter(pl.col("provada") & pl.col("provas_de_motivo_proprio").fill_null("").str.contains(":demonstracao:")).select(KEY)
                    wrong = prove(scen_cfg, map_, frames[0], frames[1], by_key, names, accept, own=own, docs=alien).join(by_statement, on=KEY, how="semi")
                    own_controls.append({"scenario": lab, "com_motivo_proprio": used.height, "pela_demonstracao": by_statement.height,
                                         "provadas_com_documento_alheio": int(wrong["provada"].sum()), "provadas_sem_as_causas": int(neg["provada"].sum()),
                                         "marca_trocada_aplicaveis": swaps["marca"][0], "marca_trocada_ainda_provadas": swaps["marca"][1],
                                         "linha_trocada_aplicaveis": swaps["linha"][0], "linha_trocada_ainda_provadas": swaps["linha"][1],
                                         "maturacao": json.dumps(mat_info, ensure_ascii=False)})
            else:
                proofs = prove(scen_cfg, map_, frames[0], frames[1], by_key, names, accept, docs=docs)
            moved = proofs.filter(pl.col("direcao").is_in(["nova", "retirada"])).select(*KEY, "direcao", "provada")
        elif lab.startswith("minimo_") or lab in extra_labels:
            kind = "derivado_da_main"
            extra_fields_ok = True
            for s in ("a", "b"):
                m = sides[s]["main"]
                if lab.startswith("minimo_"):
                    k = int(lab.split("_")[1])
                    if lab.endswith("_comum"):
                        member[s] = m.filter(pl.col(f"complete_{common}").cast(pl.Boolean) & (pl.col("company_rows_common") >= k)).select(KEY)
                    else:
                        member[s] = m.filter(pl.col("company_rows_main") >= k).select(KEY)
                else:
                    added = sides[s]["extra"].filter(pl.col("scenario") == lab)
                    replaced = "replaces_main_row" in added.columns and bool(added["replaces_main_row"].fill_null(False).any())
                    member[s] = m.select(KEY) if replaced else pl.concat([m.select(KEY), added.select(KEY)])
            ma, mb = (sides[s]["main"].select(KEY) for s in ("a", "b"))
            out_rows = member["a"].join(member["b"], on=KEY, how="anti").with_columns(pl.lit("retirada").alias("direcao"))
            in_rows = member["b"].join(member["a"], on=KEY, how="anti").with_columns(pl.lit("nova").alias("direcao"))
            cand = pl.concat([out_rows, in_rows])
            proven_main = main_moved.filter(pl.col("provada")).select(*KEY, "direcao").with_columns(pl.lit(True).alias("@main"))
            cand = cand.join(proven_main, on=[*KEY, "direcao"], how="left")
            if lab.startswith("minimo_"):  # a contagem ex post da companhia atravessa o limite: a companhia tem mudança provada no conjunto contado
                if lab.endswith("_comum"):
                    ca, cb = (sides[s]["main"].filter(pl.col(f"complete_{common}").cast(pl.Boolean)).select(KEY) for s in ("a", "b"))
                    changed = pl.concat([ca.join(cb, on=KEY, how="anti"), cb.join(ca, on=KEY, how="anti")])
                    ok_keys = pl.concat([proven_main.select(KEY), complete.filter(pl.col("provada")).select(KEY)]).unique()
                else:
                    changed = pl.concat([ma.join(mb, on=KEY, how="anti"), mb.join(ma, on=KEY, how="anti")])
                    ok_keys = proven_main.select(KEY)
                unproven_changes = changed.join(ok_keys, on=KEY, how="anti")
                companies = changed.join(ok_keys, on=KEY, how="semi").select("company_id").unique().with_columns(pl.lit(True).alias("@cia"))
                bad_cos = set(unproven_changes["company_id"].to_list())
                cand = cand.join(companies, on="company_id", how="left").with_columns(
                    ((pl.col("@main").fill_null(False) | pl.col("@cia").fill_null(False)) & ~pl.col("company_id").is_in(sorted(bad_cos))).alias("provada"))
                if lab.endswith("_comum"):  # uma linha que muda de complete_ sem sair da main precisa da prova do complete_
                    cand = cand.join(complete.filter(pl.col("provada")).select(KEY).with_columns(pl.lit(True).alias("@comp")), on=KEY, how="left").with_columns(
                        (pl.col("provada") | (pl.col("@comp").fill_null(False) & ~pl.col("company_id").is_in(sorted(bad_cos)))).alias("provada"))
            else:
                cand = cand.with_columns(pl.col("@main").fill_null(False).alias("provada"))
            moved = cand.select(*KEY, "direcao", "provada")
            proofs = moved
        else:
            rows.append(out | {"tipo": None, "chamada_a": None, "chamada_b": None, "saem": None, "entram": None, "provadas": None, "provada": False,
                               "motivo": "sem prova: cenário sem regra de recontagem"})
            continue
        counts_ok = member["a"].height == r["observations"] and member["b"].height == r["observations@b"] and (extra_fields_ok if kind == "prepare_frame" else True)
        out_rows = member["a"].join(member["b"], on=KEY, how="anti")
        in_rows = member["b"].join(member["a"], on=KEY, how="anti")
        exact = (moved.filter(pl.col("direcao") == "retirada").select(KEY).sort(KEY).equals(out_rows.sort(KEY))
                 and moved.filter(pl.col("direcao") == "nova").select(KEY).sort(KEY).equals(in_rows.sort(KEY)))
        ok = counts_ok and exact and bool(moved["provada"].all() if moved.height else True)
        loose = moved.filter(~pl.col("provada"))
        rows.append(out | {"tipo": kind, "chamada_a": found.get("a"), "chamada_b": found.get("b"), "saem": out_rows.height, "entram": in_rows.height,
                           "provadas": int(moved["provada"].sum()), "provada": ok,
                           "motivo": (f"propagacao:{RULE_ID}: recontado ({kind}); B = A - {out_rows.height} + {in_rows.height} linhas, todas provadas"
                                      if ok else f"sem prova: contagem {counts_ok}, conjunto exato {exact}, sem prova {loose.select(KEY).head(5).rows()}")})
        if ok:
            exceptions[lab] = rows[-1]["motivo"]
        if loose.height:
            sem = proofs.join(loose.select(KEY), on=KEY, how="semi") if proofs is not None and "motivos_que_decidem" in proofs.columns else loose
            write(sem.with_columns(pl.lit(lab).alias("scenario")), f"cenario_sem_prova_{lab}.csv")
        if own_mode and proofs is not None and "provas_de_motivo_proprio" in proofs.columns:
            used = proofs.filter(pl.col("provas_de_motivo_proprio").is_not_null())
            if used.height:
                write(used.with_columns(pl.lit(lab).alias("scenario")), f"cenario_motivo_proprio_{lab}.csv")
    schema = {"scenario": pl.String, "mudou": pl.String, "tipo": pl.String, "chamada_a": pl.Int64, "chamada_b": pl.Int64, "saem": pl.Int64, "entram": pl.Int64,
              "provadas": pl.Int64, "provada": pl.Boolean, "motivo": pl.String}
    controls = pl.DataFrame(own_controls, schema={"scenario": pl.String, "com_motivo_proprio": pl.Int64, "pela_demonstracao": pl.Int64,
                                                  "provadas_com_documento_alheio": pl.Int64, "provadas_sem_as_causas": pl.Int64,
                                                  "marca_trocada_aplicaveis": pl.Int64, "marca_trocada_ainda_provadas": pl.Int64,
                                                  "linha_trocada_aplicaveis": pl.Int64, "linha_trocada_ainda_provadas": pl.Int64, "maturacao": pl.String})
    return pl.DataFrame(rows, schema=schema), exceptions, (complete if complete is not None else pl.DataFrame()), controls


def lock_config(m, cfg: dict, map_: dict, causes_: list, rows: list, winsor_exceptions: list, scenario_exceptions: dict, removed: list, removed_dict: list,
                added: list = (), added_dict: list = (), altered_dict: list = ()) -> dict:
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date",
                                                                                "where": "formation_eligible", "predecessors": cfg["maturity_predecessors"]}}}
    return {"labels": dict(LOCK_LABELS), "a": str(OLD_BASE), "b": str(B), "output": str(OUT / "mestra"),
            "table": {"file": "base_principal.parquet", "key": KEY}, "tolerance": m.TOLERANCE, "declared_columns": {"added": list(added), "removed": removed, "type_changes": {}},
            "column_map": {k: v for k, v in map_.items() if k not in removed}, "causes": causes_, "row_causes": rows,
            "winsorization": {"suffixes": SUFFIXES, "date_column": "signal_date", "source_date_column": "formation_date", "max_relative_change": 0.10,
                              "exceptions": winsor_exceptions},
            "history": history, "dictionary": {"file": "dicionario.parquet", "altered": list(altered_dict), "added": list(added_dict), "removed": removed_dict},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": m.SCENARIO_TOLERANCE, "exceptions": scenario_exceptions, "added": [],
                          "removed": []}}


def numeric_value_change() -> pl.Expr:
    return ((pl.col("mudanca") == "valor_valor") & pl.col("variacao_relativa").is_not_null()).fill_null(False)


def within_noise() -> pl.Expr:
    relative = pl.col("variacao_relativa").cast(pl.Float64, strict=False)
    absolute = (pl.col("valor_b").cast(pl.Float64, strict=False) - pl.col("valor_a").cast(pl.Float64, strict=False)).abs()
    return numeric_value_change() & ((relative <= NOISE_LIMIT["relative"]).fill_null(False) | (absolute <= NOISE_LIMIT["absolute"]).fill_null(False))


def cell_checks(table: pl.DataFrame, strong: pl.DataFrame) -> dict:
    """Ruído só valor -> valor no limite; metadado não muda número sem célula forte na linha; as marcas vivas (capitalizacao_viva_corrigida, curadoria_pendente) não mudam."""
    noise = table.filter((pl.col("causa") == NOISE) & ~within_noise())
    meta = (table.filter(pl.col("causa").str.ends_with("_metadado").fill_null(False) & numeric_value_change())
            .join(strong.with_columns(pl.lit(True).alias("@forte")), on=KEY, how="left").filter(~pl.col("@forte").fill_null(False)))
    live = table.filter(pl.col("coluna").is_in(LIVE_MARKS))
    return {"ruido_fora_do_limite": noise.select(*KEY, "coluna").head(20).rows(), "metadado_que_muda_numero": meta.select(*KEY, "coluna").head(20).rows(),
            "marcas_vivas_mudadas": live.select(*KEY, "coluna").head(20).rows(), "ok": not noise.height and not meta.height and not live.height}


def marks_match(frame: pl.DataFrame, layer: pl.DataFrame, name: str) -> dict:
    """As marcas (LIVE_MARKS e PLAN_MARKS) de uma tabela da base, linha a linha, iguais às da camada que a base leu."""
    columns = [c for c in (*LIVE_MARKS, *PLAN_MARKS) if c in frame.columns and c in layer.columns]
    f = frame.select(*KEY, *[pl.col(c).cast(pl.String).str.to_lowercase().is_in(list(TRUE)).alias(c) for c in columns])
    g = layer.select(*KEY, *[pl.col(c).str.to_lowercase().is_in(list(TRUE)).alias(c) for c in columns])
    j = f.join(g, on=KEY, how="left", suffix="@camada")
    wrong = {c: j.filter(pl.col(c).ne_missing(pl.col(c + "@camada").fill_null(False))).height for c in columns}
    return {"tabela": name, "colunas": columns, "diferentes": {k: v for k, v in wrong.items() if v}, "ok": not any(wrong.values())}


def audited_rows(m, map_: dict, extras: dict, proven: pl.DataFrame, removed: list, added: list = (), sample: pl.DataFrame = None, prior: dict = None) -> dict:
    """observacoes_auditadas de A contra B, célula a célula: só as colunas declaradas saem, nenhuma linha só num lado, e cada célula diferente com causa: a coluna (ou a
    variável de uma cópia winsorizada) lê, pelo column_map, uma origem com causa na mesma linha (por linha) ou na mesma demonstração; ou é cópia winsorizada de limite
    provado na data. Ruído só valor -> valor no limite; metadado só sem mudança numérica, salvo com causa forte na linha."""
    a, b = (m.day(pl.read_parquet(p / "observacoes_auditadas.parquet")) for p in (OLD_BASE, B))
    gone = sorted(set(a.columns) - set(b.columns))
    schema = {"so_a": gone, "so_b": sorted(set(b.columns) - set(a.columns)), "declaradas": [c for c in dict.fromkeys([*removed, *FORMATION_DROPPED]) if c in a.columns]}
    only = pl.concat([b.join(a, on=KEY, how="anti").select(KEY), a.join(b, on=KEY, how="anti").select(KEY)])
    columns = [c for c in a.columns if c in b.columns and c not in KEY]
    date = "signal_date" if "signal_date" in b.columns else "formation_date"
    ref = "reference_date"
    j = a.rename({c: c + "@a" for c in columns}).join(b.rename({c: c + "@b" for c in columns}), on=KEY, how="inner")
    frames = [j.filter(_differs(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c], m.TOLERANCE)).select(
        *KEY, pl.col(date + "@b").cast(pl.String).str.slice(0, 10).alias("signal_date"), pl.col(ref + "@b").cast(pl.String).str.slice(0, 10).alias("reference_date"),
        pl.lit(c).alias("coluna"), _text(pl.col(c + "@a"), a.schema[c]).alias("valor_a"), _text(pl.col(c + "@b"), b.schema[c]).alias("valor_b")) for c in columns]
    empty = {**{k: pl.String for k in KEY}, "signal_date": pl.String, "reference_date": pl.String, "coluna": pl.String, "valor_a": pl.String, "valor_b": pl.String}
    cells = pl.concat([f.cast(empty) for f in frames]) if frames else pl.DataFrame(schema=empty)
    origins = pl.DataFrame([(c, s) for c in cells["coluna"].unique().to_list() for s in {c, winsor_variable(c), *(map_.get(c) or []), *(map_.get(winsor_variable(c)) or [])}],
                           schema=["coluna", "@origem"], orient="row") if cells.height else pl.DataFrame(schema={"coluna": pl.String, "@origem": pl.String})
    by_row = cells.join(origins, on="coluna").join(extras["por_linha"], on=[*KEY, "@origem"], how="inner").select(*KEY, "coluna", "tipo")
    by_statement = cells.join(origins, on="coluna").join(extras["por_demonstracao"], on=[*PK, "@origem"], how="inner").select(*KEY, "coluna", "tipo")
    kinds = pl.concat([by_row, by_statement]).group_by(*KEY, "coluna").agg(pl.col("tipo").unique())
    limits = (proven.select("variable", "signal_date").unique().with_columns(pl.lit(True).alias("@limite")) if proven.height
              else pl.DataFrame(schema={"variable": pl.String, "signal_date": pl.String, "@limite": pl.Boolean}))
    num = lambda c: pl.col(c).cast(pl.Float64, strict=False)
    numeric = num("valor_a").is_not_null() & num("valor_b").is_not_null()
    small = numeric & (((num("valor_b") - num("valor_a")).abs() <= NOISE_LIMIT["absolute"])
                       | ((num("valor_b") - num("valor_a")).abs() <= NOISE_LIMIT["relative"] * pl.max_horizontal(num("valor_a").abs(), num("valor_b").abs())))
    cells = (cells.join(kinds, on=[*KEY, "coluna"], how="left")
             .with_columns(pl.col("coluna").map_elements(winsor_variable, return_dtype=pl.String).alias("variable"))
             .join(limits, on=["variable", "signal_date"], how="left"))
    has = lambda k: pl.col("tipo").list.contains(k).fill_null(False)
    copy = (pl.col("variable") != pl.col("coluna")) & pl.col("@limite").fill_null(False)
    rows_ok = (sample.filter(pl.col("provada")).select(KEY).unique().with_columns(pl.lit(True).alias("@linha_provada")) if sample is not None and sample.height
               else pl.DataFrame(schema={**{k: pl.String for k in KEY}, "@linha_provada": pl.Boolean}))
    recounted = (prior["_mudadas"].with_columns(pl.lit(True).alias("@recontada")) if prior and prior.get("ok")
                 else pl.DataFrame(schema={**{k: pl.String for k in KEY}, "@recontada": pl.Boolean}))
    cells = cells.join(rows_ok, on=KEY, how="left").join(recounted, on=KEY, how="left")
    eligibility = pl.col("coluna").is_in(list(ELIGIBILITY_COLUMNS)) & pl.col("@linha_provada").fill_null(False)
    prior_ok = (pl.col("coluna") == "prior_eligible_formations") & pl.col("@recontada").fill_null(False)
    cause = (pl.when(has("forte")).then(pl.lit("forte")).when(has("metadado") & ~numeric).then(pl.lit("metadado")).when(has("ruido") & small).then(pl.lit("ruido"))
             .when(copy).then(pl.lit("propagacao")).when(eligibility).then(pl.lit("elegibilidade_provada")).when(prior_ok).then(pl.lit("recontagem"))
             .otherwise(pl.lit(None, pl.String)))
    cells = cells.with_columns(cause.alias("causa"))
    loose = cells.filter(pl.col("causa").is_null())
    write(cells.select(*KEY, "signal_date", "coluna", "valor_a", "valor_b", pl.col("causa").fill_null("sem_causa")), "observacoes_auditadas_celulas.csv")
    # uma linha só num lado: a mesma regra da trava-mestra (linha_base_nova/retirada) vale aqui, pela linha com célula forte
    strong_keys = extras["por_linha"].filter(pl.col("tipo") == "forte").select(KEY).unique()
    schema["novas_declaradas"] = sorted(added)
    loose_rows = only.join(strong_keys, on=KEY, how="anti") if only.height else only
    ok = loose.height == 0 and loose_rows.height == 0 and sorted(schema["so_a"]) == sorted(schema["declaradas"]) and set(schema["so_b"]) <= set(added)
    return {"linhas_so_num_lado": only.height, "linhas_so_num_lado_sem_causa": loose_rows.height, "colunas_comparadas": len(columns), "celulas": cells.height,
            "por_causa": dict(sorted(cells.group_by(pl.col("causa").fill_null("sem_causa")).len().iter_rows())),
            "exemplos_sem_causa": loose.select(*KEY, "coluna", "valor_a", "valor_b").head(30).rows(), "esquema": schema, "ok": ok}


def new_columns_copied(columns: list) -> dict:
    """{coluna nova preenchida em observacoes_auditadas: os valores são, linha a linha, os da formação B}. A formação já teve a coluna aceita (comparar_formacao: coberta
    por regra do recibo e igual ao painel); uma coluna que a formação não tem reprova."""
    if not columns:
        return {}
    path = _C.FORMATION / "B/resultado/painel_formacao.parquet"
    there = [c for c in columns if c in pl.read_parquet_schema(path)]
    day_ = pl.col("formation_date").cast(pl.String).str.slice(0, 10)
    a, b = (pl.read_parquet(p, columns=[*KEY, *there]).with_columns(day_) for p in (B / "observacoes_auditadas.parquet", path))
    j = a.join(b, on=KEY, how="left", suffix="@formacao")
    return {c: c in there and j.filter(pl.col(c).ne_missing(pl.col(c + "@formacao"))).height == 0 for c in columns}


def program_texts(removed: list) -> list:
    """As variáveis cujo texto no dicionário mudou e é, em B, o do programa (preparation.dictionary.NEW_DICTIONARY): a mudança é do texto, não do dado. Uma mudança que
    não seja a do programa fica sem declaração, e a trava-mestra a reprova."""
    from marketdata.services.preparation.dictionary import NEW_DICTIONARY

    a, b = (pl.read_parquet(p / "dicionario.parquet") for p in (OLD_BASE, B))
    fields = [c for c in ("definition", "unit", "limitation") if c in a.columns and c in b.columns]
    others = [c for c in a.columns if c in b.columns and c not in ("variable", *fields)]
    out = []
    for r in a.join(b, on="variable", suffix="@b").iter_rows(named=True):
        text = NEW_DICTIONARY.get(r["variable"])
        if r["variable"] in removed or not text or all(r[c] == r[c + "@b"] for c in [*fields, *others]):
            continue
        if all(r[c] == r[c + "@b"] for c in others) and all(r[c + "@b"] == dict(zip(("definition", "unit", "limitation"), text))[c] for c in fields):
            out.append(r["variable"])
    return sorted(out)


def gretl_check(cfg: dict, removed: list, added: list = (), rows_ok: bool = True) -> dict:
    files = {s: f / "base_gretl.parquet" for s, f in (("a", OLD_BASE), ("b", B))}
    if not all(p.exists() for p in files.values()):
        return {"ok": not any(p.exists() for p in files.values()), "nota": "base_gretl.parquet ausente"}
    from marketdata.services.preparation.dictionary import GRETL_NAMES

    aliases = (cfg.get("gretl_export") or {}).get("columns") or {}
    names = [aliases.get(c) or GRETL_NAMES.get(c, c) for c in removed]
    new_names = [aliases.get(c) or GRETL_NAMES.get(c, c) for c in added]
    a, b = (pl.read_parquet_schema(p) for p in files.values())
    out = gretl_changed(list(a), list(b), names, new_names)
    rows = [pl.scan_parquet(p).select(pl.len()).collect().item() for p in files.values()]
    out |= {"linhas": rows, "ok": out["ok"] and (rows[0] == rows[1] or rows_ok)}
    return out


def origin_proof(formation_sha: str) -> dict:
    norm = lambda s: str(s).replace("\\", "/").casefold()
    inputs = read_json(B / "manifest.json")["inputs"]
    used = read_json(B / "config_used.json")
    fb = {key(k): v for k, v in read_json(Path(used["inputs"]["panel"]).parents[0] / "manifest.json")["inputs"].items()}
    find = lookup
    stale = sorted({s for s in [*strings(used["inputs"]), *inputs] if any(t in norm(s) for t in STALE)})
    codes = {k: read_json(p / "manifest.json").get("code_sha256") for k, p in (("A", OLD_BASE), ("B", B))}
    out = {"formacao_B": find(inputs, used["inputs"]["panel"]) == formation_sha, "painel_de_escala": find(inputs, used["inputs"]["scale_panel"]) == sha(PANEL),
           "documentos": find(inputs, used["inputs"]["documents"]) == sha(DOCUMENTS),
           f"formacao_leu_o_painel_da_{LABEL}": [v for k, v in fb.items() if k.endswith("/painel_fundamentos.parquet")] == [sha(PANEL)],
           "camadas": {k: find(inputs, used["inputs"][k]) == sha(used["inputs"][k]) and norm(LAYERS) in norm(used["inputs"][k])
                       for k in ("lineage", "scope_equivalence", "row_flags")},
           "cadeia_antiga_citada": stale, "codigo": codes, "codigo_mudou": codes["A"] != codes["B"]}
    # o rótulo da rodada vem da configuração (o script da rodada5 tinha "rodada5" escrito aqui; o mundo sintético do CI achou)
    out["ok"] = (out["formacao_B"] and out["painel_de_escala"] and out["documentos"] and out[f"formacao_leu_o_painel_da_{LABEL}"] and all(out["camadas"].values())
                 and not stale)
    return out


def evidence_chain(own_mode: bool) -> dict:
    """A cadeia de evidência da trava (2ª revisão independente, item 3): o sha256 das capturas dos cenários e das provas por recálculo, e a identidade dos dois scripts
    que as fizeram, conferida contra o arquivo atual. Falta de qualquer uma reprova."""
    files = {f"cenarios/{p}": SCEN / p for s in ("a", "b") for p in (f"{s}.json", f"{s}_chamadas.json", f"{s}_membros.parquet", f"{s}_auditoria.parquet",
                                                                     f"{s}_substituicoes.json")}
    files |= {"recalculo_marcas/provas.csv": RECALC / "provas.csv", "recalculo_marcas/resumo.json": RECALC / "resumo.json"}
    missing = sorted(k for k, p in files.items() if not p.exists())
    out = {"sha256": {k: sha(p) for k, p in files.items() if p.exists()}, "faltam": missing}
    scripts = {"recontar_cenarios.py": sha(module("recontar_cenarios")), "recalcular_marcas.py": sha(module("recalcular_marcas"))}
    recorded = {s: (read_json(SCEN / f"{s}.json").get("script") or {}).get("sha256") if (SCEN / f"{s}.json").exists() else None for s in ("a", "b")}
    recalc = (read_json(RECALC / "resumo.json").get("script") or {}).get("sha256") if (RECALC / "resumo.json").exists() else None
    out["scripts"] = {"atuais": scripts, "captura_a": recorded["a"], "captura_b": recorded["b"], "recalculo": recalc}
    out["ok"] = (not missing and recorded["a"] == recorded["b"] == scripts["recontar_cenarios.py"]
                 and (recalc == scripts["recalcular_marcas.py"] or not own_mode)
                 and (not (RECALC / "resumo.json").exists() or read_json(RECALC / "resumo.json").get("provas_csv_sha256") == sha(RECALC / "provas.csv")))
    return out


def decided(c) -> dict:
    """A variante que a configuração decidiu (``trava``), como a trava a grava em ``variante`` e a cópia a exige."""
    keys = c.raw["trava"]
    variant, own, trail = keys["so_elegibilidade"], keys["motivos_proprios"], keys["nome_pela_trilha"]
    return {"nome": f"{variant}_{'com' if own else 'sem'}_motivos_proprios" + ("" if trail else "_sem_trilha"), "aceita": VARIANTS.get(variant),
            "motivos_proprios": own, "nome_pela_trilha": trail}


def main(c, variante: str = None, motivos_proprios: bool = None, nome_pela_trilha: bool = None):
    """As três chaves vêm de ``trava`` na configuração da cadeia (as decididas); os argumentos só servem às variantes de controle."""
    global OUT, CAUSES
    _bind(c)
    keys = c.raw["trava"]
    # primeira chave: a linha que muda só de elegibilidade da formação é aceita ou não (rodada5: "aceitar", decisão de Heitor, 12/12/2026 13:49 UTC: a regra vale
    # para linha que só muda de elegibilidade da formação, com a mesma prova)
    variant = variante or keys["so_elegibilidade"]
    if variant not in VARIANTS:
        raise SystemExit(f"variante desconhecida: {variant} (use {sorted(VARIANTS)})")
    accept = VARIANTS[variant]
    # segunda chave: os motivos próprios dos cenários (marcas de exclusão e maturação), com prova (rodada5: "com", decisão de Heitor, 12/12/2026 13:49 UTC)
    own_mode = keys["motivos_proprios"] if motivos_proprios is None else motivos_proprios
    # terceira chave: o nome de regra pela marca na trilha quando só os avisos da célula mudaram (rodada5: "com_trilha", decisão de Heitor, 12/12/2026 15:23 UTC:
    # "Aceitar, na célula exata"); "sem_trilha" fica como controle e grava com o sufixo _sem_trilha
    trail_mode = keys["nome_pela_trilha"] if nome_pela_trilha is None else nome_pela_trilha
    global TRAIL_NAMES
    TRAIL_NAMES = trail_mode
    variant = f"{variant}_{'com' if own_mode else 'sem'}_motivos_proprios" + ("" if trail_mode else "_sem_trilha")
    # 2ª revisão independente (item 6): a rodada final grava numa pasta nova (_r2), sem sobras das rodadas anteriores
    OUT = B_O / f"trava_{variant}{keys.get('sufixo_da_pasta', '')}"  # rodada5: _r3 (3ª revisão: pasta nova; as anteriores ficam como histórico)
    CAUSES = OUT / "causas"
    summary = B_O / f"trava_{variant}.json"
    guard_published()
    formation = approved_formation()
    base_config = approved_base_config()
    assert_writable(OUT, summary)
    summary.unlink(missing_ok=True)
    CAUSES.mkdir(parents=True, exist_ok=True)
    (OUT / "mestra").mkdir(exist_ok=True)
    for p in [*CAUSES.glob("*.csv"), OUT / "configuracao.json"]:
        p.unlink(missing_ok=True)
    m = BLOCO8
    cfg = read_json(B / "config_used.json")
    old_cfg = read_json(OLD_BASE / "config_used.json")
    other = sorted(k for k in set(cfg) | set(old_cfg) if k not in ("inputs", "output", "flattened_from") and cfg.get(k) != old_cfg.get(k))
    if other:
        raise SystemExit(f"a configuração usada mudou além dos insumos e da saída: {other}")
    columns_a = list(pl.read_parquet_schema(OLD_BASE / "base_principal.parquet"))
    columns = list(pl.read_parquet_schema(B / "base_principal.parquet"))
    removed = [c for c in FORMATION_DROPPED if c in columns_a]
    painel = approved("conferencia_painel.json", modules(*CELLS_IDENTITY))
    allowed_new = {c for n in painel["colunas_novas"] for c in (n, f"v10d_{n}")}
    added = [c for c in columns if c not in columns_a and c in allowed_new]
    dictionary = pl.read_parquet(OLD_BASE / "dicionario.parquet", columns=["variable"])["variable"].to_list()
    dictionary_b = pl.read_parquet(B / "dicionario.parquet", columns=["variable"])["variable"].to_list()
    # A preparação põe no dicionário toda entrada de cfg["dictionary"], exista a coluna ou não (a da v17 tem v10d_ticker). Então a linha de v10d_ticker pode ficar no
    # dicionário de B sem a coluna: ela é declarada retirada só se saiu, e a sobra fica registrada em trava.json (dicionario_sem_coluna).
    removed_dict = [c for c in FORMATION_DROPPED if c in dictionary and c not in dictionary_b]
    added_dict = [c for c in dictionary_b if c not in dictionary and c in allowed_new]
    stale_dict = [c for c in FORMATION_DROPPED if c in dictionary_b and c not in columns]
    map_ = column_map(m, cfg, columns)
    causes_, extras = with_added_corrections(m, *causes(m))
    base = m.day(pl.read_parquet(B / "base_principal.parquet", columns=[*KEY, "reference_date", "signal_date"]))
    strong = strong_rows(extras, base)
    names = rule_names()
    frames = audit_frames(cfg)
    docs = document_proofs(cfg, map_, names)
    sample_rows = sample_proofs(cfg, map_, names, frames, accept_eligibility_only=accept, docs=docs)
    sample_rows.write_csv(CAUSES / "linhas_amostra_provas.csv")
    exact = exact_moves(sample_rows)
    negative = negative_controls(cfg, map_, names, frames, sample_rows, accept, docs)
    proven_rows = sample_rows.filter(pl.col("provada")).select(KEY)
    # a população da winsorização é a das linhas elegíveis em A e em B: a causa forte vale nas linhas das duas bases, e a linha que mudou de elegibilidade com prova
    audited = pl.concat([m.day(pl.read_parquet(f / "observacoes_auditadas.parquet", columns=[*KEY, "reference_date"])) for f in (OLD_BASE, B)]).unique()
    caused = {tuple(r) for r in pl.concat([strong_rows(extras, audited), proven_rows]).unique().iter_rows()}
    proofs, winsor_exceptions = limit_proofs(cfg, caused)
    proofs.write_csv(CAUSES / "propagacao_limites.csv")
    origins = set(extras["por_linha"].filter(pl.col("tipo") == "forte")["@origem"].to_list()) | set(
        extras["por_demonstracao"].filter(pl.col("tipo") == "forte")["@origem"].to_list())
    main_scen, main_exceptions = scenario_proofs(cfg, map_, origins, pl.concat([strong, proven_rows]).unique(), sample_rows)
    main_scen = main_scen.filter(pl.col("scenario") == "main")
    others, scenario_exceptions, complete, own_controls = scenario_recount(cfg, map_, names, accept, sample_rows, own_mode, docs)
    own_controls.write_csv(CAUSES / "controles_motivos_proprios.csv")
    if complete.height:
        complete.write_csv(CAUSES / "complete_comum_provas.csv")
    scenario_exceptions |= {k: v for k, v in main_exceptions.items() if k == "main"}
    others.write_csv(CAUSES / "propagacao_cenarios.csv")
    main_scen.write_csv(CAUSES / "propagacao_cenario_main.csv")
    scen = pl.concat([main_scen.select("scenario", "provada", "motivo"), others.select("scenario", "provada", "motivo")])
    rows, row_info = row_causes(m, map_, sample_columns(cfg, columns), extras)
    for direction in ("nova", "retirada"):
        part = sample_rows.filter(pl.col("provada") & (pl.col("direcao") == direction)).select(*KEY, pl.col("celulas_que_decidem").alias("coluna_origem"))
        rows.append({"name": f"linha_amostra_regra_{direction}", "direction": direction, "source": {"path": str(write(part, f"linhas_amostra_regra_{direction}.csv"))}})
    # a linha elegível só na formação (fora da main nos dois lados) que mudou de elegibilidade com prova muda a população dos limites daquela data: a trava-mestra
    # aceita o limite com causa na data só por uma causa de chave (companhia, data de formação). Ela entra só nas variáveis cuja população é formation_eligible (as de
    # retorno usam a amostra principal, onde a linha não está). A causa admitiria na base_principal mudanças NA -> valor e de texto (delivery_lock: o limite 0 só pesa
    # em valor -> valor), por isso a trava confere que a chave não está na base_principal de A nem de B.
    flips = sample_rows.filter(pl.col("provada") & (pl.col("direcao") == "so_elegibilidade")).select(*KEY)
    # a causa de chave só vale fora da base_principal (A e B): nenhuma célula da tabela comparada cai nela
    flips_outside = flips.join(pl.concat([exact.pop("_ka"), exact.pop("_kb")]).unique(), on=KEY, how="anti").height == flips.height
    exact["causa_de_chave_fora_da_base_principal"] = flips_outside
    if flips.height:
        bounds = pl.read_parquet(B / "limites_winsorizacao.parquet", columns=["variable", "population"]).unique()
        winsor_vars = sorted(bounds.filter(pl.col("population") == "formation_eligible")["variable"].to_list())
        limit_origins = sorted({o for v in winsor_vars for o in (map_.get(v) or [])})
        causes_.append({"name": "elegibilidade_formacao_provada", "max_relative_change": 0.0,
                        "source": {"kind": "keys", "key": KEY, "path": str(write(flips, "elegibilidade_formacao_provada.csv")), "columns": limit_origins}})
    altered_dict = program_texts(removed_dict)
    lock = lock_config(m, cfg, map_, causes_, rows, winsor_exceptions, scenario_exceptions, removed, removed_dict, added, added_dict, altered_dict)
    path = OUT / "configuracao.json"
    write_json(path, lock)
    r = run(path)
    checks = {c["checagem"]: c for c in r["checagens"]}
    table = pl.read_csv(Path(lock["output"]) / "trava_mestra_celulas.csv", infer_schema_length=0)
    proven = proofs.filter(pl.col("provada")) if proofs.height else proofs
    layer = pl.read_csv(LAYERS / "marcas.csv", infer_schema_length=0)
    sample = {s: {"linhas": f.height, "companhias": f["company_id"].n_unique()}
              for s, f in (("a", pl.read_parquet(OLD_BASE / "base_principal.parquet", columns=KEY)), ("b", pl.read_parquet(B / "base_principal.parquet", columns=KEY)))}
    res = {"tudo_ok": r["tudo_ok"], "checagens": {k: v["situacao"] for k, v in checks.items()},
           "colunas_retiradas_declaradas": {"base_principal": removed, "dicionario": removed_dict, "dicionario_sem_coluna": stale_dict},
           "colunas_novas_declaradas": {"base_principal": added, "dicionario": added_dict},
           "textos_do_programa_no_dicionario": altered_dict,
           "linhas": {k: checks["linhas"].get(k) for k in ("novas", "retiradas", "sem_causa")}, "linhas_causas": row_info,
           "amostra_principal": sample | {"esperada": EXPECTED_SAMPLE, "a_igual_a_esperada": sample["a"] == EXPECTED_SAMPLE,
                                            "amostra_principal_mudou": sample["a"] != sample["b"]},
           "celulas_por_causa": dict(sorted(table.group_by(pl.col("causa").fill_null(pl.col("situacao"))).len().iter_rows())),
           "fora_das_causas": table.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"])).group_by("coluna", "situacao").len().sort("coluna").rows(),
           "causas_sem_celula": r.get("causas_sem_celula"), "depois_da_mestra": cell_checks(table, strong),
           "limites": {"mudados": proofs.height, "provados": proven.height, "sem_prova": proofs.filter(~pl.col("provada")).head(30).rows() if proofs.height else [],
                       "excecoes_passadas_a_mestra": winsor_exceptions},
           "cenarios": {"mudados": scen.height, "provados": len(scenario_exceptions), "sem_prova": scen.filter(~pl.col("provada")).rows()},
           "correcoes_v17_retiradas": extras["retiradas"], "correcoes_novas": extras.get("acrescentadas", 0), "linhas_da_base_com_causa_forte": strong.height,
           "configuracao_da_base": {"configuracao_sha256": base_config["configuracao_sha256"]}}
    res["marcas"] = {"base_principal": marks_match(m.day(pl.read_parquet(B / "base_principal.parquet")), layer, "base_principal"),
                     "observacoes_auditadas": marks_match(m.day(pl.read_parquet(B / "observacoes_auditadas.parquet")), layer, "observacoes_auditadas")}
    prior = prior_count_proof(cfg, sample_rows)
    # frame.py: v__internal_gap = (v__gap == "internal"); a coluna fica só em observacoes_auditadas, fora do column_map que a trava-mestra aceita
    audit_map = dict(map_)
    for v in (cfg.get("internal_gap_policy") or {}).get("variables", []):
        audit_map[f"{v}__internal_gap"] = list(dict.fromkeys([*(map_.get(f"{v}__internal_gap") or [f"{v}__internal_gap"]), f"{v}__gap"]))
    # observacoes_auditadas leva as colunas do painel que a base_principal não leva: a coluna nova do painel (provada em celulas_painel) pode aparecer só lá
    audit_added = sorted(set(added) | {c for c in pl.read_parquet_schema(B / "observacoes_auditadas.parquet") if c in allowed_new})
    res["observacoes_auditadas"] = audited_rows(m, audit_map, extras, proven, removed, audit_added, sample_rows, prior)
    res["contagem_formacoes_elegiveis_anteriores"] = {k: v for k, v in prior.items() if not k.startswith("_")}
    res["linhas_amostra"] = {"por_direcao": dict(sample_rows.group_by("direcao").len().iter_rows()), "provadas": int(sample_rows["provada"].sum()),
                             "sem_prova": sample_rows.filter(~pl.col("provada")).head(30).rows(),
                             "regras": dict(sample_rows.filter(pl.col("provada")).with_columns(pl.col("regras").fill_null("")).group_by("regras").len().iter_rows())}
    res["movimento_exato"] = exact
    res["controle_negativo"] = negative
    res["variante"] = {"nome": variant, "aceita_so_elegibilidade": accept, "motivos_proprios_dos_cenarios": own_mode,
                       "linhas_so_elegibilidade": sample_rows.filter(pl.col("direcao") == "so_elegibilidade").select(*KEY, "provada").rows()}
    res["nomes_das_regras"] = {"por_origem": dict(sample_rows.filter(pl.col("provada")).group_by(pl.col("origem_do_nome").fill_null("so_causa_do_release")).len()
                                                 .iter_rows()),
                               "sem_nome_de_regra": sample_rows.filter(pl.col("provada") & pl.col("regras").is_null()).select(KEY).rows()}
    new_cols = [c for c in audit_added if c in pl.read_parquet_schema(B / "observacoes_auditadas.parquet")]
    filled = {c: int(pl.read_parquet(B / "observacoes_auditadas.parquet", columns=[c])[c].is_not_null().sum()) for c in new_cols}
    copied = new_columns_copied([c for c, n in filled.items() if n])
    res["coluna_nova_em_observacoes"] = {"preenchidas": filled, "iguais_a_formacao": copied, "ok": all(copied.values())}
    res["gretl"] = gretl_check(cfg, removed, added, rows_ok=not (checks["linhas"].get("sem_causa") or 0) and bool(sample_rows["provada"].all()))
    res["origem"] = origin_proof(formation["sha256"]["painel_B"])
    res["controles_motivos_proprios"] = {"por_cenario": own_controls.rows(named=True),
                                         "ok": bool(((own_controls["provadas_sem_as_causas"] == 0) & (own_controls["provadas_com_documento_alheio"] == 0) & (own_controls["marca_trocada_ainda_provadas"] == 0)
                                                     & (own_controls["linha_trocada_ainda_provadas"] == 0)).all()) if own_controls.height else True}
    res["evidencia"] = evidence_chain(own_mode)
    res["pasta_saida"] = OUT.name
    res["variante"]["nome_pela_trilha"] = trail_mode
    res["cenarios_resumo"] = {"provados": int(scen["provada"].sum()), "sem_prova": scen.filter(~pl.col("provada"))["scenario"].to_list()}
    ok = res["controles_motivos_proprios"]["ok"] and res["evidencia"]["ok"] and not res["nomes_das_regras"]["sem_nome_de_regra"] and (r["tudo_ok"] and res["depois_da_mestra"]["ok"] and all(x["ok"] for x in res["marcas"].values()) and res["observacoes_auditadas"]["ok"] and res["gretl"]["ok"]
          and res["origem"]["ok"] and res["amostra_principal"]["a_igual_a_esperada"] and prior["ok"] and bool(sample_rows["provada"].all())
          and exact["ok"] and flips_outside and negative["ok"] and res["coluna_nova_em_observacoes"]["ok"] and (not proofs.height or bool(proofs["provada"].all())) and (not scen.height or bool(scen["provada"].all())))
    res["tudo_ok"] = ok
    res["sha256"] = {**{n: sha(B / n) for n in BASE_FILES}, "base.json": sha(RUN_BASE / "base.json")}
    res["sha256_causas"] = {p.name: sha(p) for p in sorted(CAUSES.glob("*.csv"))}
    res["release"] = BASE_LABEL
    res["identidade"] = identity(*modules(*IDENTITY))
    write_json(summary, res)
    print(json.dumps({k: res[k] for k in ("tudo_ok", "checagens", "amostra_principal", "celulas_por_causa")}, ensure_ascii=False, default=str)[:6000])
    if not ok:
        sys.exit(f"a base nova difere da {OLD_BASE.name} além do que o painel da {LABEL} explica ({summary.name}, {OUT.name}/mestra e {OUT.name}/causas)")

