"""E9n no PC: roda o gerador do PR 109 (e9n_regras_comparativo_copiado.py, commit 6fec893) sem tocar a pasta do projeto.
A pasta do projeto (MARKETDATA_ROOT) fornece as linhas liberadas (accounting_released em data/ e versionado/); ela está num commit anterior
e não tem versionado/live/comparativo_copiado.json. Por isso a regra e as regras curadas (versionado/live) são lidas do worktree do 6fec893;
o catálogo da v17, que é só local, vem da pasta do projeto.
Com 16 lotes o gerador passou do teto de 4 GB (4,79 GB no lote 5); aqui ele roda com 64 lotes. O lote é um corte por companhia
(hash do company_id), e um bloco nunca cruza companhias, então o número de lotes não muda o resultado.
Uso: python e9n_rodar_pc.py <worktree 6fec893> <saida>"""
import subprocess, sys
from pathlib import Path
wt = Path(sys.argv[1])
assert subprocess.run(["git", "-C", str(wt), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.startswith("6fec893"), "worktree fora do 6fec893"
sys.path.insert(0, str(wt))
from marketdata.live import comparativo_copiado as cc, vintage
assert Path(cc.__file__).resolve().is_relative_to(wt.resolve()), cc.__file__
_settings = cc.settings
cc.settings = lambda root: _settings(wt)
def _catalogo(root):
    """O mesmo de vintage.release_catalog, com o catálogo da v17 (só local, em data/) lido da pasta do projeto e as regras curadas do worktree."""
    import json
    catalog = json.loads((Path(root) / vintage.CATALOG).read_text("utf8"))
    added = json.loads((wt / vintage.LIVE_RULES).read_text("utf8"))["rules"]
    ids = [r["rule_id"] for r in catalog["rules"]] + [r["rule_id"] for r in added]
    assert len(ids) == len(set(ids))
    return catalog | {"rules": catalog["rules"] + added}
vintage.release_catalog = _catalogo
sys.argv = [str(wt / "versionado/audits/fase_e_20261213/e9n/e9n_regras_comparativo_copiado.py"), sys.argv[2]]
fonte = Path(sys.argv[0]).read_text("utf8")
assert fonte.count("BUCKETS = 16\n") == 1
exec(compile(fonte.replace("BUCKETS = 16\n", "BUCKETS = 64\n"), sys.argv[0], "exec"), {"__name__": "__main__", "__file__": sys.argv[0]})
