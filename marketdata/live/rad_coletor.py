"""Coletor do RAD, o sistema da CVM que guarda cada documento entregue, também as versões substituídas: ``python -m marketdata fontes rad --lista <csv> --saida <pasta>``.

Uma lista com o número sequencial de cada documento basta. O pacote entra inteiro em <saída>/<número>.zip, e <saída>/registro.csv ganha uma linha por pedido, com
situação, causa e sha256. O coletor nunca abre o conteúdo nem executa nada: só confere que o zip está inteiro. Junta o que cerca de 20 scripts de download em
``versionado/audits`` aprenderam (eles ficam como registro das entregas):

- **Um pedido por vez**, com pausa contada do fim do anterior, e um coletor por máquina (trava com o pid do dono).
- **Recusa para na hora**, sem nova tentativa: HTTP 401, 403, 407, 429 ou 503, proxy que nega, redirecionamento, ou página de bloqueio que chega com HTTP 200.
- **Número que não existe** vira um redirecionamento à página de login do próprio RAD. Como um login também pode ser recusa, vale a regra da resposta sem documento, abaixo.
- **HTTP 200 não é documento.** O RAD responde 200 com uma frase curta quando o serviço dele falha. O mesmo documento já deu frases diferentes em horas diferentes, então
  uma resposta dessas não prova que ele não existe: ele é pedido uma vez por execução e, na terceira resposta sem documento, fica fechado, com a causa no registro.
- **Falha do site não conta contra o documento:** rede, HTTP 5xx e "DownloadDocumento.svc is unavailable" são pedidos de novo na execução seguinte.
- **Três respostas ruins seguidas param o coletor.** Pode ser recusa sem marca. A execução seguinte começa pelos documentos ainda não pedidos.
- **Arquivo só aparece inteiro:** grava ao lado, confere o zip (cortado ou corrompido não entra), calcula o sha256 e só então troca o nome.
- **Retomada pelo registro com o sha256 conferido:** arquivo que sumiu ou mudou é baixado de novo, e o que mudou fica guardado com outro nome.
- **Disco:** para com menos de 8 GB livres, antes de pedir.

O sha256 é do pacote recebido. A CVM monta o pacote a cada pedido, e ele pode mudar alguns bytes sem que o documento mude: dois downloads do mesmo número podem ter sha256
diferentes. O endereço, a pausa e o cliente vêm de ``marketdata.sources.cvm.rad_versions``. Este módulo fica fora do fecho de imports da rodada.
"""
from __future__ import annotations

import csv
import io
import re
import shutil
import tempfile
import time
import zlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx

from marketdata.sources.cvm.rad_versions import DOWNLOAD_URL, RadClient
from marketdata.utils.files import acquire_pid_lock, atomic_write_bytes, compute_file_sha256, replace_file, verify_zip_file

COLUNAS_DO_NUMERO = ("id_rad", "doc_id", "document_id", "documento", "sequencia", "sequence")  # os nomes que as listas do projeto já usam
CAMPOS = ["id_rad", "situacao", "causa", "http", "arquivo", "bytes", "sha256", "pedido_em"]
REGISTRO = "registro.csv"
PAUSA = 2.0            # segundos entre o fim de um pedido e o começo do outro
ESPERA_DA_FALHA = 30.0
SEGUIDAS = 3           # respostas ruins seguidas que param o coletor
RESPOSTAS_SEM_DOCUMENTO = 3  # respostas sem documento, uma por execução, que fecham o documento
LIVRE_MINIMO = 8 * 1024 ** 3
RECUSAS = (401, 403, 407, 429, 503)
BLOQUEIO = ("captcha", "robot", "robô", "acesso negado", "access denied", "bloquead", "blocked", "too many requests", "cloudflare", "challenge")
INDISPONIVEL = "downloaddocumento.svc is unavailable"
LOGIN = "/ENETCONSULTA/Shared/Login.aspx"  # para onde o RAD mandou um número que não existe (999999999, em 25/12/2026)
OK, SEM_DOCUMENTO, ZIP_INVALIDO, FALHA, RECUSA = "ok", "sem_documento", "zip_invalido", "falha_do_site", "recusa"
DO_DOCUMENTO = (SEM_DOCUMENTO, ZIP_INVALIDO)


