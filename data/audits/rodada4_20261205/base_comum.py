"""Caminhos, aprovações e funções puras da cadeia da base viva sobre o painel da rodada4 (passos 7 em diante do LEIA_ME.md; executar sempre da raiz).

O mecanismo, em português simples. A base viva vigente (data/live/bases/viva_20261125_capunica, release capunica_base) foi preparada sobre o painel da rodada3, com a
capitalização única. A rodada4 muda o painel em dois pontos só:
- a coluna ticker sai do painel (release.DROPPED_COLUMNS). A formação copiava ticker para v10d_ticker (formation_panel.py) e a preparação a levava para base_principal e para
  a exportação do Gretl. Sem ticker no painel, v10d_ticker some da formação e da base. A trava declara essa retirada como causa conhecida; qualquer outra coluna que falte
  reprova;
- as 5 exceções novas da trava das quebras (prova.md) trocam o TTM de receita em 5 células (e as que derivam dele, na mesma linha ou um ano depois).
Uma célula da base só pode mudar se for cópia fiel de uma célula do painel com causa (painel/celulas_painel.csv, de conferir_painel.py), ou se uma camada que a base lê mudou
pela mesma causa. A capitalização, o mercado, as correções da capitalização, o universo e todo o resto ficam os da capunica_base, conferidos pelo sha256.
"""
import json
from pathlib import Path

import polars as pl

from comum import (ACCEPTED, BASE_LABEL, CAP_LOG, CAPUNICA, CATALOG, CELL, COMPANION, DERIVED, DIRECT, FOLLOW, FORMATION, KEY, LABEL,
                   LAYERS, LIVE, NEW_BASE, NEW_EXCEPTIONS, NO_CAUSE, NOISE, O, OLD_FORMATION, PANEL_OF_PREVIOUS, PK, R, RULE_ID, RUN, RUN_BASE, SUMMARY,
                   approved, canonical, cells_name, identity, norm, read_json, rel, require_snapshot, sha)

# --- caminhos ------------------------------------------------------------------------------------------------------------------------------------
B_O = O / "base_viva"  # as saídas versionáveis da cadeia da base nesta pasta
PANEL = LIVE / LABEL / "painel_fundamentos.parquet"
OLD_PANEL = LIVE / PANEL_OF_PREVIOUS / "painel_fundamentos.parquet"
DOCUMENTS = LIVE / LABEL / "documentos.parquet"
LINEAGE = LIVE / LABEL / "linhagem_pit.parquet"
TRAIL = RUN / "pit/reintegrado/analytical_long.parquet"
RUN_PIT = RUN / "configs/run_pit.json"
STAGES = ("basic", "legacy", "current")
# A conferência do painel que vale para a base: a do release registrado, se o passo 6 a gravou (o registro remonta o release), ou a do montado. preflight_base.py usa a
# mesma, e as células lidas pela base são as dela.
REGISTERED = "conferencia_painel_registrado.json"  # conferir_painel.py --release data/live/rodada4 --saida conferencia_painel_registrado.json
PANEL_CONFERENCE = REGISTERED if (O / REGISTERED).exists() else "conferencia_painel.json"
PANEL_CELLS = O / "painel" / cells_name(PANEL_CONFERENCE)
OLD_LAYERS_B8 = R / "base_viva_bloco8_20261126"
CAP_COMPARISON = CAPUNICA / "formacao/comparacao.json"  # o sha256 do painel_formacao.parquet da B que a capunica_base leu
CAP_TRAVA = CAPUNICA / "trava.json"  # os sha256 da base da capunica (base_principal, observacoes_auditadas, config_used, manifest, base.json)
CAP_MARKS = CAPUNICA / "marcas/camada.json"  # o sha256 do marcas.csv e do log_marca.csv da regra b
CAP_FORMATION_CONFIG = CAPUNICA / "formacao/configuracao.json"  # a origem, os insumos e a capitalização das configurações A e B da formação da capunica
CAP_BASE_CONFIG = CAPUNICA / "base/configuracao.json"  # o sha256 dos três arquivos da formação B que a base da capunica leu
REFEITA = "base_viva/capunica_refeita/prova.json"  # o resultado do passo 7a (refazer_formacao_capunica.py): a formação refeita é a da capunica
REFEITA_SCRIPT = O / "refazer_formacao_capunica.py"
LINEAGE_DERIVED = {"revenue_ttm_yoy": {"fontes": ["revenue_ttm"], "meses": [0, 12]}}  # como a base da rodada3: o crescimento segue a receita
LAYER_OUTPUTS = ("metadados.parquet", "revisoes_conhecidas_por_linha.csv", "equivalencia_escopo_b3.csv", "equivalencia_escopo_b3_teste.csv", "marcas.csv")
# As marcas que leem a trilha do TTM (base.ttm_conflicts, base.presentation_break, base.mixed_perimeter): só podem mudar numa linha cuja demonstração é chave de exceção.
TTM_MARKS = ("ttm_rotas_divergentes", "ttm_quebra_apresentacao", "ttm_perimetro_misto")
TTM_CELL_COUNTS = ("ttm_perimetro_misto_celulas", "ttm_quebra_apresentacao_celulas")  # contagens do relatório de row_flags que leem a trilha
# Classes das diferenças das camadas
LAYER_RULE, LAYER_META, LAYER_INHERITED, LAYER_ORDER = "regra", "metadado_da_regra", "herdada", "so_ordem"
LAYER_ACCEPTED = (LAYER_RULE, LAYER_META, LAYER_INHERITED, LAYER_ORDER)
EXCEPTION_KEYS = sorted({(e["company_id"], e["reference_date"]) for e in NEW_EXCEPTIONS})


