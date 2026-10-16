"""Copia para registros/ (nesta pasta) os arquivos pequenos da rodada de conferência no staging, com sha256 conferido em cada cópia.

Executar da raiz: python data/audits/desempenho_20261016/rodada_completa/copiar_registros.py
Copia logs, pontos de controle de cada etapa (tempo e pico de memória por companhia: os pesos do agendamento de rodadas futuras),
manifestos e identidades de execução. As saídas pesadas (partições, painéis) não são copiadas: são idênticas byte a byte às da rodada
oficial v11.2 em data/audits/v11_2_20261005 (conferencia_rodada.json). Grava registros/copia.json com o sha256 de cada arquivo.
"""
import json
import shutil
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

HERE = Path(__file__).resolve().parent
SRC = Path("C:/motor_execucoes/desempenho_20261016")
DST = HERE / "registros"
NAMES = {"memoria.log", "rodada.log", "regeneration_checkpoints.json", "regeneration_manifest.json", "execution_identity.json", "manifest.json",
         "checkpoints.json", "basic_config.json", "legacy_config.json", "current_config.json", "individual_config.json"}


def main():
    files = sorted(p for p in SRC.rglob("*") if p.is_file() and (p.name in NAMES or p.suffix == ".log") and "integration_partitions" not in p.parts
                   and "partitions" not in p.parts and "companies" not in p.parts)
    record = {}
    for p in files:
        rel = p.relative_to(SRC)
        target = DST / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
        a, b = compute_file_sha256(p), compute_file_sha256(target)
        if a != b:
            raise SystemExit(f"cópia diferente: {rel}")
        record[rel.as_posix()] = {"sha256": a, "bytes": p.stat().st_size}
    (DST / "copia.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf8")
    print(len(record), "arquivos,", round(sum(r["bytes"] for r in record.values()) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
