"""As janelas em que a chave ``cash_from_cash_flow`` trocaria o caixa se a nota estivesse lida: de todos os ITR e DFP das companhias de notas_caixa.csv para janelas_da_regra.csv.

    python versionado/audits/caixa_divida_20261223/montar_janelas.py PASTA_DOS_ZIPS [--gravar]

PASTA_DOS_ZIPS tem os dfp_cia_aberta_AAAA.zip e itr_cia_aberta_AAAA.zip dos dados abertos da CVM. A conta é a do motor (``notas_vencidas._cash_if_read``): o saldo final da DFC
passa do caixa do balanço, e a diferença são as aplicações financeiras. A lista não depende do que já foi lido, só dos documentos: quem separa a janela lida da não lida é
``montar_notas.py``, que usa a lista para partir os períodos. Refazer quando a CVM publicar balanços novos ou quando entrar companhia em notas_caixa.csv."""
import csv
import io
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from marketdata.live.notas_vencidas import _cash_if_read, load  # noqa: E402

COLUMNS = ("company_id", "data", "documento", "escopo", "aplicacoes_mil")
SCOPE = {"con": "consolidado", "ind": "individual"}
STATEMENT = re.compile(r"_(BPA|DFC_MD|DFC_MI)_(con|ind)_\d{4}\.csv$")
ACCOUNT = re.compile(r"1\.01\.01$|6\.05\.02$|1\.01\.02(\.|$)")


def table(archive, name):
    return csv.DictReader(io.TextIOWrapper(archive.open(name), "latin-1"), delimiter=";")


def windows(path, companies, dictionary):
    """[(company_id, data, documento, escopo, aplicacoes_mil)] de um zip, com as linhas do último exercício e da data do próprio documento."""
    archive, lines = zipfile.ZipFile(path), {}
    header = next(n for n in archive.namelist() if re.fullmatch(r"(dfp|itr)_cia_aberta_\d{4}\.csv", n))
    documents = {(r["CD_CVM"].zfill(6), r["DT_REFER"], r["VERSAO"]): r["ID_DOC"] for r in table(archive, header)}
    for name in archive.namelist():
        found = STATEMENT.search(name)
        for r in table(archive, name) if found else ():
            code, account = r["CD_CVM"].zfill(6), r["CD_CONTA"]
            if "BR_CVM_" + code in companies and r["ORDEM_EXERC"] == "ÚLTIMO" and r["DT_FIM_EXERC"] == r["DT_REFER"] and ACCOUNT.match(account):
                scale = 1000 if r["ESCALA_MOEDA"].startswith("MIL") else 1
                lines.setdefault((code, r["DT_REFER"], r["VERSAO"], found[2]), {})[found[1], account] = {
                    "canonical_id": f"{found[1]} {account}", "statement_type": found[1], "account_code": account, "account_name": r["DS_CONTA"],
                    "analytic_value": float(r["VL_CONTA"]) * scale, "end_date": r["DT_REFER"]}
    out = []
    for (code, date, version, scope), own in lines.items():
        replaced = _cash_if_read("BR_CVM_" + code, date, list(own.values()), dictionary)
        if replaced:
            out.append(("BR_CVM_" + code, date, documents[code, date, version], SCOPE[scope], round(replaced[1] / 1000)))
    return out


def missing(folder, last):
    """Os zips que faltam na pasta: as DFP desde 2010 e os ITR desde 2011, até o ano da última leitura (a DFP desse ano ainda pode não existir)."""
    names = [f"dfp_cia_aberta_{y}.zip" for y in range(2010, last)] + [f"itr_cia_aberta_{y}.zip" for y in range(2011, last + 1)]
    return [n for n in names if not (folder / n).is_file()]


if __name__ == "__main__":
    with open(HERE / "notas_caixa.csv", encoding="utf-8", newline="") as f:
        read = list(csv.DictReader(f))
    companies, last = {r["company_id"] for r in read}, max(int(r["data"][:4]) for r in read)
    absent = missing(Path(sys.argv[1]), last)
    if absent:
        raise SystemExit(f"faltam zips, e a lista sairia incompleta: {absent}")
    paths, dictionary = sorted(Path(sys.argv[1]).glob("*_cia_aberta_20??.zip")), load(ROOT)
    rows = sorted(w for p in paths for w in windows(p, companies, dictionary))
    print(len(paths), "zips,", len(rows), "janelas,", len({r[0] for r in rows}), "companhias")
    if "--gravar" in sys.argv[2:]:
        with open(HERE / "janelas_da_regra.csv", "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([COLUMNS, *rows])