def exception_keys() -> pl.DataFrame:
    return pl.DataFrame([{"company_id": c, "reference_date": r} for c, r in EXCEPTION_KEYS], schema={"company_id": pl.String, "reference_date": pl.String})


def guard_published() -> None:
    """Depois de copiar_base.py (NEW_BASE) ou do release rodada4_base, nenhum script da cadeia da base roda de novo: apagaria a evidência aprovada."""
    found = [rel(p) for p in (NEW_BASE, NEW_BASE.with_name(NEW_BASE.name + ".partial"), LIVE / BASE_LABEL) if p.exists()]
    if found:
        raise SystemExit(f"a base nova já foi copiada ou publicada ({found}): esta cadeia não roda de novo, para não apagar a evidência aprovada")


# --- aprovações ------------------------------------------------------------------------------------------------------------------------------------
BASE_IDENTITY = (O / "comum.py", O / "base_comum.py", O / "preflight_base.py", CAP_LOG, CAP_COMPARISON, CAP_TRAVA, CAP_MARKS, CAP_FORMATION_CONFIG, CAP_BASE_CONFIG,
                 REFEITA_SCRIPT, O / REFEITA)
REFEITA_IDENTITY = (O / "comum.py", O / "base_comum.py", REFEITA_SCRIPT, CAP_FORMATION_CONFIG, CAP_COMPARISON, CAP_BASE_CONFIG)


def refeita_digests() -> dict:
    """{caminho relativo a OLD_FORMATION: sha256} de todo arquivo da formação refeita (A e B: formacao.json e resultado/), sem seguir link."""
    if not OLD_FORMATION.exists():
        return {}
    return {p.relative_to(OLD_FORMATION).as_posix(): sha(p) for p in sorted(OLD_FORMATION.rglob("*")) if p.is_file() and not p.is_symlink()}


def approved_refeita() -> dict:
    """base_viva/capunica_refeita/prova.json aprovado (passo 7a), com o código e os registros da capunica de então, e cada arquivo da formação refeita com o sha256 que a
    prova gravou: a pasta fica fora do retrato das protegidas, e é esta conferência que a guarda."""
    result = approved(REFEITA, REFEITA_IDENTITY)
    if result.get("sha256") != refeita_digests():
        raise SystemExit(f"a formação refeita da capunica ({OLD_FORMATION}) não é a que {REFEITA} provou: rode refazer_formacao_capunica.py (passo 7a) de novo")
    return result


def approved_base_preflight() -> dict:
    """base_viva/preflight.json aprovado, com o código e os registros da capunica de então, o painel registrado ainda o conferido e a formação refeita da capunica ainda a
    provada (approved_refeita)."""
    result = approved("base_viva/preflight.json", BASE_IDENTITY)
    require_snapshot()
    approved_refeita()
    if read_json(CATALOG).get("latest") not in (LABEL, BASE_LABEL):
        raise SystemExit(f"o latest do catálogo não é mais {LABEL}: rode preflight_base.py de novo")
    if sha(PANEL) != result["checagens"]["painel"]["sha256"]:
        raise SystemExit("o painel registrado da rodada4 mudou depois de preflight_base.py")
    return result


