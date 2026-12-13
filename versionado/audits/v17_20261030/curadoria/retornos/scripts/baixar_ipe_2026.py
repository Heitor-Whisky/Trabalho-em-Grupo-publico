"""Baixa o indice IPE 2026 da CVM para ../fontes/ipe_2026/ e o registra. Rodar com python -I -X utf8."""
import hashlib, json, datetime
from pathlib import Path
import httpx
HERE = Path(__file__).resolve().parents[1]
D = HERE / "fontes"; F = D / "ipe_2026"; F.mkdir(parents=True, exist_ok=True)
url = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2026.zip"
r = httpx.get(url, timeout=120, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (compatible; marketdata-pesquisa-academica)"}); r.raise_for_status()
p = F / "ipe_cia_aberta_2026.zip"; p.write_bytes(r.content)
reg = json.loads((D / "fontes.json").read_text("utf8"))
reg.append({"url": url, "arquivo": "ipe_2026/ipe_cia_aberta_2026.zip", "sha256": hashlib.sha256(r.content).hexdigest(), "bytes": len(r.content), "content_type": r.headers.get("content-type"), "tipo_conferido": "zip",
            "consultado_em": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "data_disponibilidade": None, "descricao": "Indice IPE 2026 da CVM (metadados), para os casos IFCM3 e LIGT3"})
(D / "fontes.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2), "utf8")
print(len(r.content))
