"""Passo 14: a trava da base viva sobre o painel da rodada4 contra a viva_20261125_capunica, pela trava-mestra (marketdata/validation/delivery_lock.py), no molde das travas da
rodada3 (base_rodada3_20261201/trava.py, causas do painel) e da capunica (base_capunica_20261204/trava.py, provas de limite e de cenário).

Executar da raiz, depois de prepare-estimation: python data/audits/rodada4_20261205/trava.py
A = data/live/bases/viva_20261125_capunica, B = C:/motor_execucoes/vivo_rodada4_base/base/resultado. Antes de tudo, B tem de ter lido a configuração e os insumos aprovados
(base_comum.approved_base_config) e as pastas protegidas têm de estar como o preflight as viu.

Coluna retirada, declarada: v10d_ticker (a cópia de ticker; comum.FORMATION_DROPPED) sai de base_principal, de observacoes_auditadas e da exportação do Gretl (se estava
nela). Sem a declaração, ela sumiria calada: a preparação só exporta as colunas que existem na amostra (estimation_preparation filtra `c in sample`). Ela é declarada só se
existia em A; qualquer outra coluna que falte, ou coluna nova, reprova. No dicionário, a preparação copia toda entrada de cfg["dictionary"] (a da v17 tem v10d_ticker),
exista a coluna ou não: a linha pode ficar sem coluna. A trava declara a retirada no dicionário só se a linha saiu, e registra a sobra em
colunas_retiradas_declaradas.dicionario_sem_coluna (a configuração da base é a da capunica, que não muda).

Causas, na ordem em que a trava-mestra as tenta (a primeira que admite a célula dentro do limite fica com ela). Toda causa chega à coluna da base pelo column_map da v17 (o do
Bloco 8, mais EXTRA_SOURCES, como a trava da rodada3):
- quebras_excecoes_20261205:<classe> (excecao, acompanha, derivada, companheira) e resumo: as células da formação B que diferem da da capunica, cópias fiéis de células do
  painel com causa (base_viva/formacao/celulas_B.csv). Limite 2,0 relativo (não limita: são cópias provadas);
- camadas_linhagem, camadas_escopo (classe regra) e camadas_marcas (classe herdada: as marcas de TTM numa linha cuja demonstração é chave de exceção), de
  base_viva/camadas/diferencas_camadas.csv;
- correcoes_retiradas, se camadas e configuração retiraram alguma correção da v17 (o esperado é nenhuma);
- camadas_linhagem_metadado, camadas_escopo_metadado (metadado_da_regra e so_ordem): um metadado não muda valor; depois da trava-mestra, uma célula numérica valor -> valor com
  estas causas reprova, salvo se a linha tem célula forte da formação;
- ruido (por último): as células da formação cópia de ruído do painel (abaixo de 1e-9, que o release aceitou), limite 1e-8 relativo ou 1e-7 absoluto; depois da trava-mestra,
  só valor -> valor numérico.
Efeitos indiretos, cada um com prova (trava/causas), nunca com exceção genérica:
- limite de winsorização por data que muda: os quantis recalculados sobre a população elegível de A e de B são os gravados, e as duas populações só diferem em linhas com
  causa forte (propagacao_limites.csv); cada limite provado entra nominalmente em winsorization.exceptions;
- cenário cuja contagem muda: não é main, lê (regressora obrigatória, denominador positivo ou marca de exclusão) uma coluna cuja origem mudou, e a mudança cabe nas linhas e
  companhias da base com causa forte (propagacao_cenarios.csv);
- linha nova ou retirada de base_principal: só com célula forte numa coluna que decide a amostra (linhas_base_*.csv). Esperado: amostra principal igual (11.771 linhas, 353
  companhias; a de A tem de ser essa, ou a trava reprova); se a de B mudar com prova, a trava passa e o resumo destaca amostra_principal_mudou para o pesquisador.
Depois da trava-mestra: as marcas de base_principal iguais às da camada (capitalizacao_viva_corrigida e curadoria_pendente idênticas às de A: a regra b da capunica
continua); observacoes_auditadas célula a célula com as mesmas causas; a exportação do Gretl sem v10d_ticker e com as mesmas linhas; os manifests citam a formação, o painel
e os documentos aprovados.
Saídas: base_viva/trava/ (configuração, trava/mestra, trava/causas) e base_viva/trava.json (resumo, com os sha256 que copiar_base.py confere).
"""
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import polars as pl

from base_comum import (B_O, DOCUMENTS, LAYER_INHERITED, LAYER_META, LAYER_ORDER, LAYER_RULE, PANEL, approved_base_config, approved_formation, cell_kind, gretl_removed,
                        guard_published)
