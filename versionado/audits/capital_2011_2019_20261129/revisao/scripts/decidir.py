"""Verdict of the 36 rows marked ``revisar`` and of Neoenergia at 31/03/2020: writes ../../revisao_36.csv. It corrects nothing.

Run with -I -X utf8 (needs pdftotext): decidir.py <project root> [output csv] [--tudo]. --tudo lists every failed check and writes nothing. It refuses to overwrite its output.
NEIGHBOURS holds the rows of the same companies outside the list (na_lista_36 = false), by the same rule: an act delivered up to the formation also counts.
Rule (audit of 28/11/2026, NEXP3 and SHUL4 precedents): among the documents delivered up to the formation date, the most recent capital position
holds (reference date of the ITR/DFP, capital date of the FRE, date of the corporate act in an IPE). When that document is in thousands, the exact
quantity of another document already delivered is used if it rounds to the same thousands. Market value: shares outstanding of each class times the
price of that class in the capitalization row.

REGRA DA TESOURARIA (escolha do pesquisador de 30/11/2026, "data de posicao", igual para todas as companhias):
  1. vale a ata que informa a posicao numa data;
  2. senao, o documento com a data de posicao mais recente (ITR/DFP: data de referencia; FRE: DataUltimaAlteracao ou UltimaAlteracao da linha de tesouraria);
  3. sem data de posicao no FRE, vale o documento entregue por ultimo.
Sempre so documentos entregues ate a data de formacao. O passo 3 e a leitura explicada ao pesquisador: regra_tesouraria.py mede tambem a outra (o documento com data vence).

Every decision is typed by hand below and checked here; the script stops when a check fails: delivery up to the formation, sha256 of the file, quantity
in the document (composition table, reverse-split table of the FRE or text of the IPE), and the current value against the capitalization."""
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import polars as pl

ARGS, ALL = [a for a in sys.argv if a != "--tudo"], "--tudo" in sys.argv
ROOT = Path(ARGS[1])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import decisoes_vizinhas  # noqa: E402

HERE = Path(__file__).resolve().parents[1]
D, OUT = HERE / "fontes", Path(ARGS[2]) if len(ARGS) > 2 else HERE.parent / "revisao_36.csv"
if OUT.exists():
    raise SystemExit(f"already there: {OUT}")
ERRO, CERTA, SEM = "erro_provado", "base_certa", "sem_prova"
RPMG = "PN de 2013 ainda somada: 150,6 milhoes de PN que nao existem mais em 2016 (sem dividir pelo grupamento de 20 para 1)"
RNEW = "PN com um digito a menos: 873.950 em vez de 8,74 milhoes"


def row(verdict, issued, treasury, docs, why):
    return {"verdict": verdict, "issued": issued, "treasury": treasury, "docs": docs, "why": why}


