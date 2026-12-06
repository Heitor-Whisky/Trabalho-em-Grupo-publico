"""Passo 11: as camadas da trilha da base viva sobre a rodada da rodada4, por marketdata/live/base.py (as mesmas funções da base da rodada3, data/research/
base_viva_rodada3_20261201/montar.py), comparadas com as que a capunica_base leu.

Executar da raiz, depois de comparar_formacao.py: python data/audits/rodada4_20261205/camadas.py
O mecanismo: além do painel, a base lê quatro camadas: a linhagem das variáveis das regressoras (metadados.parquet), as revisões conhecidas e não usadas por linha, o catálogo
da regra B3 (equivalencia_escopo_b3*.csv) e as marcas por linha (marcas.csv). Elas são refeitas sobre:
- a linhagem publicada da rodada4 (data/live/rodada4/linhagem_pit.parquet) e a trilha completa da rodada (C:/motor_execucoes/vivo_rodada4/pit/reintegrado, com
  calculation_json), provada igual à publicada em toda coluna publicada (depois de trocar os documentos citados só pelo número pela chave completa, como a publicação, com a
  mesma reserva: um número ausente da lista do PIT é procurado na lista do reapresentado da rodada, configs/run_restated.json, e só vale como versão substituída;
  release.cited_documents);
- os documentos da rodada4, as contas candidatas de configs/run_pit.json da rodada e as formações novas (aprovadas por comparar_formacao.py);
- as fontes curadas do Bloco 8, com live_capitalization = as do Bloco 8 + o log da auditoria + o log da marca da regra b da capunica (marcas/log_marca.csv: as linhas da
  única que mudaram de valor e as 22 da auditoria). Assim capitalizacao_viva_corrigida sai como na capunica_base (regra b, decisão de 05/12/2026), e curadoria_pendente
  e as marcas 5c (documents = documentos da rodada4) como na rodada3.
Cada camada é comparada, campo a campo, com a que a capunica_base leu (metadados, revisões e catálogo B3 da base_viva_rodada3_20261201; marcas.csv da
viva_20261125_capunica), e cada diferença ganha uma classe (base_comum.classify_layer e classify_marks): so_ordem, regra, metadado_da_regra, herdada ou inesperada. As
colunas têm de ser as mesmas, na mesma ordem. Qualquer inesperada reprova.
Saídas: as camadas em C:/motor_execucoes/vivo_rodada4_base/camadas (que não pode existir), e base_viva/camadas/{diferencas_camadas.csv, relatorio.json}.
"""
import importlib.util
import json
import sys

import polars as pl

from base_comum import (B_O, DOCUMENTS, LAYER_ACCEPTED, LAYER_OUTPUTS, LINEAGE, LINEAGE_DERIVED, OLD_LAYERS_B8, PANEL_CELLS, RUN_PIT, STAGES, TRAIL, approved_formation,
                        LAYER_INHERITED, LAYER_ORDER, classify_layer, classify_marks, curated_report_check, exception_keys, field_diff, guard_published, is_order_only, layer_digests)
from comum import (AUDIT_LOG, CAP_LOG, CELL, DERIVED, DIRECT, FOLLOW, FORMATION, KEY, LAYERS, NO_CAUSE, OLD_LAYERS, OLD_MARKS, PK, ROOT, RULE_FILE, RULE_ID, RUN, assert_writable,
                   read_json, rel, require_snapshot, sha, write_json)

from marketdata.live import base, release as live_release, rules as rule_files

BATCH = 40
RUN_RESTATED = RUN / "configs/run_restated.json"  # a lista de documentos do reapresentado: a reserva da publicação para as versões substituídas citadas só pelo número
DIFF = {"camada": pl.String, "company_id": pl.String, "formation_date": pl.String, "reference_date": pl.String, "variable": pl.String, "campo": pl.String,
        "antes": pl.String, "depois": pl.String, "classe": pl.String, "regra": pl.String}


