"""O mercado estendido entra na base num passo com controle próprio (marketdata/cadeia_base/mercado.py): a cadeia num mundo em que a base anterior lê o mercado
até um corte que deixa a última janela aberta, com os retornos novos depois e a cópia no fim, e os controles que têm de reprovar."""
import json
import shutil
import sys
from datetime import date
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadeia_sintetica as mundo  # noqa: E402
from test_cadeia_capitalizacao import CAP, CHANGE, CONFIG, OLD_CAP, _environment, run, step  # noqa: E402

from marketdata.cadeia_base import capitalizacao, cli, comum, decisoes, mercado, retornos  # noqa: E402
from marketdata.cadeia_base.config import load  # noqa: E402

A = mundo.COMPANIES[0]
CUT = date(2024, 2, 15)
OPEN = "2023-12-31"  # a janela que termina depois do corte
NEW, RET = "data/research/mercado_novo", "data/research/ret_novo"


@pytest.fixture(scope="module")
def approved_world(tmp_path_factory):
    """A cadeia até a base com o mercado estendido preparada e ainda não conferida."""
    root = tmp_path_factory.mktemp("mundo")
    with pytest.MonkeyPatch.context() as m:
        _environment(m, root)
        mundo.montar(root, capitalizacao=True, retornos=True, corte=CUT, a_antiga=date(2024, 1, 31))
        mundo.capitalization(root / CAP, CHANGE, against=root / OLD_CAP)
        mundo.b3_series(root / NEW / "precos.parquet", root / RET / "series_b3.parquet", cash={(A, "2024-03-05"): .2})  # provento grande na janela nova
        mundo.exit_registry(root / RET / "registro.csv")
        mundo.installments(root / RET / "parcelas.csv")
        raw = json.loads((root / CONFIG).read_text("utf8"))
        raw["capitalizacao_nova"] = {"tabela": "data/research/cap_nova/capitalizacao_documental.parquet", "log_marca": "data/research/cap_nova/log_marca.csv"}
        raw["mercado_estendido"] = {"pasta": NEW, "fila_lida": f"{NEW}/fila_lida.csv", "outros": {"risk_free": f"{NEW}/cdi.parquet", "market_factors": f"{NEW}/nefin.csv"}}
        raw["retornos_novos"] = {"registro": f"{RET}/registro.csv", "series_b3": [f"{RET}/series_b3.parquet"], "declaracao": f"{RET}/declaracao.json", "parcelas": f"{RET}/parcelas.csv"}
        mundo.write_json(root / CONFIG, raw)
        m.chdir(root)
        plan = cli.ordem(load(CONFIG), CONFIG)
        first = plan.index(step("configurar-mercado"))
        assert plan.index(step("conferir-capitalizacao")) < first < plan.index(step("configurar-retornos"))
        run(plan[:first])
        queue = pl.read_csv(root / NEW / "fila_mercado.csv", infer_schema_length=0)
        queue.with_columns(pl.lit(" ").alias("leitura")).write_csv(root / NEW / "fila_lida.csv")
        with pytest.raises(SystemExit, match="1 pontos da fila"):  # a fila sem leitura não deixa o passo começar
            run([plan[first]])
        queue.with_columns(pl.lit("saiu da bolsa em 2022").alias("leitura")).write_csv(root / NEW / "fila_lida.csv")
        run(plan[first:plan.index(step("conferir-mercado"))])
    return root


@pytest.fixture
def world(approved_world, monkeypatch):
    _environment(monkeypatch, approved_world)
    monkeypatch.chdir(approved_world)
    return load(CONFIG)


def panels(c):
    return [pl.read_parquet(p / "B/resultado/painel_formacao.parquet") for p in (mercado.origin(c)["formacao"], mercado.folder(c) / "formacao")]


def bars(c):
    root = mercado.folder(c) / "formacao/B"
    return mercado.bars_of(comum.read_json(root / "formacao.json"), pl.read_parquet(root / "resultado/calendario.parquet"))


def test_so_a_janela_aberta_no_corte_ganha_retorno(world):
    assert mercado.origin(world)["base"] == capitalizacao.base_folder(world) and retornos.origin(world)["base"] == mercado.base_folder(world)
    old, new = panels(world)
    day = pl.col("formation_date").cast(pl.String) == OPEN
    assert old.filter(day)["return_yahoo_adj_3m"].is_null().all() and new.filter(day)["return_yahoo_adj_3m"].is_not_null().any()
    assert new.filter(day & pl.col("return_yahoo_adj_3m").is_not_null())["excess_rf_return_3m"].is_not_null().all()
    last = sorted(mercado.LAST_BAR)
    assert old.filter(~day).drop(last).equals(new.filter(~day).drop(last))
    receipt = comum.read_json(world.O / "mercado/formacao.json")
    assert receipt["B"]["painel"]["janelas_abertas"]["datas"] == [OPEN]
    assert receipt["datas_da_configuracao"]["market_coverage_end"] == ["2024-02-15", "2024-04-30"]


