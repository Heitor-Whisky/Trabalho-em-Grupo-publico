"""E8, passo 3: o erro provado dos três casos com quantidade desmentida (005983, 019569, 021440), lido das duas tabelas, e casos_e8.csv.
depois = quantidade do documento × preço de cada classe na linha (a linha põe a classe sem preço ao preço da mais líquida: preco_mais_liquida).
Uso: python e8_3_propostas.py <saida>. Saídas: erro_provado_proposto_e8.csv, erro_provado_dezembro_proposto_e8.csv,
decisao_gol_2025_06_e8.csv, casos_e8.csv, datas_prova_e8.csv."""
import hashlib, sys
from pathlib import Path
import polars as pl
c = pl.col
S = Path(sys.argv[1]); K = ["company_id", "ano_mes"]; CAMADA = "conferencia_e8_20261213"
TAB = {"v15_3": "C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet",
       "v2_24_bruta": "C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet"}
COLS = ["company_id", "ano_mes", "finalidade", "me_documental", "preco_mais_liquida", "q_ON", "p_ON", "q_PN", "p_PN"]
t = {k: pl.read_parquet(v, columns=COLS).filter(c("company_id").is_in(["BR_CVM_005983", "BR_CVM_019569", "BR_CVM_021440"]) & c("me_documental").is_not_null())
     for k, v in TAB.items()}
j = t["v15_3"].join(t["v2_24_bruta"], on=K + ["finalidade"], suffix="_b")
DIF = j.filter((c("me_documental") - c("me_documental_b")).abs() > 0.01)
assert DIF.filter(c("company_id") != "BR_CVM_019569").filter(c("ano_mes") < "2026-01").height == 0, DIF  # 021440 2026-10 difere, fora do caso
# a GOL difere entre as tabelas: a v15.3 põe a ON ao preço da PN dividido pela razão de direitos econômicos (decisão da v12.3); a 2.24 bruta, ao preço da PN
L = t["v2_24_bruta"]
DL = {}
for ln in Path("C:/motor_execucoes/provas_e678_20261213/registro_downloads.txt").read_text("utf8").splitlines():
    cia, nome, sha, url = ln.split("|"); DL[nome] = (sha, url)
ITR25 = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207/itr/itr_cia_aberta_2025.zip")
sha_itr = hashlib.sha256(ITR25.read_bytes()).hexdigest()
ep, dez, dec, datas = [], [], [], []


def preco(r, cl):
    """Preço da classe na linha. Sem p_<classe>, o que a linha usou: me menos as outras classes, dividido pela quantidade da classe
    (na 2.24 bruta dá o preço da mais líquida; na v15.3 da GOL, o da PN dividido por 35, a razão de direitos econômicos da ON)."""
    if r[f"p_{cl}"] is not None:
        return r[f"p_{cl}"]
    outras = sum((r[f"q_{k}"] or 0) * (r[f"p_{k}"] or 0) for k in ("ON", "PN") if k != cl)
    return round((r["me_documental"] - outras) / r[f"q_{cl}"], 12)


def linha(r, q, doc, sha, motivo, dprova, alvo):
    antes = r["me_documental"]
    if q is None:
        depois, txt = None, motivo + " Depois NA: nenhum documento dá a quantidade dessa data."
    else:
        depois = round(sum(q[cl] * preco(r, cl) for cl in q), 2)
        txt = motivo + "; " + "; ".join(f"{cl}: linha {r[f'q_{cl}']:,.0f}, documento {q[cl]:,}, preço {preco(r, cl):g}" for cl in q) + \
            f". Depois = quantidade do documento × preço da linha; variação {(depois / antes - 1) * 100:+.4f}%."
    alvo.append({"company_id": r["company_id"], "ano_mes": r["ano_mes"], "antes": antes, "depois": depois, "documento": doc, "sha256": sha,
                 "motivo": txt, "camada": CAMADA})
    datas.append({"company_id": r["company_id"], "ano_mes": r["ano_mes"], "finalidade": r["finalidade"], "camada": CAMADA, "data_prova": dprova})


# 005983 Fiação e Tecelagem São José: a linha usa o capital em R$ mil (9.012 + 18.026 = 27.038) como quantidade
sha, url = DL["estatuto_20161128"]
DOC = f"Ata da AGO/E de 09/09/2011 com o estatuto consolidado, art. 5º (IPE 539439, RAD, entregue em 2016-11-28; {url}; PDF escaneado, lido por imagem)"
MOT = ("quantidade_desmentida_pelo_documento (conferência E8): a linha usa 9.012 ON e 18.026 PN do FRE 2010/2011 (IDs 6338 e 11310), que é o "
       "capital em R$ mil (R$ 27.038.141,00, dividido em 27.038 mil); o estatuto aprovado na AGO/E de 09/09/2011 dá 'dividido em 4.500.000 ações "
       "ordinárias e 9.000.000 de ações preferenciais'. Em 01/02/2017 foram negociadas 66.000 SJOS4 num só pregão, mais que as 18.026 PN da linha; em "
       "08/2010, 13,7 milhões")
