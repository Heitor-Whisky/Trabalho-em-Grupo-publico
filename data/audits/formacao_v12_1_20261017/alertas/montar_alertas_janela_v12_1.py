"""Alertas por janela de retorno da v12.1 (inputs.window_alerts da base v12.1), pelo montador da v12 sem mudança de regra.

Executar da raiz, depois da formação v12.1 e do teste de provento (pendencias/provento_repetido_v12_1):
    python data/audits/formacao_v12_1_20261017/alertas/montar_alertas_janela_v12_1.py
Importa data/audits/formacao_v12_20261017/alertas/montar_alertas_janela_v12.py (marketdata/services/return_crosscheck.py, mesmas
anteriores: os alertas da v11.2) e troca só os insumos: a formação v12.1 (resultado/), as correções v12.1 (o tipo da Contax), as séries
B3 com a construção v12.1 (ALLL3 e SNSL3M) e os testes de provento com o da v12.1. As saídas ganham o sufixo _v12_1 nesta pasta:
alertas_janela_v12_1.parquet, janelas_refeitas_v12_1.csv, janelas_para_revisao_v12_1.csv, janelas_testadas_provento_v12_1.parquet e
resumo_v12_1.json.
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F = O.parent
spec = importlib.util.spec_from_file_location("alertas_v12", ROOT / "data/audits/formacao_v12_20261017/alertas/montar_alertas_janela_v12.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
OUTPUTS = ["alertas_janela", "janelas_refeitas", "janelas_para_revisao", "janelas_testadas_provento", "resumo"]


def main():
    M.O = O
    M.FORMATION = F / "resultado"
    M.CORRECTIONS = F / "correcoes_retorno_v12_1.parquet"
    M.SERIES = M.SERIES + [ROOT / "data/research/serie_b3_v12_1_20261017/series_b3.parquet"]
    M.TESTS = M.TESTS + [F / "pendencias/provento_repetido_v12_1/resultado_teste_v12_1.parquet"]
    M.__file__ = str(Path(__file__))  # code sha256 of the summary: this wrapper
    M.main()
    for name in OUTPUTS:
        for ext in (".parquet", ".csv", ".json"):
            p = O / f"{name}_v12{ext}"
            if p.exists():
                p.replace(O / f"{name}_v12_1{ext}")


if __name__ == "__main__":
    main()
