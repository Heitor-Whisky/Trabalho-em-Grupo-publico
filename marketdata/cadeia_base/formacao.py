"""Etapas 3 e 5: as formações A e B sobre o painel novo. Cópia fiel de data/audits/rodada5_base_20261212/configurar_formacao.py (``configurar``) e
comparar_formacao.py (``comparar``).

``configurar`` (etapa 3): copia as configurações das formações A e B da base anterior (<staging_anterior>/formacao/<A|B>/formacao.json) e troca só
inputs.panel (do painel anterior para data/live/<rótulo>/painel_fundamentos.parquet) e output (<staging>/formacao/<A|B>/resultado). O painel antigo
tem de ter o sha256 do painel anterior, e cada insumo mantido o sha256 que o manifest da formação anterior registrou (lido pela forma absoluta ou
relativa, comum.lookup). A configuração cita caminho absoluto: o motor resolve caminho relativo contra a pasta da configuração, fora do projeto.
Depois rodam as formações (etapa 4: ``python -m marketdata formation <staging>/formacao/<A|B>/formacao.json``, uma de cada vez).

``comparar`` (etapa 5): cada formação nova contra a da base anterior, arquivo por arquivo e sem tolerância. Em cada data, a formação copia para a
linha (companhia, data) as colunas da demonstração escolhida no painel, na reference_date dela. Então uma célula da formação só pode mudar se a
célula do painel na mesma (company_id, reference_date, coluna) mudou, e tem de ser cópia fiel (antes = painel anterior, depois = painel novo) de uma
célula com causa (painel/celulas_painel.csv: regra, documento_novo ou ruido). A demonstração escolhida só pode mudar (linha que troca de referência,
nova ou retirada) numa companhia com documento novo: as regras não mudam a data de entrega dos documentos. Colunas: entra só a coluna nova do painel
que celulas_painel aceitou, na forma da formação (a mesma ou v10d_<coluna>); nenhuma sai. Os outros arquivos (retornos, candidatos, calendário,
seleção) têm de ser iguais byte a byte, salvo nas companhias com documento novo. As contagens de por_data.csv não têm companhia: têm de ser, dos dois
lados, a recontagem do painel da própria formação, e o mesmo vale para os resumos do painel no manifest. Fora deles, no manifest mudam só o painel, a
saída, a identidade do código (registrada) e a forma dos caminhos. Chave repetida numa tabela de demonstração reprova. Saídas em formacao/:
configuracao.json, comparacao.json e celulas_<A|B>.csv.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.cadeia_base.celulas_painel import IDENTITY as CELLS_IDENTITY
from marketdata.cadeia_base.comum import (KEY, NEW_DOCS, NO_CAUSE, NOISE, PANEL_TABLE, RULE, _text, absolute, approved, approved_preflight, assert_writable, canonical,
                                          exact_differs, guard_published, identity, key, lookup, modules, panel_sources, read_json, real, rel, sha, write_json)
from marketdata.services.formation_panel import REASONS

CONFIG_IDENTITY = ("comum", "config", "formacao")
COMPARE_IDENTITY = ("comum", "config", "formacao")
PREVIOUS = "demonstracoes_anteriores.parquet"
COUNTS = "por_data.csv"
STATEMENT_TABLES = {PANEL_TABLE: KEY, PREVIOUS: ["formation_date", "company_id", "reference_date"]}
MANIFEST_CHANGES = {"config.inputs.panel", "config.output"}
ACCEPTED_FORMATION = (RULE, NEW_DOCS, NOISE)


def paths(value) -> list:
    return [Path(v) for v in value] if isinstance(value, list) else [Path(value)]


def configurar(c):
    guard_published(c)
    approved_preflight(c)
    approved(c, "conferencia_painel.json", modules(*CELLS_IDENTITY))
    out, summary, writes = c.O / "formacao", {}, {}
    assert_writable(c, out, c.FORMATION)
    old_panel_sha = sha(c.OLD_PANEL)
    for run in ("A", "B"):
        old = c.OLD_FORMATION / run
        cfg = read_json(old / "formacao.json")
        recorded = read_json(old / "resultado/manifest.json")["inputs"]
        before = cfg["inputs"]["panel"]
        if lookup(c, recorded, before) != old_panel_sha or sha(before) != old_panel_sha:
            raise SystemExit(f"{run}: o painel da formação da {c.PREVIOUS} não é o da {c.PREVIOUS} ({before})")
        checked, bad = 0, []
        for name, value in cfg["inputs"].items():
            for p in paths(value):
                if lookup(c, recorded, p) is None or not real(p).exists() or sha(p) != lookup(c, recorded, p):
                    bad.append(f"{name}: {p}")
                checked += 1
        if bad:
            raise SystemExit(f"{run}: insumos ausentes ou diferentes do manifest da formação da {c.PREVIOUS}: {bad}")
        folder = c.FORMATION / run
        if folder.exists():
            raise SystemExit(f"{folder} já existe")
        new = json.loads(json.dumps(cfg))
        new["inputs"]["panel"] = absolute(c, c.PANEL)
        new["output"] = absolute(c, folder / "resultado")
        changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
        changed_inputs = sorted(k for k in set(cfg["inputs"]) | set(new["inputs"]) if cfg["inputs"].get(k) != new["inputs"].get(k))
        if changed != ["inputs", "output"] or changed_inputs != ["panel"]:
            raise SystemExit(f"{run}: a configuração mudou além do painel e da saída: {changed} {changed_inputs}")
        writes[folder] = new
        summary[run] = {"origem": rel(c, old / "formacao.json"), "origem_sha256": sha(old / "formacao.json"), "configuracao": rel(c, folder / "formacao.json"),
                        "insumos_conferidos": checked, "painel": {"antes": rel(c, before), "antes_sha256": old_panel_sha, "depois": rel(c, c.PANEL), "depois_sha256": sha(c.PANEL)}}
    for folder, new in writes.items():
        folder.mkdir(parents=True)
        (folder / "formacao.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    for run in ("A", "B"):
        summary[run]["configuracao_sha256"] = sha(c.FORMATION / run / "formacao.json")
    write_json(out / "configuracao.json", {"tudo_ok": True, **summary, "identidade": identity(c, *modules(*CONFIG_IDENTITY))})
    print(json.dumps({k: v["configuracao"] for k, v in summary.items()}, ensure_ascii=False))

FORMATION_CELL = {"tabela": pl.String, "company_id": pl.String, "formation_date": pl.String, "reference_date": pl.String, "coluna": pl.String,
                  "coluna_painel": pl.String, "classe": pl.String, "regras": pl.String, "antes": pl.String, "depois": pl.String, "prova": pl.String}


def read(path: Path) -> pl.DataFrame:
    frame = pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)
    return frame.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("formation_date", "reference_date") if c in frame.columns)


def flat(value, prefix=""):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out |= flat(v, f"{prefix}.{k}" if prefix else str(k))
        return out
    return {prefix: value}


def tally(frame: pl.DataFrame, column: str) -> list:
    return frame.group_by(column).len().to_dicts()


def recount_manifest(panel: pl.DataFrame) -> dict:
    """{campo do manifest: contagem}: os resumos que ``formation_panel.execute`` tira do painel que ele grava, refeitos desse painel (só os que as colunas permitem)."""
    has, selected = set(panel.columns).issuperset, pl.col("selection_status") == "selected"
    filled = {f"market_signals.filled.{c}": int(panel[c].is_not_null().sum()) for c in ("mom_12_1", "beta_capm", "market_value", "ret_capm_3m", "ret_ff3_3m") if c in panel.columns}
    return {"rows": panel.height, "companies": panel["company_id"].n_unique(),
            "statements_serving_two_dates": panel.group_by("company_id", "reference_date").len().filter(pl.col("len") > 1).height,
            "instrument_carried_rows": int(panel["instrument_carried_from"].is_not_null().sum()), "return_status": tally(panel, "return_status_3m"), **filled,
            **({"selection_reason": tally(panel, "selection_reason"), "selected_share_class": tally(panel.filter(selected), "share_class")}
               if has(["selection_reason", "selection_status", "share_class"]) else {}),
            **({"selection_tier": tally(panel, "selection_tier")} if has(["selection_tier"]) else {}),
            **({"selected_rows_by_price_source": tally(panel.filter(selected), "entry_price_source_3m"),
                "observed_returns_by_price_source": tally(panel.filter(pl.col("return_status_3m") == "observed"), "entry_price_source_3m")}
               if has(["selection_status", "entry_price_source_3m"]) else {}),
            **({"benchmark_missing_windows": int((~panel["benchmark_available_3m"].fill_null(False)).sum())} if has(["benchmark_available_3m"]) else {}),
            **({"alternative_differs_rows": int(panel["alt_differs"].sum()),
                "alternative_share_class": tally(panel.filter(pl.col("alt_instrument_id").is_not_null()), "alt_share_class")}
               if has(["alt_differs", "alt_instrument_id", "alt_share_class"]) else {}),
            **({"return_corrections_applied": int(panel["return_correction_3m"].is_not_null().sum())} if has(["return_correction_3m"]) else {}),
            **({"return_corrections_by_type": tally(panel.filter(pl.col("return_correction_type_3m").is_not_null()), "return_correction_type_3m")}
               if has(["return_correction_type_3m"]) else {}),
            **({"beyond_panel_reference_horizon_dates": [str(d) for d in panel.filter(pl.col("beyond_panel_reference_horizon"))["formation_date"].unique().to_list()]}
               if has(["beyond_panel_reference_horizon"]) else {}),
            **({"market_signals.factor_status_3m": tally(panel.filter(pl.col("provider_symbol").is_not_null()), "factor_status_3m")} if has(["factor_status_3m", "provider_symbol"]) else {})}


def _unordered(value):
    """A contagem sem a ordem das linhas: o motor ordena algumas só pelo tamanho, e o empate sai em qualquer ordem."""
    return sorted(json.dumps(v, sort_keys=True, ensure_ascii=False) for v in value) if isinstance(value, list) else value


def manifest_check(c, old: dict, new: dict, old_sha: str, new_sha: str, panels: tuple) -> dict:
    """O que mudou no manifest. Um resumo do painel (``recount_manifest``) pode mudar com ele, mas tem de ser, dos dois lados, a contagem do painel gravado."""
    a, b = flat({k: v for k, v in old.items() if k != "inputs"}), flat({k: v for k, v in new.items() if k != "inputs"})
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    code = [k for k in changed if k.startswith("code")]
    counts = [recount_manifest(p) for p in panels]
    wrong = sorted({k for side, count in zip((a, b), counts) for k, v in count.items() if k in side and _unordered(side[k]) != _unordered(v)})
    recounted = [k for k in changed if all(k in side and k in count for side, count in zip((a, b), counts)) and k not in wrong]
    loose = [k for k in changed if k not in MANIFEST_CHANGES and k not in code and k not in recounted]
    ia, ib = ({key(c, k): v for k, v in m["inputs"].items()} for m in (old, new))
    pa, pb = ([k for k in i if k.endswith("/painel_fundamentos.parquet")] for i in (ia, ib))
    inputs_ok = (len(pa) == 1 and len(pb) == 1 and ia[pa[0]] == old_sha and ib[pb[0]] == new_sha
                 and {k: v for k, v in ia.items() if k != pa[0]} == {k: v for k, v in ib.items() if k != pb[0]})
    return {"campos_mudados": changed, "identidade_do_codigo_mudou": code, "resumos_recontados": recounted, "resumos_errados": wrong,
            "fora_do_esperado": loose, "insumos_ok": inputs_ok, "ok": not loose and not wrong and inputs_ok}


def classify(diff: pl.DataFrame, cells: pl.DataFrame, sources: dict, table: str) -> pl.DataFrame:
    mapping = pl.DataFrame({"coluna": list(sources), "coluna_painel": list(sources.values())}, schema={"coluna": pl.String, "coluna_painel": pl.String})
    d = diff.join(mapping, on="coluna", how="left")
    p = cells.select("company_id", "reference_date", pl.col("coluna").alias("coluna_painel"), pl.col("antes").alias("@antes"), pl.col("depois").alias("@depois"),
                     pl.col("classe").alias("@classe"), pl.col("regras").alias("@regras"))
    d = d.join(p, on=["company_id", "reference_date", "coluna_painel"], how="left")
    faithful = (canonical(pl.col("antes")).eq_missing(canonical(pl.col("@antes"))) & canonical(pl.col("depois")).eq_missing(canonical(pl.col("@depois")))
                & pl.col("@classe").is_not_null())
    ok = faithful & pl.col("@classe").is_in(list(ACCEPTED_FORMATION))
    proof = (pl.when(pl.col("coluna_painel").is_null()).then(pl.lit("coluna fora do painel")).when(pl.col("@classe").is_null())
             .then(pl.lit("célula do painel igual nos dois releases")).when(~faithful).then(pl.lit("cópia infiel da célula do painel"))
             .when(~ok).then(pl.lit("célula do painel sem causa"))
             .otherwise(pl.concat_str(pl.lit("painel "), pl.col("company_id"), pl.lit(" "), pl.col("reference_date"), pl.lit(" "), pl.col("coluna_painel"))))
    return d.with_columns(pl.when(ok).then(pl.col("@classe")).otherwise(pl.lit(NO_CAUSE)).alias("classe"), pl.col("@regras").alias("regras"), proof.alias("prova"),
                          pl.lit(table).alias("tabela")).select(list(FORMATION_CELL))


def compare(c, run: str, cells: pl.DataFrame, panel_columns: list, old_sha: str, new_sha: str, new_docs: list, new_columns: list) -> tuple:
    old_dir, new_dir = c.OLD_FORMATION / run / "resultado", c.FORMATION / run / "resultado"
    files_old = {p.relative_to(old_dir).as_posix() for p in old_dir.rglob("*") if p.is_file()}
    files_new = {p.relative_to(new_dir).as_posix() for p in new_dir.rglob("*") if p.is_file()}
    out = {"so_na_antiga": sorted(files_old - files_new), "so_na_nova": sorted(files_new - files_old), "iguais": [], "diferentes": [], "por_tabela": {}}
    allowed_columns = {c for n in new_columns for c in (n, f"v10d_{n}")}
    frames = []
    for name in sorted(files_old & files_new):
        a, b = old_dir / name, new_dir / name
        same = sha(a) == sha(b)
        if same:
            out["iguais"].append(name)
        if name == COUNTS:  # também quando o arquivo é igual: a contagem pode ter ficado para trás do painel
            fa, fb = read(a), read(b)
            # não tem companhia: vale se, dos dois lados, é a recontagem do painel da própria formação, que esta etapa confere célula a célula
            recounted = {side: f.sort("formation_date").equals(recount(folder, f)) for side, f, folder in (("antiga", fa, old_dir), ("nova", fb, new_dir))}
            ok = fa.columns == fb.columns and all(recounted.values())
            out["por_tabela"][name] = {"igual_a_recontagem_do_painel": recounted, "ok": ok}
            if not ok:
                out["diferentes"].append(name)
            continue
        if same:
            continue
        if name == "manifest.json":
            out["manifesto"] = manifest_check(c, read_json(a), read_json(b), old_sha, new_sha, (read(old_dir / PANEL_TABLE), read(new_dir / PANEL_TABLE)))
            continue
        fa, fb = read(a), read(b)
        if name not in STATEMENT_TABLES:
            # outra tabela só pode mudar nas linhas de companhia com documento novo
            same_cols = fa.columns == fb.columns
            rest = lambda f: f.filter(~pl.col("company_id").is_in(new_docs)) if "company_id" in f.columns else f
            ok = same_cols and "company_id" in fa.columns and rest(fa).cast(pl.String).equals(rest(fb).cast(pl.String))
            out["por_tabela"][name] = {"so_nas_companhias_com_documento_novo": ok}
            if not ok:
                out["diferentes"].append(name)
            continue
        key_ = STATEMENT_TABLES[name]
        repeated = {side: int(f.select(key_).is_duplicated().sum()) for side, f in (("antiga", fa), ("nova", fb))}  # as junções abaixo não veem linha repetida
        added = [c for c in fb.columns if c not in fa.columns]
        gone = [c for c in fa.columns if c not in fb.columns]
        columns_ok = not gone and set(added) <= allowed_columns and [c for c in fb.columns if c in fa.columns] == fa.columns
        only_old, only_new = fa.join(fb, on=key_, how="anti", nulls_equal=True), fb.join(fa, on=key_, how="anti", nulls_equal=True)
        loose_rows = pl.concat([only_old.select("company_id"), only_new.select("company_id")]).filter(~pl.col("company_id").is_in(new_docs))
        common = [c for c in fa.columns if c in fb.columns and c not in key_]
        both = fa.select(key_ + common).join(fb.select(key_ + common), on=key_, how="inner", suffix="@novo", nulls_equal=True)
        parts = []
        for col in common:
            d = both.filter(exact_differs(col, f"{col}@novo", fa.schema[col], fb.schema[col]))
            if d.height:
                parts.append(d.select(*[pl.col(k).cast(pl.String) for k in key_], pl.lit(col).alias("coluna"), _text(col, fa.schema[col]).alias("antes"),
                                      _text(f"{col}@novo", fb.schema[col]).alias("depois")))
        diff = pl.concat(parts) if parts else pl.DataFrame(schema={**{k: pl.String for k in key_}, "coluna": pl.String, "antes": pl.String, "depois": pl.String})
        if "reference_date" not in diff.columns:
            diff = diff.join(fb.select(*KEY, "reference_date"), on=KEY, how="left")
        moved = diff.filter(pl.col("coluna") == "reference_date") if "reference_date" in common else diff.clear()
        moved_loose = moved.filter(~pl.col("company_id").is_in(new_docs))
        # numa linha de companhia com documento novo que trocou de demonstração, toda célula muda: a causa é o documento novo
        swapped = moved.select(KEY).unique().with_columns(pl.lit(True).alias("@trocou"))
        tagged = classify(diff.select("company_id", "formation_date", "reference_date", "coluna", "antes", "depois"), cells, panel_sources(fb.columns, panel_columns), name)
        tagged = (tagged.join(swapped, on=KEY, how="left")
                  .with_columns(pl.when(pl.col("@trocou").fill_null(False) & pl.col("company_id").is_in(new_docs)).then(pl.lit(NEW_DOCS)).otherwise(pl.col("classe")).alias("classe"),
                                pl.when(pl.col("@trocou").fill_null(False) & pl.col("company_id").is_in(new_docs)).then(pl.lit("demonstração escolhida mudou com documento novo"))
                                .otherwise(pl.col("prova")).alias("prova")).drop("@trocou"))
        # a coluna nova: toda célula dela é a cópia da célula do painel na demonstração da linha (conferida no total: valores iguais aos do painel novo)
        new_cells = {}
        for col in added:
            source = col[5:] if col.startswith("v10d_") else col
            panel = pl.read_parquet(c.PANEL, columns=["company_id", "reference_date", source]).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
            j = fb.select(*KEY, "reference_date", pl.col(col).alias("@f")).join(panel.rename({source: "@p"}), on=["company_id", "reference_date"], how="left")
            new_cells[col] = {"linhas": j.height, "com_valor": int(j["@f"].is_not_null().sum()), "diferentes_do_painel": int(j.filter(pl.col("@f").ne_missing(pl.col("@p"))).height)}
        frames.append(tagged)
        out["por_tabela"][name] = {"colunas_novas": added, "colunas_retiradas": gone, "colunas_ok": columns_ok, "colunas_novas_celulas": new_cells,
                                   "linhas_so_na_antiga": only_old.height, "linhas_so_na_nova": only_new.height, "linhas_fora_de_documento_novo": loose_rows.height,
                                   "celulas": tagged.height, "trocas_de_referencia": moved.height, "trocas_fora_de_documento_novo": moved_loose.height, "linhas_repetidas": repeated,
                                   "por_classe": dict(sorted(tagged.group_by("classe").len().iter_rows())) if tagged.height else {}}
        out["por_tabela"][name]["ok"] = (columns_ok and not any(repeated.values()) and not loose_rows.height and not moved_loose.height
                                         and all(v["diferentes_do_painel"] == 0 for v in new_cells.values()))
    table = pl.concat(frames).sort("tabela", *KEY, "coluna") if frames else pl.DataFrame(schema=FORMATION_CELL)
    loose = table.filter(~pl.col("classe").is_in(list(ACCEPTED_FORMATION)))
    out["sem_causa"] = {"celulas": loose.height, "exemplos": loose.head(50).rows()}
    if "manifesto" not in out:
        out["manifesto"] = {"ok": False, "nota": "manifest.json igual ao antigo: a formação não leu o painel novo"}
    out["ok"] = (not out["so_na_antiga"] and not out["so_na_nova"] and not out["diferentes"] and out["manifesto"]["ok"] and not loose.height
                 and all(t.get("ok", True) for t in out["por_tabela"].values()))
    return out, table


def recount(folder: Path, counts: pl.DataFrame) -> pl.DataFrame:
    """por_data.csv refeito do painel da formação, com as contagens de ``formation_panel.execute``, em ordem de data; coluna que ele não escreve fica nula."""
    asked = [c for c in counts.columns if c != "formation_date"]
    panel = read(folder / PANEL_TABLE)
    known = {"companies": pl.len(), "returns_observed": (pl.col("return_status_3m") == "observed").sum(),
             "instrument_carried": pl.col("instrument_carried_from").is_not_null().sum(), **{r: (pl.col("selection_reason") == r).sum() for r in REASONS}}
    return (panel.group_by("formation_date").agg((known[c] if c in known else pl.lit(None)).cast(pl.String).alias(c) for c in asked)
            .sort("formation_date").select(counts.columns))


def digests(c) -> dict:
    out = {n: sha(c.O / "formacao" / n) for n in ("celulas_A.csv", "celulas_B.csv") if (c.O / "formacao" / n).exists()}
    for run in ("A", "B"):
        path = c.FORMATION / run / "resultado" / PANEL_TABLE
        if path.exists():
            out[f"painel_{run}"] = sha(path)
    return out


def approved_formation(c) -> dict:
    approved_preflight(c)
    result = approved(c, "formacao/comparacao.json", modules(*COMPARE_IDENTITY))
    if result.get("sha256") != digests(c):
        raise SystemExit("a comparação da formação não aprovou estas formações: rode-a de novo")
    return result


def comparar(c):
    guard_published(c)
    approved_preflight(c)
    painel = approved(c, "conferencia_painel.json", modules(*CELLS_IDENTITY))
    approved(c, "formacao/configuracao.json", modules(*CONFIG_IDENTITY))
    out = c.O / "formacao"
    for name in ("comparacao.json", "celulas_A.csv", "celulas_B.csv"):
        (out / name).unlink(missing_ok=True)
    cells_path = c.O / "painel/celulas_painel.csv"
    if sha(cells_path) != painel["sha256"]["celulas_painel.csv"]:
        raise SystemExit("painel/celulas_painel.csv não é o que celulas_painel.py aprovou")
    new_sha, old_sha = sha(c.PANEL), sha(c.OLD_PANEL)
    if new_sha != painel["painel_sha256"][c.LABEL] or old_sha != painel["painel_sha256"][c.PREVIOUS]:
        raise SystemExit("um painel mudou depois de celulas_painel.py")
    cells = pl.read_csv(cells_path, infer_schema_length=0)
    panel_columns = list(pl.read_parquet_schema(c.PANEL))
    new_docs, new_columns = painel["companhias_com_documento_novo"], painel["colunas_novas"]
    result = {"painel_sha256": {c.PREVIOUS: old_sha, c.LABEL: new_sha}, "celulas_painel_por_classe": painel["por_classe"], "companhias_com_documento_novo": new_docs}
    for run in ("A", "B"):
        result[run], table = compare(c, run, cells, panel_columns, old_sha, new_sha, new_docs, new_columns)
        table.write_csv(out / f"celulas_{run}.csv")
    result["tudo_ok"] = result["A"]["ok"] and result["B"]["ok"]
    result["sha256"] = digests(c)
    result["identidade"] = identity(c, *modules(*COMPARE_IDENTITY))
    write_json(out / "comparacao.json", result)
    print(json.dumps({"tudo_ok": result["tudo_ok"], **{r: {k: result[r][k] for k in ("ok", "sem_causa", "diferentes")} | {"tabelas": result[r]["por_tabela"]}
                                                       for r in ("A", "B")}}, ensure_ascii=False, default=str)[:6000])
    if not result["tudo_ok"]:
        sys.exit(f"a formação nova difere da da {c.PREVIOUS} além do que o painel da {c.LABEL} explica (formacao/comparacao.json)")