def formation_digests() -> dict:
    out = {n: sha(B_O / "formacao" / n) for n in ("celulas_A.csv", "celulas_B.csv") if (B_O / "formacao" / n).exists()}
    for run in ("A", "B"):
        path = FORMATION / run / "resultado/painel_formacao.parquet"
        if path.exists():
            out[f"painel_{run}"] = sha(path)
    return out


def approved_formation() -> dict:
    approved_base_preflight()
    result = approved("base_viva/formacao/comparacao.json")
    if result.get("sha256") != formation_digests():
        raise SystemExit("comparar_formacao.py não aprovou estas formações: rode-o de novo")
    return result


def layer_digests() -> dict:
    out = {n: sha(LAYERS / n) for n in LAYER_OUTPUTS if (LAYERS / n).exists()}
    if (B_O / "camadas/diferencas_camadas.csv").exists():
        out["diferencas_camadas.csv"] = sha(B_O / "camadas/diferencas_camadas.csv")
    return out


def approved_layers() -> dict:
    formation = approved_formation()
    result = approved("base_viva/camadas/relatorio.json")
    if result.get("sha256") != layer_digests() or result.get("formacao") != formation["sha256"]:
        raise SystemExit("camadas.py não aprovou estas camadas sobre esta formação: rode-o de novo")
    return result


def approved_base_config() -> dict:
    """base_viva/base/configuracao.json, só se a base B leu a configuração gravada (configuration_sha256 do manifest) e cada insumo com o sha256 aprovado."""
    from marketdata.utils.files import compute_text_sha256

    layers = approved_layers()
    path = B_O / "base/configuracao.json"
    summary = read_json(path) if path.exists() else {}
    config = RUN_BASE / "base.json"
    if not summary or not config.exists() or sha(config) != summary.get("configuracao_sha256"):
        raise SystemExit("configurar_base.py não gravou esta configuração: rode a cadeia de novo a partir dele")
    manifest = read_json(RUN_BASE / "resultado/manifest.json")
    if manifest.get("configuration_sha256") != compute_text_sha256(config):
        raise SystemExit("a base B foi preparada com outra configuração (configuration_sha256 do manifest)")
    used = {norm(k): v for k, v in manifest["inputs"].items()}
    read = lambda p: used.get(norm(p)) or used.get(norm(Path(p).resolve()))
    bad = [f"{k}: {p}" for k, v in summary["insumos"].items() for p, d in v["sha256"].items() if read(p) != d or sha(p) != d]
    if bad:
        raise SystemExit(f"a base B não leu os insumos aprovados: {bad[:10]}")
    summary["camadas"] = layers["sha256"]
    return summary


# --- funções puras (testadas em tests/test_rodada4.py) --------------------------------------------------------------------------------------------

def panel_sources(formation_columns: list, panel_columns: list) -> dict:
    """{coluna da formação: coluna do painel de onde ela é copiada, ou None}, como na base da rodada3: com candidatos, as colunas de mercado do painel (e as que colidem com a
    seleção) entram como v10d_<coluna>, e a coluna sem prefixo vem da seleção."""
    panel, formation = set(panel_columns), set(formation_columns)
    out = {}
    for c in formation_columns:
        if c.startswith("v10d_") and c[5:] in panel:
            out[c] = c[5:]
        elif f"v10d_{c}" in formation or c not in panel or c in ("company_id", "formation_date"):
            out[c] = None
        else:
            out[c] = c
    return out


FORMATION_CELL = {"tabela": pl.String, "company_id": pl.String, "formation_date": pl.String, "reference_date": pl.String, "coluna": pl.String,
                  "coluna_painel": pl.String, "classe": pl.String, "regra": pl.String, "antes": pl.String, "depois": pl.String, "prova": pl.String}


