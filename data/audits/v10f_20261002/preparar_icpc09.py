"""v10f: configuração da etapa individual (ICPC 09) apontando para os insumos com o ITR 2026.

Executar da raiz, depois de preparar_2026.py: python data/audits/v10f_20261002/preparar_icpc09.py
preparar_2026.py trocou contas e documentos na rodada ICPC 09, mas a configuração da etapa (v10c)
ainda lia os controles e documentos da v10b; aqui ela é reescrita com os mesmos anexos da v10f.
Saídas: individual_config_icpc09_v10f.json e run_icpc09_completo.json (reescrito).
"""
import json
from pathlib import Path

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V10B, V10C = ROOT / "data/audits/v10b_20260930", ROOT / "data/audits/v10c_20261001"


def main():
    replacements = {str(V10B / "account_controls_reviewed_v3.parquet"): str(OUT / "account_controls_reviewed_v4.parquet"),
                    str(V10B / "documents_v10b.parquet"): str(OUT / "documents_v10f.parquet")}
    cfg = json.loads((V10C / "individual_config_icpc09.json").read_text(encoding="utf8"))
    found = {k for k in replacements if k in json.dumps(cfg, ensure_ascii=False).replace("\\\\", "\\")}
    if found != set(replacements):
        raise ValueError("Caminhos esperados ausentes: " + str(set(replacements) - found))
    cfg = {k: replacements.get(v, v) if isinstance(v, str) else v for k, v in cfg.items()}
    target = OUT / "individual_config_icpc09_v10f.json"
    target.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    run = json.loads((OUT / "run_icpc09_completo.json").read_text(encoding="utf8"))
    for stage in run["stages"]:
        stage["config"] = str(target)
    (OUT / "run_icpc09_completo.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf8")
    print("ok", sorted(Path(v).name for v in replacements.values()))


if __name__ == "__main__":
    main()
