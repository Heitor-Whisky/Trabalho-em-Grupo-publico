"""Passo 12: a configuração da base viva sobre o painel da rodada4, copiada da que fez a viva_20261125_capunica (data/live/bases/viva_20261125_capunica/base_rodada.json).

Executar da raiz, depois de camadas.py: python data/audits/rodada4_20261205/configurar_base.py
Trocam só os insumos que decorrem do painel:
- panel, returns, fallback_panel: os da formação B nova (C:/motor_execucoes/vivo_rodada4_base/formacao/B/resultado, aprovada por comparar_formacao.py);
- lineage, scope_equivalence, row_flags: as camadas de C:/motor_execucoes/vivo_rodada4_base/camadas (aprovadas por camadas.py; a marca capitalizacao_viva_corrigida segue a
  regra b, como na capunica_base);
- documents e scale_panel: os de data/live/rodada4;
- value_corrections: a decisão de 01/12/2026 (CORRECOES_V17 = "so_sobre_valor_corrigido") continua: a correção da v17 vale só sobre o valor que ela corrigiu. Parte do CSV
  que a capunica_base leu e retira a correção cuja célula do painel mudou na rodada4 (painel/celulas_painel.csv, comum.retire_corrections); cada retirada tem de ter classe
  aceita (o esperado é nenhuma: as 5 exceções não têm correção da v17). O CSV filtrado vai para a pasta da base e, versionado, para base_viva/base/;
- output.
Todo outro insumo (universo, cadastro, mercado, capitalização, cenários) fica, com o sha256 que o manifest da viva_20261125_capunica registrou. A configuração de origem tem de
ter o sha256 que a trava da capunica registrou para base.json, e cada insumo trocado tem de partir do arquivo que a capunica_base leu. A pasta nova não pode existir.
O staging da capunica foi apagado em 05/12/2026: os insumos que base_rodada.json cita nele são lidos de quem os substitui (comum.capunica_source): a formação B, da refeita
pelo passo 7a; a camada de marcas, da cópia em viva_20261125_capunica/marcas.csv. O sha256 lido tem de ser o que o manifest da viva_20261125_capunica registrou para o caminho
citado, como antes.
Depois: python -m marketdata prepare-estimation C:/motor_execucoes/vivo_rodada4_base/base/base.json
Saída: base_viva/base/configuracao.json.
"""
import json
from pathlib import Path

import polars as pl

from base_comum import B_O, CAP_TRAVA, DOCUMENTS, PANEL, PANEL_CELLS, approved_layers, guard_published
from comum import (ACCEPTED, CORRECOES_V17, CORRECTIONS_NAME, FORMATION, FORMATION_FILES, LAYERS, OLD_BASE, REMOVED_CORRECTIONS, RUN_BASE, STALE_STAGING, assert_writable,
                   capunica_source, norm, plain, read_json, require_snapshot, retire_corrections, sha, strings, write_json)

LAYER_FILES = {"lineage": "metadados.parquet", "scope_equivalence": "equivalencia_escopo_b3.csv", "row_flags": "marcas.csv"}
RELEASE_FILES = {"documents": DOCUMENTS, "scale_panel": PANEL}
STALE = (STALE_STAGING, "base_viva_rodada3_20261201", "data/live/rodada3/", "viva_20261125_capunica/marcas.csv")