def classify_formation_cells(diff: pl.DataFrame, cells: pl.DataFrame, sources: dict, table: str) -> pl.DataFrame:
    """As células diferentes de uma tabela de demonstrações da formação (``diff``: company_id, formation_date, reference_date da linha, coluna, antes, depois), com a classe
    da célula do painel de que ela é cópia fiel (``cells``: painel/celulas_painel.csv; antes e depois iguais aos do painel, e classe aceita ou ruido). O resto é inesperada:
    coluna fora do painel, célula do painel igual nos dois releases, cópia infiel ou célula do painel sem causa."""
    mapping = pl.DataFrame({"coluna": list(sources), "coluna_painel": list(sources.values())}, schema={"coluna": pl.String, "coluna_painel": pl.String})
    d = diff.join(mapping, on="coluna", how="left")
    p = cells.select("company_id", "reference_date", pl.col("coluna").alias("coluna_painel"), pl.col("antes").alias("@antes"), pl.col("depois").alias("@depois"),
                     pl.col("classe").alias("@classe"), pl.col("regra").alias("@regra"))
    d = d.join(p, on=["company_id", "reference_date", "coluna_painel"], how="left")
    faithful = (canonical(pl.col("antes")).eq_missing(canonical(pl.col("@antes"))) & canonical(pl.col("depois")).eq_missing(canonical(pl.col("@depois")))
                & pl.col("@classe").is_not_null())
    ok = faithful & pl.col("@classe").is_in([*ACCEPTED, NOISE])
    proof = (pl.when(pl.col("coluna_painel").is_null()).then(pl.lit("coluna fora do painel")).when(pl.col("@classe").is_null())
             .then(pl.lit("célula do painel igual nos dois releases")).when(~faithful).then(pl.lit("cópia infiel da célula do painel"))
             .when(~ok).then(pl.lit("célula do painel sem causa"))
             .otherwise(pl.concat_str(pl.lit("painel "), pl.col("company_id"), pl.lit(" "), pl.col("reference_date"), pl.lit(" "), pl.col("coluna_painel"))))
    return d.with_columns(pl.when(ok).then(pl.col("@classe")).otherwise(pl.lit(NO_CAUSE)).alias("classe"),
                          pl.when(ok).then(pl.col("@regra")).otherwise(pl.lit(None, pl.String)).alias("regra"), proof.alias("prova"),
                          pl.lit(table).alias("tabela")).select(list(FORMATION_CELL))


def dropped_check(old_columns: list, new_columns: list, declared: list) -> dict:
    """As colunas de uma tabela da base ou da formação nova: as da antiga menos as declaradas (as que existiam), sem coluna nova e na mesma ordem."""
    gone = [c for c in old_columns if c not in new_columns]
    added = [c for c in new_columns if c not in old_columns]
    order = [c for c in old_columns if c in new_columns] == [c for c in new_columns if c in old_columns]
    expected = [c for c in declared if c in old_columns]
    return {"retiradas": gone, "novas": added, "declaradas_presentes_na_antiga": expected, "ordem_igual": order,
            "ok": sorted(gone) == sorted(expected) and not added and order}


def same_but_dropped(old: pl.DataFrame, new: pl.DataFrame, declared: list) -> dict:
    """Uma tabela que só perde as colunas declaradas (as que existiam): as colunas como em dropped_check, e o resto igual célula a célula, na mesma ordem de linhas."""
    columns = dropped_check(old.columns, new.columns, declared)
    rest = old.drop([c for c in declared if c in old.columns])
    same = columns["ok"] and rest.columns == new.columns and rest.cast(pl.String).equals(new.cast(pl.String))
    return {"colunas": columns, "resto_igual": bool(same), "ok": bool(same)}


def curated_report_check(new: dict, old: dict, live_log: pl.DataFrame) -> dict:
    """As chaves curadas sem linha de formação (o relatório de base.row_flags) contra as da camada da rodada3 que a capunica_base leu. As contagens de células de TTM
    (TTM_CELL_COUNTS) ficam fora: são registradas, porque a trilha muda nas chaves de exceção. capitalizacao_viva_sem_linha pode ganhar só chaves de fim de trimestre do
    log da marca da regra b (``live_log``: company_id, ano_mes, origem; a capunica marcou pela camada, sem passar por row_flags) e não pode perder nenhuma. As outras chaves
    têm de ser iguais."""
    norm_ = lambda v: json.loads(json.dumps(v, default=str))
    a, b = norm_({k: v for k, v in old.items() if k not in TTM_CELL_COUNTS}), norm_({k: v for k, v in new.items() if k not in TTM_CELL_COUNTS})
    live = "capitalizacao_viva_sem_linha"
    others = sorted(k for k in set(a) | set(b) if k != live and a.get(k) != b.get(k))
    before, after = {tuple(x) for x in a.get(live) or []}, {tuple(x) for x in b.get(live) or []}
    quarter = live_log.filter(pl.col("ano_mes").str.slice(5, 2).is_in(["03", "06", "09", "12"]))
    allowed = {tuple(x) for x in quarter.select("company_id", "ano_mes").rows()}
    gained, lost = sorted(after - before), sorted(before - after)
    loose = [k for k in gained if k not in allowed]
    return {"chaves_diferentes": others, "capitalizacao_viva_ganhou": len(gained), "capitalizacao_viva_ganhou_fora_do_log": loose[:20],
            "capitalizacao_viva_perdeu": lost[:20], "contagens_ttm": {k: [old.get(k), new.get(k)] for k in TTM_CELL_COUNTS},
            "ok": not others and not loose and not lost}


