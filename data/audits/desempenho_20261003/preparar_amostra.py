"""Amostra de desempenho (03/10/2026): o piloto de 16 companhias mais as mais pesadas, e as configurações por variante.

Executar da raiz: python data/audits/desempenho_20261003/preparar_amostra.py <variante> [...] [--integracao JSON] [--reintegracao JSON]
Cada variante (ex.: base, base_repeticao, novo1) recebe cópias das configurações das rodadas completas da v10f
(mesmos insumos congelados) com `selection` = amostra e saídas em <variante>/<rodada>/. Nada da v10f é alterado.
--integracao acrescenta chaves à seção `integration` da rodada (ex.: {"workers": 3, "memory_budget_gb": 10}) e
--reintegracao à configuração da reintegração (ex.: {"workers": 2, "memory_budget_gb": 10, "max_tasks_per_child": 1});
só mudam o paralelismo e a ordem de execução, nunca os insumos ou as regras.
--contrato-integracao e --contrato-reintegracao trocam os contratos de dependência (fase 2: as cópias com
lineage_mode "reference" em contratos/). --selecao troca a amostra por outra seleção (a validação completa usa as
277 companhias de data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet).
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd().resolve()
O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
from pastas import pasta, registrar
V10F = ROOT / "data/audits/v10f_20261002"
HEAVY = ["BR_CVM_014826", "BR_CVM_020788", "BR_CVM_015539", "BR_CVM_002437", "BR_CVM_004170"]
RUNS = {"pit": "run_pit_completo2.json", "restated": "run_restated_completo2.json", "icpc09": "run_icpc09_completo2.json"}


def sample():
    path = O / "amostra.parquet"
    if path.exists():
        return path
    pilot = pl.read_parquet(ROOT / "data/audits/v10d_20261001/piloto_empresas.parquet")["company_id"].to_list()
    full = pl.read_parquet(ROOT / "data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet")
    ids = sorted(set(pilot) | set(HEAVY))
    chosen = full.filter(pl.col("company_id").is_in(ids)).sort("company_id")
    assert chosen.height == len(ids), "companhia da amostra fora do universo de 277"
    chosen.write_parquet(path)
    return path


def configs(variant, integration=None, reintegration=None, integration_contract=None, reintegration_contract=None, selection=None):
    selection = Path(selection).resolve() if selection else sample()
    folder = pasta(variant)
    for run, name in RUNS.items():
        cfg = json.loads((V10F / name).read_text("utf8"))
        cfg["output"] = str(folder / run / "regeneracao")
        cfg["selection"] = str(selection)
        if integration and cfg["integration"].get("dependency_contract"):
            cfg["integration"].update(integration)
        if integration_contract and cfg["integration"].get("dependency_contract"):
            cfg["integration"]["dependency_contract"] = str(Path(integration_contract).resolve())
        out = O / "configs" / f"run_{run}_{variant}.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), "utf8")
        if run != "icpc09":
            (O / "configs" / f"reintegrar_{run}_{variant}.json").write_text(json.dumps({
                "source_partitions": str(folder / run / "regeneracao/integration_partitions"),
                "output": str(folder / run / "reintegrado"),
                "contract": str(Path(reintegration_contract).resolve() if reintegration_contract
                                else ROOT / "data/audits/v10d_20261001/dependency_contract_v10d.json"),
                "workers": 4, **(reintegration or {})}, ensure_ascii=False, indent=2), "utf8")
            (O / "configs" / f"lacunas_{run}_{variant}.json").write_text(json.dumps({
                "partitions": str(folder / run / "reintegrado/partitions"),
                "documents": str(V10F / "documents_v10f.parquet")}, ensure_ascii=False, indent=2), "utf8")
    print(variant, "ok")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("variantes", nargs="+")
    parser.add_argument("--integracao", type=json.loads)
    parser.add_argument("--reintegracao", type=json.loads)
    parser.add_argument("--contrato-integracao")
    parser.add_argument("--contrato-reintegracao")
    parser.add_argument("--selecao", help="seleção de companhias no lugar da amostra (ex.: as 277 da v10f)")
    parser.add_argument("--fora-do-onedrive", action="store_true", help="grava a variante em C:/motor_execucoes (registrada em locais.json)")
    args = parser.parse_args()
    for v in args.variantes:
        if args.fora_do_onedrive:
            registrar(v)
        configs(v, args.integracao, args.reintegracao, args.contrato_integracao, args.contrato_reintegracao, args.selecao)