from comum import (BASE_LABEL, COMPANION, DERIVED, DIRECT, FOLLOW, FORMATION_DROPPED, KEY, LAYERS, NOISE, OLD_BASE, PANEL_TABLE, PK, REMOVED_CORRECTIONS, ROOT, RULE_ID,
                   RUN_BASE, STALE_STAGING, SUMMARY, assert_writable, close, norm, read_json, require_snapshot, sha, strings, write_json)

from marketdata.live.base import LIVE_MARKS, PLAN_MARKS
from marketdata.services.preparation.winsor import admissible
from marketdata.validation.delivery_lock import _differs, _text, run

OUT = B_O / "trava"
CAUSES = OUT / "causas"
B = RUN_BASE / "resultado"
CELLS = B_O / "formacao/celulas_B.csv"
LAYER_DIFF = B_O / "camadas/diferencas_camadas.csv"
REMOVED = B_O / "base" / REMOVED_CORRECTIONS
BLOCO8_LOCK = ROOT / "data/audits/bloco8_20261126/base/trava.py"
BASE_FILES = ("manifest.json", "config_used.json", "base_principal.parquet", "observacoes_auditadas.parquet")
SUFFIXES = {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}
NOISE_LIMIT = {"relative": 1e-8, "absolute": 1e-7}
STRONG = [DIRECT, FOLLOW, DERIVED, COMPANION, SUMMARY]
EXPECTED_SAMPLE = {"linhas": 11771, "companhias": 353}
LAYER_NAMES = {"metadados": "camadas_linhagem", "equivalencia_escopo_b3": "camadas_escopo", "marcas": "camadas_marcas"}
# Como a trava da rodada3: colunas que o column_map liga só a si mesmas, mas que a preparação calcula de células do painel.
EXTRA_SOURCES = {"receita_negativa": ["revenue_ttm"], "revenue_ttm_small_warning": ["revenue_ttm"], "patrimonio_negativo": ["equity_total", "equity_controlling"],
                 "salto_ativo": ["assets", "assets_prior_year_at_current_cutoff"], "entrega_atrasada": ["knowledge_date"],
                 "primeira_versao_ausente": ["first_version_missing_alert", "filing_version"], "statement_age_days": ["reference_date"],
                 "same_statement_as_previous_date": ["reference_date"], "revenue_current_zero": ["revenue_ytd_same_doc"]}
GROWTH_SOURCES = ["revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc"]
TRUE = {"true", "1"}


