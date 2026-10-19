"""Painel contábil v14: configurações das rodadas a partir das da v13 (nada da v13 é editado).

Executar da raiz, um passo por vez:
    python data/audits/v14_20261019/preparar_v14.py anexos   # política B v14, configurações das etapas e das rodadas
    python data/audits/v14_20261019/preparar_v14.py piloto   # configurações do piloto (A0, A e B) nas companhias afetadas

Origem: a avaliação dos gaps da v13 (data/audits/avaliacao_gaps_v13_20261019/RELATORIO_GAPS_V13.md) e as decisões do pesquisador de
19/10/2026. Insumos da v13 sem mudança: contas candidatas, documentos, metadados v5, regras de controle v5, controles v9, seleção,
política de escopo. Muda:
- política de comparabilidade B v14 (policy_B_v14.json) = B v13 + restricted_context_action = ignore_when_operands_valid (correção
  necessária): uma linha restrita do mesmo período deixa de bloquear a rota quando os operandos selecionados são válidos e do mesmo
  documento ou de um posterior (CELGPAR 2024, CEB 2020); marca restricted_context_superseded;
- etapa básica (basic_config_v14.json) + prior_year_balance_after_scope_transition = individual_hypothesis (escolha do pesquisador): o
  saldo individual do ano anterior entra no ativo médio quando o consolidado daquele período não existe ou veio como zero (comparativo
  do primeiro demonstrativo consolidado), com a marca prior_year_balance_individual_scope;
- saída em C:/motor_execucoes/v14_20261019.
Recibo: anexos_v14.json.
"""
import importlib.util
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V13 = ROOT / "data/audits/v13_20261018"
V12 = ROOT / "data/audits/v12_20261016"
_spec = importlib.util.spec_from_file_location("preparar_v12", V12 / "preparar_v12.py")
P12 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P12)
P = P12.P
CONFIGS = OUT / "configs"
EXEC = Path("C:/motor_execucoes/v14_20261019")
PILOT_EXEC = Path("C:/motor_execucoes/v14_piloto")
POLICY_V14 = OUT / "policy_B_v14.json"
POLICY_KEYS = {"restricted_context_action": "ignore_when_operands_valid",
               "restricted_context_authorization": "Revisão dos gaps de 19/10/2026: uma linha restrita (inválida ou nula) do mesmo período não bloqueia a continuidade quando os operandos selecionados são válidos e do mesmo documento ou de um posterior; a célula leva a marca restricted_context_superseded."}
BASIC_KEYS = {"prior_year_balance_after_scope_transition": "individual_hypothesis"}
log = P.log
# companies of the pilot: the restricted context (CELGPAR, CEB), the scope transitions found in the evaluation (zero or absent consolidated
# prior-year assets with an individual balance), and the GATE of the earlier pilots
PILOT_EXTRA = ["BR_CVM_021393", "BR_CVM_014451", "BR_CVM_000701", "BR_CVM_002577", "BR_CVM_014443", "BR_CVM_003174", "BR_CVM_004693",
               "BR_CVM_011592", "BR_CVM_016705", "BR_CVM_018368", "BR_CVM_020044", "BR_CVM_020184", "BR_CVM_020540", "BR_CVM_021334",
               "BR_CVM_022284", "BR_CVM_027707"]


