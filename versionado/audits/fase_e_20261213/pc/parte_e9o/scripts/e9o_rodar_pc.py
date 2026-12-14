"""E9o no PC: roda o gerador do PR 109 (e9n_regras_comparativo_copiado.py, commit 5693caf, já com 64 lotes) sem tocar a pasta do projeto.
A pasta do projeto (MARKETDATA_ROOT) fornece as linhas liberadas (accounting_released em data/ e versionado/) e o catálogo da v17, que é só local;
ela está num commit anterior, sem versionado/live/comparativo_copiado.json. A regra e as regras curadas (versionado/live) são lidas do worktree.
Uso: python e9o_rodar_pc.py <worktree 5693caf> <saida>"""
import json, runpy, subprocess, sys
from pathlib import Path
wt = Path(sys.argv[1])
assert subprocess.run(["git", "-C", str(wt), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.startswith("5693caf"), "worktree fora do 5693caf"
sys.path.insert(0, str(wt))
from marketdata.live import comparativo_copiado as cc, vintage
assert Path(cc.__file__).resolve().is_relative_to(wt.resolve()), cc.__file__
_settings = cc.settings
cc.settings = lambda root: _settings(wt)
def _catalogo(root):
    """O mesmo de vintage.release_catalog, com o catálogo da v17 da pasta do projeto e as regras curadas do worktree."""
    catalog = json.loads((Path(root) / vintage.CATALOG).read_text("utf8"))
    added = json.loads((wt / vintage.LIVE_RULES).read_text("utf8"))["rules"]
    ids = [r["rule_id"] for r in catalog["rules"]] + [r["rule_id"] for r in added]
    assert len(ids) == len(set(ids))
    return catalog | {"rules": catalog["rules"] + added}
vintage.release_catalog = _catalogo
script = wt / "versionado/audits/fase_e_20261213/e9n/e9n_regras_comparativo_copiado.py"
assert "BUCKETS = 64" in script.read_text("utf8")
sys.argv = [str(script), sys.argv[2]]
runpy.run_path(str(script), run_name="__main__")
