"""Baixa do RAD da CVM os ITR/DFP de uma lista fechada e guarda só o quadro da composição do capital de cada um (chave "documentos_extra" da FF3).

    python -I baixar_balancos.py --lista lista_7687.csv --sha256-lista <sha256> --saida C:/motor_execucoes/ff3_documentos_extra_20261223

O pacote da CVM (uns 5 MB) fica só na memória, ou inteiro em --pacotes, a pasta de backup no Google Drive (decisão do pesquisador de 23/12/2026: arquivo que
possa servir de novo é guardado; antes das 10h desse dia os pacotes foram descartados). O sha256_pacote do manifesto confere essa cópia. Em <saida>/docs entra um zip pequeno, <código>_<entrega>_<ITR|DFP>_<ID>.zip, com os XML que o e02 lê:
ComposicaoCapital* e FormularioDemonstracaoFinanceira* (ou, no formato de um XML só, o XML inteiro). <saida>/manifesto.csv registra, por documento, o sha256 do
pacote original, o do zip guardado e a situação. O documento em que a companhia, o tipo ou a data do XML não são os da lista fica como "divergente" em
<saida>/divergentes, que a cadeia não lê. Pode ser interrompido e retomado: o que já está no manifesto como "ok" não é pedido de novo. Sai com erro enquanto
restar documento sem baixar. Nada é apagado.

A identidade do documento é o sha256_arquivo. O sha256_pacote só registra o que veio naquele pedido: a CVM monta o pacote a cada vez, e ele muda alguns bytes sem
que os XML mudem."""
import argparse
import csv
import hashlib
import io
import re
import shutil
import sys
import threading
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
CAMPOS = ["doc_id", "company_id", "tipo_doc", "versao", "data_ref", "entrega", "situacao", "divergencia", "tentativas", "bytes_pacote", "sha256_pacote", "arquivo", "sha256_arquivo"]
GUARDAR = re.compile(r"(ComposicaoCapital.*|FormularioDemonstracaoFinanceira.*|\d{6}(ITR|DFP)\d{2}-\d{2}-\d{4}v\d+)\.xml", re.IGNORECASE)
LIVRE_MINIMO = 8 * 1024 ** 3
LIVRE_COM_PACOTES = 10 * 1024 ** 3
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
    """Zip sem compressão e com data fixa: os mesmos XML dão o mesmo sha256 em qualquer máquina (o DEFLATE muda com a versão da zlib)."""
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_STORED) as z:
        for nome, conteudo in arquivos:
            info = zipfile.ZipInfo(nome, (1980, 1, 1, 0, 0, 0))
            info.create_system = 0         # o padrão muda entre Windows (0) e Linux (3)
            z.writestr(info, conteudo, zipfile.ZIP_STORED)
    return memoria.getvalue()


