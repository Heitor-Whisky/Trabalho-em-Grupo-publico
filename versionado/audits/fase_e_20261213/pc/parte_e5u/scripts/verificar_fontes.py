"""E5u: confere, sem rodar a cadeia, que a configuração troca a constante FONTES pela cópia e que o glob do e02 (itr_dfp_arquivados) acha as 10 DFP.
Uso: verificar_fontes.py <repo> <config>"""
import json, os, re, sys
from pathlib import Path
repo, cfg = Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, str(repo))
from marketdata.ff3.config import load
c = load(repo / cfg)
os.environ["MARKETDATA_FF3_CAMINHOS"] = json.dumps(c.caminhos(), ensure_ascii=False)
sys.path.insert(0, str(repo / "marketdata/ff3/etapas"))
import comum
print("FONTES =", comum.FONTES)
print("RAD_LISTA (derivada antes da troca) =", comum.RAD_LISTA)
zips = [p for p in sorted(comum.FONTES.glob("recuperacoes_*/**/docs/*.zip")) if re.match(r"^([A-Z0-9]+)_(\d{4}-\d{2}-\d{2})_(ITR|DFP)_(\d+)\.zip$", p.name)]
novos = [p for p in zips if "recuperacoes_e5u" in str(p)]
print("zips do glob:", len(zips), "| na pasta recuperacoes_e5u:", len(novos))
for p in novos:
    print("  ", p.relative_to(comum.FONTES))
assert str(comum.FONTES).replace("\\", "/") == "C:/motor_execucoes/fontes_e5u_20261220/fontes", "FONTES não foi trocada"
assert len(novos) == 10, "o glob não acha as 10 DFP"
print("ok")
