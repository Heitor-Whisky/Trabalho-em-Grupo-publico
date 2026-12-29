"""A cadeia da base no pacote (marketdata/cadeia_base): as funções trazidas dos scripts dão o mesmo que eles, a configuração da rodada5 monta as
mesmas fontes curadas que o montar.py do Bloco 8, e a vigia dos insumos declarados para a etapa que abre arquivo fora da lista."""
import importlib.machinery
import importlib.util
import json
import os
import sys
from pathlib import Path

import polars as pl
import pytest

from marketdata.cadeia_base import comum, config, insumos, mapa_colunas
from marketdata.cadeia_base.cli import ordem

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/cadeia_base/rodada5_base.json"
V17_CONFIG = ROOT / "examples/prepare_didactic_panel_v17.json"
V17_BASE = ROOT / "versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet"
# cópias dos scripts da rodada4 e do Bloco 8 que as funções do pacote reproduzem (as pastas saíram do master em 13/12/2026, tag arquivo-pre-c1)
REFERENCIA = ROOT / "versionado/audits/cadeia_base_20261212"


def load_script(path: Path, name: str, extra_path: Path = None):
    """Um script de data/ como módulo, com sys.path e sys.modules devolvidos como estavam."""
    saved_path, saved_mods = list(sys.path), set(sys.modules)
    if extra_path:
        sys.path.insert(0, str(extra_path))
    try:
        spec = importlib.util.spec_from_file_location(name, path, loader=importlib.machinery.SourceFileLoader(name, str(path)))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path[:] = saved_path
        for added in set(sys.modules) - saved_mods:
            if added in ("_v16", "_v17", "controle_camadas", "comum", "base_comum"):
                sys.modules.pop(added, None)


@pytest.fixture
def at_root(monkeypatch):
    """Os scripts antigos leem a raiz por Path.cwd()."""
    monkeypatch.chdir(ROOT)


# --- mapa de colunas -----------------------------------------------------------------------------------------------------------------------------

def test_column_map_equals_the_v17_and_bloco8_scripts(legado):
    cfg = json.loads(V17_CONFIG.read_text("utf8"))
    columns = list(pl.read_parquet_schema(V17_BASE))
    v17 = load_script(ROOT / "versionado/audits/didatico_v17_20261030/trava_v17.py", "trava_v17__teste", ROOT / "versionado/audits/didatico_v17_20261030")
    b8 = load_script(REFERENCIA / "referencia_bloco8/trava.py.txt", "trava_bloco8__teste")
    assert mapa_colunas.column_map_v17(cfg, columns) == v17.column_map(cfg, columns)
    assert mapa_colunas.column_map_bloco8(cfg, columns) == b8.column_map(cfg, columns)
    assert mapa_colunas.MARKET_SOURCES == v17.MARKET_SOURCES and mapa_colunas.SUFFIXES == v17.SUFFIXES
    from marketdata.cadeia_base import trava

    assert trava.BLOCO8.TOLERANCE == b8.TOLERANCE and trava.BLOCO8.SCENARIO_TOLERANCE == b8.SCENARIO_TOLERANCE
    frame = pl.DataFrame({"formation_date": ["2020-03-31 00:00:00"], "x": [1]})
    assert trava.day(frame).equals(b8.day(frame))
    assert trava.cause("a", {"k": 1}, 2.0, 1e-7) == b8.cause("a", {"k": 1}, 2.0, 1e-7)


def test_column_map_adds_the_rodada_sources():
    cfg = {"features": [{"name": "revenue_growth_pct", "source": "revenue_ttm"}, {"name": "roa_pct", "source": "net_income_ttm", "denominator": "assets"}],
           "feature_sets": {"x": ["roa_pct"]}, "internal_gap_policy": {"variables": ["revenue_ttm"]}}
    columns = ["company_id", "formation_date", "revenue_growth_pct", "roa_pct", "receita_negativa", "feature_internal_gap", "ln_bm", "bm_pl_total"]
    cfg["features"] += [{"name": "ln_bm", "source": "bm"}, {"name": "bm_pl_total", "source": "bm2"}]
    m = mapa_colunas.column_map(cfg, columns)
    assert m["revenue_growth_pct"] == ["revenue_ttm", *mapa_colunas.GROWTH_SOURCES]
    assert m["receita_negativa"] == ["receita_negativa", "revenue_ttm"]
    assert m["feature_internal_gap"] == ["feature_internal_gap", "revenue_ttm__gap", "revenue_ttm__gap_cause"]
    assert m["ln_bm"] == ["bm"]  # sem o marcador de variável nova da v17
    gap = mapa_colunas.column_map(cfg | {"features": [*cfg["features"], {"name": "revenue_ttm__internal_gap", "source": "revenue_ttm__internal_gap"}]},
                                  [*columns, "revenue_ttm__internal_gap"])
    assert gap["revenue_ttm__internal_gap"][-1] == "revenue_ttm__gap"  # a lacuna interna vem da coluna de lacuna (frame.py)