# (company, formation): issued and treasury shares by class and the documents that prove them. Documents: (kind, id, what it must contain).
# kinds: tabela = composition table, with the values in the document's own unit (issued ON, issued PN, treasury ON, treasury PN; None = not checked);
# grupamento = reverse split in the FRE (before, after); ipe = numbers in the text of the filing; citado = cited, only delivery and hash are checked.
R = {
    ("024392", "2019-06-30"): row(ERRO, {"ON": 671958573}, {}, [("tabela", "82960", (671958573, 0, 0, 0))],
        "o motor leu no FRE 82581 o capital integralizado de 2016 (280 milhoes); o ITR 1T19 traz o capital depois da oferta de 2018"),
    ("015539", "2019-12-31"): row(ERRO, {"ON": 1213797248}, {}, [("tabela", "88731", (1213797, 0, 0, 0)), ("tabela", "88957", (1213797248, 0, 0, 0))],
        "o motor parte de um FRE de 2012 e aplica eventos; havia ITR e FRE de 2019"),
    ("015539", "2020-03-31"): row(ERRO, {"ON": 1213797248}, {}, [("tabela", "91020", (1213797, 0, 0, 0)), ("tabela", "91889", (1213797248, 0, 0, 0))],
        "linha adicional, fora das 36: a mesma quantidade errada da formacao anterior"),
    ("023485", "2016-06-30"): row(ERRO, {"ON": 365100567}, {"ON": 1218150}, [("grupamento", "57869", (1460402269, 365100567)), ("tabela", "57869", (None, None, 1218150, 0)), ("tabela", "55576", (405856814, 0, None, None))],
        "o motor dividiu por 4 so as acoes do aumento (1.054.545.455); faltam as 405.856.814 anteriores, que somam 1.460.402.269 antes do grupamento"),
    ("023485", "2016-09-30"): row(CERTA, {"ON": 365100567}, {"ON": 1085650}, [("tabela", "58734", (365100567, 0, None, None)), ("tabela", "59743", (None, None, 1085650, 0))],
        "o FRE aberto trazia so o aumento. A tesouraria e a do FRE (sem data de posicao), entregue depois do ITR 2T16 (1.213.150): 0,035% do valor"),
    ("023485", "2016-12-31"): row(CERTA, {"ON": 365429943}, {"ON": 1085650}, [("tabela", "60584", (365429943, 0, None, None)), ("tabela", "60812", (None, None, 1085650, 0))],
        "o FRE aberto trazia so o aumento. A tesouraria e a do FRE (sem data de posicao), entregue depois do ITR 3T16 (1.060.650): 0,007% do valor"),
    ("009989", "2016-06-30"): row(ERRO, {"ON": 67692000}, {"ON": 7000}, [("tabela", "56915", (67692, 0, 7, 0))], RPMG),
    ("009989", "2016-09-30"): row(ERRO, {"ON": 67692000}, {"ON": 7000}, [("tabela", "59207", (67692, 0, 7, 0))], RPMG),
    ("009989", "2016-12-31"): row(ERRO, {"ON": 67692000}, {"ON": 7000}, [("tabela", "59207", (67692, 0, 7, 0))], RPMG),
    ("009989", "2017-03-31"): row(ERRO, {"ON": 67692000}, {"ON": 7000}, [("tabela", "61993", (67692, 0, 7, 0))], RPMG),
    ("009989", "2017-06-30"): row(ERRO, {"ON": 67692000}, {"ON": 7000}, [("tabela", "64355", (67692, 0, 7, 0))], RPMG),
    ("009989", "2017-09-30"): row(ERRO, {"ON": 67692000}, {"ON": 7000}, [("tabela", "68342", (67692, 0, 7, 0))], RPMG),
    ("009989", "2018-03-31"): row(ERRO, {"ON": 67692000}, {"ON": 7000}, [("tabela", "72117", (67692, 0, 7, 0))], RPMG),
    ("009989", "2019-03-31"): row(ERRO, {"ON": 67691629}, {"ON": 7000}, [("tabela", "81118", (67691629, 0, 7000, 0))], RPMG),
    ("009989", "2019-06-30"): row(ERRO, {"ON": 67691629}, {"ON": 7000}, [("tabela", "85177", (67692, 0, 7, 0)), ("tabela", "81118", (67691629, 0, 7000, 0))], RPMG),
    ("009989", "2019-09-30"): row(ERRO, {"ON": 67691629}, {"ON": 7000}, [("tabela", "86886", (67692, 0, 7, 0)), ("tabela", "81118", (67691629, 0, 7000, 0))], RPMG),
    ("009989", "2019-12-31"): row(ERRO, {"ON": 67691629}, {"ON": 7349}, [("tabela", "89839", (67691629, 0, 7349, 0))], RPMG),
    ("012319", "2014-09-30"): row(ERRO, {"ON": 18583004, "PNA": 37164696}, {}, [("ipe", "440505", ("18.583.004", "37.164.696")), ("ipe", "440507", ("18.583.004", "37.164.696")), ("tabela", "40446", (None, None, 0, 0))],
        "a curadoria atualizou a ON pela ata, mas manteve a PN de antes do aumento (18.582.348); a propria ata traz as duas"),
    ("012572", "2018-12-31"): row(CERTA, {"ON": 1702799, "PN": 3378399}, {}, [("tabela", "78236", (1703, 3378, 0, 0))], "a usada arredonda para o ITR em milhares; o FRE aberto era de 2013, antes dos grupamentos"),
    ("012572", "2019-03-31"): row(CERTA, {"ON": 1702799, "PN": 3378399}, {}, [("tabela", "81419", (1703, 3378, 0, 0))], "a usada arredonda para a DFP em milhares; o FRE aberto era de 2013, antes dos grupamentos"),
    ("014320", "2016-09-30"): row(ERRO, {"ON": 705260684, "PNA": 547740661, "PNB": 77763}, {"ON": 2526656, "PNA": 23705728},
        [("ipe", "524540", ("705.260.684", "547.740.661", "77.763")), ("ipe", "519259", ("547.740.661", "77.763")), ("tabela", "58302", (None, None, 2526656, 23705728))],
        "o motor leu so as 200 milhoes de ON do aumento; a linha nao tem valor de mercado na base. A tesouraria de PN (sem classe no ITR) foi posta toda em PNA: se parte fosse PNB (no maximo 77.763), o valor mudaria menos de R$ 4 mil"),
    ("019100", "2017-03-31"): row(ERRO, {"ON": 4185596}, {"ON": 68083}, [("tabela", "63283", (4185596, 0, 68083, 0)), ("tabela", "62898", (4185596, 0, 68083, 0))],
        "acoes certas; so a tesouraria difere. A posicao datada mais recente e a do FRE de 06/03/2017 (10/02/2017: 68.083), igual a da DFP 2016; a base usa 13.583. Era base_certa ate a regra da tesouraria de 30/11/2026"),
    ("020346", "2016-06-30"): row(ERRO, {"ON": 64837810}, {"ON": 1202200}, [("tabela", "57822", (64837810, 0, 1202200, 0))], "o FRE v2, entregue em 23/06/2016, ja traz o aumento integralizado; o motor ficou no FRE v1"),
    ("020346", "2016-09-30"): row(ERRO, {"ON": 64837810}, {"ON": 1202200}, [("tabela", "58455", (64838, 0, 1202, 0)), ("tabela", "57822", (64837810, 0, 1202200, 0))], "o FRE v2 e o ITR 2T16 ja trazem o aumento"),
    ("020478", "2019-03-31"): row(ERRO, {"ON": 8066955}, {}, [("tabela", "80200", (8066955, 0, 0, 0)), ("tabela", "81916", (80669, 0, 0, 0))],
        "o motor parte do FRE de 2017, sem o aumento de 2018. O FRE de 18/01/2019 traz o capital depois do grupamento de 10 para 1, a base do preco. A DFP 2018 ainda traz 80.669 mil, antes do grupamento: dividida por 10, da o mesmo"),
    ("020605", "2015-06-30"): row(ERRO, {"ON": 525000000}, {"ON": 133303}, [("ipe", "472842", ("525.000.000",)), ("tabela", "48718", (525000000, 0, 133303, 0))],
        "aumento homologado em 28/05/2015. So pela data dos formularios, valeria o ITR 1T15 (432.269.894): a data do capital no FRE e a da aprovacao, e a ata prova a homologacao"),
    ("020702", "2018-12-31"): row(ERRO, {"ON": 445394921}, {}, [("tabela", "79700", (445394921, 0, 0, 0))], "o motor ficou na posicao de 2016 (3.414.193), antes dos aumentos de capital"),
    ("020702", "2019-03-31"): row(ERRO, {"ON": 463170359}, {}, [("tabela", "81304", (463170359, 0, 0, 0))], "o motor ficou na posicao de 2016 (3.414.193); o capital de 08/03/2019 e posterior a DFP 2018"),
    ("020931", "2016-03-31"): row(ERRO, {"ON": 191993702}, {}, [("tabela", "53924", (191993702, 0, 0, 0))],
        "o motor usou o capital emitido em 22/01/2016 (291.729.758), que os FREs nao dao como integralizado; a DFP 2015, entregue depois, traz o integralizado. O ITR 1T16, posterior, repete o numero"),
    ("021636", "2018-12-31"): row(ERRO, {"ON": 32980524, "PNA": 8739200}, {}, [("ipe", "652483", ("32.980.524", "8.739.200")), ("tabela", "79554", (None, None, 0, 0))], RNEW + "; a ata do grupamento traz as duas classes"),
    ("021636", "2019-03-31"): row(ERRO, {"ON": 32980224, "PNA": 8739500}, {}, [("tabela", "81618", (32980224, 8739500, 0, 0))], RNEW),
    ("021636", "2019-06-30"): row(ERRO, {"ON": 32980224, "PNA": 8739500}, {}, [("tabela", "83455", (32980224, 8739500, 0, 0))], RNEW),
    ("021636", "2019-09-30"): row(ERRO, {"ON": 32980224, "PNA": 8739500}, {}, [("tabela", "86794", (32980224, 8739500, 0, 0))], RNEW),
    ("021636", "2019-12-31"): row(ERRO, {"ON": 32980224, "PNA": 8739500}, {}, [("tabela", "89416", (32980224, 8739500, 0, 0))], RNEW),
    ("022055", "2017-09-30"): row(SEM, {}, {}, [("tabela", "67798", (899597, 0, 0, 0)), ("tabela", "68802", (204085999, 0, 0, 0))],
        "ITR 2T17 (899.597 mil) e FRE entregue depois (204.085.999, capital de 2015) se contradizem, e nenhum documento lido explica o salto. A linha ja esta sem valor de mercado (capitalizacao_restrita) e fica assim"),
    ("022500", "2014-06-30"): row(ERRO, {"ON": 363051086}, {}, [("ipe", "430363", ("363.051.086",)), ("tabela", "39446", (None, None, 0, 0))],
        "aumento homologado em 24/06/2014, um dia depois do ultimo FRE, que ainda trazia 256.384.419"),
    ("007811", "2018-03-31"): row(CERTA, {"ON": 1052038158}, {"ON": 1740000}, [("citado", "72850", ()), ("tabela", "72850", (540261204, 0, 1740000, 0))],
        "o valor corrigido na v17 equivale a 1.052.038.158 acoes: nota 28 da DFP 2017, entregue em 28/03/2018 (prova da curadoria da v17, nao relida). A composicao da mesma DFP e anterior a homologacao (540.261.204); o ITR 1T18, posterior, confirma"),
}
PDGN = "o motor parte do FRE de 2017 (49.192.557), sem o aumento de capital de 15/06/2018"
VIVN = "o motor ficou na posicao de 2016 (3.414.193), antes da conversao de debentures homologada em 27/03/2017"
NEIGHBOURS = {
    ("020478", "2018-09-30"): row(ERRO, {"ON": 80669550}, {}, [("tabela", "77946", (80669550, 0, 0, 0)), ("tabela", "77359", (80669, 0, 0, 0))], PDGN),
    ("020478", "2018-12-31"): row(ERRO, {"ON": 80669550}, {}, [("tabela", "78701", (80669550, 0, 0, 0)), ("tabela", "79383", (80669, 0, 0, 0)), ("ipe", "656645", ("80.669.550", "8.066.955")), ("ipe", "656681", ("14/01/2019",))],
        PDGN + ". O grupamento de 10 para 1 foi aprovado em 12/12/2018, mas as acoes so passaram a ser negociadas grupadas em 14/01/2019: o preco de 28/12/2018 (1,11) e de antes do grupamento, e a quantidade fica na mesma base. Com 8.066.955 e o preco vezes 10, o valor e o mesmo"),
    ("009989", "2020-03-31"): row(ERRO, {"ON": 67691629}, {"ON": 7349}, [("tabela", "89839", (67691629, 0, 7349, 0)), ("tabela", "91517", (None, None, 7349, 0))], RPMG),
    ("021636", "2020-03-31"): row(ERRO, {"ON": 31352518, "PNA": 10367206}, {}, [("ipe", "748234", ("31.352.518", "10.367.206", "41.719.724", "1.051.812", "575.894")), ("tabela", "89416", (32980224, 8739500, 0, 0)), ("tabela", "91897", (None, None, 0, 0))],
        RNEW + ". Alem disso, 1.627.706 ON viraram PN: o comunicado de 25/03/2020 informa o registro da conversao em 24/03/2020 e as quantidades de cada especie, mais recentes que as do ITR 3T19"),
    ("020702", "2017-03-31"): row(ERRO, {"ON": 4298124}, {}, [("ipe", "554506", ("883.938", "4.298.124")), ("tabela", "63824", (4298, 0, 0, 0))], VIVN),
    ("020702", "2017-06-30"): row(ERRO, {"ON": 4298124}, {}, [("ipe", "564146", ("4.298.124",)), ("ipe", "554506", ("4.298.124",)), ("tabela", "65401", (4299, 0, 0, 0))],
        VIVN + ". O ITR 1T17 traz 4.299 mil, 1 mil a mais que o arredondamento da ata (diferenca de menos de 0,03%)"),
    ("020702", "2017-09-30"): row(ERRO, {"ON": 4298124}, {}, [("ipe", "564146", ("4.298.124",)), ("ipe", "554506", ("4.298.124",)), ("tabela", "67894", (4299, 0, 0, 0))],
        VIVN + ". O ITR 2T17 traz 4.299 mil, 1 mil a mais que o arredondamento da ata (diferenca de menos de 0,03%)"),
    ("020702", "2018-03-31"): row(ERRO, {"ON": 4301368}, {}, [("ipe", "600799", ("3.244", "4.301.368")), ("tabela", "72849", (4301, 0, 0, 0))],
        VIVN + ". A ata de 12/03/2018 homologa mais 3.244 acoes; o aumento de ate 599.996.756 aprovado nela ainda nao estava homologado"),
    ("009989", "2015-12-31"): row(ERRO, {"ON": 1353832000}, {"ON": 133000}, [("tabela", "51156", (1353832, 0, 133, 0))],
        "o motor ficou no FRE de 2013 (780.863.314 ON e 150.588.206 PN); o ITR 3T15, em milhares, traz so ON. O preco e de antes do grupamento de 20 para 1 (28/04/2016). O comunicado 492818, de 27/11/2015 (composicao do capital), nao foi obtido: o RAD devolveu uma pagina vazia. A ata de 29/01/2016, posterior, confirma 1.353.832.578"),
    ("009989", "2016-03-31"): row(ERRO, {"ON": 1353832578}, {"ON": 133000}, [("ipe", "499328", ("1.353.832.578", "67.691.629")), ("tabela", "51156", (1353832, 0, 133, 0))],
        "o motor ficou no FRE de 2013, com PN que ja nao existe; a ata de 29/01/2016 traz a quantidade exata. O preco e de antes do grupamento de 20 para 1 (28/04/2016), e a quantidade fica na mesma base"),
    ("014320", "2016-06-30"): row(ERRO, {"ON": 505260684, "PNA": 547740661, "PNB": 77763}, {"ON": 2526656, "PNA": 23705728},
        [("ipe", "520436", ("39.292.918", "1.053.079.108", "505.260.684", "547.740.661", "77.763")), ("ipe", "519259", ("547.740.661", "77.763")), ("tabela", "55231", (505260684, 508525506, 2526656, 23705728))],
        "faltam as 39.292.918 PNA homologadas em 03/06/2016. As 200 milhoes de ON do outro aumento so seriam homologadas em 19/07/2016, depois da formacao. A tesouraria de PN (sem classe no ITR) foi posta toda em PNA, como em 30/09/2016"),
    ("020702", "2016-09-30"): row(CERTA, {"ON": 3414193}, {}, [("tabela", "59353", (3414193, 0, 0, 0)), ("tabela", "59041", (3414, 0, 0, 0))],
        "a base usa 3.414.121,64, fracao do grupamento de 100 para 1; o FRE traz 3.414.193 (diferenca de 0,002%)"),
    ("020702", "2016-12-31"): row(ERRO, {"ON": 3482000}, {}, [("tabela", "61008", (3482, 0, 0, 0))],
        "o motor usa o FRE 59987 (capital de 29/04/2016); o ITR 3T16, entregue depois e com referencia mais recente, traz 3.482 mil"),
    ("020931", "2012-03-31"): row(ERRO, {"ON": 105909718}, {"ON": 1177800}, [("tabela", "15230", (105909718, 0, 1177800, 0)), ("tabela", "13692", (105909718, 0, None, None))],
        "linha vazia que ganha valor: a DFP 2011 traz as acoes e a tesouraria, menor que a do FRE de janeiro (3.323.700). A nota repete 1.177.800 e o relatorio informa a transferencia de acoes da tesouraria no 4T11 para pagar o PUL S.A. A ata do aumento por conversao de debentures (328553) so foi entregue em 03/04/2012, depois da formacao"),
}
FRACTION = {("020702", "2016-09-30"): 1e-4,  # here the engine keeps the fraction of the reverse split
            ("023485", "2016-09-30"): 1e-3, ("023485", "2016-12-31"): 1e-3}  # only the treasury differs, below 0.1% of the value (treasury rule of 30/11/2026)
