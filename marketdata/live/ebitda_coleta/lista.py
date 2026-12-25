"""A lista do EBITDA divulgado a ler (coleta 6b), refeita a cada painel novo. Nenhum valor é lido aqui: só se diz que documentos abrir.

Quando nem a DFC nem a DVA dão uma depreciação aceita, o EBITDA fica vazio, e a companhia pode tê-lo divulgado no release do resultado.

  python -m marketdata.live.ebitda_coleta.lista --painel <painel.parquet> --base <base_principal.parquet> --documentos <documentos.parquet>
      --ipe <pasta dos ipe_cia_aberta_AAAA.zip> --saida <pasta nova>

--painel      painel largo da visão da época (painel_fundamentos, ou analytical_wide de uma rodada)
--base        a base principal do mesmo painel: as linhas dela vêm primeiro na lista (na_base)
--documentos  entregas de DFP e ITR com a data de recebimento: documentos.parquet de extrair_cvm.py (auditoria da Base 4.0)
--ipe         o índice dos documentos avulsos (IPE) nos dados abertos da CVM

Veio de versionado/audits/ebitda_6b_20261224/medir_vazias.py, com as mesmas regras de escolha; com os mesmos insumos, as duas listas saem iguais.
O que era só estimativa de ganho (taxas da 6a, soma de quatro trimestres, causa pela linhagem) ficou lá.

Saída: documentos_dezembro.csv (o exercício, que o contrato da 6a já cobre), documentos_trimestres.csv (março, junho e setembro) e resumo.json. O que já
foi lido sai da lista de dezembro: toda coleta versionada em versionado/audits/ebitda_*/coleta_final/coleta.csv conta, também a linha lida sem achar valor.
"""
import argparse
import io
import json
import zipfile
from datetime import timedelta
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256
from marketdata.utils.paths import portable, project_root

K = ["company_id", "reference_date"]
LEITURAS = "versionado/audits/ebitda_*/coleta_final/coleta.csv"
INGLES = r"ingl[eê]s|\ben\b|english|earnings|results|\b[1-4]q\d\d"
FONTES = {"Press-release": "release", "Demonstrações Financeiras Anuais Completas": "df_anual"}
MEDIDAS = [f"{v}_{m}" for m in ("ttm", "quarter") for v in ("ebitda", "ebit", "dda_dva", "dda_dfc_candidate", "ebitda_estimated")]
IPE = ["Codigo_CVM", "Categoria", "Tipo", "Data_Entrega", "Data_Referencia", "Assunto", "Versao", "Protocolo_Entrega", "Link_Download"]


def dia(c):
    return pl.col(c).cast(pl.String).str.slice(0, 10)


def exigir(nome, tem, precisa):
    if falta := [c for c in precisa if c not in tem]:
        raise SystemExit(f"ERRO: {nome} sem as colunas {falta}")


def ler(caminho, colunas):
    exigir(caminho, pl.read_parquet_schema(caminho), colunas)
    return pl.read_parquet(caminho, columns=colunas)


def grupo(medida):
    """divergencia: DVA lida, e a DVA e a DFC discordam em mais de 1% ou a estimativa também parou (ela só para, com DVA lida, em conflito
    conhecido entre as fontes). so_estimado: há estimativa e as fontes não discordam. sem_fonte: sem DVA. sem_ebit: sem
    ele não há com que conferir o divulgado. Vazio (null) quando a célula já tem EBITDA."""
    a, b = pl.col(f"dda_dva_{medida}"), pl.col(f"dda_dfc_candidate_{medida}")
    dif = (a - b).abs() / pl.max_horizontal(a.abs(), b.abs())
    est = pl.col(f"ebitda_estimated_{medida}").is_not_null()
    return (pl.when(pl.col(f"ebitda_{medida}").is_not_null()).then(None).when(pl.col(f"ebit_{medida}").is_null()).then(pl.lit("sem_ebit"))
            .when(a.is_not_null() & (~est | (dif > 0.01).fill_null(False))).then(pl.lit("divergencia"))
            .when(est).then(pl.lit("so_estimado")).otherwise(pl.lit("sem_fonte")))