# --- configuração da rodada5 --------------------------------------------------------------------------------------------------------------------

def test_rodada5_config_builds_the_paths_the_scripts_used(at_root):
    c = config.load(CONFIG)
    assert c.O == (ROOT / "data/audits/rodada5_base_20261212").resolve()
    assert c.PANEL == ROOT / "data/live/rodada5/painel_fundamentos.parquet" and c.OLD_PANEL == ROOT / "data/live/rodada4_base/painel_fundamentos.parquet"
    assert c.CHANGES.name == "mudancas_vs_rodada4_base.parquet" and c.NEW_DOCS_CAUSE == "rodada5: documentos novos ou reapresentados da companhia"
    assert c.RUN == Path("C:/motor_execucoes/vivo_rodada5") and c.BASE_STAGING == Path("C:/motor_execucoes/vivo_rodada5_base")
    assert c.OLD_BASE == ROOT / "data/live/bases/viva_20261125_rodada4" and c.NEW_BASE == ROOT / "data/live/bases/viva_20261125_rodada5"
    assert c.CORRECTIONS_NAME == "correcoes_valor_rodada5.csv" and c.EXPECTED_SAMPLE == {"linhas": 11771, "companhias": 353}
    assert all(p.exists() for p in [*c.curated_files(), c.LINEAGE_CONFIG]), "fontes curadas versionadas"


def test_rodada5_flag_sources_are_the_ones_montar_gave(legado):
    """montar.py do Bloco 8 (SOURCES, CONFIG) mais os logs que controle_marcas_rodada5.flag_sources somava: o mesmo objeto."""
    # o montar.py importa controle_camadas da pasta do Bloco 8, que saiu do master em 13/12/2026: a cópia de referência entra no lugar
    sys.modules["controle_camadas"] = load_script(REFERENCIA / "referencia_bloco8/controle_camadas.py.txt", "controle_camadas")
    try:
        montar = load_script(ROOT / "versionado/research/base_viva_bloco8_20261126/montar.py", "montar__teste")
    finally:
        sys.modules.pop("controle_camadas", None)
    os.chdir(ROOT)  # a configuração lê a raiz do projeto (a fixture volta e desfaz os links)
    c = config.load(CONFIG)
    from marketdata.live import base

    docs = ROOT / "data/live/rodada5/documentos.parquet"
    sources = {k: legado(v) for k, v in montar.SOURCES.__dict__.items()}
    old = base.FlagSources(**{**sources, "live_capitalization": (*sources["live_capitalization"], c.AUDIT_LOG, c.CAP_LOG), "documents": docs})
    assert c.flag_sources(docs) == old
    assert c.LINEAGE_CONFIG == legado(montar.CONFIG)


def test_config_refuses_missing_fields(tmp_path):
    raw = json.loads(CONFIG.read_text("utf8"))
    raw.pop("regra_da_trava")
    path = tmp_path / "x.json"
    path.write_text(json.dumps(raw), encoding="utf8")
    with pytest.raises(SystemExit, match="regra_da_trava"):
        config.load(path)


def test_plan_lists_the_steps_in_order(at_root):
    c = config.load(CONFIG)
    steps = ordem(c, Path("config/cadeia_base/rodada5_base.json"))
    assert len(steps) == 15 and steps[0].endswith(" preflight") and steps[-1].endswith(" copiar")
    assert [s.split("rodada5_base.json ")[-1] for s in steps[10:14]] == ["recontar-cenarios --lado a", "recontar-cenarios --lado b", "recalcular-marcas", "trava"]
    assert "formation C:/motor_execucoes/vivo_rodada5_base/formacao/A/formacao.json" in steps[3]
    assert "prepare-estimation C:/motor_execucoes/vivo_rodada5_base/base/base.json" in steps[9]


# --- funções puras: as mesmas da cadeia da rodada4 (versionada) ---------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def r4():
    folder = REFERENCIA / "referencia_rodada4"
    saved, path = {n: sys.modules.pop(n, None) for n in ("comum", "base_comum")}, list(sys.path)
    sys.path.insert(0, str(folder))
    try:
        out = {}
        for name in ("comum", "base_comum"):
            source = folder / f"{name}.py.txt"
            spec = importlib.util.spec_from_file_location(name, source, loader=importlib.machinery.SourceFileLoader(name, str(source)))
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            out[name] = module
        yield out
    finally:
        sys.path[:] = path
        for n in ("comum", "base_comum"):
            sys.modules.pop(n, None)
            if saved[n] is not None:
                sys.modules[n] = saved[n]


