"""Cópia da rodada contábil v12 do staging (C:/motor_execucoes/v12_20261016) para esta pasta, conferida por sha256 (fase 4).

Executar da raiz: python data/audits/v12_20261016/copiar_para_o_projeto.py
Regra do pesquisador (04/10/2026): o staging é só de execução; o que uma entrega lê fica no projeto, a cópia é conferida por sha256 e o
staging é apagado depois, com registro em data/maintenance. Fica o mesmo recorte que a v11.2 guardou depois da limpeza de 16/10:
- <rodada>/reintegrado: analytical_long, analytical_wide, manifest e checkpoints (as partições por companhia não são guardadas);
- <rodada>/regeneracao: analytical_wide, configurações, execution_identity, regeneration_manifest e integration_recipe_changes (o painel
  longo da regeneração e as etapas por companhia ficam de fora);
- <rodada>/lacunas e pit/lacunas_final (trava contra as lacunas finais da v11.2), inteiras;
- icpc09/regeneracao inteira (123 MB, como na v11.2);
- os registros da rodada (*.log do lançador e memoria.log).
Saída: copia_para_o_projeto.json (arquivos, bytes, sha256 da origem e do destino, conferência). Falha se algum arquivo divergir.
"""
import json
import shutil
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = Path("C:/motor_execucoes/v12_20261016")
REGEN_FILES = ["analytical_wide.parquet", "basic_config.json", "current_config.json", "legacy_config.json", "execution_identity.json",
               "regeneration_manifest.json", "integration_recipe_changes.parquet"]
REINT_FILES = ["analytical_long.parquet", "analytical_wide.parquet", "manifest.json", "checkpoints.json"]


def selected():
    files = []
    for run in ("pit", "restated"):
        files += [f"{run}/reintegrado/{n}" for n in REINT_FILES]
        files += [f"{run}/regeneracao/{n}" for n in REGEN_FILES if (SOURCE / run / "regeneracao" / n).exists()]
        for gaps in ("lacunas", "lacunas_final"):
            folder = SOURCE / run / gaps
            if folder.exists():
                files += [p.relative_to(SOURCE).as_posix() for p in sorted(folder.rglob("*")) if p.is_file()]
    files += [p.relative_to(SOURCE).as_posix() for p in sorted((SOURCE / "icpc09" / "regeneracao").rglob("*")) if p.is_file()]
    files += [p.name for p in sorted(SOURCE.glob("*.log"))]
    missing = [f for f in files if not (SOURCE / f).exists()]
    if missing:
        raise SystemExit(f"arquivos ausentes no staging: {missing[:5]}")
    return files


def main():
    rows, different = [], []
    for name in selected():
        src, dst = SOURCE / name, O / "rodada" / name if name.endswith(".log") else O / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        before = compute_file_sha256(src)
        shutil.copy2(src, dst)
        after = compute_file_sha256(dst)
        if before != after:
            different.append(name)
        rows.append({"arquivo": name, "destino": str(dst.relative_to(ROOT)), "bytes": src.stat().st_size, "sha256": before})
    record = {"origem": str(SOURCE), "destino": str(O.relative_to(ROOT)), "arquivos": len(rows), "bytes": sum(r["bytes"] for r in rows),
              "sha256_diferente": different, "identica": not different, "recorte": __doc__.split("Fica o mesmo recorte")[1].split("Saída:")[0].strip(),
              "arquivos_conferidos": rows, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "copia_para_o_projeto.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in record.items() if k not in ("arquivos_conferidos", "recorte")}, ensure_ascii=False, indent=1))
    if different:
        raise SystemExit("cópia com sha256 diferente")


if __name__ == "__main__":
    main()