def abertos(arquivos):
    """Os XML de arquivos, com os do .itr/.dfp de dentro."""
    for nome, conteudo in arquivos:
        if conteudo[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
                yield from [(n, z.read(n)) for n in z.namelist()]
        else:
            yield nome, conteudo


def tem_quadro(arquivos):
    return any(re.search(rb"<QuantidadeAcaoOrdinariaCapitalIntegralizado>|<CaptalIntegralizado>", c) for _, c in abertos(arquivos))


def divergencias(arquivos, linha):
    """O que o formulário do pacote diz diferente da lista: companhia, tipo e data de referência. Campo que nenhum formulário traz também conta."""
    lidos = {"company_id": set(), "tipo_doc": set(), "data_ref": set()}
    for nome, conteudo in abertos(arquivos):
        if m := re.fullmatch(r"FormularioDemonstracaoFinanceira(ITR|DFP)\.xml", nome):
            lidos["tipo_doc"].add(m.group(1))
            if c := re.search(rb"<CodigoCvm>([\d-]+)</CodigoCvm>", conteudo):
                lidos["company_id"].add("BR_CVM_" + c.group(1).decode().replace("-", "").zfill(6))
            if (d := re.search(rb"<DataReferenciaDocumento>(\d{4}-\d{2}-\d{2})", conteudo)) and not d.group(1).startswith(b"0001"):
                lidos["data_ref"].add(d.group(1).decode())
    return ";".join(f"{k}={'|'.join(sorted(v)) or 'ausente'}" for k, v in lidos.items() if v != {linha[k]})


def pedir(doc_id):
    with urllib.request.urlopen(urllib.request.Request(URL.format(doc_id), headers={"User-Agent": "Mozilla/5.0 (compatible; pesquisa-academica)"}), timeout=180) as r:
        return r.read()


def guardar(destino, conteudo):
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    parcial.write_bytes(conteudo)
    parcial.replace(destino)


def esperar_espaco(pasta, dormir=time.sleep, livre=lambda p: shutil.disk_usage(p).free):
    """Com os pacotes indo para o Google Drive, a fila de envio ocupa o disco local: espera ela andar, até uma hora, antes de baixar mais."""
    for _ in range(120):
        if livre(pasta) >= LIVRE_COM_PACOTES:
            return
        dormir(30)


def baixar(linha, docs, tentativas, pedir=pedir, dormir=time.sleep, pacotes=None):
    registro = {c: linha.get(c, "") for c in CAMPOS}
    nome = f"{linha['company_id'][-6:]}_{linha['entrega']}_{linha['tipo_doc']}_{linha['doc_id']}.zip"
    for n in range(1, tentativas + 1):
        registro["tentativas"] = n
        try:
            pacote = pedir(linha["doc_id"])
            registro.update(bytes_pacote=len(pacote), sha256_pacote=hashlib.sha256(pacote).hexdigest())
            arquivos = xmls(pacote)
            if pacotes:
                guardar(pacotes / linha["entrega"][:4] / nome, pacote)
        except Exception as erro:       # rede, serviço da CVM fora do ar ou resposta que não é zip: espera e tenta de novo
            registro["situacao"] = "falhou: " + type(erro).__name__
            if n < tentativas:
                dormir(5 * n)
            continue
        registro["divergencia"] = divergencias(arquivos, linha)
        registro["situacao"] = "sem_composicao" if not tem_quadro(arquivos) else "divergente" if registro["divergencia"] else "ok"
        if arquivos:
            conteudo = compactar(arquivos)
            pasta = docs.parent / "divergentes" if registro["situacao"] == "divergente" else docs
            guardar(pasta / nome, conteudo)
            registro.update(arquivo=f"{pasta.name}/{nome}", sha256_arquivo=hashlib.sha256(conteudo).hexdigest())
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
    p.add_argument("--pacotes", type=Path, help="pasta de backup (Google Drive) que recebe o pacote inteiro, em <ano da entrega>/")
    a = p.parse_args()
    linhas = ler_lista(a.lista, a.sha256_lista)
    docs, manifesto = a.saida / "docs", a.saida / "manifesto.csv"
    docs.mkdir(parents=True, exist_ok=True)
    feitos = set()
    if manifesto.exists():
        with open(manifesto, encoding="utf-8", newline="") as f:
            feitos = {r["doc_id"] for r in csv.DictReader(f) if r["situacao"] in ("ok", "sem_composicao", "divergente")}
    else:
        with open(manifesto, "w", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, CAMPOS, lineterminator="\n").writeheader()
    faltam, trava, parar = [r for r in linhas if r["doc_id"] not in feitos], threading.Lock(), threading.Event()
    print(f"lista {len(linhas)} | feitos {len(feitos)} | faltam {len(faltam)}", flush=True)
    conta, inicio = {}, time.time()

    def um(linha):
        if parar.is_set():
            return
        if a.pacotes:
            esperar_espaco(a.saida)
        if shutil.disk_usage(a.saida).free < LIVRE_MINIMO:
            parar.set()
            print("parou: menos de 8 GB livres no disco", flush=True)
            return
        registro = baixar(linha, docs, a.tentativas, pacotes=a.pacotes)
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
    restam = len(faltam) - sum(n for k, n in conta.items() if k != "falhou")
    print(f"fim: {conta} | restam {restam}", flush=True)
    return 1 if restam else 0


if __name__ == "__main__":
    sys.exit(main())
