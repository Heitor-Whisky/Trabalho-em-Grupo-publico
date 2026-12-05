"""Passo 9: a base nova (C:/motor_execucoes/rodada3_base/resultado) copiada para data/live/bases/viva_20261125_rodada3, onde o release a lê.

Executar da raiz, depois de trava.py aprovar (os arquivos da base têm de ter o sha256 que o trava.json registrou): python data/audits/base_rodada3_20261201/copiar.py
A cópia vai primeiro para uma pasta .partial, conferida pelo sha256, e só então ganha o nome final. O nome guarda o último pregão das safras de mercado (o da viva_20261125,
que não muda) e diz a causa (o painel da rodada3). A pasta de destino não pode existir; cada arquivo copiado tem de ter o sha256 do original; a configuração da rodada vai
junto como base_rodada.json e, com CORRECOES_V17 = "so_sobre_valor_corrigido", o CSV de correções que ela cita (correcoes_valor_rodada3.csv), como no molde da auditoria.
Depois: python -m marketdata atualizar base rodada3_base --base data/live/bases/viva_20261125_rodada3 --anterior rodada3 --so-montar, e sem --so-montar.
"""
import json
import os
import shutil
import sys
import time

from comum import CORRECTIONS_NAME, NEW_BASE, O, ROOT, RUN_BASE, decisions

from marketdata.utils.files import compute_file_sha256


def main():
    summary = json.loads((O / "trava.json").read_text("utf8"))
    if not summary.get("tudo_ok"):
        sys.exit("a trava não aprovou a base nova (trava.json)")
    if summary.get("decisoes") != decisions():
        sys.exit("as decisões de comum.py mudaram depois da trava: rode a cadeia de novo")
    source = RUN_BASE / "resultado"
    recorded = summary.get("sha256", {})
    outside = {"base.json": RUN_BASE / "base.json", CORRECTIONS_NAME: RUN_BASE / CORRECTIONS_NAME}  # da pasta da rodada, não da saída
    names = [n for n in recorded if n not in outside]
    extra = {n: p for n, p in outside.items() if n in recorded}
    if (not names or "base.json" not in extra or any(compute_file_sha256(source / n) != recorded[n] for n in names)
            or any(compute_file_sha256(p) != recorded[n] for n, p in extra.items())):
        sys.exit("a base em C:/motor_execucoes/rodada3_base não é a que a trava aprovou: rode trava.py de novo")
    if (RUN_BASE / CORRECTIONS_NAME).exists() and CORRECTIONS_NAME not in extra:
        sys.exit(f"{CORRECTIONS_NAME} existe na pasta da rodada mas a trava não o registrou")
    partial = NEW_BASE.with_name(NEW_BASE.name + ".partial")
    if NEW_BASE.exists() or partial.exists():
        sys.exit(f"{NEW_BASE} (ou .partial) já existe")
    shutil.copytree(source, partial)
    targets = {"base.json": partial / "base_rodada.json", CORRECTIONS_NAME: partial / CORRECTIONS_NAME}
    for n, p in extra.items():
        if targets[n].exists():
            sys.exit(f"a saída da base já tem {targets[n].name}: a cópia ficou em {partial}")
        shutil.copy2(p, targets[n])
    pairs = [(p, partial / p.relative_to(source)) for p in sorted(source.rglob("*")) if p.is_file()] + [(p, targets[n]) for n, p in extra.items()]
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
    print(json.dumps({"pasta": NEW_BASE.relative_to(ROOT).as_posix(), "arquivos": len(pairs), "decisoes": decisions()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
