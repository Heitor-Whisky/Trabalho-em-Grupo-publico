"""Script do Gretl da base v16.1 e a conferência da importação, executada no Gretl (gretlcli).
Executar da raiz, depois da base v16.1: python data/audits/didatico_v16_1_20261029/gerar_abrir_no_gretl_v16_1.py
É o gerador da v15.3 (data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py), como a v16 o usou, com a pasta da entrega, a
pasta de saída e o cabeçalho trocados. Grava abrir_no_gretl_v16_1.inp, gretl_v16_1.log e gretl_v16_1.json nesta pasta e
abrir_no_gretl.inp e calendario_gretl.csv na entrega. Falha se o Gretl falhar ou uma contagem divergir.
"""
from _v16_1 import BASE, O, load

G = load("data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py")
G.O, G.BASE = O, BASE
G.HEADER = ("# Executar a partir da pasta desta entrega (base v16.1: a v16 com 12 entradas de equivalência individual estendidas aos fluxos;\n"
            "# marca new_v16); não estima regressão. Período principal: desde 2012 (smpl ano_2011 == 0 --restrict, abaixo).\n")
NAMES = ("abrir_no_gretl_v15_3.inp", "gretl_v15_3.log", "gretl_v15_3.json")


def main():
    for name in NAMES:
        if (O / name).exists():
            raise SystemExit(f"{name} já existe nesta pasta: apague antes (o gerador da v15.3 grava com esse nome)")
    try:
        G.main()
    finally:
        for name in NAMES:
            if (O / name).exists():
                (O / name).replace(O / name.replace("v15_3", "v16_1"))


if __name__ == "__main__":
    main()
