"""E03: fonte primária do dividendo da JHSF3 com ex em 10/11/2014 (janela da formação de 30/09/2014).

Executar da raiz do projeto (P314):
    python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/fonte_jhsf3.py

- Lê o índice IPE 2014 da CVM já baixado por outra pasta de evidências (E15_fontes_primarias/fontes/ipe_cia_aberta_2014.zip;
  só leitura; o sha256 é registrado) e lista os documentos da JHSF Participações (código CVM 20605) de 15/10 a 30/11/2014.
- Baixa do RAD/CVM os documentos do período que tratam de dividendos (se ainda não estiverem em fontes/) e registra cada um
  em fontes.json (url, arquivo, sha256, consultado_em UTC, data_disponibilidade = Data_Entrega no IPE, descrição).
- Extrai o texto (pdftotext -layout) e procura o valor por ação do registro da B3 e as datas; grava fonte_jhsf3.json.
Grava somente nesta pasta.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding="utf-8")
O = Path(__file__).resolve().parent
ROOT = Path.cwd()
FONTES = O / "fontes"
REGISTRO = O / "fontes.json"
IPE_LOCAL = ROOT / "data/audits/revisao_v11_20261004/evidencias/E15_fontes_primarias/fontes/ipe_cia_aberta_2014.zip"
IPE_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2014.zip"
CD_CVM = 20605
PERIODO = ("2014-10-15", "2014-11-30")
LIMITE_ARQUIVO, LIMITE_TEMA = 50 * 1024 * 1024, 300 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}
POPPLER = Path(r"C:\Users\hcarr\AppData\Local\Microsoft\WinGet\Packages\oschwartz10612.Poppler_Microsoft.Winget.Source_8wekyb3d8bbwe"
               r"\poppler-25.07.0\Library\bin\pdftotext.exe")
# Registro da B3 (eventos_b3_20261002, código JHSF): dividendo de R$ 0,011570416 por ON, data com 07/11/2014, aprovação 07/11/2014.
VALOR_B3 = "0,011570416"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def agora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def registro() -> list[dict]:
    return json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else []


def salvar(itens: list[dict]) -> None:
    REGISTRO.write_text(json.dumps(sorted(itens, key=lambda d: d["arquivo"]), ensure_ascii=False, indent=2), encoding="utf-8")


def baixar(url: str, arquivo: str, descricao: str, data_disp: str | None, extras: dict) -> dict:
    FONTES.mkdir(exist_ok=True)
    destino = FONTES / arquivo
    reg = registro()
    anterior = next((d for d in reg if d["arquivo"] == f"fontes/{arquivo}"), None)
    if not destino.exists():
        r = requests.get(url, headers=UA, timeout=180)
        r.raise_for_status()
        if len(r.content) > LIMITE_ARQUIVO:
            raise RuntimeError("arquivo acima de 50 MB")
        if sum(p.stat().st_size for p in FONTES.glob("*")) + len(r.content) > LIMITE_TEMA:
            raise RuntimeError("limite de 300 MB do tema")
        destino.write_bytes(r.content)
        consultado = agora()
        http = {k.lower(): v for k, v in r.headers.items() if k.lower() in ("content-type", "content-length", "content-disposition", "last-modified")}
        http.update(status=r.status_code, url_final=r.url)
    else:
        consultado = anterior["consultado_em"] if anterior else agora()
        http = anterior.get("http", {}) if anterior else {}
    item = {"url": url, "arquivo": f"fontes/{arquivo}", "bytes": destino.stat().st_size, "sha256": sha256(destino),
            "consultado_em": consultado, "data_disponibilidade": data_disp, "descricao": descricao, "http": http, **extras}
    salvar([d for d in reg if d["arquivo"] != item["arquivo"]] + [item])
    return item


def ipe() -> list[dict]:
    z = zipfile.ZipFile(IPE_LOCAL)
    txt = z.read("ipe_cia_aberta_2014.csv").decode("latin1")
    rows = list(csv.reader(io.StringIO(txt), delimiter=";", quoting=csv.QUOTE_NONE))
    h = rows[0]
    out = []
    for r in rows[1:]:
        if len(r) < len(h):
            continue
        d = dict(zip(h, r))
        try:
            if int(d["Codigo_CVM"]) != CD_CVM:
                continue
        except ValueError:
            continue
        if PERIODO[0] <= d["Data_Entrega"] <= PERIODO[1]:
            out.append(d)
    return sorted(out, key=lambda d: d["Data_Entrega"])


def texto(pdf: Path) -> str:
    exe = shutil.which("pdftotext") or (str(POPPLER) if POPPLER.exists() else None)
    if exe is None:
        raise RuntimeError("pdftotext não encontrado")
    return subprocess.run([exe, "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def main() -> None:
    docs = ipe()
    for d in docs:
        print(d["Data_Entrega"], "|", d["Categoria"], "|", d["Tipo"], "|", d["Assunto"][:150], "|", d["Protocolo_Entrega"])
    alvo = [d for d in docs if re.search(r"(?i)dividend|provento|juros sobre", d["Assunto"] + " " + d["Tipo"] + " " + d["Categoria"])]
    resultado = {"ipe_local": str(IPE_LOCAL.relative_to(ROOT)).replace("\\", "/"), "ipe_local_sha256": sha256(IPE_LOCAL), "ipe_url": IPE_URL,
                 "documentos_periodo": [{k: d[k] for k in ("Data_Entrega", "Categoria", "Tipo", "Especie", "Assunto", "Protocolo_Entrega", "Link_Download")}
                                        for d in docs], "baixados": []}
    for d in alvo:
        # O IPE 2014 não preenche Protocolo_Entrega; o protocolo vem do link do RAD (numProtocolo).
        prot = d["Protocolo_Entrega"] or re.search(r"numProtocolo=(\d+)", d["Link_Download"]).group(1)
        nome = f"JHSF3_RAD_IPE_{prot}_ata_rca_{d['Data_Entrega'].replace('-', '')}.pdf"
        item = baixar(d["Link_Download"], nome,
                      f"JHSF Participações (CVM 20605) - {d['Categoria']} / {d['Tipo']} / {d['Especie']}: {d['Assunto'][:200]} (IPE 2014, protocolo {prot})",
                      d["Data_Entrega"], {"ticker": "JHSF3", "base_data_disponibilidade": "Data_Entrega do documento no índice IPE 2014 da CVM",
                                          "protocolo_ipe": prot})
        pdf = O / item["arquivo"]
        t = texto(pdf)
        (O / "textos").mkdir(exist_ok=True)
        (O / "textos" / (pdf.stem + ".txt")).write_text(t, encoding="utf-8")
        plano = re.sub(r"\s+", " ", t)
        trechos = {}
        for rotulo, padrao in {"valor_b3": re.escape(VALOR_B3), "valor_curto": r"0,01157\d*", "data_com": r"07\s*(?:/|de)\s*(?:11|novembro)\s*(?:/|de)\s*2014",
                               "ex": r"(?i)ex[- ]?dividendos?", "dividend": r"(?i)dividendos?", "total": r"R\$\s?[\d\.]+,\d{2}"}.items():
            m = [plano[max(0, x.start() - 200): x.end() + 200] for x in re.finditer(padrao, plano)][:3]
            trechos[rotulo] = m
        conf = {"valor_por_acao_igual_b3": VALOR_B3 in plano,
                "total_5_milhoes": "R$ 5.000.000,00" in plano,
                "posicao_07_11_2014": "posição acionária de 07/11/2014" in plano,
                "ex_a_partir_de_10_11_2014": "a partir do dia 10/11/2014" in plano,
                "pagamento_19_11_2014": "pagos em 19/11/2014" in plano,
                "acoes_implicitas": "5.000.000,00 / 0,011570416 = 432.136.580,05 (valor por ação truncado em 9 casas)"}
        resultado["baixados"].append({**item, "texto": f"textos/{pdf.stem}.txt", "conferencias": conf, "trechos": trechos})
        print(conf)
        print(json.dumps({k: (v[:1] if isinstance(v, list) else v) for k, v in trechos.items()}, ensure_ascii=False, indent=1)[:4000])
    (O / "fonte_jhsf3.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