def main():
    guard_published()
    approved_layers()
    require_snapshot()
    assert_writable(RUN_BASE, B_O / "base")
    if RUN_BASE.exists():
        raise SystemExit(f"{RUN_BASE} já existe")
    old_path = OLD_BASE / "base_rodada.json"
    if sha(old_path) != read_json(CAP_TRAVA)["sha256"]["base.json"]:
        raise SystemExit("base_rodada.json da viva_20261125_capunica difere do base.json que a trava da capunica aprovou")
    cfg = json.loads(old_path.read_text("utf8"))
    recorded = {norm(k): v for k, v in read_json(OLD_BASE / "manifest.json")["inputs"].items()}
    inputs, new = cfg["inputs"], json.loads(json.dumps(cfg))
    replace = {**{k: FORMATION / "B/resultado" / f for k, f in FORMATION_FILES.items()}, **{k: LAYERS / f for k, f in LAYER_FILES.items()}, **RELEASE_FILES}
    sources = {k: capunica_source(inputs[k]) for k in [*replace, "value_corrections"] if inputs.get(k)}
    wrong = [f"{k}: {inputs.get(k)} (lido de {sources.get(k)})" for k in [*replace, "value_corrections"]
             if k not in sources or not sources[k].exists() or recorded.get(norm(inputs[k])) != sha(sources[k])]
    if wrong:
        raise SystemExit(f"insumos da configuração da capunica fora do que ela leu: {wrong}")
    for k, p in replace.items():
        new["inputs"][k] = plain(p)
    out = B_O / "base"
    out.mkdir(parents=True, exist_ok=True)
    for name in ("configuracao.json", CORRECTIONS_NAME, REMOVED_CORRECTIONS):
        (out / name).unlink(missing_ok=True)
    if CORRECOES_V17 != "so_sobre_valor_corrigido":
        raise SystemExit(f"CORRECOES_V17 = {CORRECOES_V17!r}: esta cadeia só implementa a decisão de 01/12/2026")
    original_path = sources["value_corrections"]
    original = pl.read_csv(original_path, infer_schema_length=0)
    kept, removed = retire_corrections(original, pl.read_csv(PANEL_CELLS, infer_schema_length=0))
    bad_removed = removed.filter(~pl.col("classe").is_in(list(ACCEPTED)))
    if bad_removed.height:
        raise SystemExit(f"correção da v17 retirada por célula do painel sem causa aceita: {bad_removed.head(10).rows()}")
    kept_text = kept.write_csv()
    (out / CORRECTIONS_NAME).write_text(kept_text, encoding="utf8", newline="")
    removed.write_csv(out / REMOVED_CORRECTIONS)
    new["inputs"]["value_corrections"] = str(RUN_BASE / CORRECTIONS_NAME)
    new["output"] = str(RUN_BASE / "resultado")
    swapped = sorted([*replace, "value_corrections"])
    changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
    changed_inputs = sorted(k for k in set(inputs) | set(new["inputs"]) if inputs.get(k) != new["inputs"].get(k))
    if changed != ["inputs", "output"] or changed_inputs != swapped:
        raise SystemExit(f"a configuração mudou além dos insumos do painel novo e da saída: {changed} {changed_inputs}")
    stale = sorted({s for s in strings(new) for t in STALE if t in norm(s)})
    if stale:
        raise SystemExit(f"a configuração nova ainda cita a cadeia antiga: {stale}")
    kept_inputs, bad = {}, []
    for name, value in new["inputs"].items():
        if name in swapped:
            continue
        for p in (value if isinstance(value, list) else [value]):
            digest = sha(p) if Path(p).exists() else None
            if digest is None or recorded.get(norm(p)) != digest:
                bad.append(f"{name}: {p}")
            kept_inputs.setdefault(name, {})[p] = digest
    if bad:
        raise SystemExit(f"insumos mantidos diferentes do manifest da viva_20261125_capunica: {bad}")
    RUN_BASE.mkdir(parents=True)
    (RUN_BASE / CORRECTIONS_NAME).write_text(kept_text, encoding="utf8", newline="")
    if sha(RUN_BASE / CORRECTIONS_NAME) != sha(out / CORRECTIONS_NAME):
        raise SystemExit("a cópia das correções na pasta da base difere da versionada")
    (RUN_BASE / "base.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    insumos = {k: {"depois": new["inputs"][k], "sha256": {new["inputs"][k]: sha(new["inputs"][k])}, "antes": inputs[k],
                   "antes_lido_de": str(sources[k]).replace("\\", "/"), "antes_sha256": sha(sources[k])} for k in swapped}
    insumos |= {k: {"depois": new["inputs"][k], "sha256": v} for k, v in kept_inputs.items()}
    summary = {"origem": str(old_path).replace("\\", "/"), "origem_sha256": sha(old_path), "configuracao": str(RUN_BASE / "base.json").replace("\\", "/"),
               "configuracao_sha256": sha(RUN_BASE / "base.json"), "trocados": swapped, "insumos": insumos,
               "correcoes_v17": {"modo": CORRECOES_V17, "origem": str(original_path), "origem_sha256": sha(original_path), "linhas": original.height,
                                 "mantidas": kept.height, "retiradas": removed.height, "sha256": sha(out / CORRECTIONS_NAME),
                                 "retiradas_sha256": sha(out / REMOVED_CORRECTIONS)}}
    write_json(out / "configuracao.json", summary)
    print(json.dumps({"configuracao": summary["configuracao"], "trocados": swapped, "correcoes_retiradas": removed.height}, ensure_ascii=False))


if __name__ == "__main__":
    main()
