"""Etapas 6a e 6: as camadas da trilha da base nova. Cópia fiel de data/audits/rodada5_base_20261212/controle_marcas_rodada5.py (``controle``) e
camadas.py (``main``), sem o montar.py do Bloco 8: a configuração da linhagem e as tabelas curadas das marcas, que ele dava, vêm da configuração da
cadeia (``configuracao_da_linhagem``, ``fontes_marcas``, ``log_auditoria``, ``log_marca``).

O mecanismo: além do painel, a base lê quatro camadas: a linhagem das variáveis das regressoras (metadados.parquet), as revisões conhecidas e não
usadas por linha, o catálogo da regra B3 (equivalencia_escopo_b3*.csv) e as marcas por linha (marcas.csv). Elas são refeitas, com as mesmas
funções (marketdata/live/base.py) e as mesmas fontes curadas da base anterior, sobre:
- a linhagem publicada do painel novo e a trilha completa da rodada (<rodada>/pit/reintegrado), provada igual à publicada (com a mesma reserva da
  publicação para versões substituídas citadas só pelo número);
- os documentos do painel novo, as contas candidatas da rodada e as formações novas (aprovadas pela etapa 5).
Controle (``controle``, num processo próprio: a etapa inteira passava do teto de memória): as mesmas funções sobre a rodada anterior
(``rodada_anterior``) e a formação B da base anterior refazem, byte a byte, as marcas que a base anterior leu. Assim, toda diferença entre as camadas
vem da trilha, não do código.
Cada diferença ganha uma classe:
- so_ordem: lista com os mesmos itens noutra ordem;
- documento_novo: qualquer campo numa companhia com documento novo;
- regra: o valor (campo value) mudou numa célula coberta por uma regra do recibo (rules.attach_cells sobre as fontes que a publicação marcou,
  fontes_mudadas.parquet; uma regra sem marca só cobre pela própria célula);
- metadado_da_regra: outro campo mudou numa célula coberta, ou numa demonstração com fonte marcada;
- herdada (marcas): uma marca de TTM numa linha cuja demonstração tem fonte marcada, ou revisao_conhecida_nao_usada numa linha com diferença aceita
  das revisões;
- inesperada: o resto, que reprova.
Saídas: as camadas em <staging>/camadas (que não pode existir), e camadas/{controle.json, diferencas_camadas.csv, relatorio.json}.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.cadeia_base.celulas_painel import IDENTITY as CELLS_IDENTITY
from marketdata.cadeia_base.comum import (CAPITALIZATION_MARKS, CARRIED_MARKS, CELL, KEY, LAYER_ACCEPTED, LAYER_INHERITED, LAYER_META, LAYER_NEW_DOCS, LAYER_ORDER, LAYER_OUTPUTS, LAYER_RULE,
                                          NO_CAUSE, PK, STAGES, TTM_MARKS, approved, approved_preflight, assert_writable, field_diff, guard_published, identity, is_order_only,
                                          modules, read_json, rel, sha, write_json)
from marketdata.cadeia_base.formacao import approved_formation
from marketdata.live import base, release as live_release, rules as rule_files

IDENTITY = ("comum", "config", "camadas")
CONTROL_IDENTITY = ("comum", "config", "camadas")
BATCH = 40
DIFF = {"camada": pl.String, "company_id": pl.String, "formation_date": pl.String, "reference_date": pl.String, "variable": pl.String, "campo": pl.String,
        "antes": pl.String, "depois": pl.String, "classe": pl.String, "regra": pl.String}




def accounts(run_pit: Path) -> list:
    stages = {s["name"]: Path(s["accounts"]) for s in read_json(run_pit)["stages"]}
    missing = [s for s in STAGES if s not in stages or not stages[s].exists()]
    if missing:
        raise SystemExit(f"contas candidatas ausentes na rodada: {missing}")
    return [stages[s] for s in STAGES]


def same_trail(c) -> dict:
    columns = list(pl.read_parquet_schema(c.LINEAGE))
    if set(columns) - set(pl.read_parquet_schema(c.TRAIL)) or set(pl.read_parquet_schema(c.TRAIL)) - set(columns) != set(live_release.LINEAGE_LEFT_OUT):
        raise SystemExit("as colunas da trilha da rodada não são as da linhagem publicada mais calculation_json")
    keys = live_release.document_keys(c.TRAIL, c.DOCUMENTS, Path(read_json(c.RUN_RESTATED)["documents"]))
    companies = pl.scan_parquet(c.LINEAGE).select("company_id").unique().collect()["company_id"].sort().to_list()
    if companies != pl.scan_parquet(c.TRAIL).select("company_id").unique().collect(engine="streaming")["company_id"].sort().to_list():
        raise SystemExit("a trilha da rodada e a linhagem publicada têm companhias diferentes")
    cells, bad = 0, []
    for start in range(0, len(companies), BATCH):
        part = companies[start:start + BATCH]
        a = pl.scan_parquet(c.LINEAGE).filter(pl.col("company_id").is_in(part)).collect().sort(CELL)
        b = pl.scan_parquet(c.TRAIL).select(columns).filter(pl.col("company_id").is_in(part)).collect(engine="streaming")
        if keys:
            bare = pl.col("component_documents").list.eval(pl.element().is_in(list(keys))).list.any()
            fixed = pl.col("component_documents").list.eval(pl.element().replace(keys)).list.unique().list.sort()
            b = b.with_columns(pl.when(bare).then(fixed).otherwise(pl.col("component_documents")).alias("component_documents"))
        if not a.equals(b.sort(CELL)):
            bad += part
        cells += a.height
    if bad:
        raise SystemExit(f"a trilha da rodada difere da linhagem publicada da {c.LABEL} nas companhias {bad[:10]}")
    return {"celulas": cells, "documentos_citados_so_pelo_numero": len(keys)}


def sources(c) -> pl.DataFrame:
    """As fontes que a publicação do painel novo marcou (PIT): company_id, reference_date, variable, _marcas."""
    f = pl.read_parquet(c.PUBLICATION / "fontes_mudadas.parquet")
    return f.select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "variable", "_marcas")


def trail_marks(c, diff: pl.DataFrame, rules: list) -> pl.DataFrame:
    """As marcas de regra que a trilha da rodada5 carrega (calculation_json) nas células de ``diff`` e nas fontes das derivadas delas, pela função do motor
    (rules.lineage_marks): a publicação só marcou as fontes das células do painel; uma mudança só de metadado (documento relido na versão em vigor, por exemplo) tem a marca
    na trilha, não em fontes_mudadas."""
    keys = diff.select(CELL).unique().drop_nulls()
    if not keys.height:
        return pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "_marcas": pl.List(pl.String)})
    derived = pl.DataFrame([(n, s) for r in rules for n, spec in r.get("derivadas", {}).items() for s in spec["fontes"]], schema={"variable": pl.String, "_fonte": pl.String},
                           orient="row").unique()
    cells = pl.concat([keys, keys.join(derived, on="variable").select("company_id", "reference_date", pl.col("_fonte").alias("variable"))]).unique()
    out = []
    for start in range(0, cells["company_id"].n_unique(), BATCH):  # a trilha por lotes de companhias: calculation_json é grande
        part = cells.filter(pl.col("company_id").is_in(sorted(cells["company_id"].unique().to_list())[start:start + BATCH]))
        text = (pl.scan_parquet(c.TRAIL).filter(pl.col("company_id").is_in(part["company_id"].unique().to_list()) & pl.col("variable").is_in(part["variable"].unique().to_list()))
                .select("company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "variable", "calculation_json").collect(engine="streaming")
                .join(part, on=CELL, how="semi").select(*CELL, pl.col("calculation_json").fill_null("").alias("_texto")))
        out.append(rule_files.lineage_marks(text, rules))
        del text
    found = pl.concat(out)
    # a marca de uma fonte vale para a célula derivada (a regra cobre a derivada pela fonte marcada): attach_cells usa fontes com _marcas
    return found


def covered(diff: pl.DataFrame, rules: list, marked: pl.DataFrame) -> pl.DataFrame:
    """As células (company_id, reference_date, variable) de ``diff`` cobertas por uma regra do recibo: rules.attach_cells sobre as fontes marcadas; uma cobertura
    direta só vale na própria célula marcada (uma regra sem marca cobriria toda célula da variável pelo nome)."""
    keys = diff.select(CELL).unique()
    if not keys.height:  # sem diferença (o mundo sintético do CI): a coluna da regra vazia, que classify_layer lê
        return keys.with_columns(pl.lit(None, pl.String).alias("regra"))
    hit = rule_files.attach_cells(keys, rules, marked)
    direct = rule_files.attach(keys, "variable", rules, "variaveis").rename({"regra": "@direta"})
    own = marked.select(CELL).unique().with_columns(pl.lit(True).alias("@propria"))
    m = hit.join(direct, on=CELL, how="left").join(own, on=CELL, how="left")
    keep = pl.col("regra").is_not_null() & ~((pl.col("regra") == pl.col("@direta")) & ~pl.col("@propria").fill_null(False))
    return m.filter(keep).select(*CELL, "regra")


def classify_layer(diff: pl.DataFrame, cover: pl.DataFrame, statements: pl.DataFrame, new_docs: list, layer: str) -> pl.DataFrame:
    c = cover.unique(CELL).with_columns(pl.lit(True).alias("@coberta"))
    s = statements.select(PK).unique().with_columns(pl.lit(True).alias("@demonstracao"))
    d = diff.join(c, on=CELL, how="left").join(s, on=PK, how="left").with_columns(pl.col("@coberta").fill_null(False), pl.col("@demonstracao").fill_null(False))
    order = pl.struct("antes", "depois").map_elements(lambda r: is_order_only(r["antes"], r["depois"]), return_dtype=pl.Boolean)
    side = pl.col("campo").is_in(["linha nova", "linha retirada"])
    cls = (pl.when(pl.col("company_id").is_in(new_docs)).then(pl.lit(LAYER_NEW_DOCS)).when(side & pl.col("@coberta")).then(pl.lit(LAYER_RULE))
           .when(side).then(pl.lit(NO_CAUSE)).when(order).then(pl.lit(LAYER_ORDER))
           .when((pl.col("campo") == "value") & pl.col("@coberta")).then(pl.lit(LAYER_RULE))
           .when((pl.col("campo") != "value") & (pl.col("@coberta") | pl.col("@demonstracao"))).then(pl.lit(LAYER_META)).otherwise(pl.lit(NO_CAUSE)))
    return d.with_columns(pl.lit(layer).alias("camada"), cls.alias("classe"),
                          pl.when(cls.is_in([LAYER_RULE, LAYER_META])).then(pl.coalesce(pl.col("regra"), pl.lit("fonte marcada na demonstração")))
                          .otherwise(pl.lit(None, pl.String)).alias("regra")).drop("@coberta", "@demonstracao")


def classify_marks(diff: pl.DataFrame, references: pl.DataFrame, statements: pl.DataFrame, inherited: pl.DataFrame, new_docs: list) -> pl.DataFrame:
    s = statements.select(PK).unique().with_columns(pl.lit(True).alias("@demonstracao"))
    i = inherited.select(KEY).unique().with_columns(pl.lit(True).alias("@revisao"))
    d = diff.join(references, on=KEY, how="left").join(s, on=PK, how="left").join(i, on=KEY, how="left")
    side = pl.col("campo").is_in(["linha nova", "linha retirada"])
    order = pl.struct("antes", "depois").map_elements(lambda r: is_order_only(r["antes"], r["depois"]), return_dtype=pl.Boolean)
    hit = ((pl.col("campo").is_in(list(TTM_MARKS)) & pl.col("@demonstracao").fill_null(False))
           | ((pl.col("campo") == "revisao_conhecida_nao_usada") & pl.col("@revisao").fill_null(False)))
    cls = (pl.when(pl.col("company_id").is_in(new_docs)).then(pl.lit(LAYER_NEW_DOCS)).when(side).then(pl.lit(NO_CAUSE)).when(order).then(pl.lit(LAYER_ORDER))
           .when(hit).then(pl.lit(LAYER_INHERITED)).otherwise(pl.lit(NO_CAUSE)))
    return d.with_columns(pl.lit("marcas").alias("camada"), cls.alias("classe"),
                          pl.when(cls == LAYER_INHERITED).then(pl.lit("fonte marcada na demonstração")).otherwise(pl.lit(None, pl.String)).alias("regra")
                          ).drop("@demonstracao", "@revisao")


def read_csv_(path: Path) -> pl.DataFrame:
    return pl.read_csv(path, infer_schema_length=0)


def layer_digests(c) -> dict:
    out = {n: sha(c.LAYERS / n) for n in LAYER_OUTPUTS if (c.LAYERS / n).exists()}
    if (c.O / "camadas/diferencas_camadas.csv").exists():
        out["diferencas_camadas.csv"] = sha(c.O / "camadas/diferencas_camadas.csv")
    return out


def approved_layers(c) -> dict:
    formation = approved_formation(c)
    result = approved(c, "camadas/relatorio.json", modules(*IDENTITY))
    if result.get("sha256") != layer_digests(c) or result.get("formacao") != formation["sha256"]:
        raise SystemExit("a etapa das camadas não aprovou estas camadas sobre esta formação: rode-a de novo")
    return result






def main(c):
    guard_published(c)
    formation = approved_formation(c)
    out = c.O / "camadas"
    assert_writable(c, c.LAYERS, out)
    if c.LAYERS.exists():
        raise SystemExit(f"{c.LAYERS} já existe")
    out.mkdir(parents=True, exist_ok=True)
    for name in ("relatorio.json", "diferencas_camadas.csv"):
        (out / name).unlink(missing_ok=True)
    painel = approved(c, "conferencia_painel.json", modules(*CELLS_IDENTITY))
    new_docs = painel["companhias_com_documento_novo"]
    receipt = read_json(c.RECEIPT)
    rules = rule_files.load([Path(r["arquivo"]) for r in receipt["regras"]], c.ROOT)
    cfg = json.loads(c.LINEAGE_CONFIG.read_text("utf8"))
    ctrl = approved(c, "camadas/controle.json", modules(*CONTROL_IDENTITY))
    trail = same_trail(c)
    acc = accounts(c.RUN_PIT)
    formation_b, formation_a = c.FORMATION / "B/resultado/painel_formacao.parquet", c.FORMATION / "A/resultado/painel_formacao.parquet"
    lineage = base.lineage(c.LINEAGE, base.lineage_variables(cfg))
    revisions = base.known_revisions(formation_b, lineage, c.DOCUMENTS)
    catalog, tested = base.scope_equivalence(c.TRAIL, lineage, acc, c.DOCUMENTS)
    conflicts = base.ttm_conflicts(c.TRAIL)
    fs = c.flag_sources(c.DOCUMENTS)
    marks, report = base.row_flags(formation_b, c.TRAIL, revisions, fs, conflicts)
    marks_a, _ = base.row_flags(formation_a, c.TRAIL, base.known_revisions(formation_a, lineage, c.DOCUMENTS), fs, conflicts)
    if not marks.equals(marks_a):
        raise SystemExit("as marcas da formação A diferem das da B")
    marked = sources(c)
    old_lineage = pl.read_parquet(c.OLD_LAYERS / "metadados.parquet")
    lineage_diff = field_diff(old_lineage, lineage, CELL)
    del old_lineage
    scope_old = {n: read_csv_(c.OLD_LAYERS / n) for n in ("equivalencia_escopo_b3.csv", "equivalencia_escopo_b3_teste.csv")}
    scope_new = {"equivalencia_escopo_b3.csv": pl.read_csv(catalog.write_csv().encode(), infer_schema_length=0),
                 "equivalencia_escopo_b3_teste.csv": pl.read_csv(tested.unique(CELL, keep="first").write_csv().encode(), infer_schema_length=0)}
    scope_diff = {n: field_diff(scope_old[n].unique(CELL, keep="first") if n.endswith("teste.csv") else scope_old[n], scope_new[n], CELL) for n in scope_old}
    probe = pl.concat([lineage_diff.select(CELL), *[d.select(CELL) for d in scope_diff.values()]]).unique()
    from_trail = trail_marks(c, probe, rules)
    marked = (pl.concat([marked, from_trail]).group_by(CELL).agg(pl.col("_marcas").list.explode(keep_nulls=False, empty_as_null=False).unique().sort())
              .with_columns(pl.col("_marcas").cast(pl.List(pl.String))))
    statements = marked.select(PK).unique()
    read_csv = lambda p: pl.read_csv(p, infer_schema_length=0)
    lineage_cls = classify_layer(lineage_diff, covered(lineage_diff, rules, marked), statements, new_docs, "metadados")
    scope = []
    for name, d in scope_diff.items():
        scope.append(classify_layer(d, covered(d, rules, marked), statements, new_docs, name.removesuffix(".csv")))
    rev_key = ["company_id", "formation_date", "variable", "documento_usado"]
    rev_old, rev_new = read_csv(c.OLD_LAYERS / "revisoes_conhecidas_por_linha.csv"), pl.read_csv(revisions.write_csv().encode(), infer_schema_length=0)
    rev_diff = field_diff(rev_old, rev_new, rev_key).join(pl.concat([rev_old, rev_new]).select(*rev_key, "reference_date").unique(rev_key, keep="first"), on=rev_key, how="left")
    accepted_cells = lineage_cls.filter(pl.col("classe").is_in(list(LAYER_ACCEPTED))).select(CELL).unique().with_columns(pl.lit(True).alias("@aceita"))
    stmt = statements.with_columns(pl.lit(True).alias("@demonstracao"))
    rev = rev_diff.join(accepted_cells, on=CELL, how="left").join(stmt, on=PK, how="left")
    order = pl.struct("antes", "depois").map_elements(lambda r: is_order_only(r["antes"], r["depois"]), return_dtype=pl.Boolean)
    hit = pl.col("@aceita").fill_null(False) | pl.col("@demonstracao").fill_null(False)
    rev_cls = rev.select(pl.lit("revisoes_conhecidas_por_linha").alias("camada"), "company_id", "formation_date", "reference_date", "variable",
                         pl.concat_str(pl.lit("documento_usado="), pl.col("documento_usado").fill_null(""), pl.lit("; "), pl.col("campo")).alias("campo"), "antes", "depois",
                         pl.when(pl.col("company_id").is_in(new_docs)).then(pl.lit(LAYER_NEW_DOCS)).when(order).then(pl.lit(LAYER_ORDER)).when(hit)
                         .then(pl.lit(LAYER_INHERITED)).otherwise(pl.lit(NO_CAUSE)).alias("classe"),
                         pl.when(hit & ~order).then(pl.lit("fonte marcada na demonstração")).otherwise(pl.lit(None, pl.String)).alias("regra"))
    references = pl.read_parquet(formation_b, columns=[*KEY, "reference_date"]).select(
        "company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10), pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    old_marks = read_csv(c.OLD_LAYERS / "marcas.csv")
    marks = carry_marks(c, marks, old_marks)
    new_marks = pl.read_csv(marks.write_csv().encode(), infer_schema_length=0)
    marks_cls = classify_marks(field_diff(old_marks, new_marks, KEY), references, statements,
                               rev_cls.filter(pl.col("classe").is_in(list(LAYER_ACCEPTED))).select(KEY), new_docs)
    differences = pl.concat([d.select([c for c in DIFF if c in d.columns]).with_columns(*[pl.lit(None, t).alias(c) for c, t in DIFF.items() if c not in d.columns])
                             .select(list(DIFF)).cast(DIFF) for d in (lineage_cls, *scope, rev_cls, marks_cls)]).sort("camada", "company_id", "reference_date", "variable")
    differences.write_csv(out / "diferencas_camadas.csv")
    loose = differences.filter(~pl.col("classe").is_in(list(LAYER_ACCEPTED)))
    # As chaves curadas sem linha de formação (relatório de row_flags) contra as do controle: iguais, salvo as contagens de células de TTM (registradas).
    ttm_counts = ("ttm_perimetro_misto_celulas", "ttm_quebra_apresentacao_celulas")
    norm_ = lambda v: json.loads(json.dumps(v, default=str))
    a, b = norm_(ctrl["relatorio"]), norm_(report)
    curated = {"chaves_diferentes": sorted(k for k in set(a) | set(b) if k not in ttm_counts and a.get(k) != b.get(k)),
               "contagens_ttm": {k: [a.get(k), b.get(k)] for k in ttm_counts}}
    curated["ok"] = not curated["chaves_diferentes"]
    outputs = {"metadados.parquet": lineage, "revisoes_conhecidas_por_linha.csv": revisions, "equivalencia_escopo_b3.csv": catalog,
               "equivalencia_escopo_b3_teste.csv": tested, "marcas.csv": marks}
    flags = [c for c in marks.columns if c not in base.FK]
    ok = not loose.height and curated["ok"]
    if ok:  # só a camada aprovada vai para o staging: uma reprovada não deixa pasta a apagar
        c.LAYERS.mkdir(parents=True)
        for name, frame in outputs.items():
            if name.endswith(".parquet"):
                frame.write_parquet(c.LAYERS / name, compression="zstd")
            else:
                (c.LAYERS / name).write_text(frame.write_csv(), encoding="utf8", newline="")
    rel_ = {"tudo_ok": ok, f"controle_{c.OLD_RUN_LABEL}": {f"marcas_iguais_as_da_{c.PREVIOUS}": ctrl[f"marcas_iguais_as_da_{c.PREVIOUS}"]}, "trilha_igual_a_publicada": trail,
            "chaves_curadas_iguais_as_do_controle": curated, "relatorio_row_flags": norm_(report),
            "marcas_verdadeiras": {f: int((new_marks[f] == "true").sum()) for f in flags},
            f"marcas_verdadeiras_na_{c.PREVIOUS}": {f: int((old_marks[f] == "true").sum()) for f in flags if f in old_marks.columns},
            "diferencas_por_camada_e_classe": {f"{a}:{k}": n for a, k, n in differences.group_by("camada", "classe").len().sort("camada", "classe").iter_rows()},
            "inesperadas": loose.head(50).rows(), "inesperadas_por_camada_e_campo": loose.group_by("camada", "campo").len().sort("len", descending=True).head(30).rows(),
            "celulas_ttm_divergentes": conflicts.height, "celulas_com_marca_de_regra_na_trilha": from_trail.height,
            "fontes": {"trilha": rel(c, c.TRAIL), "linhagem": rel(c, c.LINEAGE), "documentos": rel(c, c.DOCUMENTS), "log_marca": {"caminho": rel(c, c.CAP_LOG), "sha256": sha(c.CAP_LOG)},
                       "log_auditoria": {"caminho": rel(c, c.AUDIT_LOG), "sha256": sha(c.AUDIT_LOG)}, "contas": [rel(c, p) for p in acc]},
            "formacao": formation["sha256"], "sha256": layer_digests(c), "identidade": identity(c, *modules(*IDENTITY))}
    write_json(out / "relatorio.json", rel_)
    print(json.dumps({"tudo_ok": ok, "diferencas": rel_["diferencas_por_camada_e_classe"], "inesperadas": loose.height,
                      "inesperadas_por_campo": rel_["inesperadas_por_camada_e_campo"], "curadas": curated}, ensure_ascii=False, default=str)[:5000])
    if not ok:
        sys.exit("camada com diferença inesperada ou chaves curadas diferentes (camadas/relatorio.json e diferencas_camadas.csv)")


def carry_marks(c, marks: pl.DataFrame, old: pl.DataFrame) -> pl.DataFrame:
    """``marks`` com as marcas de passo próprio da base anterior (CARRIED_MARKS), por linha. Elas dependem do retorno da janela, que o painel novo não muda. Uma
    linha que a base anterior não tinha ainda não passou pela regra: só com o passo dos retornos ligado, que a refaz."""
    capital = [n for n in CAPITALIZATION_MARKS if n in old.columns]
    if capital:  # a linha nova sem correção na capitalização leva "false"; a corrigida pede o passo da capitalização, que refaz a coluna inteira com a data da prova
        corrected = marks.join(old, on=KEY, how="anti")
        corrected = corrected.filter(pl.col("capitalizacao_viva_corrigida") == "true") if "capitalizacao_viva_corrigida" in marks.columns else corrected
        if corrected.height and c.raw.get("capitalizacao_nova") is None:
            raise SystemExit(f"{corrected.height} linhas novas com a capitalização corrigida e sem {capital}, que só o passo capitalizacao_nova calcula: ligue-o "
                             f"({corrected.select(KEY).head(5).rows()})")
        marks = marks.join(old.select(*KEY, *capital), on=KEY, how="left", maintain_order="left").with_columns(pl.col(capital).fill_null("false"))
    names = [n for n in CARRIED_MARKS if n in old.columns]
    if not names:
        return marks
    if c.raw.get("mercado_estendido") is not None and c.raw.get("retornos_novos") is None:  # a janela que fecha tem linha antiga, mas o retorno dela é novo
        raise SystemExit(f"a base anterior já traz {names}: mercado_estendido fecha janelas que só o passo retornos_novos confere; ligue-o")
    fresh = marks.join(old, on=KEY, how="anti")
    if fresh.height and c.raw.get("retornos_novos") is None:
        raise SystemExit(f"{fresh.height} linhas novas sem {names}, que só o passo retornos_novos calcula: ligue-o ({fresh.select(KEY).head(5).rows()})")
    return marks.join(old.select(*KEY, *names), on=KEY, how="left", maintain_order="left").with_columns(pl.col(names).fill_null("false"))


def controle(c):
    guard_published(c)
    approved_preflight(c)
    out = c.O / "camadas"
    out.mkdir(parents=True, exist_ok=True)
    (out / "controle.json").unlink(missing_ok=True)
    cfg = json.loads(c.LINEAGE_CONFIG.read_text("utf8"))
    trail = c.OLD_RUN / "pit/reintegrado/analytical_long.parquet"
    documents = c.LIVE / c.OLD_RUN_LABEL / "documentos.parquet"
    formation_b = c.OLD_FORMATION / "B/resultado/painel_formacao.parquet"
    lineage = base.lineage(c.LIVE / c.OLD_RUN_LABEL / "linhagem_pit.parquet", base.lineage_variables(cfg))
    revisions = base.known_revisions(formation_b, lineage, documents)
    del lineage
    marks, report = base.row_flags(formation_b, trail, revisions, c.flag_sources(documents), base.ttm_conflicts(trail))
    old = pl.read_csv(c.OLD_LAYERS / "marcas.csv", infer_schema_length=0)
    carried = [n for n in (*CAPITALIZATION_MARKS, *CARRIED_MARKS) if n in old.columns]
    same = pl.read_csv(marks.write_csv().encode(), infer_schema_length=0).equals(old.drop(carried))
    result = {"tudo_ok": bool(same), f"marcas_iguais_as_da_{c.PREVIOUS}": bool(same), "relatorio": json.loads(json.dumps(report, default=str)),
              "fontes": {"trilha": trail.as_posix(), "formacao_B": formation_b.as_posix(), "marcas_antigas_sha256": sha(c.OLD_LAYERS / "marcas.csv")},
              "marcas_de_passo_proprio": carried,
              "identidade": identity(c, *modules(*CONTROL_IDENTITY))}
    write_json(out / "controle.json", result)
    print(json.dumps({"tudo_ok": result["tudo_ok"]}))
    if not same:
        sys.exit(f"controle: as funções de hoje sobre a {c.OLD_RUN_LABEL} não refazem as marcas que a {c.PREVIOUS} leu (o código mudou?)")

