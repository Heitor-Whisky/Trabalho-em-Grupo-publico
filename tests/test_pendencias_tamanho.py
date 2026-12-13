"""As pendências ficam em arquivos por tema (fase C5 do plano de 12/12/2026): nenhum passa de 40 KB, e o índice cita todos."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PESQUISA = RAIZ / "docs" / "pesquisa"
LIMITE = 40 * 1024


def test_nenhum_arquivo_de_pendencias_passa_de_40_kb():
    arquivos = [PESQUISA / "PENDENCIAS_PROXIMA_VERSAO.md", *sorted((PESQUISA / "pendencias").glob("*.md"))]
    grandes = {p.name: p.stat().st_size for p in arquivos if p.stat().st_size > LIMITE}
    assert not grandes, f"divida o tema em dois arquivos: {grandes}"


def test_indice_cita_todo_arquivo_de_tema():
    indice = (PESQUISA / "PENDENCIAS_PROXIMA_VERSAO.md").read_text(encoding="utf-8")
    faltam = [p.name for p in (PESQUISA / "pendencias").glob("*.md") if f"](pendencias/{p.name})" not in indice]
    assert not faltam, f"arquivos de tema fora do índice: {faltam}"
