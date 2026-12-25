"""Os períodos que as notas lidas cobrem: de notas_caixa.csv para a chave ``cash_from_cash_flow`` (``notes``) do dicionário da rodada6 e da configuração da fase F.

    python versionado/audits/caixa_divida_20261223/montar_notas.py [--gravar]

Um período vai da primeira à última leitura que confirma, sem nenhuma que negue no meio. A nota de uma DFP vale para os trimestres do mesmo exercício; a de um
ITR, só para a data dele. Cada ano do período que tenha linha trocada (caixa_linhas.csv) precisa de ao menos uma leitura que confirme. Data antes da primeira leitura ou depois da última fica sem período, e nela vale o caixa do balanço. O período também se parte quando, entre
duas leituras, há janela de um ano sem nenhuma leitura que confirme (janelas_da_regra.csv: a DFC soma as aplicações e ninguém leu a nota). Sem ``--gravar``, só mostra;
com ``--sem-leitura``, lista as janelas a ler."""
import csv
import json
import re
import sys
from itertools import groupby
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DICTIONARY, CONFIG = ROOT / "versionado/live/dicionario_rodada6.json", ROOT / "config/fase_f/rodada6.json"
KEY, TOLERANCE = "cash_from_cash_flow", "2000"
VERSION = "caixa_pela_dfc_com_nota_20261223"
SOURCE = ("Decisão do pesquisador, 23/12/2026 18:27 UTC, cartão \"Só onde a nota explicativa confirmar\": o caixa passa ao saldo final da DFC quando a diferença "
          "são as aplicações do balanço e a nota as chama de equivalentes de caixa; leituras em versionado/audits/caixa_divida_20261223/notas_caixa.csv")


def readings():
    with open(HERE / "notas_caixa.csv", encoding="utf-8", newline="") as f:
        return sorted(csv.DictReader(f), key=lambda r: (r["company_id"], r["data"]))


def windows():
    """As janelas em que a chave trocaria o caixa se a nota estivesse lida, de todos os documentos (janelas_da_regra.csv, feito por montar_janelas.py)."""
    with open(HERE / "janelas_da_regra.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def unread(rows, lines):
    """{(company_id, data)} das janelas sem leitura própria: nem da data, nem da DFP do mesmo exercício."""
    dates, years = {(r["company_id"], r["data"]) for r in rows}, {(r["company_id"], r["data"][:4]) for r in rows if r["tipo"] == "DFP"}
    return {k for k in ((w["company_id"], w["data"]) for w in lines) if k not in dates and (k[0], k[1][:4]) not in years}


def unread_years(rows, lines):
    """{(company_id, data)} das janelas de um ano sem nenhuma leitura que confirme: são elas que partem o período."""
    read = {(r["company_id"], r["data"][:4]) for r in rows if r["confirma"] == "sim"}
    return {(w["company_id"], w["data"]) for w in lines if (w["company_id"], w["data"][:4]) not in read}


def split_at_unread(run, gaps):
    """As leituras seguidas de uma companhia, partidas onde há janela de ``gaps`` entre uma e a seguinte."""
    parts = [[run[0]]]
    for before, after in zip(run, run[1:]):
        if any(c == after["company_id"] and before["data"] < d < after["data"] for c, d in gaps):
            parts.append([])
        parts[-1].append(after)
    return parts


def periods(rows, gaps=()):
    """[{company_id, start, end, source}] das leituras ``sim`` seguidas de cada companhia, sem atravessar janela de ``gaps`` (``unread_years``)."""
    out = []
    for company, own in groupby(rows, key=lambda r: r["company_id"]):
        for confirmed, run in groupby([r for r in own if r["confirma"] != "ilegivel"], key=lambda r: r["confirma"] == "sim"):
            for run in split_at_unread(list(run), gaps) if confirmed else ():
                first, last = run[0], run[-1]
                documents = list(dict.fromkeys(r["documento"] + " " + r["protocolo"] for r in (first, last)))
                start = min(r["data"][:4] + "-01-01" if r["tipo"] == "DFP" else r["data"] for r in run)
                out.append({"company_id": company, "start": start, "end": last["data"],
                            "source": "notas_caixa.csv: " + " a ".join(documents)})
    return out


def replaced_lines():
    """As linhas da base em que a troca vale (caixa_linhas.csv): a diferença entre a DFC e o balanço é a conta de aplicações, inteira ou por subconta."""
    with open(HERE / "caixa_linhas.csv", encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["classe"] in ("linha inteira", "subconta")]


def years_without_reading(notes, rows, lines):
    """[(company_id, ano)] com linha trocada dentro de um período e nenhuma leitura que confirme naquele ano: a primeira e a última leitura não bastam."""
    read = {(r["company_id"], r["data"][:4]) for r in rows if r["confirma"] == "sim"}
    inside = lambda r: any(n["company_id"] == r["company_id"] and n["start"] <= r["DT_REFER"] <= n["end"] for n in notes)
    return sorted({(r["company_id"], r["DT_REFER"][:4]) for r in lines if inside(r)} - read)


def denied_inside(notes, rows):
    """[(company_id, data)] com leitura que nega dentro de um período: o ITR nega e a DFP do mesmo exercício confirma. Os documentos têm de ser lidos de novo."""
    return sorted({(r["company_id"], r["data"]) for r in rows if r["confirma"] == "nao" for n in notes
                   if n["company_id"] == r["company_id"] and n["start"] <= r["data"] <= n["end"]})


def policy():
    return {"enabled": True, "version": VERSION, "source": SOURCE, "tolerance": TOLERANCE, "notes": periods(readings(), unread_years(readings(), windows()))}


def write_config(value):
    """A configuração da fase F é escrita à mão: troca só a linha da chave (uma nota por linha) e deixa o resto igual."""
    text = CONFIG.read_text("utf-8")
    dumps = lambda v: json.dumps(v, ensure_ascii=False)
    head = dumps({k: v for k, v in value.items() if k != "notes"})[:-1]
    block = f'   "{KEY}": {head}, "notes": [\n' + ",\n".join("    " + dumps(n) for n in value["notes"]) + "]}"
    old = re.search(rf'^   "{KEY}": .*?\]\}}', text, flags=re.M | re.S)
    if old:
        text = text[:old.start()] + block + text[old.end():]
    else:
        text = re.sub(r'^(   "debt_from_children": .*\})$', lambda m: m[1] + ",\n" + block, text, count=1, flags=re.M)
    assert json.loads(text)["f3_motor"]["chaves_do_dicionario_novo"][KEY] == value
    CONFIG.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    value = policy()
    print(len(value["notes"]), "períodos,", len({n["company_id"] for n in value["notes"]}), "companhias")
    missing = years_without_reading(value["notes"], readings(), replaced_lines())
    if missing:
        raise SystemExit(f"anos com linha trocada e sem leitura que confirme: {missing}")
    denied = denied_inside(value["notes"], readings())
    if denied:
        raise SystemExit(f"leitura que nega dentro de um período confirmado: {denied}")
    if "--sem-leitura" in sys.argv[1:]:
        todo = unread(readings(), windows())
        for w in windows():
            if (w["company_id"], w["data"]) in todo:
                print(",".join(w.values()))
    if "--gravar" in sys.argv[1:]:
        dictionary = json.loads(DICTIONARY.read_text("utf-8"))
        dictionary[KEY] = value
        DICTIONARY.write_text(json.dumps(dictionary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        write_config(value)
