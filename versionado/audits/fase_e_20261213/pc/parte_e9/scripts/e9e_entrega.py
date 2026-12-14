"""E9e: linhas do erro provado (master, mensal e dezembro) e das propostas abertas (E7, E8) que contam ações novas cujo ato é anterior ao fim do
mês, mas cuja entrega ao mercado é posterior ao último pregão do mês usado no preço (decisão do pesquisador de 13/12/2026, "Contar desde a entrega").

Sinal de entrega, igual para todas: os direitos e recibos de subscrição da B3 (CODBDI 10, mesma raiz de quatro letras do ticker da companhia).
Enquanto eles negociam, as ações novas ainda não chegaram ao pregão; a entrega é o primeiro pregão do ticker principal depois do último negócio do
direito ou do recibo. A linha entra quando um negócio de direito ou recibo do mesmo evento cai depois do último pregão do mês (o do preço) e o
primeiro cai até o fim do mês. Só linhas em que a correção aumenta o valor (depois > antes): as que contam ações a mais. O valor com a quantidade
antiga é o antes da linha (que pode ter outros erros: a coluna outros_erros_no_antes diz quando a camada corrige mais de uma coisa).
Aumento sem direito nem recibo na B3 (subscrição privada, capitalização de créditos sem preferência) não aparece por este sinal: vai na lista
sem_sinal_b3 para conferência no documento.
Uso: python e9e_entrega.py <erro_provado.csv> <erro_provado_dezembro.csv> <cotahist_parquet> <saida> <proposta.csv> [...]"""
import calendar, datetime as dt, sys
from pathlib import Path
import polars as pl
c = pl.col
mensal, dez, cot, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
props = [Path(p) for p in sys.argv[5:]]
ler = lambda p, fonte: pl.read_csv(p, infer_schema_length=0).with_columns(pl.lit(fonte).alias("fonte"))
partes = [ler(mensal, "registro_mensal").with_columns(pl.lit("mensal").alias("finalidade")),
          ler(dez, "registro_dezembro").with_columns(pl.lit("dezembro_formacao").alias("finalidade"))]
for p in props:
    partes.append(ler(p, p.stem).with_columns(pl.lit("dezembro_formacao" if "dezembro" in p.stem else "mensal").alias("finalidade")))
t = pl.concat([x.select("company_id", "ano_mes", "antes", "depois", "camada", "motivo", "fonte", "finalidade") for x in partes], how="vertical_relaxed")
t = t.with_columns(c("antes").cast(pl.Float64, strict=False), c("depois").cast(pl.Float64, strict=False)).filter(c("depois").is_not_null() & (c("depois") > c("antes") * 1.0001))
raiz = pl.read_csv(Path("versionado/insumos/formacao/candidatos_v16.csv"), infer_schema_length=0).select("company_id", c("ticker").str.slice(0, 4).alias("raiz"))
jan = pl.read_csv(Path("versionado/research/round19/janelas_ticker_v16.csv"), infer_schema_length=0).select("company_id", c("ticker").str.slice(0, 4).alias("raiz"))
raiz = pl.concat([raiz, jan]).unique()
cot = pl.read_parquet(cot, columns=["data", "codbdi", "codneg", "quatot"]).with_columns(c("codneg").str.slice(0, 4).alias("raiz"))
linhas, sem = [], []
for r in t.iter_rows(named=True):
    y, m = map(int, r["ano_mes"].split("-"))
    ini, fim = dt.date(y, m, 1), dt.date(y, m, calendar.monthrange(y, m)[1])
    rz = raiz.filter(c("company_id") == r["company_id"])["raiz"].to_list()
    x = cot.filter(c("raiz").is_in(rz) & (c("data") >= ini - dt.timedelta(days=150)) & (c("data") <= fim + dt.timedelta(days=150)))
    principal = x.filter(c("codbdi").is_in(["02", "12"]))
    preco = principal.filter((c("data") >= ini) & (c("data") <= fim))["data"].max()
    dr = x.filter(c("codbdi") == "10").sort("data")
    base = {k: r[k] for k in ("company_id", "ano_mes", "finalidade", "fonte", "camada", "antes", "depois")}
    if not rz or preco is None:
        sem.append(base | {"causa": "sem_raiz" if not rz else "sem_pregao_no_mes"})
        continue
    # eventos: negócios de direito ou recibo separados por mais de 30 dias são eventos diferentes
    ev, atual = [], []
    for d in dr.iter_rows(named=True):
        if atual and (d["data"] - atual[-1]["data"]).days > 30:
            ev.append(atual); atual = []
        atual.append(d)
    if atual:
        ev.append(atual)
    achou = False
    for e in ev:
        primeiro, ultimo = e[0]["data"], e[-1]["data"]
        if primeiro <= fim and ultimo > preco:
            entrega = principal.filter(c("data") > ultimo)["data"].min()
            linhas.append(base | {"raizes": " ".join(sorted(rz)), "ultimo_pregao_do_mes": preco, "direitos_recibos": " ".join(sorted({d["codneg"] for d in e})),
                                  "primeiro_negocio_direito_recibo": primeiro, "ultimo_negocio_direito_recibo": ultimo, "entrega_ao_pregao": entrega,
                                  "valor_com_quantidade_antiga": r["antes"], "variacao_da_correcao": (r["depois"] / r["antes"] - 1) if r["antes"] else None, "motivo": r["motivo"]})
            achou = True
    if not achou and not ev:
        sem.append(base | {"causa": "sem_direito_ou_recibo_na_b3"})
o = pl.DataFrame(linhas, infer_schema_length=None) if linhas else pl.DataFrame()
o.write_csv(saida / "e9e_entrega_depois_do_preco.csv")
pl.DataFrame(sem, infer_schema_length=None).write_csv(saida / "e9e_sem_sinal_b3.csv")
print("linhas que aumentam o valor:", t.height, "| entrega depois do preço:", o.height, "| sem sinal na B3:", len(sem))
if o.height:
    for r in o.select("company_id", "ano_mes", "finalidade", "fonte", "camada", "ultimo_pregao_do_mes", "direitos_recibos", "primeiro_negocio_direito_recibo",
                      "ultimo_negocio_direito_recibo", "entrega_ao_pregao", "antes", "depois").rows():
        print(r)
