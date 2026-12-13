"""Passo 8: a base nova (C:/motor_execucoes/vivo_capunica/base/resultado) copiada para data/live/bases/viva_20261125_capunica, onde o release a lê.

Executar da raiz, depois de trava.py aprovar: python data/audits/base_capunica_20261204/copiar.py
Adaptado de data/audits/base_rodada3_20261201/copiar.py. Os arquivos da base têm de ter o sha256 que trava.json registrou, a capitalização tem de ser a aprovada e as pastas
protegidas têm de estar como o preflight as viu. A cópia vai primeiro para uma pasta .partial, conferida pelo sha256, e só então ganha o nome final. Vão junto a configuração
da rodada (base_rodada.json) e o CSV de correções da v17 que ela cita (o mesmo da rodada3_base, conferido contra a cópia em data/live/bases/viva_20261125_rodada3). Na regra b
(comum.REGRA_MARCA = "b") vai também a camada de marcas que a base leu (row_flags, C:/motor_execucoes/vivo_capunica/marcas/marcas.csv, como marcas.csv), com o sha256 que
marcas.py aprovou, para a base publicada não depender do staging. A pasta de destino não pode existir. O nome guarda o último pregão das safras de mercado (o da viva_20261125, que não muda) e diz a causa (a capitalização única).
Depois: conferir_kit e o release (LEIA_ME.md); o registro no catálogo só depois da aprovação do pesquisador.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

from comum import NEW_BASE, O, OLD_BASE, REGRA_MARCA, ROOT, RUN_BASE, approved_capitalization, approved_marks, assert_writable, norm, read_json, require_snapshot, sha


def main():
    summary = json.loads((O / "trava.json").read_text("utf8"))
    if not summary.get("tudo_ok"):
        sys.exit("a trava não aprovou a base nova (trava.json)")
    if summary.get("capitalizacao_sha256") != approved_capitalization()["sha256"]:
        sys.exit("a capitalização única mudou depois da trava: recomece a cadeia pelo preflight.py")
    if summary.get("regra_marca") != REGRA_MARCA:
        sys.exit(f"a trava rodou com a regra da marca {summary.get('regra_marca')}, e a cadeia está na {REGRA_MARCA}: rode a trava de novo")
    marks = approved_marks()  # None na regra a
    require_snapshot()
    source = RUN_BASE / "resultado"
    recorded = summary.get("sha256", {})
    names = [n for n in recorded if n != "base.json"]
    if not names or any(sha(source / n) != recorded[n] for n in names) or sha(RUN_BASE / "base.json") != recorded.get("base.json"):
        sys.exit("a base em C:/motor_execucoes/vivo_capunica/base não é a que a trava aprovou: rode trava.py de novo")
    used_inputs = read_json(RUN_BASE / "base.json")["inputs"]
    flags = None
    if marks is not None:
        flags = Path(used_inputs.get("row_flags") or "")
        if sha(flags) != marks["sha256"]["marcas.csv"] or norm(flags.name) != "marcas.csv":
            sys.exit(f"o row_flags que a base leu ({flags}) não é a camada aprovada por marcas.py")
    cited = used_inputs.get("value_corrections")
    corrections = Path(cited) if cited else None
    if corrections is not None and (OLD_BASE / corrections.name).exists() and sha(OLD_BASE / corrections.name) != sha(corrections):
        sys.exit(f"o CSV de correções citado ({corrections}) difere da cópia da rodada3_base ({OLD_BASE / corrections.name})")
    partial = NEW_BASE.with_name(NEW_BASE.name + ".partial")
    assert_writable(NEW_BASE, partial)
    if NEW_BASE.exists() or partial.exists():
        sys.exit(f"{NEW_BASE} (ou .partial) já existe")
    shutil.copytree(source, partial)
    targets = {RUN_BASE / "base.json": partial / "base_rodada.json", **({corrections: partial / corrections.name} if corrections is not None else {}),
               **({flags: partial / "marcas.csv"} if flags is not None else {})}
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
