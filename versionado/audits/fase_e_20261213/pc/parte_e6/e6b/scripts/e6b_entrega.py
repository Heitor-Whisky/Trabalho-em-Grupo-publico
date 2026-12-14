"""E6b: entrega das ações novas da 020060 (Lupatech), da 020648 (CEEE-D) e da 012190 (Bombril), pela regra "Contar desde a entrega" (decisão do
pesquisador, 13/12/2026): no mês cujo preço é anterior à chegada das ações novas, vale a quantidade antiga. A data de entrega vem de um documento
que mostra as ações novas já escrituradas em nome de alguém (ADRs entregues, compra das ações, posição de acionista em percentual do capital novo).

Para cada mês do intervalo em que a linha ainda tem a quantidade antiga, nas duas tabelas (v15.3 e 2.24 bruta), compara o último pregão do mês (o
do preço) com a entrega e calcula, quando a entrega é anterior, depois = valor da linha + soma, classe a classe, das emitidas × preço da classe na
linha. O preço da classe é p_<classe>; sem ele, o resíduo (valor da linha menos a outra classe) dividido pela quantidade da classe.
Uso: python e6b_entrega.py <cap_v15_3.parquet> <cap_2_24.parquet> <cotahist.parquet> <pasta_provas> <saida>"""
import hashlib, sys
from datetime import date
from pathlib import Path
import polars as pl
c = pl.col
T = {"v15_3": Path(sys.argv[1]), "v2_24_bruta": Path(sys.argv[2])}
cot = pl.scan_parquet(sys.argv[3]).filter(c("codbdi").is_in(["02", "08", "58"])).select("data").unique().collect()["data"].sort()
provas, saida = Path(sys.argv[4]), Path(sys.argv[5])
CAMADA = "conferencia_e6b_20261213"
sha = lambda cia, nome: hashlib.sha256((provas / cia / f"{nome}.bin").read_bytes()).hexdigest()
fmt = lambda n: f"{int(n):,}".replace(",", ".")
CASOS = [
    {"company_id": "BR_CVM_020060", "de": "2014-10", "ate": "2015-03", "q_on_antigo": 157604619, "emit": {"ON": 4539312381, "PN": 0},
     "homologacao": "2014-09-30", "entrega": date(2014, 10, 9),
     "prova": ("fato_fim_plano_20141009", "IPE 441959 (RAD, Fato Relevante de 09/10/2014, entregue em 2014-10-09)"),
     "outros": [("rca_homolog_20140930", "IPE 440749 (RCA de 30/09/2014, homologação, entregue em 2014-09-30)"),
                ("aviso_fim_aumento_20140930", "IPE 440752 (Aviso aos Acionistas de 30/09/2014, entregue em 2014-09-30)"),
                ("rca_grupamento_20150331", "IPE 462707 (RCA de 31/03/2015, retificação para 4.696.917.000 ações, entregue em 2015-03-31)")],
     "texto": ("o Conselho homologou em 30/09/2014 o aumento por capitalização de créditos e a conversão mandatória das debêntures série B; a RCA de "
               "31/03/2015 retificou o total para 4.696.917.000 ações ON (4.539.312.381 novas). O Fato Relevante de 09/10/2014 diz que os ADRs, cada um "
               "de uma ação ordinária, já tinham sido emitidos e entregues aos credores: as ações novas estavam escrituradas em 09/10/2014. Na B3, LUPA3 "
               "negociou 21,8 milhões de ações em 01/10/2014, contra cerca de 0,5 milhão por dia em setembro.")},
    {"company_id": "BR_CVM_020648", "de": "2021-07", "ate": "2021-10", "q_on_antigo": 9516732, "emit": {"ON": 58574184, "PN": 0},
     "homologacao": "2021-07-05", "entrega": date(2021, 7, 8),
     "prova": ("fato_contrato_20210708", "IPE 882558 (RAD, Fato Relevante de 08/07/2021, entregue em 2021-07-08)"),
     "outros": [("fato_homolog_20210705", "IPE 881232 (Fato Relevante de 05/07/2021, homologação, entregue em 2021-07-05)")],
     "texto": ("o aumento de 58.574.184 ações ON foi homologado em 05/07/2021. Em 08/07/2021, na liquidação do leilão, a Equatorial comprou da CEEE-Par "
               "64.925.900 ações ON, cerca de 95,35% das ON: a conta só fecha com as 68.090.916 ON do capital novo, então as ações novas estavam "
               "escrituradas e foram transferidas em 08/07/2021.")},
    {"company_id": "BR_CVM_012190", "de": "2019-09", "ate": "2020-04", "q_on_antigo": 20000000, "emit": {"ON": 117615317, "PN": 88829873},
     "homologacao": "2019-09-05", "entrega": date(2019, 9, 25),
     "prova": ("comunicado_20190925", "IPE 712507 (RAD, Comunicado ao Mercado de 25/09/2019, entregue em 2019-09-25)"),
     "outros": [("aviso_aumento_20190905", "IPE 709609 (Aviso aos Acionistas de 05/09/2019, aumento homologado pelo Conselho, entregue em 2019-09-05)"),
                ("comunicado_20190930", "IPE 713226 (Comunicado de 30/09/2019, PREVI diluída 'em virtude da consolidação da conversão das debêntures')"),
                ("age_20200427", "IPE 758092 (ata da AGOE de 27/04/2020, entregue em 2020-04-30: 206.445.190 novas, 117.615.317 ON e 88.829.873 PN, depois da rerratificação de 14/11/2019)")],
     "texto": ("o Conselho aprovou e homologou em 05/09/2019 a conversão das debêntures em ações (rerratificada em 14/11/2019 para 117.615.317 ON e "
               "88.829.873 PN, total da AGOE de 27/04/2020, que só reformou o artigo 5º). Em 25/09/2019 a Bonsucex informou 29.582.692 PN, 23,43% das PN: "
               "a conta só fecha com o capital já convertido (cerca de 126 milhões de PN), então as ações novas estavam escrituradas em 25/09/2019.")},
]
tabs = {k: pl.read_parquet(p) for k, p in T.items()}
meses, props = [], []
for cs in CASOS:
    co = cs["company_id"]
    docs = [cs["prova"]] + cs["outros"]
    for k, d in tabs.items():
        x = d.filter((c("company_id") == co) & (c("finalidade") == "mensal") & c("ano_mes").is_between(pl.lit(cs["de"]), pl.lit(cs["ate"]))).sort("ano_mes")
        for t in x.iter_rows(named=True):
            am = t["ano_mes"]; y, m = int(am[:4]), int(am[5:])
            fim = date(y + (m == 12), m % 12 + 1, 1)
            ult = cot.filter((cot >= date(y, m, 1)) & (cot < fim)).max()
            linha = {"tabela": k, "company_id": co, "ano_mes": am, "q_ON": t["q_ON"], "q_PN": t["q_PN"], "p_ON": t["p_ON"], "p_PN": t["p_PN"],
                     "antes": t["me_documental"], "ultimo_pregao_do_mes": str(ult), "entrega": str(cs["entrega"])}
            if t["q_ON"] != cs["q_on_antigo"]:
                meses.append(linha | {"situacao": "linha_ja_tem_outra_quantidade"}); continue
            if ult < cs["entrega"]:
                meses.append(linha | {"situacao": "preco_antes_da_entrega: fica a quantidade antiga"}); continue
            q_on, q_pn = t["q_ON"] or 0, t["q_PN"] or 0
            p_pn = t["p_PN"] if t["p_PN"] is not None else ((t["me_documental"] - q_on * t["p_ON"]) / q_pn if q_pn and t["p_ON"] is not None else None)
            p_on = t["p_ON"] if t["p_ON"] is not None else ((t["me_documental"] - q_pn * (p_pn or 0)) / q_on if q_on else None)
            dep = t["me_documental"] + cs["emit"]["ON"] * p_on + cs["emit"]["PN"] * (p_pn or 0)
            meses.append(linha | {"p_ON_usado": p_on, "p_PN_usado": p_pn, "depois": dep, "variacao": dep / t["me_documental"] - 1,
                                  "situacao": "entrega_antes_do_preco: vale a quantidade nova"})
