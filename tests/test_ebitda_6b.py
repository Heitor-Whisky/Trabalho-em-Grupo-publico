"""A coleta 6b do EBITDA divulgado (versionado/audits/ebitda_6b_20261226) passa no contrato, junta-se à da 6a sem repetir exercício e vira catálogo."""
import importlib.util
import json
from collections import Counter
from pathlib import Path

from marketdata.live import ebitda_divulgado
from marketdata.live.ebitda_coleta import lista

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "versionado/audits/ebitda_6b_20261226"


def test_collections_join_into_one_catalog(tmp_path):
    spec = importlib.util.spec_from_file_location("juntar_coletas_6b", D / "juntar_coletas.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.main(tmp_path / "junta")
    catalogo, fora = ebitda_divulgado.montar(tmp_path / "junta/coleta.csv", tmp_path / "junta/documentos_candidatos.csv", None, "2026-12-26", verificar=False)
    causas = Counter(x["causa"] for x in fora)
    assert len(catalogo["records"]) == 218  # 62 da 6a e 156 da 6b
    assert not causas["sem_data_de_entrega"], json.dumps(fora[:5])


def test_what_was_read_leaves_the_list():
    lidas = lista.ja_lidas([D / "coleta_final/coleta.csv"])
    assert lidas.height == 396
    assert D / "coleta_final/coleta.csv" in list(ROOT.glob(lista.LEITURAS))
