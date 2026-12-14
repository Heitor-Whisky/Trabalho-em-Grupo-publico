"""E9k (cópia do passo da E9j, código b958e45; só o estado C é refeito, A e B vêm da E9j). E9j, passo 2: regenera as companhias da E9i num estado e numa visão, com o código do 70cc903 (PYTHONPATH no worktree dele), sobre os insumos da rodada5.
Estados: A = controles da rodada5, configurações da rodada5; B = controles refeitos com as regras novas (passo 1), configurações da rodada5;
C = B mais o que update._contradicted_zero grava (contradicted_zero_comparative_rules em todas as configurações de estágio e o prefixo somado a
prior_year_balance_zero_comparative_rules onde a chave existe, M3); Cp = C sem a soma do M3.
As configurações são cópias em <saida>/configs, com os caminhos relativos trocados para onde o arquivo está hoje (marketdata.utils.paths.localizar_texto).
Uso: python e9j_2_regenerar.py <estado> <pit|restated> <controles novos> <companhias separadas por vírgula ou 'e9i'> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
import os
import marketdata
assert Path(marketdata.__file__).resolve().parents[1] == Path(os.environ['E9K_CODIGO']).resolve(), marketdata.__file__  # PYTHONPATH no worktree do código medido (E9k: b958e45)
assert __import__('subprocess').run(['git', '-C', os.environ['E9K_CODIGO'], 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.startswith('b958e45')
from marketdata.services.derived_regeneration import regenerate
from marketdata.utils.paths import project_root, localizar_texto
estado, visao, novos, quais, saida = sys.argv[1], sys.argv[2], Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5])
assert estado in ("A", "B", "C", "Cp") and visao in ("pit", "restated")
V, proj = Path("C:/motor_execucoes/vivo_rodada5"), project_root()
CODE = Path(marketdata.__file__).resolve().parents[1]
PREFIXO = json.loads((CODE / "versionado/live/zero_comparativo.json").read_text("utf8"))["prefix"]
if quais == "e9i":
    linhas = Path(__file__).resolve().parents[2] / "parte_e9i/e9h_linhas.csv"
    companhias = sorted(pl.read_csv(linhas, columns=["company_id"])["company_id"].unique().to_list())
else:
    companhias = quais.split(",")
pasta = saida / f"{estado}_{visao}"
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
    if estado != "A":
        cfg["account_controls"] = str(novos)
    if estado in ("C", "Cp"):
        cfg["contradicted_zero_comparative_rules"] = [PREFIXO]
        if estado == "C" and "prior_year_balance_zero_comparative_rules" in cfg and PREFIXO not in cfg["prior_year_balance_zero_comparative_rules"]:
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
