"""Fase 0 da v11: sha256 de tudo o que a v9 e o painel v10g usam ou entregam, antes de qualquer mudança.

Executar da raiz: python data/audits/revisao_v11_20261004/congelar_referencias.py [--conferir]
Sem argumento, grava referencias/referencias_v9.json. Com --conferir, recalcula e compara com o arquivo gravado
(usado no fim da v11 para provar que nada da v9 foi sobrescrito). As partições das rodadas v10g (pit/, restated/,
icpc09/) já têm o sha256 por arquivo em data/audits/v10g_20261003/copia_para_o_projeto.json; aqui entra o sha256
desse registro, mais os manifestos de cada rodada.
"""
import json
import subprocess
import sys
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent / "referencias"
FOLDERS = [  # pastas inteiras (todas as extensões)
    "data/exports/mestrado_didatico_v9_20261003", "data/exports/v10g_20261003", "data/audits/formacao_v9_20261003",
    "data/audits/revisao_v9_20261003", "data/audits/didatico_v9_20261003", "data/research/round14",
    "data/research/precos_yahoo_20261003", "data/research/serie_b3_20261002", "data/research/serie_b3_recuperadas_20261003",
    "data/research/eventos_b3_20261002", "data/research/eventos_b3_recuperadas_20261003", "data/research/cotahist_b3_20261002",
    "data/research/cotahist_b3_recuperadas_20261003", "data/research/cdi_bcb_20261002",
    "data/audits/revisao_exclusoes_v9_20261004", "data/audits/revisao_periodos_v9_20261004",
]
V10G = "data/audits/v10g_20261003"  # só o topo da pasta e os manifestos das rodadas
FILES = ["examples/prepare_didactic_panel_v9.json", "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx",
         "Base_Referencia_B3_CVM_2011_2025.xlsx", "data/research/round5/selection.parquet",
         "data/research/round5/research_policy_v1.json", "data/research/round5/companies_reference.parquet"]
SKIP = {"__pycache__"}


def inventory():
    paths = []
    for folder in FOLDERS:
        paths += [p for p in (ROOT / folder).rglob("*") if p.is_file() and not SKIP & set(p.parts)]
    v10g = ROOT / V10G
    paths += [p for p in v10g.iterdir() if p.is_file()]
    for run in ("pit", "restated", "icpc09"):
        paths += [p for p in (v10g / run).rglob("*.json") if "partitions" not in p.parts]
    paths += [ROOT / f for f in FILES]
    return {str(p.relative_to(ROOT)).replace("\\", "/"): compute_file_sha256(p) for p in sorted(set(paths))}


def main():
    target = O / "referencias_v9.json"
    current = inventory()
    if "--conferir" in sys.argv:
        saved = json.loads(target.read_text("utf8"))["arquivos"]
        changed = sorted(k for k in saved if current.get(k) != saved[k])
        print(json.dumps({"arquivos": len(saved), "alterados_ou_ausentes": changed}, ensure_ascii=False, indent=1))
        raise SystemExit(1 if changed else 0)
    O.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    target.write_text(json.dumps({"commit": commit, "arquivos": current}, ensure_ascii=False, indent=1), encoding="utf8")
    print(len(current), "arquivos congelados; commit", commit)


if __name__ == "__main__":
    main()
