"""Explicação das linhas de escala suspeita do painel v16: a regra da v15 (data/audits/v15_20261024/escala/explicar_escala_v15.py),
herdando as explicações anteriores para a mesma companhia e data quando a linha vem do mesmo documento ou tem o mesmo ativo: primeiro a
da v15.1 e, para as chaves que a v15.1 não lista, as que ela herdou (explicacoes_herdadas_v15_1.csv: v15 e v12). As linhas da Rumo
Logística, se houver, passam pela regra sem explicação herdada. O catálogo lido pela regra continua o v6: o v7 só acrescenta regras
mark_not_reported_window dos comparativos zerados, nenhuma de escala.
Executar da raiz, depois de uma tentativa do release-panel v16:
    python data/audits/v16_20261028/escala/explicar_escala_v16.py
Saídas: explicacao_escala_suspeita_v16.csv e explicacoes_herdadas_v16.csv (as explicações anteriores consultadas) nesta pasta.
"""
import importlib.util
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("explicar_v15", ROOT / "data/audits/v15_20261024/escala/explicar_escala_v15.py")
E = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(E)
E.O, E.OUT = O, ROOT / "data/exports/v16_20261028"
V151 = ROOT / "data/audits/v15_1_20261026/escala"
COLS = ["company_id", "reference_date", "observation_document", "assets", "classe_diagnostico", "explicacao", "detalhe"]


def main():
    a = pl.read_csv(V151 / "explicacao_escala_suspeita_v15_1.csv", infer_schema_length=0).select(COLS)
    b = pl.read_csv(V151 / "explicacoes_herdadas_v15_1.csv", infer_schema_length=0).select(COLS).join(
        a.select("company_id", "reference_date"), on=["company_id", "reference_date"], how="anti")
    pl.concat([a, b]).write_csv(O / "explicacoes_herdadas_v16.csv")
    E.V12 = O / "explicacoes_herdadas_v16.csv"
    E.main()
    (O / "explicacao_escala_suspeita_v15.csv").replace(O / "explicacao_escala_suspeita_v16.csv")


if __name__ == "__main__":
    main()
