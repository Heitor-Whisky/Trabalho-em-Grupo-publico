"""Conferência E2 (fase E, 13/12/2026), M3: data de entrega da prova de cada linha do erro provado contra o mês da linha (achado 9).

Para cada linha de versionado/live/capitalizacao/erro_provado.csv e erro_provado_dezembro.csv, lê os números de documento citados na coluna
``documento`` e no ``motivo`` (RAD n, ID n, FRE n, n.zip) e procura a data de entrega de cada um nos índices do PC:
- FRE: fre_cia_aberta_AAAA.csv dos dados abertos (todas as versões, ID_DOC e DT_RECEB);
- ITR/DFP: itr/dfp_cia_aberta_AAAA.csv de cada safra de dados abertos (ID_DOC, DT_RECEB), documents_v16 da rodada5 (document_id, filing_date) e o
  registro das versões do RAD (rad_versoes_20261024: sequence, delivered_at).
Um número sem data nesses índices usa a data escrita no próprio motivo ao lado dele ("RAD n, entregue AAAA-MM-DD"), marcada como "texto".

A prova é a data do último documento citado (a prova só fica completa quando todos foram entregues); também se dá a do primeiro e a do
documento da coluna ``documento`` sozinho. Só leitura.

Uso: python -m marketdata conferir --esperar --teto 4 m3_erro_provado_datas.py <repositorio> <saida_pequena> <saida_grande>
"""
import csv
import glob
import io
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

import polars as pl

PROJETO = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data")
MOTOR = Path("C:/motor_execucoes")
# um número de documento: depois de RAD, ID, FRE, ITR, DFP, IPE, comunicado ou documento; o nome de um pacote (n.zip, n.pdf); ou o número que abre a
# coluna documento. Um número de quatro dígitos entre 1990 e 2035 depois de FRE, ITR, DFP, IPE, comunicado ou documento é um ano ("DFP 2018"), não entra.
NUMERO = re.compile(r"\b(RAD|ID|FRE|ITR|DFP|IPE|comunicado|documento)\s+(\d{3,7})\b|[/\\](\d{3,7})\.(?:zip|pdf)|\bv\d+\s*\((\d{3,7})\)")
INICIO = re.compile(r"^\s*(\d{4,7})\s*[(,]")
ENTREGUE = re.compile(r"\b(?:RAD|ID|FRE|ITR|DFP|IPE)\s+(\d{3,7})\b[^|]{0,80}?entregue (?:em )?(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})")


def numeros(texto: str, coluna_documento: bool) -> list:
    """[(número, 'IPE' ou 'DOC')]: o número de uma ata ou comunicado (IPE, n.pdf) só se procura no índice do IPE, e os demais fora dele."""
    out = []
    for m in NUMERO.finditer(texto):
        prefixo, n1, n2 = m.group(1), m.group(2), m.group(3) or m.group(4)  # o 4º: "ITR 2020-03-31 v1 (93460)"
        n = n1 or n2
        if n1 and prefixo not in ("RAD", "ID") and len(n) == 4 and 1990 <= int(n) <= 2035:
            continue
        ipe = prefixo in ("IPE", "comunicado") or m.group(0).endswith(".pdf")
        out.append((str(int(n)), "IPE" if ipe else "DOC"))
    if coluna_documento:
        out += [(str(int(n)), "DOC") for n in INICIO.findall(texto)]
    return out


def _data(texto: str) -> str:
    texto = texto.strip()[:10]
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", texto):
        d, m, a = texto.split("/")
        return f"{a}-{m}-{d}"
    return texto


