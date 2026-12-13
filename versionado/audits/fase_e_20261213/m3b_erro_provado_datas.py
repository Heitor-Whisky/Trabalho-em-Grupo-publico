"""Conferência E2 (fase E, 13/12/2026), M3b: a data da prova de cada linha do erro provado, refeita depois da revisão independente do PR 90.

O que mudou desde a M3 (pc/parte_e2/m3_erro_provado_datas.py), condição A1 e achado M4 do parecer:
- o extrator lê também o número entre parênteses sem prefixo ("ITR 2022-03-31 (114969, entregue em 12/05/2022)", "A v2 (94671, 09/07/2020)",
  "A ata de homologacao do aumento (476068)") e o FRE da tesouraria das conferências T1 ("movimentacao_tesouraria_rad 96890 v4");
- toda data de entrega escrita no texto da linha ao lado de um documento ("entregue em D", "(n, D)", "vN (D)") é um piso da data da prova: o
  documento citado não pode ter sido entregue antes do que o próprio registro escreve (a mesma regra que capitalizacao.entregas_escritas confere);
- o documento citado sem número ("a ata de 29/01/2016, posterior, confirma") entra pela data do ato, que é um piso da entrega, e é listado em
  citados_sem_numero; o ato citado sem número e sem "posterior" só é listado (não muda a data);
- um número com mais de uma data no índice usa a data da mesma companhia e, entre elas, a mais tardia (antes: a mais antiga, sem conferir a
  companhia);
- a fatia do índice com os números citados é gravada (m3b_indice_citados.csv), para a data ser refeita sem o PC;
- o dia seguinte à data de referência de um ITR ou DFP citado com número é um piso (R1 da 2ª conferência: o ITR 2022-06-30 citado sem data
  no índice);
- cada linha leva sha_linha (sha256 de documento, sha256 e motivo), que capitalizacao.ler_erro_provado_datas confere.

A regra é a da decisão do pesquisador de 13/12/2026 ("Corrige, com a data da prova"): a data é a entrega do último documento citado na linha.

Dois modos:
- no PC, com os índices de entrega (o mesmo de M3):
  python -m marketdata conferir --esperar --teto 4 m3b_erro_provado_datas.py <repositorio> <saida_pequena> <saida_grande>
- sem o PC, com a fatia do índice já gravada (ou, na falta dela, as datas por documento da M3):
  python -I m3b_erro_provado_datas.py <repositorio> <saida> --indice <m3b_indice_citados.csv ou m3_erro_provado_datas.csv>
Só leitura dos registros; grava erro_provado_datas.csv no formato do pacote em <saida>.
"""
import calendar
import csv
import glob
import hashlib
import io
import re
import sys
import zipfile
from pathlib import Path

D = r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})"
PREFIXO = re.compile(r"\b(RAD|ID|FRE|ITR|DFP|IPE|comunicado|documento|movimentacao_tesouraria_rad)\s+(\d{3,7})\b")
PACOTE = re.compile(r"[/\\](\d{3,7})\.(?:zip|pdf)")
VERSAO = re.compile(r"\bv\d+\s*\((\d{3,7})\)")
PARENTESES = re.compile(r"\((\d{4,7})(?=\s*[,)]|\s+v\d+)")
INICIO = re.compile(r"^\s*(\d{4,7})\s*[(,]")
IPE_PERTO = re.compile(r"\b(?:[Aa]ta|comunicado|[Ff]ato relevante|IPE|AGE|AGO|RCA)\b[^|;()]{0,60}$")
# a data de entrega escrita no texto (igual a capitalizacao.PADROES_ENTREGA_ESCRITA)
ENTREGAS = [re.compile(r"entregue\s+(?:em\s+)?" + D), re.compile(r"\(\d{3,7}(?:\s+v\d+)?,\s*(?:entregue\s+(?:em\s+)?)?" + D),
            re.compile(r"\bv\d+\s*\(" + D)]
# a data de referência de um ITR ou DFP citado com número ("ITR 2022-06-30 (119548, ..."): o documento só é entregue depois dela
REFERENCIA = re.compile(r"\b(?:ITR|DFP)\s+" + D + r"\s*(?:v\d+\s*)?\(\d{3,7}")
# o documento sem número: um ato com a data, sem número no mesmo trecho
ATO = re.compile(r"\b(?:[Aa]ta|[Cc]omunicado|[Ff]ato relevante)\b(?P<meio>[^|;()\d]{0,40}?)\bde\s+" + D + r"(?P<depois>[^|;]{0,15})")


