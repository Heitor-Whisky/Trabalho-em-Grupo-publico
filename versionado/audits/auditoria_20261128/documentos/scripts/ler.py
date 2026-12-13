"""Reads the share counts of every document of fontes/fontes.json into composicao_documentos.csv, one row per document and version.
Run with -I -X utf8. Only reads the stored packages; quantities stay in the document's own unit (column escala) and an absent value stays empty.

Layouts, recognised by content: ITR/DFP inside .itr/.dfp (ComposicaoCapitalSocial...xml) or one XML (<ComposicaoCapital>); FRE inside .fre
(CapitalSocial.xml, ControleAcionario.xml) or one XML (<InformacoesCapitalSocial>, <PosicaoAcionaria>).
FRE rule, the same for every company: among the paid-in capital entries (integralizado), the one with the latest authorization date; with no
paid-in entry, the latest issued one (emitido). All entries go to observacao. The FRE's treasury comes from the issuer's own shareholder-table
row (AcoesTesouraria with no parent shareholder). IPE rows carry no column: the quoted sentences come from fontes/ipe_frases.json (frases_ipe.py)."""
import csv
import io
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "fontes"
QUANTITIES = ["q_ON_integralizado", "q_PN_integralizado", "q_ON_tesouraria", "q_PN_tesouraria", "q_ON_capital_social", "q_PN_capital_social"]
COLUMNS = ["caso", "company_id", "tipo_documento", "sequencia", "versao", "referencia", "entrega", "ativo", "escala", *QUANTITIES,
           "data_autorizacao_capital", "sha256", "arquivo", "observacao"]
SCALE = {"1": "UNIDADE", "2": "MIL"}
CAPITAL = {"1": "emitido", "2": "subscrito", "3": "integralizado", "4": "autorizado"}
NAMES = {"capital emitido": "emitido", "capital subscrito": "subscrito", "capital integralizado": "integralizado", "capital autorizado": "autorizado"}


def xml(content):
    """Some packages declare UTF-8 and store Windows-1252; the quantities are ASCII and read the same in both. Control characters that
    XML 1.0 forbids are removed."""
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        decoded = content.decode("cp1252", errors="replace")
    decoded = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]|&#(?:x0*(?:[0-8bcef]|1[0-9a-f])|0*(?:[0-8]|1[124-9]|2[0-9]|3[01]));", "", decoded, flags=re.I)
    return ET.fromstring(re.sub(r"^<\?xml[^>]*\?>", "", decoded))


def text(node, path):
    return (node.findtext(path) or "").strip() if node is not None else ""


def number(raw):
    """Integer of '1.437.644.362', '857928119', '000' or '128308500,000'; None when empty. A non-zero fraction stops the script."""
    if not raw:
        return None
    whole, _, fraction = raw.replace(".", "").partition(",") if "," in raw or raw.count(".") != 1 or re.fullmatch(r"\d{1,3}\.\d{3}", raw) else raw.partition(".")
    if fraction.strip("0"):
        raise ValueError(f"quantidade com fração: {raw}")
    return int(whole)


def day(raw):
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[:10], fmt).date().isoformat() if raw and not raw.startswith("0001") else ""
        except ValueError:
            pass
    raise ValueError(f"data desconhecida: {raw}")


