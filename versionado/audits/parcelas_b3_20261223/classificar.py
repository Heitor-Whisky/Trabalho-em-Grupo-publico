"""Gera versionado/live/parcelas_b3/parcelas_iguais.csv: quantas vezes conta cada registro repetido de provento da B3.

    python versionado/audits/parcelas_b3_20261223/classificar.py [--saida <csv>]

Decisão do pesquisador (cartão de 23/12/2026): somar só com confirmação. Um grupo é o mesmo registro (companhia, classe, tipo, data com, valor, aprovação) gravado ``n``
vezes. Prova, nesta ordem:
- ``documento``: documentos.csv, lido à mão;
- ``yahoo``: o ajuste do Yahoo no dia ex é, dentro de ``TOL``, o do dia com o grupo contado ``n`` vezes, e não o de contá-lo uma vez;
- ``yahoo_uma``: o contrário, o ajuste é o de um só pagamento. Conta uma vez, mas o aviso ainda tem de ser lido: o Yahoo costuma pôr só a primeira parcela
  (LEIA_ME.md, "O Yahoo que mostra um só pagamento");
- ``outra_classe``: o Yahoo ou um documento provou, com a mesma contagem, o mesmo ato (companhia, tipo, data com, aprovação e ``n``) em outra classe, e nenhuma outra prova dá outra contagem (``yahoo_uma`` não é prova: nem passa a outra classe, nem impede a soma);
- ``pendente``: nenhum deles; conta uma vez, como antes, e vai à lista de leitura.
``total_data`` é tudo o que a classe paga por ação naquela data com: os registros da B3, já com a contagem desta tabela, mais o dinheiro dos eventos documentados (DOCUMENTADOS).
É contra ele que ``cadeia_base/retornos.py`` confere a série. Sem o dinheiro documentado, o complemento da Cemig de 26/04/2007 cobriria a falta das parcelas do mesmo dia.
O dia com vários grupos repetidos só é decidido quando uma única combinação de "todas" e "uma" fecha."""
import argparse
from itertools import product
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import REPEAT_KEY, REPEAT_UNREAD, _date, _number, cash_events, union_records
from marketdata.utils.identifiers import extract_share_class
from marketdata.utils.paths import localizar

R = "versionado/research/"
COLETAS = [R + "eventos_b3_20261002", R + "eventos_b3_20261126"]
YAHOO = [R + "precos_yahoo_v12_20261017/precos.parquet", R + "precos_yahoo_20261126/precos.parquet"]
FORMACAO = "versionado/audits/formacao_v17_20261030/resultado/painel_formacao.parquet"
DOCUMENTADOS = "versionado/live/eventos_documentados/eventos_documentados.csv"
SAIDA = "versionado/live/parcelas_b3/parcelas_iguais.csv"
TOL, MAX_DIAS, MAX_GRUPOS = 0.03, 5, 8


def registros() -> pl.DataFrame:
    """As duas coletas unidas, com a companhia de cada código."""
    emissores = pl.read_parquet(localizar(COLETAS[-1]) / "emissores.parquet").filter(pl.col("company_id").is_not_null()).select("code", "company_id").unique()
    return union_records(*[pl.read_parquet(localizar(p) / "eventos_dinheiro.parquet") for p in COLETAS]).join(emissores, on="code")


def documentados() -> pl.DataFrame:
    """O dinheiro por ação dos eventos documentados que as séries novas somam aos registros da B3: companhia, classe, data com e valor."""
    d = pl.read_csv(localizar(DOCUMENTADOS), infer_schema=False).filter(pl.col("kind") == "cash")
    return d.select("company_id", pl.col("share_type").alias("typeStock"), pl.col("com_date").str.to_date().dt.strftime("%d/%m/%Y").alias("lastDatePriorEx"),
                    pl.col("value").cast(pl.Float64).alias("value_per_share"))


