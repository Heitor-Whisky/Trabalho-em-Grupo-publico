"""O pacote não escreve o caminho de uma pasta datada (fase C4 do plano de 12/12/2026): pede o insumo pelo nome em config/insumos.json.

Pasta datada é um segmento de diretório com uma data de oito dígitos (``v17_20261030``, ``capitalizacao_unica_20261203``). Conta o texto
que o código usa como caminho: uma constante sem espaço com ``/`` ou ``\\`` e um diretório datado, ou um nome datado solto que entra numa
divisão de caminhos (``raiz / "bloco8_20261126"``). Docstrings e comentários ficam de fora: citar a origem de uma regra é registro, não
leitura. Também fica de fora o texto com espaço (a evidência gravada numa linha cita o script que a provou)."""
import ast
import re
from pathlib import Path

from marketdata.utils import insumos
from marketdata.utils.code_identity import import_closure

RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "marketdata"
DATADA = re.compile(r"20\d{6}")
FECHO = ("marketdata", "marketdata.api", "marketdata.update_service", "marketdata.services.derived_regeneration", "marketdata.services.reintegrate_panel",
         "marketdata.services.panel_release")


def _pasta_datada(texto: str) -> bool:
    if any(c.isspace() for c in texto):
        return False
    partes = [p for p in re.split(r"[\\/]", texto) if p]
    diretorios = partes if not partes or "." not in partes[-1] else partes[:-1]
    return any(DATADA.search(p) for p in diretorios)


def _docstrings(arvore) -> set:
    tipos = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    return {id(n.body[0].value) for n in ast.walk(arvore) if isinstance(n, tipos) and n.body and isinstance(n.body[0], ast.Expr)
            and isinstance(n.body[0].value, ast.Constant)}


def citacoes(arquivo: Path, raiz: Path = RAIZ) -> list:
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    docs, achados = _docstrings(arvore), []
    divisao = {id(lado) for n in ast.walk(arvore) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) for lado in (n.left, n.right)}
    for n in ast.walk(arvore):
        if not (isinstance(n, ast.Constant) and isinstance(n.value, str)) or id(n) in docs:
            continue
        solto = id(n) in divisao and DATADA.search(n.value) and not any(c.isspace() for c in n.value)
        if (("/" in n.value or "\\" in n.value) and _pasta_datada(n.value)) or solto:
            achados.append(f"{arquivo.relative_to(raiz).as_posix()}:{n.lineno}: {n.value[:120]}")
    return sorted(achados, key=lambda c: int(c.split(":")[1]))


def test_o_pacote_nao_escreve_caminho_de_pasta_datada():
    achados = [c for f in sorted(PACOTE.rglob("*.py")) for c in citacoes(f)]
    assert not achados, "registre o insumo em config/insumos.json e peça por insumo(nome):\n" + "\n".join(achados)


def test_o_detector_pega_as_formas_de_escrever_o_caminho(tmp_path):
    exemplo = tmp_path / "exemplo.py"
    exemplo.write_text('"""Docstring cita versionado/audits/v17_20261030 e fica."""\nfrom pathlib import Path\n'
                       'A = Path("versionado/audits/v17_20261030/x.json")\nB = Path("data/research") / "cotahist_vista_v11_20261004" / "anos"\n'
                       'C = r"C:\\motor_execucoes\\v17_20261030"\nD = "versionado/research/round20/universo_20261103.parquet"\n'
                       'E = "retirado na v11 (versionado/audits/v11_20261004/preparar_v11.py)"\nF = "regra_20261208"\n', encoding="utf-8")
    linhas = [c.split(":")[1] for c in citacoes(exemplo, tmp_path)]
    assert linhas == ["3", "4", "5"]


def test_o_registro_responde_e_fica_fora_do_fecho():
    assert insumos.insumo("v17.panel").endswith("painel_fundamentos.parquet")
    assert isinstance(insumos.insumo("capitalizacao.fre"), list)
    fecho = {p.resolve() for p in import_closure(*FECHO)}
    assert Path(insumos.__file__).resolve() not in fecho, "o registro entrou no fecho de imports da rodada"


def test_todo_insumo_registrado_e_pedido_pelo_codigo():
    codigo = "\n".join(f.read_text(encoding="utf-8") for f in PACOTE.rglob("*.py"))
    nomes = [k for k in insumos._registro() if not k.startswith("_") and k != "movidos"]
    sem_uso = [k for k in nomes if f'insumo("{k}")' not in codigo]
    assert not sem_uso, f"insumos registrados que ninguém pede: {sem_uso}"


def test_o_caminho_antigo_de_um_arquivo_movido_acha_o_novo():
    """C1 (13/12/2026): as configurações e recibos gravados citam o caminho antigo; localizar segue o mapa "movidos" de config/insumos.json."""
    from marketdata.utils.paths import _movidos, localizar

    for antigo, novo in _movidos().items():
        assert (RAIZ / "versionado" / novo).exists(), f"destino ausente: {novo}"
        assert not (RAIZ / "versionado" / antigo).exists(), f"o antigo ainda está no git: {antigo}"
        for raiz in ("data", "versionado"):
            assert localizar(f"{raiz}/{antigo}", RAIZ) == RAIZ / "versionado" / novo
    fca = localizar("data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/fontes/fca_cia_aberta_2016.zip", RAIZ)
    assert fca == RAIZ / "versionado/insumos/base/fca/fca_cia_aberta_2016.zip"
    assert localizar("data/audits/nao_existe_20261213/x.csv", RAIZ) == RAIZ / "data/audits/nao_existe_20261213/x.csv"