NEW = decisoes_vizinhas.ROWS  # other kinds: aberto = open-data statement (issued ON, PN, treasury, in units); lido = image-only act read on screen; indice = row of the CVM index (year, delivery, subject)
if set(NEW) & (set(R) | set(NEIGHBOURS)):
    raise SystemExit("row decided twice")
if set(R) & set(NEIGHBOURS):
    raise SystemExit(f"row decided twice: {set(R) & set(NEIGHBOURS)}")
BY_ID = {f["sequencia"]: f for f in json.loads((D / "fontes.json").read_text("utf8"))}
IPE = {f["protocolo"]: f for f in json.loads((D / "fontes_ipe.json").read_text("utf8"))["documentos"]}
with (HERE / "composicao_documentos.csv").open(encoding="utf8") as stream:
    TABLE = {r["sequencia"]: r for r in csv.DictReader(stream)}


def stop(key, message):
    raise SystemExit(f"{key}: {message}")


def reverse_splits(path):
    outer = zipfile.ZipFile(path)
    inner = zipfile.ZipFile(io.BytesIO(outer.read(next(n for n in outer.namelist() if n.lower().endswith(".fre")))))
    raw = inner.read("DesdobramentoGrupamentoBonificacao.xml").decode("utf-8-sig", "replace")
    root = ET.fromstring(re.sub(r"^<\?xml[^>]*\?>", "", raw))
    return {tuple(int(e.findtext(f".//{tag}") or 0) for tag in ("QuantidadeTotalAcaoAntesAprovacao", "QuantidadeTotalAcaoDepoisAprovacao")) for e in root}


