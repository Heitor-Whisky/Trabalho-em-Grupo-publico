"""Retenção da v17 (plano, Fase 7): tira do índice do git as previsões de v14.1 a v15.3, conferindo cada arquivo contra o blob do git, e remove as 5 pastas PAINEL_*_export.

Executar da raiz: python data/maintenance/retencao_v17_20261030/retencao_v17.py [--executar]
Sem --executar, só simula e grava o registro. As previsões continuam no disco e no histórico do git: só deixam de ser versionadas daqui em diante, e a regra é a da v15.5.
O plano pedia o sha256 nos manifestos, mas essas entregas são anteriores ao manifesto da estimação e nenhum arquivo registra o hash. A prova usada é outra: o arquivo em disco
é idêntico ao blob do índice, que continua no histórico, e o sha256 fica no registro.
As pastas _export têm só documented.mjs e tables.json, refeitos pelo gerador do Excel, e nunca foram versionadas. Recusa junção e arquivo fora dos dois nomes esperados.
Saída: registro_retencao_v17.json, com o sha256 e o blob de cada arquivo.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EXPORTS = ["PAINEL_FUNDAMENTOS_MESTRADO_v15_export", "PAINEL_FUNDAMENTOS_MESTRADO_v15_1_export", "PAINEL_FUNDAMENTOS_MESTRADO_v16_export", "PAINEL_FUNDAMENTOS_MESTRADO_v16_1_export",
           "PAINEL_FUNDAMENTOS_MESTRADO_v16_2_export"]
EXPECTED = {"documented.mjs", "tables.json"}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def blob_of(name):
    """The blob of the file in the index and the blob of the file on disk; equal when the disk holds what the history holds."""
    index = subprocess.run(["git", "ls-files", "-s", "--", name], capture_output=True, text=True, encoding="utf8", check=True).stdout.split()[1]
    disk = subprocess.run(["git", "hash-object", "--", name], capture_output=True, text=True, encoding="utf8", check=True).stdout.strip()
    return index, disk


def main():
    run = "--executar" in sys.argv
    tracked = subprocess.run(["git", "ls-files", "data/audits"], capture_output=True, text=True, encoding="utf8", check=True).stdout.splitlines()
    forecasts = [t for t in tracked if t.endswith((".parquet",)) and "/previsoes" in t and any(f"estimacao_v{v}_" in t for v in ("14_1", "15", "15_1", "15_2", "15_3"))]
    if len(forecasts) != 9:
        raise SystemExit(f"esperadas 9 previsões, vieram {len(forecasts)}")
    rows = []
    for t in forecasts:
        p = ROOT / t
        index, disk = blob_of(t)
        if index != disk:
            raise SystemExit(f"{t}: o arquivo em disco difere do blob do git")
        rows.append({"arquivo": t, "sha256": sha(p), "blob_git": index, "bytes": p.stat().st_size})
    folders = []
    for name in EXPORTS:
        p = ROOT / name
        if p.is_symlink() or os.path.isjunction(p) or not p.is_dir():
            raise SystemExit(f"{name}: não é uma pasta comum")
        files = {f.name for f in p.iterdir()}
        if files - EXPECTED:
            raise SystemExit(f"{name}: conteúdo inesperado {sorted(files - EXPECTED)}")
        folders.append({"pasta": name, "arquivos": sorted(files), "bytes": sum(f.stat().st_size for f in p.iterdir())})
    if run:
        subprocess.run(["git", "rm", "--cached", "-q", "--", *forecasts], check=True)
        for name in EXPORTS:
            shutil.rmtree(ROOT / name)
    record = {"executado": run, "previsoes": rows, "pastas_removidas": folders}
    (O / "registro_retencao_v17.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({"executado": run, "previsoes": len(rows), "mb_previsoes": round(sum(r["bytes"] for r in rows) / 1e6), "pastas": len(folders), "mb_pastas": round(sum(f["bytes"] for f in folders) / 1e6)}))


if __name__ == "__main__":
    main()
