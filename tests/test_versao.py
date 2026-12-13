"""A versão Base X.Y das releases vivas (marketdata/live/versao.py): a regra do X e do Y, a versão do par painel e base, o registro da reclassificação,
o leitor pelo número e a tag no commit registrado."""
import json
import re
import subprocess
from pathlib import Path

import pytest

from marketdata.fundamentals.release import ANCHOR, ANCHORS, ReleaseError, open_release, release_version
from marketdata.live import release, versao

ROOT = Path(__file__).resolve().parents[1]
PANEL = dict.fromkeys(versao.PANEL_PARTS, "a")
BASE = dict.fromkeys(versao.BASE_PARTS, "b")


def _versions(**extra):
    """v17 (1.0), um painel 2.0 e a base que o completa."""
    versions = {ANCHOR: versao.ANCHOR_VERSION,
                "p2": {"numero": "2.0", "x": 2, "y": 0, "completa": False, "anterior": ANCHOR, "metodo": PANEL},
                "b2": {"numero": "2.0", "x": 2, "y": 0, "completa": True, "anterior": "p2", "metodo": PANEL | BASE}}
    return versions | extra


def test_a_panel_with_the_same_method_raises_y_and_any_change_or_unknown_part_raises_x():
    v = _versions()
    same = versao.next_version(v, "b2", "painel", PANEL)
    assert (same["numero"], same["completa"], same["tag"]) == ("2.1", False, "base-2.1-painel")
    changed = versao.next_version(v, "b2", "painel", PANEL | {"codigo_do_motor_vivo": "z"})
    assert changed["numero"] == "3.0" and changed["motivo"] == ["codigo_do_motor_vivo: mudou"]
    unknown = versao.next_version(v, "b2", "painel", PANEL | {"regras_curadas": None})
    assert unknown["numero"] == "3.0" and unknown["motivo"] == ["regras_curadas: desconhecida"]
    ruled = versao.next_version(v, "b2", "painel", PANEL, new_rules=["rota_dre_20261208"])
    assert ruled["numero"] == "3.0" and ruled["motivo"] == ["regra nova: rota_dre_20261208"]


def test_the_first_base_completes_the_panel_version_unless_its_own_method_changed_under_a_y_panel():
    v = _versions(p21={"numero": "2.1", "x": 2, "y": 1, "completa": False, "anterior": "b2", "metodo": PANEL})
    done = versao.next_version(v, "p21", "base", BASE)
    assert (done["numero"], done["completa"], done["tag"]) == ("2.1", True, "base-2.1")
    raised = versao.next_version(v, "p21", "base", BASE | {"cadeia": "nova"})
    assert raised["numero"] == "3.0" and raised["completa"] and raised["motivo"] == ["cadeia: mudou"]
    # a panel that already raised X takes a base of a new method into the same number
    v = _versions(p3={"numero": "3.0", "x": 3, "y": 0, "completa": False, "anterior": "b2", "metodo": PANEL | {"regras_curadas": "c"}})
    folded = versao.next_version(v, "p3", "base", BASE | {"cadeia": "nova"})
    assert folded["numero"] == "3.0" and folded["completa"] and folded["metodo"]["regras_curadas"] == "c"


def test_a_second_base_on_a_complete_version_and_a_new_market():
    v = _versions()
    assert versao.next_version(v, "b2", "base", BASE)["numero"] == "2.1"
    assert versao.next_version(v, "b2", "base", BASE | {"configuracao_da_base": "w"})["numero"] == "3.0"
    market = versao.next_version(v, "b2", "mercado", {})
    assert (market["numero"], market["completa"]) == ("2.1", False) and market["metodo"] == PANEL
    with pytest.raises(versao.VersionError, match="sem versão|não tem versão"):
        versao.next_version(v, "solta", "painel", PANEL)


def test_the_panel_method_reads_the_shared_signature_without_the_cutoff_and_without_the_project_root(tmp_path):
    work = tmp_path / "vivo_r"
    work.mkdir()
    def write(cutoff, path):
        shared = {"arquivos": {path: "s1"}, "configuracoes": "c", "codigo": {"m": "k"}, "corte_reapresentado": [cutoff]}
        (work / "assinatura_compartilhada.json").write_text(json.dumps(shared), encoding="utf8")
        (work / "preparo.json").write_text(json.dumps({"regras_curadas": {"sha256": "r"}, "quebras_receita": {"quebras": 3}}), encoding="utf8")
        return versao.panel_method(work, tmp_path, code={})
    a = write("2026-11-24", f"{tmp_path.as_posix()}/data/audits/x/dicionario.json")
    b = write("2026-12-24", "versionado/audits/x/dicionario.json")  # the same file, moved to versionado/ and written relative to the root, another cutoff
    assert a == b and a["regras_curadas"] == "r" and a["politica_dos_controles"] is None
    assert versao.panel_method(tmp_path / "sem_rodada", tmp_path, code={})["assinatura_compartilhada"] is None


