"""A chave ``debt_in_other_obligations`` do dicionário da rodada6 e da configuração da fase F, feita de politica.json (os nomes) e excecoes.csv (as linhas de nome errado).

    python versionado/audits/divida_outras_obrigacoes_20261223/montar_chave.py [--gravar]

Sem ``--gravar``, só mostra."""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DICTIONARY, CONFIG = ROOT / "versionado/live/dicionario_rodada6.json", ROOT / "config/fase_f/rodada6.json"
KEY, VERSION = "debt_in_other_obligations", "divida_outras_obrigacoes_20261223"
SOURCE = ("Decisão do pesquisador, 23/12/2026 22:59 UTC, cartão \"Somar, sem partes relacionadas\": o empréstimo, financiamento ou título de dívida que a companhia lançou em "
          "\"Outras obrigações\" soma à dívida do mesmo prazo; medição, notas lidas e exceções em versionado/audits/divida_outras_obrigacoes_20261223")


def policy():
    with open(HERE / "excecoes.csv", encoding="utf-8", newline="") as f:
        denied = [{"company_id": r["company_id"], "start": r["data"], "end": r["data"], "code": r["conta"], "source": f"excecoes.csv: RAD {r['id_rad']} v{r['versao']}, {r['o_que_e']}"}
                  for r in csv.DictReader(f)]
    return {"enabled": True, "version": VERSION, "source": SOURCE, **json.loads((HERE / "politica.json").read_text("utf-8")), "denied": denied}


def write_config(value):
    """A configuração da fase F é escrita à mão: troca só a linha da chave e deixa o resto igual."""
    text = CONFIG.read_text("utf-8")
    block = f'   "{KEY}": {json.dumps(value, ensure_ascii=False)},\n'
    text = re.sub(rf'^   "{KEY}": .*\n', "", text, flags=re.M)
    text = re.sub(r'^(   "debt_from_children": .*\n)', lambda m: m[1] + block, text, count=1, flags=re.M)
    assert json.loads(text)["f3_motor"]["chaves_do_dicionario_novo"][KEY] == value
    CONFIG.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    value = policy()
    print(len(value["words"]), "nomes,", len(value["exclude_words"]), "exclusões,", len(value["denied"]), "exceções")
    if "--gravar" in sys.argv[1:]:
        dictionary = json.loads(DICTIONARY.read_text("utf-8"))
        dictionary[KEY] = value
        if "divida-outras" not in dictionary["version"]:
            dictionary["version"] += "-divida-outras-20261223"
        DICTIONARY.write_text(json.dumps(dictionary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        write_config(value)
