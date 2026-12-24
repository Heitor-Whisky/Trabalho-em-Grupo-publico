"""Quantas células de EBITDA de 12 meses o divulgado poderia preencher, e que documentos teriam de ser lidos (coleta 6b). Só leitura.

Uso: python medir_vazias.py --painel <painel.parquet> --base <base_principal.parquet> --documentos <documentos.parquet> --ipe <pasta dos zips>
         --saida <pasta> [--linhagem <linhagem_pit.parquet>]

--painel      painel largo da visão da época (analytical_wide ou painel_fundamentos)
--documentos  saída de extrair_cvm.py da auditoria da Base 4.0 (entregas de DFP e ITR, com a data de recebimento)
--ipe         ipe_cia_aberta_<ano>.zip dos dados abertos da CVM
--linhagem    com ela, a causa sai de reasons; sem ela, sai dos valores do painel (ver LEIA_ME.md)
"""
import argparse
import io
import json
import zipfile
from pathlib import Path

import polars as pl

K = ["company_id", "reference_date"]
RAIZ = Path(__file__).resolve().parents[3]
COLETA_6A = RAIZ / "versionado/audits/ebitda_divulgado_calibracao_20261129/coleta_final/coleta.csv"
DIVERGENCIA = {"known_DVA_DFC_scope_divergence", "known_YTD_DVA_DFC_scope_divergence", "secondary_DDA_source_quality_conflict"}
INGLES = r"ingl[eê]s|\ben\b|english|earnings|results|\b[1-4]q\d\d"
MB = {"release": 2.44, "df_anual": 3.83}  # média por arquivo na 6a (downloads*.csv): 155 releases e 158 demonstrações


def dia(c):
    return pl.col(c).cast(pl.String).str.slice(0, 10)


def grupo(medida):
    """divergencia: DVA lida, e a DVA e a DFC discordam em mais de 1% nos 12 meses ou a estimativa também parou (ela só para, com DVA lida, em
    conflito conhecido entre as fontes). so_estimado: há estimativa e as fontes não discordam. sem_fonte: sem DVA."""
    a, b = pl.col(f"dda_dva_{medida}"), pl.col(f"dda_dfc_candidate_{medida}")
    dif = (a - b).abs() / pl.max_horizontal(a.abs(), b.abs())
    est = pl.col(f"ebitda_estimated_{medida}").is_not_null()
    vazia = pl.col(f"ebitda_{medida}").is_null() & pl.col(f"ebit_{medida}").is_not_null()
    return (pl.when(~vazia).then(None).when(a.is_not_null() & (~est | (dif > 0.01).fill_null(False))).then(pl.lit("divergencia"))
            .when(est).then(pl.lit("so_estimado")).otherwise(pl.lit("sem_fonte")))


def painel(args):
    b = pl.read_parquet(args.base).with_columns(dia("reference_date")).group_by(K).len("linhas_base")
    d = pl.read_parquet(args.documentos).select("company_id", reference_date=dia("DT_REFER"), r=dia("DT_RECEB")).group_by(K).agg(pl.col("r").min().alias("entrega"))
    w = pl.read_parquet(args.painel).with_columns(dia("reference_date"))
    w = w.with_columns(grupo=grupo("ttm"), grupo_tri=grupo("quarter")).join(b, on=K, how="left").join(d, on=K, how="left")
    return w.with_columns(na_base=pl.col("linhas_base").is_not_null(), dezembro=pl.col("reference_date").str.ends_with("12-31"),
                          fim=pl.col("reference_date").str.to_date())


def ipe(pasta):
    partes = []
    for f in sorted(Path(pasta).glob("ipe_cia_aberta_*.zip")):
        with zipfile.ZipFile(f) as z:
            texto = z.read(z.namelist()[0]).decode("latin1").encode()
        partes.append(pl.read_csv(io.BytesIO(texto), separator=";", infer_schema=False, quote_char=None))
    i = pl.concat(partes, how="diagonal")
    fonte = {"Press-release": "release", "Demonstrações Financeiras Anuais Completas": "df_anual"}
    return i.filter((pl.col("Categoria") == "Dados Econômico-Financeiros") & pl.col("Tipo").is_in(list(fonte))).select(
        company_id=pl.format("BR_CVM_{}", pl.col("Codigo_CVM").str.zfill(6)), fonte=pl.col("Tipo").replace_strict(fonte),
        entregue=dia("Data_Entrega").str.to_date(), referencia=dia("Data_Referencia").str.to_date(strict=False), assunto=pl.col("Assunto").fill_null(""),
        versao="Versao", protocolo="Protocolo_Entrega", link="Link_Download",
        ingles=pl.col("Assunto").fill_null("").str.to_lowercase().str.contains(INGLES)).unique("link")


