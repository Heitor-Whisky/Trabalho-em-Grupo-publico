"""Configuração da formação v14.1: a formação v14 sobre o painel contábil v14.1 (nenhuma outra mudança).

Executar da raiz, depois do release-panel v14.1: python data/audits/formacao_v14_1_20261019/preparar_formacao_v14_1.py [3|10]
Parte de data/audits/formacao_v14_20261019/formacao_v14.json (ou da variante de limiar de 3 ou 10 pp) e troca só o painel para
data/exports/v14_1_20261019/painel_fundamentos.parquet. Os insumos derivados da v14 (candidatos, série B3 e volumes) são lidos da pasta
da v14, sem cópia. Saídas: formacao_v14_1.json (ou variantes/limiar_<n>pp/formacao.json) e preparar_formacao_v14_1.json.
"""
import json
import os
import sys
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F14 = ROOT / "data/audits/formacao_v14_20261019"
PANEL = ROOT / "data/exports/v14_1_20261019/painel_fundamentos.parquet"


def main():
    pp = int(sys.argv[1]) if len(sys.argv) > 1 else None
    source = F14 / "formacao_v14.json" if pp is None else F14 / "variantes" / f"limiar_{pp}pp" / "formacao.json"
    target = O if pp is None else O / "variantes" / f"limiar_{pp}pp"
    target.mkdir(parents=True, exist_ok=True)
    name = "formacao_v14_1.json" if pp is None else "formacao.json"
    cfg = json.loads(source.read_text("utf8"))
    rel = lambda p: Path(os.path.relpath(p, target)).as_posix()
    resolve = lambda v: rel((source.parent / v).resolve())
    inputs = {k: ([resolve(x) for x in v] if isinstance(v, list) else resolve(v)) for k, v in cfg["inputs"].items()}
    old_panel = (source.parent / cfg["inputs"]["panel"]).resolve()
    inputs["panel"] = rel(PANEL)
    out = {**cfg, "inputs": inputs, "output": "resultado"}
    (target / name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    summary = {"base": {str(source.relative_to(ROOT)): compute_file_sha256(source)},
               "painel": {"de": str(old_panel.relative_to(ROOT)), "para": str(PANEL.relative_to(ROOT)), "sha256": compute_file_sha256(PANEL)},
               "saida": compute_file_sha256(target / name), "code_sha256": compute_file_sha256(Path(__file__))}
    (target / "preparar_formacao_v14_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
