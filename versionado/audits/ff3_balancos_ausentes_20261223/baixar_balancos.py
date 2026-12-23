"""Baixa do RAD da CVM os ITR/DFP de uma lista fechada e guarda só o quadro da composição do capital de cada um (chave "documentos_extra" da FF3).

    python -I baixar_balancos.py --lista baixar_todos_afetados.csv --sha256-lista <sha256> --saida C:/motor_execucoes/ff3_documentos_extra_20261223

O pacote da CVM (uns 6 MB) fica só na memória. Em <saida>/docs entra um zip pequeno, <código>_<entrega>_<ITR|DFP>_<ID>.zip, com os XML que o e02 lê:
ComposicaoCapital* e FormularioDemonstracaoFinanceira* (ou, no formato de um XML só, o XML inteiro). <saida>/manifesto.csv registra, por documento, o sha256 do
pacote original, o do zip guardado e a situação. Pode ser interrompido e retomado: o que já está no manifesto como "ok" não é pedido de novo. Nada é apagado."""
import argparse
import csv
import hashlib
import io
import re
import shutil
import threading
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
CAMPOS = ["doc_id", "company_id", "tipo_doc", "versao", "data_ref", "entrega", "situacao", "tentativas", "bytes_pacote", "sha256_pacote", "arquivo", "sha256_arquivo"]
GUARDAR = re.compile(r"(ComposicaoCapital.*|FormularioDemonstracaoFinanceira.*|\d{6}(ITR|DFP)\d{2}-\d{2}-\d{4}v\d+)\.xml", re.IGNORECASE)
LIVRE_MINIMO = 8 * 1024 ** 3
LIMITE = 400 * 1024 ** 2


def xmls(conteudo, nivel=0):
    """Os XML que o e02 lê: [(nome, bytes)]. O .itr/.dfp de dentro do pacote continua um zip dentro do zip, como no original, só com os XML guardados."""
    saida = []
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            nome = info.filename.replace("\\", "/").split("/")[-1]
            if nome.lower().endswith((".itr", ".dfp")) and nivel == 0:
                if dentro := xmls(z.read(info), 1):
                    saida.append((nome, compactar(dentro)))
            elif GUARDAR.fullmatch(nome) and info.file_size <= LIMITE:
                saida.append((nome, z.read(info)))
    return saida


def compactar(arquivos):
    """Zip com data fixa: os mesmos XML dão sempre o mesmo sha256."""
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in arquivos:
            z.writestr(zipfile.ZipInfo(nome, (1980, 1, 1, 0, 0, 0)), conteudo, zipfile.ZIP_DEFLATED)
    return memoria.getvalue()


def tem_quadro(arquivos):
    for nome, conteudo in arquivos:
        if conteudo[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
                if tem_quadro([(n, z.read(n)) for n in z.namelist()]):
                    return True
        elif re.search(rb"<QuantidadeAcaoOrdinariaCapitalIntegralizado>|<CaptalIntegralizado>", conteudo):
            return True
    return False


def pedir(doc_id):
    with urllib.request.urlopen(urllib.request.Request(URL.format(doc_id), headers={"User-Agent": "Mozilla/5.0 (compatible; pesquisa-academica)"}), timeout=180) as r:
        return r.read()


def baixar(linha, docs, tentativas, pedir=pedir, dormir=time.sleep):
    registro = {c: linha.get(c, "") for c in CAMPOS}
    for n in range(1, tentativas + 1):
        registro["tentativas"] = n
        try:
            pacote = pedir(linha["doc_id"])
            registro.update(bytes_pacote=len(pacote), sha256_pacote=hashlib.sha256(pacote).hexdigest())
            arquivos = xmls(pacote)
        except Exception as erro:       # rede, serviço da CVM fora do ar ou resposta que não é zip: espera e tenta de novo
            registro["situacao"] = "falhou: " + type(erro).__name__
            if n < tentativas:
                dormir(5 * n)
            continue
        registro["situacao"] = "ok" if tem_quadro(arquivos) else "sem_composicao"
        if arquivos:
            conteudo = compactar(arquivos)
            nome = f"{linha['company_id'][-6:]}_{linha['entrega']}_{linha['tipo_doc']}_{linha['doc_id']}.zip"
            parcial = docs / (nome + ".parcial")
            parcial.write_bytes(conteudo)
            parcial.replace(docs / nome)
            registro.update(arquivo="docs/" + nome, sha256_arquivo=hashlib.sha256(conteudo).hexdigest())
        return registro
    return registro


def ler_lista(arquivo, sha256):
    conteudo = Path(arquivo).read_bytes()
    if sha256 not in (hashlib.sha256(conteudo).hexdigest(), hashlib.sha256(conteudo.replace(b"\r\n", b"\n")).hexdigest()):
        raise SystemExit("a lista não é a autorizada (sha256 diferente)")
    linhas = list(csv.DictReader(io.StringIO(conteudo.decode("utf-8-sig"))))
    for r in linhas:
        if not (r["doc_id"].isdigit() and re.fullmatch(r"BR_CVM_\d{6}", r["company_id"]) and r["tipo_doc"] in ("ITR", "DFP") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["entrega"])):
            raise SystemExit(f"linha fora do formato: {r}")
    if len({r["doc_id"] for r in linhas}) != len(linhas):
        raise SystemExit("documento repetido na lista")
    return linhas


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--lista", required=True)
    p.add_argument("--sha256-lista", required=True)
    p.add_argument("--saida", required=True, type=Path)
    p.add_argument("--paralelo", type=int, default=4)
    p.add_argument("--tentativas", type=int, default=4)
    a = p.parse_args()
    linhas = ler_lista(a.lista, a.sha256_lista)
    docs, manifesto = a.saida / "docs", a.saida / "manifesto.csv"
    docs.mkdir(parents=True, exist_ok=True)
    feitos = set()
    if manifesto.exists():
        with open(manifesto, encoding="utf-8", newline="") as f:
            feitos = {r["doc_id"] for r in csv.DictReader(f) if r["situacao"] in ("ok", "sem_composicao")}
    else:
        with open(manifesto, "w", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, CAMPOS, lineterminator="\n").writeheader()
    faltam, trava, parar = [r for r in linhas if r["doc_id"] not in feitos], threading.Lock(), threading.Event()
    print(f"lista {len(linhas)} | feitos {len(feitos)} | faltam {len(faltam)}", flush=True)
    conta, inicio = {}, time.time()

    def um(linha):
        if parar.is_set():
            return
        if shutil.disk_usage(a.saida).free < LIVRE_MINIMO:
            parar.set()
            print("parou: menos de 8 GB livres no disco", flush=True)
            return
        registro = baixar(linha, docs, a.tentativas)
        with trava:
            with open(manifesto, "a", encoding="utf-8", newline="") as f:
                csv.DictWriter(f, CAMPOS, lineterminator="\n").writerow(registro)
            chave = registro["situacao"].split(":")[0]
            conta[chave] = conta.get(chave, 0) + 1
            n = sum(conta.values())
            if n % 100 == 0:
                print(f"{n}/{len(faltam)} {conta} {(time.time() - inicio) / 60:.0f} min", flush=True)

    with ThreadPoolExecutor(a.paralelo) as ex:
        list(ex.map(um, faltam))
    print(f"fim: {conta}", flush=True)


if __name__ == "__main__":
    main()