def check(key, kind, number, expected):
    if kind in ("aberto", "indice"):
        return official(key, kind, number, expected)
    source = IPE[number] if kind in ("ipe", "lido") else BY_ID[number]
    path = D / source["arquivo"]
    if source["company_id"][-6:] != key[0]:
        stop(key, f"{number} is of another company")
    if source["entrega"][:10] > key[1]:
        stop(key, f"{number} delivered after the formation: {source['entrega']}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
        stop(key, f"sha256 of {number} changed")
    if kind == "tabela":
        t = TABLE[number]
        issued = ("q_ON_capital_social", "q_PN_capital_social") if t["tipo_documento"] == "FRE" else ("q_ON_integralizado", "q_PN_integralizado")
        for column, value in zip((*issued, "q_ON_tesouraria", "q_PN_tesouraria"), expected):
            if value is not None and t[column] != str(value):
                stop(key, f"{number} {column}: {t[column]!r}, expected {value}")
    elif kind == "grupamento":
        if expected not in reverse_splits(path):
            stop(key, f"{number}: reverse split {expected} not found")
    elif kind == "ipe":
        body = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(path), "-"], capture_output=True, check=True).stdout.decode("utf8")
        for text in expected:
            if not re.search(rf"(?<![\d.]){re.escape(text)}(?![\d]|\.\d)", body):
                stop(key, f"{number}: {text} not in the text")
    elif kind not in ("citado", "lido"):
        stop(key, f"unknown kind {kind}")
    return source, f"{'IPE' if kind in ('ipe', 'lido') else source['tipo_documento']} {number}{' (imagem, lida na tela)' if kind == 'lido' else ''}", source["sha256"]


