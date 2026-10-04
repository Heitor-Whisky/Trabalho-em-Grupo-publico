"""Confere a cópia das saídas finais das rodadas v10g de C:/motor_execucoes para esta pasta (04/10/2026).

Executar da raiz: python data/audits/v10g_20261003/conferir_copia.py
As rodadas pesadas gravam fora do OneDrive (docs/operacao/ORGANIZACAO.md); só as saídas finais e os registros vêm para o
projeto, com o mesmo recorte da v10f: lacunas, partições da integração e arquivos de topo da regeneração, painel
reintegrado inteiro e a regeneração do ICPC 09 inteira. Ficam de fora as saídas por etapa (basic, legacy, current) e o
painel longo intermediário da regeneração. Cada arquivo do recorte é comparado pelo sha256 nos dois lados; a lista
de arquivos do recorte na origem tem de ser igual à da cópia. Resultado: copia_para_o_projeto.json.
"""
import json
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

SRC = Path("C:/motor_execucoes/v10g_20261003")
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


def main():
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
    main()