def candidatos(w, i):
    """Documentos do período de cada linha: referência no fim do período (até 85 dias depois, antes do trimestre seguinte) e entrega em até 181
    dias no exercício (a janela da 6a) ou 120 no trimestre. A demonstração anual só serve para dezembro."""
    j = w.select(*K, "fim", "dezembro", "entrega", "na_base").join(i, on="company_id")
    prazo, ref = (pl.col("entregue") - pl.col("fim")).dt.total_days(), (pl.col("referencia") - pl.col("fim")).dt.total_days()
    j = j.filter((prazo >= 1) & (prazo <= pl.when(pl.col("dezembro")).then(181).otherwise(120)) & (ref >= -5) & (ref < 85)
                 & ((pl.col("fonte") == "release") | pl.col("dezembro")))
    return j.with_columns(conhecido=(pl.col("entregue") <= pl.col("entrega").str.to_date()).fill_null(False))


def escolher(d):
    """O que baixar: os releases em português (o inglês só sem eles); a demonstração anual só quando não há release."""
    d = d.with_columns(tem_rel=(pl.col("fonte") == "release").any().over(K), pt=(~pl.col("ingles")).any().over([*K, "fonte"]))
    return d.filter(((pl.col("fonte") == "release") | ~pl.col("tem_rel")) & (~pl.col("ingles") | ~pl.col("pt")))


def discordam(medida="ttm"):
    a, b = pl.col(f"dda_dva_{medida}"), pl.col(f"dda_dfc_candidate_{medida}")
    return ((a - b).abs() / pl.max_horizontal(a.abs(), b.abs()) > 0.01).fill_null(False)


def taxas(w, docs, nome="divergencia"):
    """Na 6a, nas linhas do grupo: quantas deram valor sem ajuste, com e sem release, e quantos desses valores entram pela regra (o par a 1% ou a
    faixa de metade da menor a dobro da maior D&A)."""
    c = pl.read_csv(COLETA_6A, infer_schema=False).select("company_id", reference_date=pl.col("exercicio") + "-12-31",
                                                          valor=pl.col("cvm_valor_reais").cast(float, strict=False))
    x = c.join(w.filter(pl.col("grupo") == nome), on=K).join(docs.filter(pl.col("fonte") == "release").select(K).unique().with_columns(release=pl.lit(True)), on=K, how="left")
    x = x.with_columns(pl.col("release").fill_null(False), implicita=pl.col("valor") - pl.col("ebit_ttm"))
    fontes = ["dda_dva_ttm", "dda_dfc_candidate_ttm"]
    par = pl.any_horizontal([((pl.col("implicita") - pl.col(f)).abs() <= 0.01 * pl.col("valor").abs()).fill_null(False) for f in fontes])
    menor, maior = pl.min_horizontal(fontes), pl.max_horizontal(fontes)
    faixa = (menor >= 0) & (pl.col("implicita") >= 0.5 * menor) & (pl.col("implicita") <= 2 * maior)
    x = x.with_columns(entra=pl.col("valor").is_not_null() & (par | faixa))
    conta = lambda q: {"lidos_na_6a": q.height, "com_valor": q["valor"].drop_nulls().len(), "entram": int(q["entra"].sum())}
    return {"com_release": conta(x.filter("release")), "sem_release": conta(x.filter(~pl.col("release")))}


def soma_de_quatro(w, i):
    """Março, junho e setembro: a soma dos quatro trimestres existe se cada trimestre já tem EBITDA ou tem release do período."""
    tem = candidatos(w, i).filter(pl.col("fonte") == "release").select(K).unique().with_columns(rel=pl.lit(True))
    q = w.join(tem, on=K, how="left").select("company_id", x="fim", ok=pl.col("ebitda_quarter").is_not_null() | pl.col("rel").fill_null(False))
    t = w.filter((pl.col("grupo") == "divergencia") & ~pl.col("dezembro")).select("company_id", "fim", "na_base")
    for k in range(4):
        t = t.with_columns(x=pl.col("fim").dt.offset_by(f"-{3 * k}mo").dt.month_end()).join(q.rename({"ok": f"ok{k}"}), on=["company_id", "x"], how="left").drop("x")
    return t.filter(pl.all_horizontal([pl.col(f"ok{k}").fill_null(False) for k in range(4)]))


