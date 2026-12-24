"""Auditoria independente da base (F6, itens 3 e 6): o que mudou contra a base anterior e que causa cada mudança tem.

Uso: python -I comparar_bases.py --nova <base_principal.parquet> --anterior <base_principal.parquet> --saida <pasta>
         [--auditadas <observacoes_auditadas.parquet da nova>] [--universo <universo_amostra.parquet da nova>] [--repositorio <raiz>]

Compara linha a linha por companhia e formação. A causa vem do que as duas bases mostram (documento trocado, fonte do retorno trocada) e das listas
de linhas decididas no repositório, e não dos recibos do motor: é a segunda leitura deles. O que fica ``sem causa aqui`` se procura em por_causa.csv
e sem_causa.csv do recibo de ``atualizar atribuir``.

Saída: linhas_que_sairam.csv, linhas_que_entraram.csv, companhias.csv, celulas.csv (uma linha por célula mudada), contagens.csv (por variável, tipo
de mudança e causa) e resumo_comparacao.csv.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import CHAVE, Relatorio, perto  # noqa: E402

# operandos e regressoras; as razões seguem deles, e a winsorização muda com a amostra inteira
CONTABEIS = ["assets", "assets_average", "equity_total", "equity_controlling", "cash", "net_income_total_ttm", "revenue_ttm", "cfo_ttm",
             "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]
MERCADO = ["market_value", "return_future_pct", "mom_pct", "beta_capm", "benchmark_return_pct", "risk_free_pct"]
RAZOES = ["roa_pct", "equity_assets_pct", "cfo_assets_pct", "revenue_growth_pct", "cash_assets_pct", "asset_turnover", "bm"]
DIVIDA = "debt_assets_pct"


def ler(caminho):
    b = pd.read_parquet(caminho)
    for c in ("signal_date", "reference_date"):
        b[c] = b[c].astype(str).str[:10]
    return b


def listas(repositorio):
    """As linhas que as decisões de 23 e 24/12/2026 mandam somar à dívida, por companhia e balanço."""
    if not repositorio:
        return set()
    audits = Path(repositorio) / "versionado/audits"
    nomes = ["divida_pela_nota_20261224/linhas.csv", "divida_pela_nota_20261224/letras_carrefour.csv", "divida_outras_obrigacoes_20261223/linhas.csv"]
    return {(c, d) for n in nomes for c, d in pd.read_csv(audits / n)[["company_id", "reference_date"]].itertuples(index=False)}


def entradas_e_saidas(nova, antes, auditadas, universo, r):
    kn, ka = pd.MultiIndex.from_frame(nova[CHAVE]), pd.MultiIndex.from_frame(antes[CHAVE])
    ver = [*CHAVE, "ticker", "reference_date"]
    sairam, entraram = antes.loc[~ka.isin(kn), ver].copy(), nova.loc[~kn.isin(ka), ver].copy()
    fim = antes["signal_date"].max()
    entraram["causa"] = entraram["signal_date"].gt(fim).map({True: "formação nova", False: "sem causa aqui"})
    if auditadas is None:
        sairam["motivo"] = pd.NA
    else:
        a = auditadas[[*CHAVE, "exclusion_reasons"]].copy()
        a["motivo"] = a.pop("exclusion_reasons").map(lambda x: " | ".join(x) if hasattr(x, "__iter__") and not isinstance(x, str) else x)
        sairam = sairam.merge(a, on=CHAVE, how="left")
    sem = sairam["motivo"].isna() | sairam["motivo"].eq("")
    r.grava("linha_saiu_sem_motivo", "Toda linha que saiu tem motivo de exclusão em observacoes_auditadas?", len(antes), sairam[sem], grave=auditadas is not None,
            nota="" if auditadas is not None else "sem observacoes_auditadas: todas a ler")
    r.grava("linhas_que_sairam", "Que linhas da base anterior saíram?", len(antes), sairam, grave=False)
    r.grava("linhas_que_entraram", "Que linhas entraram? As de formação antiga se leem.", len(nova), entraram, grave=False)
    n, a = nova.groupby("company_id").size().rename("linhas_nova"), antes.groupby("company_id").size().rename("linhas_anterior")
    c = pd.concat([a, n], axis=1).fillna(0).astype(int).reset_index()
    c = c[c["linhas_nova"] != c["linhas_anterior"]]
    c["sumiu"], c["apareceu"] = c["linhas_nova"].eq(0), c["linhas_anterior"].eq(0)
    if universo is not None:
        c = c.merge(universo[["company_id", "included", "reasons"]].astype({"reasons": str}), on="company_id", how="left")
    r.grava("companhia_que_sumiu", "Alguma companhia sumiu da amostra?", antes["company_id"].nunique(), c[c["sumiu"]], grave=False)
    c.to_csv(r.saida / "companhias.csv", index=False)


def celulas(nova, antes, lista, r):
    j = antes.merge(nova, on=CHAVE, suffixes=("_antes", "_depois"))
    outro = j["observation_document_antes"] != j["observation_document_depois"]
    fonte = j["return_source_antes"] != j["return_source_depois"]
    na_lista = pd.Series([k in lista for k in zip(j["company_id"], j["reference_date_depois"])], j.index)
    partes = []
    for v in [*CONTABEIS, *MERCADO, *RAZOES, DIVIDA]:
        a, d = j.get(f"{v}_antes"), j.get(f"{v}_depois")
        if a is None or d is None:
            r.falta(f"coluna_{v}", f"A coluna {v} está nas duas bases?", v)
            continue
        muda = ~perto(d, a)
        x = j.loc[muda, [*CHAVE, "ticker_depois", "reference_date_antes", "reference_date_depois"]].assign(variavel=v, antes=a[muda], depois=d[muda])
        x["tipo"] = "mudou"
        x.loc[x["antes"].isna(), "tipo"] = "saiu de NA"
        x.loc[x["depois"].isna(), "tipo"] = "virou NA"
        x["causa"] = "sem causa aqui"
        if v == "return_future_pct":
            x.loc[fonte[muda], "causa"] = "fonte do retorno: " + j.loc[muda & fonte, "return_source_antes"].str.split(";").str[0].str[:40] + " para " + j.loc[muda & fonte, "return_source_depois"].str.split(";").str[0].str[:40]
        if v == DIVIDA:
            x["causa"] = "dívida sem arrendamento"
            x.loc[x["depois"] > x["antes"], "causa"] = "dívida subiu fora das listas"
            x.loc[na_lista[muda], "causa"] = "linha de nota ou de outras obrigações"
        if v not in MERCADO:
            x.loc[outro[muda], "causa"] = "outro documento"
        partes.append(x)
    t = pd.concat(partes, ignore_index=True)
    t["relativo"] = (t["depois"] / t["antes"] - 1).abs()
    t.to_csv(r.saida / "celulas.csv", index=False)
    t.groupby(["variavel", "tipo", "causa"]).agg(celulas=("ticker_depois", "size"), companhias=("company_id", "nunique"), mediana_relativa=("relativo", "median")).reset_index().to_csv(r.saida / "contagens.csv", index=False)
    contabil = t[t["variavel"].isin([*CONTABEIS, DIVIDA]) & t["causa"].isin(["sem causa aqui", "dívida subiu fora das listas"])]
    r.grava("contabil_mudou_no_mesmo_documento", "O documento é o mesmo e o número contábil mudou: por quê?", len(j) * (len(CONTABEIS) + 1), contabil, grave=False)
    r.grava("virou_na", "Que células perderam o valor?", len(j), t[t["tipo"].eq("virou NA")], grave=False)
    mv = t[t["variavel"].eq("market_value") & (t["relativo"] > 0.05)]
    r.grava("valor_de_mercado_mudou", "O valor de mercado mudou mais de 5%: que documento prova?", len(j), mv, grave=False)
    trocou = t[t["variavel"].eq("return_future_pct") & t["causa"].eq("sem causa aqui")]
    r.grava("retorno_mudou_na_mesma_fonte", "O retorno mudou sem trocar de fonte?", len(j), trocou, grave=False)
    volta = j.loc[j["reference_date_depois"] < j["reference_date_antes"], [*CHAVE, "ticker_depois", "reference_date_antes", "reference_date_depois"]]
    r.grava("balanco_ficou_mais_velho", "Alguma formação passou a usar balanço mais velho?", len(j), volta)


def principal(argv=None):
    a = argparse.ArgumentParser()
    for n in ("nova", "anterior", "saida"):
        a.add_argument(f"--{n}", required=True)
    for n in ("auditadas", "universo", "repositorio"):
        a.add_argument(f"--{n}")
    a = a.parse_args(argv)
    nova, antes = ler(a.nova), ler(a.anterior)
    auditadas = pd.read_parquet(a.auditadas, columns=[*CHAVE, "exclusion_reasons"]).assign(signal_date=lambda x: x["signal_date"].astype(str).str[:10]) if a.auditadas else None
    universo = pd.read_parquet(a.universo) if a.universo else None
    r = Relatorio(a.saida)
    print(f"linhas {len(antes)} para {len(nova)}; companhias {antes['company_id'].nunique()} para {nova['company_id'].nunique()}")
    entradas_e_saidas(nova, antes, auditadas, universo, r)
    celulas(nova, antes, listas(a.repositorio), r)
    t = r.fecha("resumo_comparacao.csv")
    return int(t["situacao"].isin(["reprova", "nao_rodou"]).any())


if __name__ == "__main__":
    raise SystemExit(principal())
