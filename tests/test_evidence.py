"""Evidence package: source registry with sha256 and type checked from the bytes; verifier contract; real verificacao.json files."""
import json
from pathlib import Path

import httpx
import pytest

from marketdata.evidence.sources import SourceRegistry, checked_type, rad_url
from marketdata.evidence.verification import check_verification, load_verification

ROOT = Path(__file__).resolve().parents[1]


def test_registry_downloads_once_checks_type_and_verifies(tmp_path):
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, content=b"%PDF-1.4 conteudo", headers={"content-type": "application/octet-stream"})

    reg = SourceRegistry(tmp_path, transport=httpx.MockTransport(handler), min_interval=0)
    e = reg.fetch(rad_url("123", "45"), "fr.pdf", "fato relevante", available_on="2020-01-02", expected="pdf")
    assert e["tipo_conferido"] == "pdf" and e["bytes"] == 17 and "numProtocolo=123" in e["url"]
    reg.fetch(rad_url("123", "45"), "fr.pdf", "fato relevante")
    assert len(calls) == 1 and reg.verify()["ok"]
    (tmp_path / "fontes" / "fr.pdf").write_bytes(b"alterado")
    assert reg.verify()["sha256_diferente"] == ["fontes/fr.pdf"]
    with pytest.raises(ValueError, match="esperado pdf"):
        SourceRegistry(tmp_path / "b", transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"<html>")), min_interval=0).fetch(
            "https://x", "a.pdf", "x", expected="pdf")
    assert checked_type(b"PK\x03\x04...") == "zip"


def test_verification_contract(tmp_path):
    path = tmp_path / "verificacao.json"
    path.write_text(json.dumps({"tema": "E99", "verificador": "independente", "data": "2026-10-16", "itens": [
        {"id": "A|2020-03-31", "veredito": "confirmado", "decisao_final": "corrigir", "valor_final": {"return": 0.1}, "motivo": "x"},
        {"id": "B|2020-03-31", "veredito": "refutado", "decisao_final": "manter", "valor_final": None, "motivo": "y"}]}), encoding="utf8")
    result = check_verification(path, ["A|2020-03-31", "B|2020-03-31", "C|2020-03-31"])
    assert result["confirmados"] == ["A|2020-03-31"] and result["fora_por_veredito"] == ["B|2020-03-31"] and result["sem_veredito"] == ["C|2020-03-31"]
    assert not result["ok"]


def test_real_verification_files_follow_the_contract():
    files = sorted((ROOT / "data/audits").glob("revisao_v11_2_*/evidencias/*/verificacao.json"))
    if not files:
        pytest.skip("evidências locais ausentes")
    for f in files:
        data = load_verification(f)
        assert data["itens"]