def bloco8():
    spec = importlib.util.spec_from_file_location("trava_bloco8__rodada4", BLOCO8_LOCK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def column_map(m, cfg: dict, columns: list) -> dict:
    origin = m.column_map(cfg, columns)
    extra = dict(EXTRA_SOURCES)
    for c in columns:
        if c.startswith("revenue_growth_") and c in origin:
            extra[c] = GROWTH_SOURCES
    policy = list((cfg.get("internal_gap_policy") or {}).get("variables", []))
    for c in ("feature_internal_gap", "feature_internal_gap_causes"):
        extra[c] = [f"{v}__{s}" for v in policy for s in ("gap", "gap_cause")]
    for c, sources in extra.items():
        if c in origin:
            origin[c] = list(dict.fromkeys([*origin[c], *sources]))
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
        raise SystemExit("base_viva/formacao/celulas_B.csv tem célula sem causa: rode comparar_formacao.py")
    out = [m.cause(f"{RULE_ID}:{c}" if c != SUMMARY else "resumo", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": c}), limit=2.0) for c in STRONG]
    layers = pl.read_csv(LAYER_DIFF, infer_schema_length=0)
    meta = []
    for layer, name in LAYER_NAMES.items():
        part = layers.filter(pl.col("camada") == layer)
        if layer == "marcas":
            value = write(part.filter(pl.col("classe") == LAYER_INHERITED).select(*KEY, pl.col("campo").alias("coluna")), f"{name}.csv")
            out.append(m.cause(name, long(value, KEY, None), limit=2.0))
            continue
        value = write(part.filter((pl.col("classe") == LAYER_RULE) & (pl.col("campo") == "value")).select(*PK, "variable"), f"{name}.csv")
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
                        layers.filter((pl.col("camada") == "marcas") & (pl.col("classe") == LAYER_INHERITED)).select(*KEY, pl.col("campo").alias("@origem"),
                                                                                                                         pl.lit("forte").alias("tipo"))])
    statement = layers.filter(pl.col("camada").is_in(["metadados", "equivalencia_escopo_b3"]) & pl.col("classe").is_in([LAYER_RULE, LAYER_META, LAYER_ORDER]))
    by_statement = statement.select(*PK, pl.col("variable").alias("@origem"),
                                    pl.when((pl.col("classe") == LAYER_RULE) & (pl.col("campo") == "value")).then(pl.lit("forte")).otherwise(pl.lit("metadado")).alias("tipo"))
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


def limit_proofs(cfg: dict, caused: set) -> tuple:
    """(provas, exceções): cada limite (variável, data, arquivo) que difere entre A e B, provado pelo recálculo (docstring do módulo). ``caused``: (company_id,
    formation_date) com causa forte."""
    specs, by = winsor_specs(cfg), cfg["winsorization"]["by"]
    frames = {s: [pl.read_parquet(f / file).with_columns(pl.col("signal_date").cast(pl.String).str.slice(0, 10)) for f in (OLD_BASE, B)] for s, (file, _) in specs.items()}
    rows, changed = [], []
    for suffix, (file, q) in specs.items():
        la, lb = frames[suffix]
        j = la.select("variable", "signal_date", "lower", "upper").join(lb.select("variable", "signal_date", "lower", "upper"), on=["variable", "signal_date"],
                                                                             how="full", coalesce=True, suffix="@b")
        for r in j.iter_rows(named=True):
            if not (close(r["lower"], r["lower@b"], 1e-12) and close(r["upper"], r["upper@b"], 1e-12)):
                changed.append((suffix, file, q, r))
    variables = sorted({r["variable"] for *_, r in changed})
    pa, pb = (population(f, cfg, variables) for f in (OLD_BASE, B)) if changed else (None, None)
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


def scenario_proofs(cfg: dict, map_: dict, origins: set, in_base: pl.DataFrame) -> tuple:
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
        rows.append({"scenario": name, "mudou": json.dumps(moved, default=str, ensure_ascii=False), "colunas_com_origem_mudada": ", ".join(reads),
                     "linhas_admitidas": n_rows, "provada": ok,
                     "motivo": (f"propagacao:{RULE_ID}: o cenário exige {reads}; mudou {moved}, dentro das {n_rows} linhas e {n_companies} companhias com causa"
                                if ok else "sem prova")})
    schema = {"scenario": pl.String, "mudou": pl.String, "colunas_com_origem_mudada": pl.String, "linhas_admitidas": pl.Int64, "provada": pl.Boolean, "motivo": pl.String}
    proofs = pl.DataFrame(rows, schema=schema) if rows else pl.DataFrame(schema=schema)
    return proofs, {r["scenario"]: r["motivo"] for r in proofs.filter(pl.col("provada")).iter_rows(named=True)}


def lock_config(m, cfg: dict, map_: dict, causes_: list, rows: list, winsor_exceptions: list, scenario_exceptions: dict, removed: list, removed_dict: list) -> dict:
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date",
                                                                                "where": "formation_eligible", "predecessors": cfg["maturity_predecessors"]}}}
    return {"labels": {"a": "viva_20261125_capunica", "b": "viva_20261125_rodada4"}, "a": str(OLD_BASE), "b": str(B), "output": str(OUT / "mestra"),
            "table": {"file": "base_principal.parquet", "key": KEY}, "tolerance": m.TOLERANCE, "declared_columns": {"added": [], "removed": removed, "type_changes": {}},
            "column_map": {k: v for k, v in map_.items() if k not in removed}, "causes": causes_, "row_causes": rows,
            "winsorization": {"suffixes": SUFFIXES, "date_column": "signal_date", "source_date_column": "formation_date", "max_relative_change": 0.10,
                              "exceptions": winsor_exceptions},
            "history": history, "dictionary": {"file": "dicionario.parquet", "altered": [], "added": [], "removed": removed_dict},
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


def audited_rows(m, map_: dict, extras: dict, proven: pl.DataFrame, removed: list) -> dict:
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
    cause = (pl.when(has("forte")).then(pl.lit("forte")).when(has("metadado") & ~numeric).then(pl.lit("metadado")).when(has("ruido") & small).then(pl.lit("ruido"))
             .when(copy).then(pl.lit("propagacao")).otherwise(pl.lit(None, pl.String)))
    cells = cells.with_columns(cause.alias("causa"))
    loose = cells.filter(pl.col("causa").is_null())
    write(cells.select(*KEY, "signal_date", "coluna", "valor_a", "valor_b", pl.col("causa").fill_null("sem_causa")), "observacoes_auditadas_celulas.csv")
    ok = loose.height == 0 and only.height == 0 and sorted(schema["so_a"]) == sorted(schema["declaradas"]) and not schema["so_b"]
    return {"linhas_so_num_lado": only.height, "colunas_comparadas": len(columns), "celulas": cells.height,
            "por_causa": dict(sorted(cells.group_by(pl.col("causa").fill_null("sem_causa")).len().iter_rows())),
            "exemplos_sem_causa": loose.select(*KEY, "coluna", "valor_a", "valor_b").head(30).rows(), "esquema": schema, "ok": ok}


def gretl_check(cfg: dict, removed: list) -> dict:
    files = {s: f / "base_gretl.parquet" for s, f in (("a", OLD_BASE), ("b", B))}
    if not all(p.exists() for p in files.values()):
        return {"ok": not any(p.exists() for p in files.values()), "nota": "base_gretl.parquet ausente"}
    from marketdata.services.preparation.dictionary import GRETL_NAMES

    aliases = (cfg.get("gretl_export") or {}).get("columns") or {}
    names = [aliases.get(c) or GRETL_NAMES.get(c, c) for c in removed]
    a, b = (pl.read_parquet_schema(p) for p in files.values())
    out = gretl_removed(list(a), list(b), names)
    rows = [pl.scan_parquet(p).select(pl.len()).collect().item() for p in files.values()]
    out |= {"linhas": rows, "ok": out["ok"] and rows[0] == rows[1]}
    return out


def origin_proof(formation_sha: str) -> dict:
    inputs = {norm(k): v for k, v in read_json(B / "manifest.json")["inputs"].items()}
    used = read_json(B / "config_used.json")
    fb = {norm(k): v for k, v in read_json(Path(used["inputs"]["panel"]).parents[0] / "manifest.json")["inputs"].items()}
    find = lambda table, path: table.get(norm(path)) or table.get(norm(Path(path).resolve()))
    stale = sorted({s for s in [*strings(used), *inputs] if any(t in norm(s) for t in (STALE_STAGING, "data/live/rodada3/", "base_viva_rodada3_20261201"))})
    codes = {k: read_json(p / "manifest.json").get("code_sha256") for k, p in (("A", OLD_BASE), ("B", B))}
    out = {"formacao_B": find(inputs, used["inputs"]["panel"]) == formation_sha, "painel_de_escala": find(inputs, used["inputs"]["scale_panel"]) == sha(PANEL),
           "documentos": find(inputs, used["inputs"]["documents"]) == sha(DOCUMENTS),
           "formacao_leu_o_painel_da_rodada4": [v for k, v in fb.items() if k.endswith("/painel_fundamentos.parquet")] == [sha(PANEL)],
           "camadas": {k: find(inputs, used["inputs"][k]) == sha(used["inputs"][k]) and norm(LAYERS) in norm(used["inputs"][k])
                       for k in ("lineage", "scope_equivalence", "row_flags")},
           "cadeia_antiga_citada": stale, "codigo": codes, "codigo_mudou": codes["A"] != codes["B"]}
    out["ok"] = (out["formacao_B"] and out["painel_de_escala"] and out["documentos"] and out["formacao_leu_o_painel_da_rodada4"] and all(out["camadas"].values())
                 and not stale)
    return out


def main():
    guard_published()
    formation = approved_formation()
    base_config = approved_base_config()
    require_snapshot()
    assert_writable(OUT, B_O / "trava.json")
    (B_O / "trava.json").unlink(missing_ok=True)
    CAUSES.mkdir(parents=True, exist_ok=True)
    (OUT / "mestra").mkdir(exist_ok=True)
    for p in [*CAUSES.glob("*.csv"), OUT / "configuracao.json"]:
        p.unlink(missing_ok=True)
    m = bloco8()
    cfg = read_json(B / "config_used.json")
    old_cfg = read_json(OLD_BASE / "config_used.json")
    other = sorted(k for k in set(cfg) | set(old_cfg) if k not in ("inputs", "output", "flattened_from") and cfg.get(k) != old_cfg.get(k))
    if other:
        raise SystemExit(f"a configuração usada mudou além dos insumos e da saída: {other}")
    columns_a = list(pl.read_parquet_schema(OLD_BASE / "base_principal.parquet"))
    columns = list(pl.read_parquet_schema(B / "base_principal.parquet"))
    removed = [c for c in FORMATION_DROPPED if c in columns_a]
    dictionary = pl.read_parquet(OLD_BASE / "dicionario.parquet", columns=["variable"])["variable"].to_list()
    dictionary_b = pl.read_parquet(B / "dicionario.parquet", columns=["variable"])["variable"].to_list()
    # A preparação põe no dicionário toda entrada de cfg["dictionary"], exista a coluna ou não (a da v17 tem v10d_ticker). Então a linha de v10d_ticker pode ficar no
    # dicionário de B sem a coluna: ela é declarada retirada só se saiu, e a sobra fica registrada em trava.json (dicionario_sem_coluna).
    removed_dict = [c for c in FORMATION_DROPPED if c in dictionary and c not in dictionary_b]
    stale_dict = [c for c in FORMATION_DROPPED if c in dictionary_b and c not in columns]
    map_ = column_map(m, cfg, columns)
    causes_, extras = causes(m)
    base = m.day(pl.read_parquet(B / "base_principal.parquet", columns=[*KEY, "reference_date", "signal_date"]))
    strong = strong_rows(extras, base)
    proofs, winsor_exceptions = limit_proofs(cfg, {tuple(r) for r in strong.iter_rows()})
    proofs.write_csv(CAUSES / "propagacao_limites.csv")
    origins = set(extras["por_linha"].filter(pl.col("tipo") == "forte")["@origem"].to_list()) | set(
        extras["por_demonstracao"].filter(pl.col("tipo") == "forte")["@origem"].to_list())
    scen, scenario_exceptions = scenario_proofs(cfg, map_, origins, strong)
    scen.write_csv(CAUSES / "propagacao_cenarios.csv")
    rows, row_info = row_causes(m, map_, sample_columns(cfg, columns), extras)
    lock = lock_config(m, cfg, map_, causes_, rows, winsor_exceptions, scenario_exceptions, removed, removed_dict)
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
           "linhas": {k: checks["linhas"].get(k) for k in ("novas", "retiradas", "sem_causa")}, "linhas_causas": row_info,
           "amostra_principal": sample | {"esperada": EXPECTED_SAMPLE, "a_igual_a_esperada": sample["a"] == EXPECTED_SAMPLE,
                                            "amostra_principal_mudou": sample["a"] != sample["b"]},
           "celulas_por_causa": dict(sorted(table.group_by(pl.col("causa").fill_null(pl.col("situacao"))).len().iter_rows())),
           "fora_das_causas": table.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"])).group_by("coluna", "situacao").len().sort("coluna").rows(),
           "causas_sem_celula": r.get("causas_sem_celula"), "depois_da_mestra": cell_checks(table, strong),
           "limites": {"mudados": proofs.height, "provados": proven.height, "sem_prova": proofs.filter(~pl.col("provada")).head(30).rows() if proofs.height else [],
                       "excecoes_passadas_a_mestra": winsor_exceptions},
           "cenarios": {"mudados": scen.height, "provados": len(scenario_exceptions), "sem_prova": scen.filter(~pl.col("provada")).rows()},
           "correcoes_v17_retiradas": extras["retiradas"], "linhas_da_base_com_causa_forte": strong.height,
           "configuracao_da_base": {"configuracao_sha256": base_config["configuracao_sha256"]}}
    res["marcas"] = {"base_principal": marks_match(m.day(pl.read_parquet(B / "base_principal.parquet")), layer, "base_principal"),
                     "observacoes_auditadas": marks_match(m.day(pl.read_parquet(B / "observacoes_auditadas.parquet")), layer, "observacoes_auditadas")}
    res["observacoes_auditadas"] = audited_rows(m, map_, extras, proven, removed)
    res["gretl"] = gretl_check(cfg, removed)
    res["origem"] = origin_proof(formation["sha256"]["painel_B"])
    require_snapshot()
    ok = (r["tudo_ok"] and res["depois_da_mestra"]["ok"] and all(x["ok"] for x in res["marcas"].values()) and res["observacoes_auditadas"]["ok"] and res["gretl"]["ok"]
          and res["origem"]["ok"] and res["amostra_principal"]["a_igual_a_esperada"] and (not proofs.height or bool(proofs["provada"].all())) and (not scen.height or bool(scen["provada"].all())))
    res["tudo_ok"] = ok
    res["sha256"] = {**{n: sha(B / n) for n in BASE_FILES}, "base.json": sha(RUN_BASE / "base.json")}
    res["sha256_causas"] = {p.name: sha(p) for p in sorted(CAUSES.glob("*.csv"))}
    res["release"] = BASE_LABEL
    write_json(B_O / "trava.json", res)
    print(json.dumps({k: res[k] for k in ("tudo_ok", "checagens", "amostra_principal", "celulas_por_causa")}, ensure_ascii=False, default=str)[:6000])
    if not ok:
        sys.exit("a base nova difere da viva_20261125_capunica além do que o painel da rodada4 explica (base_viva/trava.json, trava/mestra e trava/causas)")


if __name__ == "__main__":
    main()
