"""Impacto do mínimo de observações por companhia na base v11.4: o script da v11.3 (impacto_minimo_20.py, sem mudança de regra) sobre a
base v11.4, com as saídas nesta pasta, e a comparação com as da v11.3 (as linhas são as mesmas, então os números têm de ser iguais).

Executar da raiz: python data/audits/didatico_v11_4_20261016/impacto_minimo_20_v11_4.py
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
V11_3 = ROOT / "data/audits/didatico_v11_3_20261006"
spec = importlib.util.spec_from_file_location("impacto_v11_3", V11_3 / "impacto_minimo_20.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.BASE = ROOT / "data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet"
module.O = HERE


def main():
    module.main()
    same = {name: (HERE / name).read_bytes() == (V11_3 / name).read_bytes() for name in ("impacto_minimo_20.csv", "distribuicao_linhas_por_companhia.csv")}
    a, b = json.loads((V11_3 / "impacto_minimo_20.json").read_text("utf8")), json.loads((HERE / "impacto_minimo_20.json").read_text("utf8"))
    same["impacto_minimo_20.json (sem o caminho da base)"] = {k: v for k, v in a.items() if k != "base"} == {k: v for k, v in b.items() if k != "base"}
    print(json.dumps({"iguais_a_v11_3": same}, ensure_ascii=False))
    if not all(same.values()):
        raise SystemExit("impacto do mínimo de 20 difere da v11.3")


if __name__ == "__main__":
    main()
