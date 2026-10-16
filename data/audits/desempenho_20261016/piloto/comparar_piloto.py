"""Compara o piloto de desempenho (lancar_piloto.py) com a rodada oficial v11.2, companhia a companhia.

Executar da raiz: python data/audits/desempenho_20261016/piloto/comparar_piloto.py [pit restated]
Para cada rodada, compara cada partição da integração do piloto (C:/motor_execucoes/piloto_desempenho/<rodada>/regeneracao/
integration_partitions) com a da rodada oficial (data/audits/v11_2_20261005/<rodada>/regeneracao/integration_partitions), com igualdade
exata (polars.equals). Única folga: colunas que só a oficial tem e que nela são inteiramente nulas. Na rodada completa, o painel longo
une o esquema de todas as companhias, e as que não têm valor diferido herdam result_available_from e result_known_at_observation_cutoff
vazias; no piloto de 5 companhias nenhuma tem, e as colunas não aparecem (depende da seleção, não do código).
No PIT compara também com o piloto do código anterior (semente 0 da fase 4, C:/motor_execucoes/semente_0), arquivo a arquivo.
Registra o tempo e os picos de memória por companhia e etapa (regeneration_checkpoints.json). Grava comparacao_<rodada>.json nesta
pasta e termina com erro se alguma partição diferir.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes/piloto_desempenho")


def same(official, new):
    a, b = pl.read_parquet(official), pl.read_parquet(new)
    if a.equals(b):
        return "identica"
    extra = [c for c in a.columns if c not in b.columns and a[c].null_count() == a.height]
    if extra and a.drop(extra).equals(b):
        return "identica_salvo_colunas_nulas_da_rodada_completa"
    return "diferente"


def main():
    bad = []
    for run in sys.argv[1:] or ["pit", "restated"]:
        new = STAGING / run / "regeneracao"
        official = ROOT / f"data/audits/v11_2_20261005/{run}/regeneracao/integration_partitions"
        parts = sorted((new / "integration_partitions").glob("*.parquet"))
        result = {"particoes": {p.name: same(official / p.name, p) for p in parts}}
        result["identicas"] = bool(parts) and all(v != "diferente" for v in result["particoes"].values())
        previous = STAGING.parent / "semente_0" / run / "regeneracao"
        if previous.exists():
            files = sorted(q.relative_to(previous) for q in previous.rglob("*.parquet"))
            result["vs_piloto_codigo_anterior"] = {q.as_posix(): pl.read_parquet(previous / q).equals(pl.read_parquet(new / q)) for q in files}
            result["identicas"] &= all(result["vs_piloto_codigo_anterior"].values())
        result["etapas"] = {}
        for checkpoint in sorted(new.glob("*/regeneration_checkpoints.json")):
            state = json.loads(checkpoint.read_text())
            result["etapas"][checkpoint.parent.name] = {c: {k: r.get(k) for k in ("seconds", "task_peak_gb", "process_peak_gb", "rows")} for c, r in state.items()}
        (HERE / f"comparacao_{run}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
        print(run, {"particoes": len(parts), "identicas": result["identicas"], "vs_oficial": result["particoes"],
                    "arquivos_vs_piloto_anterior": len(result.get("vs_piloto_codigo_anterior", {}))})
        for stage, rows in result["etapas"].items():
            print(" ", stage, rows)
        if not result["identicas"]:
            bad.append(run)
    if bad:
        raise SystemExit("piloto diferente da v11.2: " + ", ".join(bad))


if __name__ == "__main__":
    main()
