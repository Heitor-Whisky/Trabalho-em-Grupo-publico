"""Script do Gretl da base v16 e a conferência da importação, executada no Gretl (gretlcli).

Executar da raiz, depois da base v16: python data/audits/didatico_v16_20261028/gerar_abrir_no_gretl_v16.py
É o gerador da v15.3 (data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py), como a v15.5 o usou, com a pasta da entrega,
a pasta de saída e o cabeçalho trocados: as mesmas conferências (calendário civil, marcas, escala do valor de mercado), contadas no
gretlcli e conferidas com base_principal.parquet da v16. Grava abrir_no_gretl_v16.inp, gretl_v16.log e gretl_v16.json nesta pasta e
abrir_no_gretl.inp e calendario_gretl.csv na entrega. Falha se o Gretl falhar ou uma contagem divergir.
"""
from _v16 import O, ROOT, load

G = load("data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py")
G.O = O
G.BASE = ROOT / "data/exports/mestrado_didatico_v16_20261028"
G.HEADER = ("# Executar a partir da pasta desta entrega (base v16: a v15.5 com a Rumo Logística, os comparativos consolidados zerados tratados\n"
            "# e as correções da Fase 1; marca new_v16); não estima regressão. Período principal: desde 2012 (smpl ano_2011 == 0 --restrict,\n"
            "# abaixo).\n")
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
                (O / name).replace(O / name.replace("v15_3", "v16"))


if __name__ == "__main__":
    main()
