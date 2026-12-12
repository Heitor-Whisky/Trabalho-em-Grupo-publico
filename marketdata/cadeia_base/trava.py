"""Etapa 9: a trava da base nova contra a base anterior, pela trava-mestra (marketdata/validation/delivery_lock.py). Cópia fiel de
data/audits/rodada5_base_20261212/trava.py, com o que ela carregava do Bloco 8 por caminho de arquivo (data/audits/bloco8_20261126/base/trava.py:
``cause``, ``day``, ``TOLERANCE``, ``SCENARIO_TOLERANCE`` e o ``column_map``, que vinha da v17) trazido para cá e para ``mapa_colunas``.

A = <base_anterior>, B = <staging>/base/resultado. Antes de tudo, B tem de ter lido a configuração e os insumos aprovados (base.approved_base_config).

Colunas: nenhuma sai, salvo as declaradas na configuração (colunas_retiradas_da_formacao). Entra só a coluna nova do painel que celulas_painel aceitou
(coberta por regra do recibo), declarada como nova; qualquer outra coluna nova ou retirada reprova.

Causas, na ordem em que a trava-mestra as tenta (a primeira que admite a célula dentro do limite fica com ela). Toda causa chega à coluna da base pelo
column_map (mapa_colunas.column_map):
- painel_regra e painel_documento_novo: as células da formação B que diferem da da base anterior, cópias fiéis de células do painel com causa no
  release (formacao/celulas_B.csv). Limite 2,0 relativo (não limita: são cópias provadas);
- camadas_linhagem, camadas_escopo (classe regra ou documento_novo) e camadas_marcas (classe herdada ou documento_novo), de camadas/diferencas_camadas.csv;
- correcoes_retiradas: as correções da v17 cuja célula do painel mudou (etapa 7);
- camadas_linhagem_metadado, camadas_escopo_metadado (metadado_da_regra e so_ordem): um metadado não muda valor; depois da trava-mestra, uma célula
  numérica valor -> valor com estas causas reprova, salvo se a linha tem célula forte;
- ruido (por último): limite 1e-8 relativo ou 1e-7 absoluto, só valor -> valor numérico.
Efeitos indiretos, cada um com prova (trava/causas): limite de winsorização que muda (quantis recalculados iguais aos gravados e população diferente
só em linhas com causa forte), cenário cuja contagem muda (não é main, lê coluna cuja origem mudou, dentro das linhas com causa) e linha nova ou
retirada de base_principal (só com célula forte numa coluna que decide a amostra). A amostra de A tem de ser a que a trava da base anterior aprovou
(amostra_principal_esperada); a de B pode mudar com prova, e o resumo mede a diferença (amostra_principal).
Depois da trava-mestra: as marcas de base_principal e observacoes_auditadas iguais às da camada; observacoes_auditadas célula a célula com causa; a
exportação do Gretl com as mesmas colunas (mais a nova declarada, se exportada) e linhas com causa; os manifests citam a formação, o painel e os
documentos aprovados.
Saídas: trava/ (configuração, trava/mestra, trava/causas) e trava.json (resumo, com os sha256 que a cópia confere).
"""
import json
import sys
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.cadeia_base.base import approved_base_config
from marketdata.cadeia_base.celulas_painel import IDENTITY as CELLS_IDENTITY
from marketdata.cadeia_base.comum import (KEY, LAYER_INHERITED, LAYER_META, LAYER_NEW_DOCS, LAYER_ORDER, LAYER_RULE, NEW_DOCS, NOISE, PANEL_TABLE, PK,
                                          REMOVED_CORRECTIONS, RULE, approved, assert_writable, guard_published, identity, key, lookup, modules, read_json, sha,
                                          strings, write_json)
from marketdata.cadeia_base.formacao import approved_formation
from marketdata.cadeia_base.mapa_colunas import column_map
from marketdata.live.base import LIVE_MARKS, PLAN_MARKS
from marketdata.services.preparation.winsor import admissible
from marketdata.validation.delivery_lock import _differs, _text, run

IDENTITY = ("comum", "config", "mapa_colunas", "trava")
# do Bloco 8 (data/audits/bloco8_20261126/base/trava.py)
TOLERANCE = {"relative": 1e-12, "absolute": 1e-14}
SCENARIO_TOLERANCE = {"observations": 15, "companies": 2}
# da trava da rodada5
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