def test_the_base_method_leaves_out_paths(tmp_path):
    for name, folder in (("a", "x"), ("b", "y")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "config_used.json").write_text(json.dumps({"inputs": {"panel": f"C:/{folder}/p.parquet"}, "output": folder, "horizon_months": 3}), encoding="utf8")
    assert versao.base_method(tmp_path / "a") == versao.base_method(tmp_path / "b")
    chain = tmp_path / "cadeia.json"
    chain.write_text(json.dumps({"rotulo": "r9", "trava": {"so_elegibilidade": "aceitar"}, "fontes_marcas": {"fixed": "x.csv"}}), encoding="utf8")
    other = tmp_path / "cadeia2.json"
    other.write_text(json.dumps({"rotulo": "r10", "trava": {"so_elegibilidade": "aceitar"}, "fontes_marcas": {"fixed": "z.csv"}}), encoding="utf8")
    assert versao.base_method(tmp_path / "a", chain)["cadeia"] == versao.base_method(tmp_path / "a", other)["cadeia"]  # labels and file names are not method
    other.write_text(json.dumps({"rotulo": "r10", "trava": {"so_elegibilidade": "recusar"}, "fontes_marcas": {"fixed": "z.csv"}}), encoding="utf8")
    assert versao.base_method(tmp_path / "a", chain)["cadeia"] != versao.base_method(tmp_path / "a", other)["cadeia"]
    assert versao.base_method(tmp_path / "a")["cadeia"] is None


def test_the_registry_numbers_every_live_release_and_matches_the_decision():
    entries = json.loads((ROOT / versao.REGISTRY).read_text("utf8"))["releases"]
    versao.check_registry(entries)
    assert {k: (e["numero"], e["completa"]) for k, e in entries.items()} == {"rodada4": ("2.0", False), "rodada4_base": ("2.0", True),
                                                                           "rodada5": ("3.0", False), "rodada5_base": ("3.0", True)}
    assert all(re.fullmatch(r"[0-9a-f]{40}", e["commit"]) for e in entries.values())
    catalog = {"latest": "rodada5_base", "releases": dict.fromkeys(entries, {})}
    out = versao.reclassify(catalog, entries, {"rodada5": PANEL})
    assert out["rodada5"]["tag"] == "base-3.0-painel" and out["rodada5_base"]["tag"] == "base-3.0" and out["rodada5"]["metodo"] == PANEL
    with pytest.raises(versao.VersionError, match="sem versão no registro"):
        versao.reclassify({"releases": {**catalog["releases"], "rodada6": {}}}, entries, {})
    with pytest.raises(versao.VersionError, match="mesma versão"):
        versao.check_registry({**entries, "dupla": {**entries["rodada5_base"]}})
    # a release published after the reclassification gets its number from the registered ones
    nxt = versao.next_version(versao.catalog_versions({"versoes": out}), "rodada5_base", "painel", PANEL)
    assert nxt["numero"] == "4.0" and "codigo_do_motor_vivo: desconhecida" in nxt["motivo"]  # the code of a reclassified release is unknown: the next one raises X


def test_registering_puts_the_version_in_the_catalog_and_the_reader_opens_a_number(tmp_path):
    files = dict.fromkeys(ANCHORS[ANCHOR], "data/live/r/x.parquet")
    for label, number, complete in (("p", "2.0", False), ("b", "2.0", True)):
        folder = tmp_path / "data/live" / label
        folder.mkdir(parents=True)
        version = {"numero": number, "x": 2, "y": 0, "completa": complete, "tag": f"base-{number}" + ("" if complete else "-painel"), "commit": "c" * 40}
        (folder / "release.json").write_text(json.dumps({"nome": label, "files": files, "versao": version}), encoding="utf8")
        release.register(label, tmp_path)
    catalog = json.loads((tmp_path / "data/live/catalogo_live.json").read_text("utf8"))
    assert catalog["versoes"]["b"]["numero"] == "2.0" and catalog["versoes"]["p"]["completa"] is False
    assert open_release("2.0", tmp_path).name == "b" and open_release("Base 2.0", tmp_path).name == "b" and open_release("base-2.0", tmp_path).name == "b"
    assert open_release("1.0", tmp_path).name == ANCHOR and release_version("latest", tmp_path)["numero"] == "2.0"
    assert release_version(ANCHOR, tmp_path)["tag"] == "v17-final"
    with pytest.raises(ReleaseError, match="Base 9.0"):
        open_release("9.0", tmp_path)


