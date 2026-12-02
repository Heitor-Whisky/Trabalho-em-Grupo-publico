"""Passo 8: a trava da base viva sobre o painel da rodada3 contra a viva_20261125_auditoria, pela trava-mestra (marketdata/validation/delivery_lock.py), no molde da trava da
auditoria (data/audits/auditoria_20261128/base_viva/trava.py), mais a prova do painel de origem.

Executar da raiz, depois de prepare-estimation: python data/audits/base_rodada3_20261201/trava.py
A = data/live/bases/viva_20261125_auditoria, B = C:/motor_execucoes/rodada3_base/resultado. Toda célula de base_principal que muda precisa de causa lida fora das bases, e a
causa chega à coluna da base pelo column_map da v17 (as colunas da formação e do painel que cada coluna lê, mais EXTRA_SOURCES abaixo). As causas, na ordem:
- smartfit_troca_de_referencia: as linhas da Smart Fit que trocaram de demonstração por uma versão retirada (formacao/linhas_B.csv, provadas por comparar_formacao.py), em
  toda coluna;
- smartfit_versao_retirada, smartfit_entrada_nova, regra_<id> (uma por regra do release), resumo: as células da formação B que diferem da da auditoria, com a classe que
  comparar_formacao.py deu (formacao/celulas_B.csv, tabela painel_formacao.parquet). Limite relativo 2,0 (uma razão pode trocar de sinal; valor <-> NA não tem limite);
- ruido_herdado_do_painel: idem, limite 1e-8 relativo ou 1e-7 absoluto (uma coluna da base em pontos percentuais junta até duas células do painel, cada uma abaixo de 1e-9 com
  o piso 1 de rules.differs);
- camadas_linhagem, camadas_escopo, camadas_marcas: as diferenças aceitas das camadas (data/research/base_viva_rodada3_20261201/diferencas_camadas.csv), por
  (companhia, referência, variável) ou por (companhia, data, marca);
- correcoes_retiradas: com CORRECOES_V17 = "so_sobre_valor_corrigido", as correções da v17 retiradas (base/correcoes_valor_retiradas.csv), na variável e na coluna
  value_corrections, que lista as correções da linha;
- crescimento_documentos: as linhas da Smart Fit cujo período comparado da receita muda com os documentos da rodada3 (a função da preparação com os documentos do bloco8_3 e
  os da rodada3, como growth_rows do Bloco 8). Uma linha de outra companhia que mude por isso reprova.
Linhas novas ou retiradas de base_principal: causa só quando a linha tem célula classificada da formação numa coluna lida pela base, diferença aceita nas camadas, ou é linha
da Smart Fit que trocou de demonstração (trava/causas/linhas_base_*.csv). Com MARCAS_5C, as três colunas da frente 5c são declaradas novas (esquema e dicionário); cenários
iguais. As cópias winsorizadas são recalculadas pela trava; um limite por data que muda precisa de causa na data, e uma mudança acima de 10% precisa de exceção nominal em
WINSOR_EXCEPTIONS, com o motivo. Na primeira passada a lista fica vazia: trava/limites_acima_de_10pct.csv lista as candidatas, com as células classificadas da data, para o
pesquisador conferir caso a caso.
Depois: observacoes_auditadas (o que o release publica como formation_rows), A contra B, célula a célula, só com causa; e a prova do painel de origem: o manifest da base e o
da formação B citam o painel e os documentos da rodada3 com o sha256 do recibo, e nenhum texto da configuração usada cita a cadeia antiga.
Saídas: trava/ (a configuração, a saída da trava-mestra em trava/mestra, as causas e os limites) e trava.json (resumo, com os sha256 que copiar.py confere).
"""
import importlib.util
import json
import sys
from pathlib import Path

import polars as pl

from comum import (ACCEPTED, CORRECOES_V17, CORRECTIONS_NAME, DOCUMENTS, FORMATION, KEY, LAYERS, MARCAS_5C, NOISE_CLASS, O, OLD_BASE, OLD_DOCUMENTS, PK, PROTECTED,
                   REFERENCE_CHANGE, REMOVED_CORRECTIONS, ROOT, RULE, RUN_BASE, SF_NEW, SF_OUT, SMARTFIT, SUMMARY, approved_formation, approved_layers, decisions,
                   load_rules, norm, receipt, sha, stale, write_json)

