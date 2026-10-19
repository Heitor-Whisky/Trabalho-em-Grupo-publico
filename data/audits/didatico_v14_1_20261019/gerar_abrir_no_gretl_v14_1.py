"""Script do Gretl da v14.1: o da v14 (mesmas variáveis e filtros), com o cabeçalho da v14.1 e as marcas da capitalização por units.

Executar da raiz, depois da base v14.1: python data/audits/didatico_v14_1_20261019/gerar_abrir_no_gretl_v14_1.py
Saída: abrir_no_gretl_v14_1.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v14.1. Para a entrega do cenário conjunto,
com o argumento "conjunto", só o cabeçalho muda (abrir_no_gretl.inp na pasta dela).
"""
import sys
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v14_20261019/abrir_no_gretl_v14.inp"
DST = ROOT / "data/audits/didatico_v14_1_20261019/abrir_no_gretl_v14_1.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v14_1_20261019/abrir_no_gretl.inp"
OUT_JOINT = ROOT / "data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019/abrir_no_gretl.inp"
OLD = ("# Executar a partir da pasta desta entrega (base v14: a v13 sem a regra de maturação, com o nível flexível da liquidez quando nenhum\n"
       "# papel passa na regra da v13, JSL pela série B3 e as hipóteses marcadas de escopo do ativo anterior e de contexto restrito);\n"
       "# não estima regressão.")
NEW = ("# Executar a partir da pasta desta entrega (base v14.1: a v14 com o FCO da Sinqia de 03/2022 pela regra uniforme do documento\n"
       "# posterior da mesma referência e a marca da capitalização por units; sem regra de maturação, nível flexível da liquidez (presença\n"
       "# de 90% e 182 dias, só quando nenhum papel passa na regra da v13) e hipóteses marcadas); não estima regressão.")
NEW_JOINT = ("# Executar a partir da pasta desta entrega (cenário conjunto da v14.1, critérios anteriores: maturação de 4 formações elegíveis\n"
             "# anteriores, presença de 95% e um ano, sem o ativo anterior individual; correções da v14 e da v14.1 mantidas); não estima regressão.")
ANCHOR = "# Modelo básico e ampliado; a amostra comum aos dois é complete_expanded == 1.\n"
V141 = r"""# v14.1: valor de mercado pela unit (preço de cada ação = unit / ações por unit; Santos Brasil, Taesa, Alupar, Somos). Afeta ln_me e B/M;
# na Alupar a convenção fica cerca de 10% abaixo do valor das classes. Cenários sem_capitalizacao_unit e sem_capitalizacao_unit_alupar.
scalar cap_unit_rows = sum(cap_unit)
scalar cap_unit_alupar_rows = sum(cap_unit_alupar)
printf "CAP_UNIT_ROWS=%.0f\nCAP_UNIT_ALUPAR_ROWS=%.0f\n", cap_unit_rows, cap_unit_alupar_rows
smpl cap_unit == 0 --restrict
summary ln_me bm_w --simple
smpl full
"""


def main():
    joint = len(sys.argv) > 1 and sys.argv[1] == "conjunto"
    text = SRC.read_text("utf8").replace("\r\n", "\n")
    if text.count(OLD) != 1 or text.count(ANCHOR) != 1:
        raise ValueError("trecho do script da v14 não encontrado")
    text = text.replace(OLD, NEW_JOINT if joint else NEW, 1).replace(ANCHOR, V141 + ANCHOR, 1)
    targets = (OUT_JOINT,) if joint else (DST, OUT)
    for path in targets:
        path.write_text(text, encoding="utf8", newline="\n")
    print(*targets)


if __name__ == "__main__":
    main()