m = pl.DataFrame(meses, infer_schema_length=None)
m.write_csv(saida / "e6b_meses.csv")
# Proposta só onde as duas tabelas dão o mesmo antes e o mesmo depois.
a, b = (m.filter((c("tabela") == k) & c("situacao").str.starts_with("entrega")) for k in ("v15_3", "v2_24_bruta"))
j = a.join(b, on=["company_id", "ano_mes"], suffix="_b")
iguais = j.filter(((c("antes") / c("antes_b") - 1).abs() < 1e-9) & ((c("depois") / c("depois_b") - 1).abs() < 1e-9))
print("meses provados nas duas tabelas:", j.height, "| iguais:", iguais.height)
for r in iguais.sort("company_id", "ano_mes").iter_rows(named=True):
    cs = next(x for x in CASOS if x["company_id"] == r["company_id"])
    em = " e ".join(f"{fmt(v)} {k}" for k, v in cs["emit"].items() if v)
    pr = " e ".join(f"{k} a {p:.6g}" for k, p in (("ON", r["p_ON_usado"]), ("PN", r["p_PN_usado"])) if cs["emit"].get(k) and p is not None)
    doc = "; ".join(x[1] for x in [cs["prova"]] + cs["outros"]) + f"; COTAHIST da B3 ({r['ultimo_pregao_do_mes']}, último pregão do mês)"
    mot = (f"quantidade_sem_aumento_ja_entregue (conferência E6b, regra 'Contar desde a entrega' do pesquisador de 13/12/2026): {cs['texto']} "
           f"O preço da linha de {r['ano_mes']} é de {r['ultimo_pregao_do_mes']}, depois da entrega ({cs['entrega']}), e a linha ainda tem a quantidade "
           f"antiga. Depois = valor da linha + {em} aos preços da linha ({pr}). Variação {r['variacao']:+.4%}.")
    props.append({"company_id": r["company_id"], "ano_mes": r["ano_mes"], "antes": repr(r["antes"]), "depois": repr(r["depois"]), "documento": doc,
                  "sha256": sha(r["company_id"], cs["prova"][0]), "motivo": mot, "camada": CAMADA})
p = pl.DataFrame(props)
p.write_csv(saida / "erro_provado_proposto_e6b.csv")
print(m.group_by("tabela", "company_id", "situacao").len().sort("company_id", "tabela").rows())
for r in p.select("company_id", "ano_mes", "antes", "depois").rows(): print(r)
