"""Mede a dependência de PYTHONHASHSEED da regeneração contábil: o piloto PIT da v11.2 (4 companhias) com as sementes 0 e 12345.

Executar da raiz: python data/audits/melhorias_20261016/semente/lancar_pilotos.py
Lança duas tarefas em segundo plano (marketdata.services.job_runner), com 1 processo cada, saídas no staging C:/motor_execucoes
(regra das rodadas pesadas). Depois: comparar_pilotos.py compara as saídas e grava comparacao_pilotos.json; o staging é apagado.
"""
import json
from pathlib import Path

from marketdata.services import job_runner

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes")
SOURCE = ROOT / "data/audits/desempenho_20261003/configs/run_pit_v11_2_piloto.json"


def main():
    src = json.loads(SOURCE.read_text("utf8"))
    for seed in ("0", "12345"):
        cfg = dict(src, workers=1, output=str(STAGING / f"semente_{seed}" / "pit" / "regeneracao"))
        path = HERE / f"run_pit_piloto_semente_{seed}.json"
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        job = job_runner.start(f"Regeneração piloto PIT, PYTHONHASHSEED={seed}", job_runner.research_command("regenerate-derived", path),
                               cwd=ROOT, env={"PYTHONHASHSEED": seed})
        print(seed, job)


if __name__ == "__main__":
    main()
