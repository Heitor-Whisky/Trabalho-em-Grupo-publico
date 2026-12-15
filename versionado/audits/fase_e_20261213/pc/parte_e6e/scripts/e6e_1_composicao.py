"""E6e, passo 1 (dado baixado, não confiável: rodar com python -I, só leitura): a composição do capital da GOL nos ITR/DFP de 2015-2016, lida do
XML ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml do arquivo .itr/.dfp que vem dentro do zip do RAD; e a confirmação, no texto da
ata da RCA de 04/09/2015, das quantidades homologadas. Uso: python -I e6e_1_composicao.py <pasta_provas_e6e/BR_CVM_019569> <saida>"""
import csv, hashlib, re, sys, zipfile
from pathlib import Path
pasta, saida = Path(sys.argv[1]), Path(sys.argv[2])
DOCS = [("itr_2t15_v2_50551", "ITR", "50551", "2015-06-30", 2, "2015-09-11"), ("itr_3t15_51551", "ITR", "51551", "2015-09-30", 1, "2015-11-11"),
        ("dfp_2015_54661", "DFP", "54661", "2015-12-31", 1, "2016-03-29"), ("itr_1t16_v2_56516", "ITR", "56516", "2016-03-31", 2, "2016-05-13")]
CAMPOS = ["QuantidadeAcaoOrdinariaCapitalIntegralizado", "QuantidadeAcaoPreferencialCapitalIntegralizado", "QuantidadeAcaoOrdinariaTesouraria",
          "QuantidadeAcaoPreferencialTesouraria"]
linhas = []
for nome, tipo, doc, ref, versao, entrega in DOCS:
    externo = pasta / f"{nome}.bin"
    with zipfile.ZipFile(externo) as z:
        interno = [n for n in z.namelist() if n.lower().endswith("." + tipo.lower())]
        if len(interno) != 1:
            raise SystemExit(f"{nome}: esperado um .{tipo.lower()}, achei {interno}")
        import io
        with zipfile.ZipFile(io.BytesIO(z.read(interno[0]))) as zi:
            xml = zi.read("ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml").decode("utf8", "replace")
    v = {k: int(re.search(f"<{k}>(\\d+)</{k}>", xml).group(1)) for k in CAMPOS}
    linhas.append({"documento": doc, "tipo": tipo, "data_referencia": ref, "versao": versao, "entrega": entrega, "arquivo": interno[0],
                   "sha256_zip_rad": hashlib.sha256(externo.read_bytes()).hexdigest(),
                   "on_integralizado": v[CAMPOS[0]], "pn_integralizado": v[CAMPOS[1]], "on_tesouraria": v[CAMPOS[2]], "pn_tesouraria": v[CAMPOS[3]],
                   "pn_em_circulacao": v[CAMPOS[1]] - v[CAMPOS[3]], "on_em_circulacao": v[CAMPOS[0]] - v[CAMPOS[2]]})
with open(saida / "composicao_capital_gol_2015_2016.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
    w.writeheader()
    w.writerows(linhas)
ata = " ".join((pasta / "rca_homologacao_20150904.txt").read_bytes().decode("utf8", "replace").split())
for frase in ("homologação integral do aumento de capital", "64.065.611", "5.035.037.140", "203.383.968",
              "farão jus aos mesmos direitos conferidos às demais ações da mesma espécie, incluindo a percepção de dividendos, a partir desta data"):
    if frase not in ata:
        raise SystemExit(f"ata de 04/09/2015 sem: {frase}")
print("ata da RCA de 04/09/2015 confere: homologação de 64.065.611 PN; capital de 5.035.037.140 ON e 203.383.968 PN")
for r in linhas:
    print(r)