def test_a_formacao_a_do_bloco_8_fica_com_o_mercado_dela(world):
    """Na cadeia que vem do Bloco 8 só a B lê o mercado que a montagem estende: a A segue com o seu, e o passo não a recusa por isso."""
    config, receipt = (comum.read_json(world.O / f"mercado/{n}.json") for n in ("configuracao", "formacao"))
    assert config["A"]["mercado_mantido"] and config["A"]["trocados"] == [] and not config["B"]["mercado_mantido"] and "prices" in config["B"]["trocados"]
    assert receipt["A"]["painel"]["ok"]
    old, new = [pl.read_parquet(p / "A/resultado/painel_formacao.parquet") for p in (mercado.origin(world)["formacao"], mercado.folder(world) / "formacao")]
    assert old.equals(new)


def test_o_controle_da_formacao_reprova_o_que_a_janela_aberta_nao_explica(world):
    old, new = panels(world)
    check = lambda frame, b=None: mercado.compare_formation(old, frame, bars(world) if b is None else b)[0]
    assert check(new)["ok"]
    day = lambda d: pl.col("formation_date").cast(pl.String) == d
    out = check(new.with_columns(pl.when(day("2023-06-30")).then(0.5).otherwise(pl.col("return_yahoo_adj_3m")).alias("return_yahoo_adj_3m")))
    assert not out["ok"] and list(out["fora"]) == ["return_yahoo_adj_3m"]
    out = check(new.with_columns(pl.when(day(OPEN)).then(0.5).otherwise(pl.col("presence")).alias("presence")))
    assert not out["ok"] and list(out["fora"]) == ["presence"]  # a janela aberta só muda nas colunas da janela
    out = check(new.with_columns(pl.lit("2020-01-02").alias("occurrence_end")))
    assert not out["ok"] and list(out["fora"]) == ["occurrence_end"]  # o último pregão do papel só avança
    out = check(new, bars(world).with_columns(pl.col("adjusted_close") * pl.when(pl.col("date") > str(CUT)).then(1.01).otherwise(1.0)))
    assert not out["ok"] and out["retornos_fora_dos_precos"]
    assert not mercado.compare_formation(new, old, bars(world))[0]["ok"]  # um retorno não pode sumir


def test_o_nefin_novo_preenche_so_o_ajuste_a_risco_da_janela_que_o_esperava(world):
    old, new = panels(world)
    day = lambda d: pl.col("formation_date").cast(pl.String) == d
    closed = day("2023-06-30")
    waiting = old.with_columns(pl.when(closed).then(pl.lit("nefin_sem_cobertura")).otherwise(pl.col("factor_status_3m")).alias("factor_status_3m"),
                               pl.when(closed).then(None).otherwise(pl.col("ret_ff3_3m")).alias("ret_ff3_3m"))
    done = new.with_columns(pl.when(closed).then(pl.lit("ok")).otherwise(pl.col("factor_status_3m")).alias("factor_status_3m"),
                            pl.when(closed).then(0.01).otherwise(pl.col("ret_ff3_3m")).alias("ret_ff3_3m"))
    out = mercado.compare_formation(waiting, done, bars(world))[0]
    assert out["ok"] and out["janelas_que_ganham_fatores"] == old.filter(closed).height
    out = mercado.compare_formation(waiting, done.with_columns(pl.when(closed).then(0.5).otherwise(pl.col("beta_capm")).alias("beta_capm")), bars(world))[0]
    assert not out["ok"] and list(out["fora"]) == ["beta_capm"]
    out = mercado.compare_formation(old, done, bars(world))[0]
    assert not out["ok"] and "ret_ff3_3m" in out["fora"]  # sem a causa, o ajuste a risco não muda


