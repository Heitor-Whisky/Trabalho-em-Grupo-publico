"""Travas de regressão da v11: com o código da v11 e sem as chaves novas, as configurações antigas reproduzem as saídas oficiais.

Executar da raiz, fora de rodadas pesadas:
    $env:MKL_THREADING_LAYER = "sequential"; python data/audits/revisao_v11_20261004/travas/rodar_travas.py
1. Formações v5, v6, v7, v8 e v9 (com e sem correções) -> todas as tabelas Parquet da saída oficial idênticas.
2. prepare-estimation v4, v5, v6, v7, v8 e v9 -> todas as tabelas Parquet da exportação oficial idênticas.
Reaproveita relocate e same_formation_table da trava v9 (data/audits/didatico_v9_20261003/travas/rodar_travas.py). Confere
também que nenhuma configuração antiga usa as chaves da v11. As saídas temporárias ficam em saida_* (apagáveis; são
removidas ao fim, ficam só resultado.json e os manifestos copiados em manifestos/).
"""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import polars as pl

from marketdata.services import estimation_preparation, formation_panel

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("trava_v9", ROOT / "data/audits/didatico_v9_20261003/travas/rodar_travas.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
FORMATIONS = [(f"v{k}", ROOT / f"data/audits/formacao_v{k}_20261002", "formacao.json", "resultado") for k in (5, 6, 7, 8)] + [
    ("v9", ROOT / "data/audits/formacao_v9_20261003", "formacao.json", "resultado"),
    ("v9_sem_correcoes", ROOT / "data/audits/formacao_v9_20261003", "formacao_sem_correcoes.json", "resultado_sem_correcoes")]
BASES = T.BASES + [("v9", "examples/prepare_didactic_panel_v9.json", "data/exports/mestrado_didatico_v9_20261003")]
V11_KEYS = ["feature_knowledge", "comparability_alerts", "value_corrections", "minimum_observation_scenarios", "statement_fallback",
            "company_flags", "scenario_flags", "statement_reuse_scenario", "fallback_panel"]


def no_v11_keys(cfg):
    used = [k for k in V11_KEYS if k in cfg or k in cfg.get("inputs", {})]
    w = cfg.get("winsorization") or {}
    used += [k for k in ["admissible_only", "na_inadmissible"] if w.get(k)]
    if used:
        raise ValueError("Configuração antiga com chave da v11: " + ", ".join(used))
    return cfg


def main():
    keep = "--manter-saidas" in sys.argv
    result = {}
    for label, folder, name, official in FORMATIONS:
        cfg = no_v11_keys(T.relocate(json.loads((folder / name).read_text("utf8")), folder))
        if label != "v9" and label != "v9_sem_correcoes":
            T.without_new_keys(cfg)
        f = cfg | {"output": f"saida_formacao_{label}"}
        (O / f"formacao_{label}.json").write_text(json.dumps(f, ensure_ascii=False, indent=2), encoding="utf8")
        formation_panel.execute(O / f"formacao_{label}.json")
        result[f"formacao_{label}"] = {p.stem: T.same_formation_table(p, O / f"saida_formacao_{label}" / p.name, folder)
                                       for p in sorted((folder / official).glob("*.parquet"))}
        print(label, result[f"formacao_{label}"], flush=True)
    for label, config, export in BASES:
        c = no_v11_keys(T.relocate(json.loads((ROOT / config).read_text("utf8")), ROOT / "examples"))
        if label != "v9":
            T.without_new_keys(c)
        c = c | {"output": f"saida_{label}"}
        (O / f"config_{label}.json").write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf8")
        estimation_preparation.execute(O / f"config_{label}.json")
        result[label] = {p.stem: pl.read_parquet(p).equals(pl.read_parquet(O / f"saida_{label}" / p.name))
                         for p in sorted((ROOT / export).glob("*.parquet"))}
        print(label, result[label], flush=True)
    result["todas_identicas"] = all(all(v.values()) for v in result.values() if isinstance(v, dict))
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    for out in sorted(O.glob("saida_*")):
        target = O / "manifestos" / out.name
        target.mkdir(parents=True, exist_ok=True)
        for m in ["manifest.json", "summary.json"]:
            if (out / m).exists():
                shutil.copy2(out / m, target / m)
        if not keep:
            shutil.rmtree(out)
    print(json.dumps({"todas_identicas": result["todas_identicas"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
