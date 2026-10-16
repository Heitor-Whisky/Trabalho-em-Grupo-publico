"""Travas de regressão da v11.1: com o código da v11.1 e sem as chaves novas, as configurações antigas reproduzem as saídas oficiais.

Executar da raiz, fora de rodadas pesadas:
    $env:MKL_THREADING_LAYER = "sequential"; python data/audits/revisao_v11_1_20261004/travas/rodar_travas.py
1. Formações v5 a v9 (v9 com e sem correções), v11-a e v11 (com e sem correções) -> todas as tabelas Parquet da saída oficial idênticas.
2. prepare-estimation v4 a v9, marco v11-a e v11 -> todas as tabelas Parquet da exportação oficial idênticas.
Reaproveita a trava da v11 (data/audits/revisao_v11_20261004/travas/rodar_travas.py: relocate, same_formation_table, BASES) e confere
que nenhuma configuração antiga usa as chaves da v11.1 (inputs.liquidity_successions, liquidity_volume_basis_label, inputs.row_flags,
gretl_export.inadmissible_originals_as_na, overlap_report). As saídas temporárias ficam em saida_* e são removidas ao fim; ficam
resultado.json e os manifestos copiados em manifestos/.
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
spec = importlib.util.spec_from_file_location("trava_v11", ROOT / "data/audits/revisao_v11_20261004/travas/rodar_travas.py")
V11 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V11)
T = V11.T
F11 = ROOT / "data/audits/formacao_v11_20261004"
FORMATIONS = V11.FORMATIONS + [("v11a", F11, "formacao_v11a.json", "resultado_v11a"), ("v11a_sem_correcoes", F11, "formacao_v11a_sem_correcoes.json", "resultado_v11a_sem_correcoes"),
                               ("v11", F11, "formacao_v11.json", "resultado"), ("v11_sem_correcoes", F11, "formacao_v11_sem_correcoes.json", "resultado_sem_correcoes")]
BASES = V11.BASES + [("v11a", "data/audits/didatico_v11_20261004/config_v11a.json", "data/audits/didatico_v11_20261004/marco_v11a"),
                     ("v11", "examples/prepare_didactic_panel_v11.json", "data/exports/mestrado_didatico_v11_20261004")]
V11_1_KEYS = ["liquidity_volume_basis_label", "overlap_report"]
V11_1_INPUTS = ["liquidity_successions", "row_flags"]


def no_v11_1_keys(cfg):
    used = [k for k in V11_1_KEYS if k in cfg] + [k for k in V11_1_INPUTS if k in cfg.get("inputs", {})]
    used += ["gretl_export.inadmissible_originals_as_na"] if (cfg.get("gretl_export") or {}).get("inadmissible_originals_as_na") else []
    if used:
        raise ValueError("Configuração antiga com chave da v11.1: " + ", ".join(used))
    return cfg


def main():
    keep = "--manter-saidas" in sys.argv
    result = {}
    for label, folder, name, official in FORMATIONS:
        cfg = no_v11_1_keys(T.relocate(json.loads((folder / name).read_text("utf8")), folder))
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
            shutil.rmtree(O / f"saida_formacao_{label}")  # one formation output at a time on disk
    for label, config, export in BASES:
        base = (ROOT / config).parent
        c = no_v11_1_keys(T.relocate(json.loads((ROOT / config).read_text("utf8")), base))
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
