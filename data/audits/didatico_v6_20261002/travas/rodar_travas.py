"""Travas de regressão da v6: com o código novo, as configurações antigas reproduzem as saídas oficiais.

Executar da raiz: python data/audits/didatico_v6_20261002/travas/rodar_travas.py
1. Formação v5 (data/audits/formacao_v5_20261002/formacao.json) -> painel, retornos e calendário idênticos.
2. prepare-estimation v4 e v5 -> tabelas idênticas às exportações oficiais.
Resultado em resultado.json; as saídas temporárias ficam em saida_* (apagáveis).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services import estimation_preparation, formation_panel

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
TABLES = ["base_principal", "base_gretl", "dicionario", "limites_winsorizacao", "sensibilidade", "filtros_perdas", "observacoes_auditadas",
          "lacunas_amostra", "cobertura_variaveis", "descritivas", "correlacoes", "cobertura_horizontes", "composicao_setorial", "por_ano",
          "extremos_inspecao", "universo_amostra"]


def relocate(cfg, base):
    """Rewrite input paths (relative to ``base``) so the copy can live in this folder."""
    rel = lambda p: str((base / p).resolve())
    return {**cfg, "inputs": {k: rel(v) for k, v in cfg["inputs"].items()}}


def main():
    result = {}
    f = json.loads((ROOT / "data/audits/formacao_v5_20261002/formacao.json").read_text("utf8"))
    f = relocate(f, ROOT / "data/audits/formacao_v5_20261002") | {"output": "saida_formacao_v5"}
    (O / "formacao_v5.json").write_text(json.dumps(f, ensure_ascii=False, indent=2), encoding="utf8")
    formation_panel.execute(O / "formacao_v5.json")
    ref = ROOT / "data/audits/formacao_v5_20261002/resultado"
    result["formacao_v5"] = {n: pl.read_parquet(ref / f"{n}.parquet").equals(pl.read_parquet(O / "saida_formacao_v5" / f"{n}.parquet"))
                             for n in ["painel_formacao", "retornos_formacao", "calendario"]}
    for label, config, export in [("v4", "examples/prepare_didactic_panel_v4_on_v10d.json", "data/exports/mestrado_didatico_v4_sobre_v10d_20261002"),
                                  ("v5", "examples/prepare_didactic_panel_v5_common_dates.json", "data/exports/mestrado_didatico_v5_datas_comuns_20261002")]:
        c = relocate(json.loads((ROOT / config).read_text("utf8")), ROOT / "examples") | {"output": f"saida_{label}"}
        (O / f"config_{label}.json").write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf8")
        estimation_preparation.execute(O / f"config_{label}.json")
        result[label] = {n: pl.read_parquet(ROOT / export / f"{n}.parquet").equals(pl.read_parquet(O / f"saida_{label}" / f"{n}.parquet"))
                         for n in TABLES if (ROOT / export / f"{n}.parquet").exists()}
    result["todas_identicas"] = all(all(v.values()) for v in result.values() if isinstance(v, dict))
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