def painel(caminho, base, documentos):
    w = ler(caminho, K + MEDIDAS).with_columns(dia("reference_date"))
    if repetidas := w.height - w.select(K).n_unique():
        raise SystemExit(f"ERRO: {caminho} tem {repetidas} linhas com companhia e data repetidas")
    b = ler(base, K).with_columns(dia("reference_date")).unique().with_columns(na_base=pl.lit(True))
    d = (ler(documentos, ["company_id", "DT_REFER", "DT_RECEB"]).select("company_id", reference_date=dia("DT_REFER"), r=dia("DT_RECEB"))
         .group_by(K).agg(entrega=pl.col("r").min().str.to_date()))
    return (w.select(*K, grupo=grupo("ttm"), grupo_tri=grupo("quarter")).join(b, on=K, how="left").join(d, on=K, how="left")
            .with_columns(pl.col("na_base").fill_null(False), dezembro=pl.col("reference_date").str.ends_with("12-31"), fim=pl.col("reference_date").str.to_date()))


def ipe(pasta, primeiro, ultimo):
    """Os releases e as demonstrações anuais do índice da CVM. Para sem o arquivo de um ano do painel: a lista sairia curta sem aviso."""
    achados = {f.stem[-4:]: f for f in sorted(Path(pasta).glob("ipe_cia_aberta_*.zip"))}
    anos = range(primeiro.year, (ultimo + timedelta(days=1)).year + 1)  # o documento de dezembro é entregue no ano seguinte
    if falta := [a for a in anos if str(a) not in achados]:
        raise SystemExit(f"ERRO: {pasta} sem o ipe_cia_aberta de {falta}")
    partes = []
    for f in achados.values():
        with zipfile.ZipFile(f) as z:
            texto = z.read(z.namelist()[0]).decode("latin1").encode()
        t = pl.read_csv(io.BytesIO(texto), separator=";", infer_schema=False, quote_char=None)
        exigir(f, t.columns, IPE)
        partes.append(t.select(IPE).filter((pl.col("Categoria") == "Dados Econômico-Financeiros") & pl.col("Tipo").is_in(list(FONTES))))
    assunto = pl.col("Assunto").fill_null("")
    return pl.concat(partes).select(
        company_id=pl.format("BR_CVM_{}", pl.col("Codigo_CVM").str.zfill(6)), fonte=pl.col("Tipo").replace_strict(FONTES, return_dtype=pl.String),
        entregue=dia("Data_Entrega").str.to_date(), referencia=dia("Data_Referencia").str.to_date(strict=False), assunto=assunto,
        versao="Versao", protocolo="Protocolo_Entrega", link="Link_Download",
        ingles=assunto.str.to_lowercase().str.contains(INGLES)).unique("link", keep="first", maintain_order=True)


def candidatos(w, i):
    """Documentos do período de cada linha: referência no fim do período (até 85 dias depois, antes do trimestre seguinte) e entrega em até 181
    dias no exercício (a janela da 6a) ou 120 no trimestre. A demonstração anual só serve para dezembro."""
    j = w.select(*K, "fim", "dezembro", "entrega", "na_base").join(i, on="company_id")
    prazo, ref = (pl.col("entregue") - pl.col("fim")).dt.total_days(), (pl.col("referencia") - pl.col("fim")).dt.total_days()
    j = j.filter((prazo >= 1) & (prazo <= pl.when(pl.col("dezembro")).then(181).otherwise(120)) & (ref >= -5) & (ref < 85)
                 & ((pl.col("fonte") == "release") | pl.col("dezembro")))
    return j.with_columns(conhecido=(pl.col("entregue") <= pl.col("entrega")).fill_null(False))


def escolher(d):
    """O que baixar: os releases em português (o inglês só sem eles); a demonstração anual só quando não há release."""
    d = d.with_columns(tem_rel=(pl.col("fonte") == "release").any().over(K), pt=(~pl.col("ingles")).any().over([*K, "fonte"]))
    return d.filter(((pl.col("fonte") == "release") | ~pl.col("tem_rel")) & (~pl.col("ingles") | ~pl.col("pt")))


