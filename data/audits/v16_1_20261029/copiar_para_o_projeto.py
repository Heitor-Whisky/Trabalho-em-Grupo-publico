"""Cópia da rodada contábil v16.1 para esta pasta, conferida por sha256.

Executar da raiz, depois de rodar_v16_1.sh: python data/audits/v16_1_20261029/copiar_para_o_projeto.py
PIT, reapresentado, ICPC 09 e registros do staging C:/motor_execucoes/v16_1_20261029, pelo script da v15 (o mesmo recorte das três
rodadas), com a origem e o destino trocados. Saída: copia_para_o_projeto.json. Falha se algum arquivo divergir ou faltar.
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = Path("C:/motor_execucoes/v16_1_20261029")
_spec = importlib.util.spec_from_file_location("copiar_v15", ROOT / "data/audits/v15_20261024/copiar_para_o_projeto.py")
C15 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C15)
C15.SOURCE = C15.C.SOURCE = SOURCE
C15.O = C15.C.O = O

if __name__ == "__main__":
    C15.main()
