"""Passo 5: as camadas da trilha da base viva sobre o release rodada3, por marketdata/live/base.py (as mesmas funções do Bloco 8, cujo controle em
data/audits/bloco8_20261126/base/controle_camadas.py prova que dão as saídas da v17 sobre as entradas da v17).

Executar da raiz, depois de comparar_formacao.py: python data/research/base_viva_rodada3_20261201/montar.py
O mecanismo: a base lê da trilha contábil, além do painel, quatro camadas: a linhagem das variáveis das regressoras (metadados.parquet: valor, disponibilidade, escopos e
documentos de cada célula), as revisões conhecidas e não usadas por linha, o catálogo da regra B3 (equivalencia_escopo_b3*.csv) e as marcas por linha (marcas.csv). Com o
painel novo, as quatro são refeitas sobre a rodada da rodada3:
- a linhagem lê a linhagem publicada (data/live/rodada3/linhagem_pit.parquet); as rotas de TTM, a regra B3 e as marcas leem a trilha completa da rodada
  (C:/motor_execucoes/vivo_rodada3/pit/reintegrado, com calculation_json, que o release não publica), provada igual à publicada em todas as colunas publicadas, depois de trocar
  os documentos citados só pelo número pela chave completa (marketdata/live/release.document_keys, o que a publicação faz); as contas candidatas são as que
  configs/run_pit.json da rodada cita;
- os documentos são os do release (data/live/rodada3/documentos.parquet, sem as versões retiradas da Smart Fit);
- as formações são as novas (C:/motor_execucoes/rodada3_formacao, aprovadas por comparar_formacao.py); as marcas sobre a formação A têm de sair iguais às da B;
- as fontes curadas são as do Bloco 8 mais o log da auditoria em live_capitalization (como o montar.py da auditoria), conferidas pelo sha256 dos manifestos; com MARCAS_5C,
  FlagSources.documents = documentos da rodada3 liga as três marcas da frente 5c (PLAN_MARKS), colunas novas no fim do marcas.csv.
Cada saída é comparada com a camada antiga (metadados, revisões e catálogo B3 de base_viva_bloco8_20261126; marcas de base_viva_auditoria_20261128), e cada diferença é
classificada em diferencas_camadas.csv:
- smartfit_versao_retirada: a Smart Fit, quando a demonstração lia uma versão retirada (comum.withdrawn_rows) ou a linha trocou de demonstração (linhas_B.csv);
- smartfit_entrada_nova: a Smart Fit, só com prova (comum.smartfit_proof): o painel ou a linhagem da rodada3 cita, na referência ou 12 meses antes, a substituta de uma versão
  retirada ou um documento ausente da lista do bloco8_3 (nas revisões, também o próprio documento da linha); a prova vai na coluna prova. Sem prova, a célula da Smart Fit
  segue as classes abaixo, como a de qualquer companhia;
- regra: o valor da célula mudou e uma regra do release a cobre (rules.attach_cells com as células de fontes_mudadas.parquet cujo valor mudou; revenue_ttm_yoy segue
  revenue_ttm, comum.LINEAGE_DERIVED);
- metadado_da_regra: só o metadado mudou (rota, documentos, avisos, escopos) e a célula, ou a fonte dela, está entre as que a publicação viu mudar numa variável de regra;
- herdada: a revisão ou a marca de uma linha cuja célula de origem já tem uma dessas classes;
- marca_5c_declarada: as células verdadeiras das colunas novas da frente 5c (só com MARCAS_5C);
- sem_causa: o resto, que reprova.
As camadas metadados, revisões e catálogo B3 têm de ter as colunas da camada antiga, na mesma ordem (uma coluna nova ou retirada para a execução); as marcas, as colunas
antigas mais as da frente 5c declaradas.
Saídas nesta pasta: metadados.parquet, revisoes_conhecidas_por_linha.csv, equivalencia_escopo_b3.csv, equivalencia_escopo_b3_teste.csv, marcas.csv, diferencas_camadas.csv,
relatorio.json e manifest.json. relatorio.json e manifest.json anteriores nunca sobrevivem (apagados depois das aprovações; depois de copiar.py ou do release rodada3_base o
script para antes de apagar). Uma saída de camada existente diferente do recalculado não é sobrescrita: diferencas_camadas.csv e relatorio.json (tudo_ok falso, com a lista
saidas_existentes_diferentes) são gravados, e a execução para dizendo quais arquivos apagar antes de rodar de novo (LEIA_ME.md, "Como refazer").
"""
import importlib.util
import io
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "data/audits/base_rodada3_20261201"))
from comum import (AUDIT_LOG, CELL, DOCUMENTS, FORMATION, KEY, LAYER_FORMATION_KEYS, LINEAGE, MARCAS_5C, NO_CAUSE, O as AUDIT, OLD_LAYERS, OLD_LAYERS_B8,  # noqa: E402
                   OLD_PANEL, PK, RULE, RUN_PIT, SF_NEW, SF_OUT, SF_OUT_PROOF, SMARTFIT, SOURCES_CHANGED, STAGES, TRAIL, approved_formation, attach_proof, decisions,
                   guard_published, lineage_rules, load_rules, norm, read_json, receipt, rel, sha, smartfit_lineage, smartfit_proof, withdrawn, withdrawn_keys,
                   withdrawn_rows, write_json)

