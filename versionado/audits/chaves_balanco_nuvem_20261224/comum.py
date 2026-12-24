"""Estados da prova de cada chave do dicionário sozinha. WT é a árvore do código (com a pasta data/ das cópias da v17); CHAVES, a pasta de trabalho das saídas."""
import glob, json, os, sys
from pathlib import Path
os.environ["PYTHONPATH"] = os.environ["WT"] + os.pathsep + str(Path(__file__).resolve().parent)
WT = Path(os.environ["WT"]); sys.path.insert(0, str(WT)); os.chdir(WT)
from marketdata.utils.paths import localizar
OUT = Path(os.environ["CHAVES"]) / "out"; OUT.mkdir(parents=True, exist_ok=True)
AN = WT / "versionado/audits/v17_20261030"
SUF = {"pit": "", "restated": "_reapresentado"}
KEYS = {"B": "debt_from_children", "C": "cash_from_cash_flow", "D": "debt_in_other_obligations", "S": "supplier_finance", "L": "latest_document_lines"}
ESTADOS = {"A": "", **{k: k for k in KEYS}, "E": "BCD", "F": "BCD", "EL": "BCDL", "FL": "BCDL", "SL": "SL", "G": "BCDSL"}  # F é E sem o corte das linhas (sem_corte.py)
W = "Trabalho em Grupo\\"
def tr(v):
    """O caminho do PC trocado para onde o arquivo está aqui."""
    if not isinstance(v, str) or len(v) > 400: return v
    t = v.split(W)[-1] if W in v else v
    t = t.replace("\\", "/")
    if not t.startswith(("data/", "versionado/")): return v
    p = localizar(t, WT)
    return str(p) if p.exists() else v
def dicionario(estado):
    d = json.loads((WT / "versionado/live/dicionario_rodada6.json").read_text("utf8"))
    for nome in ("disclosed_ebitda_judge", "disclosed_ebitda_last_resort"): d.pop(nome)  # o catálogo do EBITDA divulgado só existe no PC; não toca o balanço
    for k, nome in KEYS.items():
        if k not in ESTADOS[estado]: d.pop(nome, None)
    return d
def liberadas():
    fs = [Path(p) for r in (5, 12, 13, 14, 15, 17, 18, 19) for p in glob.glob(f"{WT}/data/research/round{r}/**/accounting_released/*.parquet", recursive=True)]
    fs += [Path(p) for p in glob.glob(f"{WT}/versionado/research/round16/**/accounting_released/*.parquet", recursive=True)]
    assert len(fs) == 205, len(fs)
    return sorted(fs)
