"""Etapa 7: a configuração da base nova, copiada da que fez a base anterior (<base_anterior>/base_rodada.json, com o sha256 que a trava da base anterior
aprovou). Cópia fiel de data/audits/rodada5_base_20261212/configurar_base.py.

Trocam só os insumos que decorrem do painel:
- panel, returns, fallback_panel: os da formação B nova (aprovada pela etapa 5);
- lineage, scope_equivalence, row_flags: as camadas novas (aprovadas pela etapa 6);
- documents e scale_panel: os do painel novo;
- value_corrections: a decisão de 01/12/2026 (a correção da v17 vale só sobre o valor que ela corrigiu). Parte do CSV que a base anterior leu e retira
  a correção cuja célula do painel mudou (painel/celulas_painel.csv), com a classe da célula, que tem de ser aceita. Depois acrescenta as correções
  documentadas da chave correcoes_novas da configuração, só sobre o valor errado que elas citam (add_corrections);
- output.
Todo outro insumo (universo, cadastro, mercado, capitalização, cenários) fica, com o sha256 que o manifest da base anterior registrou (comum.lookup lê
as duas formas do caminho). A configuração cita caminho absoluto: o motor resolve caminho relativo contra a pasta da configuração (fora do projeto).
Depois (etapa 8): python -m marketdata prepare-estimation <staging>/base/base.json
Saída: base/configuracao.json, base/<nome_correcoes>, base/correcoes_valor_retiradas.csv e base/correcoes_valor_acrescentadas.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.cadeia_base.camadas import approved_layers
from marketdata.cadeia_base.celulas_painel import IDENTITY as CELLS_IDENTITY
from marketdata.cadeia_base.comum import (ACCEPTED, ADDED_CORRECTIONS, FORMATION_FILES, LAYER_FILES, NOISE, PK, REMOVED_CORRECTIONS, absolute, approved, assert_writable, guard_published,
                                          identity, lookup, modules, previous_approval, read_json, real, rel, sha, strings, write_json)

IDENTITY = ("comum", "config", "base")


def retire_corrections(corrections: pl.DataFrame, cells: pl.DataFrame) -> tuple:
    """(mantidas, retiradas): uma correção da v17 (company_id, reference_date, variable) cuja célula do painel mudou (``cells``: celulas_painel.csv) sai, com a classe da
    célula. O ruído (abaixo do que o release conta) não retira correção."""
    c = cells.filter(pl.col("classe") != NOISE).select(*PK, pl.col("coluna").alias("variable"), "classe").unique(subset=[*PK, "variable"])
    marked = corrections.join(c, on=[*PK, "variable"], how="left")
    return marked.filter(pl.col("classe").is_null()).drop("classe"), marked.filter(pl.col("classe").is_not_null())


def add_corrections(kept: pl.DataFrame, new: pl.DataFrame, panel: pl.DataFrame) -> tuple:
    """(correções, acrescentadas, dispensadas): cada correção nova entra só se o painel ainda traz, em toda linha daquele balanço, o valor errado que ela cita
    (``valor_original``). Se o painel já traz o valor certo, ela é dispensada, com registro; se traz um terceiro valor, a cadeia para e o documento é lido de novo."""
    missing = [k for k in (*PK, "variable", "action", "reason", "evidence", "valor_original", "new_value") if k not in new.columns]
    if missing:
        raise SystemExit(f"correções novas sem as colunas {missing}")
    if new.select(pl.struct(*PK, "variable").is_duplicated().any()).item() or new.join(kept, on=[*PK, "variable"], how="semi").height:
        raise SystemExit("correção nova repetida, ou de célula que a base anterior já corrige")
    if new.filter(pl.col("action") != "documented_value").height:
        raise SystemExit("correção nova só com action = documented_value")
    panel = panel.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    same = lambda a, b: a is not None and abs(a - b) <= 1e-9 * max(1.0, abs(b))
    status, bad = [], []
    for r in new.iter_rows(named=True):
        rows = panel.filter((pl.col("company_id") == r["company_id"]) & (pl.col("reference_date") == r["reference_date"]))
        values = rows[r["variable"]].cast(pl.Float64).to_list() if r["variable"] in rows.columns else []
        if values and all(same(v, float(r["valor_original"])) for v in values):
            status.append("acrescentada")
        elif values and all(same(v, float(r["new_value"])) for v in values):
            status.append("dispensada")
        else:
            status.append("diferente")
            bad.append((r["company_id"], r["reference_date"], r["variable"], values[:3]))
    if bad:
        raise SystemExit(f"o painel não traz o valor que a correção nova cita (nem o corrigido): leia o documento de novo: {bad[:10]}")
    marked = new.with_columns(pl.Series("situacao", status, dtype=pl.String))
    added, spared = (marked.filter(pl.col("situacao") == s).drop("situacao") for s in ("acrescentada", "dispensada"))
    return pl.concat([kept, added], how="diagonal") if added.height else kept, added, spared


def approved_base_config(c) -> dict:
    """base/configuracao.json, só se a base B leu a configuração gravada e cada insumo com o sha256 aprovado."""
    from marketdata.utils.files import compute_text_sha256

    layers = approved_layers(c)
    summary = approved(c, "base/configuracao.json", modules(*IDENTITY))
    config = c.RUN_BASE / "base.json"
    if not config.exists() or sha(config) != summary.get("configuracao_sha256"):
        raise SystemExit("a etapa da configuração da base não gravou esta configuração: rode a cadeia de novo a partir dela")
    manifest = read_json(c.RUN_BASE / "resultado/manifest.json")
    if manifest.get("configuration_sha256") != compute_text_sha256(config):
        raise SystemExit("a base B foi preparada com outra configuração (configuration_sha256 do manifest)")
    bad = [f"{k}: {p}" for k, v in summary["insumos"].items() for p, d in v["sha256"].items() if lookup(c, manifest["inputs"], p) != d or sha(p) != d]
    if bad:
        raise SystemExit(f"a base B não leu os insumos aprovados: {bad[:10]}")
    summary["camadas"] = layers["sha256"]
    return summary


def main(c):
    guard_published(c)
    approved_layers(c)
    painel = approved(c, "conferencia_painel.json", modules(*CELLS_IDENTITY))
    out = c.O / "base"
    assert_writable(c, c.RUN_BASE, out)
    if c.RUN_BASE.exists():
        raise SystemExit(f"{c.RUN_BASE} já existe")
    old_path = c.OLD_BASE / "base_rodada.json"
    if sha(old_path) != previous_approval(c)["base"]["base.json"]:
        raise SystemExit(f"base_rodada.json da {c.OLD_BASE.name} difere do base.json que a cadeia da {c.PREVIOUS} aprovou")
    cfg = read_json(old_path)
    recorded = read_json(c.OLD_BASE / "manifest.json")["inputs"]
    inputs, new = cfg["inputs"], json.loads(json.dumps(cfg))
    replace = {**{k: c.FORMATION / "B/resultado" / f for k, f in FORMATION_FILES.items()}, **{k: c.LAYERS / f for k, f in LAYER_FILES.items()},
               **{"documents": c.DOCUMENTS, "scale_panel": c.PANEL}}
    wrong = [f"{k}: {inputs.get(k)}" for k in [*replace, "value_corrections"]
             if not inputs.get(k) or not real(inputs[k]).exists() or lookup(c, recorded, inputs[k]) != sha(inputs[k])]
    if wrong:
        raise SystemExit(f"insumos da configuração da {c.PREVIOUS} fora do que ela leu: {wrong}")
    for k, p in replace.items():
        new["inputs"][k] = absolute(c, p)
    out.mkdir(parents=True, exist_ok=True)
    for name in ("configuracao.json", c.CORRECTIONS_NAME, REMOVED_CORRECTIONS, ADDED_CORRECTIONS):
        (out / name).unlink(missing_ok=True)
    if c.CORRECOES_V17 != "so_sobre_valor_corrigido":
        raise SystemExit(f"correcoes_v17 = {c.CORRECOES_V17!r}: esta cadeia só implementa a decisão de 01/12/2026")
    cells_path = c.O / "painel/celulas_painel.csv"
    if sha(cells_path) != painel["sha256"]["celulas_painel.csv"]:
        raise SystemExit("painel/celulas_painel.csv não é o que celulas_painel.py aprovou")
    original_path = Path(inputs["value_corrections"])
    original = pl.read_csv(original_path, infer_schema_length=0)
    kept, removed = retire_corrections(original, pl.read_csv(cells_path, infer_schema_length=0))
    bad_removed = removed.filter(~pl.col("classe").is_in(list(ACCEPTED)))
    if bad_removed.height:
        raise SystemExit(f"correção da v17 retirada por célula do painel sem causa aceita: {bad_removed.head(10).rows()}")
    inherited, novas = kept.height, None
    if c.NEW_CORRECTIONS:
        kept, added, spared = add_corrections(kept, pl.read_csv(c.NEW_CORRECTIONS, infer_schema_length=0), pl.read_parquet(c.FORMATION / "B/resultado" / FORMATION_FILES["panel"]))
        added.write_csv(out / ADDED_CORRECTIONS)
        novas = {"origem": rel(c, c.NEW_CORRECTIONS), "origem_sha256": sha(c.NEW_CORRECTIONS), "acrescentadas": added.height,
                 "dispensadas": [list(r) for r in spared.select(*PK, "variable").rows()], "acrescentadas_sha256": sha(out / ADDED_CORRECTIONS)}
    kept_text = kept.write_csv()
    (out / c.CORRECTIONS_NAME).write_text(kept_text, encoding="utf8", newline="")
    removed.write_csv(out / REMOVED_CORRECTIONS)
    new["inputs"]["value_corrections"] = absolute(c, c.RUN_BASE / c.CORRECTIONS_NAME)
    new["output"] = absolute(c, c.RUN_BASE / "resultado")
    swapped = sorted([*replace, "value_corrections"])
    changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
    changed_inputs = sorted(k for k in set(inputs) | set(new["inputs"]) if inputs.get(k) != new["inputs"].get(k))
    if changed != ["inputs", "output"] or changed_inputs != swapped:
        raise SystemExit(f"a configuração mudou além dos insumos do painel novo e da saída: {changed} {changed_inputs}")
    norm = lambda s: str(s).replace("\\", "/").casefold()
    stale = sorted({s for s in strings(new["inputs"]) for t in c.STALE if t in norm(s)})
    if stale:
        raise SystemExit(f"a configuração nova ainda cita a cadeia antiga: {stale}")
    kept_inputs, bad = {}, []
    for name, value in new["inputs"].items():
        if name in swapped:
            continue
        for p in (value if isinstance(value, list) else [value]):
            digest = sha(p) if real(p).exists() else None
            if digest is None or lookup(c, recorded, p) != digest:
                bad.append(f"{name}: {p}")
            kept_inputs.setdefault(name, {})[p] = digest
    if bad:
        raise SystemExit(f"insumos mantidos diferentes do manifest da {c.OLD_BASE.name}: {bad}")
    c.RUN_BASE.mkdir(parents=True)
    (c.RUN_BASE / c.CORRECTIONS_NAME).write_text(kept_text, encoding="utf8", newline="")
    if sha(c.RUN_BASE / c.CORRECTIONS_NAME) != sha(out / c.CORRECTIONS_NAME):
        raise SystemExit("a cópia das correções na pasta da base difere da versionada")
    (c.RUN_BASE / "base.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    insumos = {k: {"depois": new["inputs"][k], "sha256": {new["inputs"][k]: sha(new["inputs"][k])}, "antes": rel(c, inputs[k]), "antes_sha256": sha(inputs[k])} for k in swapped}
    insumos |= {k: {"depois": new["inputs"][k], "sha256": v} for k, v in kept_inputs.items()}
    summary = {"tudo_ok": True, "origem": rel(c, old_path), "origem_sha256": sha(old_path), "configuracao": rel(c, c.RUN_BASE / "base.json"),
               "configuracao_sha256": sha(c.RUN_BASE / "base.json"), "trocados": swapped, "insumos": insumos,
               "correcoes_v17": {"modo": c.CORRECOES_V17, "origem": rel(c, original_path), "origem_sha256": sha(original_path), "linhas": original.height,
                                 "mantidas": inherited, "retiradas": removed.height, "retiradas_por_classe": dict(removed.group_by("classe").len().iter_rows()),
                                 "sha256": sha(out / c.CORRECTIONS_NAME), "retiradas_sha256": sha(out / REMOVED_CORRECTIONS)},
               "correcoes_novas": novas, "identidade": identity(c, *modules(*IDENTITY))}
    write_json(out / "configuracao.json", summary)
    print(json.dumps({"configuracao": summary["configuracao"], "trocados": swapped, "correcoes_retiradas": removed.height,
                      "correcoes_novas": novas["acrescentadas"] if novas else 0}, ensure_ascii=False))

