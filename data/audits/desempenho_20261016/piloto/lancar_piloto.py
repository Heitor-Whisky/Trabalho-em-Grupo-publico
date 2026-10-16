"""Piloto do motor contábil depois das mudanças de desempenho (16/10/2026): as 4 companhias do piloto da v11.2, PIT e reapresentado.

Executar da raiz: python data/audits/desempenho_20261016/piloto/lancar_piloto.py [pit restated]
Lança uma tarefa em segundo plano (marketdata.services.job_runner) por rodada, com PYTHONHASHSEED=0 e 2 processos, para que o
agendamento novo (maiores primeiro, pico por tarefa) seja exercitado. As configurações são as do piloto da v11.2
(data/audits/desempenho_20261003/configs/run_*_v11_2_piloto.json), só com outra saída no staging. Depois: comparar_piloto.py.
"""
import json
import sys
from pathlib import Path

from marketdata.services import job_runner

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes/piloto_desempenho")


def main():
    for run in sys.argv[1:] or ["pit", "restated"]:
        src = json.loads((ROOT / f"data/audits/desempenho_20261003/configs/run_{run}_v11_2_piloto.json").read_text("utf8"))
        cfg = dict(src, workers=2, output=str(STAGING / run / "regeneracao"))
        path = HERE / f"run_{run}_piloto.json"
        path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        job = job_runner.start(f"Piloto de desempenho {run}", job_runner.research_command("regenerate-derived", path), cwd=ROOT, env={"PYTHONHASHSEED": "0"})
        print(run, job)


if __name__ == "__main__":
    main()
