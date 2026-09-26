"""Bounded official-source feasibility pilot, not a full event collector."""
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import httpx

ROOT = Path("data/research/round6/sources")
SOURCES = {
    "weg_split_notice.pdf": "https://api.mziq.com/mzfilemanager/v2/d/50c1bd3e-8ac6-42d9-884f-b9d69f690602/f587a5d9-4002-1177-c888-faa2de4071c1?origin=1",
    "petrobras_distributions.html": "https://www.investidorpetrobras.com.br/acoes-dividendos-e-dividas/dividendos-e-jcp/",
    "vale_conversion_b3.pdf": "https://www.b3.com.br/lumis/portal/file/fileDownload.jsp?fileId=8AA8D0975FD99EE3015FEAD7BB723078",
    "weg_dividends.html": "https://ri.weg.net/nossas-acoes/dividendos-e-jcp/",
    "b3_up2data.html": "https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/up2data/dados-disponiveis/",
    "b3_access.html": "https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/up2data/sobre-up2data/",
    "cpc21.pdf": "https://www.cpc.org.br/Arquivos/Documentos/288_CPC21_R1.pdf",
}
for label, cvm in [("weg", "5410"), ("petrobras", "9512"), ("vale", "4170")]:
    payload = base64.b64encode(json.dumps({"codeCVM": cvm, "language": "pt-br"}).encode()).decode()
    SOURCES[label + "_b3_supplement.json"] = "https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/GetListedSupplementCompany/" + payload


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    log = []
    with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
        for name, url in SOURCES.items():
            entry = {"name": name, "url": url, "queried_at": datetime.now(timezone.utc).isoformat()}
            try:
                r = client.get(url)
                entry.update(http_status=r.status_code, bytes=len(r.content), content_type=r.headers.get("content-type"), final_url=str(r.url))
                r.raise_for_status()
                if name.endswith(".pdf") and not r.content.startswith(b"%PDF"):
                    raise ValueError("Resposta não é PDF")
                if name.endswith(".json"):
                    parsed = r.json()
                    entry["top_level"] = list(parsed)[:20] if isinstance(parsed, dict) else "list"
                (ROOT / name).write_bytes(r.content)
                entry.update(status="downloaded", sha256=hashlib.sha256(r.content).hexdigest())
            except Exception as exc:
                entry.update(status="source_unavailable", error=f"{type(exc).__name__}: {exc}")
            log.append(entry)
            print(name, entry["status"], flush=True)
    (ROOT / "access_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
