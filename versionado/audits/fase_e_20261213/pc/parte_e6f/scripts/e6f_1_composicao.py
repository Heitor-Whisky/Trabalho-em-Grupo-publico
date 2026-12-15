"""E6f, passo 1 (dado baixado, não confiável: rodar com python -I, só biblioteca padrão, só leitura): a composição do capital da GOL nos ITR/DFP de
2014 a 2016, do XML ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml do .itr/.dfp que vem dentro do zip do RAD, com o sha256 do zip.
Uso: python -I e6f_1_composicao.py <pasta com os <nome>.bin> <saida>"""
import csv, hashlib, io, re, sys, zipfile
from pathlib import Path
pasta, saida = Path(sys.argv[1]), Path(sys.argv[2])
# (nome do download, tipo, documento, data de referência, versão, entrega pelo índice dos dados abertos da CVM)
DOCS = [("itr_1t14_37633", "ITR", "37633", "2014-03-31", 1, "2014-05-14"), ("itr_3t14_42249", "ITR", "42249", "2014-09-30", 1, "2014-11-11"),
        ("dfp_2014_45596", "DFP", "45596", "2014-12-31", 1, "2015-03-30"), ("itr_1t15_46992", "ITR", "46992", "2015-03-31", 1, "2015-05-12"),
        ("itr_2t15_v1_49896", "ITR", "49896", "2015-06-30", 1, "2015-08-13"), ("itr_2t15_v2_50551", "ITR", "50551", "2015-06-30", 2, "2015-09-11"),
        ("itr_3t15_51551", "ITR", "51551", "2015-09-30", 1, "2015-11-11"), ("dfp_2015_54661", "DFP", "54661", "2015-12-31", 1, "2016-03-29"),
        ("itr_1t16_v1_56098", "ITR", "56098", "2016-03-31", 1, "2016-05-11"), ("itr_1t16_v2_56516", "ITR", "56516", "2016-03-31", 2, "2016-05-13")]
CAMPOS = {"on_capital": "QuantidadeAcaoOrdinariaCapitalIntegralizado", "pn_capital": "QuantidadeAcaoPreferencialCapitalIntegralizado",
          "on_tesouraria": "QuantidadeAcaoOrdinariaTesouraria", "pn_tesouraria": "QuantidadeAcaoPreferencialTesouraria"}
linhas = []
for nome, tipo, doc, ref, versao, entrega in DOCS:
    externo = pasta / f"{nome}.bin"
    with zipfile.ZipFile(externo) as z:
        interno = [n for n in z.namelist() if n.lower().endswith("." + tipo.lower())]
        if len(interno) != 1:
            raise SystemExit(f"{nome}: esperado um .{tipo.lower()}, achei {interno}")
        with zipfile.ZipFile(io.BytesIO(z.read(interno[0]))) as zi:
            xml = zi.read("ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml").decode("utf8", "replace")
    v = {k: int(re.search(f"<{x}>(\\d+)</{x}>", xml).group(1)) for k, x in CAMPOS.items()}
    linhas.append({"documento": doc, "tipo": tipo, "data_referencia": ref, "versao": versao, "entrega": entrega, "arquivo": interno[0],
                   "sha256_zip_rad": hashlib.sha256(externo.read_bytes()).hexdigest(), **v})
with open(saida / "composicao_capital_gol_2014_2016.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
    w.writeheader()
    w.writerows(linhas)
for r in linhas:
    print(r["documento"], r["data_referencia"], r["versao"], r["entrega"], r["on_capital"], r["on_tesouraria"], r["pn_capital"], r["pn_tesouraria"])
