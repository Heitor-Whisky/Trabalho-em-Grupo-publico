"""Tesouraria em escala 1.000 vezes maior (achado da triagem de 08/12/2026), em toda a capitalização mensal da v17.

Executar da raiz: python data/audits/capitalizacao_faixa_20a50_20261208/tesouraria_escala.py

Mecanismo: a composição do capital do ITR e da DFP vem em milhares ou em unidades, conforme a companhia. Algumas companhias informam o capital em
milhares e a tesouraria em unidades no mesmo formulário (Grupo Casas Bahia, ITR 2T21: 1.597.354 mil ações e 300.000 em tesouraria, contra 300 nos
ITR vizinhos). O motor multiplica as duas por 1.000 e tira da quantidade em circulação 300 milhões de ações que não existem: o valor de mercado cai
19% no trimestre e volta no seguinte.

Regra de triagem, igual para todas as companhias: por classe, na sequência dos documentos usados pela capitalização, um documento é candidato quando
a tesouraria passa de 5% das ações emitidas e fica entre 1/5 e 5 vezes 1.000 vezes a tesouraria do documento vizinho mais próximo com tesouraria
diferente (antes ou depois). A prova é o próprio documento: capital e tesouraria lidos do CSV da CVM (safra) ou do formulário do RAD.

Saídas: tesouraria_escala_candidatos.csv (documentos), tesouraria_escala_formacoes.csv (formações da base v17 que usam esses documentos) e
erro_provado_proposto.csv (linhas mensais no formato de data/live/capitalizacao/erro_provado.csv, só para os documentos conferidos no CSV da CVM).

Conferência no CSV da CVM (safra 20261207, lida no computador em 08/12/2026, composição do capital, CD_CVM e versão do documento):
- Grupo Casas Bahia (006505), ITR 2T21 v1 (107539): 1.597.354 ON e 300.000 em tesouraria; ITR 1T21 e 3T21: tesouraria 300. Em milhares: 300.
- Gafisa (016101), ITR 3T24 v1 (143194) e DFP 2024 v1 (145879): 115.936 ON e 32.913 em tesouraria; ITR 1T24 e ITR 1T25: 33. Em milhares: 32,913.
- Gafisa (016101), DFP 2025 v1 (155755): 11.162 ON e 1.646 em tesouraria; ITR 3T25 e ITR 1T26: 2. Em milhares: 1,646.
Ambíguos, fora da proposta: Wetzel (011991, 107 e 217 mil em tesouraria nos ITR e DFP de 2020 e 2021, contra 107 e 217 no FRE) e Nexpe (021180,
ITR 3T22 todo em unidades, 5.904.280 em tesouraria contra 590 mil antes). Sem documento lido aqui: Grendene DFP 2019 e ITR 3T19, T4F ITR 2T17,
TAM ITR 1T12 e o FRE da 027910 (safras só têm ITR e DFP desde 2020; ver LEIA_ME).
"""
from pathlib import Path

import polars as pl

c = pl.col
ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CAP = ROOT / "data/research/ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v17_20261030/base_principal.parquet"
SAFRA = "data/raw/safras/20261207"
CONFERIDOS = {  # (company_id, documento da tesouraria): (zip, sha256 do zip na safra, motivo)
    ("BR_CVM_006505", "107539"): (f"{SAFRA}/itr/itr_cia_aberta_2021.zip", "c8723d5ccd4a6e99e9bc1566f2a558139cee1c2d96e4b940c4bcbedcb46a173a",
                                  "ITR 2T21 v1: capital 1.597.354 mil ON e tesouraria 300.000 no mesmo formulário; ITR 1T21 e 3T21 trazem 300 (mil)."),
    ("BR_CVM_016101", "143194"): (f"{SAFRA}/itr/itr_cia_aberta_2024.zip", "49830b15019274f9b279a2e7b42c3e0e513df768f5766d2d15fcb908da811fd6",
                                  "ITR 3T24 v1: capital 115.936 mil ON e tesouraria 32.913; ITR 1T24 e ITR 1T25 trazem 33 (mil)."),
    ("BR_CVM_016101", "145879"): (f"{SAFRA}/dfp/dfp_cia_aberta_2024.zip", "ddf81280f2d6e9b1090121ba41b695cd2dd1f87ce5d1a28d58969fd36d2e8c76",
                                  "DFP 2024 v1: capital 115.936 mil ON e tesouraria 32.913; ITR 1T24 e ITR 1T25 trazem 33 (mil)."),
    ("BR_CVM_016101", "155755"): (f"{SAFRA}/dfp/dfp_cia_aberta_2025.zip", "d8624b54b2ab2f4963b3b3f3ddc8b159b4e5c9216d9788f711148c8570da31f8",
                                  "DFP 2025 v1: capital 11.162 mil ON e tesouraria 1.646; ITR 3T25 e ITR 1T26 trazem 2 (mil)."),
}