def field_diff(old: pl.DataFrame, new: pl.DataFrame, key: list) -> pl.DataFrame:
    """Uma linha por (chave, campo) que difere entre duas camadas lidas como texto (lista = itens separados por |): campo, antes, depois; 'linha nova' e 'linha retirada'
    como campo para a chave só num lado. As colunas têm de ser as mesmas, na mesma ordem (``extra`` de new fora disso para a execução)."""
    if list(old.columns) != list(new.columns):
        raise SystemExit(f"a camada mudou de colunas: só na antiga {[c for c in old.columns if c not in new.columns]}, só na nova {[c for c in new.columns if c not in old.columns]}")
    text = lambda f: f.with_columns(*[(pl.col(c).list.eval(pl.element().cast(pl.String)).list.join("|") if isinstance(t, pl.List) else pl.col(c).cast(pl.String))
                                      for c, t in f.schema.items()])
    old, new = text(old), text(new)
    columns = [c for c in old.columns if c not in key]
    j = old.with_columns(pl.lit(True).alias("@a")).join(new.with_columns(pl.lit(True).alias("@b")), on=key, how="full", coalesce=True, suffix="@novo", nulls_equal=True)
    schema = {**{k: pl.String for k in key}, "campo": pl.String, "antes": pl.String, "depois": pl.String}
    parts = [j.filter(pl.col("@a").is_null()).select(*key, pl.lit("linha nova").alias("campo"), pl.lit(None, pl.String).alias("antes"), pl.lit(None, pl.String).alias("depois")),
             j.filter(pl.col("@b").is_null()).select(*key, pl.lit("linha retirada").alias("campo"), pl.lit(None, pl.String).alias("antes"),
                                                       pl.lit(None, pl.String).alias("depois"))]
    both = j.filter(pl.col("@a").is_not_null() & pl.col("@b").is_not_null())
    parts += [both.filter(pl.col(c).ne_missing(pl.col(f"{c}@novo"))).select(*key, pl.lit(c).alias("campo"), pl.col(c).alias("antes"), pl.col(f"{c}@novo").alias("depois"))
              for c in columns]
    return pl.concat([p.cast(schema) for p in parts]).sort(key + ["campo"])


def is_order_only(a, b) -> bool:
    """Dois textos de lista (itens separados por |) com os mesmos itens noutra ordem."""
    if a is None or b is None or a == b or "|" not in a:
        return False
    return sorted(a.split("|")) == sorted(b.split("|"))