def iso(texto: str) -> str:
    texto = texto.strip()[:10]
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", texto):
        d, m, a = texto.split("/")
        return f"{a}-{m}-{d}"
    return texto


def ano(n: str) -> bool:
    return len(n) == 4 and 1990 <= int(n) <= 2035


def numeros(texto: str, coluna_documento: bool) -> list:
    """[(número, 'IPE', 'DOC' ou 'QUALQUER')]: ata e comunicado só no índice do IPE; o número entre parênteses sem prefixo perto de ata, comunicado
    ou fato relevante também; o resto entre parênteses procura nos dois."""
    out = []
    for m in PREFIXO.finditer(texto):
        p, n = m.group(1), m.group(2)
        if p not in ("RAD", "ID", "movimentacao_tesouraria_rad") and ano(n):
            continue
        out.append((str(int(n)), "IPE" if p in ("IPE", "comunicado") else "DOC"))
    for m in PACOTE.finditer(texto):
        out.append((str(int(m.group(1))), "IPE" if m.group(0).endswith(".pdf") else "DOC"))
    for m in VERSAO.finditer(texto):
        out.append((str(int(m.group(1))), "DOC"))
    for m in PARENTESES.finditer(texto):
        n = m.group(1)
        if ano(n):
            continue
        antes = texto[max(0, m.start() - 60):m.start()]
        out.append((str(int(n)), "IPE" if IPE_PERTO.search(antes) else "QUALQUER"))
    if coluna_documento:
        out += [(str(int(n)), "DOC") for n in INICIO.findall(texto)]
    # o mesmo número achado por dois caminhos: vale o mais específico
    tipos = {}
    for n, t in out:
        if tipos.get(n) in (None, "QUALQUER"):
            tipos[n] = t
    return sorted(tipos.items())


def entregas_escritas(texto: str) -> list:
    return sorted({iso(m.group(1)) for p in ENTREGAS for m in p.finditer(texto)})


def referencias(texto: str) -> list:
    """O dia seguinte à data de referência de cada ITR ou DFP citado com número: piso da entrega (revisão do PR 90, R1)."""
    from datetime import date, timedelta
    return sorted({(date.fromisoformat(iso(m.group(1))) + timedelta(days=1)).isoformat() for m in REFERENCIA.finditer(texto)})


def atos_sem_numero(texto: str) -> list:
    """[(data, posterior)] dos atos citados sem número; posterior: o texto diz que o ato é posterior (prova citada, data como piso)."""
    return [(iso(m.group(2)), "posterior" in (m.group("depois") or "")) for m in ATO.finditer(texto)]


def sha_linha(r: dict) -> str:
    return hashlib.sha256("\x1f".join([r["documento"] or "", r["sha256"] or "", r["motivo"] or ""]).encode("utf8")).hexdigest()


def fim_do_mes(ano_mes: str) -> str:
    a, m = map(int, ano_mes.split("-"))
    return f"{ano_mes}-{calendar.monthrange(a, m)[1]:02d}"


def cvm(company_id: str):
    m = re.search(r"(\d+)$", company_id or "")
    return str(int(m.group(1))) if m else None


# --- índice ------------------------------------------------------------------------------------------------------------------------------------

