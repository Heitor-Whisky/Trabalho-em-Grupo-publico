"""A capitalização nova entra na base num passo com controle próprio (marketdata/cadeia_base/capitalizacao.py): a cadeia inteira num mundo pequeno, da
preflight à cópia, com a tabela trocada depois da trava, e os controles que têm de reprovar."""
import argparse
import json
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadeia_sintetica as mundo  # noqa: E402

from marketdata.cadeia_base import capitalizacao, cli, comum, decisoes, insumos, preflight  # noqa: E402
from marketdata.cadeia_base.config import load  # noqa: E402
from marketdata.services import estimation_preparation, formation_panel  # noqa: E402

CONFIG = Path("config/cadeia_base/sintetica.json")
A, B, C = mundo.COMPANIES[:3]
CHANGE = {(A, "2021-06"): 9000.0, (B, "2021-06"): None, (C, "2022-03"): 777.0, (C, "2020-05"): 1.0}  # troca, perde, troca e um mês que a formação não lê


@pytest.fixture(scope="module")
def approved_world(tmp_path_factory):
    """O mundo com a cadeia rodada até a trava e a base com a capitalização nova preparada e ainda não conferida (as etapas lentas, uma vez só)."""
    root = tmp_path_factory.mktemp("mundo")
    with pytest.MonkeyPatch.context() as m:
        _environment(m, root)
        mundo.montar(root, capitalizacao=True)
        mundo.capitalization(root / "data/research/cap_nova/capitalizacao_documental.parquet", CHANGE)
        raw = json.loads((root / CONFIG).read_text("utf8"))
        raw["capitalizacao_nova"] = {"tabela": "data/research/cap_nova/capitalizacao_documental.parquet", "log_marca": "data/research/cap_nova/log_marca.csv"}
        mundo.write_json(root / CONFIG, raw)
        m.chdir(root)
        plan = cli.ordem(load(CONFIG), CONFIG)
        run(plan[:plan.index(step("conferir-capitalizacao"))])
    return root


def _environment(m, root):
    for k, v in {"MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1"}.items():
        m.setenv(k, v)
    m.setattr(comum, "local_changes", lambda c: [])
    m.setattr(preflight, "local_changes", lambda c: [])


@pytest.fixture
def world(approved_world, monkeypatch):
    _environment(monkeypatch, approved_world)
    monkeypatch.chdir(approved_world)
    return load(CONFIG)


def step(name: str) -> str:
    return f"python -m marketdata cadeia-base {CONFIG.as_posix()} {name}"


def run(commands) -> None:
    """Os comandos que ``plano`` imprime, no mesmo processo."""
    parser = argparse.ArgumentParser()
    cli.adicionar_argumentos(parser)
    for command in commands:
        words = command.split()[3:]
        if words[0] == "formation":
            formation_panel.execute(Path(words[1]))
        elif words[0] == "prepare-estimation":
            estimation_preparation.execute(Path(words[1]))
        else:
            assert cli.executar(parser.parse_args(words[1:])) == 0, command


def sides(c):
    return {"a": decisoes.read_side(c.RUN_BASE / "resultado"), "b": decisoes.read_side(capitalizacao.base_folder(c) / "resultado")}


def compare(c, s, changed=None):
    rows = pl.read_csv(c.O / "capitalizacao/linhas_mudadas.csv", infer_schema_length=0) if changed is None else changed
    old, new = (pl.read_csv(p / "marcas.csv", infer_schema_length=0) for p in (c.LAYERS, capitalizacao.folder(c) / "camadas"))
    marked = old.join(new, on=comum.KEY, suffix="_b").filter(pl.col(capitalizacao.MARK) != pl.col(capitalizacao.MARK + "_b"))
    return capitalizacao.compare(s, json.loads((capitalizacao.base_folder(c) / "base.json").read_text("utf8")), rows, marked)


def test_a_formacao_muda_so_o_valor_de_mercado_e_a_marca_segue_o_log(world):
    receipt = json.loads((world.O / "capitalizacao/formacao.json").read_text("utf8"))
    assert receipt["tudo_ok"] and receipt["B"]["painel"]["mudancas"] == {"perde": 1, "troca": 2} and receipt["B"]["manifest"]["preenchidos_ok"]
    marks = pl.read_csv(capitalizacao.folder(world) / "camadas/marcas.csv", infer_schema_length=0).filter(pl.col(capitalizacao.MARK) == "true")
    assert sorted(marks.select(comum.KEY).rows()) == [(A, "2021-06-30"), (B, "2021-06-30"), (C, "2022-03-31")]


