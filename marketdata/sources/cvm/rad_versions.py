"""Every filed version of an ITR/DFP from the CVM's RAD (v15), for the versions the open-data CSVs no longer carry.

The CVM open data keep one version of each document (the surviving one); a document refiled later loses its first version, so the
point-in-time engine could only know the period at the refiling date. The RAD lists every delivery of a company (version, delivery
date and time, active or not, presentation AP or re-presentation RE) and serves each one's ENET package with the structured statements.

- ``RadClient.list_documents``: the RAD's external consultation (frmConsultaExternaCVM.aspx/ListarDocumentos) of a company and category
  (EST_3 = ITR, EST_4 = DFP), parsed into one dict per delivery;
- ``RadClient.download``: the delivery package (frmDownloadDocumento.aspx), whose inner ``.itr``/``.dfp`` is itself a zip of XML files;
- ``reduce_package``: only the structured files of the inner package (accounts, periods, form, document), so the archive keeps what the
  parser reads (the PDF and the attachments stay out);
- ``parse_package``: one row per account and window, in the layout of the open-data CSVs. Two layouts:
  - up to 2023, the ENET package: value column k is period k of ``PeriodoDemonstracaoFinanceira.xml`` (stocks take its end date, flows
    its start and end dates), the statement and the scope come from the account plan's ``CodigoTipoDemonstracaoFinanceira`` and
    ``CodigoTipoInformacaoFinanceira``, the scale from the form;
  - from 2024 on, one XML (``<cd>ITR<dd-mm-yyyy>v<n>.xml``) whose header carries the dates and the scale and whose statements, per
    scope, carry named columns (DFP: last and prior year; ITR: quarter, year to date and their prior-year counterparts, and the balance
    sheet at the quarter and at the prior year end).
  DMPL (equity columns) is left out. ``compare_with_released`` checks the parse against the released partitions of the same version.
Nothing here fills a value: an account or column absent from the package is absent from the output.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import time
import zipfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Optional
import xml.etree.ElementTree as ET

import httpx

logger = logging.getLogger(__name__)

LIST_URL = "https://www.rad.cvm.gov.br/ENET/frmConsultaExternaCVM.aspx/ListarDocumentos"
HOME_URL = "https://www.rad.cvm.gov.br/ENET/frmConsultaExternaCVM.aspx"
DOWNLOAD_URL = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={sequence}"
CATEGORY = {"ITR": "EST_3", "DFP": "EST_4"}
USER_AGENT = "Mozilla/5.0 (compatible; marketdata-pesquisa-academica)"
KEEP = ("InfoFinaDFin.xml", "PeriodoDemonstracaoFinanceira.xml", "Documento.xml")
STATEMENT = {"2": "BPA", "3": "BPP", "4": "DRE", "5": "DRA", "6": "DFC_MD", "7": "DFC_MI", "9": "DVA"}
STOCKS = {"BPA", "BPP"}
SCALE = {"1": "UNIDADE", "2": "MIL", "3": "MILHAO"}
DOWNLOAD = re.compile(r"OpenDownloadDocumentos\('(\d+)','(\d+)','([^']+)','(\w+)'\)")
ORDER = re.compile(r"<spanOrder>(\d{8})</spanOrder>\s*([\d/]+(?:\s+[\d:]+)?)")
NEW_XML = re.compile(r"(ITR|DFP)\d{2}-\d{2}-\d{4}v\d+\.xml$", re.IGNORECASE)
ATTACHMENTS = re.compile(rb"<AnexosDocumento>.*?</AnexosDocumento>|<AnexosDocumento\s*/>", re.DOTALL)
NEW_STATEMENT = {"BalancoPatrimonialAtivo": "BPA", "BalancoPatrimonialPassivo": "BPP", "DemonstracaoResultado": "DRE",
                 "DemonstracaoResultadoAbrangente": "DRA", "DemonstracaoFluxoCaixa": "DFC", "DemonstracaoValorAdicionado": "DVA"}
NEW_FIELDS = {"ContaFixa", "CodigoConta", "DescricaoConta", "Metodo"}


class RadClient:
    """Polite client of the RAD (one request per ``min_interval`` seconds, bounded retries)."""

    def __init__(self, min_interval: float = 1.0, retries: int = 3, transport: Optional[httpx.BaseTransport] = None, sleep=time.sleep):
        self.client = httpx.Client(timeout=180, follow_redirects=True, headers={"User-Agent": USER_AGENT}, transport=transport)
        self.min_interval, self.retries, self.sleep, self._last, self._session = min_interval, retries, sleep, 0.0, False

    def close(self) -> None:
        self.client.close()

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last
        if self._last and elapsed < self.min_interval:
            self.sleep(self.min_interval - elapsed)
        self._last = time.monotonic()

    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        error = None
        for attempt in range(self.retries):
            self._wait()
            try:
                response = self.client.request(method, url, **kwargs)
                response.raise_for_status()
                return response
            except httpx.HTTPError as exc:  # network, 5xx or 429: wait and try again; other 4xx will not change
                status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
                if status and 400 <= status < 500 and status != 429:
                    raise RuntimeError(f"RAD recusou o pedido (HTTP {status}): {url}") from exc
                error = exc
                self.sleep(5 * (attempt + 1))
        raise RuntimeError(f"RAD indisponível depois de {self.retries} tentativas: {url}") from error

    def list_documents(self, cd_cvm: str, document_type: str) -> list[dict]:
        if not self._session:
            self._request("GET", HOME_URL)
            self._session = True
        body = {"dataDe": "", "dataAte": "", "empresa": str(cd_cvm).zfill(6), "setorAtividade": "-1", "categoriaEmissor": "-1",
                "situacaoEmissor": "-1", "tipoParticipante": "-1", "dataReferencia": "", "categoria": CATEGORY[document_type], "periodo": "3",
                "horaIni": "", "horaFim": "", "palavraChave": "", "ultimaDtRef": "false", "tipoEmpresa": "0", "token": "", "versaoCaptcha": ""}
        for attempt in range(self.retries + 2):
            response = self._request("POST", LIST_URL, json=body, headers={"Content-Type": "application/json; charset=utf-8",
                                                                           "X-Requested-With": "XMLHttpRequest"})
            payload = response.json()["d"]
            if payload.get("SolicitarCaptcha") == "S":
                raise RuntimeError(f"RAD pediu captcha na listagem de {cd_cvm} {document_type}")
            if not payload.get("temErro"):
                return parse_listing(payload.get("dados") or "", document_type)
            self.sleep(10 * (attempt + 1))  # the RAD's internal service is sometimes busy: wait and ask again
        raise RuntimeError(f"RAD recusou a listagem de {cd_cvm} {document_type}: {payload.get('msgErro')}")

    def download(self, sequence: str) -> bytes:
        content = self._request("GET", DOWNLOAD_URL.format(sequence=sequence)).content
        if not content.startswith(b"PK\x03\x04"):
            raise RuntimeError(f"RAD não devolveu um pacote zip para a sequência {sequence}")
        return content


def parse_listing(dados: str, document_type: str) -> list[dict]:
    """Rows of the RAD listing: reference date, delivery date and time, status, version, AP/RE and the download arguments."""
    rows = [r for r in dados.split("&*") if r.strip()]
    out, unrecognized = [], 0
    for row in rows:
        fields = row.split("$&")
        link = DOWNLOAD.search(row)
        dates = ORDER.findall(row)
        if not link or len(fields) < 10 or len(dates) < 2:
            unrecognized += 1
            continue
        sequence, version, protocol, kind = link.groups()
        if kind != document_type:
            continue
        reference, delivered = dates[-2], dates[-1]
        stamp = datetime.strptime(delivered[1].strip(), "%d/%m/%Y %H:%M") if ":" in delivered[1] else datetime.strptime(delivered[0], "%Y%m%d")
        out.append({"cd_cvm": fields[0].replace("-", "").zfill(6), "document_type": kind,
                    "reference_date": f"{reference[0][:4]}-{reference[0][4:6]}-{reference[0][6:]}",
                    "delivered_at": stamp.isoformat(timespec="minutes"), "filing_date": stamp.date().isoformat(),
                    "status": fields[7].strip(), "version": int(version), "presentation": fields[9].strip(),
                    "sequence": sequence, "protocol": protocol})
    if unrecognized == len(rows) > 0:
        raise ValueError(f"Nenhuma das {len(rows)} linhas da listagem do RAD ({document_type}) segue o padrão esperado: o layout mudou?")
    if unrecognized:
        logger.warning("Listagem do RAD (%s): %d de %d linhas fora do padrão", document_type, unrecognized, len(rows))
    return out


def inner_package(content: bytes) -> tuple[str, bytes]:
    outer = zipfile.ZipFile(io.BytesIO(content))
    names = [n for n in outer.namelist() if n.lower().endswith((".itr", ".dfp"))]
    if len(names) != 1:
        raise ValueError("Pacote do RAD sem exatamente um arquivo .itr/.dfp: " + ", ".join(outer.namelist()))
    return names[0], outer.read(names[0])


def _statements_xml(names: Iterable[str]) -> list[str]:
    return [n for n in names if NEW_XML.search(n)]


def reduce_package(content: bytes) -> bytes:
    """The structured files of the delivery, rezipped deterministically (same input, same bytes): the inner ENET package's accounts,
    periods, form and document (layout up to 2023), or the statements XML of the layout from 2024 on, without its embedded PDF
    attachments (``AnexosDocumento``), and its form."""
    outer = zipfile.ZipFile(io.BytesIO(content))
    new = _statements_xml(outer.namelist())
    if new:
        if len(new) != 1:
            raise ValueError("Pacote do RAD com mais de um XML de demonstrações: " + ", ".join(new))
        name = new[0]
        files = {n: outer.read(n) for n in outer.namelist() if n.startswith("FormularioDemonstracaoFinanceira")}
        files[name] = ATTACHMENTS.sub(b"", outer.read(name))
    else:
        name, inner = inner_package(content)
        package = zipfile.ZipFile(io.BytesIO(inner))
        form = [n for n in package.namelist() if n.startswith("FormularioDemonstracaoFinanceira")]
        keep = [n for n in package.namelist() if n in KEEP] + form
        if "InfoFinaDFin.xml" not in keep or "PeriodoDemonstracaoFinanceira.xml" not in keep or not form:
            raise ValueError("Pacote ENET sem contas, períodos ou formulário: " + name)
        files = {n: package.read(n) for n in keep}
    out = io.BytesIO()
    def entry(n):
        info = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        return info
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(entry("ORIGEM.txt"), name.encode("utf-8"))
        for n in sorted(files):
            z.writestr(entry(n), files[n])
    return out.getvalue()


def _date(text: Optional[str]) -> Optional[str]:
    return text[:10] if text and not text.startswith("0001-") else None


def _xml(data: bytes) -> ET.Element:
    """Parse an XML member of a package. Some packages carry characters XML 1.0 forbids, as character references (&#x1F; inside an
    account description) or raw control bytes; when the parse fails, they are removed and the parse is retried. Values never hold them."""
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        def forbidden(m):
            cp = int(m.group(1)[1:], 16) if m.group(1)[:1] in (b"x", b"X") else int(m.group(1))
            return b"" if not (cp in (0x9, 0xA, 0xD) or 0x20 <= cp <= 0xD7FF or 0xE000 <= cp <= 0xFFFD or 0x10000 <= cp <= 0x10FFFF) else m.group(0)
        cleaned = re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", re.sub(rb"&#(x[0-9a-fA-F]+|[0-9]+);", forbidden, data))
        return ET.fromstring(cleaned)


def parse_package(reduced: bytes) -> dict:
    """Accounts of a reduced package: {"scale", "periods", "rows", "conflicts"}; one row per account and window."""
    z = zipfile.ZipFile(io.BytesIO(reduced))
    new = _statements_xml(z.namelist())
    if new:
        return _combine(*_parse_new(z.read(new[0])))
    form = _xml(z.read(next(n for n in z.namelist() if n.startswith("FormularioDemonstracaoFinanceira"))))
    scale = SCALE.get((form.findtext(".//CodigoEscalaMoeda") or "").strip())
    if scale is None:
        raise ValueError("Escala da moeda desconhecida no formulário")
    periods = {}
    for p in _xml(z.read("PeriodoDemonstracaoFinanceira.xml")):
        number = int(p.findtext("NumeroIdentificacaoPeriodo"))
        periods[number] = (_date(p.findtext("DataInicioPeriodo")), _date(p.findtext("DataFimPeriodo")))
    raw = []
    for item in _xml(z.read("InfoFinaDFin.xml")):
        plan = item.find("PlanoConta")
        statement = STATEMENT.get((plan.findtext("VersaoPlanoConta/CodigoTipoDemonstracaoFinanceira") or "").strip())
        scope = (plan.findtext("VersaoPlanoConta/CodigoTipoInformacaoFinanceira") or "").strip()
        if statement is None or scope not in ("1", "2"):
            continue  # DMPL (equity columns) and unknown plans stay out
        code = (plan.findtext("NumeroConta") or "").strip()
        name = (item.findtext("DescricaoConta1") or "").strip()
        for k, (start, end) in sorted(periods.items()):
            text = item.findtext(f"ValorConta{k}")
            if text is None or end is None:
                continue
            raw.append({"statement_type": statement, "consolidated": scope == "2", "account_code": code, "account_name": name,
                        "column": k, "start_date": None if statement in STOCKS else start, "end_date": end,
                        "value": Decimal(text.strip())})
    return _combine(raw, scale, periods)


def _combine(raw: list[dict], scale: str, periods: dict) -> dict:
    # A column with no non-zero value in a statement and scope is a period the statement does not use (the ITR's whole-year period
    # 1, the quarter column of a first quarter): it is left out, or it would read as reported zeros of a window never published.
    used = {(r["statement_type"], r["consolidated"], r["column"]) for r in raw if r["value"] != 0}
    windows, conflicts = {}, []
    for r in raw:
        if (r["statement_type"], r["consolidated"], r["column"]) not in used:
            continue
        key = (r["statement_type"], r["consolidated"], r["account_code"], r["start_date"], r["end_date"])
        kept = windows.get(key)
        if kept is None or (kept["value"] == 0 and r["value"] != 0):
            windows[key] = r
        elif r["value"] != 0 and r["value"] != kept["value"]:
            conflicts.append({"key": [str(x) for x in key], "values": [str(kept["value"]), str(r["value"])]})
    # Two columns of the same window (quarter and year to date of a first quarter) carry the same figure; two different non-zero
    # figures for one window are a conflict of the package and the window is not used.
    bad = {tuple(c["key"]) for c in conflicts}
    rows = [r for k, r in windows.items() if tuple(str(x) for x in k) not in bad]
    return {"scale": scale, "periods": periods, "rows": rows, "conflicts": conflicts}


def _br_date(text: Optional[str]):
    return datetime.strptime(text.strip(), "%d/%m/%Y").date() if text and text.strip() else None


def _year_before(d):
    if d is None:
        return None
    try:
        return d.replace(year=d.year - 1)
    except ValueError:  # 29 February
        return d.replace(year=d.year - 1, day=28)


def _br_number(text: str) -> Decimal:
    """'1.302.234' (ITR, thousands dots) and '1354095,0000000000' (DFP, decimal comma)."""
    return Decimal(text.strip().replace(".", "").replace(",", "."))


def _parse_new(content: bytes) -> tuple[list[dict], str, dict]:
    """Layout from 2024 on: one XML with DadosDFP / DadosITR (dates, scale) and the statements of each scope (Formulario/DfIndividuais,
    Formulario/DfConsolidadas), each account with named value columns. The DFP's third year (AntepenultimoExercicio) is not a window
    of the document in the open data and stays out, as do DMPL and columns not mapped below."""
    root = _xml(content)
    head, kind = root.find("DadosDFP"), "DFP"
    if head is None:
        head, kind = root.find("DadosITR"), "ITR"
    if head is None:
        raise ValueError("XML de demonstrações sem DadosDFP nem DadosITR")
    scale = SCALE.get((head.findtext("EscalaMoeda") or "").strip())
    if scale is None:
        raise ValueError("Escala da moeda desconhecida no XML de demonstrações")
    g = lambda tag: _br_date(head.findtext(tag))
    if kind == "DFP":
        last = (g("DtInicioUltimoExercicioSocial"), g("DtFimUltimoExercicioSocial"))
        prior = (g("DtInicioPenultimoExercicioSocial"), g("DtFimPenultimoExercicioSocial"))
        flows = {"UltimoExercicio": last, "PenultimoExercicio": prior}
        stocks = {"UltimoExercicio": last[1], "PenultimoExercicio": prior[1]}
    else:
        q0, q1, y0 = g("DtInicioTrimestreAtual"), g("DtFimTrimestreAtual"), g("DtInicioExercicioSocialCurso")
        flows = {"TrimestreAtual": (q0, q1), "AcumuladoExercicioAtual": (y0, q1), "AcumuladoAtualExercicio": (y0, q1),
                 "TrimestreAnterior": (_year_before(q0), _year_before(q1)),
                 "AcumuladoExercicioAnterior": (_year_before(y0), _year_before(q1))}
        stocks = {"TrimestreAtual": q1, "ExercicioAnterior": g("DtFimExercicioSocialAnterior")}
    raw, periods = [], {}
    for scope_tag, consolidated in (("DfIndividuais", False), ("DfConsolidadas", True)):
        node = head.find(f"Formulario/{scope_tag}")
        if node is None:
            continue
        for section in node:
            statement = NEW_STATEMENT.get(section.tag)
            if statement is None:
                continue  # DMPL (equity columns) stays out
            if statement == "DFC":
                method = (section.findtext(".//Metodo") or "").strip().lower()
                statement = "DFC_MD" if method.startswith("dire") else "DFC_MI"
            for conta in section.findall("Conta"):
                code = (conta.findtext("CodigoConta") or "").strip()
                name = (conta.findtext("DescricaoConta") or "").strip()
                for cell in conta:
                    if cell.tag in NEW_FIELDS or cell.text is None or not cell.text.strip():
                        continue
                    if statement in STOCKS:
                        start, end = None, stocks.get(cell.tag)
                    else:
                        start, end = flows.get(cell.tag, (None, None))
                    if end is None:
                        continue
                    start = start.isoformat() if start is not None and statement not in STOCKS else None
                    periods[cell.tag] = (start, end.isoformat())
                    raw.append({"statement_type": statement, "consolidated": consolidated, "account_code": code, "account_name": name,
                                "column": cell.tag, "start_date": start, "end_date": end.isoformat(), "value": _br_number(cell.text)})
    return raw, scale, periods


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def compare_with_released(parsed: dict, released: Iterable[dict]) -> dict:
    """Parse of a version against the released (open-data) rows of the same version: every released account value must be found in
    the parse with the same statement, scope, account, window and value; the parse may carry extra zero columns (unused periods)."""
    index = {}
    for r in parsed["rows"]:
        index.setdefault((r["statement_type"], r["consolidated"], r["account_code"], r["start_date"], r["end_date"]), set()).add(r["value"])
    checked, missing, different, missing_zero = 0, [], [], 0
    for r in released:
        if r.get("statement_type") not in STATEMENT.values() or r.get("value_original_canonical") is None:
            continue
        key = (r["statement_type"], bool(r["consolidated"]), r["account_code"], r.get("start_date"), r["end_date"])
        checked += 1
        values = index.get(key)
        if values is None and Decimal(str(r["value_original_canonical"])) == 0:
            missing_zero += 1  # a header line (EPS 3.99) the 2024+ XML leaves empty and the open data publish as zero
        elif values is None:
            missing.append(key)
        elif Decimal(str(r["value_original_canonical"])) not in values:
            different.append({"key": key, "released": str(r["value_original_canonical"]), "parsed": sorted(map(str, values))})
    scales = {r.get("scale") for r in released if r.get("scale")}
    return {"checked": checked, "missing": len(missing), "different": len(different), "missing_zero": missing_zero,
            "scale_ok": scales <= {parsed["scale"]},
            "examples_missing": [list(map(str, k)) for k in missing[:5]], "examples_different": different[:5]}


def save_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    tmp.replace(path)