def indice_pc() -> list:
    """[{id, entrega, tipo, cvm, fonte}] dos índices do PC (os mesmos da M3, agora com a companhia quando a fonte a traz)."""
    import polars as pl
    projeto = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data")
    motor = Path("C:/motor_execucoes")
    linhas = []
    zips = set()
    for padrao in ["fre_capital_20261207/fre_cia_aberta_*.zip", "*/baixados/*/*_cia_aberta_*.zip", "ff3_v2_24_insumos_20261207/cvm/*/*_cia_aberta_*.zip"]:
        zips |= set(glob.glob(str(motor / padrao)))
    zips |= set(glob.glob(str(projeto / "raw/safras/*/*/*_cia_aberta_*.zip")))
    zips |= set(glob.glob(str(projeto / "audits/*/fontes/fre_cia_aberta_*.zip")))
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
                                       "cvm": str(int(r["CD_CVM"])) if (r.get("CD_CVM") or "").strip().isdigit() else None,
                                       "fonte": "dados_abertos:" + Path(caminho).parent.name + "/" + Path(caminho).name})
        except (zipfile.BadZipFile, KeyError, ValueError):
            continue
    for caminho in sorted(glob.glob(str(motor / "*/baixados/ipe/ipe_cia_aberta_*.zip"))):
        nome = Path(caminho).name.replace(".zip", ".csv")
        with zipfile.ZipFile(caminho) as z:
            for r in csv.DictReader(io.TextIOWrapper(z.open(nome), "latin1"), delimiter=";"):
                for chave in ("numProtocolo", "numSequencia"):
                    m = re.search(chave + r"=(\d+)", r.get("Link_Download") or "")
                    if m and r.get("Data_Entrega"):
                        c = (r.get("Codigo_CVM") or "").strip()
                        linhas.append({"id": str(int(m.group(1))), "entrega": r["Data_Entrega"][:10], "tipo": "IPE",
                                       "cvm": str(int(c)) if c.isdigit() else None, "fonte": "dados_abertos_ipe:" + Path(caminho).name})
    for arquivo in glob.glob(str(motor / "vivo_rodada5/insumos/documents_v16*.parquet")):
        d = pl.read_parquet(arquivo)
        cols = [c for c in ("document_id", "document_type", "filing_date", "company_id") if c in d.columns]
        for r in d.select(cols).drop_nulls(["document_id", "filing_date"]).iter_rows(named=True):
            if str(r["document_id"]).isdigit():
                linhas.append({"id": str(int(r["document_id"])), "entrega": str(r["filing_date"])[:10], "tipo": r.get("document_type"),
                               "cvm": cvm(r.get("company_id")) if r.get("company_id") else None, "fonte": "documents_v16"})
    reg = pl.read_parquet(motor / "rad_versoes_20261024/registro.parquet")
    cols = [c for c in ("sequence", "document_type", "delivered_at", "cvm_code", "company_id") if c in reg.columns]
    for r in reg.select(cols).drop_nulls(["sequence", "delivered_at"]).iter_rows(named=True):
        if str(r["sequence"]).isdigit():
            c = r.get("cvm_code") or (cvm(r["company_id"]) if r.get("company_id") else None)
            linhas.append({"id": str(int(r["sequence"])), "entrega": str(r["delivered_at"])[:10], "tipo": r.get("document_type"),
                           "cvm": str(int(c)) if c is not None and str(c).isdigit() else None, "fonte": "rad_versoes_20261024"})
    return linhas


def indice_gravado(caminho: Path) -> list:
    """A fatia gravada (m3b_indice_citados.csv) ou, na falta dela, as datas por documento da M3 (a mais antiga de cada número, sem companhia)."""
    linhas = []
    with open(caminho, encoding="utf8") as f:
        leitor = csv.DictReader(f)
        if "documentos" not in leitor.fieldnames:
            return [r | {"cvm": r["cvm"] or None, "tipo": r["tipo"] or None} for r in leitor]
        for r in leitor:
            for parte in (r["documentos"] or "").split(" | "):
                if not parte:
                    continue
                i, _onde, entrega, fonte = (parte.split(":", 3) + [None, None, None])[:4]
                if entrega and entrega != "None" and fonte not in ("texto", "None", None):
                    tipo = "IPE" if fonte.startswith("dados_abertos_ipe") else None if fonte == "varias" else "DOC"
                    linhas.append({"id": i, "entrega": entrega, "tipo": tipo, "cvm": None, "fonte": "m3:" + fonte})
    return linhas


# --- datas ---------------------------------------------------------------------------------------------------------------------------------------

def data_do_numero(achados: list, tipo: str, companhia) -> tuple:
    """(entrega, fonte) de um número: os achados do tipo certo; se algum é da companhia da linha, só esses; entre os que ficam, a data mais tardia."""
    ok = [x for x in achados if tipo == "QUALQUER" or not x["tipo"] or (x["tipo"] == "IPE") == (tipo == "IPE")]
    if not ok:
        return None, None
    mesma = [x for x in ok if x["cvm"] is not None and x["cvm"] == companhia]
    outra = [x for x in ok if x["cvm"] is not None and x["cvm"] != companhia]
    if mesma:
        ok = mesma
    elif outra and len(outra) == len(ok):
        return None, "so_de_outra_companhia"
    else:
        ok = [x for x in ok if x["cvm"] is None]
    datas = sorted({x["entrega"] for x in ok})
    fontes = sorted({x["fonte"] for x in ok if x["entrega"] == datas[-1]})
    return datas[-1], fontes[0] + ("" if len(datas) == 1 else f" (de {len(datas)} datas, a mais tardia)")


