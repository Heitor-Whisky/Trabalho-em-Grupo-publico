"""Explicação das linhas de escala suspeita do painel v15.1: a regra da v15 (data/audits/v15_20261024/escala/explicar_escala_v15.py),
herdando as explicações anteriores para a mesma companhia e data quando a linha vem do mesmo documento ou tem o mesmo ativo: primeiro a
da v15 e, para as chaves que a v15 não lista, a da v12 (uma linha pode voltar a ser suspeita quando a mediana da companhia muda: a Revee
volta à mediana da v12 porque a observação de 2025-03 sai da versão 1 do RAD, com o ativo nulo, para a versão 2, com o ativo zero).
Executar da raiz, depois de uma tentativa do release-panel v15.1:
    python data/audits/v15_1_20261026/escala/explicar_escala_v15_1.py
Saídas: explicacao_escala_suspeita_v15_1.csv e explicacoes_herdadas_v15_1.csv (as explicações anteriores consultadas) nesta pasta.
"""
import importlib.util
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("explicar_v15", ROOT / "data/audits/v15_20261024/escala/explicar_escala_v15.py")
E = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(E)
E.O, E.OUT = O, ROOT / "data/exports/v15_1_20261026"
V15 = ROOT / "data/audits/v15_20261024/escala/explicacao_escala_suspeita_v15.csv"
V12 = ROOT / "data/audits/v12_20261016/escala/explicacao_escala_suspeita_v12.csv"
COLS = ["company_id", "reference_date", "observation_document", "assets", "classe_diagnostico", "explicacao", "detalhe"]


def main():
    a = pl.read_csv(V15, infer_schema_length=0).select(COLS)
    b = pl.read_csv(V12, infer_schema_length=0).select(COLS).join(a.select("company_id", "reference_date"), on=["company_id", "reference_date"], how="anti")
    pl.concat([a, b]).write_csv(O / "explicacoes_herdadas_v15_1.csv")
    E.V12 = O / "explicacoes_herdadas_v15_1.csv"
    E.main()
    (O / "explicacao_escala_suspeita_v15.csv").replace(O / "explicacao_escala_suspeita_v15_1.csv")


if __name__ == "__main__":
    main()
