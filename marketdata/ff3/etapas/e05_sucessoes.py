"""e05: sucessões ENTRE INSTRUMENTOS (empresa, ISIN, classe, vigência), com nível de prova da relação de troca.

Parte da tabela de continuidade da v2.2 (ticker → ticker; níveis de prova documentada_oficial, documentada_E19, identidade_mesma_classe, proximidade_de_preco, sem_relacao) e a
transforma em instrumento → instrumento; acrescenta/substitui com a curadoria documentada (fontes/reorganizacoes/sucessoes_curadas.csv):
  NATU3 (Natura Cosméticos) → NTCO3 1:1 (12/2019) e NTCO3 → NATU3 1:1 (07/2025, mesmo ISIN); antiga JSLG3 → SIMH3 1:1 (09/2020), distinta da nova JSLG3;
  CTAX3 → LIQO3 → ATMP3 → CTAX3 (todas 1:1; a v2.2 usava razão estimada por preço 0,42757 na primeira); LLXL3 → PRML3 1:1.
Nenhuma sucessão é aceita como 1:1 apenas por proximidade de preço (a razão estimada por preço é diagnóstico). Conversão de classe em papel que já negociava: a junção ocorre no primeiro
pregão do sucessor depois do último do antigo.
Saída (dados/): sucessoes_instrumentos
"""
import polars as pl

from comum import FONTES, Etapa


def main():
    with Etapa(__file__) as E:
        ins = E.ler_dado("instrumentos")
        c = E.ler_v22("continuidade_v22")
        cur = pl.concat([E.ler_csv(FONTES / "reorganizacoes" / "sucessoes_curadas.csv", infer_schema_length=0).with_columns(pl.lit(None, pl.String).alias("modo"), pl.lit("fontes/reorganizacoes/reorganizacoes_evidencias.csv").alias("_fonte")),
                         # v2.4: UGPA4->UGPA3, ELPL4->ELPL3 (conversões obrigatórias PN->ON 1:1 em papel que já negociava) e RAIA3->RADL3 (2,29083790)
                         E.ler_csv(FONTES / "saidas_v24" / "sucessoes_curadas_v24.csv", infer_schema_length=0).with_columns(pl.lit("fontes/saidas_v24/saidas_v24_evidencias.csv").alias("_fonte"))]
                        + ([E.ler_csv(FONTES / "recuperacoes_v25" / "aplicar" / "sucessoes_curadas_v25.csv", infer_schema_length=0).with_columns(pl.lit("fontes/recuperacoes_v25/saidas/saidas_v25_evidencias.csv").alias("_fonte"))]
                           if (FONTES / "recuperacoes_v25" / "aplicar" / "sucessoes_curadas_v25.csv").exists() else []), how="diagonal_relaxed").with_columns(
            pl.col("ultimo_pregao_antigo").str.to_date(), pl.col("primeiro_pregao_novo").str.to_date(), pl.col("k").cast(pl.Float64))
        # mapa (ticker, vida) -> instrumento; sem vida: instrumento do ticker ativo na data
        ins = ins.with_columns(pl.col("vida_curada").fill_null(""))

        def instr(ticker, vida, data, modo):
            q = ins.filter(pl.col("ticker") == ticker)
            if vida:
                q = q.filter(pl.col("vida_curada") == vida)
            if q.height == 0:
                return None
            if q.height == 1:
                return q["instrumento_id"][0]
            # vários instrumentos do mesmo ticker sem vida declarada: o que contém a data (modo 'antigo': último pregão; 'novo': primeiro pregão)
            r = q.filter((pl.col("primeiro_pregao") <= data) & (pl.col("ultimo_pregao") >= data))
            return r["instrumento_id"][0] if r.height else q.sort("ultimo_pregao")["instrumento_id"][-1]
        pares_cur = {(r["ticker_antigo"], r["ticker_novo"]) for r in cur.iter_rows(named=True)}
        linhas = []
        for r in c.iter_rows(named=True):
            if (r["ticker"], r["ticker_sucessor"]) in pares_cur:
                continue
            ult = r["ultimo_pregao_antigo"]
            lin = {"ticker_origem": r["ticker"], "ticker_destino": r["ticker_sucessor"], "ultimo_pregao_antigo": ult, "primeiro_pregao_novo": r["primeiro_pregao_novo"], "k": r["k_juncao"], "prova": r["prova"],
                   "modo_juncao": r["modo_juncao"], "fontes_oficiais": r["fontes_oficiais"], "caso_evidencia": None, "origem": "v22 (continuidade ticker→ticker)", "razao_estimada_por_preco": r["razao_estimada_por_preco"]}
            lin["instr_origem"] = instr(r["ticker"], "", ult or r["primeiro_pregao_novo"], "antigo")
            lin["instr_destino"] = instr(r["ticker_sucessor"], "", r["primeiro_pregao_novo"] or ult, "novo")
            linhas.append(lin)
        for r in cur.iter_rows(named=True):
            linhas.append({"ticker_origem": r["ticker_antigo"], "ticker_destino": r["ticker_novo"], "ultimo_pregao_antigo": r["ultimo_pregao_antigo"], "primeiro_pregao_novo": r["primeiro_pregao_novo"], "k": r["k"],
                           "prova": r["prova"], "modo_juncao": r["modo"] or "renomeacao_ou_incorporacao", "fontes_oficiais": f"{r['_fonte']} caso={r['caso_evidencia']}; fontes/opa/opa_fluxos_evidencias.csv" if r["caso_evidencia"] == "LLXL_PRML_2018"
                           else f"{r['_fonte']} caso={r['caso_evidencia']}", "caso_evidencia": r["caso_evidencia"], "origem": ("curadoria v25" if "recuperacoes_v25" in r["_fonte"] else "curadoria v24") if r["modo"] else "curadoria v23", "razao_estimada_por_preco": None,
                           "instr_origem": instr(r["ticker_antigo"], r["vida_antiga"], r["ultimo_pregao_antigo"], "antigo"), "instr_destino": instr(r["ticker_novo"], r["vida_nova"], r["primeiro_pregao_novo"], "novo")})
        s = pl.DataFrame(linhas, infer_schema_length=None)
        faltam = s.filter(pl.col("instr_origem").is_null() | pl.col("instr_destino").is_null())
        print("sucessões:", s.height, "| sem instrumento mapeado:", faltam.height)
        if faltam.height:
            print(faltam.select("ticker_origem", "ticker_destino", "origem"))
        s = s.filter(pl.col("instr_origem").is_not_null() & pl.col("instr_destino").is_not_null())
        E.gravar(s, "sucessoes_instrumentos")
        print(s.group_by("prova").len().sort("len", descending=True))


if __name__ == "__main__":
    main()
