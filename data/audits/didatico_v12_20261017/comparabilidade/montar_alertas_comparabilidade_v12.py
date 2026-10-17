"""Alertas de comparabilidade por linha da v12 (inputs.comparability_alerts da base v12).

Executar da raiz: python data/audits/didatico_v12_20261017/comparabilidade/montar_alertas_comparabilidade_v12.py
O mesmo construtor da v11 (data/audits/revisao_v11_20261004/alertas/montar_alertas_comparabilidade.py: E13, E13b e E06, com as correções
dos verificadores), importado sem mudança de regra, sobre o painel da formação v12 (como a v11.2 fez com a sua formação).
Saídas nesta pasta: alertas_comparabilidade_v12.csv e resumo_comparabilidade_v12.json.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FORMATION = ROOT / "data/audits/formacao_v12_20261017/resultado"


def main():
    spec = importlib.util.spec_from_file_location("comparabilidade_v11", ROOT / "data/audits/revisao_v11_20261004/alertas/montar_alertas_comparabilidade.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FORMATIONS = {"v12": FORMATION}
    module.O = O
    sys.argv = [sys.argv[0], "v12"]
    module.main()


if __name__ == "__main__":
    main()
