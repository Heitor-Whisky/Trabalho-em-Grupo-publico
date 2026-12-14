"""E6, item 4: Biomm (019305) 2016-12 dezembro_formacao. A linha conta 35.308.776 ON, a quantidade depois do aumento de 4.481.455 ON deliberado
pelo CA em 23/03/2017 e homologado em 12/06/2017 (IPE 568141). Pela regra A (a ação conta desde o ato que a homologa), em 31/12/2016 havia
30.827.321 ON (FRE 2016 v2, quadro 17.1, capital integralizado de 30/01/2014). Depois = 30.827.321 × preço da linha. Confere que as duas tabelas
têm a mesma linha e que a linha mensal do mesmo mês já usa 30.827.321.
Uso: python e6_4_biomm.py <v15_3.parquet> <v2_24.parquet> <ata_568141.pdf> <saida>"""
import hashlib, sys
from pathlib import Path
import polars as pl
c = pl.col
p153, p224, ata, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
sha = hashlib.sha256(ata.read_bytes()).hexdigest()
assert sha == "9cf712c9d12a85526db2d0439822d6dcf9b30eb7adb0f511333ba57967801454"
ANTES_Q, EMIT = 30827321, 4481455
linhas = {}
for n, p in (("v15_3", p153), ("v2_24_bruta", p224)):
    t = pl.read_parquet(p).filter((c("company_id") == "BR_CVM_019305") & (c("ano_mes") == "2016-12"))
    d = t.filter(c("finalidade") == "dezembro_formacao").row(0, named=True)
    m = t.filter(c("finalidade") == "mensal").row(0, named=True)
    assert d["q_ON"] == ANTES_Q + EMIT and not (d["q_PN_total"] or 0) and m["q_ON"] == ANTES_Q and d["p_ON"] == m["p_ON"], (n, d, m)
    linhas[n] = d
a, b = linhas["v15_3"], linhas["v2_24_bruta"]
assert a["me_documental"] == b["me_documental"]
depois = ANTES_Q * b["p_ON"]
mot = ("quantidade_conta_acoes_antes_do_ato (conferência E6, regra A do pesquisador de 11/12/2026, data do ato): a linha de dezembro de 2016 tem "
       "35.308.776 ON, do FRE 2017 v1 (ID 66540, entregue em 2017-05-31), que já soma as 4.481.455 ON do aumento deliberado pelo CA em 23/03/2017 e "
       "homologado em 12/06/2017 (ata do CA, IPE 568141). Em 31/12/2016 havia 30.827.321 ON (FRE 2016 v2, ID 58286, quadro 17.1: capital "
       f"integralizado de 30/01/2014; a linha mensal do mesmo mês usa essa quantidade). Quantidade certa: 30.827.321 ao preço da linha ({b['p_ON']}). "
       f"Variação {depois / b['me_documental'] - 1:+.4%}.")
pl.DataFrame([{"company_id": "BR_CVM_019305", "ano_mes": "2016-12", "antes": repr(b["me_documental"]), "depois": repr(depois),
               "documento": "IPE 568141 (RAD, ata do CA de 12/06/2017 que homologa o aumento, entregue em 2017-06-12), 568141.pdf em "
                            "C:/motor_execucoes/pendencias_quantidade_20261211/baixados_ipe_q1_5; FRE 2016 v2 (ID 58286, entregue em 2016-07-27), quadro 17.1, "
                            "dados abertos da CVM",
               "sha256": sha, "motivo": mot, "camada": "conferencia_e6_20261213"}]).write_csv(saida / "e6_4_erro_provado_dezembro.csv")
print(b["me_documental"], depois, depois / b["me_documental"] - 1)