from marketdata.live.base import PLAN_MARKS
from marketdata.services import estimation_preparation as ep
from marketdata.validation.delivery_lock import _differs, run

OUT = O / "trava"
CAUSES = OUT / "causas"
B = RUN_BASE / "resultado"
CELLS = O / "formacao/celulas_B.csv"
ROWS = O / "formacao/linhas_B.csv"
LAYER_DIFF = LAYERS / "diferencas_camadas.csv"
REMOVED = O / "base" / REMOVED_CORRECTIONS
PANEL_TABLE = "painel_formacao.parquet"
BLOCO8_LOCK = Path.cwd() / "data/audits/bloco8_20261126/base/trava.py"
LAYER_ACCEPTED = (SF_OUT, SF_NEW, RULE, "metadado_da_regra", "herdada")  # as classes de montar.py; marca_5c_declarada fica fora: as colunas 5c são declaradas novas
NOISE_LIMIT = {"relative": 1e-8, "absolute": 1e-7}
# Limites por data que mudam mais de 10%: só entram depois de conferidos, um a um, com o motivo ({variable, signal_date, reason}). Vazia na primeira passada.
WINSOR_EXCEPTIONS = []
SCENARIO_EXCEPTIONS = {}
BASE_FILES = ("manifest.json", "config_used.json", "base_principal.parquet", "observacoes_auditadas.parquet")
# Colunas da base que o column_map da v17 liga só a si mesmas, mas que a preparação calcula de células do painel (marcas de qualidade, crescimento, lacunas): a causa de uma
# dessas células do painel também as cobre. A coluna continua mapeada a si mesma.
EXTRA_SOURCES = {"receita_negativa": ["revenue_ttm"], "revenue_ttm_small_warning": ["revenue_ttm"], "patrimonio_negativo": ["equity_total", "equity_controlling"],
                 "salto_ativo": ["assets", "assets_prior_year_at_current_cutoff"], "entrega_atrasada": ["knowledge_date"],
                 "primeira_versao_ausente": ["first_version_missing_alert", "filing_version"], "statement_age_days": ["reference_date"],
                 "same_statement_as_previous_date": ["reference_date"], "revenue_current_zero": ["revenue_ytd_same_doc"]}
GROWTH_SOURCES = ["revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc"]


