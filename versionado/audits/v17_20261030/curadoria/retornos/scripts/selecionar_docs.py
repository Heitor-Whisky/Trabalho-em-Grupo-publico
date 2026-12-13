"""Escolhe no indice IPE local os documentos dos casos da curadoria de retornos e grava docs_selecionados.json (so metadados; nada e baixado aqui)."""
import sys, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT))
from marketdata.services.cvm_event_catalog import read_archive
I = ROOT / "data/research/eventos_documentados_v15_20261024/ipe"
HERE = Path(__file__).resolve().parents[1]
# caso: (codigo cvm, inicio, fim, regex sobre Categoria|Tipo|Especie|Assunto)
C = {
 "GSHP3_2019": (21008, "2018-12-20", "2019-04-05", r"Fato Relevante|Aviso|Assembleia\|AGE\|(Ata|Proposta)"),
 "CTSA3_2020": (4081, "2020-05-01", "2020-07-10", r"Fato Relevante|Aviso|Conselho de Admin"),
 "CTSA3_2022": (4081, "2022-09-10", "2022-11-30", r"Comunicado|Fato Relevante|Aviso|Assembleia\|AGE\|Ata"),
 "DEXP3_2011": (16632, "2011-05-01", "2011-08-20", r"Fato Relevante.*[Dd]esdobr|Aviso|Comunicado.*[Dd]esdobr"),
 "DXCO3_2014": (21091, "2014-03-15", "2014-05-05", r"Fato Relevante|Aviso"),
 "JFEN3_2018": (7811, "2018-01-15", "2018-04-15", r"[Gg]rupament|Assembleia\|AG.*Ata|Fato Relevante|Aviso.*(Grupam|Outros)"),
 "JFEN3_2023": (7811, "2023-01-10", "2023-03-01", r"[Gg]rupament"),
 "LUPA3_2015": (20060, "2015-03-25", "2015-06-25", r"[Gg]rupament"),
 "NEXP3_2018": (21180, "2018-07-10", "2018-09-25", r"[Gg]rupament"),
 "OIBR3_2014": (11312, "2014-10-10", "2014-12-30", r"[Gg]rupament"),
 "OIBR3_2024": (11312, "2024-03-20", "2024-06-25", r"Grupamento de A|[Gg]rupamento$"),
 "OIBR3_2012": (11312, "2012-02-20", "2012-04-05", r"[Bb]onifica|Assembleia\|AGE\|Ata"),
 "PDGR3_2023": (20478, "2022-11-20", "2023-03-10", r"[Gg]rupament"),
 "PDGR3_2025": (20478, "2024-09-30", "2025-03-05", r"[Gg]rupament"),
 "RCSL4_2015": (12572, "2015-05-01", "2015-08-15", r"[Gg]rupament"),
 "RCSL4_2017": (12572, "2017-10-15", "2017-10-30", r"[Gg]rupament"),
 "RCSL4_2018": (12572, "2018-01-05", "2018-01-30", r"[Gg]rupament"),
 "RSID3_2014": (16306, "2014-10-15", "2014-11-30", r"[Gg]rupament"),
 "TASA4_2011": (6173, "2011-04-25", "2011-07-10", r"[Bb]onifica|[Dd]esdobr"),
 "VIVR3_2016": (20702, "2015-12-01", "2016-05-10", r"[Gg]rupament"),
 "VIVR3_2019": (20702, "2019-03-15", "2019-04-20", r"[Gg]rupament"),
 "VIVR3_2020": (20702, "2020-03-15", "2020-04-05", r"[Aa]umento de capital"),
 "AALR3_2024": (24058, "2024-11-25", "2024-12-10", r"[Aa]umento de capital"),
 "ENEV3_2016": (21237, "2016-07-20", "2016-08-10", r"Aviso.*[Aa]umento|Fato Relevante.*[Aa]umento|[Aa]umento de [Cc]apital"),
 "INEP4_2018": (7595, "2018-10-25", "2018-12-10", r"[Aa]umento de [Cc]apital"),
 "INEP3_2025": (7595, "2025-04-20", "2025-05-10", r"subscri"),
 "CSNA3_2018": (4030, "2018-08-15", "2018-09-05", r"[Dd]ividend"),
}
meta = {}
out = []
for y in range(2011, 2026):
    m = json.loads((I / f"ipe_{y}.json").read_text("utf8"))
    meta[y] = read_archive(I / (m["sha256"] + ".zip"))
for caso, (code, lo, hi, rx) in C.items():
    for y in range(int(lo[:4]), int(hi[:4]) + 1):
        for r in meta[y]:
            t = f'{r.get("Categoria","")}|{r.get("Tipo","")}|{r.get("Especie","")}|{r.get("Assunto","")}'
            if r["Codigo_CVM"].lstrip("0") == str(code) and lo <= r["Data_Entrega"][:10] <= hi and re.search(rx, t):
                out.append(dict(caso=caso, entrega=r["Data_Entrega"][:10], titulo=t[:150], link=r["Link_Download"], protocolo=r.get("Protocolo_Entrega")))
seen = set(); uniq = []
for o in out:
    k = (o["caso"], o["link"])
    if k not in seen:
        seen.add(k); uniq.append(o)
(HERE / "docs_selecionados.json").write_text(json.dumps(uniq, ensure_ascii=False, indent=1), "utf8")
from collections import Counter
print(len(uniq), Counter(o["caso"] for o in uniq))
