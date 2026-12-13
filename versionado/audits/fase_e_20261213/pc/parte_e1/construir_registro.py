"""E1: monta registro_deslistagem.csv a partir das decisões lidas, do registro de downloads e do índice IPE.

Uso: python -I -X utf8 construir_registro.py <fila.csv> <decisoes.psv> <registro_downloads.txt> <pasta_ipe> <saida_dir>

- documento: nome do arquivo baixado (data_tipo_protocolo), mais o link de download da CVM;
- sha256: do arquivo baixado (registro_downloads.txt), conferido único por protocolo;
- publicado_em: Data_Entrega do índice IPE, pelo protocolo.
Escreve registro_deslistagem.csv (só as janelas com decisão) e fontes_e1.csv (todas as linhas de prova)."""
import csv
import io
import re
import sys
import zipfile
from pathlib import Path

import polars as pl

REGISTRY_COLUMNS = ["company_id", "formation_date", "simbolo_b3", "tipo", "valor_dinheiro", "relacao_troca",
                    "simbolo_incorporadora", "documento", "sha256", "publicado_em"]
TIPOS = {"dinheiro", "troca", "sem_valor", "sem_documento"}


def protocolo(nome: str) -> str:
    m = re.search(r"(\d+)$", nome)
    assert m, nome
    return m.group(1)


def indice_ipe(pasta: str) -> dict[str, str]:
    datas: dict[str, str] = {}
    for p in sorted(Path(pasta).glob("ipe_cia_aberta_*.zip")):
        z = zipfile.ZipFile(p)
        for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1"), delimiter=";"):
            link = r.get("Link_Download", "")
            m = re.search(r"numProtocolo=(\d+)", link) or re.search(r"NumeroProtocoloEntrega=(\d+)", link)
            prot = m.group(1) if m else r.get("Protocolo_Entrega", "")
            if prot:
                datas[prot] = min(datas.get(prot, r["Data_Entrega"]), r["Data_Entrega"])
    return datas


def main(fila, decisoes, downloads, pasta_ipe, saida):
    f = pl.read_csv(fila, infer_schema=False)
    d = pl.read_csv(decisoes, separator="|", quote_char=None, infer_schema=False)
    assert d["company_id"].is_unique().all(), "decisão duplicada"
    assert set(d["tipo"]) <= TIPOS, set(d["tipo"]) - TIPOS

    shas: dict[tuple[str, str], set[str]] = {}
    links: dict[tuple[str, str], str] = {}
    for linha in Path(downloads).read_text(encoding="utf-8").splitlines():
        cia, nome, sha, url = linha.split("|")[:4]
        chave = (cia, protocolo(nome))
        shas.setdefault(chave, set()).add(sha)
        links[chave] = url
    # documentos de outra companhia (ex.: Dommo, arquivado pela PRIO) ficam na pasta da companhia da janela
    datas = indice_ipe(pasta_ipe)

    linhas = []
    for r in d.iter_rows(named=True):
        cia, doc = r["company_id"], r["documento"]
        assert doc, cia
        prot = protocolo(doc)
        s = shas.get((cia, prot))
        assert s and len(s) == 1, (cia, doc, s)
        assert prot in datas, (cia, doc, "protocolo fora do índice IPE")
        linhas.append({**r, "sha256": next(iter(s)), "publicado_em": datas[prot], "link": links[(cia, prot)]})
    dec = pl.DataFrame(linhas)

    reg = (f.select("company_id", "formation_date", "simbolo_b3")
           .join(dec, on="company_id", how="inner")
           .with_columns((pl.col("documento") + " " + pl.col("link")).alias("documento"))
           .select(REGISTRY_COLUMNS)
           .sort("company_id", "formation_date"))
    assert reg.height == d.height, (reg.height, d.height)
    assert reg.select("company_id", "formation_date").is_unique().all()
    # troca precisa de relação e incorporadora; dinheiro precisa de valor
    assert reg.filter((pl.col("tipo") == "troca") & (pl.col("relacao_troca").is_null() | pl.col("simbolo_incorporadora").is_null())).height == 0
    assert reg.filter((pl.col("tipo") == "dinheiro") & pl.col("valor_dinheiro").is_null()).height == 0
    Path(saida).mkdir(parents=True, exist_ok=True)
    reg.write_csv(Path(saida) / "registro_deslistagem.csv")
    dec.select("company_id", "tipo", "documento", "sha256", "publicado_em", "link", "observacao").sort("company_id").write_csv(
        Path(saida) / "decisoes_e1.csv")
    print(reg.group_by("tipo").len().sort("tipo").rows())
    print(reg.height, "linhas")


if __name__ == "__main__":
    main(*sys.argv[1:])