def result_dir(c) -> Path:
    return c.RUN_BASE / "resultado"


def cells_file(c) -> Path:
    return c.O / "formacao/celulas_B.csv"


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

def write(c, frame: pl.DataFrame, name: str) -> Path:
    path = c.O / "trava/causas" / name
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


def causes(c) -> tuple:
    """(causas, extras): as causas da docstring, com os arquivos em trava/causas, e os quadros por linha (KEY) e por demonstração (PK) com a origem e o tipo (forte,
    metadado, ruido) de cada célula com causa."""
    CELLS, LAYER_DIFF, REMOVED = cells_file(c), c.O / "camadas/diferencas_camadas.csv", c.O / "base" / REMOVED_CORRECTIONS
    cells = pl.read_csv(CELLS, infer_schema_length=0)
    if cells.filter(~pl.col("classe").is_in([*STRONG, NOISE])).height:
        raise SystemExit("formacao/celulas_B.csv tem célula sem causa: rode a comparação da formação")
    out = [cause(f"painel_{c}", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": c}), limit=2.0) for c in STRONG]
    layers = pl.read_csv(LAYER_DIFF, infer_schema_length=0)
    meta = []
    for layer, name in LAYER_NAMES.items():
        part = layers.filter(pl.col("camada") == layer)
        if layer == "marcas":
            value = write(c, part.filter(pl.col("classe").is_in([LAYER_INHERITED, LAYER_NEW_DOCS])).select(*KEY, pl.col("campo").alias("coluna")), f"{name}.csv")
            out.append(cause(name, long(value, KEY, None), limit=2.0))
            continue
        value = write(c, part.filter(((pl.col("classe") == LAYER_RULE) & (pl.col("campo") == "value")) | (pl.col("classe") == LAYER_NEW_DOCS)).select(*PK, "variable"),
                      f"{name}.csv")
        only_meta = write(c, part.filter(pl.col("classe").is_in([LAYER_META, LAYER_ORDER])).select(*PK, "variable"), f"{name}_metadado.csv")
        out.append(cause(name, long(value, PK, None, "variable"), limit=2.0))
        meta.append(cause(f"{name}_metadado", long(only_meta, PK, None, "variable"), limit=2.0))
    removed = pl.read_csv(REMOVED, infer_schema_length=0) if REMOVED.exists() else pl.DataFrame(schema={c: pl.String for c in [*PK, "variable"]})
    corrections = None
    if removed.height:
        r = removed.select(*PK, "variable")
        corrections = write(c, pl.concat([r, r.select(PK).join(pl.DataFrame({"variable": ["value_corrections"]}), how="cross")]), "correcoes_retiradas.csv")
        out.append(cause("correcoes_retiradas", long(corrections, PK, None, "variable"), limit=2.0))
    out += meta
    out.append(cause(NOISE, long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": NOISE}), limit=NOISE_LIMIT["relative"], absolute=NOISE_LIMIT["absolute"]))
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


def row_causes(c, map_: dict, deciding: list, extras: dict) -> tuple:
    a, b = (day(pl.read_parquet(p / "base_principal.parquet", columns=[*KEY, "reference_date"])) for p in (c.OLD_BASE, result_dir(c)))
    origins = sorted({s for c in deciding for s in [c, *(map_.get(c) or [])]})
    out, info = [], {}
    for direction, frame in (("nova", b.join(a, on=KEY, how="anti")), ("retirada", a.join(b, on=KEY, how="anti"))):
        r = frame.join(extras["por_linha"].filter((pl.col("tipo") == "forte") & pl.col("@origem").is_in(origins)), on=KEY, how="inner").select(*KEY, "@origem")
        s = frame.join(extras["por_demonstracao"].filter((pl.col("tipo") == "forte") & pl.col("@origem").is_in(origins)), on=PK, how="inner").select(*KEY, "@origem")
        hit = pl.concat([r, s]).rename({"@origem": "coluna_origem"})
        path = write(c, hit, f"linhas_base_{direction}.csv")
        out.append({"name": f"linha_base_{direction}", "direction": direction, "source": {"path": str(path)}})
        info[direction] = {"linhas": frame.height, "com_causa": hit.select(KEY).n_unique()}
    return out, info


def population(folder: Path, cfg: dict, variables: list) -> pd.DataFrame:
    by = cfg["winsorization"]["by"]
    columns = list(pl.read_parquet_schema(folder / "observacoes_auditadas.parquet"))
    wanted = [c for c in dict.fromkeys([*KEY, by, "formation_eligible", *[f"{v}{s}" for v in variables for s in ("", "_known_at_signal", "_components_consistent",
                                                                                                                       "_mixed_scope")]]) if c in columns]
    frame = pl.read_parquet(folder / "observacoes_auditadas.parquet", columns=wanted).with_columns(
        *[pl.col(c).cast(pl.String).str.slice(0, 10) for c in dict.fromkeys([*KEY[1:], by])]).to_pandas()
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


def limit_proofs(c, cfg: dict, caused: set) -> tuple:
    """(provas, exceções): cada limite (variável, data, arquivo) que difere entre A e B, provado pelo recálculo (docstring do módulo). ``caused``: (company_id,
    formation_date) com causa forte."""
    specs, by = winsor_specs(cfg), cfg["winsorization"]["by"]
    frames = {s: [pl.read_parquet(f / file).with_columns(pl.col("signal_date").cast(pl.String).str.slice(0, 10)) for f in (c.OLD_BASE, result_dir(c))] for s, (file, _) in specs.items()}
    rows, changed = [], []
    for suffix, (file, q) in specs.items():
        la, lb = frames[suffix]
        j = la.select("variable", "signal_date", "lower", "upper").join(lb.select("variable", "signal_date", "lower", "upper"), on=["variable", "signal_date"],
                                                                             how="full", coalesce=True, suffix="@b")
        for r in j.iter_rows(named=True):
            if not (close(r["lower"], r["lower@b"], 1e-12) and close(r["upper"], r["upper@b"], 1e-12)):
                changed.append((suffix, file, q, r))
    variables = sorted({r["variable"] for *_, r in changed})
    pa, pb = (population(f, cfg, variables) for f in (c.OLD_BASE, result_dir(c))) if changed else (None, None)
    for suffix, file, (lo, hi), r in changed:
        v, d = r["variable"], r["signal_date"]
        proof = {"arquivo": file, "variable": v, "signal_date": d, "lower_a": r["lower"], "lower_b": r["lower@b"], "upper_a": r["upper"], "upper_b": r["upper@b"]}
        if v not in pa.columns or v not in pb.columns:
            rows.append(proof | {"provada": False, "motivo": "variável fora de observacoes_auditadas"})
            continue
        sa, sb = (p.loc[p[by].eq(d), [*KEY, v]].set_index(KEY)[v] for p in (pa, pb))
        rec_a, rec_b = (float(sa.quantile(lo)), float(sa.quantile(hi))), (float(sb.quantile(lo)), float(sb.quantile(hi)))
        same_a = close(rec_a[0], r["lower"], 1e-12) and close(rec_a[1], r["upper"], 1e-12)
        same_b = close(rec_b[0], r["lower@b"], 1e-12) and close(rec_b[1], r["upper@b"], 1e-12)
        both = pd.concat({"a": sa, "b": sb}, axis=1)
        differs = [k for k, x, y in zip(both.index, both["a"], both["b"]) if not close(None if pd.isna(x) else x, None if pd.isna(y) else y, 1e-12)]
        outside = [k for k in differs if tuple(k) not in caused]
        ok = same_a and same_b and bool(differs) and not outside
        reason = (f"propagacao:{c.RULE_ID}: limites de {v}{suffix} em {d} ({r['lower']} -> {r['lower@b']}, {r['upper']} -> {r['upper@b']}); quantis recalculados na "
                  f"população elegível iguais aos gravados em A e em B; a população só difere nas linhas com causa: {'; '.join(f'{k[0]} {k[1]}' for k in differs[:20])}")
        rows.append(proof | {"provada": ok, "recalculado_igual_a": same_a, "recalculado_igual_b": same_b, "linhas_que_mudaram": len(differs),
                             "linhas_sem_causa": "; ".join(f"{k[0]} {k[1]}" for k in outside[:20]), "motivo": reason if ok else "sem prova"})
    schema = {"arquivo": pl.String, "variable": pl.String, "signal_date": pl.String, "provada": pl.Boolean, "motivo": pl.String}
    proofs = pl.DataFrame(rows, infer_schema_length=None) if rows else pl.DataFrame(schema=schema)
    proven = proofs.filter(pl.col("provada")) if proofs.height else proofs
    exceptions = [{"variable": v, "signal_date": d, "reason": " | ".join(sorted(set(g["motivo"].to_list())))}
                  for (v, d), g in proven.group_by("variable", "signal_date", maintain_order=True)] if proven.height else []
    return proofs, exceptions


def scenario_proofs(c, cfg: dict, map_: dict, origins: set, in_base: pl.DataFrame) -> tuple:
    sa, sb = (pl.read_parquet(f / "sensibilidade.parquet") for f in (c.OLD_BASE, result_dir(c)))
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
        sc = {**cfg, **patches.get(name, {})}
        deciding = [f["name"] for f in sc.get("features") or [] if f.get("required", True)] + list(sc.get("positive_denominators") or [])
        deciding += [col for flag in sc.get("exclusion_flags") or [] for col in ([flag["column"]] if isinstance(flag["column"], str) else flag["column"])]
        reads = sorted({col for col in deciding if {col, *(map_.get(col) or [])} & origins})
        d_obs = abs((r.get("observations@b") or 0) - (r.get("observations") or 0))
        d_comp = abs((r.get("companies@b") or 0) - (r.get("companies") or 0))
        ok = name != "main" and bool(reads) and d_obs <= n_rows and d_comp <= n_companies
        rows.append({"scenario": name, "mudou": json.dumps(moved, default=str, ensure_ascii=False), "colunas_com_origem_mudada": ", ".join(reads),
                     "linhas_admitidas": n_rows, "provada": ok,
                     "motivo": (f"propagacao:{c.RULE_ID}: o cenário exige {reads}; mudou {moved}, dentro das {n_rows} linhas e {n_companies} companhias com causa"
                                if ok else "sem prova")})
    schema = {"scenario": pl.String, "mudou": pl.String, "colunas_com_origem_mudada": pl.String, "linhas_admitidas": pl.Int64, "provada": pl.Boolean, "motivo": pl.String}
    proofs = pl.DataFrame(rows, schema=schema) if rows else pl.DataFrame(schema=schema)
    return proofs, {r["scenario"]: r["motivo"] for r in proofs.filter(pl.col("provada")).iter_rows(named=True)}


def lock_config(c, cfg: dict, map_: dict, causes_: list, rows: list, winsor_exceptions: list, scenario_exceptions: dict, removed: list, removed_dict: list,
                added: list = (), added_dict: list = ()) -> dict:
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date",
                                                                                "where": "formation_eligible", "predecessors": cfg["maturity_predecessors"]}}}
    return {"labels": dict(c.LOCK_LABELS), "a": str(c.OLD_BASE), "b": str(result_dir(c)), "output": str(c.O / "trava" / "mestra"),
            "table": {"file": "base_principal.parquet", "key": KEY}, "tolerance": TOLERANCE, "declared_columns": {"added": list(added), "removed": removed, "type_changes": {}},
            "column_map": {k: v for k, v in map_.items() if k not in removed}, "causes": causes_, "row_causes": rows,
            "winsorization": {"suffixes": SUFFIXES, "date_column": "signal_date", "source_date_column": "formation_date", "max_relative_change": 0.10,
                              "exceptions": winsor_exceptions},
            "history": history, "dictionary": {"file": "dicionario.parquet", "altered": [], "added": list(added_dict), "removed": removed_dict},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": SCENARIO_TOLERANCE, "exceptions": scenario_exceptions, "added": [],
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


def audited_rows(c, map_: dict, extras: dict, proven: pl.DataFrame, removed: list, added: list = ()) -> dict:
    """observacoes_auditadas de A contra B, célula a célula: só as colunas declaradas saem, nenhuma linha só num lado, e cada célula diferente com causa: a coluna (ou a
    variável de uma cópia winsorizada) lê, pelo column_map, uma origem com causa na mesma linha (por linha) ou na mesma demonstração; ou é cópia winsorizada de limite
    provado na data. Ruído só valor -> valor no limite; metadado só sem mudança numérica, salvo com causa forte na linha."""
    a, b = (day(pl.read_parquet(p / "observacoes_auditadas.parquet")) for p in (c.OLD_BASE, result_dir(c)))
    dropped = c.FORMATION_DROPPED
    gone = sorted(set(a.columns) - set(b.columns))
    schema = {"so_a": gone, "so_b": sorted(set(b.columns) - set(a.columns)), "declaradas": [c for c in dict.fromkeys([*removed, *dropped]) if c in a.columns]}
    only = pl.concat([b.join(a, on=KEY, how="anti").select(KEY), a.join(b, on=KEY, how="anti").select(KEY)])
    columns = [c for c in a.columns if c in b.columns and c not in KEY]
    date = "signal_date" if "signal_date" in b.columns else "formation_date"
    ref = "reference_date"
    j = a.rename({c: c + "@a" for c in columns}).join(b.rename({c: c + "@b" for c in columns}), on=KEY, how="inner")
    frames = [j.filter(_differs(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c], TOLERANCE)).select(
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
    cause = (pl.when(has("forte")).then(pl.lit("forte")).when(has("metadado") & ~numeric).then(pl.lit("metadado")).when(has("ruido") & small).then(pl.lit("ruido"))
             .when(copy).then(pl.lit("propagacao")).otherwise(pl.lit(None, pl.String)))
    cells = cells.with_columns(cause.alias("causa"))
    loose = cells.filter(pl.col("causa").is_null())
    write(c, cells.select(*KEY, "signal_date", "coluna", "valor_a", "valor_b", pl.col("causa").fill_null("sem_causa")), "observacoes_auditadas_celulas.csv")
    # uma linha só num lado: a mesma regra da trava-mestra (linha_base_nova/retirada) vale aqui, pela linha com célula forte
    strong_keys = extras["por_linha"].filter(pl.col("tipo") == "forte").select(KEY).unique()
    schema["novas_declaradas"] = sorted(added)
    loose_rows = only.join(strong_keys, on=KEY, how="anti") if only.height else only
    ok = loose.height == 0 and loose_rows.height == 0 and sorted(schema["so_a"]) == sorted(schema["declaradas"]) and set(schema["so_b"]) <= set(added)
    return {"linhas_so_num_lado": only.height, "linhas_so_num_lado_sem_causa": loose_rows.height, "colunas_comparadas": len(columns), "celulas": cells.height,
            "por_causa": dict(sorted(cells.group_by(pl.col("causa").fill_null("sem_causa")).len().iter_rows())),
            "exemplos_sem_causa": loose.select(*KEY, "coluna", "valor_a", "valor_b").head(30).rows(), "esquema": schema, "ok": ok}


def gretl_check(c, cfg: dict, removed: list, added: list = (), rows_ok: bool = True) -> dict:
    files = {s: f / "base_gretl.parquet" for s, f in (("a", c.OLD_BASE), ("b", result_dir(c)))}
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


def origin_proof(c, formation_sha: str) -> dict:
    B = result_dir(c)
    norm = lambda s: str(s).replace("\\", "/").casefold()
    inputs = read_json(B / "manifest.json")["inputs"]
    used = read_json(B / "config_used.json")
    fb = {key(c, k): v for k, v in read_json(Path(used["inputs"]["panel"]).parents[0] / "manifest.json")["inputs"].items()}
    find = lambda table, path: lookup(c, table, path)
    stale = sorted({s for s in [*strings(used["inputs"]), *inputs] if any(t in norm(s) for t in c.STALE)})
    codes = {k: read_json(p / "manifest.json").get("code_sha256") for k, p in (("A", c.OLD_BASE), ("B", B))}
    out = {"formacao_B": find(inputs, used["inputs"]["panel"]) == formation_sha, "painel_de_escala": find(inputs, used["inputs"]["scale_panel"]) == sha(c.PANEL),
           "documentos": find(inputs, used["inputs"]["documents"]) == sha(c.DOCUMENTS),
           f"formacao_leu_o_painel_da_{c.LABEL}": [v for k, v in fb.items() if k.endswith("/painel_fundamentos.parquet")] == [sha(c.PANEL)],
           "camadas": {k: find(inputs, used["inputs"][k]) == sha(used["inputs"][k]) and norm(c.LAYERS) in norm(used["inputs"][k])
                       for k in ("lineage", "scope_equivalence", "row_flags")},
           "cadeia_antiga_citada": stale, "codigo": codes, "codigo_mudou": codes["A"] != codes["B"]}
    out["ok"] = (out["formacao_B"] and out["painel_de_escala"] and out["documentos"] and out[f"formacao_leu_o_painel_da_{c.LABEL}"] and all(out["camadas"].values())
                 and not stale)
    return out


def main(c):
    OUT, CAUSES, B, OLD_BASE, FORMATION_DROPPED = c.O / "trava", c.O / "trava/causas", result_dir(c), c.OLD_BASE, c.FORMATION_DROPPED
    guard_published(c)
    formation = approved_formation(c)
    base_config = approved_base_config(c)
    assert_writable(c, OUT, c.O / "trava.json")
    (c.O / "trava.json").unlink(missing_ok=True)
    CAUSES.mkdir(parents=True, exist_ok=True)
    (OUT / "mestra").mkdir(exist_ok=True)
    for p in [*CAUSES.glob("*.csv"), OUT / "configuracao.json"]:
        p.unlink(missing_ok=True)
    cfg = read_json(B / "config_used.json")
    old_cfg = read_json(OLD_BASE / "config_used.json")
    other = sorted(k for k in set(cfg) | set(old_cfg) if k not in ("inputs", "output", "flattened_from") and cfg.get(k) != old_cfg.get(k))
    if other:
        raise SystemExit(f"a configuração usada mudou além dos insumos e da saída: {other}")
    columns_a = list(pl.read_parquet_schema(OLD_BASE / "base_principal.parquet"))
    columns = list(pl.read_parquet_schema(B / "base_principal.parquet"))
    removed = [col for col in FORMATION_DROPPED if col in columns_a]
    painel = approved(c, "conferencia_painel.json", modules(*CELLS_IDENTITY))
    allowed_new = {col for n in painel["colunas_novas"] for col in (n, f"v10d_{n}")}
    added = [col for col in columns if col not in columns_a and col in allowed_new]
    dictionary = pl.read_parquet(OLD_BASE / "dicionario.parquet", columns=["variable"])["variable"].to_list()
    dictionary_b = pl.read_parquet(B / "dicionario.parquet", columns=["variable"])["variable"].to_list()
    # A preparação põe no dicionário toda entrada de cfg["dictionary"], exista a coluna ou não (a da v17 tem v10d_ticker). Então a linha de v10d_ticker pode ficar no
    # dicionário de B sem a coluna: ela é declarada retirada só se saiu, e a sobra fica registrada em trava.json (dicionario_sem_coluna).
    removed_dict = [col for col in FORMATION_DROPPED if col in dictionary and col not in dictionary_b]
    added_dict = [col for col in dictionary_b if col not in dictionary and col in allowed_new]
    stale_dict = [col for col in FORMATION_DROPPED if col in dictionary_b and col not in columns]
    map_ = column_map(cfg, columns)
    causes_, extras = causes(c)
    base = day(pl.read_parquet(B / "base_principal.parquet", columns=[*KEY, "reference_date", "signal_date"]))
    strong = strong_rows(extras, base)
    proofs, winsor_exceptions = limit_proofs(c, cfg, {tuple(r) for r in strong.iter_rows()})
    proofs.write_csv(CAUSES / "propagacao_limites.csv")
    origins = set(extras["por_linha"].filter(pl.col("tipo") == "forte")["@origem"].to_list()) | set(
        extras["por_demonstracao"].filter(pl.col("tipo") == "forte")["@origem"].to_list())
    scen, scenario_exceptions = scenario_proofs(c, cfg, map_, origins, strong)
    scen.write_csv(CAUSES / "propagacao_cenarios.csv")
    rows, row_info = row_causes(c, map_, sample_columns(cfg, columns), extras)
    lock = lock_config(c, cfg, map_, causes_, rows, winsor_exceptions, scenario_exceptions, removed, removed_dict, added, added_dict)
    path = OUT / "configuracao.json"
    write_json(path, lock)
    r = run(path)
    checks = {c["checagem"]: c for c in r["checagens"]}
    table = pl.read_csv(Path(lock["output"]) / "trava_mestra_celulas.csv", infer_schema_length=0)
    proven = proofs.filter(pl.col("provada")) if proofs.height else proofs
    layer = pl.read_csv(c.LAYERS / "marcas.csv", infer_schema_length=0)
    sample = {s: {"linhas": f.height, "companhias": f["company_id"].n_unique()}
              for s, f in (("a", pl.read_parquet(OLD_BASE / "base_principal.parquet", columns=KEY)), ("b", pl.read_parquet(B / "base_principal.parquet", columns=KEY)))}
    res = {"tudo_ok": r["tudo_ok"], "checagens": {k: v["situacao"] for k, v in checks.items()},
           "colunas_retiradas_declaradas": {"base_principal": removed, "dicionario": removed_dict, "dicionario_sem_coluna": stale_dict},
           "colunas_novas_declaradas": {"base_principal": added, "dicionario": added_dict},
           "linhas": {k: checks["linhas"].get(k) for k in ("novas", "retiradas", "sem_causa")}, "linhas_causas": row_info,
           "amostra_principal": sample | {"esperada": c.EXPECTED_SAMPLE, "a_igual_a_esperada": sample["a"] == c.EXPECTED_SAMPLE,
                                            "amostra_principal_mudou": sample["a"] != sample["b"]},
           "celulas_por_causa": dict(sorted(table.group_by(pl.col("causa").fill_null(pl.col("situacao"))).len().iter_rows())),
           "fora_das_causas": table.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"])).group_by("coluna", "situacao").len().sort("coluna").rows(),
           "causas_sem_celula": r.get("causas_sem_celula"), "depois_da_mestra": cell_checks(table, strong),
           "limites": {"mudados": proofs.height, "provados": proven.height, "sem_prova": proofs.filter(~pl.col("provada")).head(30).rows() if proofs.height else [],
                       "excecoes_passadas_a_mestra": winsor_exceptions},
           "cenarios": {"mudados": scen.height, "provados": len(scenario_exceptions), "sem_prova": scen.filter(~pl.col("provada")).rows()},
           "correcoes_v17_retiradas": extras["retiradas"], "linhas_da_base_com_causa_forte": strong.height,
           "configuracao_da_base": {"configuracao_sha256": base_config["configuracao_sha256"]}}
    res["marcas"] = {"base_principal": marks_match(day(pl.read_parquet(B / "base_principal.parquet")), layer, "base_principal"),
                     "observacoes_auditadas": marks_match(day(pl.read_parquet(B / "observacoes_auditadas.parquet")), layer, "observacoes_auditadas")}
    res["observacoes_auditadas"] = audited_rows(c, map_, extras, proven, removed, added)
    res["gretl"] = gretl_check(c, cfg, removed, added, rows_ok=not (checks["linhas"].get("sem_causa") or 0))
    res["origem"] = origin_proof(c, formation["sha256"]["painel_B"])
    ok = (r["tudo_ok"] and res["depois_da_mestra"]["ok"] and all(x["ok"] for x in res["marcas"].values()) and res["observacoes_auditadas"]["ok"] and res["gretl"]["ok"]
          and res["origem"]["ok"] and res["amostra_principal"]["a_igual_a_esperada"] and (not proofs.height or bool(proofs["provada"].all())) and (not scen.height or bool(scen["provada"].all())))
    res["tudo_ok"] = ok
    res["sha256"] = {**{n: sha(B / n) for n in BASE_FILES}, "base.json": sha(c.RUN_BASE / "base.json")}
    res["sha256_causas"] = {p.name: sha(p) for p in sorted(CAUSES.glob("*.csv"))}
    res["release"] = c.BASE_LABEL
    res["identidade"] = identity(c, *modules(*IDENTITY))
    write_json(c.O / "trava.json", res)
    print(json.dumps({k: res[k] for k in ("tudo_ok", "checagens", "amostra_principal", "celulas_por_causa")}, ensure_ascii=False, default=str)[:6000])
    if not ok:
        sys.exit(f"a base nova difere da {OLD_BASE.name} além do que o painel da {c.LABEL} explica (trava.json, trava/mestra e trava/causas)")