def official(key, kind, number, expected):
    if kind == "aberto":
        with (HERE / "triagem_vizinhas.csv").open(encoding="utf8") as stream:
            t = next((r for r in csv.DictReader(stream) if r["company_id"][-6:] == key[0] and r["f"] == key[1]), None)
        if not t or t["s0"] != number or tuple(float(t[k] or 0) for k in ("s0_ON", "s0_PN", "s0_tes")) != tuple(map(float, expected)):
            stop(key, f"{number}: open-data composition differs")
        form, delivered = "dfp" if t["s0_ref"][5:7] == "12" else "itr", t["s0_ent"]
        path = ROOT / f"data/raw/safras/20261124/{form}/{form}_cia_aberta_{t['s0_ref'][:4]}.zip"
        label = f"{form.upper()} {number} (dados abertos)"
    else:
        year, delivered, subject = expected
        path = D / "IPE" / f"ipe_cia_aberta_{year}.zip"
        with zipfile.ZipFile(path) as z, z.open(z.namelist()[0]) as stream:
            found = [r for r in csv.DictReader(io.TextIOWrapper(stream, "latin1"), delimiter=";", quoting=csv.QUOTE_NONE)
                     if r["Codigo_CVM"].zfill(6) == key[0] and re.search(rf"numProtocolo={number}\b", r["Link_Download"])]
        if len(found) != 1 or found[0]["Data_Entrega"][:10] != delivered or subject not in found[0]["Assunto"]:
            stop(key, f"{number}: index row differs")
        label = f"IPE {number} (so o registro no indice da CVM)"
    if delivered[:10] > key[1]:
        stop(key, f"{number} delivered after the formation")
    return {"entrega": delivered}, label, hashlib.sha256(path.read_bytes()).hexdigest()


