"""E9p, passo 2 (a partir do e9l_2_regenerar.py da E9l): regenera um lote das 13 companhias da E9o num estado e numa visão, sobre os insumos da rodada5,
com as configurações de estágio escritas como o preparo escreve (marketdata.live.update._contradicted_zero do commit do estado):
contradicted_zero_comparative_rules = zero_comparativo.replaced_prefixes(regra do commit) e, onde a chave existe, o prefixo da regra somado a
prior_year_balance_zero_comparative_rules.
Estados:
  A  = master 4762f8f: código e regra do worktree wt_e9p_antes, controles A (passo 1a);
  B  = PR 109 3422548: código e regra do worktree wt_e9p_depois, controles B (passo 1b; regras da cópia), chave com MECHANICAL_COMPARATIVE_COPY_;
  Bp = B′: o mesmo que B, mas a chave sem MECHANICAL_COMPARATIVE_COPY_ (a opção "NA sempre"); a chave fica igual à de A.
Uso: python e9p_2_regenerar.py <A|B|Bp> <pit|restated> <controles> <companhias.txt> <lote i> <n lotes> <saida>"""
import json, os, subprocess, sys
from pathlib import Path
import polars as pl
import marketdata
estado, visao, controles, lista, lote, nlotes, saida = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]), Path(sys.argv[7])
assert estado in ("A", "B", "Bp") and visao in ("pit", "restated") and 0 <= lote < nlotes
CODE = Path("C:/motor_execucoes/wt_e9p_antes" if estado == "A" else "C:/motor_execucoes/wt_e9p_depois")
COMMIT = "4762f8f" if estado == "A" else "3422548"
assert Path(marketdata.__file__).resolve().parents[1] == CODE.resolve(), marketdata.__file__
assert subprocess.run(["git", "-C", str(CODE), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.startswith(COMMIT)
assert controles.parent.name == ("controles_A" if estado == "A" else "controles_B"), controles
from marketdata.live import zero_comparativo
from marketdata.services.derived_regeneration import regenerate
from marketdata.utils.paths import project_root, localizar_texto
COPIA = "MECHANICAL_COMPARATIVE_COPY_"
regra = zero_comparativo.settings(CODE)
chave = zero_comparativo.replaced_prefixes(regra)
if estado == "Bp":
    assert COPIA in chave
    chave = [p for p in chave if p != COPIA]
    antes = zero_comparativo.validate(json.loads((Path("C:/motor_execucoes/wt_e9p_antes") / zero_comparativo.RULE).read_text("utf8")))
    assert chave == [antes["prefix"], *antes.get("own_period_also", [])], "a chave de B′ não é a de A"
assert (COPIA in chave) == (estado == "B")
V, proj = Path("C:/motor_execucoes/vivo_rodada5"), project_root()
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
    cfg["account_controls"] = str(controles)
    cfg["contradicted_zero_comparative_rules"] = chave
    if "prior_year_balance_zero_comparative_rules" in cfg and regra["prefix"] not in cfg["prior_year_balance_zero_comparative_rules"]:
        cfg["prior_year_balance_zero_comparative_rules"] = [*cfg["prior_year_balance_zero_comparative_rules"], regra["prefix"]]
    destino = cfgs / Path(st["config"]).name
    destino.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), "utf8")
    st["config"] = str(destino)
rc = cfgs / f"run_{visao}.json"
rc.write_text(json.dumps(run, ensure_ascii=False, indent=1), "utf8")
os.chdir(proj)  # os catálogos guardam caminhos relativos à raiz do projeto
print(estado, visao, len(companhias), "companhias", "chave", chave, flush=True)
regenerate(rc)
