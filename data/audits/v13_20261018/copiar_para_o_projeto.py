"""Cópia da rodada contábil v13 do staging (C:/motor_execucoes/v13_20261018) para esta pasta, conferida por sha256.

Executar da raiz: python data/audits/v13_20261018/copiar_para_o_projeto.py
O mesmo recorte e a mesma conferência da cópia da v12 (data/audits/v12_20261016/copiar_para_o_projeto.py, importado sem mudança de
regra): reintegrado (painéis longo e largo, manifesto e pontos de controle), regeneração (painel largo, configurações e identidade),
lacunas, icpc09/regeneracao inteira e os registros da rodada. Saída: copia_para_o_projeto.json.
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("copiar_v12", ROOT / "data/audits/v12_20261016/copiar_para_o_projeto.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
C.SOURCE, C.O = Path("C:/motor_execucoes/v13_20261018"), O

if __name__ == "__main__":
    C.main()