def candidatos(cap, k):
    # a tesouraria tem documento próprio (tes_doc_*); sem ele, vale o documento da quantidade
    x = (cap.select("company_id", "ano_mes", doc=pl.coalesce("tes_doc_" + k, "doc_" + k), tipo_doc_quantidade=c("tipo_doc_" + k), ref=pl.coalesce("tes_ref_" + k, "ref_" + k),
                    pub=pl.coalesce("tes_pub_" + k, "pub_" + k), em=c("emitidas_" + k), tes=c("tes_" + k), escala=c("escala_x1000_" + k))
         .filter(c("doc").is_not_null() & c("em").is_not_null())
         .unique(["company_id", "doc"], keep="first", maintain_order=True))
    out = []
    for (cid,), g in x.group_by("company_id", maintain_order=True):
        r = g.rows(named=True)
        for i, d in enumerate(r):
            t, e = d["tes"] or 0, d["em"] or 0
            if not (t > 0 and e > 0 and t / e > 0.05):
                continue
            viz = []
            for rng in (range(i - 1, -1, -1), range(i + 1, len(r))):
                for j in rng:
                    tj = r[j]["tes"] or 0
                    if tj > 0 and tj != t:
                        viz.append((r[j]["doc"], tj))
                        break
            hit = [(dj, tj) for dj, tj in viz if 0.2 <= t / 1000 / tj <= 5]
            if hit:
                out.append(dict(company_id=cid, classe=k, documento=d["doc"], tipo_doc_quantidade=d["tipo_doc_quantidade"], referencia=d["ref"], entrega=d["pub"],
                                emitidas=e, tesouraria=t, fracao=t / e, escala_x1000=d["escala"], vizinho=hit[0][0], tesouraria_vizinho=hit[0][1],
                                tesouraria_corrigida=t / 1000))
    return out


def main():
    cap = pl.read_parquet(CAP).filter(c("finalidade") == "mensal")
    cand = pl.DataFrame([r for k in ("ON", "PN") for r in candidatos(cap, k)], infer_schema_length=None)
    b = pl.read_parquet(BASE).select("company_id", "name", F=c("formation_date").cast(pl.Date), ano_mes=c("market_value_date").dt.strftime("%Y-%m"),
                                     market_value=c("market_value"), complete_mercado=c("complete_mercado"))
    usa = []
    for k in ("ON", "PN"):
        usa.append(cap.select("company_id", "ano_mes", documento=pl.coalesce("tes_doc_" + k, "doc_" + k), q=c("q_" + k), p=c("p_" + k), me=c("me_documental"),
                              referencia_ff3=c("mktcap_serie_v2")).with_columns(classe=pl.lit(k)))
    usa = pl.concat(usa).join(cand.select("company_id", "classe", "documento", "tesouraria", "tesouraria_corrigida"),
                              on=["company_id", "classe", "documento"])
    usa = usa.filter(c("q").is_not_null())
    usa = usa.with_columns(q_corrigida=c("q") + c("tesouraria") - c("tesouraria_corrigida"))
    usa = usa.with_columns(me_corrigido=c("me") + (c("q_corrigida") - c("q")) * c("p"))
    f = usa.join(b, on=["company_id", "ano_mes"], how="inner").sort("company_id", "F")
    cand.sort("company_id", "documento").write_csv(O / "tesouraria_escala_candidatos.csv")
    f.select("company_id", "name", "F", "ano_mes", "classe", "documento", "q", "q_corrigida", "p", "market_value", "me_corrigido", "referencia_ff3",
             "complete_mercado").write_csv(O / "tesouraria_escala_formacoes.csv", float_precision=2)
    prop = []
    for r in usa.sort("company_id", "ano_mes").iter_rows(named=True):
        key = (r["company_id"], str(r["documento"]))
        if key in CONFERIDOS and r["me"]:
            z, h, m = CONFERIDOS[key]
            prop.append(dict(company_id=r["company_id"], ano_mes=r["ano_mes"], antes=round(r["me"], 2), depois=round(r["me_corrigido"], 2),
                             documento=f"{key[1]} ({z})", sha256=h,
                             motivo=f"tesouraria_em_unidades_lida_como_milhares: {m} O motor tirou {r['tesouraria']:,.0f} ações em vez de "
                                    f"{r['tesouraria_corrigida']:,.0f}.", camada="triagem_faixa_20a50_20261208"))
    pl.DataFrame(prop).write_csv(O / "erro_provado_proposto.csv")
    print(pl.DataFrame(prop).select("company_id", "ano_mes", "antes", "depois"))
    print(cand.select("company_id", "classe", "documento", "tipo_doc_quantidade", "referencia", "emitidas", "tesouraria", "tesouraria_vizinho"))
    print(f.select("company_id", "name", "F", "market_value", "me_corrigido", "referencia_ff3"))


if __name__ == "__main__":
    main()