def test_pure_functions_equal_the_rodada4_chain(r4):
    a = pl.DataFrame({"k": ["1", "2", "3", "4"], "x": [1.0, float("nan"), None, 2.0], "d": ["2020-01-01 00:00:00", "b", None, "c"], "l": [["a", "b"], ["c"], None, []]})
    b = pl.DataFrame({"k": ["1", "2", "3", "5"], "x": [1.0, float("nan"), 3.0, 2.0], "d": ["2020-01-01", "b", "z", "c"], "l": [["b", "a"], ["c"], None, ["q"]]})
    j = a.join(b, on="k", how="inner", suffix="@b")
    for col in ("x", "d", "l"):
        mine = j.select(comum.exact_differs(col, f"{col}@b", a.schema[col], b.schema[col]))
        theirs = j.select(r4["comum"].exact_differs(col, f"{col}@b", a.schema[col], b.schema[col]))
        assert mine.equals(theirs)
    assert comum.field_diff(a, b, ["k"]).equals(r4["base_comum"].field_diff(a, b, ["k"]))
    for x, y in (("a|b", "b|a"), ("a", "a"), (None, "a"), ("a|b", "a|c")):
        assert comum.is_order_only(x, y) == r4["base_comum"].is_order_only(x, y)
    cols, panel = ["company_id", "formation_date", "v10d_revenue", "revenue", "assets", "beta"], ["company_id", "revenue", "assets"]
    assert comum.panel_sources(cols, panel) == r4["base_comum"].panel_sources(cols, panel)


def test_key_and_lookup_read_both_path_forms(tmp_path):
    raw = json.loads(CONFIG.read_text("utf8"))
    c = config.Cadeia(arquivo=CONFIG, raw=raw, ROOT=tmp_path)
    table = {str(tmp_path / "data/x.parquet").replace("/", "\\"): "a", "data/y.parquet": "b"}
    assert comum.lookup(c, table, "data/x.parquet") == "a" and comum.lookup(c, table, tmp_path / "data/y.parquet") == "b"


def test_identity_includes_the_chain_configuration(tmp_path):
    c = config.load(CONFIG)
    found = comum.identity(c, comum.module("comum"))
    assert set(found) == {"marketdata/cadeia_base/comum.py", "config/cadeia_base/rodada5_base.json"}  # relativos ao checkout do código


# --- insumos declarados -------------------------------------------------------------------------------------------------------------------------

@pytest.fixture
def small(tmp_path):
    raw = json.loads(CONFIG.read_text("utf8"))
    raw |= {"motor": str(tmp_path / "motor"), "rodada": str(tmp_path / "motor/vivo_rodada5"), "staging": str(tmp_path / "motor/vivo_rodada5_base"),
            "staging_anterior": str(tmp_path / "motor/vivo_rodada4_base"), "rodada_anterior": str(tmp_path / "motor/vivo_rodada4")}
    c = config.Cadeia(arquivo=CONFIG, raw=raw, ROOT=tmp_path)
    for p in (c.PANEL, c.OLD_PANEL, tmp_path / "data/live/outro.parquet", c.BASE_STAGING / "formacao/A/x.csv"):
        p.parent.mkdir(parents=True, exist_ok=True)
        pl.DataFrame({"a": [1]}).write_parquet(p) if p.suffix == ".parquet" else p.write_text("a\n1\n", encoding="utf8")
    return c


def test_watch_lets_declared_reads_through_and_records_them(small):
    with insumos.vigiar(small, "comparar-formacao") as v:
        pl.read_parquet(small.PANEL)
        open(small.BASE_STAGING / "formacao/A/x.csv", encoding="utf8").read()
    assert not v.fora
    rows = pl.read_csv(small.O / "aberturas/comparar-formacao.csv")
    assert rows["declarado"].to_list() == [True, True] and set(rows["via"]) == {"polars.read_parquet", "python"}


def test_watch_stops_an_undeclared_read(small):
    other = small.ROOT / "data/live/outro.parquet"
    with pytest.raises(SystemExit, match="fora dos insumos declarados"):
        with insumos.vigiar(small, "comparar-formacao"):
            pl.read_parquet(other)
    with pytest.raises(SystemExit, match="fora dos insumos declarados"):
        with insumos.vigiar(small, "celulas-painel"):
            open(small.BASE_STAGING / "formacao/A/x.csv", encoding="utf8").read()  # o staging não é insumo das células do painel
    assert "outro.parquet" not in pl.read_csv(small.O / "aberturas/celulas-painel.csv")["caminho"].str.join("")


def test_watch_only_records_when_asked(small):
    with insumos.vigiar(small, "comparar-formacao", exigir=False) as v:
        pl.read_parquet(small.ROOT / "data/live/outro.parquet")
    assert len(v.fora) == 1
    assert pl.read_parquet is not None and pl.read_parquet.__name__ == "read_parquet"  # a leitura do polars volta a ser a original


def test_watch_ignores_code_and_writes(small):
    (small.ROOT / "marketdata").mkdir(exist_ok=True)
    (small.ROOT / "marketdata/x.py").write_text("", encoding="utf8")
    with insumos.vigiar(small, "comparar-formacao") as v:
        open(small.ROOT / "marketdata/x.py", encoding="utf8").read()
        with open(small.ROOT / "data/live/escrita.txt", "w", encoding="utf8") as f:
            f.write("x")
    assert not v.fora and not v.aberturas


