"""Etapa 10: a base aprovada (<staging>/base/resultado) copiada para <base_nova>, onde o release a lê. Cópia fiel de
data/audits/rodada5_base_20261212/copiar_base.py.

Os arquivos da base têm de ter o sha256 que trava.json registrou, e os arquivos congelados têm de estar como o preflight os viu. A cópia vai primeiro
para uma pasta .partial, conferida pelo sha256, e só então ganha o nome final. Vão junto a configuração (base_rodada.json), o CSV de correções da v17
que ela cita e as três camadas que ela lê do staging (metadados.parquet, equivalencia_escopo_b3.csv, marcas.csv), para a base publicada não depender
de C:/motor_execucoes. A pasta de destino não pode existir.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

from marketdata.cadeia_base.base import approved_base_config
from marketdata.cadeia_base.comum import (
    approved_preflight,
    assert_writable,
    guard_published,
    read_json,
    sha,
)
from marketdata.cadeia_base.insumos import ETAPAS, vigia_limpa

CARRIED = ("value_corrections", "lineage", "scope_equivalence", "row_flags")


def main(c):
    if c.PROVA:
        raise SystemExit("configuração de prova: a cópia não roda (a base já está registrada)")
    summary = read_json(c.O / "trava.json") if (c.O / "trava.json").exists() else {}
    if not summary.get("tudo_ok"):
        sys.exit("a trava não aprovou a base nova (trava.json)")
    dirty = vigia_limpa(c, [e for e in ETAPAS if e != "copiar"])
    if dirty:
        sys.exit(f"a vigia dos insumos não aprovou todas as etapas (aberturas/<etapa>.json): {dirty}")
    guard_published(c)
    approved_base_config(c)
    approved_preflight(c)
    source = c.RUN_BASE / "resultado"
    recorded = summary.get("sha256", {})
    names = [n for n in recorded if n != "base.json"]
    if not names or any(sha(source / n) != recorded[n] for n in names) or sha(c.RUN_BASE / "base.json") != recorded.get("base.json"):
        sys.exit(f"a base em {c.RUN_BASE} não é a que a trava aprovou: rode a trava de novo")
    used = read_json(c.RUN_BASE / "base.json")["inputs"]
    partial = c.NEW_BASE.with_name(c.NEW_BASE.name + ".partial")
    assert_writable(c, c.NEW_BASE, partial)
    if c.NEW_BASE.exists() or partial.exists():
        sys.exit(f"{c.NEW_BASE} (ou .partial) já existe")
    targets = {c.RUN_BASE / "base.json": partial / "base_rodada.json", **{Path(used[k]): partial / Path(used[k]).name for k in CARRIED}}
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
            os.replace(partial, c.NEW_BASE)
            break
        except PermissionError:
            time.sleep(min(0.1 * 2 ** i, 15))
    else:
        sys.exit(f"não consegui renomear {partial}: a cópia conferida ficou lá")
    approved_preflight(c)
    print(json.dumps({"pasta": c.NEW_BASE.relative_to(c.ROOT).as_posix(), "arquivos": len(pairs), "base_principal.parquet": recorded.get("base_principal.parquet")},
                     ensure_ascii=False))
