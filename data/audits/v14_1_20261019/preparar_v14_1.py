"""Painel contábil v14.1: configurações das rodadas a partir das da v14 (nada da v14 é editado).

Executar da raiz, um passo por vez:
    python data/audits/v14_1_20261019/preparar_v14_1.py anexos   # configurações das rodadas PIT e ICPC 09
    python data/audits/v14_1_20261019/preparar_v14_1.py piloto   # configurações do piloto (A0, A e B)

Origem: a auditoria independente da v14 (data/audits/auditoria_independente_v14_20261019/RELATORIO_AUDITORIA_V14.md, Sinqia) e a
decisão do pesquisador de 19/10/2026 de aplicar a regra uniforme. Muda só a chave deferred_knowledge.same_reference_documents = true
nas rodadas que já usam o conhecimento adiado (PIT e ICPC 09): um documento posterior da mesma referência, recebido depois do documento
fixado da observação, supre uma conta ausente de todos os documentos conhecidos no corte; o valor leva a data de recebimento desse
documento (result_available_from), e a base só o usa se ela for anterior à formação. O reapresentado não usa o conhecimento adiado e
é o da v14 (mesmo código nesse caminho e mesmos insumos). Saída em C:/motor_execucoes/v14_1_20261019. Recibo: anexos_v14_1.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V14 = ROOT / "data/audits/v14_20261019"
CONFIGS = OUT / "configs"
EXEC = Path("C:/motor_execucoes/v14_1_20261019")
PILOT_EXEC = Path("C:/motor_execucoes/v14_1_piloto")
KEY = {"same_reference_documents": True}
# Sinqia, the companies with an ITR of 31/12 as observation document (non-civil fiscal years and Q4 ITRs) and the pilot GATE of v14
PILOT_EXTRA = ["BR_CVM_022799", "BR_CVM_020516", "BR_CVM_009539", "BR_CVM_020036", "BR_CVM_022845", "BR_CVM_025496", "BR_CVM_025917",
               "BR_CVM_022136", "BR_CVM_012220", "BR_CVM_019836"]


def anexos():
    CONFIGS.mkdir(parents=True, exist_ok=True)
    changed = {}
    for run in ["pit", "icpc09"]:
        cfg = json.loads((V14 / f"configs/run_{run}_v14.json").read_text("utf8"))
        if not (cfg.get("deferred_knowledge") or {}).get("enabled"):
            raise SystemExit(f"run_{run}_v14 sem conhecimento adiado")
        cfg["deferred_knowledge"] = cfg["deferred_knowledge"] | KEY
        cfg["output"] = str(EXEC / run / "regeneracao")
        (CONFIGS / f"run_{run}_v14_1.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        changed[run] = cfg["deferred_knowledge"]
    restated = json.loads((V14 / "configs/run_restated_v14.json").read_text("utf8"))
    if restated.get("deferred_knowledge"):
        raise SystemExit("o reapresentado usa conhecimento adiado: não pode ser reaproveitado")
    reint = json.loads((V14 / "configs/reintegrar_pit_v14.json").read_text("utf8"))
    reint.update(source_partitions=str(EXEC / "pit/regeneracao/integration_partitions"), output=str(EXEC / "pit/reintegrado"))
    (CONFIGS / "reintegrar_pit_v14_1.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
    gaps = json.loads((V14 / "configs/lacunas_pit_v14.json").read_text("utf8"))
    gaps.update(partitions=str(EXEC / "pit/reintegrado/partitions"))
    (CONFIGS / "lacunas_pit_v14_1.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=2), encoding="utf8")
    final = json.loads((V14 / "configs/lacunas_pit_v14_final.json").read_text("utf8"))
    final.update(partitions=str(EXEC / "pit/reintegrado/partitions"), baseline=str(V14 / "pit/lacunas_final/celulas.parquet"))
    (CONFIGS / "lacunas_pit_v14_1_final.json").write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf8")
    receipt = {"deferred_knowledge": changed, "reapresentado": "v14 (data/audits/v14_20261019/restated), sem conhecimento adiado"}
    (OUT / "anexos_v14_1.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(receipt, ensure_ascii=False))


def piloto():
    """A0: código da v14 (git archive b79662a marketdata em C:/motor_execucoes/v14_1_codigo_base) com a configuração da v14; A: código
    novo com a configuração da v14 (deve ser idêntico a A0); B: configuração da v14.1."""
    gate = json.loads((V14 / "anexos_v14.json").read_text("utf8"))  # receipt only; the GATE list lives in the v14 pilot selection
    v14_pilot = pl.read_parquet(V14 / "piloto_empresas.parquet")
    sel = pl.read_parquet(json.loads((V14 / "configs/run_pit_v14.json").read_text("utf8"))["selection"])
    pilot = sorted(set(v14_pilot["company_id"]) | set(PILOT_EXTRA))
    selection = sel.filter(pl.col("company_id").is_in(pilot)).sort("company_id")
    if selection.height != len(pilot):
        raise SystemExit(f"companhia do piloto fora da seleção: {sorted(set(pilot) - set(selection['company_id']))}")
    PILOT_EXEC.mkdir(parents=True, exist_ok=True)
    path = OUT / "piloto_empresas.parquet"
    selection.write_parquet(path)
    old = json.loads((V14 / "configs/run_pit_v14.json").read_text("utf8"))
    new = json.loads((CONFIGS / "run_pit_v14_1.json").read_text("utf8"))
    for label, cfg in (("A0", old), ("A", old), ("B", new)):
        out = dict(cfg, selection=str(path), output=str(PILOT_EXEC / f"pit_{label}" / "regeneracao"))
        (CONFIGS / f"run_pit_piloto_{label}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"piloto": pilot, "companhias": len(pilot), "anexos_v14": bool(gate)}, ensure_ascii=False))


if __name__ == "__main__":
    {"anexos": anexos, "piloto": piloto}[sys.argv[1]]()