for r in L.filter(c("company_id") == "BR_CVM_005983").sort("finalidade", "ano_mes").iter_rows(named=True):
    if r["finalidade"] == "mensal":
        q = {"ON": 4_500_000, "PN": 9_000_000} if r["ano_mes"] >= "2011-09" else None
        m = MOT + ("" if q else "; a ata é de 09/09/2011 e nenhum documento dá a quantidade antes dela, embora a da linha esteja desmentida pelos negócios")
        linha(r, q, DOC, sha, m, "2016-11-28", ep)
    else:
        q = {"ON": 4_500_000, "PN": 9_000_000} if r["ano_mes"] == "2016-12" else None
        m = MOT + ("; o documento foi entregue em 28/11/2016, antes de 30/06 seguinte" if q else
                   "; linha de dezembro: a regra pede documento entregue até 30/06 seguinte, e o estatuto só foi entregue em 28/11/2016")
        linha(r, q, DOC, sha, m, "2016-11-28", dez)

# 019569 GOL: aumento de capital da RCA de 06/06/2025, "integralmente realizado nesta data"; ITR 2T25 com a tesouraria
sha_rca, url_rca = DL["rca_aumento_20250606"]
DOCG = (f"Ata da RCA de 06/06/2025, item (j) (IPE 1387960, RAD, entregue em 2025-06-06; {url_rca}) | ITR 151438 de 30/06/2025, entregue em "
        f"2025-08-15, composição do capital (itr_cia_aberta_composicao_capital_2025.csv em data/raw/safras/20261207/itr/itr_cia_aberta_2025.zip)")
SHAG = f"{sha_rca} | {sha_itr}"
MOTG = ("quantidade_desmentida_pelo_documento (conferência E8): a RCA de 06/06/2025 aprova a capitalização de créditos do Plano do Chapter 11 com a emissão "
        "de 8.193.921.300.487 ON e 968.821.806.468 PN, 'considerado integralmente realizado nesta data', e o capital passa a 8.196.784.982.987 ON e "
        "969.160.400.803 PN; o ITR 2T25 confirma, com 2.109 ON em tesouraria; regra A (11/12): conta desde o ato. A linha manteve as 2.863.682.500 ON "
        "e 338.594.335 PN de antes (FRE 148193)")
QG = {"ON": 8_196_784_980_878, "PN": 969_160_400_803}
gol15 = []
for r in t["v15_3"].filter((c("company_id") == "BR_CVM_019569") & c("ano_mes").is_between(pl.lit("2025-06"), pl.lit("2025-10")) & (c("finalidade") == "mensal")).sort("ano_mes").iter_rows(named=True):
    linha(r, QG, DOCG, SHAG, MOTG + " (linha da tabela v15.3, com a ON ao preço da própria linha)", "2025-08-15", gol15)
datas = [d for d in datas if not (d["company_id"] == "BR_CVM_019569")]
for r in L.filter((c("company_id") == "BR_CVM_019569") & c("ano_mes").is_between(pl.lit("2025-06"), pl.lit("2025-10")) & (c("finalidade") == "mensal")).sort("ano_mes").iter_rows(named=True):
    if r["ano_mes"] == "2025-06":  # p_ON da linha
        linha(r, QG, DOCG, SHAG, MOTG + ". DECISÃO PENDENTE: o preço de 30/06/2025 (GOLL54, 142,00 por lote de mil, FATCOT 1000) é de antes da entrega das "
              "ações novas, que só chegaram ao mercado depois do fim da preferência (14/07; volume de 1 bilhão de ações em 15/07, e o preço cai de 25,00 "
              "para 9,64 por mil). A quantidade nova vezes esse preço dá R$ 1,3 trilhão, e a quantidade velha vezes ele dá R$ 455 milhões", "2025-08-15", dec)
    else:
        linha(r, QG, DOCG, SHAG, MOTG, "2025-08-15", ep)

# 021440 Veste: a linha 2023-03 que a P8 deixou de fora (a P8 tem 2022-11 a 2023-02 e 2023-04, com o mesmo documento)
r = L.filter((c("company_id") == "BR_CVM_021440") & (c("ano_mes") == "2023-03") & (c("finalidade") == "mensal")).row(0, named=True)
reg = pl.read_csv("versionado/live/capitalizacao/erro_provado.csv", infer_schema_length=0).filter((c("company_id") == "BR_CVM_021440") & (c("ano_mes") == "2023-04")).row(0, named=True)
linha(r, {"ON": 113_426_924}, reg["documento"], reg["sha256"],
      "quantidade_desmentida_pelo_documento (conferência E8): a linha tem 68.851.000 ON (ITR 121807, posição de 30/09/2022); o FRE ref 2022 v12, entregue "
      "em 2023-02-28, traz o capital integralizado de 113.426.924 ON em 2023-02-08 (depois do aumento homologado em 27/10/2022 e do grupamento). É o "
      "mesmo documento da linha de 2023-04 da P8 (camada conferencia_p8_20261211), que deixou 2023-03 de fora", "2023-02-28", ep)