def rounded(issued, docs):
    """A document in thousands and the exact quantity of another one must agree: the exact one rounds to the thousands, within one unit."""
    for kind, number, expected in docs:
        if kind == "tabela" and TABLE[number]["escala"] == "MIL":
            for side, value in zip((("ON",), ("PN", "PNA", "PNB")), expected[:2]):
                total = sum(issued.get(c, 0) for c in side)
                if value is not None and abs(total / 1000 - value) > 1:
                    return False
    return True


review = set(pl.read_csv(HERE.parent / "acima_15pct.csv", infer_schema_length=None).filter("revisar").select("company_id", "formacao").rows())
review = {(c[-6:], f) for c, f in review}
extra = {("015539", "2020-03-31")}
if set(R) != review | extra or len(review) != 36:
    raise SystemExit(f"rows differ: {set(R) ^ (review | extra)}")
capitalization = pl.read_parquet(ROOT / "data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet").filter(pl.col("finalidade") == "mensal")
base = pl.read_parquet(ROOT / "data/live/bases/viva_20261125_auditoria/base_principal.parquet", columns=["company_id", "formation_date", "name", "ln_me", "complete_mercado"])
base = {(c[-6:], str(f)[:10]): (n, v, m) for c, f, n, v, m in base.rows()}
CLASSES = ["ON", "PN", "PNA", "PNB"]
out = []
failures = []