def test_o_controle_aprova_e_reprova_o_que_a_tabela_nao_explica(world):
    out = compare(world, sides(world))
    assert out["tudo_ok"], out
    moved = out["tabelas"]["observacoes_auditadas"]["colunas_mudadas"]
    assert {"market_value", "ln_me", "bm", capitalizacao.MARK} <= set(moved) and moved["market_value"] == 3
    # uma linha a menos na lista das mudadas: a mudança dela fica sem causa
    rows = pl.read_csv(world.O / "capitalizacao/linhas_mudadas.csv", infer_schema_length=0)
    assert "ln_me" in compare(world, sides(world), rows.filter(pl.col("company_id") != C))["tabelas"]["observacoes_auditadas"]["fora"]

    def spoiled(name, edit):
        s = sides(world)
        s["b"][name] = edit(s["b"][name])
        return compare(world, s)
    out = spoiled("base_principal", lambda f: f.with_columns(pl.col("roa_pct") + 1))
    assert not out["tudo_ok"] and "roa_pct" in out["tabelas"]["base_principal"]["fora"]
    out = spoiled("base_principal", lambda f: f.head(f.height - 1))
    assert not out["tudo_ok"] and out["tabelas"]["base_principal"]["linhas"]["so_num_lado"] == 1
    out = spoiled("observacoes_auditadas", lambda f: f.with_columns(pl.when(pl.col("company_id") == A).then(pl.col("ln_me") + 1).otherwise(pl.col("ln_me")).alias("ln_me")))
    assert not out["tudo_ok"] and out["variaveis_fora"]["observacoes_auditadas"]["ln_me"] > 1
    out = spoiled("base_principal", lambda f: f.with_columns(pl.col("bm_winsor") * 2))
    assert not out["tudo_ok"] and "bm_winsor" in out["winsorizacao"]["fora_dos_limites"]
    out = spoiled("limites", lambda t: t | {"_winsor": t["_winsor"].with_columns(pl.col("upper") + 1)})
    assert not out["tudo_ok"] and out["winsorizacao"]["limites_mudados_sem_causa"]
    out = spoiled("sensibilidade", lambda f: f.with_columns(pl.col("observations") + 1))
    assert not out["tudo_ok"] and "main" in out["sensibilidade"]["fora"]


def test_o_valor_lido_tem_de_ser_o_da_tabela_em_toda_linha(world):
    paths = [f / "B/resultado/painel_formacao.parquet" for f in (world.FORMATION, capitalizacao.folder(world) / "formacao")]
    old, new = (pl.read_parquet(p) for p in paths)
    values = ["market_value", "market_value_date"]
    tables = [capitalizacao.monthly(f"data/research/{n}/capitalizacao_documental.parquet", values) for n in ("cap_antiga", "cap_nova")]
    out, changed = capitalizacao.compare_values(old, new, *tables)
    assert out["ok"] and changed.height == 3
    wrong = new.with_columns(pl.when((pl.col("company_id") == A) & pl.col("market_value").is_not_null()).then(pl.col("market_value") * 2).otherwise(pl.col("market_value"))
                             .alias("market_value"))
    out, _ = capitalizacao.compare_values(old, wrong, *tables)
    assert not out["ok"] and list(out["fora_da_tabela"]) == ["depois:market_value"]
    out, _ = capitalizacao.compare_values(old, new.with_columns(pl.col("assets") + 1), *tables)
    assert not out["ok"] and out["colunas_fora"] == ["assets"]


def test_a_copia_leva_a_base_com_a_capitalizacao_nova_e_so_com_a_conferencia(world, monkeypatch):
    """O fim da cadeia: sem a conferência nada é copiado; com ela, a base copiada é a nova, com a marca nova, e a vigia passou limpa em toda etapa."""
    with pytest.raises(SystemExit, match="vigia|conferencia"):
        run([step("copiar")])
    plan = cli.ordem(world, CONFIG)
    run([step("conferir-capitalizacao")])
    # as decisões da base partem da base com a capitalização nova, não da que a trava aprovou
    monkeypatch.setitem(world.raw, "decisoes_da_base", {"fca_situation": True})
    monkeypatch.setattr(decisoes, "apply", lambda cfg, _: cfg | {"quality_flags": cfg["quality_flags"] | {"fca_situation": True}})
    assert decisoes.configurar(world)["origem"] == (capitalizacao.base_folder(world) / "base.json").as_posix()
    assert json.loads((decisoes.folder(world) / "base.json").read_text("utf8"))["inputs"]["row_flags"].endswith("base_capitalizacao/camadas/marcas.csv")
    monkeypatch.undo()
    _environment(monkeypatch, world.ROOT)
    monkeypatch.chdir(world.ROOT)
    run(plan[plan.index(step("conferir-capitalizacao")) + 1:])
    base = pl.read_parquet(world.NEW_BASE / "base_principal.parquet")
    old = pl.read_parquet(world.RUN_BASE / "resultado/base_principal.parquet")
    assert base.height == old.height and not base["market_value"].equals(old["market_value"])
    assert (world.NEW_BASE / "marcas.csv").read_bytes() == (capitalizacao.folder(world) / "camadas/marcas.csv").read_bytes()
    ran = [e for e in insumos.ETAPAS if e not in insumos.ETAPAS_DECISOES]
    assert insumos.vigia_limpa(world, insumos.registros(ran)) == []


def test_a_configuracao_pede_a_tabela_e_o_log_do_mesmo_manifest(world):
    class Fake:
        path = staticmethod(world.path)
        raw = {"capitalizacao_nova": {"tabela": "x"}}
    with pytest.raises(SystemExit, match="pede exatamente"):
        capitalizacao.ligada(Fake())
    Fake.raw = {}
    assert capitalizacao.ligada(Fake()) == {}
    Fake.raw = {"capitalizacao_nova": {"tabela": "data/research/cap_nova/capitalizacao_documental.parquet", "log_marca": "data/research/marcas/log_marca.csv"}}
    with pytest.raises(SystemExit, match="não é a saída que o manifest.json da tabela registrou"):
        capitalizacao.checked_inputs(Fake())