def statement(outer):
    inner = [n for n in outer.namelist() if n.lower().endswith((".itr", ".dfp"))]
    if inner:
        z = zipfile.ZipFile(io.BytesIO(outer.read(inner[0])))
        form = next((n for n in outer.namelist() if n.startswith("FormularioDemonstracaoFinanceira")), None)
        form = xml(outer.read(form)) if form else xml(z.read(next(n for n in z.namelist() if n.startswith("FormularioDemonstracaoFinanceira"))))
        scale = next((e.text.strip() for e in form.iter("CodigoEscalaQuantidade") if e.text), "")
        doc = xml(z.read("Documento.xml"))
        head = {"cvm": inner[0][:6], "referencia": day(text(doc, ".//DataReferenciaDocumento")), "versao": text(doc, ".//NumeroVersaoDocumento")}
        comp = [n for n in z.namelist() if n.startswith("ComposicaoCapital")]
        found = {}
        for n in comp:
            for e in xml(z.read(n)).iter():
                if e.tag.startswith("QuantidadeAcao") and (e.text or "").strip():
                    if e.tag in found and found[e.tag] != e.text.strip():
                        raise ValueError(f"{n}: dois valores para {e.tag}")
                    found[e.tag] = e.text.strip()
        key = {"q_ON_integralizado": "QuantidadeAcaoOrdinariaCapitalIntegralizado", "q_PN_integralizado": "QuantidadeAcaoPreferencialCapitalIntegralizado",
               "q_ON_tesouraria": "QuantidadeAcaoOrdinariaTesouraria", "q_PN_tesouraria": "QuantidadeAcaoPreferencialTesouraria"}
        values = {k: number(found.get(t, "")) for k, t in key.items()}
        note = "layout ENET (.itr/.dfp)"
    else:
        name = next(n for n in outer.namelist() if re.search(r"(ITR|DFP)\d\d-\d\d-\d{4}v\d+\.xml$", n))
        root = xml(outer.read(name))
        node = root.find("DadosITR") if root.find("DadosITR") is not None else root.find("DadosDFP")
        scale = text(node, "EscalaQtdAcoes")
        head = {"cvm": text(root, "DadosEmpresa/CodigoCvm").zfill(6), "referencia": day(re.search(r"(\d\d-\d\d-\d{4})v", name).group(1).replace("-", "/")),
                "versao": text(root, "Documento/VersaoDocumento") or re.search(r"v(\d+)\.xml", name).group(1)}
        comp = node.find(".//ComposicaoCapital")
        values = {"q_ON_integralizado": number(text(comp, "CaptalIntegralizado/Ordinarias")), "q_PN_integralizado": number(text(comp, "CaptalIntegralizado/Preferenciais")),
                  "q_ON_tesouraria": number(text(comp, "Tesouraria/Ordinarias")), "q_PN_tesouraria": number(text(comp, "Tesouraria/Preferenciais"))}
        note = "layout XML único"
    return head, SCALE.get(scale, f"codigo {scale}" if scale else ""), values, "", [note]


def reference_form(outer):
    inner = [n for n in outer.namelist() if n.lower().endswith(".fre")]
    entries, treasury, classes = [], [], []
    if inner:
        z = zipfile.ZipFile(io.BytesIO(outer.read(inner[0])))
        doc = xml(z.read("Documento.xml"))
        head = {"cvm": inner[0][:6], "referencia": day(text(doc, ".//DataReferenciaDocumento")), "versao": text(doc, ".//NumeroVersaoDocumento")}
        for c in xml(z.read("CapitalSocial.xml")).findall("CapitalSocial"):
            entries.append((CAPITAL.get(text(c, "CodigoTipoCapital"), text(c, "CodigoTipoCapital")), day(text(c, "DataAutorizacaoCapital")),
                            number(text(c, "QuantidadeAcoesOrdinarias")), number(text(c, "QuantidadeAcoesPreferenciais"))))
            classes += [(text(x, "CodigoClasseAprf"), text(x, "QuantidadeAcoes")) for x in c.findall(".//CapitalSocialPorClasse")]
        if "ControleAcionario.xml" in z.namelist():
            for a in xml(z.read("ControleAcionario.xml")):
                if text(a, "TipoRegistro") == "AcoesTesouraria":
                    treasury.append((number(text(a, "QuantidadeAcoesOrdinarias")), number(text(a, "QuantidadeAcoesPreferenciais"))))
        note = "layout ENET (.fre)"
    else:
        name = next(n for n in outer.namelist() if re.search(r"FRE.*v\d+\.xml$", n))
        root = xml(outer.read(name))
        head = {"cvm": text(root, "DadosEmpresa/CodigoCvm").zfill(6), "referencia": day(re.search(r"(\d\d-\d\d-\d{4})v", name).group(1).replace("-", "/")),
                "versao": re.search(r"v(\d+)\.xml", name).group(1)}
        for c in root.iter("InformacoesCapitalSocial"):
            for e in c:
                kind = text(e, "TipoCapital")
                entries.append((NAMES.get(kind.lower(), kind), day(text(e, "DataAutorizacao")), number(text(e, "QtdAcoesOrdinarias")), number(text(e, "QtdAcoesPreferenciais"))))
                classes += [tuple((x.text or "").strip() for x in p if (x.text or "").strip()) for p in e.iter() if p.tag.lower().endswith("classe") or "ClasseAco" in p.tag]
        for p in root.iter("PosicaoAcionaria"):
            if text(p, "Acionista/TipoPessoaAcionista") == "AcoesTesouraria" and text(p, "NumeroIdentificadorAcionistaPai") in ("", "0"):
                treasury.append((number(text(p, "DetalhamentoAcoes/QtdAcoesOrdinaria")), number(text(p, "DetalhamentoAcoes/QtdAcoesPreferenciais"))))
        note = "layout XML único"
    notes = [note, "quadros de capital: " + "; ".join(f"{k} {d} ON {on} PN {pn}" for k, d, on, pn in entries)]
    if classes:
        notes.append("classes de PN (código do formulário, quantidade): " + "; ".join(dict.fromkeys(" = ".join(c) for c in classes if c)))
    values, date = dict.fromkeys(QUANTITIES), ""
    pool = [e for e in entries if e[0] == "integralizado"] or [e for e in entries if e[0] == "emitido"]
    if pool:
        kind, date, on, pn = max(pool, key=lambda e: e[1])
        if len({(e[2], e[3]) for e in pool if e[1] == date}) > 1:
            notes.append("mais de um quadro com a mesma data e quantidades diferentes")
        values["q_ON_capital_social"], values["q_PN_capital_social"] = on, pn
        notes.append(f"quadro usado: {kind}")
    else:
        notes.append("sem quadro de capital emitido ou integralizado: quantidade vazia")
    if len(treasury) == 1:
        values["q_ON_tesouraria"], values["q_PN_tesouraria"] = treasury[0]
        notes.append("tesouraria: linha AcoesTesouraria do emissor na posição acionária")
    else:
        notes.append(f"{len(treasury)} linhas de tesouraria do emissor na posição acionária: tesouraria vazia")
    notes.append("FRE não tem a composição do ITR/DFP: integralizado vazio")
    return head, "UNIDADE (o FRE não declara escala)", values, date, notes


