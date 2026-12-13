"""Gatilho do DVC (decisão do pesquisador de 13/12/2026, tarefa C7: "Não agora, com gatilho e teste"). O dado curado fica no git enquanto
couber: nenhum arquivo rastreado acima de 50 MB (o GitHub recusa acima de 100 MB) e versionado/ até 1 GB. Se este teste reprovar, a
adoção do DVC volta ao pesquisador antes de subir o limite."""
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
MAX_ARQUIVO = 50 * 1024 * 1024
MAX_VERSIONADO = 1024 ** 3


@pytest.fixture(scope="module")
def rastreados():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True)
    if out.returncode:
        pytest.skip("sem git")
    return [RAIZ / f for f in out.stdout.decode("utf8").split("\0") if f]


def test_nenhum_arquivo_rastreado_passa_de_50_mb(rastreados):
    grandes = {p.relative_to(RAIZ).as_posix(): p.stat().st_size for p in rastreados if p.is_file() and p.stat().st_size > MAX_ARQUIVO}
    assert not grandes, f"arquivo grande demais para o git; leve a adoção do DVC ao pesquisador: {grandes}"


def test_versionado_cabe_em_1_gb(rastreados):
    total = sum(p.stat().st_size for p in rastreados if p.is_file() and p.relative_to(RAIZ).parts[:1] == ("versionado",))
    assert total <= MAX_VERSIONADO, f"versionado/ tem {total / 1e9:.2f} GB; leve a adoção do DVC ao pesquisador"
