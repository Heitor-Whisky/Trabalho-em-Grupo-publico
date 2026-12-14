"""E9l, passo 2: regenera um lote das companhias da E9l (passo 1) num estado e numa visão, com o código do master 49c129a (PYTHONPATH no
worktree dele), sobre os insumos da rodada5 e os controles refeitos da E9j/E9k (sha256 19c0a0dc...).
Estados: C = o C da E9k (contradicted_zero_comparative_rules = [MECHANICAL_ZERO_CONTRADICTED_] em todas as configurações de estágio e o
prefixo somado a prior_year_balance_zero_comparative_rules onde a chave existe, M3); D = C com a chave estendida aos prefixos antigos
(MECHANICAL_ZERO_COMPARATIVE_ e MECHANICAL_ZERO_WINDOW_); prior_year_balance_zero_comparative_rules igual ao de C.
Lote: as companhias de companhias_e9l.txt, em ordem, distribuídas em n lotes (a i-ésima vai para o lote i mod n), para ficar abaixo do teto.
Uso: python e9l_2_regenerar.py <C|D> <pit|restated> <controles> <companhias_e9l.txt> <lote i> <n lotes> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
import os
import marketdata
assert Path(marketdata.__file__).resolve().parents[1] == Path(os.environ['E9K_CODIGO']).resolve(), marketdata.__file__  # PYTHONPATH no worktree do código medido (E9k: b958e45)
assert __import__('subprocess').run(['git', '-C', os.environ['E9K_CODIGO'], 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.startswith('49c129a')
from marketdata.services.derived_regeneration import regenerate
from marketdata.utils.paths import project_root, localizar_texto
estado, visao, novos, lista, lote, nlotes, saida = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]), Path(sys.argv[7])
assert estado in ("C", "D") and visao in ("pit", "restated") and 0 <= lote < nlotes
assert __import__("hashlib").sha256(novos.read_bytes()).hexdigest().startswith("19c0a0dc")
ANTIGOS = ["MECHANICAL_ZERO_COMPARATIVE_", "MECHANICAL_ZERO_WINDOW_"]
V, proj = Path("C:/motor_execucoes/vivo_rodada5"), project_root()
CODE = Path(marketdata.__file__).resolve().parents[1]
PREFIXO = json.loads((CODE / "versionado/live/zero_comparativo.json").read_text("utf8"))["prefix"]
companhias = [x for i, x in enumerate(sorted(lista.read_text("utf8").split(","))) if i % nlotes == lote]
pasta = saida / f"{estado}_{visao}_l{lote}"
cfgs = pasta / "configs"
cfgs.mkdir(parents=True, exist_ok=True)
sel = pasta / "selecao.parquet"
pl.DataFrame({"company_id": companhias}).write_parquet(sel)
loc = lambda v: localizar_texto(v, proj) if isinstance(v, str) else v
run = json.loads((V / f"configs/run_{visao}.json").read_text("utf8"))
run = {k: loc(v) for k, v in run.items()}
run["output"], run["selection"], run["workers"] = str(pasta / "regeneracao"), str(sel), 1
run["integration"] = {k: loc(v) for k, v in run["integration"].items()} | {"workers": 1}
for st in run["stages"]:
    st["accounts"] = loc(st["accounts"])
    cfg = json.loads(Path(loc(st["config"])).read_text("utf8"))
    cfg = {k: loc(v) for k, v in cfg.items()}
    cfg["account_controls"] = str(novos)
    if estado in ("C", "D"):
        cfg["contradicted_zero_comparative_rules"] = [PREFIXO] + (ANTIGOS if estado == "D" else [])
        if "prior_year_balance_zero_comparative_rules" in cfg and PREFIXO not in cfg["prior_year_balance_zero_comparative_rules"]:
            cfg["prior_year_balance_zero_comparative_rules"] = [*cfg["prior_year_balance_zero_comparative_rules"], PREFIXO]
    destino = cfgs / Path(st["config"]).name
    destino.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), "utf8")
    st["config"] = str(destino)
rc = cfgs / f"run_{visao}.json"
rc.write_text(json.dumps(run, ensure_ascii=False, indent=1), "utf8")
import os
os.chdir(proj)  # os catálogos guardam caminhos relativos à raiz do projeto
print(estado, visao, len(companhias), "companhias", flush=True)
regenerate(rc)
