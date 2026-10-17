"""Diagnóstico de escala do painel v12 (fase 4): o mesmo do item 1.7 (diagnostico_escala.py, regras e limiares iguais), sobre as linhas que
o portão de qualidade do release v12 ainda marca (data/exports/v12_20261017/qualidade) e as contas candidatas da v12 (com as companhias novas).

Executar da raiz: python data/audits/v12_20261016/escala/diagnostico_escala_v12.py
Saídas nesta pasta: documentos_v12.csv (um documento por linha) e diagnostico_v12.json (contagens).

Para cada documento e escopo (consolidado ou individual):
- escala declarada, ativo total do exercício corrente e razão para o documento anterior e o seguinte do mesmo tipo de escopo;
- "republicado": as janelas do exercício corrente (ÚLTIMO) comparadas com as mesmas janelas publicadas como comparativo
  (PENÚLTIMO) em documentos posteriores. Razão mediana posterior/este e parcelas perto de 1, de 1000 e de 1/1000;
- "comparativos": as janelas PENÚLTIMO deste documento contra as mesmas janelas no documento original (ÚLTIMO) anterior;
- "cruzado_comp" e "cruzado_rep": as mesmas medidas só com os pares em que a escala declarada difere (UNIDADE contra MIL), sem o
  ruído de reapresentações entre documentos da mesma escala. São a evidência das regras (montar_regras_escala_v12.py).
Classificação: x1000 (valores 1000 vezes menores que o republicado), x0_001 (1000 vezes maiores), consistente ou sem_evidencia.
Exige ao menos 3 pares e 80% deles na mesma faixa. As linhas com ativo muito pequeno e consistente ficam como valor real.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
Q = ROOT / "data/exports/v12_20261017/qualidade"
V12 = ROOT / "data/audits/v12_20261016"
KEY = ["statement_type", "account_code", "consolidated", "start_date", "end_date", "equity_column"]


def faixa(r):
    if r is None:
        return None
    return "1" if 0.9 <= r <= 1.1 else "1000" if 900 <= r <= 1100 else "0.001" if 1 / 1100 <= r <= 1 / 900 else "outra"


def resumo(pares, prefixo):
    if pares.is_empty():
        return {f"{prefixo}_pares": 0}
    f = pares["faixa"].value_counts()
    conta = dict(zip(f["faixa"], f["count"]))
    n = pares.height
    return {f"{prefixo}_pares": n, f"{prefixo}_razao_mediana": pares["razao"].median(),
            **{f"{prefixo}_{k}": conta.get(k, 0) / n for k in ("1", "1000", "0.001")}}


def classificar(d):
    for p in ("republicado", "comparativos"):
        if d.get(f"{p}_pares", 0) >= 3:
            for k, nome in (("1000", "x1000"), ("0.001", "x0_001"), ("1", "consistente")):
                # comparativos: este documento publica o comparativo; a razão é original/este, a mesma leitura
                if d.get(f"{p}_{k}", 0) >= 0.8:
                    return nome
    return "sem_evidencia"


def main():
    suspeitas = pl.read_parquet(Q / "painel_escala_suspeita.parquet")
    transicoes = pl.read_parquet(Q / "painel_escala_transicoes.parquet")
    empresas = sorted(set(suspeitas["company_id"]) | set(transicoes["company_id"]))
    contas = pl.concat([pl.scan_parquet(V12 / f"{n}_candidate_accounts_v12.parquet").filter(pl.col("company_id").is_in(empresas))
                        .select("canonical_id", "company_id", "document_key", "document_id", "document_type", "reference_date", "filing_date",
                                "filing_version", *KEY, "exercise_order", "scale", "analytic_unit", "analytic_value")
                        for n in ("basic", "legacy", "current")]).unique("canonical_id").collect()
    contas = contas.filter(pl.col("analytic_unit") == "BRL", pl.col("analytic_value").is_not_null()).with_columns(
        pl.col("analytic_value").cast(pl.Float64).alias("v"))
    marcados = set(suspeitas["observation_document"]) | {
        f"{r['company_id']}|{r['document_id']}" for r in transicoes.iter_rows(named=True)} | {
        f"{r['company_id']}|{r['prior_document_id']}" for r in transicoes.iter_rows(named=True)}
    linhas = []
    for (empresa,), parte in contas.group_by("company_id", maintain_order=True):
        docs = parte.select("document_key", "document_id", "document_type", "reference_date", "filing_date", "consolidated").unique().sort(
            "consolidated", "reference_date", "filing_date", "document_key")
        ultimo = parte.filter(pl.col("exercise_order") == "ÚLTIMO")
        penultimo = parte.filter(pl.col("exercise_order") == "PENÚLTIMO")
        ativo = dict(((r["document_key"], r["consolidated"]), r["v"]) for r in ultimo.filter(
            pl.col("statement_type") == "BPA", pl.col("account_code") == "1", pl.col("end_date") == pl.col("reference_date")).iter_rows(named=True))
        for escopo in (True, False):
            lista = [r for r in docs.iter_rows(named=True) if r["consolidated"] is escopo]
            for i, d in enumerate(lista):
                k = d["document_key"]
                este_u = ultimo.filter(pl.col("document_key") == k, pl.col("consolidated") == escopo, pl.col("v") != 0)
                depois = penultimo.filter(pl.col("filing_date") > d["filing_date"], pl.col("consolidated") == escopo)
                rep = este_u.join(depois, on=KEY, suffix="_d", nulls_equal=True).with_columns((pl.col("v_d") / pl.col("v")).alias("razao"))
                rep = rep.sort("filing_date_d").unique(KEY, keep="first")  # o primeiro republicado de cada janela
                este_p = penultimo.filter(pl.col("document_key") == k, pl.col("consolidated") == escopo, pl.col("v") != 0)
                antes = ultimo.filter(pl.col("filing_date") < d["filing_date"], pl.col("consolidated") == escopo)
                comp = este_p.join(antes, on=KEY, suffix="_o", nulls_equal=True).with_columns((pl.col("v_o") / pl.col("v")).alias("razao"))
                comp = comp.sort("filing_date_o", descending=True).unique(KEY, keep="first")
                rep = rep.with_columns(pl.col("razao").map_elements(faixa, return_dtype=pl.String).alias("faixa"))
                comp = comp.with_columns(pl.col("razao").map_elements(faixa, return_dtype=pl.String).alias("faixa"))
                a = ativo.get((k, escopo))
                ant = ativo.get((lista[i - 1]["document_key"], escopo)) if i else None
                seg = ativo.get((lista[i + 1]["document_key"], escopo)) if i + 1 < len(lista) else None
                escalas = sorted(set(parte.filter(pl.col("document_key") == k, pl.col("consolidated") == escopo)["scale"].drop_nulls()))
                linha = {"company_id": empresa, "document_key": k, "document_type": d["document_type"], "reference_date": d["reference_date"],
                         "filing_date": d["filing_date"], "consolidated": escopo, "escala_declarada": ",".join(escalas),
                         "marcado_no_portao": k in marcados or f"{empresa}|{d['document_id']}" in marcados,
                         "ativo": a, "razao_ativo_anterior": (a / ant) if a and ant else None, "razao_ativo_seguinte": (seg / a) if a and seg else None,
                         "linhas_ultimo": este_u.height, **resumo(rep, "republicado"), **resumo(comp, "comparativos"),
                         # só os pares entre escalas declaradas diferentes (este documento contra o original ou o republicado)
                         **resumo(comp.filter(pl.col("scale_o") != pl.col("scale")), "cruzado_comp"),
                         **resumo(rep.filter(pl.col("scale_d") != pl.col("scale")), "cruzado_rep"),
                         # só balanço (estoques): reapresentações de fluxo não entram
                         **resumo(comp.filter(pl.col("scale_o") != pl.col("scale"), pl.col("start_date").is_null()), "cruzado_comp_bp"),
                         **resumo(rep.filter(pl.col("scale_d") != pl.col("scale"), pl.col("start_date").is_null()), "cruzado_rep_bp"),
                         "cruzado_rep_data_1000": rep.filter(pl.col("scale_d") != pl.col("scale"), pl.col("faixa") == "1000")["filing_date_d"].min()}
                linha["classe"] = classificar(linha)
                linhas.append(linha)
    tabela = pl.DataFrame(linhas, infer_schema_length=None).sort("company_id", "consolidated", "reference_date", "filing_date")
    tabela.write_csv(HERE / "documentos_v12.csv")
    contagem = tabela.group_by("classe", "marcado_no_portao").len().sort("classe", "marcado_no_portao")
    registro = {"empresas": len(empresas), "documentos_escopo": tabela.height,
                "por_classe": [dict(r) for r in contagem.iter_rows(named=True)],
                "x1000_ou_x0_001": tabela.filter(pl.col("classe").is_in(["x1000", "x0_001"])).select(
                    "company_id", "document_key", "consolidated", "classe").to_dicts()}
    (HERE / "diagnostico_v12.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: registro[k] for k in ("empresas", "documentos_escopo", "por_classe")}, ensure_ascii=False, indent=1))
    print(len(registro["x1000_ou_x0_001"]), "documento-escopo com erro de escala pela própria companhia")


if __name__ == "__main__":
    main()
