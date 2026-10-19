"""Amostra com a maturação da v13 sobre a base v14: separa o efeito da maturação do efeito das outras mudanças na estimação.

Executar da raiz, com MKL_THREADING_LAYER=sequential, depois de estimar_v14.py:
    python data/audits/estimacao_v14_20261019/amostra_maturacao_v13.py data/exports/mestrado_didatico_v14_20261019 data/audits/estimacao_v14_20261019/v14_maturacao_v13
Sem as linhas com prior_eligible_formations < 4 (as mesmas 1.286 que o cenário com_maturacao_4 tira da principal), com a mesma função
de estimação, a grade principal (1%/99%, variante base) e os limites de winsorização da base v14, como as outras amostras por marca.
Saídas: dentro_da_amostra.csv e fora_da_amostra.csv.
"""
import importlib.util
import sys
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v14", ROOT / "data/audits/estimacao_v14_20261019/estimar_v14.py")
V14 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V14)
V = V14.V


def main():
    base_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    b = pd.read_parquet(base_dir / "base_principal.parquet")
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    b["return_known_date"] = pd.to_datetime(b["return_known_date"])
    young = b["prior_eligible_formations"] < 4
    print({"linhas_retiradas": int(young.sum()), "linhas": int((~young).sum())})
    sample = b[~young]
    inside, oos, by_year, preds = [], [], [], []
    for yname, y in V.E.DEPENDENT.items():
        for sname, xs in V.E.SETS.items():
            d = sample[sample[f"complete_{sname}"].astype(bool)]
            V.run(d, y, xs, dict(amostra="maturacao_v13", winsorizacao="1_99", variante="base", dependente=yname, conjunto=sname), inside, oos, by_year, preds)
    frame = lambda rows: pd.concat(rows) if rows and isinstance(rows[0], pd.DataFrame) else pd.DataFrame(rows)
    frame(inside).to_csv(out / "dentro_da_amostra.csv", index=False)
    frame(oos).to_csv(out / "fora_da_amostra.csv", index=False)


if __name__ == "__main__":
    main()
