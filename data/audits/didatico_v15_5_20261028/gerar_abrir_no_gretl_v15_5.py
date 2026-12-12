"""Script do Gretl da base v15.5 e a conferência da importação, executada no Gretl (gretlcli).

Executar da raiz, depois da base v15.5: python data/audits/didatico_v15_5_20261028/gerar_abrir_no_gretl_v15_5.py
É o gerador da v15.3 (data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py), com a pasta da entrega, a pasta de saída e o
cabeçalho trocados: as mesmas conferências (calendário civil, marcas, escala do valor de mercado), contadas no gretlcli e conferidas com
base_principal.parquet da v15.5. Grava abrir_no_gretl_v15_5.inp, gretl_v15_5.log e gretl_v15_5.json nesta pasta e abrir_no_gretl.inp e
calendario_gretl.csv na entrega. Falha se o Gretl falhar ou uma contagem divergir.
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gretl_v15_3", ROOT / "data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)
G.O = O
G.BASE = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
G.HEADER = ("# Executar a partir da pasta desta entrega (base v15.5: a v15.4 com o beta das sucessões ELPL3 e PCAR3 sem mês repetido e o\n"
            "# crescimento de período irregular fora dos conjuntos; mesmas linhas da v15.4); não estima regressão. Período principal: desde\n"
            "# 2012 (smpl ano_2011 == 0 --restrict, abaixo).\n")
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
                (O / name).replace(O / name.replace("v15_3", "v15_5"))


if __name__ == "__main__":
    main()