ESQ = {"company_id": pl.String, "ano_mes": pl.String, "antes": pl.Float64, "depois": pl.Float64, "documento": pl.String, "sha256": pl.String, "motivo": pl.String, "camada": pl.String}
for nome, d in (("erro_provado_proposto_e8", ep), ("erro_provado_dezembro_proposto_e8", dez), ("decisao_gol_2025_06_e8", dec), ("gol_tabela_v15_3_e8", gol15)):
    pl.DataFrame(d, schema=ESQ).sort(K).write_csv(S / f"{nome}.csv")
pl.DataFrame(datas).sort(K).write_csv(S / "datas_prova_e8.csv")
CASOS = [
    ("BR_CVM_004693", "2021-01", "mercado raso real", "O preço anterior (11,51) vinha carregado de 08/12/2017; o primeiro negócio de ODER4 depois é de 22/01/2021 (41,52, 83,04, 166,07, limite de oscilação), e o fracionário ODER4F negociou de 130 a 190 em fev/2021 (1.767 negócios, R$ 1,75 mi). Quantidade igual no FRE de 2020 a 2026 (9.858.589 ON e 1.428.517 PNA), sem evento no 17.3 nem marcador no ESPECI.", "sem erro de quantidade"),
    ("BR_CVM_003549", "2017-02", "mercado raso real", "Preço carregado de 06/03/2012 (3,62); a negociação de SCLO4 volta em 08/02/2017 a 1,81 e cai a 0,40 (70 negócios no mês), com a companhia em recuperação judicial. Quantidade confirmada pelo estatuto de 25/11/2016 (IPE 539336): 960.000 ações, 480.000 ON e 480.000 PN.", "sem erro"),
    ("BR_CVM_005983", "2017-01", "quantidade errada (capital em R$ mil lido como ações)", "Preço carregado de 22/09/2010 (0,45) e volta em 31/01/2017 a 0,06; mas a quantidade é o erro: 27.038 ações contra 13.500.000 do estatuto de 09/09/2011.", "erro provado: 68 mensais com valor, 5 mensais e 6 de dezembro para NA, 1 de dezembro com valor"),
    ("BR_CVM_019569", "2025-06 a 2025-10", "evento não aplicado na quantidade", "Aumento de capital da RCA de 06/06/2025 (Chapter 11): de 3,2 bilhões para 9,17 trilhões de ações; a linha só muda em 2025-11.", "erro provado 2025-07 a 2025-10; 2025-06 para decisão"),
    ("BR_CVM_024961", "2025-10", "queda real", "AMBP3 de 8,52 a 0,35, com 297 mil negócios e R$ 934 mi no mês (recuperação judicial). A bonificação de 10:1 (FRE 2025, 04/08/2025; EB em 08/2025) está aplicada.", "sem erro"),
    ("BR_CVM_008605", "2015 (MTIG4F)", "evento aplicado corretamente", "Grupamento de 50:1 (AGE de 29/04/2015, FRE 2015 v3 52289; EG em MTIG4 em 29/05/2015) aplicado em 2015-05 na quantidade e no preço; as séries do lote padrão dão o preço da PN. A queda de 2015-12 é a regra de liquidez pondo a ON (sem pregão desde 15/09/2015) ao preço da PN.", "sem erro"),
    ("BR_CVM_021440", "2023-03", "evento não aplicado na quantidade", "Grupamento de 08/02/2023 (LLIS3 para VSTE3, de 1,73 para 15,10): a linha manteve 68.851.000 ON; a P8 corrigiu os meses vizinhos e deixou 2023-03.", "erro provado (1 linha)"),
    ("BR_CVM_019569", "2025-06 a 2025-10 (GOL)", "documento só de 02/03/2026?", "O FRE dos dados abertos é só o v11 (02/03/2026), mas a RCA de 06/06/2025 e o ITR 2T25 (15/08/2025) já provam a quantidade.", "ver a linha da GOL acima"),
]
pl.DataFrame(CASOS, schema=["company_id", "mes", "causa", "evidencia", "resultado"], orient="row").write_csv(S / "casos_e8.csv")
print("mensal", len(ep), "dezembro", len(dez), "decisao", len(dec), "| NA:", sum(x["depois"] is None for x in ep + dez))
for x in ep[-5:] + dec:
    print(x["company_id"], x["ano_mes"], x["antes"], x["depois"])
