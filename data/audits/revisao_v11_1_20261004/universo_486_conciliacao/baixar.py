"""Baixa o FCA (formulário cadastral) da CVM de 2010 a 2015 para fontes/ e registra cada download em fontes.json.

Uso (da raiz do projeto, com rede):
    python data/audits/revisao_v11_1_20261004/universo_486_conciliacao/baixar.py

Os FCA de 2016 a 2026 não são baixados: o script de conciliação lê as cópias já registradas em
data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/fontes (sha256 conferido contra o fontes.json do E12).
Se o arquivo já estiver registrado com o mesmo sha256 em disco, não baixa de novo. Um ano ausente no servidor (HTTP 404)
é registrado como ausente, sem abortar. Limite de 50 MB por arquivo.
"""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
import hashlib
import json
import urllib.error
import urllib.request

PASTA = Path(__file__).resolve().parent
FONTES = PASTA / "fontes"
REGISTRO = PASTA / "fontes.json"
LIMITE_ARQ = 50 * 1024 * 1024
UA = "Mozilla/5.0 (pesquisa academica; leitura de fonte publica)"
URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_{ano}.zip"


def carregar():
    return json.loads(REGISTRO.read_text(encoding="utf8")) if REGISTRO.exists() else []


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def baixar(ano):
    FONTES.mkdir(parents=True, exist_ok=True)
    reg = carregar()
    arquivo = f"fca_cia_aberta_{ano}.zip"
    destino = FONTES / arquivo
    antigos = [r for r in reg if r["arquivo"] == f"fontes/{arquivo}" and r.get("sha256")]
    if antigos and destino.exists() and sha256(destino) == antigos[-1]["sha256"]:
        print("ja registrado", arquivo, antigos[-1]["sha256"])
        return
    url = URL.format(ano=ano)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    agora = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            cabec = dict(r.headers)
            dados = r.read(LIMITE_ARQ + 1)
    except urllib.error.HTTPError as erro:
        reg.append({"url": url, "arquivo": f"fontes/{arquivo}", "sha256": None, "bytes": 0, "consultado_em": agora,
                    "http_status": erro.code, "descricao": f"FCA de {ano}: ausente no servidor"})
        REGISTRO.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf8")
        print("ausente", arquivo, erro.code)
        return
    if len(dados) > LIMITE_ARQ:
        raise SystemExit(f"arquivo acima de 50 MB: {url}")
    destino.write_bytes(dados)
    modificado = cabec.get("Last-Modified")
    modificado_iso = parsedate_to_datetime(modificado).astimezone(timezone.utc).isoformat() if modificado else None
    reg.append({"url": url, "arquivo": f"fontes/{arquivo}", "sha256": hashlib.sha256(dados).hexdigest(),
                "bytes": len(dados), "consultado_em": agora, "http_last_modified": modificado_iso,
                "content_type": cabec.get("Content-Type"),
                "descricao": f"CVM dados abertos: FCA (formulário cadastral) de {ano}, todas as companhias"})
    REGISTRO.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf8")
    print("baixado", arquivo, reg[-1]["sha256"], len(dados))


if __name__ == "__main__":
    for ano in range(2010, 2016):
        baixar(ano)