def anexos():
    flat, rewrite = P12._helpers()
    run_pit = json.loads((V13 / "configs/run_pit_v13.json").read_text(encoding="utf8"))
    policy = json.loads((V13 / "policy_B_v13.json").read_text(encoding="utf8"))
    policy_v14 = policy | POLICY_KEYS | {"version": policy["version"] + "+v14-20261019"}
    POLICY_V14.write_text(json.dumps(policy_v14, ensure_ascii=False, indent=2), encoding="utf8")
    from marketdata.analytics.comparability_policy import ComparabilityPolicy
    ComparabilityPolicy(policy_v14)
    stage_configs = {}
    for name in ["basic_config_v13.json", "legacy_config_v13.json", "current_config_v13.json", "individual_config_icpc09_v13.json"]:
        path = V13 / name
        cfg = json.loads(path.read_text(encoding="utf8"))
        new = cfg | (BASIC_KEYS if name.startswith("basic") else {})
        target = OUT / name.replace("_v13.json", "_v14.json")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        stage_configs[str(path)] = str(target)
    replacements = stage_configs | {str(V13 / "policy_B_v13.json"): str(POLICY_V14)}
    CONFIGS.mkdir(exist_ok=True)
    for run in ["pit", "restated", "icpc09"]:
        base = json.loads((V13 / f"configs/run_{run}_v13.json").read_text(encoding="utf8"))
        cfg = rewrite(base, replacements) | {"output": str(EXEC / run / "regeneracao")}
        changed = {k for k, v in flat(cfg).items() if flat(base).get(k) != v}
        allowed = {"output", "comparability_policy"} | {k for k in changed if k.startswith("stages[") and k.endswith(".config")}
        if not changed <= allowed or "comparability_policy" not in changed:
            raise ValueError(f"run_{run}_v14: chaves inesperadas {changed - allowed}")
        (CONFIGS / f"run_{run}_v14.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        if run != "icpc09":
            reint = json.loads((V13 / f"configs/reintegrar_{run}_v13.json").read_text(encoding="utf8"))
            reint.update(source_partitions=str(EXEC / run / "regeneracao/integration_partitions"), output=str(EXEC / run / "reintegrado"))
            (CONFIGS / f"reintegrar_{run}_v14.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
            gaps = json.loads((V13 / f"configs/lacunas_{run}_v13.json").read_text(encoding="utf8"))
            gaps.update(partitions=str(EXEC / run / "reintegrado/partitions"))
            (CONFIGS / f"lacunas_{run}_v14.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2), encoding="utf8")
    final = json.loads((V13 / "configs/lacunas_pit_v13_final.json").read_text(encoding="utf8"))
    final.update(partitions=str(EXEC / "pit/reintegrado/partitions"), baseline=str(V13 / "pit/lacunas_final/celulas.parquet"))
    (CONFIGS / "lacunas_pit_v14_final.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf8")
    receipt = {"politica": POLICY_KEYS, "etapa_basica": BASIC_KEYS, "configuracoes": {Path(k).name: Path(v).name for k, v in replacements.items()},
               "insumos": {str(POLICY_V14.relative_to(ROOT)): P.compute_file_sha256(POLICY_V14)}}
    (OUT / "anexos_v14.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")
    log(json.dumps(receipt, ensure_ascii=False))


def piloto():
    """A0: código de antes (git archive 5aef424 marketdata, o código da v13, em C:/motor_execucoes/v14_codigo_base) e insumos da v13; A: código novo com os
    insumos da v13 (deve ser idêntico a A0); B: insumos e chaves da v14."""
    pilot = sorted(set(P.GATE) | set(PILOT_EXTRA))
    sel = pl.read_parquet(json.loads((V13 / "configs/run_pit_v13.json").read_text("utf8"))["selection"])
    selection = sel.filter(pl.col("company_id").is_in(pilot)).sort("company_id")
    if selection.height != len(pilot):
        raise ValueError(f"companhia do piloto fora da seleção: {sorted(set(pilot) - set(selection['company_id']))}")
    PILOT_EXEC.mkdir(parents=True, exist_ok=True)
    path = OUT / "piloto_empresas.parquet"
    selection.write_parquet(path)
    for run in ["pit", "restated"]:
        old = json.loads((V13 / f"configs/run_{run}_v13.json").read_text(encoding="utf8"))
        new = json.loads((CONFIGS / f"run_{run}_v14.json").read_text(encoding="utf8"))
        for label, cfg in (("A0", old), ("A", old), ("B", new)):
            out = dict(cfg, selection=str(path), output=str(PILOT_EXEC / f"{run}_{label}" / "regeneracao"))
            (CONFIGS / f"run_{run}_piloto_{label}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    log(json.dumps({"piloto": pilot, "companhias": len(pilot)}, ensure_ascii=False))


if __name__ == "__main__":
    {"anexos": anexos, "piloto": piloto}[sys.argv[1]]()