def ja_lidas(arquivos):
    """Os exercícios que alguma coleta já leu, com ou sem valor achado."""
    partes = []
    for f in arquivos:
        t = pl.read_csv(f, infer_schema=False)
        exigir(f, t.columns, ["company_id", "exercicio"])
        partes.append(t.select("company_id", reference_date=pl.col("exercicio") + "-12-31"))
    return pl.concat(partes).unique()


def contar(q):
    return {"celulas": q.height, "companhias": q["company_id"].n_unique(), "na_amostra": int(q["na_base"].sum())}


def listar(painel_, base, documentos, pasta_ipe, saida, leituras=None):
    """Grava as duas listas e o resumo em ``saida`` (pasta nova) e devolve o resumo. ``leituras``: por padrão, todas as versionadas (LEITURAS)."""
    saida = Path(saida)
    if saida.exists():
        raise SystemExit(f"ERRO: --saida já existe: {saida}")
    leituras = sorted(project_root().glob(LEITURAS)) if leituras is None else leituras
    if not leituras:
        raise SystemExit(f"ERRO: nenhuma leitura versionada em {LEITURAS}")
    w, lidas = painel(painel_, base, documentos), ja_lidas(leituras)
    if not w.height:
        raise SystemExit(f"ERRO: {painel_} não tem linhas")
    i = ipe(pasta_ipe, w["fim"].min(), w["fim"].max())
    dezembro = w.filter((pl.col("grupo") == "divergencia") & pl.col("dezembro"))
    trimestres = w.filter((pl.col("grupo_tri") == "divergencia") & ~pl.col("dezembro"))
    estimado = w.filter((pl.col("grupo") == "so_estimado") & pl.col("dezembro"))
    r = {"painel": portable(painel_), "painel_sha256": compute_file_sha256(Path(painel_)), "base": portable(base), "leituras": [portable(f) for f in leituras], "linhas_do_painel": w.height,
         "vazias_12_meses": {g: contar(w.filter(pl.col("grupo") == g)) for g in ("divergencia", "so_estimado", "sem_fonte", "sem_ebit")},
         "dezembro": contar(dezembro) | {"ja_lidas": dezembro.join(lidas, on=K, how="semi").height}, "trimestres": contar(trimestres),
         # fora da lista: o divulgado também viria antes da estimativa, e o pesquisador ainda não pediu estes documentos
         "dezembro_so_estimado": contar(estimado) | {"documentos": escolher(candidatos(estimado.join(lidas, on=K, how="anti"), i)).height}}
    saida.mkdir(parents=True)
    for nome, alvo in (("documentos_dezembro", dezembro.join(lidas, on=K, how="anti")), ("documentos_trimestres", trimestres)):
        d = escolher(candidatos(alvo, i)).sort(~pl.col("na_base"), pl.col("fonte") != "release", "reference_date", "company_id", "protocolo", "link",
                                               descending=[False, False, True, False, False, False])
        d.select(*K, "fonte", "na_base", "referencia", "entregue", conhecido_na_entrega="conhecido", versao="versao", assunto="assunto",
                 protocolo="protocolo", link="link").write_csv(saida / f"{nome}.csv")
        r[nome] = {"documentos": d.height, "na_amostra": int(d["na_base"].sum()), "celulas": d.select(K).n_unique(),
                   "por_fonte": dict(sorted(d.group_by("fonte").len().iter_rows()))}
    (saida / "resumo.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return r


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m marketdata.live.ebitda_coleta.lista", description="Que documentos ler para o EBITDA que o painel deixou vazio.")
    p.add_argument("--painel", required=True, help="painel largo da visão da época")
    p.add_argument("--base", required=True, help="base principal do mesmo painel")
    p.add_argument("--documentos", required=True, help="documentos.parquet de extrair_cvm.py, com a data de recebimento de cada DFP e ITR")
    p.add_argument("--ipe", required=True, metavar="PASTA", help="pasta com os ipe_cia_aberta_AAAA.zip da CVM")
    p.add_argument("--saida", required=True, metavar="PASTA", help="pasta nova")
    a = p.parse_args(argv)
    print(json.dumps(listar(a.painel, a.base, a.documentos, a.ipe, a.saida), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