def indice() -> pl.DataFrame:
    """id (texto, sem zeros à esquerda) -> data de entrega, por fonte."""
    linhas = []
    zips = set()
    for padrao in ["fre_capital_20261207/fre_cia_aberta_*.zip", "*/baixados/*/*_cia_aberta_*.zip", "ff3_v2_24_insumos_20261207/cvm/*/*_cia_aberta_*.zip"]:
        zips |= set(glob.glob(str(MOTOR / padrao)))
    zips |= set(glob.glob(str(PROJETO / "raw/safras/*/*/*_cia_aberta_*.zip")))
    zips |= set(glob.glob(str(PROJETO / "audits/*/fontes/fre_cia_aberta_*.zip")))
    for caminho in sorted(zips):
        nome = Path(caminho).name.replace(".zip", ".csv")
        if not re.fullmatch(r"(fre|itr|dfp)_cia_aberta_\d{4}\.csv", nome):
            continue
        try:
            with zipfile.ZipFile(caminho) as z:
                if nome not in z.namelist():
                    continue
                for r in csv.DictReader(io.TextIOWrapper(z.open(nome), "latin1"), delimiter=";"):
                    if r.get("ID_DOC") and r.get("DT_RECEB"):
                        linhas.append({"id": str(int(r["ID_DOC"])), "entrega": r["DT_RECEB"][:10], "tipo": nome[:3].upper(),
                                       "fonte": "dados_abertos:" + str(Path(caminho).parent.name) + "/" + Path(caminho).name})
        except (zipfile.BadZipFile, KeyError, ValueError):
            continue
    # IPE (atas, comunicados): o número citado é o protocolo (numProtocolo) ou a sequência (numSequencia) do link do RAD
    for caminho in sorted(glob.glob(str(MOTOR / "*/baixados/ipe/ipe_cia_aberta_*.zip"))):
        nome = Path(caminho).name.replace(".zip", ".csv")
        with zipfile.ZipFile(caminho) as z:
            for r in csv.DictReader(io.TextIOWrapper(z.open(nome), "latin1"), delimiter=";"):
                for chave in ("numProtocolo", "numSequencia"):
                    m = re.search(chave + r"=(\d+)", r.get("Link_Download") or "")
                    if m and r.get("Data_Entrega"):
                        linhas.append({"id": str(int(m.group(1))), "entrega": r["Data_Entrega"][:10], "tipo": "IPE", "fonte": "dados_abertos_ipe:" + Path(caminho).name})
    for arquivo in glob.glob(str(MOTOR / "vivo_rodada5/insumos/documents_v16*.parquet")):
        d = pl.read_parquet(arquivo, columns=["document_id", "document_type", "filing_date"]).drop_nulls()
        linhas += [{"id": str(int(i)), "entrega": str(f)[:10], "tipo": t, "fonte": "documents_v16"} for i, t, f in d.iter_rows() if str(i).isdigit()]
    reg = pl.read_parquet(MOTOR / "rad_versoes_20261024/registro.parquet", columns=["sequence", "document_type", "delivered_at"]).drop_nulls()
    linhas += [{"id": str(int(s)), "entrega": str(f)[:10], "tipo": t, "fonte": "rad_versoes_20261024"} for s, t, f in reg.iter_rows() if str(s).isdigit()]
    return pl.DataFrame(linhas).unique()


def meses_depois(fim_mes: date, entrega: str) -> int:
    e = date.fromisoformat(entrega)
    return (e.year - fim_mes.year) * 12 + e.month - fim_mes.month


