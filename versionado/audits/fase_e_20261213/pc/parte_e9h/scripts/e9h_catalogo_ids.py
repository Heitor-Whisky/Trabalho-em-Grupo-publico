"""Grava os canonical_id que já têm regra no catálogo vivo (vintage.release_catalog), para o e9h_rodar.py não carregar o catálogo junto com as
linhas liberadas (os dois juntos passam de 4 GB no PC). Uso: python e9h_catalogo_ids.py <worktree> <saida>"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from marketdata.live import vintage  # noqa: E402
from marketdata.utils.paths import project_root  # noqa: E402
cat = vintage.release_catalog(project_root())
ids = sorted({r["match"].get("canonical_id") for r in cat["rules"]} - {None})
Path(sys.argv[2], "catalogo_ids.json").write_text(json.dumps({"regras": len(cat["rules"]), "canonical_ids": ids}), "utf8")
print(len(cat["rules"]), len(ids))