def bloco8():
    spec = importlib.util.spec_from_file_location("trava_bloco8__rodada3", BLOCO8_LOCK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def column_map(m, cfg: dict, columns: list) -> dict:
    """O column_map do Bloco 8 (o da v17 sem o marcador de variável nova), com EXTRA_SOURCES, as colunas de crescimento ligadas às variáveis de receita acumulada e as
    lacunas internas ligadas às colunas de lacuna das variáveis da política."""
    origin = m.column_map(cfg, columns)
    extra = dict(EXTRA_SOURCES)
    for c in columns:
        if c.startswith("revenue_growth_") and c in origin:
            extra[c] = GROWTH_SOURCES
    policy = [v for v in (cfg.get("internal_gap_policy") or {}).get("variables", [])]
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


def long(path: Path, key: list, where: dict, field: str = "coluna") -> dict:
    return {"kind": "long", "path": str(path), "key": key, "column_field": field, "where": where}


def growth_rows(cfg: dict) -> pl.DataFrame:
    """Linhas cujo período comparado da receita muda com os documentos: a função da preparação (revenue_growth_period) com os documentos do bloco8_3 e com os da rodada3, sobre
    a formação e a linhagem novas (growth_rows do Bloco 8)."""
    import pandas as pd

    panel = pl.read_parquet(cfg["inputs"]["panel"]).to_pandas()
    spec = cfg["revenue_growth_period"]
    gs = {**ep.GROWTH_DEFAULTS, **spec}
    lineage = pl.read_parquet(cfg["inputs"]["lineage"]).filter(pl.col("variable").is_in([gs["current"], gs["growth"]])).to_pandas()
    out = []
    for path in (OLD_DOCUMENTS, DOCUMENTS):
        docs = pl.read_parquet(path).select("document_key", "company_id", "document_type", "reference_date", "economic_starts", "economic_ends").to_pandas()
        out.append(ep.revenue_growth_period(panel, docs, lineage, spec)[0])
    old, new = out
    columns = [c for c in ep.GROWTH_COLUMNS if c in old.columns]
    same = [(old[c] == new[c]) | (old[c].isna() & new[c].isna()) for c in columns]
    changed = ~pd.concat(same, axis=1).all(axis=1)
    keys = new.loc[changed.to_numpy(), KEY].copy()
    keys["formation_date"] = keys.formation_date.astype(str).str.slice(0, 10)
    return pl.from_pandas(keys, schema_overrides={c: pl.String for c in KEY})


def causes(m, cfg: dict, every: list) -> tuple:
    """(causas, extras): a configuração de cada causa, com os arquivos em trava/causas, e os quadros que admitted() e o resumo leem."""
    cells = pl.read_csv(CELLS, infer_schema_length=0)
    loose = cells.filter(~pl.col("classe").is_in(list(ACCEPTED)))
    if loose.height:
        raise SystemExit("formacao/celulas_B.csv tem célula sem causa: rode comparar_formacao.py")
    rows = pl.read_csv(ROWS, infer_schema_length=0).filter(pl.col("tabela") == PANEL_TABLE)
    switched = write(rows.filter((pl.col("direcao") == REFERENCE_CHANGE) & (pl.col("classe") == SF_OUT)).select(KEY), "smartfit_troca_de_referencia.csv")
    out = [m.cause("smartfit_troca_de_referencia", {"kind": "keys", "path": str(switched), "key": KEY, "columns": every}, limit=2.0),
           m.cause("smartfit_versao_retirada", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": SF_OUT}), limit=2.0),
           m.cause("smartfit_entrada_nova", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": SF_NEW}), limit=2.0)]
    out += [m.cause(f"regra_{r['id']}", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": RULE, "regra": r["id"]}), limit=2.0) for r in load_rules()]
    out += [m.cause("resumo", long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": SUMMARY}), limit=2.0),
            m.cause(NOISE_CLASS, long(CELLS, KEY, {"tabela": PANEL_TABLE, "classe": NOISE_CLASS}), limit=NOISE_LIMIT["relative"], absolute=NOISE_LIMIT["absolute"])]
    layers = pl.read_csv(LAYER_DIFF, infer_schema_length=0).filter(pl.col("classe").is_in(list(LAYER_ACCEPTED)))
    lineage = write(layers.filter(pl.col("camada") == "metadados").select(*PK, "variable"), "camadas_linhagem.csv")
    scope = write(layers.filter(pl.col("camada") == "equivalencia_escopo_b3").select(*PK, "variable"), "camadas_escopo.csv")
    marks = write(layers.filter(pl.col("camada") == "marcas").select(*KEY, pl.col("variable").alias("coluna")), "camadas_marcas.csv")
    out += [m.cause("camadas_linhagem", long(lineage, PK, None, "variable"), limit=2.0), m.cause("camadas_escopo", long(scope, PK, None, "variable"), limit=2.0),
            m.cause("camadas_marcas", long(marks, KEY, None), limit=2.0)]
    removed = None
    if CORRECOES_V17 == "so_sobre_valor_corrigido":
        r = pl.read_csv(REMOVED, infer_schema_length=0).select(*PK, "variable")
        notes = r.select(*PK).join(pl.DataFrame({"variable": ["cfo_ttm", "cfo_assets_ttm", "asset_turnover_ttm", "value_corrections"]}), how="cross")
        removed = write(pl.concat([r, notes]), "correcoes_retiradas.csv")
        out.append(m.cause("correcoes_retiradas", long(removed, PK, None, "variable"), limit=2.0))
    growth = growth_rows(cfg)
    growth_sf = write(growth.filter(pl.col("company_id") == SMARTFIT), "crescimento_documentos.csv")
    out.append(m.cause("crescimento_documentos", {"kind": "keys", "path": str(growth_sf), "key": KEY, "columns": ["revenue_ytd_yoy_same_doc", *GROWTH_SOURCES,
                                                                                                                   *ep.GROWTH_COLUMNS]}, limit=2.0))
    for c in out:
        c["source"] = {k: v for k, v in c["source"].items() if v is not None}
    extras = {"celulas": cells, "linhas": rows, "camadas": layers, "crescimento_fora_da_smartfit": growth.filter(pl.col("company_id") != SMARTFIT),
              "troca": pl.read_csv(switched, infer_schema_length=0), "crescimento": pl.read_csv(growth_sf, infer_schema_length=0),
              "correcoes": pl.read_csv(removed, infer_schema_length=0) if removed else None}
    return out, extras


def admitted(extras: dict, every: list) -> tuple:
    """(por linha: company_id, formation_date, @origem, criterio; por demonstração: company_id, reference_date, @origem, criterio): as células de origem com causa, para as
    linhas da base e para observacoes_auditadas."""
    cells = extras["celulas"].filter(pl.col("tabela") == PANEL_TABLE)
    by_row = [cells.select(*KEY, pl.col("coluna").alias("@origem"), pl.concat_str(pl.lit("formacao:"), pl.col("classe")).alias("criterio")),
              extras["camadas"].filter(pl.col("camada") == "marcas").select(*KEY, pl.col("variable").alias("@origem"), pl.lit("camadas_marcas").alias("criterio")),
              extras["troca"].join(pl.DataFrame({"@origem": every}), how="cross").with_columns(pl.lit("smartfit_troca_de_referencia").alias("criterio")),
              extras["crescimento"].join(pl.DataFrame({"@origem": ["revenue_ytd_yoy_same_doc", *GROWTH_SOURCES, *ep.GROWTH_COLUMNS]}), how="cross").with_columns(
                  pl.lit("crescimento_documentos").alias("criterio"))]
    layers = extras["camadas"].filter(pl.col("camada").is_in(["metadados", "equivalencia_escopo_b3"]))
    by_statement = [layers.select(*PK, pl.col("variable").alias("@origem"), pl.concat_str(pl.lit("camadas_"), pl.col("camada")).alias("criterio"))]
    if extras["correcoes"] is not None:
        by_statement.append(extras["correcoes"].select(*PK, pl.col("variable").alias("@origem"), pl.lit("correcoes_retiradas").alias("criterio")))
    return (pl.concat([f.select(*KEY, "@origem", "criterio") for f in by_row]).unique(KEY + ["@origem"], keep="first"),
            pl.concat(by_statement).unique(PK + ["@origem"], keep="first"))


def base_rows(m, by_row: pl.DataFrame, by_statement: pl.DataFrame, origins: set) -> dict:
    """Linhas de base_principal só de um lado: causa quando a linha tem célula de origem com causa numa coluna lida pela base (column_map). Grava as causas de linha."""
    a, b = (m.day(pl.read_parquet(p / "base_principal.parquet", columns=[*KEY, "reference_date"])) for p in (OLD_BASE, B))
    rows = {"nova": b.join(a, on=KEY, how="anti"), "retirada": a.join(b, on=KEY, how="anti")}
    out = {}
    for direction, frame in rows.items():
        r = by_row.filter(pl.col("@origem").is_in(sorted(origins))).select(KEY).unique()
        s = by_statement.filter(pl.col("@origem").is_in(sorted(origins))).select(PK).unique()
        hit = pl.concat([frame.join(r, on=KEY, how="semi").select(KEY), frame.join(s, on=PK, how="semi").select(KEY)]).unique()
        out[direction] = write(hit, f"linhas_base_{direction}.csv")
    return {d: {"linhas": rows[d].height, "com_causa": pl.read_csv(p, infer_schema_length=0).height, "arquivo": p} for d, p in out.items()}


def config(m, every_causes: list, row_info: dict, cfg: dict, column_map_: dict) -> dict:
    history = {"group": "company_id", "columns": {"company_rows_main": {"count": "rows"},
                                                  "company_rows_common": {"count": "rows", "where": "complete_" + cfg["minimum_observation_scenarios"]["common_set"]},
                                                  "prior_eligible_formations": {"count": "prior_dates", "table": "estado_empresa_data.parquet", "date": "formation_date",
                                                                                "where": "formation_eligible", "predecessors": cfg["maturity_predecessors"]}}}
    marks = list(PLAN_MARKS) if MARCAS_5C else []
    rows = [{"name": f"linha_base_{d}", "direction": d, "source": {"path": str(v["arquivo"])}} for d, v in row_info.items()]
    return {"labels": {"a": "viva_20261125_auditoria", "b": "viva_20261125_rodada3"}, "a": str(OLD_BASE), "b": str(B), "output": str(OUT / "mestra"),
            "table": {"file": "base_principal.parquet", "key": KEY}, "tolerance": m.TOLERANCE, "declared_columns": {"added": marks, "removed": [], "type_changes": {}},
            "column_map": column_map_, "causes": every_causes, "row_causes": rows,
            "winsorization": {"suffixes": {"_winsor": "limites_winsorizacao.parquet", "_winsor_w25": "limites_winsorizacao_w25.parquet"}, "date_column": "signal_date",
                              "source_date_column": "formation_date", "max_relative_change": 0.10, "exceptions": WINSOR_EXCEPTIONS},
            "history": history, "dictionary": {"file": "dicionario.parquet", "altered": [], "added": marks, "removed": []},
            "scenarios": {"file": "sensibilidade.parquet", "key": "scenario", "tolerance": m.SCENARIO_TOLERANCE, "exceptions": SCENARIO_EXCEPTIONS, "added": [], "removed": []}}


def audited_rows(m, column_map_: dict, by_row: pl.DataFrame, by_statement: pl.DataFrame, rows_ok: pl.DataFrame) -> dict:
    """observacoes_auditadas de A contra B, em todas as linhas, célula a célula: cada célula mudada passa se uma origem dela (a própria coluna, o nome dela na formação por
    SOURCE_COLUMNS, ou as do column_map) tem causa na linha (formação, marcas, Smart Fit, crescimento) ou na demonstração da linha (camadas, correções retiradas)."""
    a, b = (m.day(pl.read_parquet(p / "observacoes_auditadas.parquet")) for p in (OLD_BASE, B))
    compared = [c for c in a.columns if c in b.columns and c not in KEY]
    if "reference_date" not in b.columns:  # a demonstração da linha, para as causas por demonstração, vem de base_principal B (e não é comparada)
        b = b.join(m.day(pl.read_parquet(B / "base_principal.parquet", columns=[*KEY, "reference_date"])), on=KEY, how="left")
    marks = list(PLAN_MARKS) if MARCAS_5C else []
    schema = {"so_a": sorted(set(a.columns) - set(b.columns)), "so_b": sorted(set(b.columns) - set(a.columns)),
              "tipos": {c: [str(a.schema[c]), str(b.schema[c])] for c in a.columns if c in b.columns and a.schema[c] != b.schema[c]}}
    only = pl.concat([b.join(a, on=KEY, how="anti").select(KEY), a.join(b, on=KEY, how="anti").select(KEY)])
    loose_rows = only.join(rows_ok, on=KEY, how="anti")
    columns = compared
    j = a.rename({c: c + "@a" for c in columns}).join(b.rename({c: c + "@b" for c in columns}), on=KEY, how="inner")
    ref = "reference_date@b" if "reference_date" in columns else "reference_date"
    frames = [j.filter(_differs(pl.col(c + "@a"), pl.col(c + "@b"), a.schema[c], b.schema[c], m.TOLERANCE)).select(*KEY, pl.col(ref).alias("reference_date"),
                                                                                                                       pl.lit(c).alias("coluna")) for c in columns]
    cells = pl.concat(frames) if frames else pl.DataFrame(schema={**{k: pl.String for k in KEY}, "reference_date": pl.String, "coluna": pl.String})
    origin = pl.DataFrame([{"coluna": c, "@origem": o} for c in cells["coluna"].unique().to_list()
                           for o in dict.fromkeys([c, m.SOURCE_COLUMNS.get(c, c), *column_map_.get(c, [])])], schema={"coluna": pl.String, "@origem": pl.String})
    e = cells.with_row_index("@id").join(origin, on="coluna", how="left")
    hits = pl.concat([e.join(by_row, on=[*KEY, "@origem"], how="inner").select("@id", "criterio"),
                      e.join(by_statement, on=[*PK, "@origem"], how="inner").select("@id", "criterio")]).unique("@id", keep="first")
    tagged = cells.with_row_index("@id").join(hits, on="@id", how="left")
    loose = tagged.filter(pl.col("criterio").is_null())
    ok = loose.height == 0 and loose_rows.height == 0 and schema["so_a"] == [] and schema["so_b"] == sorted(marks) and not schema["tipos"]
    return {"linhas_so_num_lado": only.height, "linhas_sem_causa": loose_rows.rows(), "colunas_comparadas": len(columns), "celulas": cells.height,
            "por_criterio": dict(sorted(tagged.group_by(pl.col("criterio").fill_null("sem_causa")).len().iter_rows())),
            "sem_causa_por_coluna": loose.group_by("coluna").len().sort("coluna").rows(), "exemplos_sem_causa": loose.head(30).rows(), "esquema": schema, "ok": ok}


def origin_proof() -> dict:
    """O painel de origem: o manifest da base cita o painel e os documentos da rodada3 (scale_panel, documents) e a formação B aprovada, e o da formação B cita o painel da
    rodada3, todos com o sha256 do recibo; nenhum insumo nem texto da configuração usada cita a cadeia antiga (comum.STALE)."""
    release = receipt()["sha256"]
    inputs = {norm(k): v for k, v in json.loads((B / "manifest.json").read_text("utf8"))["inputs"].items()}
    formation = {norm(k): v for k, v in json.loads((FORMATION / "B/resultado/manifest.json").read_text("utf8"))["inputs"].items()}
    find = lambda table, tail: [v for k, v in table.items() if k.endswith(tail)]
    panel_tail, documents_tail = "data/live/rodada3/painel_fundamentos.parquet", "data/live/rodada3/documentos.parquet"
    approved = approved_formation()["sha256"]["painel_B"]
    used = json.loads((B / "config_used.json").read_text("utf8"))
    out = {"base_painel": find(inputs, panel_tail), "base_documentos": find(inputs, documents_tail), "formacao_painel": find(formation, panel_tail),
           "base_formacao_B": find(inputs, "rodada3_formacao/b/resultado/painel_formacao.parquet"),
           "recibo": {"painel": release["painel_fundamentos.parquet"], "documentos": release["documentos.parquet"]}, "painel_B_aprovado": approved,
           "cadeia_antiga_no_manifesto": sorted(k for k in inputs if stale(k)), "cadeia_antiga_na_configuracao": stale(used) + stale(json.loads((RUN_BASE / "base.json").read_text("utf8")))}
    out["ok"] = (out["base_painel"] == [release["painel_fundamentos.parquet"]] and out["base_documentos"] == [release["documentos.parquet"]]
                 and out["formacao_painel"] == [release["painel_fundamentos.parquet"]] and out["base_formacao_B"] == [approved]
                 and not out["cadeia_antiga_no_manifesto"] and not out["cadeia_antiga_na_configuracao"])
    return out


def limits_over(path: Path, cells: pl.DataFrame) -> pl.DataFrame:
    """Os limites acima de 10% que a trava-mestra achou, com as células classificadas da formação na mesma data: a lista que se confere antes de escrever WINSOR_EXCEPTIONS."""
    limits = pl.read_csv(path, infer_schema_length=0)
    over = limits.filter(pl.col("situacao") == "acima_do_limite")
    date = next((c for c in ("signal_date", "formation_date") if c in over.columns), None)
    if over.is_empty() or date is None:
        return over
    by_date = (cells.filter(pl.col("tabela") == PANEL_TABLE).group_by("formation_date", "classe", "regra").agg(pl.col("company_id").n_unique().alias("n"))
               .sort("formation_date", "classe").group_by("formation_date").agg(
                   pl.concat_str(pl.col("classe"), pl.lit(":"), pl.col("regra").fill_null("-"), pl.lit(" ("), pl.col("n").cast(pl.String), pl.lit(" companhias)")).str.join("; ")
                   .alias("celulas_classificadas_da_data")))
    return over.with_columns(pl.col(date).str.slice(0, 10).alias("@data")).join(by_date, left_on="@data", right_on="formation_date", how="left").drop("@data")


def main():
    (O / "trava.json").unlink(missing_ok=True)  # um resumo anterior nunca sobrevive a esta execução: copiar.py só lê o desta
    decisions()
    approved_formation()
    approved_layers()
    protected = {k: sha(ROOT / k) for k in PROTECTED}
    if protected != PROTECTED:
        raise SystemExit("um arquivo protegido mudou: pare e confira")
    m = bloco8()
    cfg = json.loads((B / "config_used.json").read_text("utf8"))
    columns = list(pl.read_parquet_schema(B / "base_principal.parquet"))
    map_ = column_map(m, cfg, columns)
    every = sorted({s for v in map_.values() for s in v})
    CAUSES.mkdir(parents=True, exist_ok=True)
    (OUT / "mestra").mkdir(exist_ok=True)
    for p in CAUSES.glob("*.csv"):  # causas de uma execução anterior nunca sobrevivem
        p.unlink()
    every_causes, extras = causes(m, cfg, every)
    by_row, by_statement = admitted(extras, every)
    row_info = base_rows(m, by_row, by_statement, set(every))
    lock = config(m, every_causes, row_info, cfg, map_)
    path = OUT / "configuracao.json"
    write_json(path, lock)
    r = run(path)
    checks = {c["checagem"]: c for c in r["checagens"]}
    mestra = Path(lock["output"])
    table = pl.read_csv(mestra / "trava_mestra_celulas.csv", infer_schema_length=0)
    over = limits_over(mestra / "trava_mestra_limites.csv", extras["celulas"])
    over.write_csv(OUT / "limites_acima_de_10pct.csv")
    outside_growth = extras["crescimento_fora_da_smartfit"]
    res = {"decisoes": decisions(), "tudo_ok": r["tudo_ok"], "checagens": {k: v["situacao"] for k, v in checks.items()},
           "linhas": {k: checks["linhas"][k] for k in ("novas", "retiradas", "sem_causa")}, "linhas_com_causa_derivada": {d: {k: v[k] for k in ("linhas", "com_causa")}
                                                                                                                       for d, v in row_info.items()},
           "celulas_por_causa": dict(sorted(table.group_by(pl.col("causa").fill_null(pl.col("situacao"))).len().iter_rows())),
           "fora_das_causas": table.filter(~pl.col("situacao").is_in(["com_causa", "recalculado"])).group_by("coluna", "situacao").len().sort("coluna").rows(),
           "causas_sem_celula": r["causas_sem_celula"], "limites_acima_de_10pct": over.height, "excecoes_de_limite": WINSOR_EXCEPTIONS,
           "crescimento_fora_da_smartfit": outside_growth.rows(), "marcas_5c": {"ligadas": MARCAS_5C, "colunas_declaradas": lock["declared_columns"]["added"]}}
    rows_ok = pl.concat([extras["troca"].select(KEY), *[pl.read_csv(v["arquivo"], infer_schema_length=0).select(KEY) for v in row_info.values()]]).unique()
    res["observacoes_auditadas"] = audited_rows(m, map_, by_row, by_statement, rows_ok)
    res["painel_de_origem"] = origin_proof()
    ok = r["tudo_ok"] and res["observacoes_auditadas"]["ok"] and res["painel_de_origem"]["ok"] and not outside_growth.height
    res["tudo_ok"] = ok
    res["sha256"] = {**{n: sha(B / n) for n in BASE_FILES}, "base.json": sha(RUN_BASE / "base.json")}
    if (RUN_BASE / CORRECTIONS_NAME).exists():
        res["sha256"][CORRECTIONS_NAME] = sha(RUN_BASE / CORRECTIONS_NAME)
    res["sha256_causas"] = {p.name: sha(p) for p in sorted(CAUSES.glob("*.csv"))}
    write_json(O / "trava.json", res)
    print(json.dumps(res, ensure_ascii=False, default=str)[:6000])
    if not ok:
        sys.exit("a base nova difere da viva_20261125_auditoria além das causas (trava.json, trava/mestra e trava/limites_acima_de_10pct.csv)")


if __name__ == "__main__":
    main()