def classify_layer(diff: pl.DataFrame, covered: pl.DataFrame, keys: pl.DataFrame, layer: str) -> pl.DataFrame:
    """Classes das diferenças de uma camada por célula (company_id, reference_date, variable, campo, antes, depois):
    - so_ordem: o campo é uma lista com os mesmos itens noutra ordem (o motor lista na ordem em que lê, e o preparo agora ordena as linhas novas);
    - regra: o valor (campo value) mudou, e a célula está em ``covered`` (as células cobertas pela regra da rodada4 pelas fontes cujo valor mudou: rules.attach_cells);
    - metadado_da_regra: outro campo mudou numa célula coberta, ou numa demonstração que é chave de exceção (``keys``);
    - inesperada: o resto, inclusive linha nova ou retirada."""
    c = covered.select(CELL).unique().with_columns(pl.lit(True).alias("@coberta"))
    k = keys.select(PK).unique().with_columns(pl.lit(True).alias("@chave"))
    d = diff.join(c, on=CELL, how="left").join(k, on=PK, how="left").with_columns(pl.col("@coberta").fill_null(False), pl.col("@chave").fill_null(False))
    order = pl.struct("antes", "depois").map_elements(lambda r: is_order_only(r["antes"], r["depois"]), return_dtype=pl.Boolean)
    side = pl.col("campo").is_in(["linha nova", "linha retirada"])
    cls = (pl.when(side).then(pl.lit(NO_CAUSE)).when(order).then(pl.lit(LAYER_ORDER)).when((pl.col("campo") == "value") & pl.col("@coberta")).then(pl.lit(LAYER_RULE))
           .when((pl.col("campo") != "value") & (pl.col("@coberta") | pl.col("@chave"))).then(pl.lit(LAYER_META)).otherwise(pl.lit(NO_CAUSE)))
    return d.with_columns(pl.lit(layer).alias("camada"), cls.alias("classe"),
                          pl.when(cls.is_in([LAYER_RULE, LAYER_META])).then(pl.lit(RULE_ID)).otherwise(pl.lit(None, pl.String)).alias("regra")).drop("@coberta", "@chave")


def classify_marks(diff: pl.DataFrame, references: pl.DataFrame, keys: pl.DataFrame, inherited: pl.DataFrame) -> pl.DataFrame:
    """Classes das diferenças das marcas por (company_id, formation_date, campo = coluna da marca): herdada quando a coluna é de TTM_MARKS e a demonstração da linha
    (``references``: company_id, formation_date, reference_date) é chave de exceção, ou quando a coluna é revisao_conhecida_nao_usada e a linha tem diferença aceita das
    revisões (``inherited``: company_id, formation_date); so_ordem para listas na mesma ordem trocada; o resto inesperada (capitalizacao_viva_corrigida e curadoria_pendente
    nunca mudam: a capitalização e o anchor são os mesmos)."""
    k = keys.select(PK).unique().with_columns(pl.lit(True).alias("@chave"))
    i = inherited.select(KEY).unique().with_columns(pl.lit(True).alias("@revisao"))
    d = diff.join(references, on=KEY, how="left").join(k, on=PK, how="left").join(i, on=KEY, how="left")
    side = pl.col("campo").is_in(["linha nova", "linha retirada"])
    order = pl.struct("antes", "depois").map_elements(lambda r: is_order_only(r["antes"], r["depois"]), return_dtype=pl.Boolean)
    hit = ((pl.col("campo").is_in(list(TTM_MARKS)) & pl.col("@chave").fill_null(False))
           | ((pl.col("campo") == "revisao_conhecida_nao_usada") & pl.col("@revisao").fill_null(False)))
    cls = pl.when(side).then(pl.lit(NO_CAUSE)).when(order).then(pl.lit(LAYER_ORDER)).when(hit).then(pl.lit(LAYER_INHERITED)).otherwise(pl.lit(NO_CAUSE))
    return d.with_columns(pl.lit("marcas").alias("camada"), cls.alias("classe"),
                          pl.when(cls == LAYER_INHERITED).then(pl.lit(RULE_ID)).otherwise(pl.lit(None, pl.String)).alias("regra")).drop("@chave", "@revisao")


def gretl_removed(old_columns: list, new_columns: list, aliases: list) -> dict:
    """A exportação do Gretl: as colunas que saíram são exatamente os nomes (``aliases``) das colunas declaradas que existiam na antiga, e nenhuma entrou."""
    gone = sorted(c for c in old_columns if c not in new_columns)
    added = sorted(c for c in new_columns if c not in old_columns)
    expected = sorted(a for a in aliases if a in old_columns)
    return {"retiradas": gone, "novas": added, "esperadas": expected, "ok": gone == expected and not added}


def cell_kind(cls: str) -> str:
    """forte (admite mudança de valor), metadado (não admite mudança numérica sem célula forte na linha) ou ruido."""
    if cls == NOISE:
        return "ruido"
    if cls in (LAYER_META, LAYER_INHERITED, LAYER_ORDER):
        return "metadado"
    return "forte"


ACCEPTED_FORMATION = (DIRECT, DERIVED, COMPANION, SUMMARY, FOLLOW, NOISE)


def identity_now() -> dict:
    return identity(*BASE_IDENTITY)


def write_csv(frame: pl.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.write_csv(path)
    return path


def dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)

