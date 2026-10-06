"""Copia e confere as saídas finais das rodadas v11.2 de C:/motor_execucoes para esta pasta (regra do staging, 04/10/2026).

Executar da raiz: python data/audits/v11_2_20261005/conferir_copia.py <copiar|conferir>
Mesmo recorte da v11 (data/audits/v11_20261004/conferir_copia.py): lacunas, partições da integração e arquivos de topo da
regeneração, painel reintegrado inteiro, regeneração do ICPC 09 inteira e o registro de memória. Ficam de fora as saídas por
etapa (basic, legacy, current) e o painel longo intermediário da regeneração.
- copiar: copia o recorte (arquivos que já existem no destino com o mesmo tamanho e sha256 não são regravados);
- conferir: compara cada arquivo do recorte pelo sha256 nos dois lados; a lista de arquivos do recorte na origem tem de ser
  igual à da cópia. Resultado: copia_para_o_projeto.json. Só depois disso a pasta de staging pode ser apagada (com registro em
  data/maintenance).
"""
import json
import shutil
import sys
import time
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

SRC = Path("C:/motor_execucoes/v11_2_20261005")
O = Path(__file__).resolve().parent
TOP = {"analytical_wide.parquet", "basic_config.json", "legacy_config.json", "current_config.json", "execution_identity.json",
       "integration_recipe_changes.parquet", "regeneration_manifest.json"}


def selection(root):
    files = []
    for run in ["pit", "restated"]:
        for d in ["lacunas", "lacunas_final", "reintegrado", "regeneracao/integration_partitions"]:
            if (root / run / d).exists():
                files += [p for p in (root / run / d).rglob("*") if p.is_file()]
        files += [root / run / "regeneracao" / n for n in TOP if (root / run / "regeneracao" / n).exists()]
    files += [p for p in (root / "icpc09/regeneracao").rglob("*") if p.is_file()]
    files += [root / "memoria.log"]
    return sorted(str(p.relative_to(root)).replace("\\", "/") for p in files)


def copy():
    files = selection(SRC)
    copied = 0
    for rel in files:
        a, b = SRC / rel, O / rel
        if b.exists() and b.stat().st_size == a.stat().st_size and compute_file_sha256(a) == compute_file_sha256(b):
            continue
        b.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(5):  # OneDrive may hold a fresh file for a moment
            try:
                shutil.copy2(a, b)
                break
            except PermissionError:
                time.sleep(2 * (attempt + 1))
        else:
            raise SystemExit(f"não foi possível copiar {rel}")
        copied += 1
    print(json.dumps({"arquivos": len(files), "copiados": copied}, ensure_ascii=False))


def check():
    src, dst = selection(SRC), selection(O)
    missing, extra = sorted(set(src) - set(dst)), sorted(set(dst) - set(src))
    rows, bad, total = [], [], 0
    for rel in src:
        if rel in missing:
            continue
        a, b = compute_file_sha256(SRC / rel), compute_file_sha256(O / rel)
        size = (O / rel).stat().st_size
        total += size
        rows.append({"arquivo": rel, "bytes": size, "sha256": b})
        if a != b:
            bad.append(rel)
    result = {"origem": str(SRC), "destino": str(O), "arquivos": len(src), "bytes": total, "faltando": missing, "sobrando": extra,
              "sha256_diferente": bad, "identica": not (missing or extra or bad), "arquivos_conferidos": rows}
    (O / "copia_para_o_projeto.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in result.items() if k != "arquivos_conferidos"}, ensure_ascii=False))
    if not result["identica"]:
        raise SystemExit("cópia diferente da origem")


if __name__ == "__main__":
    {"copiar": copy, "conferir": check}[sys.argv[1]]()