def test_watch_ignores_the_project_code_when_the_project_sits_inside_the_engine_folder(tmp_path):
    """No PC, o worktree da prova chegou a ficar em C:/motor_execucoes: o código do projeto não é dado do motor."""
    raw = json.loads(CONFIG.read_text("utf8")) | {"motor": str(tmp_path)}
    root = tmp_path / "worktree"
    c = config.Cadeia(arquivo=CONFIG, raw=raw, ROOT=root)
    for p in (root / "scripts/x.py", root / "data/live/outro.parquet", tmp_path / "vivo_x/dado.csv"):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("a\n", encoding="utf8")
    v = insumos.Vigia(c, "comparar-formacao", exigir=False)
    assert not v.vigiado(root / "scripts/x.py") and v.vigiado(root / "data/live/outro.parquet") and v.vigiado(tmp_path / "vivo_x/dado.csv")


def test_watch_sees_a_read_outside_every_known_folder(small, tmp_path_factory):
    """Regra invertida: arquivo fora do projeto, do motor, do Python e do sistema é dado (antes passava sem registro)."""
    other = tmp_path_factory.mktemp("fora") / "planilha.csv"
    other.write_text("a\n1\n", encoding="utf8")
    with insumos.vigiar(small, "comparar-formacao", exigir=False) as v:
        open(other, encoding="utf8").read()
        open(Path(json.__file__), encoding="utf8").read()  # biblioteca padrão: código
    assert [Path(f).name for f in v.fora] == ["planilha.csv"]


def test_watch_lets_a_step_reread_what_it_wrote(small):
    """configurar-formacao grava formacao.json e relê para o sha256: reler a própria saída não é insumo."""
    own = small.ROOT / "data/live/saida_da_etapa.json"
    with insumos.vigiar(small, "celulas-painel") as v:
        with open(own, "w", encoding="utf8") as f:
            f.write("{}")
        open(own, encoding="utf8").read()
    assert not v.fora
    with insumos.vigiar(small, "configurar-formacao") as v:
        (small.FORMATION / "A").mkdir(parents=True, exist_ok=True)
        (small.FORMATION / "A/formacao.json").write_text("{}", encoding="utf8")
        open(small.FORMATION / "A/formacao.json", encoding="utf8").read()
    assert not v.fora


def test_every_step_has_a_declaration_and_every_group_exists(small):
    groups = insumos.grupos(small)
    assert set(insumos.ETAPAS) == {"preflight", "celulas-painel", "configurar-formacao", "comparar-formacao", "controle-marcas", "camadas", "configurar-base",
                                   "recontar-cenarios", "recalcular-marcas", "trava", "configurar-capitalizacao",
                                   "conferir-formacao-capitalizacao", "conferir-capitalizacao", "configurar-mercado", "conferir-formacao-mercado", "conferir-mercado", "configurar-retornos", "conferir-formacao-retornos",
                                   "conferir-retornos", "configurar-sinais", "conferir-formacao-sinais", "conferir-sinais", "configurar-decisoes", "conferir-decisoes", "copiar"}
    assert all(g in groups for names in insumos.ETAPAS.values() for g in names)
    assert os.path.basename(insumos.__file__) == "insumos.py"


def test_the_proof_config_differs_from_the_round_only_where_the_proof_needs():
    """A prova de equivalência depois do registro: pastas próprias, base nova que não existe e o catálogo de antes; o resto igual, para os mesmos bytes."""
    raw = {n: json.loads((ROOT / f"config/cadeia_base/{n}.json").read_text("utf8")) for n in ("rodada5_base", "rodada5_base_prova")}
    changed = {k for k in raw["rodada5_base"].keys() | raw["rodada5_base_prova"].keys() if raw["rodada5_base"].get(k) != raw["rodada5_base_prova"].get(k)}
    assert changed == {"descricao", "staging", "recibos", "base_nova", "catalogo", "prova", "trava"}
    assert {k: v for k, v in raw["rodada5_base_prova"]["trava"].items() if k != "pasta_dos_cenarios"} == {
        k: v for k, v in raw["rodada5_base"]["trava"].items() if k != "pasta_dos_cenarios"}
    c = config.load(ROOT / "config/cadeia_base/rodada5_base_prova.json")
    assert c.CATALOG.as_posix().endswith("catalogo_live_antes_do_registro.json") and c.BASE_LABEL == "rodada5_base"
    assert config.load(ROOT / "config/cadeia_base/rodada5_base.json").CATALOG == c.LIVE / "catalogo_live.json"


def test_the_proof_runs_over_a_registered_release_but_never_copies(tmp_path):
    raw = json.loads((ROOT / "config/cadeia_base/rodada5_base_prova.json").read_text("utf8"))
    for prova in (True, False):
        c = config.Cadeia(arquivo=CONFIG, raw=raw | {"prova": prova}, ROOT=tmp_path)
        (c.LIVE / c.BASE_LABEL).mkdir(parents=True, exist_ok=True)  # a release já registrada
        if prova:
            comum.guard_published(c)
            with pytest.raises(SystemExit, match="cópia não roda"):
                importlib.import_module("marketdata.cadeia_base.copiar").main(c)
        else:
            with pytest.raises(SystemExit, match="já foi copiada ou publicada"):
                comum.guard_published(c)


