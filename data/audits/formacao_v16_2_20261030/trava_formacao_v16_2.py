"""Trava da formação v16.2 contra a formação v16.1: nenhuma linha nova ou retirada, e só mudam as células do painel contábil que
mudaram entre o painel v16.1 e o v16.2.

Executar da raiz, depois da formação v16.2 e das variantes: python data/audits/formacao_v16_2_20261030/trava_formacao_v16_2.py
É a trava da v16 (data/audits/formacao_v16_20261028/trava_formacao_v16.py) com as constantes trocadas, como na v16.1:
- A: a formação v16.1; B: a v16.2 (nos rótulos da saída, "v15_5" é a v16.1 e "v16" é a v16.2);
- painel A e B: painel_fundamentos da v16.1 e da v16.2 (a causa "contabil" exige que a mesma célula do painel tenha mudado);
- nenhuma sucessora: os sinais de mercado (momento, beta, retornos ajustados) não podem mudar;
- nenhuma companhia nova: a regra das linhas da Rumo Logística não se aplica (qualquer linha só numa das versões falha);
- série B3: a mesma da v16 e da v16.1 (as saídas sem painel têm de ser idênticas).
Saídas nesta pasta: trava_formacao_v16_2.json e linhas_alteradas_formacao_v16_2.csv.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V16 = ROOT / "data/audits/formacao_v16_20261028"
V161 = ROOT / "data/audits/formacao_v16_1_20261029"
_spec = importlib.util.spec_from_file_location("trava_formacao_v16", V16 / "trava_formacao_v16.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)
T.O, T.NEW, T.OLD = O, O / "resultado", V161 / "resultado"
T.PANEL_A = ROOT / "data/exports/v16_1_20261029/painel_fundamentos.parquet"
T.PANEL_B = ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet"
T.SUCCESSORS = set()
T.RUMO = "__nenhuma__"
T.SERIES_OLD = T.SERIES_NEW = V16 / "series_b3_formacao_v16.parquet"
_sha = T.compute_file_sha256(T.SERIES_NEW)  # the same B3 series file as v16 and v16.1: "v15" and "v16" in the keys are v16.1 and v16.2
T.series_b3 = lambda: {"mesmo_arquivo_da_v16_e_v16_1": T.SERIES_NEW.relative_to(ROOT).as_posix(), "sha256": {"v15": _sha, "v16": _sha}, "ok": True}


def main():
    try:
        T.main()
        failed = None
    except SystemExit as e:
        failed = str(e)
    for a, b in (("trava_formacao_v16.json", "trava_formacao_v16_2.json"), ("linhas_alteradas_formacao_v16.csv", "linhas_alteradas_formacao_v16_2.csv")):
        if (O / a).exists():
            (O / a).replace(O / b)
    res = json.loads((O / "trava_formacao_v16_2.json").read_text("utf8"))
    extra = res["painel_formacao.parquet"]["linhas_so_na_v16"] + res["demonstracoes_anteriores.parquet"]["linhas_so_na_v16"]
    if failed or extra or not res["tudo_ok"]:
        sys.exit(f"a formação v16.2 difere além das causas: {failed or ''} linhas novas: {extra}")


if __name__ == "__main__":
    main()
