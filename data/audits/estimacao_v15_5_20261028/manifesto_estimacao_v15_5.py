"""Manifesto da estimação v15.5: o sha256 de cada saída da grade (v15_5), da comparação nas mesmas observações (v15_5_mesma_amostra) e
das análises (analises_v15_5), e os da base e do código que as produziram.

Executar da raiz, depois da estimação (e de novo depois das análises): python data/audits/estimacao_v15_5_20261028/manifesto_estimacao_v15_5.py
Desde a v15.5 (decisão do pesquisador de 28/10/2026) os previsoes*.parquet (60 a 80 MB, regeneráveis pela estimação) não entram no git:
ficam só na máquina, com o sha256 aqui, e o selo os confere quando existem. A planilha e as comparações leem os CSV, não as previsões; as
análises fora da amostra (analises_v15_5.py) leem previsoes.parquet.
Saída: manifesto_estimacao_v15_5.json nesta pasta.
"""
import json
from pathlib import Path

from marketdata.utils.files import compute_file_sha256, compute_text_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "data/exports/mestrado_didatico_v15_5_20261028/base_principal.parquet"
FOLDERS = ["v15_5", "v15_5_mesma_amostra", "analises_v15_5"]
CODE = ["estimar_v15_5.py", "analises_v15_5.py"]
NOT_IN_GIT = ("previsoes",)


def main():
    outputs = {}
    for folder in FOLDERS:
        for p in sorted((O / folder).rglob("*")) if (O / folder).exists() else []:
            if p.is_file():
                outputs[p.relative_to(O).as_posix()] = compute_file_sha256(p)
    res = {"base": {BASE.relative_to(ROOT).as_posix(): compute_file_sha256(BASE)},
           "codigo_sha256_lf": {c: compute_text_sha256(O / c) for c in CODE},
           "saidas": outputs,
           "fora_do_git": sorted(k for k in outputs if Path(k).name.startswith(NOT_IN_GIT)),
           "nota": "previsoes*.parquet fora do git desde a v15.5; o sha256 fica aqui e o selo confere o arquivo quando ele existe."}
    (O / "manifesto_estimacao_v15_5.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"saidas": len(outputs), "fora_do_git": res["fora_do_git"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
