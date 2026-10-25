"""Script do Gretl da v15: o da v14.1 (mesmas variáveis e filtros), com o cabeçalho da v15 e a marca da quantidade documental da Azul.

Executar da raiz, depois da base v15: python data/audits/didatico_v15_20261025/gerar_abrir_no_gretl_v15.py
Saída: abrir_no_gretl_v15.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v15. Sem a variante da entrega do cenário conjunto
(retirado na v15).
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v14_1_20261019/abrir_no_gretl_v14_1.inp"
DST = ROOT / "data/audits/didatico_v15_20261025/abrir_no_gretl_v15.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v15_20261025/abrir_no_gretl.inp"
OLD = ("# Executar a partir da pasta desta entrega (base v14.1: a v14 com o FCO da Sinqia de 03/2022 pela regra uniforme do documento\n"
       "# posterior da mesma referência e a marca da capitalização por units; sem regra de maturação, nível flexível da liquidez (presença\n"
       "# de 90% e 182 dias, só quando nenhum papel passa na regra da v13) e hipóteses marcadas); não estima regressão.")
NEW = ("# Executar a partir da pasta desta entrega (base v15: as regras da v14.1 sobre o painel contábil v15, com as versões originais do\n"
       "# RAD no PIT e a curadoria documental, e a formação v15, com as regras B1-B11, as séries B3 v15 e a capitalização da Azul; sem regra\n"
       "# de maturação, nível flexível da liquidez (presença de 90% e 182 dias, só quando nenhum papel passa na regra da v13) e hipóteses\n"
       "# marcadas); não estima regressão.")
ANCHOR = "# Modelo básico e ampliado; a amostra comum aos dois é complete_expanded == 1.\n"
V15 = r"""# v15: valor de mercado com quantidade de ações de documento da CVM fora do acervo do FF3 (Azul 2018-03, DFP 72141, e 2026-03, atas
# IPE 1003825/1019989). Afeta ln_me e B/M. Cenário sem_capitalizacao_quantidade_documental.
scalar cap_qtd_doc_rows = sum(cap_qtd_doc)
printf "CAP_DOCUMENTED_QUANTITY_ROWS=%.0f\n", cap_qtd_doc_rows
"""


def main():
    text = SRC.read_text("utf8").replace("\r\n", "\n")
    if text.count(OLD) != 1 or text.count(ANCHOR) != 1:
        raise ValueError("trecho do script da v14.1 não encontrado")
    text = text.replace(OLD, NEW, 1).replace(ANCHOR, V15 + ANCHOR, 1)
    for path in (DST, OUT):
        path.write_text(text, encoding="utf8", newline="\n")
    print(DST, OUT)


if __name__ == "__main__":
    main()