def datar(repositorio: Path, linhas_indice: list) -> tuple:
    por_id = {}
    for x in linhas_indice:
        por_id.setdefault(x["id"], []).append(x)
    pasta = repositorio / "versionado/live/capitalizacao"
    saida, detalhe, citados_todos = [], [], set()
    for arquivo in ["erro_provado.csv", "erro_provado_dezembro.csv"]:
        with open(pasta / arquivo, encoding="utf8") as f:
            registro = list(csv.DictReader(f))
        for r in registro:
            texto = (r["documento"] or "") + " || " + (r["motivo"] or "")
            companhia = cvm(r["company_id"])
            docs = []
            for onde, t in (("documento", r["documento"] or ""), ("motivo", r["motivo"] or "")):
                for i, tipo in numeros(t, onde == "documento"):
                    citados_todos.add(i)
                    entrega, fonte = data_do_numero(por_id.get(i, []), tipo, companhia)
                    docs.append({"id": i, "onde": onde, "entrega": entrega, "fonte": fonte})
            # o mesmo número na coluna e no motivo conta uma vez
            unicos = {}
            for d in docs:
                u = unicos.setdefault(d["id"], d | {"onde": set()})
                u["onde"].add(d["onde"])
                if d["entrega"] and (not u["entrega"] or d["entrega"] > u["entrega"]):
                    u["entrega"], u["fonte"] = d["entrega"], d["fonte"]
            escritas = entregas_escritas(texto)
            atos = atos_sem_numero(texto)
            pisos = escritas + [a for a, posterior in atos if posterior] + referencias(texto)
            sem_data = sorted(i for i, d in unicos.items() if not d["entrega"])
            com_data = [d["entrega"] for d in unicos.values() if d["entrega"]] + pisos
            data_prova = max(com_data) if com_data else None
            saida.append({"arquivo": arquivo, "company_id": r["company_id"], "ano_mes": r["ano_mes"], "camada": r["camada"],
                          "data_prova": data_prova or "", "documentos_datados": sum(1 for d in unicos.values() if d["entrega"]),
                          "ids_sem_data": " ".join(sem_data), "sha_linha": sha_linha(r)})
            detalhe.append({"arquivo": arquivo, "company_id": r["company_id"], "ano_mes": r["ano_mes"], "camada": r["camada"],
                            "fim_do_mes": fim_do_mes(r["ano_mes"]), "data_prova": data_prova or "",
                            "prova_posterior": bool(data_prova) and data_prova > fim_do_mes(r["ano_mes"]),
                            "entregas_escritas": " ".join(escritas), "atos_sem_numero": " ".join(f"{a}{'*' if p else ''}" for a, p in atos),
                            "documentos": " | ".join(f"{i}:{'+'.join(sorted(d['onde']))}:{d['entrega']}:{d['fonte']}" for i, d in sorted(unicos.items()))})
    fatia = [x for x in linhas_indice if x["id"] in citados_todos]
    return saida, detalhe, fatia


def gravar(caminho: Path, linhas: list, colunas: list) -> None:
    with open(caminho, "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colunas, lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)


COLUNAS = ["arquivo", "company_id", "ano_mes", "camada", "data_prova", "documentos_datados", "ids_sem_data", "sha_linha"]


def main(argv: list) -> None:
    repositorio, saida = Path(argv[0]), Path(argv[1])
    if "--indice" in argv:
        linhas_indice = indice_gravado(Path(argv[argv.index("--indice") + 1]))
    else:
        linhas_indice = indice_pc()
    datas, detalhe, fatia = datar(repositorio, linhas_indice)
    saida.mkdir(parents=True, exist_ok=True)
    gravar(saida / "erro_provado_datas.csv", datas, COLUNAS)
    gravar(saida / "m3b_detalhe.csv", detalhe, list(detalhe[0]))
    fatia = sorted({tuple(x[k] or "" for k in ("id", "entrega", "tipo", "cvm", "fonte")) for x in fatia})
    gravar(saida / "m3b_indice_citados.csv", [dict(zip(("id", "entrega", "tipo", "cvm", "fonte"), x)) for x in fatia],
           ["id", "entrega", "tipo", "cvm", "fonte"])
    posterior = {}
    for d in detalhe:
        posterior.setdefault(d["arquivo"], [0, 0])[d["prova_posterior"]] += 1
    vazias = sum(1 for d in datas if not d["data_prova"])
    print({"linhas": len(datas), "sem_data": vazias, "prova_posterior_por_arquivo": posterior, "indice_citados": len(fatia)})


if __name__ == "__main__":
    main(sys.argv[1:])