def decide(key, d):
    now = capitalization.filter((pl.col("company_id") == f"BR_CVM_{key[0]}") & (pl.col("ano_mes") == key[1][:7])).to_dicts()
    if len(now) != 1:
        stop(key, f"{len(now)} capitalization rows")
    now = now[0]
    name, ln_me, market = base[key]
    before = now["me_documental"]
    if (before is None) != (ln_me is None):
        stop(key, "value in only one of the capitalization and the base")
    evidence = [check(key, *doc) for doc in d["docs"]]
    if d["verdict"] != SEM and key not in {("020478", "2019-03-31"), ("007811", "2018-03-31")} and not rounded(d["issued"], d["docs"]):
        stop(key, "the exact quantity does not round to the document in thousands")
    if key == ("020478", "2019-03-31") and abs(d["issued"]["ON"] * 10 / 1000 - 80669) > 1:
        stop(key, "the DFP before the reverse split does not match")
    outstanding = {c: q - d["treasury"].get(c, 0) for c, q in d["issued"].items()}
    computed = None
    if d["issued"]:
        prices = {c: now[f"p_{c}"] for c in outstanding}
        if key in NEW and now["classe_sem_preco_valida"]:  # same rule as the base: the price of the most traded paper
            prices = {c: now["preco_mais_liquida"] if p is None else p for c, p in prices.items()}
        if key in NEW and before is None and all(p is None for p in prices.values()):
            prices = None
        elif any(p is None for p in prices.values()):
            stop(key, f"class without a price: {prices}")
        computed = sum(q * prices[c] for c, q in outstanding.items()) if prices else None
    if d["verdict"] == CERTA and abs(computed / before - 1) > (1e-3 if key in NEW else FRACTION.get(key, 1e-6)):
        stop(key, f"base said to be right, but the value differs: {computed} and {before}")
    if d["verdict"] == ERRO and before and abs(computed / before - 1) < (1e-3 if key in NEW else 0.01):
        stop(key, "error said to be proven, but the value hardly changes")
    after = {ERRO: computed, CERTA: before, SEM: None}[d["verdict"]]
    item = {"company_id": f"BR_CVM_{key[0]}", "nome": name, "formacao": key[1], "na_lista_36": key in review, "veredito": d["verdict"], "complete_mercado": market,
            "documento_do_motor": f"{now['tipo_doc_ON']} {now['doc_ON']}"}
    for c in CLASSES:
        item[f"usada_em_circulacao_{c}"] = now[f"q_{c}"]
    for c in CLASSES:
        item[f"certa_emitidas_{c}"] = d["issued"].get(c)
        item[f"certa_tesouraria_{c}"] = d["treasury"].get(c, 0) if c in d["issued"] else None
        item[f"certa_em_circulacao_{c}"] = outstanding.get(c)
        item[f"preco_{c}"] = now[f"p_{c}"] if c in d["issued"] else None
    item |= {"valor_de_mercado_antes": before, "valor_de_mercado_depois": after, "depois_sobre_antes": after / before if before and after else None,
             "documentos": " | ".join(f"{label} (entregue em {s['entrega']})" for s, label, _ in dict.fromkeys((json.dumps(s), l, h) for s, l, h in evidence) for s in [json.loads(s)]),
             "sha256": " | ".join(dict.fromkeys(h for _, _, h in evidence)), "motivo": d["why"]}
    out.append(item)


for key, d in sorted((R | NEIGHBOURS | NEW).items()):
    try:
        decide(key, d)
    except SystemExit as exc:
        if not ALL:
            raise
        failures.append(str(exc))
if ALL:
    print("rows", len(R) + len(NEIGHBOURS) + len(NEW), "| new", len(NEW), "| failed", len(failures))
    print("\n".join(failures))
    sys.exit(2 if failures else 0)
frame = pl.DataFrame(out, infer_schema_length=None)
frame.write_csv(OUT)
listed = frame.filter("na_lista_36")
print("rows", frame.height, "| in the list", listed.height, "|", listed.group_by("veredito").agg(pl.len(), pl.col("company_id").n_unique()).sort("veredito").rows())
for r in frame.select("nome", "formacao", "veredito", "valor_de_mercado_antes", "valor_de_mercado_depois", "depois_sobre_antes", "complete_mercado", "documentos").rows():
    print(f"{r[0][:28]:28} {r[1]} {r[2]:13} {'-' if r[3] is None else round(r[3] / 1e6, 1):>9} -> {'-' if r[4] is None else round(r[4] / 1e6, 1):>9} x{'-' if r[5] is None else round(r[5], 4)} mercado={r[6]} {r[7][:150]}")
