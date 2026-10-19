"""Script do Gretl da v13: o da v12.4 (mesmas variáveis e filtros; a base v13 não tem colunas novas), com o cabeçalho da v13.

Executar da raiz: python data/audits/didatico_v13_20261018/gerar_abrir_no_gretl_v13.py
Saída: abrir_no_gretl_v13.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v13.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_4_20261018/abrir_no_gretl_v12_4.inp"
DST = ROOT / "data/audits/didatico_v13_20261018/abrir_no_gretl_v13.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v13_20261018/abrir_no_gretl.inp"
OLD = ("# Executar a partir da pasta desta entrega (base v12.4: a v12.3 com as pontas comprovadas pela B3, os sinais só com janelas já\n"
       "# encerradas, as sucessões no beta, as units na capitalização e a marca de preço bruto); não estima regressão.")
NEW = ("# Executar a partir da pasta desta entrega (base v13: a v12.4 sobre o painel contábil v13, com FCO, lucro, ROA e crescimento\n"
       "# recuperados por evidência documental, e as barras mensais dos sinais comprovadas pela B3); não estima regressão.")


def main():
    text = SRC.read_text("utf8")
    if text.count(OLD) != 1:
        raise ValueError("cabeçalho da v12.4 não encontrado")
    text = text.replace(OLD, NEW, 1)
    DST.write_text(text, encoding="utf8")
    OUT.write_text(text, encoding="utf8")
    print(DST, OUT)


if __name__ == "__main__":
    main()
