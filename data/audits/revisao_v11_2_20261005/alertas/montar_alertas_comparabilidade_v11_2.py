"""Alertas de comparabilidade por linha da v11.2 (inputs.comparability_alerts da base didática v11.2).

Executar da raiz: python data/audits/revisao_v11_2_20261005/alertas/montar_alertas_comparabilidade_v11_2.py
O mesmo construtor da v11 (data/audits/revisao_v11_20261004/alertas/montar_alertas_comparabilidade.py: E13, E13b e E06, com as
correções dos verificadores), importado sem mudança de regra, sobre o painel da formação v11.2. A formação v11.2 tem o mesmo painel
contábil da v11; só o instrumento e a liquidez mudam (sucessões do E19), então a demonstração de cada linha alertada é a mesma.
Saídas nesta pasta: alertas_comparabilidade_v11_2.csv e resumo_comparabilidade_v11_2.json.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FORMATION = ROOT / "data/audits/formacao_v11_2_20261005/resultado"


def main():
    spec = importlib.util.spec_from_file_location("comparabilidade_v11", ROOT / "data/audits/revisao_v11_20261004/alertas/montar_alertas_comparabilidade.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FORMATIONS = {"v11_2": FORMATION}
    module.O = O
    sys.argv = [sys.argv[0], "v11_2"]
    module.main()


if __name__ == "__main__":
    main()
