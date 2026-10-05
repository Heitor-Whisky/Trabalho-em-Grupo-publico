import glob, os, sys, re
import xml.etree.ElementTree as ET
from decimal import Decimal

BASE = r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/audits/revisao_v11_20261004/evidencias/E05_cvc_padtec/fontes"
DOCS = ["112557", "114651", "119365", "121454", "124434", "145753", "154916"]
ACCS = ["3.01", "3.05", "3.06", "3.07", "3.08", "3.09", "3.10", "3.10.01", "3.10.02", "3.11", "3.11.01", "3.11.02"]


def num(s):
    if s is None:
        return None
    s = s.strip()
    if s == "":
        return None
    # DFP uses '.' as thousands separator and ',' as decimal
    s2 = s.replace(".", "").replace(",", ".")
    return Decimal(s2)


out = []
for d in DOCS:
    xs = [p for p in glob.glob(os.path.join(BASE, d, "*.xml")) if re.search(r"(DFP|ITR)\d\d-\d\d-\d{4}v\d+\.xml$", p)]
    assert len(xs) == 1, xs
    r = ET.parse(xs[0]).getroot()
    dados = r.find("DadosDFP")
    if dados is None:
        dados = r.find("DadosITR")
    escala = dados.find("EscalaMoeda").text
    print("==", d, os.path.basename(xs[0]), "EscalaMoeda=", escala, "Versao=", r.find("Documento/VersaoDocumento").text)
    for scope in ["DfIndividuais", "DfConsolidadas"]:
        dr = r.find(f".//{scope}/DemonstracaoResultado")
        vals = {}
        cols = None
        for c in dr.findall("Conta"):
            code = c.find("CodigoConta").text
            fields = {k.tag: k.text for k in c if k.tag not in ("ContaFixa", "CodigoConta", "DescricaoConta")}
            cols = list(fields.keys())
            if code in ACCS:
                vals[code] = {k: num(v) for k, v in fields.items()}
        for col in cols:
            g = lambda a: vals.get(a, {}).get(col)
            row = {a: g(a) for a in ACCS}
            s0708 = (row["3.07"] or 0) + (row["3.08"] or 0)
            print(f"  {scope[2:5]} {col:28s} 3.07={row['3.07']} 3.08={row['3.08']} 3.09={row['3.09']} 3.10={row['3.10']} 3.10.01={row['3.10.01']} 3.10.02={row['3.10.02']} 3.11={row['3.11']} 3.11.01={row['3.11.01']} 3.11.02={row['3.11.02']} | 3.07+3.08-3.11={s0708-(row['3.11'] or 0)}")
        # balance: total assets
        ba = r.find(f".//{scope}/BalancoPatrimonialAtivo")
        for c in ba.findall("Conta"):
            if c.find("CodigoConta").text == "1":
                print("   ativo total", {k.tag: k.text for k in c if k.tag not in ("ContaFixa", "CodigoConta", "DescricaoConta")})
