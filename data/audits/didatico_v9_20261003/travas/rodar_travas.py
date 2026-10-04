"""Travas de regressão da v9: com o código dos pontos 1 a 7, as configurações antigas reproduzem as saídas oficiais.

Executar da raiz, fora das rodadas pesadas (é pesado: refaz quatro formações e cinco preparações):
    $env:MKL_THREADING_LAYER = "sequential"; python data/audits/didatico_v9_20261003/travas/rodar_travas.py
1. Formações v5, v6, v7 e v8 -> todas as tabelas Parquet da saída oficial idênticas (painel, retornos,
   calendário e, quando existe, candidatos_liquidez).
2. prepare-estimation v4, v5, v6, v7 e v8 -> todas as tabelas Parquet da exportação oficial idênticas.
Nenhuma dessas configurações usa as chaves novas (return_corrections, winsorization.population,
maturity_basis, return_timing_columns, window_alerts, revenue_growth_period, company_coverage,
company_periods, recovered_company); a trava confere também isso.
Resultado em resultado.json; as saídas temporárias ficam em saida_* (apagáveis). Com --so-comparar, reaproveita as
saídas saida_* já geradas e refaz só a comparação.
A formação grava em entry_snapshot/exit_snapshot das barras da série suplementar o caminho do arquivo como está na
configuração; aqui as configurações são relocadas para caminhos absolutos, então essas duas colunas só são aceitas
quando os dois caminhos apontam para o mesmo arquivo (e o sha256 gravado é o mesmo).
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.services import estimation_preparation, formation_panel

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FORMATIONS = ["v5", "v6", "v7", "v8"]
BASES = [("v4", "examples/prepare_didactic_panel_v4_on_v10d.json", "data/exports/mestrado_didatico_v4_sobre_v10d_20261002"),
         ("v5", "examples/prepare_didactic_panel_v5_common_dates.json", "data/exports/mestrado_didatico_v5_datas_comuns_20261002"),
         ("v6", "examples/prepare_didactic_panel_v6_share_class.json", "data/exports/mestrado_didatico_v6_classe_on_20261002"),
         ("v7", "examples/prepare_didactic_panel_v7.json", "data/exports/mestrado_didatico_v7_20261002"),
         ("v8", "examples/prepare_didactic_panel_v8.json", "data/exports/mestrado_didatico_v8_20261002")]
NEW_KEYS = ["maturity_basis", "return_timing_columns", "window_alerts", "revenue_growth_period", "company_coverage", "company_periods", "recovered_company"]
NEW_INPUTS = ["return_corrections", "window_alerts", "documents"]


def relocate(cfg, base):
    """Rewrite input paths (relative to ``base``) so the copy can live in this folder."""
    rel = lambda p: str((base / p).resolve())
    return {**cfg, "inputs": {k: rel(v) for k, v in cfg["inputs"].items()}}


def without_new_keys(cfg):
    used = [k for k in NEW_KEYS if k in cfg] + [k for k in NEW_INPUTS if k in cfg["inputs"]]
    used += ["winsorization.population"] if (cfg.get("winsorization") or {}).get("population") else []
    if used:
        raise ValueError("Configuração antiga com chave nova: " + ", ".join(used))
    return cfg


def same_formation_table(official, rerun, folder):
    """Equal tables; the snapshot path columns may differ only by the relocation (same file, same sha256)."""
    a, b = pl.read_parquet(official), pl.read_parquet(rerun)
    if a.equals(b):
        return True
    snap = [c for c in a.columns if c.endswith("_snapshot")]
    if a.columns != b.columns or not a.drop(snap).equals(b.drop(snap)):
        return False
    for c in snap:
        pairs = a.select(pl.col(c).alias("x")).with_columns(b[c].alias("y")).filter(pl.col("x").ne_missing(pl.col("y"))).unique()
        for x, y in pairs.iter_rows():
            if x is None or y is None or (folder / x).resolve() != Path(y).resolve():
                return False
    return "identica_exceto_caminho_relocado"


def main():
    only_compare = "--so-comparar" in sys.argv
    result = {}
    for label in FORMATIONS:
        folder = ROOT / f"data/audits/formacao_{label}_20261002"
        f = without_new_keys(relocate(json.loads((folder / "formacao.json").read_text("utf8")), folder)) | {"output": f"saida_formacao_{label}"}
        if not only_compare:
            (O / f"formacao_{label}.json").write_text(json.dumps(f, ensure_ascii=False, indent=2), encoding="utf8")
            formation_panel.execute(O / f"formacao_{label}.json")
        result[f"formacao_{label}"] = {p.stem: same_formation_table(p, O / f"saida_formacao_{label}" / p.name, folder)
                                       for p in sorted((folder / "resultado").glob("*.parquet"))}
        print(label, result[f"formacao_{label}"], flush=True)
    for label, config, export in BASES:
        c = without_new_keys(relocate(json.loads((ROOT / config).read_text("utf8")), ROOT / "examples")) | {"output": f"saida_{label}"}
        if not only_compare:
            (O / f"config_{label}.json").write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf8")
            estimation_preparation.execute(O / f"config_{label}.json")
        result[label] = {p.stem: pl.read_parquet(p).equals(pl.read_parquet(O / f"saida_{label}" / p.name))
                         for p in sorted((ROOT / export).glob("*.parquet"))}
        print(label, result[label], flush=True)
    result["todas_identicas"] = all(all(v.values()) for v in result.values() if isinstance(v, dict))
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"todas_identicas": result["todas_identicas"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
