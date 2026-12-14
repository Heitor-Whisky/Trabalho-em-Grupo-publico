"""Roda o gerador da E9h (versionado/audits/fase_e_20261213/e9h/e9h_regras_zero_comparativo.py) com os dados do projeto (MARKETDATA_ROOT) e a regra
versionado/live/zero_comparativo.json deste worktree, que o projeto ainda não tem (vem do PR 104). Só troca o caminho da regra e lê os ids do catálogo de catalogo_ids.json (e9h_catalogo_ids.py).
Uso: python e9h_rodar.py <worktree> <saida> [<e9g_bloco_todo_zero_restated.csv>]"""
import runpy, sys
from pathlib import Path
wt = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(wt))
from marketdata.live import zero_comparativo as zc  # noqa: E402
zc.RULE = wt / "versionado/live/zero_comparativo.json"
import json  # noqa: E402
from marketdata.live import vintage  # noqa: E402
_ids = json.loads((Path(sys.argv[2]) / "catalogo_ids.json").read_text("utf8"))["canonical_ids"]  # de e9h_catalogo_ids.py, rodado antes
vintage.release_catalog = lambda root: {"rules": [{"match": {"canonical_id": i}} for i in _ids]}
mod = runpy.run_path(str(wt / "versionado/audits/fase_e_20261213/e9h/e9h_regras_zero_comparativo.py"), run_name="e9h")
# 16 lotes passaram de 4 GB no PC (com outra rodada em memória): 64 lotes, mesmo resultado (a junção é por companhia)
mod["main"].__globals__["BUCKETS"] = 64
mod["main"](sys.argv[2:])
