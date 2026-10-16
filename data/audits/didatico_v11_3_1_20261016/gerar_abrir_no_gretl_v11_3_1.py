"""Script do Gretl da v11.3.1: o mesmo da v11.3 (os dados são idênticos), com o cabeçalho da versão.

Executar da raiz: python data/audits/didatico_v11_3_1_20261016/gerar_abrir_no_gretl_v11_3_1.py
Saída: abrir_no_gretl_v11_3_1.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v11.3.1.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v11_3_20261006/abrir_no_gretl_v11_3.inp"
DST = ROOT / "data/audits/didatico_v11_3_1_20261016/abrir_no_gretl_v11_3_1.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v11_3_1_20261016/abrir_no_gretl.inp"


def main():
    text = SRC.read_text("utf8")
    old = "(base didática v11.3)"
    if old not in text:
        raise ValueError("cabeçalho da v11.3 não encontrado")
    text = text.replace(old, "(base didática v11.3.1: dados da v11.3, dicionário corrigido)", 1)
    DST.write_text(text, "utf8")
    OUT.write_text(text, "utf8")
    print("ok", DST.relative_to(ROOT), OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
