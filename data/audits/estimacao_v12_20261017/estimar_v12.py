"""Estimação da base v12: a de data/audits/estimacao_v11_20261004/estimar.py (mesmos modelos, mesma janela expansiva, mesmas medidas),
importada sem mudança de regra, com os conjuntos, dependentes e amostras da v12.

Executar da raiz: python data/audits/estimacao_v12_20261017/estimar_v12.py data/exports/mestrado_didatico_v12_20261017 data/audits/estimacao_v12_20261017/v12
Mudanças (plano v12, fase 5, item 4):
- conjunto mercado: ampliado + ln do valor de mercado, book-to-market, momento 12-1 e beta CAPM (versões winsorizadas, ln_me sem
  winsorização como ln_assets), nas linhas complete_mercado;
- dependentes: retorno e excesso sobre o Ibovespa (como na v11) e os retornos ajustados por CAPM e por Fama-French 3 (ret_capm_pct_winsor,
  ret_ff3_pct_winsor; nulos quando a janela passa do fim do NEFIN, 03/07/2026, e sem beta);
- amostras: completa, sem as novas da v11 e sem as novas da v12 (efeito do universo novo).
Saídas como as de estimar.py, na pasta de saída.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar", ROOT / "data/audits/estimacao_v11_20261004/estimar.py")
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
MARKET = ["ln_me", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor"]
E.SETS = {**E.SETS, "mercado": E.SETS["ampliado"] + MARKET}
E.DEPENDENT = {**E.DEPENDENT, "capm": "ret_capm_pct_winsor", "ff3": "ret_ff3_pct_winsor"}
E.SAMPLES = {**E.SAMPLES, "sem_novas_v12": "new_v12"}

if __name__ == "__main__":
    E.main()