class Parou(RuntimeError):
    """O coletor parou antes do fim da lista; o registro diz até onde foi."""


class _Cliente(RadClient):
    """O cliente do RAD com um pedido só por chamada, sem seguir redirecionamento, e a pausa contada do fim do pedido."""

    def __init__(self, transport=None, sleep=time.sleep):
        super().__init__(min_interval=PAUSA, transport=transport, sleep=sleep)
        self.client.follow_redirects = False
        self.client.headers["User-Agent"] = "Mozilla/5.0 (compatible; pesquisa-academica)"

    def pedir(self, numero: str) -> httpx.Response:
        self._wait()
        try:
            return self.client.get(DOWNLOAD_URL.format(sequence=numero))
        finally:
            self._last = time.monotonic()


def ler_lista(caminho: Path) -> list[str]:
    """Os números da lista, sem repetição e na ordem dela. Aceita uma das colunas de COLUNAS_DO_NUMERO ou um arquivo só com os números, sem cabeçalho."""
    texto = Path(caminho).read_text(encoding="utf-8-sig")
    primeira = texto.split("\n", 1)[0]
    linhas = [r for r in csv.reader(io.StringIO(texto), delimiter=";" if ";" in primeira else ",") if any(c.strip() for c in r)]
    if not linhas:
        raise ValueError(f"lista vazia: {caminho}")
    cabecalho = [c.strip().lower() for c in linhas[0]]
    if len(cabecalho) == 1 and cabecalho[0].isdecimal():
        coluna = 0
    else:
        achadas = [i for i, c in enumerate(cabecalho) if c in COLUNAS_DO_NUMERO]
        if len(achadas) != 1:
            raise ValueError(f"a lista precisa de exatamente uma coluna com o número sequencial do documento ({', '.join(COLUNAS_DO_NUMERO)}); cabeçalho lido: {', '.join(cabecalho)}")
        coluna, linhas = achadas[0], linhas[1:]
    numeros = [r[coluna].strip() if coluna < len(r) else "" for r in linhas]
    if ruins := [n for n in numeros if not re.fullmatch(r"[0-9]{1,12}", n) or int(n) == 0]:
        raise ValueError(f"número de documento fora do formato em {len(ruins)} linha(s): {ruins[:5]}")
    if not numeros:
        raise ValueError(f"lista sem documento: {caminho}")
    return list(dict.fromkeys(str(int(n)) for n in numeros))