def test_stamp_records_the_code_commit():
    stamped = versao.stamp({"numero": "3.1"}, {"commit": "d" * 40, "limpo": False})
    assert stamped["commit"] == "d" * 40 and stamped["checkout_limpo"] is False


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def test_the_tag_goes_on_the_registered_commit_and_refuses_a_dirty_checkout_or_a_moved_tag(tmp_path):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@t")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / "a.txt").write_text("1", encoding="utf8")
    _git(tmp_path, "add", "a.txt")
    _git(tmp_path, "commit", "-q", "-m", "um")
    first = _git(tmp_path, "rev-parse", "HEAD")
    version = {"numero": "3.0", "completa": True, "tag": "base-3.0", "commit": first, "motivo": ["teste"]}
    with pytest.raises(versao.VersionError, match="mudança local"):
        versao.tag(version, "r", tmp_path, state={"commit": first, "limpo": False})
    made = versao.tag(version, "r", tmp_path)
    assert made["criada"] and _git(tmp_path, "rev-list", "-n", "1", "base-3.0") == first
    assert versao.tag(version, "r", tmp_path)["criada"] is False  # the same tag on the same commit: nothing to do
    (tmp_path / "a.txt").write_text("2", encoding="utf8")
    _git(tmp_path, "commit", "-q", "-am", "dois")
    with pytest.raises(versao.VersionError, match="já existe"):
        versao.tag(version | {"commit": _git(tmp_path, "rev-parse", "HEAD")}, "r", tmp_path)
    with pytest.raises(versao.VersionError, match="sem commit|não tem commit"):
        versao.tag(version | {"commit": None}, "r", tmp_path)


def test_the_reclassification_writes_the_registry_versions_and_keeps_the_previous_catalog(tmp_path, monkeypatch):
    from marketdata.live import update

    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    registry = tmp_path / versao.REGISTRY
    registry.parent.mkdir(parents=True)
    registry.write_bytes((ROOT / versao.REGISTRY).read_bytes())
    entries = json.loads(registry.read_text("utf8"))["releases"]
    for label in entries:
        folder = tmp_path / "data/live" / label
        folder.mkdir(parents=True)
        receipt = {"nome": label, "rodada": label.replace("_base", "")} | ({"base": {"pasta": "data/live/bases/b"}} if label.endswith("_base") else {})
        (folder / "release.json").write_text(json.dumps(receipt), encoding="utf8")
    base = tmp_path / "data/live/bases/b"
    base.mkdir(parents=True)
    (base / "config_used.json").write_text(json.dumps({"inputs": {}, "output": "x", "horizon_months": 3}), encoding="utf8")
    work = tmp_path / "motor/vivo_rodada5"
    work.mkdir(parents=True)
    (work / "assinatura_compartilhada.json").write_text(json.dumps({"arquivos": {}, "configuracoes": "c", "codigo": {}}), encoding="utf8")
    catalog = {"latest": "rodada5_base", "releases": dict.fromkeys(entries, {})}
    (tmp_path / "data/live/catalogo_live.json").write_text(json.dumps(catalog), encoding="utf8")
    out = update.reclassify_versions(tmp_path, catalog)
    written = json.loads((tmp_path / "data/live/catalogo_live.json").read_text("utf8"))
    assert written["releases"] == catalog["releases"] and written["versoes"]["rodada5_base"]["numero"] == "3.0"
    assert json.loads(Path(out["copia_anterior"]).read_text("utf8")) == catalog
    assert out["metodo_conhecido"]["rodada5"] == ["assinatura_compartilhada"] and out["metodo_conhecido"]["rodada4"] == []
    assert out["metodo_conhecido"]["rodada5_base"] == ["assinatura_compartilhada", "configuracao_da_base"]
