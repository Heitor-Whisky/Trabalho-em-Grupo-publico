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


def test_o_b1_fecha_pela_prova_do_pc_e_nao_pela_existencia_de_regra_antiga(tmp_path, monkeypatch):
    """Revisão do PR 115, M2: o B1 fica ok quando a saída de provar_b1.py traz todo documento refeito ou em dia e as contagens esperadas."""
    mod = _modulo()
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    b1 = next(b for b in cfg["portao"]["bloqueios"] if b["id"] == "B1")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    assert mod.prova_b1()["ok"] is False
    saida = tmp_path / b1["prova"]
    saida.parent.mkdir(parents=True)
    contagem = {"documentos_na_rodada": 61, "regras_na_rodada": 7121, "documentos_de_regra_fora_da_rodada": {"162684 v1": 31, "162721 v1": 16}}
    saida.write_text(json.dumps({"estados": {"refeito": 60, "em_dia": 1}, "controles": {"regras_na_rodada": contagem}, "regras_nao_aplicadas": []}), encoding="utf8")
    assert mod.prova_b1()["ok"] is True
    saida.write_text(json.dumps({"estados": {"refeito": 60, "em_dia_pela_marca": 1}, "controles": {"regras_na_rodada": contagem}}), encoding="utf8")
    assert mod.prova_b1()["ok"] is False


def test_b3_so_fecha_com_a_cadeia_da_rodada6_ligando_as_decisoes_do_roteiro(tmp_path, monkeypatch):
    mod = _modulo()
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    (tmp_path / "marketdata/cadeia_base").mkdir(parents=True)
    (tmp_path / "marketdata/cadeia_base/decisoes.py").write_text("debt_without_leases fca_situation", "utf8")
    esperado = {"debt_without_leases": True, "fca_situation": True}
    cfg = {"f4_base": {"cadeia": "cadeia.json", "campos_que_mudam": {"decisoes_da_base": esperado}}}
    assert mod.cadeia_base_opcoes(cfg)["estado"] == mod.PENDENTE  # ainda não escrita
    (tmp_path / "cadeia.json").write_text(json.dumps({"decisoes_da_base": {"debt_without_leases": True}}), "utf8")
    assert mod.cadeia_base_opcoes(cfg)["estado"] == mod.PENDENTE
    (tmp_path / "cadeia.json").write_text(json.dumps({"decisoes_da_base": esperado}), "utf8")
    assert mod.cadeia_base_opcoes(cfg)["estado"] == mod.OK
