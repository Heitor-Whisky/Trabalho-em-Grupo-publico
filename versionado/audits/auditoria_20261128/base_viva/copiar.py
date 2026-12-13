"""Passo 6: a base nova (C:/motor_execucoes/auditoria_20261128_base/resultado) copiada para data/live/bases/viva_20261125_auditoria, onde o release a lê.

Executar da raiz, depois de trava.py aprovar (os arquivos da base têm de ter o sha256 que o trava.json registrou): python data/audits/auditoria_20261128/base_viva/copiar.py
A cópia vai primeiro para uma pasta .partial, conferida pelo sha256, e só então ganha o nome final. O nome guarda o último pregão das safras de mercado (o da viva_20261125, que não muda e não é sobrescrita) e diz a causa. A pasta de destino não pode existir; cada arquivo
copiado tem de ter o sha256 do original; a configuração da rodada vai junto como base_rodada.json, como no Bloco 8.
Depois: python -m marketdata atualizar base bloco8_3 --base data/live/bases/viva_20261125_auditoria --anterior bloco8_2 --so-montar, e sem --so-montar.
"""
import json
import os
import shutil
import sys
import time

from comum import NEW_BASE, O, ROOT, RUN

from marketdata.utils.files import compute_file_sha256


def main():
    summary = json.loads((O / "trava.json").read_text("utf8"))
    if not summary.get("tudo_ok"):
        sys.exit("a trava não aprovou a base nova (trava.json)")
    source = RUN / "resultado"
    names = [n for n in summary.get("sha256", {}) if n != "base.json"]
    if not names or any(compute_file_sha256(source / n) != summary["sha256"][n] for n in names) or compute_file_sha256(RUN / "base.json") != summary["sha256"]["base.json"]:
        sys.exit("a base em C:/motor_execucoes/auditoria_20261128_base não é a que a trava aprovou: rode trava.py de novo")
    partial = NEW_BASE.with_name(NEW_BASE.name + ".partial")
    if NEW_BASE.exists() or partial.exists():
        sys.exit(f"{NEW_BASE} (ou .partial) já existe")
    shutil.copytree(source, partial)
    shutil.copy2(RUN / "base.json", partial / "base_rodada.json")
    pairs = [(p, partial / p.relative_to(source)) for p in sorted(source.rglob("*")) if p.is_file()] + [(RUN / "base.json", partial / "base_rodada.json")]
    bad = [str(b) for a, b in pairs if compute_file_sha256(a) != compute_file_sha256(b)]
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
    print(json.dumps({"pasta": NEW_BASE.relative_to(ROOT).as_posix(), "arquivos": len(pairs)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