def main():
    p = argparse.ArgumentParser()
    for n in ("painel", "base", "documentos", "ipe", "saida"):
        p.add_argument("--" + n, required=True)
    p.add_argument("--linhagem")
    args = p.parse_args()
    w, i = painel(args), ipe(args.ipe)
    if args.linhagem:
        lin = pl.scan_parquet(args.linhagem).filter(pl.col("variable") == "ebitda_ttm").select("company_id", dia("reference_date"), "reasons").collect()
        w = w.join(lin, on=K, how="left").with_columns(causa_divergencia=pl.col("reasons").list.set_intersection(sorted(DIVERGENCIA)).list.len().fill_null(0) > 0)
    conta = lambda q: {"celulas": q.height, "companhias": q["company_id"].n_unique(), "na_amostra": int(q["na_base"].sum()),
                       "companhias_na_amostra": q.filter("na_base")["company_id"].n_unique()}
    vazias = w.filter(pl.col("ebitda_ttm").is_null())
    dv = w.filter(pl.col("grupo") == "divergencia")
    r = {"linhas_do_painel": w.height, "linhas_na_amostra": int(w["na_base"].sum()), "vazias": conta(vazias), "sem_ebit": conta(vazias.filter(pl.col("grupo").is_null()))}
    r |= {g: conta(w.filter(pl.col("grupo") == g)) for g in ("divergencia", "so_estimado", "sem_fonte")}
    r["divergencia_dezembro"], r["divergencia_mar_jun_set"] = conta(dv.filter("dezembro")), conta(dv.filter(~pl.col("dezembro")))
    r["trimestre_divergencia"] = conta(w.filter(pl.col("grupo_tri") == "divergencia"))
    if args.linhagem:
        r["divergencia_como_causa_da_celula"] = conta(vazias.filter("causa_divergencia"))
        r["divergencia_como_causa_dezembro"] = conta(vazias.filter(pl.col("causa_divergencia") & pl.col("dezembro")))
        provada = vazias.filter(pl.col("causa_divergencia") | ((pl.col("grupo") == "divergencia") & discordam()))
        r["divergencia_provada"], r["divergencia_provada_dezembro"] = conta(provada), conta(provada.filter("dezembro"))
        # o que sobra do grupo: ou as fontes diferem e outra causa foi gravada antes, ou a divergência não está provada
        resto = dv.filter(~pl.col("causa_divergencia"))
        for nome, q in (("outra_causa_e_fontes_diferem", resto.filter(discordam())), ("divergencia_nao_provada", resto.filter(~discordam()))):
            r[nome], r[nome + "_dezembro"] = conta(q), conta(q.filter("dezembro"))
    dz = dv.filter("dezembro")
    lidas = pl.read_csv(COLETA_6A, infer_schema=False).select("company_id", reference_date=pl.col("exercicio") + "-12-31")
    docs = candidatos(dz, i)
    r["taxas_6a"] = taxas(w, docs)
    por = docs.group_by(K).agg(release=(pl.col("fonte") == "release").any(), release_conhecido=((pl.col("fonte") == "release") & pl.col("conhecido")).any(),
                               df_conhecida=((pl.col("fonte") == "df_anual") & pl.col("conhecido")).any())
    dz = dz.join(por, on=K, how="left").with_columns(pl.col("release", "release_conhecido", "df_conhecida").fill_null(False), algum=pl.col("release").is_not_null())
    t = {k: v["entram"] / v["lidos_na_6a"] for k, v in r["taxas_6a"].items()}
    for nome, q in (("todas", dz), ("na_amostra", dz.filter("na_base"))):
        rel, sem = q.filter("release"), q.filter(pl.col("algum") & ~pl.col("release"))
        # na época só conta o documento entregue até a entrega da própria DFP
        r["dezembro_" + nome] = {"com_release": rel.height, "so_demonstracao": sem.height, "sem_documento": q.height - rel.height - sem.height,
                                 "release_ate_a_dfp": int(rel["release_conhecido"].sum()), "demonstracao_ate_a_dfp": int(sem["df_conhecida"].sum()),
                                 "ganho_esperado": round(t["com_release"] * rel.height + t["sem_release"] * sem.height),
                                 "ganho_esperado_na_epoca": round(t["com_release"] * rel["release_conhecido"].sum() + t["sem_release"] * sem["df_conhecida"].sum())}
    # o último recurso também preenche a célula que hoje só tem estimativa: quanto a mais haveria para ler em dezembro
    so = w.filter((pl.col("grupo") == "so_estimado") & pl.col("dezembro"))
    docs_so = candidatos(so, i)
    r["so_estimado_dezembro"] = conta(so) | {"com_release": docs_so.filter(pl.col("fonte") == "release").select(K).n_unique(), "documentos": escolher(docs_so.join(lidas, on=K, how="anti")).height,
                                             "taxas_6a": taxas(w, docs_so, "so_estimado")}
    s = soma_de_quatro(w, i)
    r["mar_jun_set_com_os_quatro_trimestres_ao_alcance"] = conta(s)
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    fase1 = escolher(docs.join(lidas, on=K, how="anti"))
    tri = w.filter((pl.col("grupo_tri") == "divergencia") & ~pl.col("dezembro"))
    fase2 = escolher(candidatos(tri, i))
    for nome, d in (("documentos_dezembro", fase1), ("documentos_trimestres", fase2)):
        d = d.sort(~pl.col("na_base"), pl.col("fonte") != "release", "reference_date", "company_id", "protocolo", "link", descending=[False, False, True, False, False, False])
        d.select("company_id", "reference_date", "fonte", "na_base", "referencia", "entregue", conhecido_na_entrega="conhecido", versao="versao", assunto="assunto",
                 protocolo="protocolo", link="link").write_csv(saida / f"{nome}.csv")
        fontes = dict(d.group_by("fonte").len().iter_rows())
        r[nome] = {"documentos": d.height, "na_amostra": int(d["na_base"].sum()), "linhas": d.select(K).n_unique(), "linhas_na_amostra": d.filter("na_base").select(K).n_unique(),
                   "por_fonte": fontes, "gb_estimado": round(sum(MB[k] * n for k, n in fontes.items()) / 1000, 1)}
    (saida / "resumo.json").write_text(json.dumps(r, ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
