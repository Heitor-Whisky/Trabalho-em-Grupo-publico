"""A conferência da fase F (scripts/conferir_fase_f.py) roda no contêiner sem dados do PC e acompanha as regras de versionado/live."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _modulo():
    spec = importlib.util.spec_from_file_location("conferir_fase_f", ROOT / "scripts/conferir_fase_f.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_configuracao_da_fase_f_le_e_cita_arquivos_que_existem():
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    assert (ROOT / cfg["f1_ff3"]["config"]).exists()
    assert (ROOT / cfg["f4_base"]["cadeia_modelo"]).exists()
    for path in cfg["f3_motor"]["regras_release_novas"]:
        assert (ROOT / path).exists(), path
    ids = [b["id"] for b in cfg["portao"]["bloqueios"]]
    assert len(ids) == len(set(ids))


def test_a_conferencia_roda_sem_o_pc_e_da_um_estado_a_cada_item():
    mod = _modulo()
    rel = mod.conferir(no_pc=False, sha=False)
    assert set(rel["resumo"].values()) <= {mod.OK, mod.PENDENTE, mod.FORA}
    assert rel["itens"]["disco"]["estado"] == mod.FORA
    # todo caminho relativo do registro fora de data/ existe no checkout
    faltando = [l for l in rel["itens"]["insumos"]["linhas"] if l["estado"] == mod.PENDENTE]
    assert not faltando, faltando


def test_toda_regra_de_versionado_live_aparece_na_conferencia_das_releases():
    mod = _modulo()
    item = mod.regras_vivas()
    vistos = {l["arquivo"] for l in item["linhas"]} | mod.NAO_REGRA
    assert {p.name for p in (ROOT / "versionado/live").glob("*.json")} <= vistos
