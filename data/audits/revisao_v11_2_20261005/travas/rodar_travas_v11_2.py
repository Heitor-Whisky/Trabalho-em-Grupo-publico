"""Travas de regressão da v11.2: com o código da v11.2 e sem as chaves novas, as configurações antigas reproduzem as saídas oficiais.

Executar da raiz, fora de rodadas pesadas:
    $env:MKL_THREADING_LAYER = "sequential"; python data/audits/revisao_v11_2_20261005/travas/rodar_travas_v11_2.py
1. Formações v5 a v9 (v9 com e sem correções), v11-a, v11 e v11.1 (com e sem correções) -> todas as tabelas Parquet da saída oficial idênticas.
2. prepare-estimation v4 a v9, marco v11-a, v11 e v11.1 -> todas as tabelas Parquet da exportação oficial idênticas.
Reaproveita a trava da v11.1 (data/audits/revisao_v11_1_20261004/travas/rodar_travas.py) e confere que nenhuma configuração anterior à
v11.2 usa as chaves novas (gretl_restrictions_note, minimum_observation_scenarios.gretl_common, coluna successor_listed_before do CSV de
sucessões) nem, as anteriores à v11.1, as da v11.1. As saídas temporárias ficam em saida_* e são removidas ao fim; ficam resultado.json e
os manifestos copiados em manifestos/.
"""
import csv
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import polars as pl

from marketdata.services import estimation_preparation, formation_panel

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("trava_v11_1", ROOT / "data/audits/revisao_v11_1_20261004/travas/rodar_travas.py")
V111 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V111)
V11, T = V111.V11, V111.T
F111 = ROOT / "data/audits/formacao_v11_1_20261004"
FORMATIONS = V111.FORMATIONS + [("v11_1", F111, "formacao_v11_1.json", "resultado"), ("v11_1_sem_correcoes", F111, "formacao_v11_1_sem_correcoes.json", "resultado_sem_correcoes")]
BASES = V111.BASES + [("v11_1", "examples/prepare_didactic_panel_v11_1.json", "data/exports/mestrado_didatico_v11_1_20261004")]


def no_v11_2_keys(cfg):
    used = [k for k in ("gretl_restrictions_note",) if k in cfg]
    used += ["minimum_observation_scenarios.gretl_common"] if (cfg.get("minimum_observation_scenarios") or {}).get("gretl_common") else []
    path = (cfg.get("inputs") or {}).get("liquidity_successions")
    if path and Path(path).exists():
        header = next(csv.reader(Path(path).read_text("utf8").splitlines()))
        used += ["successions.successor_listed_before"] if "successor_listed_before" in header else []
    if used:
        raise ValueError("Configuração antiga com chave da v11.2: " + ", ".join(used))
    return cfg


def old_keys(label, cfg):
    cfg = no_v11_2_keys(cfg)
    return cfg if label.startswith("v11_1") else V111.no_v11_1_keys(cfg)


def main():
    keep = "--manter-saidas" in sys.argv
    result = {}
    for label, folder, name, official in FORMATIONS:
        cfg = old_keys(label, T.relocate(json.loads((folder / name).read_text("utf8")), folder))
        if not label.startswith(("v9", "v11")):
            T.without_new_keys(cfg)
        if not label.startswith("v11"):
            V11.no_v11_keys(cfg)
        f = cfg | {"output": f"saida_formacao_{label}"}
        (O / f"formacao_{label}.json").write_text(json.dumps(f, ensure_ascii=False, indent=2), encoding="utf8")
        formation_panel.execute(O / f"formacao_{label}.json")
        result[f"formacao_{label}"] = {p.stem: T.same_formation_table(p, O / f"saida_formacao_{label}" / p.name, folder)
                                       for p in sorted((folder / official).glob("*.parquet"))}
        print(label, result[f"formacao_{label}"], flush=True)
        if not keep:
            shutil.rmtree(O / f"saida_formacao_{label}")
    for label, config, export in BASES:
        base = (ROOT / config).parent
        c = old_keys(label, T.relocate(json.loads((ROOT / config).read_text("utf8")), base))
        if not label.startswith(("v9", "v11")):
            T.without_new_keys(c)
        if not label.startswith("v11"):
            V11.no_v11_keys(c)
        c = c | {"output": f"saida_{label}"}
        (O / f"config_{label}.json").write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf8")
        estimation_preparation.execute(O / f"config_{label}.json")
        result[label] = {p.stem: pl.read_parquet(p).equals(pl.read_parquet(O / f"saida_{label}" / p.name))
                         for p in sorted((ROOT / export).glob("*.parquet"))}
        print(label, result[label], flush=True)
    result["todas_identicas"] = all(all(x is True or x == "identica_exceto_caminho_relocado" for x in v.values())
                                    for v in result.values() if isinstance(v, dict))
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
