"""Passo 15: a base aprovada (C:/motor_execucoes/vivo_rodada4_base/base/resultado) copiada para data/live/bases/viva_20261125_rodada4, onde o release a lê.

Executar da raiz, depois de trava.py aprovar: python data/audits/rodada4_20261205/copiar_base.py
Os arquivos da base têm de ter o sha256 que base_viva/trava.json registrou, e as pastas protegidas têm de estar como o preflight as viu. A cópia vai primeiro para uma pasta
.partial, conferida pelo sha256, e só então ganha o nome final. Vão junto a configuração (base_rodada.json), o CSV de correções da v17 que ela cita e as três camadas que ela
lê do staging (metadados.parquet, equivalencia_escopo_b3.csv, marcas.csv), para a base publicada não depender de C:/motor_execucoes. A pasta de destino não pode existir.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

from base_comum import B_O, approved_base_config
from comum import NEW_BASE, ROOT, RUN_BASE, assert_writable, read_json, require_snapshot, sha

CARRIED = ("value_corrections", "lineage", "scope_equivalence", "row_flags")


def main():
    summary = read_json(B_O / "trava.json") if (B_O / "trava.json").exists() else {}
    if not summary.get("tudo_ok"):
        sys.exit("a trava não aprovou a base nova (base_viva/trava.json)")
    approved_base_config()
    require_snapshot()
    source = RUN_BASE / "resultado"
    recorded = summary.get("sha256", {})
    names = [n for n in recorded if n != "base.json"]
    if not names or any(sha(source / n) != recorded[n] for n in names) or sha(RUN_BASE / "base.json") != recorded.get("base.json"):
        sys.exit("a base em C:/motor_execucoes/vivo_rodada4_base/base não é a que a trava aprovou: rode trava.py de novo")
    used = read_json(RUN_BASE / "base.json")["inputs"]
    partial = NEW_BASE.with_name(NEW_BASE.name + ".partial")
    assert_writable(NEW_BASE, partial)
    if NEW_BASE.exists() or partial.exists():
        sys.exit(f"{NEW_BASE} (ou .partial) já existe")
    targets = {RUN_BASE / "base.json": partial / "base_rodada.json", **{Path(used[k]): partial / Path(used[k]).name for k in CARRIED}}
    shutil.copytree(source, partial)
    for a, b in targets.items():
        if b.exists():
            sys.exit(f"a saída da base já tem {b.name}: a cópia ficou em {partial}")
        shutil.copy2(a, b)
    pairs = [(p, partial / p.relative_to(source)) for p in sorted(source.rglob("*")) if p.is_file()] + list(targets.items())
    bad = [str(b) for a, b in pairs if sha(a) != sha(b)]
    if bad:
        sys.exit(f"cópia diferente do original: {bad}")
    for i in range(10):  # o OneDrive pode segurar a pasta por alguns segundos
        try:
            os.replace(partial, NEW_BASE)
            break
        except PermissionError:
            time.sleep(min(0.1 * 2 ** i, 15))
    else:
        sys.exit(f"não consegui renomear {partial}: a cópia conferida ficou lá")
    require_snapshot()
    print(json.dumps({"pasta": NEW_BASE.relative_to(ROOT).as_posix(), "arquivos": len(pairs), "base_principal.parquet": recorded.get("base_principal.parquet")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