def ler_registro(caminho: Path) -> list[dict]:
    with open(caminho, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _abrir_registro(caminho: Path) -> None:
    """Deixa o registro terminado numa linha inteira, com cabeçalho: a última linha que uma queda cortou sai, e o pedido dela é refeito."""
    inteiro = caminho.read_bytes() if caminho.exists() else b""
    inteiro = inteiro[:inteiro.rfind(b"\n") + 1]
    cabecalho = (",".join(CAMPOS) + "\n").encode()
    if inteiro and inteiro.split(b"\n", 1)[0].strip() != cabecalho.strip():
        raise ValueError(f"{caminho} não é um registro deste coletor; use outra pasta de saída")
    atomic_write_bytes(caminho, inteiro or cabecalho)


def _anotar(caminho: Path, linha: dict) -> None:
    with open(caminho, "a", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, CAMPOS, lineterminator="\n").writerow(linha | {"causa": " ".join(linha["causa"].split())})


def julgar(resposta: httpx.Response) -> tuple[str, str]:
    """(situação, causa) de uma resposta do RAD, antes de conferir o zip."""
    http, destino = resposta.status_code, resposta.headers.get("location", "")
    if http == 302 and destino.startswith(LOGIN):
        return SEM_DOCUMENTO, "o RAD manda à página de login, como faz com um número que não existe"
    if http in RECUSAS or 300 <= http < 400:
        return RECUSA, f"HTTP {http}" + (f" para {destino[:120]}" if destino else "")
    if http >= 500:
        return FALHA, f"HTTP {http}"
    corpo = resposta.content
    if http == 200 and corpo.startswith(b"PK\x03\x04"):
        return OK, ""
    texto = " ".join(re.sub(r"<[^>]*>", " ", corpo[:20000].decode("utf-8", "replace")).split())
    bruto = corpo[:20000].decode("utf-8", "replace").lower()  # a marca pode estar dentro de uma etiqueta
    if marcas := [m for m in BLOQUEIO if m in bruto]:
        return RECUSA, f"página de bloqueio ({', '.join(marcas)}): {texto[:200]}"
    if INDISPONIVEL in bruto:
        return FALHA, f"serviço da CVM indisponível: {texto[:200]}"
    return SEM_DOCUMENTO, f"HTTP {http} sem pacote zip: {texto[:200] or 'resposta vazia'}"


def _zip_inteiro(caminho: Path) -> bool:
    try:
        return verify_zip_file(caminho)
    except (zlib.error, EOFError, NotImplementedError, RuntimeError):  # o conteúdo não abre: conta como inválido
        return False


def _guardar(destino: Path, corpo: bytes) -> str | None:
    """sha256 do pacote gravado, ou None quando o zip não está inteiro (e nada fica no destino)."""
    parcial = destino.with_name(destino.name + ".parcial")
    atomic_write_bytes(parcial, corpo)
    if not _zip_inteiro(parcial):
        parcial.unlink()
        return None
    sha256 = compute_file_sha256(parcial)
    if destino.exists():  # mudou desde o registro: nada é apagado
        replace_file(destino, destino.with_name(f"{destino.stem}.mudou_{compute_file_sha256(destino)[:12]}.zip"))
    replace_file(parcial, destino)
    return sha256


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _coletar(numeros: list[str], saida: Path, cliente: _Cliente, livre, dormir) -> dict:
    registro = saida / REGISTRO
    _abrir_registro(registro)
    ultimo, negativas = {}, Counter()
    for r in ler_registro(registro):
        ultimo[r["id_rad"]] = r
        negativas[r["id_rad"]] += r["situacao"] in DO_DOCUMENTO
    prontos, faltam = set(), []
    for n in numeros:
        pacote, r = saida / f"{n}.zip", ultimo.get(n)
        if pacote.exists() and r and r["situacao"] == OK and compute_file_sha256(pacote) == r["sha256"]:
            prontos.add(n)
        elif pacote.exists() and not (r and r["situacao"] == OK) and _zip_inteiro(pacote):  # queda entre o arquivo e o registro, ou pasta de um coletor antigo
            _anotar(registro, {"id_rad": n, "situacao": OK, "causa": "já estava na pasta, sem pedido", "http": "", "arquivo": pacote.name, "bytes": pacote.stat().st_size,
                               "sha256": compute_file_sha256(pacote), "pedido_em": _agora()})
            prontos.add(n)
        elif negativas[n] < RESPOSTAS_SEM_DOCUMENTO:
            faltam.append(n)
    print(f"lista {len(numeros)} | já na pasta {len(prontos)} | a pedir {len(faltam)}", flush=True)
    faltam.sort(key=lambda n: n in ultimo)  # os nunca pedidos primeiro
    parou, ruins = None, 0
    for i, n in enumerate(faltam, 1):
        if (sobra := livre(saida)) < LIVRE_MINIMO:
            parou = f"só {sobra / 1024 ** 3:.1f} GB livres no disco (mínimo {LIVRE_MINIMO / 1024 ** 3:.0f})"
            break
        linha = {"id_rad": n, "http": "", "arquivo": "", "bytes": "", "sha256": "", "pedido_em": _agora()}
        try:
            resposta = cliente.pedir(n)
            situacao, causa = julgar(resposta)
            linha |= {"http": resposta.status_code, "bytes": len(resposta.content)}
        except httpx.ProxyError as erro:
            situacao, causa = RECUSA, f"o proxy negou: {str(erro)[:200]}"
        except httpx.HTTPError as erro:  # rede, tempo esgotado ou conexão cortada no meio do arquivo
            situacao, causa = FALHA, f"{type(erro).__name__}: {str(erro)[:200]}"
        if situacao == OK:
            sha256 = _guardar(saida / f"{n}.zip", resposta.content)
            if sha256:
                linha |= {"arquivo": f"{n}.zip", "sha256": sha256}
            else:
                situacao, causa = ZIP_INVALIDO, "zip cortado, corrompido ou vazio"
        _anotar(registro, linha | {"situacao": situacao, "causa": causa})
        print(f"{i}/{len(faltam)} {n} {situacao} {causa}".rstrip(), flush=True)
        if situacao == RECUSA:
            parou = f"o RAD recusou o documento {n}: {causa}"
            break
        if situacao == OK:
            prontos.add(n)
            ruins = 0
            continue
        negativas[n] += situacao in DO_DOCUMENTO
        if situacao == FALHA or n not in ultimo:  # um documento que já não veio antes não diz nada novo sobre o site
            ruins += 1
        if ruins >= SEGUIDAS:
            parou = f"{SEGUIDAS} respostas ruins seguidas; a última, no documento {n}: {causa}"
            break
        if situacao == FALHA and i < len(faltam):
            dormir(ESPERA_DA_FALHA)
    fechados = [n for n in numeros if n not in prontos and negativas[n] >= RESPOSTAS_SEM_DOCUMENTO]
    return {"lista": len(numeros), "ok": len(prontos), "sem_documento": fechados, "pendentes": len(numeros) - len(prontos) - len(fechados), "parou": parou, "registro": str(registro)}


def coletar(lista: Path, saida: Path, transport=None, dormir=time.sleep, livre=lambda pasta: shutil.disk_usage(pasta).free, trava: Path | None = None) -> dict:
    """Baixa o que falta da lista e devolve o resumo; ``parou`` traz o motivo quando a lista não foi até o fim."""
    numeros = ler_lista(lista)
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    trava = trava or Path(tempfile.gettempdir()) / "marketdata_rad.lock"
    try:
        acquire_pid_lock(trava)
    except FileExistsError as erro:
        raise Parou(f"outro coletor do RAD está rodando nesta máquina ({trava})") from erro
    try:
        cliente = _Cliente(transport, dormir)
        try:
            return _coletar(numeros, saida, cliente, livre, dormir)
        finally:
            cliente.close()
    finally:
        trava.unlink(missing_ok=True)


def executar(args) -> int:
    if args.lista is None or args.saida is None:
        print("fontes rad pede --lista <csv> e --saida <pasta>", flush=True)
        return 2
    try:
        resumo = coletar(args.lista, args.saida)
    except Parou as erro:
        print(f"PAROU: {erro}", flush=True)
        return 3
    except (ValueError, FileNotFoundError) as erro:
        print(str(erro), flush=True)
        return 2
    print(f"ok {resumo['ok']} de {resumo['lista']} | sem documento {len(resumo['sem_documento'])} {' '.join(resumo['sem_documento'])}".rstrip()
          + f" | falta pedir {resumo['pendentes']} | registro em {resumo['registro']}", flush=True)
    if resumo["parou"]:
        print(f"PAROU: {resumo['parou']}", flush=True)
        return 3
    return 1 if resumo["pendentes"] else 0