from marketdata.live import base, release as live_release, rules as rule_files  # noqa: E402

METADATA, INHERITED, PLAN = "metadado_da_regra", "herdada", "marca_5c_declarada"
LAYER_ACCEPTED = (SF_OUT, SF_NEW, RULE, METADATA, INHERITED, PLAN)
BATCH = 40
OUTPUTS = ("metadados.parquet", "revisoes_conhecidas_por_linha.csv", "equivalencia_escopo_b3.csv", "equivalencia_escopo_b3_teste.csv", "marcas.csv")
DIFF_SCHEMA = {"camada": pl.String, "company_id": pl.String, "formation_date": pl.String, "reference_date": pl.String, "variable": pl.String, "campos": pl.String,
               "antes": pl.String, "depois": pl.String, "classe": pl.String, "regra": pl.String, "prova": pl.String}
WARNING_VARIABLES = ["assets_average", "roa_ttm", "net_income_total_ttm", "cfo_ttm", "cfo_assets_ttm"]  # as que base.row_flags lê para os avisos da v14


def bloco8():
    """montar.py do Bloco 8 como módulo, pelas fontes curadas (SOURCES) e a configuração (CONFIG); o main dele não roda."""
    spec = importlib.util.spec_from_file_location("montar_bloco8__rodada3", OLD_LAYERS_B8 / "montar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def accounts() -> list:
    """As contas candidatas das etapas basic, legacy e current que configs/run_pit.json da rodada cita (update._inputs lê o mesmo)."""
    stages = {s["name"]: Path(s["accounts"]) for s in read_json(RUN_PIT)["stages"]}
    missing = [s for s in STAGES if s not in stages or not stages[s].exists()]
    if missing:
        raise SystemExit(f"contas candidatas ausentes na rodada: {missing}")
    return [stages[s] for s in STAGES]


def text(frame: pl.DataFrame) -> pl.DataFrame:
    """O frame como o CSV gravado o devolve: tudo texto (uma lista, como os documentos citados, vira os itens separados por |)."""
    lists = [c for c, t in frame.schema.items() if isinstance(t, pl.List)]
    frame = frame.with_columns(pl.col(c).list.eval(pl.element().cast(pl.String)).list.join("|") for c in lists)
    return pl.read_csv(io.StringIO(frame.write_csv()), infer_schema_length=0)


def same_trail() -> dict:
    """A trilha completa da rodada é a linhagem publicada da rodada3 em toda coluna publicada (a trilha menos calculation_json), por lotes de companhias, depois de trocar os
    documentos citados só pelo número pela chave completa, como release._slim_lineage faz."""
    columns = list(pl.read_parquet_schema(LINEAGE))
    if set(columns) - set(pl.read_parquet_schema(TRAIL)) or set(pl.read_parquet_schema(TRAIL)) - set(columns) != set(live_release.LINEAGE_LEFT_OUT):
        raise SystemExit("as colunas da trilha da rodada não são as da linhagem publicada mais calculation_json")
    keys = live_release.document_keys(TRAIL, DOCUMENTS)
    companies = pl.scan_parquet(LINEAGE).select("company_id").unique().collect()["company_id"].sort().to_list()
    trail_companies = pl.scan_parquet(TRAIL).select("company_id").unique().collect()["company_id"].sort().to_list()
    if companies != trail_companies:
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
        b = b.sort(CELL)
        if not a.equals(b):
            bad += part
        cells += a.height
    if bad:
        raise SystemExit(f"a trilha da rodada difere da linhagem publicada da rodada3 nas companhias {bad[:10]}")
    return {"celulas": cells, "documentos_citados_so_pelo_numero": len(keys)}


def check_sources(m) -> dict:
    """As fontes que não mudam têm o sha256 registrado (Bloco 8 e auditoria); as camadas antigas, o dos manifestos delas; a linhagem e os documentos, o do recibo da rodada3."""
    b8 = read_json(OLD_LAYERS_B8 / "manifest.json")
    audit = read_json(OLD_LAYERS / "manifest.json")
    recorded = {norm(k): v for k, v in b8["fontes"].items()}
    wanted = [m.CONFIG, *[v for v in m.SOURCES.__dict__.values() if isinstance(v, Path)], *m.SOURCES.live_capitalization]
    bad = [str(p) for p in wanted if recorded.get(norm(rel(p))) != sha(p)]
    bad += [n for n in ("metadados.parquet", "revisoes_conhecidas_por_linha.csv", "equivalencia_escopo_b3.csv", "equivalencia_escopo_b3_teste.csv")
            if sha(OLD_LAYERS_B8 / n) != b8["saidas"][n]["sha256"]]
    if sha(AUDIT_LOG) != audit["fontes"]["log_auditoria"]["sha256"]:
        bad.append(str(AUDIT_LOG))
    if sha(OLD_LAYERS / "marcas.csv") != audit["saidas"]["marcas.csv"]["sha256"]:
        bad.append("marcas.csv da auditoria")
    recorded_release = receipt()["sha256"]
    bad += [p.name for p in (LINEAGE, DOCUMENTS) if sha(p) != recorded_release[p.name]]
    if bad:
        raise SystemExit(f"fontes diferentes dos manifestos ou do recibo: {bad}")
    return {"conferidas": len(wanted) + 8}


def existing_differs(frame: pl.DataFrame, name: str) -> bool:
    """Uma saída de camada de uma execução anterior que difere do recalculado agora (não é sobrescrita: o pesquisador a apaga, LEIA_ME.md, "Como refazer")."""
    path = O / name
    if not path.exists():
        return False
    if path.suffix == ".parquet":
        return not pl.read_parquet(path).equals(frame)
    return path.read_text("utf8") != frame.write_csv()


def write(frame: pl.DataFrame, name: str) -> None:
    path = O / name
    if path.exists():
        return  # igual ao recalculado (existing_differs foi conferido antes)
    if path.suffix == ".parquet":
        frame.write_parquet(path, compression="zstd")
    else:
        path.write_text(frame.write_csv(), encoding="utf8", newline="")


# --- diferenças e classes --------------------------------------------------------------------------------------------------------------------

def keyed_diff(old: pl.DataFrame, new: pl.DataFrame, key: list) -> pl.DataFrame:
    """Uma linha por chave que difere (só num lado, ou com coluna diferente): campos mudados, antes e depois (texto), e se o valor (coluna value) mudou. As colunas têm de
    ser as da camada antiga, na mesma ordem: uma coluna nova ou retirada passaria calada pela comparação."""
    if list(old.columns) != list(new.columns):
        raise SystemExit(f"a camada mudou de colunas: só na antiga {[c for c in old.columns if c not in new.columns]}, só na nova "
                         f"{[c for c in new.columns if c not in old.columns]}, ordem igual {[c for c in old.columns if c in new.columns] == [c for c in new.columns if c in old.columns]}")
    old, new = text(old), text(new)
    columns = [c for c in old.columns if c in new.columns and c not in key]
    j = (old.with_columns(pl.lit(True).alias("@a")).join(new.with_columns(pl.lit(True).alias("@b")), on=key, how="full", coalesce=True, suffix="@novo", nulls_equal=True))
    side = pl.col("@a").is_null() | pl.col("@b").is_null()
    changed = [pl.when(pl.col(c).ne_missing(pl.col(f"{c}@novo"))).then(pl.lit(c)) for c in columns]
    j = j.with_columns(pl.concat_list(changed).list.drop_nulls().alias("@campos")).filter(side | (pl.col("@campos").list.len() > 0))
    value = (pl.col("value").ne_missing(pl.col("value@novo")) | side) if "value" in columns else side
    show = lambda suffix: pl.concat_str([pl.concat_str(pl.lit(f"{c}="), pl.col(f"{c}{suffix}").fill_null("")) for c in columns], separator="; ")
    return j.select(*key, pl.when(pl.col("@a").is_null()).then(pl.lit("linha nova")).when(pl.col("@b").is_null()).then(pl.lit("linha retirada"))
                    .otherwise(pl.col("@campos").list.join(",")).alias("campos"),
                    pl.when(pl.col("@a").is_null()).then(pl.lit(None, pl.String)).otherwise(show("")).alias("antes"),
                    pl.when(pl.col("@b").is_null()).then(pl.lit(None, pl.String)).otherwise(show("@novo")).alias("depois"), value.alias("@valor"))


def layer_rules(cells: pl.DataFrame, rules: list, tracked: pl.DataFrame) -> pl.DataFrame:
    """(company_id, reference_date, variable, regra): a regra que cobre a célula pelas células da linhagem que mudaram (``tracked``). Variável direta: a própria célula tem de
    estar em ``tracked``; derivada: uma fonte dela, na mesma data ou nos meses da regra (rules.attach_cells)."""
    keys = cells.select(CELL).unique()
    if not keys.height:
        return keys.with_columns(pl.lit(None, pl.String).alias("regra"))
    marked = rule_files.attach_cells(keys, rules, tracked)
    direct = rule_files.attach(keys, "variable", rules, "variaveis").rename({"regra": "@direta"})
    own = tracked.select(CELL).unique().with_columns(pl.lit(True).alias("@propria"))
    m = marked.join(direct, on=CELL, how="left").join(own, on=CELL, how="left")
    drop = pl.col("regra").is_not_null() & (pl.col("regra") == pl.col("@direta")) & ~pl.col("@propria").fill_null(False)
    return m.with_columns(pl.when(drop).then(pl.lit(None, pl.String)).otherwise(pl.col("regra")).alias("regra")).select(*CELL, "regra")


def sf_proof(cls: pl.Expr) -> pl.Expr:
    return pl.when(cls == SF_OUT).then(pl.lit(SF_OUT_PROOF)).when(cls == SF_NEW).then(pl.col("@prova_sf")).otherwise(pl.lit(None, pl.String))


def classify_cells(diff: pl.DataFrame, layer: str, rules: list, tracked: pl.DataFrame, out_rows: pl.DataFrame, proven: pl.DataFrame) -> pl.DataFrame:
    """Diferenças de uma camada por célula (company_id, reference_date, variable): Smart Fit (versão retirada; entrada nova só com prova em ``proven``,
    comum.proven_references), regra (valor mudou e a regra cobre pelas fontes cujo valor mudou), metadado da regra (só metadado, coberto por qualquer mudança que a
    publicação viu), sem causa."""
    by_value = layer_rules(diff, rules, tracked.filter("mudou_valor")).rename({"regra": "@regra_valor"})
    by_any = layer_rules(diff, rules, tracked).rename({"regra": "@regra_qualquer"})
    d = (diff.join(by_value, on=CELL, how="left").join(by_any, on=CELL, how="left")
         .join(out_rows.select(PK).unique().with_columns(pl.lit(True).alias("@retirada")), on=PK, how="left"))
    d = attach_proof(d, proven)
    sf = pl.col("company_id") == SMARTFIT
    cls = (pl.when(sf & pl.col("@retirada").fill_null(False)).then(pl.lit(SF_OUT)).when(sf & pl.col("@prova_sf").is_not_null()).then(pl.lit(SF_NEW))
           .when(pl.col("@valor") & pl.col("@regra_valor").is_not_null()).then(pl.lit(RULE))
           .when(~pl.col("@valor") & pl.col("@regra_qualquer").is_not_null()).then(pl.lit(METADATA)).otherwise(pl.lit(NO_CAUSE)))
    regra = pl.when(cls == RULE).then(pl.col("@regra_valor")).when(cls == METADATA).then(pl.col("@regra_qualquer")).otherwise(pl.lit(None, pl.String))
    return d.select(pl.lit(layer).alias("camada"), "company_id", pl.lit(None, pl.String).alias("formation_date"), "reference_date", "variable", "campos", "antes", "depois",
                    cls.alias("classe"), regra.alias("regra"), sf_proof(cls).alias("prova"))


def classify_revisions(old: pl.DataFrame, new: pl.DataFrame, lineage_diff: pl.DataFrame, gone: set, out_rows: pl.DataFrame, proven: pl.DataFrame,
                       documents: set) -> pl.DataFrame:
    """Diferenças das revisões conhecidas por linha: Smart Fit (versão retirada; entrada nova com prova na referência, ou o documento da linha é um de ``documents``,
    comum.proof_documents), herdada da célula da linhagem com regra, sem causa."""
    key = ["company_id", "formation_date", "variable", "documento_usado"]
    d = keyed_diff(old, new, key)
    both = pl.concat([text(old), text(new)]).select(*key, "reference_date", "versao_conhecida_na_formacao").unique(key, keep="first")
    d = d.join(both, on=key, how="left")
    accepted = lineage_diff.filter(pl.col("classe").is_in([RULE, METADATA])).select(*CELL, pl.col("regra").alias("@regra")).unique(CELL)
    d = d.join(accepted, on=CELL, how="left").join(out_rows.select(PK).unique().with_columns(pl.lit(True).alias("@retirada")), on=PK, how="left")
    docs = sorted(documents)
    own = (pl.when(pl.col("documento_usado").is_in(docs)).then(pl.concat_str(pl.lit("a linha usa "), pl.col("documento_usado")))
           .when(pl.col("versao_conhecida_na_formacao").is_in(docs)).then(pl.concat_str(pl.lit("a linha conhece "), pl.col("versao_conhecida_na_formacao"))))
    d = attach_proof(d, proven).with_columns(pl.coalesce("@prova_sf", own).alias("@prova_sf"))
    sf = pl.col("company_id") == SMARTFIT
    retired = pl.col("documento_usado").is_in(sorted(gone)) | pl.col("versao_conhecida_na_formacao").is_in(sorted(gone)) | pl.col("@retirada").fill_null(False)
    cls = (pl.when(sf & retired).then(pl.lit(SF_OUT)).when(sf & pl.col("@prova_sf").is_not_null()).then(pl.lit(SF_NEW))
           .when(pl.col("@regra").is_not_null()).then(pl.lit(INHERITED)).otherwise(pl.lit(NO_CAUSE)))
    return d.select(pl.lit("revisoes_conhecidas_por_linha").alias("camada"), "company_id", "formation_date", "reference_date", "variable",
                    pl.concat_str(pl.lit("documento_usado="), pl.col("documento_usado"), pl.lit("; "), pl.col("campos")).alias("campos"), "antes", "depois", cls.alias("classe"),
                    pl.when(cls == INHERITED).then(pl.col("@regra")).otherwise(pl.lit(None, pl.String)).alias("regra"), sf_proof(cls).alias("prova"))


def classify_marks(old: pl.DataFrame, new: pl.DataFrame, references: pl.DataFrame, revisions_diff: pl.DataFrame, lineage_diff: pl.DataFrame, rules: list,
                   tracked: pl.DataFrame, out_rows: pl.DataFrame, rows_changed: pl.DataFrame, proven: pl.DataFrame) -> tuple:
    """(diferenças, colunas novas): as marcas antigas (auditoria) contra as novas, por (company_id, formation_date, coluna). ``references``: a reference_date de cada linha da
    formação nova; ``rows_changed``: as linhas da Smart Fit que trocaram de demonstração (linhas_B.csv); ``proven``: comum.proven_references."""
    added = [c for c in new.columns if c not in old.columns]
    if [c for c in new.columns if c in old.columns] != old.columns or added != (base.PLAN_MARKS if MARCAS_5C else []):
        raise SystemExit(f"marcas.csv mudou de colunas além das marcas 5c declaradas: novas {added}")
    j = old.join(new.select(old.columns), on=KEY, how="full", coalesce=True, suffix="@novo")
    if j.height != old.height or j.height != new.height:
        raise SystemExit("marcas.csv mudou de chaves")
    parts = [j.filter(pl.col(c).ne_missing(pl.col(f"{c}@novo"))).select(*KEY, pl.lit(c).alias("variable"), pl.col(c).alias("antes"), pl.col(f"{c}@novo").alias("depois"))
             for c in old.columns if c not in KEY]
    d = pl.concat(parts) if parts else pl.DataFrame(schema={**{k: pl.String for k in KEY}, "variable": pl.String, "antes": pl.String, "depois": pl.String})
    d = d.join(references, on=KEY, how="left")
    rev = revisions_diff.filter(pl.col("classe").is_in(LAYER_ACCEPTED)).select(*KEY, pl.col("regra").alias("@regra_rev")).unique(KEY, keep="first")
    ttm = tracked.filter(pl.col("variable").is_in(base.TTM_VARIABLES))
    ttm = layer_rules(ttm, rules, tracked).drop_nulls("regra").select(*PK, pl.col("regra").alias("@regra_ttm")).unique(PK, keep="first")
    warn = (lineage_diff.filter(pl.col("variable").is_in(WARNING_VARIABLES) & pl.col("classe").is_in([RULE, METADATA]))
            .select(*PK, pl.col("regra").alias("@regra_aviso")).unique(PK, keep="first"))
    d = (d.join(rev, on=KEY, how="left").join(ttm, on=PK, how="left").join(warn, on=PK, how="left")
         .join(out_rows.select(PK).unique().with_columns(pl.lit(True).alias("@retirada")), on=PK, how="left")
         .join(rows_changed.select(KEY).unique().with_columns(pl.lit(True).alias("@troca")), on=KEY, how="left"))
    d = attach_proof(d, proven)
    sf = pl.col("company_id") == SMARTFIT
    column = pl.col("variable")
    inherited = (pl.when(column == "revisao_conhecida_nao_usada").then(pl.col("@regra_rev")).when(column == "ttm_rotas_divergentes").then(pl.col("@regra_ttm"))
                 .when(column.is_in(["ativo_anterior_individual", "contexto_restrito_superado"])).then(pl.col("@regra_aviso")).otherwise(pl.lit(None, pl.String)))
    cls = (pl.when(sf & (pl.col("@retirada").fill_null(False) | pl.col("@troca").fill_null(False))).then(pl.lit(SF_OUT))
           .when(sf & pl.col("@prova_sf").is_not_null()).then(pl.lit(SF_NEW))
           .when((column == "revisao_conhecida_nao_usada") & pl.col("@regra_rev").is_not_null()).then(pl.lit(INHERITED))
           .when(inherited.is_not_null()).then(pl.lit(INHERITED)).otherwise(pl.lit(NO_CAUSE)))
    out = d.select(pl.lit("marcas").alias("camada"), *KEY, "reference_date", "variable", pl.lit("valor").alias("campos"), "antes", "depois", cls.alias("classe"),
                   pl.when(cls == INHERITED).then(inherited).otherwise(pl.lit(None, pl.String)).alias("regra"), sf_proof(cls).alias("prova"))
    declared = []
    for c in added:
        declared.append(new.filter(pl.col(c) == "true").select(pl.lit("marcas").alias("camada"), *KEY).join(references, on=KEY, how="left").select(
            "camada", *KEY, "reference_date", pl.lit(c).alias("variable"), pl.lit("coluna nova").alias("campos"), pl.lit(None, pl.String).alias("antes"),
            pl.lit("true").alias("depois"), pl.lit(PLAN).alias("classe"), pl.lit(None, pl.String).alias("regra"), pl.lit(None, pl.String).alias("prova")))
    return pl.concat([out, *declared]), added


def main():
    guard_published()
    formation_report = approved_formation()  # antes de apagar qualquer coisa
    for name in ("relatorio.json", "manifest.json"):  # uma aprovação anterior nunca sobrevive a esta execução
        (O / name).unlink(missing_ok=True)
    release = receipt()
    rules = lineage_rules(load_rules(release))
    m = bloco8()
    checked = check_sources(m)
    trail = same_trail()
    cfg = json.loads(m.CONFIG.read_text("utf8"))
    acc = accounts()
    entries = withdrawn()
    gone = withdrawn_keys(entries)
    old_panel_sf = pl.read_parquet(OLD_PANEL).filter(pl.col("company_id") == SMARTFIT).with_columns(
        pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    out_rows = withdrawn_rows(old_panel_sf, smartfit_lineage(), entries)
    proven, proof_documents = smartfit_proof()
    tracked = pl.read_parquet(SOURCES_CHANGED).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    formation, formation_a = FORMATION / "B/resultado/painel_formacao.parquet", FORMATION / "A/resultado/painel_formacao.parquet"
    lineage = base.lineage(LINEAGE, base.lineage_variables(cfg))
    revisions = base.known_revisions(formation, lineage, DOCUMENTS)
    catalog, tested = base.scope_equivalence(TRAIL, lineage, acc, DOCUMENTS)
    conflicts = base.ttm_conflicts(TRAIL)
    sources = base.FlagSources(**{**m.SOURCES.__dict__, "live_capitalization": (*m.SOURCES.live_capitalization, AUDIT_LOG),
                                  "documents": DOCUMENTS if MARCAS_5C else None})
    marks, report = base.row_flags(formation, TRAIL, revisions, sources, conflicts)
    marks_a, _ = base.row_flags(formation_a, TRAIL, base.known_revisions(formation_a, lineage, DOCUMENTS), sources, conflicts)
    if not marks.equals(marks_a):
        raise SystemExit("as marcas da formação A diferem das da B")
    curated = {k: v for k, v in report.items() if k not in ("ttm_perimetro_misto_celulas", "ttm_quebra_apresentacao_celulas")}
    old_report = read_json(OLD_LAYERS / "relatorio.json")
    curated_same = json.loads(json.dumps(curated, default=str)) == old_report["chaves_curadas_sem_linha"]
    # diferenças contra as camadas antigas
    lineage_diff = classify_cells(keyed_diff(pl.read_parquet(OLD_LAYERS_B8 / "metadados.parquet"), lineage, CELL), "metadados", rules, tracked, out_rows, proven)
    scope = [classify_cells(keyed_diff(pl.read_csv(OLD_LAYERS_B8 / n, infer_schema_length=0), frame, CELL), n.removesuffix(".csv"), rules, tracked, out_rows, proven)
             for n, frame in (("equivalencia_escopo_b3.csv", catalog), ("equivalencia_escopo_b3_teste.csv", tested.unique(CELL, keep="first")))]
    revisions_diff = classify_revisions(pl.read_csv(OLD_LAYERS_B8 / "revisoes_conhecidas_por_linha.csv", infer_schema_length=0), revisions, lineage_diff, gone, out_rows,
                                        proven, proof_documents)
    references = pl.read_parquet(formation, columns=[*KEY, "reference_date"]).select(
        "company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10), pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    rows_changed = pl.read_csv(AUDIT / "formacao/linhas_B.csv", infer_schema_length=0).filter(
        (pl.col("tabela") == "painel_formacao.parquet") & (pl.col("classe") == SF_OUT))
    marks_diff, added = classify_marks(pl.read_csv(OLD_LAYERS / "marcas.csv", infer_schema_length=0), text(marks), references, revisions_diff, lineage_diff, rules, tracked,
                                       out_rows, rows_changed, proven)
    differences = pl.concat([d.select(list(DIFF_SCHEMA)).cast(DIFF_SCHEMA) for d in (lineage_diff, *scope, revisions_diff, marks_diff)]).sort("camada", "company_id",
                                                                                                                                             "reference_date", "variable")
    loose = differences.filter(~pl.col("classe").is_in(LAYER_ACCEPTED))
    outputs = {"metadados.parquet": lineage, "revisoes_conhecidas_por_linha.csv": revisions, "equivalencia_escopo_b3.csv": catalog,
               "equivalencia_escopo_b3_teste.csv": tested, "marcas.csv": marks}
    stale = [name for name, frame in outputs.items() if existing_differs(frame, name)]  # antes de gravar qualquer camada
    differences.write_csv(O / "diferencas_camadas.csv")  # o relatório das diferenças é sempre o desta execução
    if not stale:
        for name, frame in outputs.items():
            write(frame, name)
    flags = [c for c in marks.columns if c not in base.FK]
    ok = not loose.height and curated_same and not stale
    rel_ = {"tudo_ok": ok, "decisoes": decisions(), "trilha_igual_a_publicada": trail, "fontes": checked, "chaves_curadas_sem_linha": report,
            "chaves_curadas_iguais_as_da_auditoria": curated_same, "marcas_verdadeiras": {c: int((marks[c] == "true").sum()) for c in flags},
            "marcas_5c": {"ligadas": MARCAS_5C, "colunas_novas": added},
            "diferencas_por_camada_e_classe": {f"{c}:{k}": n for c, k, n in differences.group_by("camada", "classe").len().sort("camada", "classe").iter_rows()},
            "sem_causa": loose.head(50).rows(), "celulas_ttm_divergentes": conflicts.height, "saidas_existentes_diferentes": stale,
            "smartfit_documentos_de_prova": sorted(proof_documents), "smartfit_referencias_provadas": proven.rows(),
            "formacao_aprovada": {k: formation_report["sha256"].get(k) for k in LAYER_FORMATION_KEYS}}
    write_json(O / "relatorio.json", rel_)
    if stale:
        sys.exit(f"saídas de uma execução anterior diferentes do recalculado: {stale}. Confira diferencas_camadas.csv e relatorio.json, apague esses arquivos desta pasta "
                 "e rode montar.py de novo (LEIA_ME.md, \"Como refazer\")")
    paths = {"trilha": TRAIL, **{f"contas_{s}": p for s, p in zip(("basic", "legacy", "current"), acc)}, "linhagem_publicada": LINEAGE, "documentos": DOCUMENTS,
             "fontes_mudadas": SOURCES_CHANGED, "formacao_B": formation, "formacao_A": formation_a, "log_auditoria": AUDIT_LOG, "configuracao": m.CONFIG,
             "marcas_auditoria": OLD_LAYERS / "marcas.csv", "metadados_bloco8": OLD_LAYERS_B8 / "metadados.parquet"}
    manifest = {"fontes": {k: {"caminho": rel(p), "sha256": sha(p)} for k, p in paths.items()},
                "fontes_do_bloco8": "as de data/research/base_viva_bloco8_20261126/manifest.json, conferidas pelo sha256",
                "saidas": {name: {"linhas": frame.height, "sha256": sha(O / name)} for name, frame in [*outputs.items(), ("diferencas_camadas.csv", differences)]}}
    write_json(O / "manifest.json", manifest)
    print(json.dumps({"tudo_ok": ok, "saidas": {k: v["linhas"] for k, v in manifest["saidas"].items()}, "diferencas": rel_["diferencas_por_camada_e_classe"],
                      "sem_causa": loose.height}, ensure_ascii=False, default=str))
    if not ok:
        sys.exit("camada com diferença sem causa ou chaves curadas diferentes (relatorio.json e diferencas_camadas.csv)")


if __name__ == "__main__":
    main()