def main(repositorio: str, saida: str, grande: str) -> None:
    idx = indice()
    por_id = {}
    for i, e, t, f in idx.iter_rows():
        por_id.setdefault(i, []).append((e, t, f))
    out = []
    base = Path(repositorio) / "versionado/live/capitalizacao"
    for arquivo in ["erro_provado.csv", "erro_provado_dezembro.csv"]:
        for n, r in enumerate(csv.DictReader(open(base / arquivo, encoding="utf8"))):
            a, m = map(int, r["ano_mes"].split("-"))
            fim = date(a + (m == 12), m % 12 + 1, 1).toordinal() - 1
            fim_mes = date.fromordinal(fim)
            textos = {"documento": r["documento"], "motivo": r["motivo"]}
            no_texto = {i: _data(d) for t in textos.values() for i, d in ENTREGUE.findall(t)}
            citados = {}
            for onde, t in textos.items():
                for i, tipo in numeros(t, onde == "documento"):
                    citados.setdefault((i, tipo), set()).add(onde)
            docs = []
            for (i, tipo), onde in sorted(citados.items()):
                achados = [x for x in por_id.get(i, []) if (x[1] == "IPE") == (tipo == "IPE")]
                datas = sorted({e for e, _, _ in achados})
                if datas:
                    docs.append({"id": i, "onde": "+".join(sorted(onde)), "entrega": datas[0], "fonte": achados[0][2] if len(datas) == 1 else "varias",
                                 "datas_diferentes": len(datas) > 1})
                elif i in no_texto:
                    docs.append({"id": i, "onde": "+".join(sorted(onde)), "entrega": no_texto[i], "fonte": "texto", "datas_diferentes": False})
                else:
                    docs.append({"id": i, "onde": "+".join(sorted(onde)), "entrega": None, "fonte": None, "datas_diferentes": False})
            com_data = [d["entrega"] for d in docs if d["entrega"]]
            do_documento = [d["entrega"] for d in docs if d["entrega"] and "documento" in d["onde"]]
            ultima = max(com_data) if com_data else None
            sem_data = [d["id"] for d in docs if not d["entrega"]]

            def faixa(e):
                if e is None:
                    return "sem_data"
                return "ate_fim_do_mes" if e <= fim_mes.isoformat() else "depois"
            out.append({"arquivo": arquivo, "linha": n + 2, "company_id": r["company_id"], "ano_mes": r["ano_mes"], "camada": r["camada"],
                        "fim_do_mes": fim_mes.isoformat(), "n_documentos": len(docs), "n_sem_data": len(sem_data), "ids_sem_data": " ".join(sem_data),
                        "primeira_entrega": min(com_data) if com_data else None, "ultima_entrega": ultima,
                        "entrega_coluna_documento": max(do_documento) if do_documento else None,
                        "prova": faixa(ultima) if not sem_data else ("sem_data" if not com_data else faixa(ultima) + "_parcial"),
                        "prova_coluna_documento": faixa(max(do_documento) if do_documento else None),
                        "meses_depois": meses_depois(fim_mes, ultima) if ultima and ultima > fim_mes.isoformat() else 0 if ultima else None,
                        "datas_por_texto": sum(d["fonte"] == "texto" for d in docs),
                        "documentos": " | ".join(f"{d['id']}:{d['onde']}:{d['entrega']}:{d['fonte']}" for d in docs)})
    tabela = pl.DataFrame(out)
    Path(saida).mkdir(parents=True, exist_ok=True)
    tabela.write_csv(Path(saida) / "m3_erro_provado_datas.csv")
    resumo = (tabela.group_by("arquivo", "camada", "prova").len().sort("arquivo", "camada", "prova"))
    resumo.write_csv(Path(saida) / "m3_resumo_por_camada.csv")
    depois = tabela.filter(pl.col("prova").str.starts_with("depois"))
    meses = depois.with_columns(pl.when(pl.col("meses_depois") <= 1).then(pl.lit("1"))
                                .when(pl.col("meses_depois") <= 3).then(pl.lit("2-3"))
                                .when(pl.col("meses_depois") <= 6).then(pl.lit("4-6"))
                                .when(pl.col("meses_depois") <= 12).then(pl.lit("7-12"))
                                .otherwise(pl.lit(">12")).alias("faixa_meses")).group_by("arquivo", "camada", "faixa_meses").len().sort("arquivo", "camada", "faixa_meses")
    meses.write_csv(Path(saida) / "m3_meses_depois.csv")
    depois.sort("camada", "company_id", "ano_mes").write_csv(Path(saida) / "m3_prova_posterior.csv")
    idx.write_parquet(Path(grande) / "m3_indice_entregas.parquet")
    pl.Config.set_tbl_rows(100)
    print(tabela.group_by("arquivo", "prova").len().sort("arquivo", "prova"))
    print(tabela.group_by("arquivo", "prova_coluna_documento").len().sort("arquivo", "prova_coluna_documento"))
    print(resumo)
    print(meses)
    print("índice:", idx.height, "linhas,", idx["id"].n_unique(), "ids")


if __name__ == "__main__":
    main(*sys.argv[1:4])