def bloco8():
    spec = importlib.util.spec_from_file_location("montar_bloco8__rodada4", OLD_LAYERS_B8 / "montar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def accounts() -> list:
    from pathlib import Path

    stages = {s["name"]: Path(s["accounts"]) for s in read_json(RUN_PIT)["stages"]}
    missing = [s for s in STAGES if s not in stages or not stages[s].exists()]
    if missing:
        raise SystemExit(f"contas candidatas ausentes na rodada: {missing}")
    return [stages[s] for s in STAGES]


def same_trail() -> dict:
    columns = list(pl.read_parquet_schema(LINEAGE))
    if set(columns) - set(pl.read_parquet_schema(TRAIL)) or set(pl.read_parquet_schema(TRAIL)) - set(columns) != set(live_release.LINEAGE_LEFT_OUT):
        raise SystemExit("as colunas da trilha da rodada não são as da linhagem publicada mais calculation_json")
    from pathlib import Path

    keys = live_release.document_keys(TRAIL, DOCUMENTS, Path(read_json(RUN_RESTATED)["documents"]))  # a mesma reserva de release.build
    companies = pl.scan_parquet(LINEAGE).select("company_id").unique().collect()["company_id"].sort().to_list()
    if companies != pl.scan_parquet(TRAIL).select("company_id").unique().collect()["company_id"].sort().to_list():
        raise SystemExit("a trilha da rodada e a linhagem publicada têm companhias diferentes")
    cells, bad = 0, []
    for start in range(0, len(companies), BATCH):
        part = companies[start:start + BATCH]
        a = pl.scan_parquet(LINEAGE).filter(pl.col("company_id").is_in(part)).collect().sort(CELL)
        b = pl.scan_parquet(TRAIL).select(columns).filter(pl.col("company_id").is_in(part)).collect()
        if keys:
            bare = pl.col("component_documents").list.eval(pl.element().is_in(list(keys))).list.any()
            fixed = pl.col("component_documents").list.eval(pl.element().replace(keys)).list.unique().list.sort()
            b = b.with_columns(pl.when(bare).then(fixed).otherwise(pl.col("component_documents")).alias("component_documents"))
        if not a.equals(b.sort(CELL)):
            bad += part
        cells += a.height
    if bad:
        raise SystemExit(f"a trilha da rodada difere da linhagem publicada da rodada4 nas companhias {bad[:10]}")
    return {"celulas": cells, "documentos_citados_so_pelo_numero": len(keys)}


def covered(diff: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """As células (company_id, reference_date, variable) de ``diff`` cobertas pela regra da rodada4 pelas células do painel (visão PIT) cuja classe é excecao, acompanha ou
    derivada: variável direta só na própria célula; derivada com a fonte mudada na mesma data ou nos meses da regra (revenue_ttm_yoy segue revenue_ttm)."""
    cells = pl.read_csv(PANEL_CELLS, infer_schema_length=0).filter(pl.col("classe").is_in([DIRECT, FOLLOW, DERIVED]) & ~pl.col("coluna").str.ends_with("_restated"))
    sources = cells.select(*PK, pl.col("coluna").alias("variable")).unique()
    keys = diff.select(CELL).unique()
    if not keys.height:
        return keys
    rules = [{**rule, "derivadas": {**rule.get("derivadas", {}), **LINEAGE_DERIVED}}]
    marked = rule_files.attach_cells(keys, rules, sources)
    direct = rule_files.attach(keys, "variable", rules, "variaveis").rename({"regra": "@direta"})
    own = sources.with_columns(pl.lit(True).alias("@propria"))
    m = marked.join(direct, on=CELL, how="left").join(own, on=CELL, how="left")
    keep = pl.col("regra").is_not_null() & ~((pl.col("regra") == pl.col("@direta")) & ~pl.col("@propria").fill_null(False))
    return m.filter(keep).select(CELL)


def main():
    guard_published()
    formation = approved_formation()
    require_snapshot()
    out = B_O / "camadas"
    assert_writable(LAYERS, out)
    if LAYERS.exists():
        raise SystemExit(f"{LAYERS} já existe: apague-a só com autorização do pesquisador (LEIA_ME.md, 'Se algo falhar')")
    out.mkdir(parents=True, exist_ok=True)
    for name in ("relatorio.json", "diferencas_camadas.csv"):
        (out / name).unlink(missing_ok=True)
    rule = rule_files.load([RULE_FILE], ROOT)[0]
    m = bloco8()
    trail = same_trail()
    cfg = json.loads(m.CONFIG.read_text("utf8"))
    acc = accounts()
    formation_b, formation_a = FORMATION / "B/resultado/painel_formacao.parquet", FORMATION / "A/resultado/painel_formacao.parquet"
    lineage = base.lineage(LINEAGE, base.lineage_variables(cfg))
    revisions = base.known_revisions(formation_b, lineage, DOCUMENTS)
    catalog, tested = base.scope_equivalence(TRAIL, lineage, acc, DOCUMENTS)
    conflicts = base.ttm_conflicts(TRAIL)
    sources = base.FlagSources(**{**m.SOURCES.__dict__, "live_capitalization": (*m.SOURCES.live_capitalization, AUDIT_LOG, CAP_LOG), "documents": DOCUMENTS})
    marks, report = base.row_flags(formation_b, TRAIL, revisions, sources, conflicts)
    marks_a, _ = base.row_flags(formation_a, TRAIL, base.known_revisions(formation_a, lineage, DOCUMENTS), sources, conflicts)
    if not marks.equals(marks_a):
        raise SystemExit("as marcas da formação A diferem das da B")
    keys = exception_keys()
    read_csv = lambda p: pl.read_csv(p, infer_schema_length=0)
    lineage_diff = field_diff(pl.read_parquet(OLD_LAYERS / "metadados.parquet"), lineage, CELL)
    lineage_cls = classify_layer(lineage_diff, covered(lineage_diff, rule), keys, "metadados")
    scope = []
    for name, frame in (("equivalencia_escopo_b3.csv", catalog), ("equivalencia_escopo_b3_teste.csv", tested.unique(CELL, keep="first"))):
        old = read_csv(OLD_LAYERS / name)
        new = pl.read_csv(frame.write_csv().encode(), infer_schema_length=0)
        d = field_diff(old.unique(CELL, keep="first") if name.endswith("teste.csv") else old, new, CELL)
        scope.append(classify_layer(d, covered(d, rule), keys, name.removesuffix(".csv")))
    rev_key = ["company_id", "formation_date", "variable", "documento_usado"]
    rev_old, rev_new = read_csv(OLD_LAYERS / "revisoes_conhecidas_por_linha.csv"), pl.read_csv(revisions.write_csv().encode(), infer_schema_length=0)
    rev_diff = field_diff(rev_old, rev_new, rev_key).join(pl.concat([rev_old, rev_new]).select(*rev_key, "reference_date").unique(rev_key, keep="first"), on=rev_key, how="left")
    accepted_cells = lineage_cls.filter(pl.col("classe").is_in(list(LAYER_ACCEPTED))).select(CELL).unique().with_columns(pl.lit(True).alias("@aceita"))
    key_rows = keys.with_columns(pl.lit(True).alias("@chave"))
    rev = rev_diff.join(accepted_cells, on=CELL, how="left").join(key_rows, on=PK, how="left")
    order = pl.struct("antes", "depois").map_elements(lambda r: is_order_only(r["antes"], r["depois"]), return_dtype=pl.Boolean)
    hit = pl.col("@aceita").fill_null(False) | pl.col("@chave").fill_null(False)
    rev_cls = rev.select(pl.lit("revisoes_conhecidas_por_linha").alias("camada"), "company_id", "formation_date", "reference_date", "variable",
                         pl.concat_str(pl.lit("documento_usado="), pl.col("documento_usado").fill_null(""), pl.lit("; "), pl.col("campo")).alias("campo"), "antes", "depois",
                         pl.when(order).then(pl.lit(LAYER_ORDER)).when(hit).then(pl.lit(LAYER_INHERITED)).otherwise(pl.lit(NO_CAUSE)).alias("classe"),
                         pl.when(hit & ~order).then(pl.lit(RULE_ID)).otherwise(pl.lit(None, pl.String)).alias("regra"))
    references = pl.read_parquet(formation_b, columns=[*KEY, "reference_date"]).select(
        "company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10), pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    old_marks = read_csv(OLD_MARKS)
    new_marks = pl.read_csv(marks.write_csv().encode(), infer_schema_length=0)
    marks_cls = classify_marks(field_diff(old_marks, new_marks, KEY), references, keys,
                               rev_cls.filter(pl.col("classe").is_in(list(LAYER_ACCEPTED))).select(KEY))
    differences = pl.concat([d.select([c for c in DIFF if c in d.columns]).with_columns(*[pl.lit(None, t).alias(c) for c, t in DIFF.items() if c not in d.columns])
                             .select(list(DIFF)).cast(DIFF) for d in (lineage_cls, *scope, rev_cls, marks_cls)]).sort("camada", "company_id", "reference_date", "variable")
    differences.write_csv(out / "diferencas_camadas.csv")
    loose = differences.filter(~pl.col("classe").is_in(list(LAYER_ACCEPTED)))
    old_report = read_json(OLD_LAYERS / "relatorio.json")
    curated = curated_report_check(report, old_report.get("chaves_curadas_sem_linha") or {}, pl.read_csv(CAP_LOG, infer_schema_length=0))
    curated_same = curated["ok"]
    outputs = {"metadados.parquet": lineage, "revisoes_conhecidas_por_linha.csv": revisions, "equivalencia_escopo_b3.csv": catalog,
               "equivalencia_escopo_b3_teste.csv": tested, "marcas.csv": marks}
    LAYERS.mkdir(parents=True)
    for name, frame in outputs.items():
        if name.endswith(".parquet"):
            frame.write_parquet(LAYERS / name, compression="zstd")
        else:
            (LAYERS / name).write_text(frame.write_csv(), encoding="utf8", newline="")
    if list(outputs) != list(LAYER_OUTPUTS):
        raise SystemExit("LAYER_OUTPUTS fora de ordem")
    flags = [c for c in marks.columns if c not in base.FK]
    require_snapshot()
    ok = not loose.height and curated_same
    rel_ = {"tudo_ok": ok, "trilha_igual_a_publicada": trail, "chaves_curadas_iguais_as_da_rodada3": curated,
            "marcas_verdadeiras": {c: int((new_marks[c] == "true").sum()) for c in flags},
            "marcas_verdadeiras_na_capunica": {c: int((old_marks[c] == "true").sum()) for c in flags if c in old_marks.columns},
            "diferencas_por_camada_e_classe": {f"{c}:{k}": n for c, k, n in differences.group_by("camada", "classe").len().sort("camada", "classe").iter_rows()},
            "inesperadas": loose.head(50).rows(), "celulas_ttm_divergentes": conflicts.height,
            "fontes": {"trilha": rel(TRAIL), "linhagem": rel(LINEAGE), "documentos": rel(DOCUMENTS), "log_marca": {"caminho": rel(CAP_LOG), "sha256": sha(CAP_LOG)},
                       "log_auditoria": {"caminho": rel(AUDIT_LOG), "sha256": sha(AUDIT_LOG)}, "contas": [str(p) for p in acc]},
            "formacao": formation["sha256"], "sha256": layer_digests()}
    write_json(out / "relatorio.json", rel_)
    print(json.dumps({"tudo_ok": ok, "diferencas": rel_["diferencas_por_camada_e_classe"], "inesperadas": loose.height}, ensure_ascii=False, default=str))
    if not ok:
        sys.exit("camada com diferença inesperada ou chaves curadas diferentes (base_viva/camadas/relatorio.json e diferencas_camadas.csv)")


if __name__ == "__main__":
    main()
