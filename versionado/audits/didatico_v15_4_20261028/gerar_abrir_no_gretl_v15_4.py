"""Script do Gretl da base v15.4 e a conferência da importação, executada no Gretl (gretlcli).

Executar da raiz, depois da base v15.4: python data/audits/didatico_v15_4_20261028/gerar_abrir_no_gretl_v15_4.py
É o gerador da v15.3 (data/audits/didatico_v15_3_20261027/gerar_abrir_no_gretl_v15_3.py), com a pasta da entrega, a pasta de saída e o
cabeçalho trocados: as mesmas conferências (calendário civil, marcas, escala do valor de mercado), contadas no gretlcli e conferidas com
base_principal.parquet da v15.4. Grava abrir_no_gretl_v15_4.inp, gretl_v15_4.log e gretl_v15_4.json nesta pasta e abrir_no_gretl.inp e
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
G.BASE = ROOT / "data/exports/mestrado_didatico_v15_4_20261028"
G.HEADER = ("# Executar a partir da pasta desta entrega (base v15.4: os mesmos dados da v15.3, com o dicionário e a documentação da versão\n"
            "# do documento da observação corrigidos; mesmas linhas, valores, regras e cenários da v15.3); não estima regressão.\n")


def main():
    for name in ("abrir_no_gretl_v15_3.inp", "gretl_v15_3.log", "gretl_v15_3.json"):
        if (O / name).exists():
            raise SystemExit(f"{name} já existe nesta pasta: apague antes (o gerador da v15.3 grava com esse nome)")
    try:
        G.main()
    finally:
        for name in ("abrir_no_gretl_v15_3.inp", "gretl_v15_3.log", "gretl_v15_3.json"):
            if (O / name).exists():
                (O / name).replace(O / name.replace("v15_3", "v15_4"))


if __name__ == "__main__":
    main()