def main():
    phrases_path = D / "ipe_frases.json"
    phrases = json.loads(phrases_path.read_text("utf8")) if phrases_path.exists() else {}
    rows, problems = [], []
    for f in json.loads((D / "fontes.json").read_text("utf8")):
        if f["caso"] == "IPE_INDICE":
            continue
        row = {c: f.get(c, "") for c in COLUMNS}
        path = D / f["arquivo"]
        if f["tipo_documento"] == "IPE":
            row["observacao"] = f["descricao"] + ". " + phrases.get(str(f["sequencia"]), "SEM LEITURA")
            rows.append(row)
            continue
        try:
            outer = zipfile.ZipFile(path)
            head, scale, values, date, notes = (reference_form if f["tipo_documento"] == "FRE" else statement)(outer)
            if head["cvm"] != f["company_id"][-6:] or int(head["versao"]) != int(f["versao"]) or (f["tipo_documento"] != "FRE" and head["referencia"] != f["referencia"]) \
                    or (f["tipo_documento"] == "FRE" and head["referencia"][:4] != f["referencia"][:4]):
                raise ValueError(f"cabeçalho {head} não confere com a listagem")
        except Exception as exc:  # reported at the end; the row keeps its cause
            problems.append((f["arquivo"], repr(exc)))
            row["observacao"] = f"não lido: {exc!r}"
            rows.append(row)
            continue
        row.update(values, escala=scale, data_autorizacao_capital=date)
        if f["tipo_documento"] != "FRE":
            notes.append("ITR/DFP não traz quadro de capital social do FRE: colunas vazias")
            empty = [k for k in QUANTITIES[:4] if values[k] is None]
            if empty:
                notes.append("ausentes no documento: " + ", ".join(empty))
        row["observacao"] = "; ".join(notes)
        rows.append(row)
    with (ROOT / "composicao_documentos.csv").open("w", encoding="utf8", newline="") as out:
        w = csv.DictWriter(out, COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in rows)
    for r in rows:
        print(*[r[c] if r[c] is not None else "-" for c in COLUMNS[:COLUMNS.index("sha256")] if c != "company_id"])
    print(len(rows), "linhas; problemas:", problems or "nenhum")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