def test_o_controle_da_base_aprova_e_reprova(world):
    sides = lambda: {"a": decisoes.read_side(mercado.origin(world)["base"] / "resultado"), "b": decisoes.read_side(mercado.base_folder(world) / "resultado")}
    cells = pl.read_csv(world.O / "mercado/celulas_mudadas.csv", infer_schema_length=0)
    windows = pl.read_parquet(mercado.folder(world) / "formacao/B/janelas_do_passo.parquet")
    cfg = comum.read_json(mercado.base_folder(world) / "base.json")
    compare = lambda s: retornos.compare(s, cfg, cells, windows, marks=frozenset(), untouched=mercado.PROVENANCE | mercado.LAST_BAR)
    out = compare(sides())
    assert out["tudo_ok"], out
    assert out["elegibilidade"]["entram"] > 0 and out["elegibilidade"]["saem"] == 0
    s = sides()
    s["b"]["base_principal"] = s["b"]["base_principal"].filter(pl.col("formation_date").cast(pl.String).str.slice(0, 10) != "2022-06-30")
    assert not compare(s)["tudo_ok"]
    s = sides()
    s["b"]["base_principal"] = s["b"]["base_principal"].with_columns(pl.lit("x").alias(retornos.MARK))
    assert not compare(s)["tudo_ok"]  # este passo não traz marca


def test_a_montagem_que_nao_partiu_do_arquivo_da_formacao_ou_mudou_uma_barra_para(world, tmp_path):
    c = world
    source = mercado.origin(c)["formacao"] / "B"
    cfg, recorded = comum.read_json(source / "formacao.json"), comum.read_json(source / "resultado/manifest.json")["inputs"]
    manifest, swaps = mercado.assembly(c), comum.read_json(mercado.ligada(c)["pasta"] / "insumos.json")
    assert set(mercado.swapped_inputs(c, cfg, recorded, manifest, swaps)) == {"prices", "risk_free", "market_factors"}
    with pytest.raises(SystemExit, match="não partiu"):
        mercado.swapped_inputs(c, cfg, recorded, manifest | {"fontes": {}}, swaps)
    with pytest.raises(SystemExit, match="antes do último pregão"):
        mercado.swapped_inputs(c, cfg, recorded, manifest | {"fim": "2025-01-31"}, swaps)
    raw = c.raw["mercado_estendido"]
    last = str(pl.read_csv(mercado.ligada(c)["outros"]["market_factors"])["Date"].max())[:10]
    short = tmp_path / "nefin_curto.csv"  # o NEFIN publica com atraso: o arquivo que a formação leu, com um dia a mais, termina antes da montagem
    read, longer = (pl.read_csv(p, infer_schema_length=0) for p in (cfg["inputs"]["market_factors"], mercado.ligada(c)["outros"]["market_factors"]))
    longer.head(read.height + 1).write_csv(short)
    day = longer["Date"][read.height][:10]
    assert read["Date"].max()[:10] < day < manifest["fim"] <= last
    declare = lambda **more: setattr(c, "raw", c.raw | {"mercado_estendido": raw | {"outros": raw["outros"] | {"market_factors": short.as_posix()}} | more})
    declare()
    with pytest.raises(SystemExit, match="fatores_ate"):
        mercado.swapped_inputs(c, cfg, recorded, manifest, swaps)
    declare(fatores_ate="2020-01-01")
    with pytest.raises(SystemExit, match="declara 2020-01-01"):
        mercado.swapped_inputs(c, cfg, recorded, manifest, swaps)
    declare(fatores_ate=day)
    assert mercado.swapped_inputs(c, cfg, recorded, manifest, swaps)["market_factors"].endswith("nefin_curto.csv")
    c.raw = c.raw | {"mercado_estendido": raw | {"fatores_ate": last}}
    with pytest.raises(SystemExit, match="declara"):  # a declaração que não vale mais também para
        mercado.swapped_inputs(c, cfg, recorded, manifest, swaps)
    c.raw = c.raw | {"mercado_estendido": raw}
    with pytest.raises(SystemExit, match="séries de sinal"):
        mercado.swapped_inputs(c, cfg, recorded, manifest, swaps | {"signal_reference_series": ["x"]})
    changed = pl.read_parquet(cfg["inputs"]["prices"])
    changed.with_columns(pl.col("close") * 2).write_parquet(tmp_path / "outro.parquet")
    assert not mercado.begins_with(tmp_path / "outro.parquet", cfg["inputs"]["prices"])
    folder = tmp_path / "pasta"
    shutil.copytree(mercado.ligada(c)["pasta"], folder)
    (folder / "precos.parquet").write_bytes(b"x")
    c.raw = c.raw | {"mercado_estendido": c.raw["mercado_estendido"] | {"pasta": folder.as_posix()}}
    with pytest.raises(SystemExit, match="não é a que o manifest"):
        mercado.assembly(c)