def totais(tabela: pl.DataFrame) -> pl.DataFrame:
    """``tabela`` com ``total_data``: a soma por ação de todos os proventos da classe na data com."""
    b3 = cash_events(registros(), tabela).select("company_id", pl.col("share_type").alias("typeStock"), pl.col("com_date").dt.strftime("%d/%m/%Y").alias("lastDatePriorEx"), "value_per_share")
    dia = (pl.concat([b3, documentados()]).group_by("company_id", "typeStock", "lastDatePriorEx").agg(pl.col("value_per_share").sort().sum().round(12).alias("total_data")))
    return tabela.join(dia, on=["company_id", "typeStock", "lastDatePriorEx"], how="left", validate="m:1", maintain_order="left")


def grupos() -> pl.DataFrame:
    """Um registro por linha, com ``n`` e a fração do preço anterior ao dia ex."""
    e = registros()
    # a mesma companhia com dois códigos traz a mesma lista duas vezes: a repetição é a de um código
    e = e.group_by(["code"] + REPEAT_KEY).agg(pl.len().alias("n"), pl.col("closingPricePriorExDate").first().alias("preco"))
    e = e.group_by(REPEAT_KEY).agg(pl.col("n").max(), pl.col("preco").first())
    return e.with_columns(_date("lastDatePriorEx").alias("com"), pl.when(_number("preco") > 0).then(_number("valueCash") / _number("preco")).alias("parte")).filter(pl.col("com").is_not_null())


def passos() -> pl.DataFrame:
    """Os dias em que o ajuste do Yahoo dá um passo, por companhia e classe: antes, dia, passo (fração do fechamento anterior)."""
    p = pl.read_parquet(localizar(FORMACAO)).filter(pl.col("ticker").is_not_null()).select("company_id", "ticker", (pl.col("ticker") + ".SA").alias("provider_symbol")).unique()
    p = p.with_columns(pl.col("ticker").map_elements(extract_share_class, return_dtype=pl.String).alias("typeStock"))
    saida = []
    for i, caminho in enumerate(YAHOO):
        y = pl.read_parquet(localizar(caminho)).filter((pl.col("close") > 0) & (pl.col("adjusted_close") > 0)).sort("provider_symbol", "date").with_columns((pl.col("adjusted_close") / pl.col("close")).alias("f"))
        y = y.with_columns(pl.col("date").shift(1).over("provider_symbol").alias("antes"), (1 - pl.col("f").shift(1).over("provider_symbol") / pl.col("f")).alias("passo"))
        saida.append(y.filter(pl.col("passo") > 0.0005).join(p, on="provider_symbol").select("company_id", "typeStock", "provider_symbol", "antes", pl.col("date").alias("dia"), "passo", pl.lit(i).alias("foto")))
    return pl.concat(saida)


def combinacoes(registros: list, passo: float) -> list:
    """As contagens (1 ou n de cada grupo repetido) cujo total fecha com o passo. ``registros``: (parte, n)."""
    livres = [i for i, (_, n) in enumerate(registros) if n > 1]
    if len(livres) > MAX_GRUPOS:
        return []
    achadas = []
    for escolha in product(*[(1, registros[i][1]) for i in livres]):
        conta = dict(zip(livres, escolha))
        total = sum(parte * conta.get(i, 1) for i, (parte, _) in enumerate(registros))
        if abs(passo / total - 1) <= TOL:
            achadas.append(conta)
    return achadas


