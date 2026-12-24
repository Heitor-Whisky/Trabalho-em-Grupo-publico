"""A chave ``debt_by_note`` do dicionário da rodada6 e da configuração da fase F: a conta de "Outras obrigações" que a nota lida mostra ser dívida.

    python versionado/audits/divida_pela_nota_20261224/montar_chave.py [--gravar]

Recebível vendido: de leituras.csv (o que cada nota diz) e contas.csv (o nome da conta em cada companhia). O período vai da primeira à última leitura ``sim`` seguida, sem
outra resposta no meio; a nota de uma DFP vale para os trimestres do mesmo exercício e a de um ITR, só para a data dele. Banco do próprio grupo: de letras_carrefour.csv, o
valor de cada prazo em cada data. Sem ``--gravar``, só mostra."""
import csv
import json
import re
import sys
from itertools import groupby
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DICTIONARY, CONFIG = ROOT / "versionado/live/dicionario_rodada6.json", ROOT / "config/fase_f/rodada6.json"
KEY, AFTER, VERSION = "debt_by_note", "debt_in_other_obligations", "divida_pela_nota_20261224"
SOURCE = ("Decisões do pesquisador, 23/12/2026: 23:30 UTC, cartão \"Somar só com a nota lida\" (recebível vendido em que a companhia ainda responde pelo pagamento), e 23:31 UTC, "
          "cartão \"Somar só o que paga juros\" (banco do próprio grupo); leituras em versionado/audits/divida_pela_nota_20261224")
CARD = r"^operac(ao|oes) +(com|de) +cart(ao|oes) +de +credito$"


def table(name):
    with open(HERE / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def periods(rows):
    """[{company_id, start, end, source}] das leituras ``sim`` seguidas de cada companhia."""
    out = []
    rows = sorted(rows, key=lambda r: (r["company_id"], r["reference_date"]))
    for (company, answer), run in groupby(rows, key=lambda r: (r["company_id"], r["ainda_responde"])):
        run = list(run)
        if answer == "sim":
            documents = dict.fromkeys(f"{r['documento']} {r['id_rad']} v{r['versao']}" for r in (run[0], run[-1]))
            out.append({"company_id": company, "start": min(r["reference_date"][:4] + "-01-01" if r["documento"] == "DFP" else r["reference_date"] for r in run),
                        "end": run[-1]["reference_date"], "source": "leituras.csv: RAD " + " a ".join(documents)})
    return out


def notes():
    names = {r["company_id"]: r["nome"] for r in table("contas.csv")}
    sold = [{**{k: p[k] for k in ("company_id", "start", "end")}, "name": names[p["company_id"]], "source": p["source"]} for p in periods(table("leituras.csv"))]
    bank = [{"company_id": r["company_id"], "start": r["reference_date"], "end": r["reference_date"], "name": CARD,
             "amounts": {t: f"{r[c]}000000" for t, c in (("short", "soma_curto"), ("long", "soma_longo")) if r[c] != "0"},
             "source": f"letras_carrefour.csv: RAD {r['id_rad']} v{r['versao']}"} for r in table("letras_carrefour.csv")]
    return sold + bank


def policy():
    return {"enabled": True, "version": VERSION, "source": SOURCE, "tolerance": "2000", "notes": notes()}


def write_config(value):
    """A configuração da fase F é escrita à mão: troca só a linha da chave e deixa o resto igual."""
    text = CONFIG.read_text("utf-8")
    block = f'   "{KEY}": {json.dumps(value, ensure_ascii=False)},\n'
    text = re.sub(rf'^   "{KEY}": .*\n', "", text, flags=re.M)
    text = re.sub(rf'^(   "{AFTER}": .*\n)', lambda m: m[1] + block, text, count=1, flags=re.M)
    assert json.loads(text)["f3_motor"]["chaves_do_dicionario_novo"][KEY] == value
    CONFIG.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    value = policy()
    for n in value["notes"]:
        print(n["company_id"], n["start"], n["end"], n.get("amounts", ""), n["source"])
    if "--gravar" in sys.argv[1:]:
        dictionary = json.loads(DICTIONARY.read_text("utf-8"))
        dictionary[KEY] = value
        if "divida-pela-nota" not in dictionary["version"]:
            dictionary["version"] += "-divida-pela-nota-20261224"
        DICTIONARY.write_text(json.dumps(dictionary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        write_config(value)