def test_a_extensao_que_nao_fecha_a_janela_para_a_menos_que_se_declare(world):
    old, new = panels(world)
    out = mercado.compare_formation(old, old, bars(world))[0]
    assert not out["ok"] and out["datas_ainda_abertas"]["no_painel"] == [OPEN] and out["janelas_abertas"]["com_retorno_agora"] == 0
    assert mercado.compare_formation(old, old, bars(world), [OPEN])[0]["ok"]
    assert not mercado.compare_formation(old, new, bars(world), [OPEN])[0]["ok"]  # a declaração que não vale mais também para
    assert mercado.compare_formation(old, new, bars(world))[0]["janelas_abertas"]["por_estado"]["observed"] > 0


def test_a_janela_que_ja_tinha_saida_no_corte_nao_pode_mudar():
    """A ponta só rola para trás: com pregão de saída no painel antigo, a janela está fechada, mesmo a poucos dias do corte."""
    old = pl.DataFrame({"company_id": ["1", "1"], "formation_date": ["2023-09-30", "2023-12-31"], "exit_3m": ["2024-01-02", None]})
    assert mercado.open_windows(old).rows() == [("1", "2023-12-31")]


def test_a_serie_da_b3_e_lida_com_o_preenchimento_do_motor(tmp_path):
    days = [date(2024, 1, d) for d in (2, 3, 4, 5)]
    pl.DataFrame({"provider_symbol": ["B.SA"], "date": [days[0]], "adjusted_close": [1.0]}).write_parquet(tmp_path / "p.parquet")
    pl.DataFrame({"provider_symbol": ["A.B3"] * 2, "date": [days[0], days[3]], "close": [10.0, 12.0], "adjusted_close": [9.0, 12.0], "volume": [5, 5],
                  "price_source": ["b3"] * 2, "adjustment_segment": [0, 0]}).write_parquet(tmp_path / "s.parquet")
    cfg = {"inputs": {"prices": str(tmp_path / "p.parquet"), "supplementary_prices": str(tmp_path / "s.parquet")}}
    out = mercado.bars_of(cfg, pl.DataFrame({"date": days})).filter(pl.col("provider_symbol") == "A.B3").sort("date")
    assert out["adjusted_close"].to_list() == [9.0, 9.0, 9.0, 12.0]  # sem negócio, o último fechamento


def test_a_leitura_da_fila_vale_para_o_achado_lido():
    queue = pl.DataFrame({"tipo": ["t"], "item": ["A"], "data": ["2024-01-02"], "achado": ["novo"]})
    read = queue.with_columns(pl.lit("lido").alias("leitura"))
    assert mercado.unread(queue, read) == [] and len(mercado.unread(queue, read.with_columns(pl.lit("velho").alias("achado")))) == 1


def test_a_procedencia_so_muda_nos_simbolos_da_b3():
    old = pl.DataFrame({"company_id": ["1", "2"], "formation_date": ["2020-03-31"] * 2, "provider_symbol": ["A.B3", "B.SA"], "entry_snapshot": ["velho", "y"]})
    new = old.with_columns(pl.Series("entry_snapshot", ["novo", "y"]))
    assert mercado.provenance_check(old, new) == 0
    assert mercado.provenance_check(old, new.with_columns(pl.Series("entry_snapshot", ["novo", "z"]))) == 1


def test_os_retornos_novos_partem_do_mercado_estendido_e_a_copia_leva_os_dois(world):
    """A janela que fechou agora também passa pelas regras do retorno: com provento grande, vai para a série da B3."""
    plan = cli.ordem(world, CONFIG)
    run(plan[plan.index(step("conferir-mercado")):])
    table = pl.read_parquet(retornos.folder(world) / "formacao/B/correcoes_novas.parquet")
    assert (A, OPEN, "b3_series") in table.select("company_id", pl.col("formation_date").cast(pl.String), "correction_type").rows()
    base = pl.read_parquet(world.NEW_BASE / "base_principal.parquet")
    assert base.filter(pl.col("formation_date").cast(pl.String).str.slice(0, 10) == OPEN).height
    assert comum.read_json(world.NEW_BASE / "base_rodada.json")["market_coverage_end"] == "2024-04-30"


@pytest.mark.parametrize("raw", [{}, {"pasta": "x"}, {"pasta": "x", "fila_lida": "y", "outros": {"cdi": "z"}}, {"pasta": "", "fila_lida": "y", "outros": {}},
                                 {"pasta": "x", "fila_lida": "y", "outros": {}, "sem_fechar": "2026-09-30"}, "x"])
def test_a_chave_incompleta_para_a_cadeia(raw):
    class Fake:
        path = staticmethod(Path)
    Fake.raw = {"mercado_estendido": raw}
    with pytest.raises(SystemExit, match="mercado_estendido pede"):
        mercado.ligada(Fake)
