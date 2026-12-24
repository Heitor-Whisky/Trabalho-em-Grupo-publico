"""A chave ``supplier_finance`` do dicionário da rodada6 e da configuração da fase F, feita de politica.json (os nomes de conta de risco sacado).

    python versionado/audits/risco_sacado_20261223/montar_chave.py [--gravar]

Sem ``--gravar``, só mostra."""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DICTIONARY, CONFIG = ROOT / "versionado/live/dicionario_rodada6.json", ROOT / "config/fase_f/rodada6.json"
KEY, AFTER, VERSION = "supplier_finance", "debt_in_other_obligations", "risco_sacado_20261223"
SOURCE = ("Decisão do pesquisador, 23/12/2026 23:30 UTC, cartão \"Fora da dívida, em coluna própria\": o risco sacado, em que o banco paga o fornecedor e a companhia paga o banco, "
          "não soma à dívida e vai para supplier_finance_short e supplier_finance_long; medição em versionado/audits/risco_sacado_20261223")


def policy():
    return {"enabled": True, "version": VERSION, "source": SOURCE, **json.loads((HERE / "politica.json").read_text("utf-8"))}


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
    print(len(value["words"]), "nomes,", len(value["exclude_words"]), "exclusões")
    if "--gravar" in sys.argv[1:]:
        dictionary = json.loads(DICTIONARY.read_text("utf-8"))
        dictionary[KEY] = value
        if "risco-sacado" not in dictionary["version"]:
            dictionary["version"] += "-risco-sacado-20261223"
        DICTIONARY.write_text(json.dumps(dictionary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        write_config(value)