def pelo_yahoo(e: pl.DataFrame) -> dict:
    """{chave do grupo: (conta, símbolo, dia, passo)} dos grupos que o Yahoo decide, com as fotos e os símbolos de acordo."""
    dias = e.group_by("company_id", "typeStock", "com").agg(pl.struct(*REPEAT_KEY, "n", "parte").alias("registros"), pl.col("n").max().alias("nmax")).filter(pl.col("nmax") > 1)
    distancia = pl.when(pl.col("antes") > pl.col("com")).then((pl.col("antes") - pl.col("com")).dt.total_days()).when(pl.col("dia") <= pl.col("com")).then((pl.col("com") - pl.col("dia")).dt.total_days() + 1).otherwise(0)
    pares = (dias.join(passos(), on=["company_id", "typeStock"]).with_columns(distancia.alias("dist")).filter(pl.col("dist") <= MAX_DIAS)
             .sort("dist", "dia").unique(["company_id", "typeStock", "com", "provider_symbol", "foto"], keep="first", maintain_order=True))
    votos = {}
    for r in pares.iter_rows(named=True):
        registros = sorted(r["registros"], key=lambda x: str([x[c] for c in REPEAT_KEY]))
        if any(not x["parte"] for x in registros):
            continue
        achadas = combinacoes([(x["parte"], x["n"]) for x in registros], r["passo"])
        for i, x in enumerate(registros):
            if x["n"] > 1:
                conta = achadas[0][i] if len(achadas) == 1 else None
                votos.setdefault(tuple(x[c] for c in REPEAT_KEY), []).append((conta, r["provider_symbol"], r["dia"], r["passo"]))
    decididos = {}
    for chave, lista in votos.items():
        contas = {v[0] for v in lista if v[0] is not None}
        if len(contas) == 1:
            decididos[chave] = next(v for v in lista if v[0] is not None)
    return decididos


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--saida", type=Path, default=Path(SAIDA))
    a = p.parse_args()
    e = grupos()
    yahoo = pelo_yahoo(e)
    lidos = {tuple(r[c] for c in REPEAT_KEY): r for r in pl.read_csv(Path(__file__).with_name("documentos.csv"), infer_schema=False).iter_rows(named=True)}
    linhas = []
    for r in e.filter(pl.col("n") > 1).sort("company_id", "com", "typeStock", "corporateAction", "valueCash", "dateApproval").iter_rows(named=True):
        chave = tuple(r[c] for c in REPEAT_KEY)
        base = {**dict(zip(REPEAT_KEY, chave)), "n": r["n"], "peso_pct": round(100 * (r["n"] - 1) * r["parte"], 3) if r["parte"] is not None else None}
        if doc := lidos.pop(chave, None):
            linhas.append({**base, "conta": int(doc["conta"]), "prova": "documento", "evidencia": doc["evidencia"]})
        elif achado := yahoo.get(chave):
            linhas.append({**base, "conta": achado[0], "prova": "yahoo" if achado[0] > 1 else "yahoo_uma", "evidencia": f"{achado[1]}, passo de {100 * achado[3]:.3f}% em {achado[2]}"})
        else:
            linhas.append({**base, "conta": 1, "prova": "pendente", "evidencia": ""})
    if lidos:
        raise SystemExit(f"documento sem o registro repetido na B3: {list(lidos)}")
    ato = lambda x: tuple(x[c] for c in ("company_id", "corporateAction", "lastDatePriorEx", "dateApproval", "n"))
    provados = {}
    for x in linhas:
        if x["prova"] not in REPEAT_UNREAD:
            provados.setdefault(ato(x), []).append(x)
    for x in linhas:
        irmas = [i for i in provados.get(ato(x), []) if i["typeStock"] != x["typeStock"]]  # outro registro da mesma classe não é prova
        if x["prova"] == "pendente" and len({i["conta"] for i in irmas}) == 1:
            x.update(conta=irmas[0]["conta"], prova="outra_classe", evidencia=f"{irmas[0]['typeStock']}: {irmas[0]['evidencia']}")
    t = totais(pl.DataFrame(linhas, infer_schema_length=None))
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    t.write_csv(a.saida)
    print(t.group_by("prova", (pl.col("conta") > 1).alias("soma")).agg(pl.len(), pl.col("company_id").n_unique().alias("companhias")).sort("prova", "soma"))


if __name__ == "__main__":
    main()
