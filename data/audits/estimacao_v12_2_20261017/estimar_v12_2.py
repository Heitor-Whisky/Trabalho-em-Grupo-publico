"""Estimação da base v12.2: a da v12 (data/audits/estimacao_v12_20261017/estimar_v12.py: mesmos modelos, janela expansiva, medidas,
conjuntos e dependentes), importada sem mudança de regra, com duas amostras a mais:
- sem_sinal_mercado_ajustado: sem as linhas cujo momento ou beta mudou pela propagação das correções de eventos (v12.2);
- sem_capitalizacao_pos_documento: sem as 5 linhas cujo valor de mercado do FF3 inclui evento posterior ao documento da CVM.

Executar da raiz: python data/audits/estimacao_v12_2_20261017/estimar_v12_2.py data/exports/mestrado_didatico_v12_2_20261017 data/audits/estimacao_v12_2_20261017/v12_2
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v12", ROOT / "data/audits/estimacao_v12_20261017/estimar_v12.py")
V12 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V12)
E = V12.E
E.SAMPLES = {**E.SAMPLES, "sem_sinal_mercado_ajustado": "sinal_mercado_ajustado", "sem_capitalizacao_pos_documento": "capitalizacao_pos_documento"}

if __name__ == "__main__":
    E.main()