@pytest.mark.parametrize("etapa", ["recontar_cenarios", "recalcular_marcas"])
def test_the_new_lock_steps_refuse_a_registered_base_and_need_the_preflight(tmp_path, etapa):
    """Revisão do PR 75: recontar-cenarios e recalcular-marcas ganham as guardas das outras etapas (o script não as tinha)."""
    raw = json.loads(CONFIG.read_text("utf8")) | {"motor": str(tmp_path / "motor")}
    c = config.Cadeia(arquivo=CONFIG, raw=raw, ROOT=tmp_path)
    mod = importlib.import_module(f"marketdata.cadeia_base.{etapa}")
    run = (lambda: mod.main(c, "a")) if etapa == "recontar_cenarios" else (lambda: mod.main(c))
    (c.LIVE / c.BASE_LABEL).mkdir(parents=True)
    with pytest.raises(SystemExit, match="já foi copiada ou publicada"):
        run()
    (c.LIVE / c.BASE_LABEL).rmdir()
    with pytest.raises(SystemExit, match="preflight.json não aprovou"):
        run()
    assert c.CAPTURE in c.WRITABLE and not (c.CAPTURE / "a").exists()


def test_proof_comparison_accepts_only_folder_names_and_code_fields(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("comparar_retrato", ROOT / "versionado/audits/cadeia_base_20261212/comparar_retrato.py")
    comparar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(comparar)
    ref, new = tmp_path / "recibos", tmp_path / "recibos_prova"
    ref.mkdir()
    new.mkdir()
    old_json = {"tudo_ok": True, "pasta": f"{ref.as_posix()}/trava", "identidade": {"a.py": "1"}}
    (ref / "trava.json").write_text(json.dumps(old_json), encoding="utf8")
    (ref / "dados.csv").write_bytes(b"x\r\n1\r\n")
    (ref / "outro.csv").write_bytes(b"x\n1\n")
    (new / "trava.json").write_text(json.dumps({**old_json, "pasta": f"{new.as_posix()}/trava", "identidade": {"b.py": "2"}}), encoding="utf8")
    (new / "dados.csv").write_bytes(b"x\r\n1\r\n")
    (new / "outro.csv").write_bytes(b"x\n2\n")
    retrato = {"raizes": {"recibos": {"raiz": str(ref), "lista": [{"caminho": n, "sha256": comparar.sha(ref / n)} for n in ("trava.json", "dados.csv", "outro.csv")]}}}
    (tmp_path / "retrato.json").write_text(json.dumps(retrato), encoding="utf8")
    monkeypatch.setattr(sys, "argv", ["x", str(tmp_path / "retrato.json"), "--saida", str(tmp_path / "prova.json")])
    with pytest.raises(SystemExit):
        comparar.main()
    res = json.loads((tmp_path / "prova.json").read_text("utf8"))
    assert res["iguais"] == 1 and list(res["recibos_so_codigo"]) == ["recibos/trava.json"]
    assert [d["arquivo"] for d in res["diferentes"]] == ["recibos/outro.csv"] and not res["tudo_ok"]


def test_proof_comparison_reaches_tudo_ok_alone_over_run_ids_and_cited_hashes(tmp_path, monkeypatch):
    """A prova do PR 74 precisou de leitura à mão: id da execução da trava-mestra e sha256 de configurações que citam as pastas _prova."""
    spec = importlib.util.spec_from_file_location("comparar_retrato", ROOT / "versionado/audits/cadeia_base_20261212/comparar_retrato.py")
    comparar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(comparar)
    ref, new = tmp_path / "recibos", tmp_path / "recibos_prova"
    for root, run in ((ref, "r1"), (new, "r2")):
        root.mkdir()
        (root / "config.json").write_text(json.dumps({"saida": f"{root.as_posix()}/base"}), encoding="utf8")
        (root / "celulas.csv").write_text(f"a,execucao,b\n1,{run},2\n", encoding="utf8")
    cite = lambda root, run: {"execucao": run, "config": comparar.sha(root / "config.json"), "celulas": comparar.sha(root / "celulas.csv")}
    (ref / "trava.json").write_text(json.dumps(cite(ref, "r1")), encoding="utf8")
    (new / "trava.json").write_text(json.dumps(cite(new, "r2")), encoding="utf8")
    (ref / "resumo.json").write_text(json.dumps({"trava": comparar.sha(ref / "trava.json")}), encoding="utf8")  # cita um recibo
    (new / "resumo.json").write_text(json.dumps({"trava": comparar.sha(new / "trava.json")}), encoding="utf8")
    names = ("resumo.json", "trava.json", "config.json", "celulas.csv")
    retrato = {"raizes": {"recibos": {"raiz": str(ref), "lista": [{"caminho": n, "sha256": comparar.sha(ref / n)} for n in names]}}}
    (tmp_path / "retrato.json").write_text(json.dumps(retrato), encoding="utf8")
    monkeypatch.setattr(sys, "argv", ["x", str(tmp_path / "retrato.json"), "--saida", str(tmp_path / "prova.json")])
    comparar.main()
    res = json.loads((tmp_path / "prova.json").read_text("utf8"))
    assert res["tudo_ok"] and res["csv_sem_execucao"] == ["recibos/celulas.csv"] and res["iguais_trocando_pastas"] == 1
    assert sorted(res["sha_citado_de_arquivo_aceito"]) == ["recibos/resumo.json", "recibos/trava.json"]
    # uma célula de dado diferente continua reprovando, e o recibo que cita o CSV também
    (new / "celulas.csv").write_text("a,execucao,b\n1,r2,3\n", encoding="utf8")
    with pytest.raises(SystemExit):
        comparar.main()
    res = json.loads((tmp_path / "prova.json").read_text("utf8"))
    assert sorted(d["arquivo"] for d in res["diferentes"]) == ["recibos/celulas.csv", "recibos/resumo.json", "recibos/trava.json"]


# --- revisão independente do PR 74 ----------------------------------------------------------------------------------------------------------------

def test_watch_covers_every_polars_reader_and_pyarrow(small, tmp_path):
    """M3: todo read_*/scan_* do polars, pelo prefixo (read_json e read_ndjson incluídos), e o pyarrow.parquet."""
    import pyarrow.parquet as pq

    other = small.ROOT / "data/live/outro.json"
    other.write_text("[]", encoding="utf8")
    with insumos.vigiar(small, "comparar-formacao", exigir=False) as v:
        assert all(getattr(pl, n).__name__ == n and getattr(pl, n) is not None for n in insumos.polars_readers(pl))
        pl.read_json(other)
        pq.read_table(small.ROOT / "data/live/outro.parquet")
    vias = {via for _, via, _, ok in v.aberturas if not ok}
    assert {"polars.read_json", "pyarrow.parquet.read_table"} <= vias
    assert {"read_json", "read_ndjson", "scan_ndjson", "read_parquet_metadata"} <= set(insumos.polars_readers(pl))
    assert pl.read_json.__module__.startswith("polars")  # volta ao original


def test_a_swallowed_stop_still_fails_the_command_and_the_copy(small, monkeypatch):
    """M2: a parada engolida no caminho não aprova a etapa; --so-registrar e abertura fora ficam no resumo, e a cópia recusa."""
    from marketdata.cadeia_base import cli

    def step(c):
        try:
            pl.read_parquet(c.ROOT / "data/live/outro.parquet")
        except BaseException:
            pass

    monkeypatch.setattr(cli, "load", lambda _: small)
    monkeypatch.setattr(cli, "_etapas", lambda: {"comparar-formacao": step})
    args = type("A", (), {"config": CONFIG, "etapa": "comparar-formacao", "so_registrar": False, "retomar": False})()
    assert cli.executar(args) == 1
    summary = json.loads((small.O / "aberturas/comparar-formacao.json").read_text("utf8"))
    assert summary["modo"] == "exigir" and summary["fora"] == 1 and not summary["limpa"]
    args.so_registrar = True
    assert cli.executar(args) == 0
    assert json.loads((small.O / "aberturas/comparar-formacao.json").read_text("utf8"))["modo"] == "so_registrar"
    with insumos.vigiar(small, "celulas-painel"):
        pass
    assert insumos.vigia_limpa(small, ["celulas-painel"]) == []
    bad = insumos.vigia_limpa(small, ["celulas-painel", "comparar-formacao", "trava"])
    assert [b.split(":")[0] for b in bad] == ["comparar-formacao", "trava"]


def test_each_recount_side_keeps_its_own_vigia_record(small):
    """Revisão do PR 75, M1: o lado B não sobrescreve o registro do lado A, e a cópia exige os dois."""
    assert insumos.registros(["camadas", "recontar-cenarios", "trava"]) == ["camadas", "recontar-cenarios-a", "recontar-cenarios-b", "trava"]
    with insumos.vigiar(small, "recontar-cenarios", registro="recontar-cenarios-a"):
        pass
    assert (small.O / "aberturas/recontar-cenarios-a.json").exists() and not (small.O / "aberturas/recontar-cenarios.json").exists()
    bad = insumos.vigia_limpa(small, insumos.registros(["recontar-cenarios"]))
    assert [b.split(":")[0] for b in bad] == ["recontar-cenarios-b"]
    with insumos.vigiar(small, "recontar-cenarios", registro="recontar-cenarios-b"):
        pass
    assert insumos.vigia_limpa(small, insumos.registros(["recontar-cenarios"])) == []


def test_git_checks_run_in_the_code_checkout(tmp_path, monkeypatch):
    """M1: o commit e as mudanças locais do motor vêm do checkout do código, mesmo com os dados em outra raiz (MARKETDATA_ROOT)."""
    calls = []
    monkeypatch.setattr(comum.subprocess, "run", lambda cmd, cwd=None, **k: calls.append((cmd[1], Path(cwd))) or type("R", (), {"stdout": "", "returncode": 0})())
    c = config.Cadeia(arquivo=CONFIG, raw=json.loads(CONFIG.read_text("utf8")), ROOT=tmp_path)
    comum.code_commit(c)
    comum.local_changes(c)
    comum.engine_changed_since(c, "abc")
    assert calls[0] == ("rev-parse", comum.CODE_ROOT) and calls[1] == ("status", comum.CODE_ROOT) and calls[2] == ("status", tmp_path)
    assert calls[3] == ("diff", comum.CODE_ROOT) and not comum.same_checkout(c)


def test_code_identity_ignores_line_endings(tmp_path):
    """B2: o mesmo módulo com CRLF e LF tem a mesma identidade (como code_identity)."""
    (tmp_path / "a.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    (tmp_path / "b.py").write_bytes(b"x = 1\ny = 2\n")
    assert comum.code_sha(tmp_path / "a.py") == comum.code_sha(tmp_path / "b.py")
# --- regra nova da trava (3ª revisão independente): a mesma lógica dos scripts que registraram a rodada5_base ----------------------------------------

REFERENCIA_R3 = ROOT / "versionado/audits/cadeia_base_20261212/referencia_r3"
# só estas funções mudam na migração: os caminhos e chaves vêm da configuração (_bind, decided), a identidade é a dos módulos, e o Bloco 8 está aqui
ADAPTADAS = {"trava": {"column_map", "evidence_chain", "lock_config", "main", "origin_proof", "own_layer_causes", "bloco8",
                       # 28/12/2026: a prova pelo documento (provas_documento.py), que a rodada5 não tinha
                       "prove", "sample_proofs", "negative_controls", "complete_flip_proofs", "swapped_controls", "scenario_recount", "maturity_proof",
                       "own_reasons_proven"},
             "recalcular_marcas": {"main", "revisions", "Names"}, "recontar_cenarios": {"main"}, "copiar_base": {"approved_lock", "main", "stale_evidence"}}
MODULOS = {"trava": "trava", "recalcular_marcas": "recalcular_marcas", "recontar_cenarios": "recontar_cenarios", "copiar_base": "copiar"}


def _definitions(text: str) -> dict:
    import ast

    out = {}
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            out[node.name] = ast.dump(node)
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets):
            for t in node.targets:
                out[t.id] = ast.dump(node.value)
    return out


@pytest.mark.parametrize("script", sorted(MODULOS))
def test_the_new_lock_modules_keep_every_function_of_the_registered_scripts(script):
    """Toda função e constante dos scripts da 3ª revisão (que registraram a rodada5_base) está no módulo com a mesma árvore sintática, salvo as adaptadas."""
    ref = _definitions((REFERENCIA_R3 / f"{script}.py.txt").read_text("utf8"))
    mod = _definitions((ROOT / f"marketdata/cadeia_base/{MODULOS[script]}.py").read_text("utf8"))
    functions = {k for k in ref if not k.isupper()}
    missing = sorted(functions - set(mod) - ADAPTADAS[script])
    changed = sorted(k for k in functions & set(mod) if ref[k] != mod[k] and k not in ADAPTADAS[script])
    assert not missing and not changed, (missing, changed)
    # constantes que não dependem da pasta dos recibos: iguais
    consts = [k for k in ref if k.isupper() and k in mod and "None" not in mod[k] and k not in ("SIDES",)]
    assert all(ref[k] == mod[k] for k in consts), [k for k in consts if ref[k] != mod[k]]


def test_the_lock_variant_comes_from_the_configuration():
    from marketdata.cadeia_base import trava

    c = config.load(CONFIG)
    assert trava.decided(c) == {"nome": "aceitar_com_motivos_proprios", "aceita": True, "motivos_proprios": True, "nome_pela_trilha": True}
    raw = json.loads(CONFIG.read_text("utf8"))
    other = config.Cadeia(arquivo=CONFIG, raw=raw | {"trava": raw["trava"] | {"nome_pela_trilha": False}}, ROOT=ROOT)
    assert trava.decided(other)["nome"] == "aceitar_com_motivos_proprios_sem_trilha"
    # revisão do PR 75, M2: as três chaves são decisões, sem omissão
    for key in config.TRAVA_KEYS:
        with pytest.raises(SystemExit, match=key):
            config.Cadeia(arquivo=CONFIG, raw=raw | {"trava": {k: v for k, v in raw["trava"].items() if k != key}}, ROOT=ROOT)
    with pytest.raises(SystemExit, match="trava"):
        config.Cadeia(arquivo=CONFIG, raw={k: v for k, v in raw.items() if k != "trava"}, ROOT=ROOT)
    trava._bind(c)
    assert trava.SCEN == c.O / "cenarios" and trava.CELLS == c.O / "formacao/celulas_B.csv" and trava.LOCK_LABELS["b"] == "viva_20261125_rodada5"
    from marketdata.cadeia_base import recalcular_marcas

    recalcular_marcas._bind(c)
    assert recalcular_marcas.CAPTURE.as_posix() == "C:/motor_execucoes/rodada5_base_cenarios_4"
    assert recalcular_marcas.SIDES["a"]["documentos"] == c.LIVE / "rodada4/documentos.parquet"


def test_the_copy_gate_refuses_a_lock_that_is_not_the_decided_variant(tmp_path):
    from marketdata.cadeia_base import copiar, trava

    raw = json.loads(CONFIG.read_text("utf8")) | {"recibos": str(tmp_path)}
    c = config.Cadeia(arquivo=CONFIG, raw=raw, ROOT=ROOT)
    ok = {"tudo_ok": True, "variante": {"nome": "aceitar_com_motivos_proprios", "aceita_so_elegibilidade": True, "motivos_proprios_dos_cenarios": True,
                                        "nome_pela_trilha": True}, "evidencia": {"ok": True, "sha256": {}}, "pasta_saida": "trava_x", "sha256_causas": {"a.csv": "0"},
          "identidade": comum.identity(c, *comum.modules(*trava.IDENTITY))}
    (tmp_path / "trava_x/causas").mkdir(parents=True)
    (tmp_path / "trava_x/causas/a.csv").write_text("a\n", encoding="utf8")
    ok["sha256_causas"]["a.csv"] = comum.sha(tmp_path / "trava_x/causas/a.csv")
    (tmp_path / "trava_aceitar_com_motivos_proprios.json").write_text(json.dumps(ok), encoding="utf8")
    assert copiar.approved_lock(c)["tudo_ok"]
    for bad in ({"variante": {**ok["variante"], "nome_pela_trilha": False}}, {"identidade": {"x": "y", **{k: "0" for k in ok["identidade"]}}},
                {"sha256_causas": {"a.csv": "outro"}}):
        (tmp_path / "ruim.json").write_text(json.dumps(ok | bad), encoding="utf8")
        with pytest.raises(SystemExit, match="não aprovou"):
            copiar.approved_lock(c, tmp_path / "ruim.json")


def test_a_base_configuration_brings_the_dictionary_next_to_its_documents(small):
    """A preparação lê o dicionário do release dos documentos (prova do PR 75: lado A da recontagem leu data/live/rodada4/dicionario.parquet)."""
    small.OLD_BASE.mkdir(parents=True, exist_ok=True)
    (small.OLD_BASE / "base_rodada.json").write_text(json.dumps({"inputs": {"documents": "data/live/rodada4/documentos.parquet"}}), encoding="utf8")
    files = insumos.grupos(small)["insumos_da_base_anterior"][0]
    assert small.ROOT / "data/live/rodada4/dicionario.parquet" in files


def test_bare_so_conferir_trava_checks_the_decided_lock(monkeypatch):
    """Prova do PR 75: --so-conferir-trava sem argumento confere a trava decidida (antes virava Path("") = ".")."""
    from marketdata.cadeia_base import cli, copiar

    parser = __import__("argparse").ArgumentParser()
    cli.adicionar_argumentos(parser)
    assert parser.parse_args([str(CONFIG), "copiar", "--so-conferir-trava"]).so_conferir_trava == ""
    seen = []
    monkeypatch.setattr(copiar, "approved_lock", lambda c, path=None: seen.append(path) or {})
    copiar.main(config.load(CONFIG), so_conferir_trava="")
    copiar.main(config.load(CONFIG), so_conferir_trava="outro.json")
    assert seen == [None, Path("outro.json")]


def test_a_step_holds_the_heavy_work_lock_and_refuses_when_another_has_it(small, monkeypatch, tmp_path):
    """B4 da fase F: a etapa segura o pesado.lock enquanto roda, sai com o código 3 se outro trabalho o tem, e o preflight não o pega."""
    from marketdata.cadeia_base import cli
    from marketdata.live import conferencia

    monkeypatch.setenv(conferencia.TRAVA_ENV, str(tmp_path / "trava/pesado.lock"))
    seen = []
    step = lambda c, **k: seen.append((conferencia.dono_da_trava() or {}).get("oque"))
    monkeypatch.setattr(cli, "load", lambda _: small)
    monkeypatch.setattr(cli, "_etapas", lambda: {"comparar-formacao": step, "preflight": step})
    args = type("A", (), {"config": CONFIG, "etapa": "comparar-formacao", "so_registrar": False, "retomar": False, "esperar": False})()
    assert cli.executar(args) == 0
    args.etapa = "preflight"
    assert cli.executar(args) == 0
    assert seen == [f"cadeia-base {small.BASE_LABEL} comparar-formacao", None]
    assert not (tmp_path / "trava/pesado.lock").exists()

    def busy(*a, **k):
        raise conferencia.Ocupado("trabalho pesado em curso: rodada")

    monkeypatch.setattr(conferencia, "uma_por_vez", busy)
    args.etapa = "comparar-formacao"
    assert cli.executar(args) == conferencia.OCUPADO and len(seen) == 2
