"""Duas bases seguidas (a 4.1 sobre a 4.0): a segunda cadeia parte da base que a primeira copiou, com a capitalização, o mercado e os retornos novos, e da pasta do
último passo com formação (base_retornos). Prova que os recibos, as marcas e as correções da primeira servem à segunda."""
import json
import shutil
import sys
from datetime import date
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadeia_sintetica as mundo  # noqa: E402
import test_cadeia_capitalizacao as cadeia  # noqa: E402
from test_cadeia_capitalizacao import CAP, CHANGE, CONFIG, OLD_CAP, _environment  # noqa: E402

from marketdata.cadeia_base import camadas, capitalizacao, cli, comum, insumos, retornos, sinais  # noqa: E402
from marketdata.cadeia_base.config import load  # noqa: E402
from marketdata.live import versao  # noqa: E402
from marketdata.services import market_signals, return_rules  # noqa: E402

A, B, C = mundo.COMPANIES[:3]
MARKET, RET, CAP2 = "data/research/mercado_novo", "data/research/ret_novo", "data/research/cap_nova_2/capitalizacao_documental.parquet"
KEPT = (C, "2021-12-31")  # provento grande, e a série da B3 quebra na janela: fica no Yahoo com a marca
CONFIG2 = Path("config/cadeia_base/sintetica_2.json")
NEW_VALUE = {(A, "2022-09"): 8000.0}
SUSPENDED = {(A, "2021-05-14")}  # dentro da janela suspensa: com a série completa nela, a conferência dos sinais para
BREAK = {(C, "2022-02-15")} | SUSPENDED
RIGHT, EX = (A, "2022-03-31"), {(A, "2022-05-16")}  # a janela com direito de subscrição, nas duas séries
CASH = {(B, "2021-08-10"): .12, (C, "2022-02-10"): .2}


def series(root, name, breaks):
    return mundo.b3_series(root / MARKET / "precos.parquet", root / RET / name, cash=CASH, breaks=breaks, rights=EX)


def steps(raw, table, series_name, declared):
    raw["capitalizacao_nova"] = {"tabela": table, "log_marca": str(Path(table).with_name("log_marca.csv").as_posix())}
    raw["retornos_novos"] = {"registro": f"{RET}/registro.csv", "series_b3": [f"{RET}/{series_name}"], "declaracao": f"{RET}/{declared}", "parcelas": f"{RET}/parcelas.csv",
                             "direitos": f"{RET}/direitos.csv"}
    raw["sinais_b3"] = True
    return raw


def second_config(root: Path) -> dict:
    """A configuração da segunda cadeia, como o roteiro manda: tudo do que a primeira deixou, o staging do último passo com formação e só o log da base inteira."""
    raw = json.loads((root / CONFIG).read_text("utf8"))
    live, motor = root / "data/live", root / "motor"
    for a, b, previous in (("r2", "r2_base", "r2"), ("r2", "r3", "r2_base")):  # a release da base (o mesmo painel) e a do painel novo
        shutil.copytree(live / a, live / b)
        receipt = comum.read_json(live / b / "release.json")
        mundo.write_json(live / b / "release.json", receipt | {"nome": b, "anterior": previous})
    shutil.copy2(next((live / "r2").glob("mudancas_vs_*.parquet")), live / "r3/mudancas_vs_r2_base.parquet")
    shutil.copytree(motor / "vivo_r2", motor / "vivo_r3")
    for name in ("run_pit", "run_restated"):
        path = motor / f"vivo_r3/configs/{name}.json"
        path.write_text(path.read_text("utf8").replace("vivo_r2/", "vivo_r3/"), encoding="utf8")
    catalog = comum.read_json(live / "catalogo_live.json")
    catalog["releases"] |= {"r2_base": {}, "r3": {"panel": "data/live/r3/painel_fundamentos.parquet"}}
    mundo.write_json(live / "catalogo_live.json", catalog | {"latest": "r3"})
    main = pl.read_parquet(root / raw["base_nova"] / "base_principal.parquet")
    log = "data/research/cap_nova/log_marca.csv"
    raw.pop("mercado_estendido")
    raw.pop("decisoes_da_base")
    raw.pop("textos_do_dicionario")  # como as decisões, a segunda os herda pela configuração
    raw |= {"rotulo": "r3", "anterior": "r2_base", "rotulo_base": "r3_base", "rodada": (motor / "vivo_r3").as_posix(), "staging": (motor / "vivo_r3_base").as_posix(),
            "recibos": "data/audits/r3_base", "base_anterior": raw["base_nova"], "base_nova": "data/live/bases/viva_r3",
            "staging_anterior": (motor / "vivo_r2_base/base_sinais").as_posix(), "recibos_anterior": raw["recibos"], "rodada_anterior": raw["rodada"],
            "rotulo_rodada_anterior": "r2", "fontes_marcas": raw["fontes_marcas"] | {"live_capitalization": []}, "log_auditoria": log, "log_marca": log,
            "nome_correcoes": "correcoes_valor_r3.csv", "amostra_principal_esperada": {"linhas": main.height, "companhias": main["company_id"].n_unique()},
            "regra_da_trava": "regras_r3", "rotulos_da_trava": {"a": "viva_r2", "b": "viva_r3"}, "trava": raw["trava"] | {"pasta_dos_cenarios": "r3_base_cenarios"},
            "cadeia_antiga": ["data/live/r1/", "vivo_r1_base/"]}
    return steps(raw, CAP2, "series_b3_2.parquet", "declaracao_2.json")


@pytest.fixture(scope="module")
def first_base(tmp_path_factory):
    """A primeira cadeia inteira, copiada, e a segunda configurada."""
    root = tmp_path_factory.mktemp("mundo")
    with pytest.MonkeyPatch.context() as m:
        _environment(m, root)
        mundo.montar(root, capitalizacao=True, retornos=True, corte=date(2024, 2, 15), fca=True, sinais=True)
        mundo.capitalization(root / CAP, CHANGE, against=root / OLD_CAP)
        series(root, "series_b3.parquet", BREAK)
        mundo.exit_registry(root / RET / "registro.csv")
        mundo.installments(root / RET / "parcelas.csv")
        mundo.subscription_rights(root / RET / "direitos.csv")
        mundo.write_json(root / RET / "declaracao.json", {"sem_comparacao": {"quebra_b3": 1}, "formula_antiga": {}, "simbolos_sem_serie": []})
        queue = pl.read_csv(root / MARKET / "fila_mercado.csv", infer_schema_length=0)
        queue.with_columns(pl.lit("lido").alias("leitura")).write_csv(root / MARKET / "fila_lida.csv")
        raw = steps(json.loads((root / CONFIG).read_text("utf8")), CAP, "series_b3.parquet", "declaracao.json")
        raw["mercado_estendido"] = {"pasta": MARKET, "fila_lida": f"{MARKET}/fila_lida.csv", "outros": {"risk_free": f"{MARKET}/cdi.parquet", "market_factors": f"{MARKET}/nefin.csv"}}
        raw["decisoes_da_base"] = {"fca_situation": True}  # como a 4.0; a segunda a herda pela configuração
        raw["textos_do_dicionario"] = "data/research/textos.json"
        mundo.write_json(root / raw["textos_do_dicionario"], {"base": {"substitui": {"return_future_pct": {"definition": "Retorno pela B3 em todo mês completo"}},
                                                                       "acrescenta": {"assets": {"definition": "Ativo total", "unit": "BRL nominal"}}}})
        mundo.write_json(root / CONFIG, raw)
        m.chdir(root)
        cadeia.run(cli.ordem(load(CONFIG), CONFIG))
        mundo.write_json(root / CONFIG2, second_config(root))
        mundo.capitalization(root / CAP2, CHANGE | NEW_VALUE, against=root / CAP)
        series(root, "series_b3_2.parquet", SUSPENDED)  # a série de C agora está completa
        second = load(CONFIG2)
        plan = cli.ordem(second, CONFIG2)
        cadeia.run(plan[:-1])
    return root


@pytest.fixture
def world(first_base, monkeypatch):
    _environment(monkeypatch, first_base)
    monkeypatch.chdir(first_base)
    return first_base


def marks(folder) -> list:
    return pl.read_csv(Path(folder) / "marcas.csv", infer_schema_length=0).filter(pl.col(retornos.MARK) == "true").select(comum.KEY).rows()


def test_o_painel_igual_devolve_a_primeira_base_na_trava(world):
    """Sem dado novo no painel, a base da trava da segunda cadeia é a base copiada da primeira, com a marca do passo dos retornos."""
    c = load(CONFIG2)
    old, new = (pl.read_parquet(p / "base_principal.parquet") for p in (c.OLD_BASE, c.RUN_BASE / "resultado"))
    assert new.height and new.equals(old)
    assert KEPT in marks(c.LAYERS) and marks(c.LAYERS) == marks(c.OLD_BASE)
    assert comum.read_json(c.O / "camadas/controle.json")["marcas_de_passo_proprio"] == [capitalizacao.PROOF, retornos.MARK]
    assert comum.previous_approval(c)["fonte"] == comum.START


def test_os_textos_novos_do_dicionario_entram_na_primeira_e_a_segunda_os_herda(world):
    c, second = load(CONFIG), load(CONFIG2)
    check = comum.read_json(c.O / "decisoes/conferencia.json")["conferencia"]["dicionario"]
    assert check["ok"] and check["textos"] == 2 and check["entradas"]["depois"] >= check["entradas"]["antes"] + 1
    for folder in (c.NEW_BASE, second.RUN_BASE / "resultado"):
        text = {r["variable"]: r for r in pl.read_parquet(folder / "dicionario.parquet").iter_rows(named=True)}
        assert text["return_future_pct"]["definition"] == "Retorno pela B3 em todo mês completo" and text["return_future_pct"]["unit"] == "pontos percentuais"
        assert (text["assets"]["definition"], text["assets"]["unit"]) == ("Ativo total", "BRL nominal")


def test_so_o_que_e_novo_entra_nos_passos_da_segunda(world):
    """A saída da bolsa e a janela da B3 que a primeira corrigiu não entram de novo; a janela que ficou no Yahoo vai para a série completa e perde a marca."""
    c = load(CONFIG2)
    delta = pl.read_parquet(retornos.folder(c) / "formacao/B/correcoes_novas.parquet")
    assert delta.select("company_id", pl.col("formation_date").cast(pl.String), "correction_type").rows() == [(*KEPT, "b3_series")]
    assert marks(retornos.folder(c) / "camadas") == [k for k in marks(c.OLD_BASE) if k != KEPT]
    moved = pl.read_csv(c.O / "capitalizacao/linhas_mudadas.csv", infer_schema_length=0)
    assert moved.select(comum.KEY).rows() == [(A, "2022-09-30")]
    cadeia.run([cli.ordem(c, CONFIG2)[-1]])
    old, new = (pl.read_parquet(p / "base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)) for p in (c.OLD_BASE, c.NEW_BASE))
    j = old.join(new, on=comum.KEY, suffix="_b").filter(pl.col("return_future_pct").ne_missing(pl.col("return_future_pct_b")))
    assert j.select(comum.KEY).rows() == [KEPT]
    start = comum.read_json(c.O / comum.START)
    assert start["staging"].endswith("vivo_r3_base/base_sinais") and start["base"]["base_principal.parquet"] == comum.sha(c.NEW_BASE / "base_principal.parquet")
    assert "nome_fca_na_data" in new.columns
    first, second = (versao.base_method(b, world / p, world) for b, p in ((c.OLD_BASE, CONFIG), (c.NEW_BASE, CONFIG2)))
    assert first == second and None not in first.values()  # o método inteiro, e não só o dos passos
    before = comum.read_json(c.OLD_CHAIN / comum.START)["metodo_dos_passos"]
    assert set(before) == {"capitalizacao_nova", "mercado_estendido", "retornos_novos", "sinais_b3"} and start["metodo_dos_passos"] == before  # só dado novo: o método é o mesmo


def test_a_janela_com_direito_entra_na_primeira_e_nao_se_repete_na_segunda(world):
    """A primeira corrige a janela com o valor do direito e a segunda, com a mesma tabela, a reconhece (o teste acima: o delta dela só tem KEPT)."""
    first, second = load(CONFIG), load(CONFIG2)
    delta = pl.read_parquet(retornos.folder(first) / "formacao/B/correcoes_novas.parquet").with_columns(pl.col("formation_date").cast(pl.String))
    row = delta.filter(pl.col("correction_type") == "documental")
    assert row.select(comum.KEY).rows() == [RIGHT] and "2022-05-16" in row["evidence"].item()
    for base in (first.NEW_BASE, second.RUN_BASE / "resultado"):
        main = pl.read_parquet(base / "base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
        assert main.filter((pl.col("company_id") == A) & (pl.col("formation_date") == RIGHT[1]))["return_future_pct"].item() == pytest.approx(100 * row["return"].item())
    # a tabela entra na conferência das entradas e no recibo, e ligar o campo muda o método da base
    assert first.path(f"{RET}/direitos.csv") in insumos.grupos(first)["retornos_novos"][0]
    assert f"{RET}/direitos.csv" in comum.read_json(first.O / "retornos/configuracao.json")["retornos"]
    off = {"retornos_novos": {k: v for k, v in first.raw["retornos_novos"].items() if k != "direitos"}}
    assert versao.step_method(off) == {"retornos_novos": "ligado"} != versao.step_method(first.raw)["retornos_novos"]


def test_a_janela_ja_corrigida_aponta_o_arquivo_novo_das_correcoes(world):
    c = load(CONFIG2)
    old, new = (f / "formacao/B" for f in (retornos.origin(c)["base"].parent, retornos.folder(c)))
    delta, panel = pl.read_parquet(new / "correcoes_novas.parquet"), retornos._keyed(pl.read_parquet(new / "resultado" / comum.PANEL_TABLE))
    read = comum.read_json(new / "formacao.json")["inputs"]["return_corrections"]
    check = lambda path: retornos._derived_files(old / "resultado", new / "resultado", delta, panel, corrections=path)[0]
    assert check(read) == {} and list(check(comum.read_json(old / "formacao.json")["inputs"]["return_corrections"])) == ["procedencia"]


def test_a_partida_errada_para(world):
    c = load(CONFIG2)
    right = c.OLD_STAGING
    c.OLD_STAGING = right.parent  # a pasta da trava, e não a do último passo com formação
    with pytest.raises(SystemExit, match="manda partir de"):
        comum.previous_approval(c)


def test_sem_a_partida_vale_a_trava_que_a_configuracao_diz(tmp_path):
    """A cadeia de antes da partida.json (rodada5_base): a trava aprovada tem o nome da variante, e o trava.json dela é o da regra antiga."""
    class Fake:
        OLD_CHAIN, raw = tmp_path, {}
    mundo.write_json(tmp_path / "trava.json", {"tudo_ok": False, "sha256": {}})
    mundo.write_json(tmp_path / "trava_x.json", {"tudo_ok": True, "sha256": {"base.json": "1"}})
    mundo.write_json(tmp_path / "formacao/comparacao.json", {"tudo_ok": True, "sha256": {"painel_A": "a", "painel_B": "b"}})
    mundo.write_json(tmp_path / "camadas/relatorio.json", {"tudo_ok": True, "sha256": dict.fromkeys(comum.LAYER_OUTPUTS, "c")})
    with pytest.raises(SystemExit, match="reprovados.*trava.json"):
        comum.previous_approval(Fake)
    Fake.raw = {"trava_anterior": "trava_x.json"}
    assert comum.previous_approval(Fake)["base"] == {"base.json": "1"} and comum.previous_approval(Fake)["formacao"] == {"A": "a", "B": "b"}


def test_a_marca_so_sai_de_janela_corrigida_e_a_linha_nova_pede_o_passo():
    keys = lambda *k: pl.DataFrame({"company_id": list(k), "formation_date": ["2021-12-31"] * len(k)})
    table = keys("1", "2").with_columns(pl.Series(retornos.MARK, ["true", "false"]))
    out, moved = retornos.remark(table, keys("2"), keys("1"))
    assert out[retornos.MARK].to_list() == ["false", "true"] and sorted(moved["company_id"]) == ["1", "2"]
    with pytest.raises(SystemExit, match="sem correção neste passo"):
        retornos.remark(table, keys("2"), keys("3"))

    class Fake:
        raw = {}
    with pytest.raises(SystemExit, match="linhas novas"):
        camadas.carry_marks(Fake, keys("1", "9"), table)
    Fake.raw = {"retornos_novos": {}}
    Fake.raw["mercado_estendido"] = {}
    assert camadas.carry_marks(Fake, keys("1", "9"), table)[retornos.MARK].to_list() == ["true", "false"]


def test_a_linha_nova_com_capitalizacao_corrigida_pede_o_passo_que_da_a_data_da_prova():
    old = pl.DataFrame({"company_id": ["1"], "formation_date": ["2021-12-31"], capitalizacao.PROOF: ["true"]})
    new = pl.DataFrame({"company_id": ["1", "9"], "formation_date": ["2021-12-31"] * 2, capitalizacao.MARK: ["true", "false"]})

    class Fake:
        raw = {}
    assert camadas.carry_marks(Fake, new, old)[capitalizacao.PROOF].to_list() == ["true", "false"]
    new = new.with_columns(pl.lit("true").alias(capitalizacao.MARK))
    with pytest.raises(SystemExit, match="capitalizacao_nova calcula"):
        camadas.carry_marks(Fake, new, old)
    Fake.raw = {"capitalizacao_nova": {}}
    assert camadas.carry_marks(Fake, new, old)[capitalizacao.PROOF].to_list() == ["true", "false"]


def test_a_saida_ja_aplicada_nao_entra_de_novo_e_com_outro_valor_para():
    row = {"company_id": "1", "formation_date": date(2022, 6, 30), "entry": date(2022, 7, 1), "exit": date(2022, 9, 30), "entry_adjusted": 10.0, "exit_adjusted": 20.0,
           "correction_type": "opa_cash_exit", "evidence": "x"}
    a = pl.DataFrame([row])
    assert retornos.applied(a, a.with_columns(pl.lit("x; outra").alias("evidence"))).height == 1  # o valor decide, não o texto
    assert retornos.applied(a, a.with_columns(pl.lit(21.0).alias("exit_adjusted"))).height == 0


def test_o_mercado_novo_pede_os_retornos_quando_a_base_anterior_ja_traz_a_marca():
    """A janela que estava aberta fecha com o retorno do Yahoo numa linha que já existia: sem o passo, sairia com a marca "false" sem ter passado pela regra."""
    table = pl.DataFrame({"company_id": ["1"], "formation_date": ["2021-12-31"]})

    class Fake:
        raw = {"mercado_estendido": {}}
    with pytest.raises(SystemExit, match="mercado_estendido fecha janelas"):
        camadas.carry_marks(Fake, table, table.with_columns(pl.lit("false").alias(retornos.MARK)))
    assert camadas.carry_marks(Fake, table, table) is table  # a base anterior nunca passou pela regra: nada a levar


# --- o momento e os betas pela série da B3 (marketdata/cadeia_base/sinais.py) -------------------------------------------------------------------------

def signal_panels(c):
    return [pl.read_parquet(p / "B/resultado" / comum.PANEL_TABLE) for p in (sinais.origin(c)["formacao"], sinais.folder(c) / "formacao")]


def signal_series(c):
    return pl.concat([pl.read_parquet(p) for p in sinais.series_files(c)])


def test_os_sinais_passam_a_serie_da_b3_num_passo_proprio(world):
    """Só os sinais mudam, o momento completo é a razão da série, e a base de partida das decisões é a deste passo."""
    c = load(CONFIG)
    plan = cli.ordem(c, CONFIG)
    order = [plan.index(f"python -m marketdata cadeia-base {CONFIG.as_posix()} {e}") for e in ("conferir-retornos", "configurar-sinais", "conferir-sinais", "configurar-decisoes")]
    assert order == sorted(order)
    receipt = comum.read_json(c.O / "sinais/formacao.json")["B"]["painel"]
    assert receipt["momento"]["da_serie"] == receipt["momento"]["completos"] > 0 and receipt["sinais"]["mom_12_1"]["mudam"] > 0
    old, new = signal_panels(c)
    assert not old.equals(new) and old.drop(sinais.SIGNAL_COLUMNS & set(old.columns)).equals(new.drop(sinais.SIGNAL_COLUMNS & set(new.columns)))
    before, after = (pl.read_parquet(p / "resultado/base_principal.parquet") for p in (sinais.origin(c)["base"], sinais.base_folder(c)))
    assert before.select(comum.KEY).equals(after.select(comum.KEY)) and not before["mom_pct"].equals(after["mom_pct"])
    assert sinais.current(c)[0] == sinais.base_folder(c)
    # a segunda cadeia herda a chave na formação de partida, e a série completa de C muda os sinais dela
    second = load(CONFIG2)
    event = lambda c, root: comum.read_json(root / "B/formacao.json")["market_signals"]["event_corrections"]
    assert comum.read_json(second.O / "sinais/formacao.json")["B"]["painel"]["sinais"]["mom_12_1"]["ganham"] > 0
    assert event(c, c.FORMATION) == {} and event(second, second.FORMATION) == event(c, sinais.folder(c) / "formacao") == {sinais.OPTION: True}


def test_o_controle_dos_sinais_reprova_o_que_a_regra_nao_explica(world):
    c = load(CONFIG)
    (old, new), series = signal_panels(c), signal_series(c)
    out, cells, moved = sinais.compare_formation(old, new, series)
    assert out["ok"] and cells.height and moved.height, out
    row = moved.filter((pl.col("medida") == "beta_capm") & pl.col("antes").is_not_null()).select(comum.KEY).row(-1)
    hit = (pl.col("company_id") == row[0]) & (pl.col("formation_date").cast(pl.String).str.slice(0, 10) == row[1])
    spoil = lambda name, value: sinais.compare_formation(old, new.with_columns(pl.when(hit).then(value).otherwise(pl.col(name)).alias(name)), series)[0]
    out = spoil("return_yahoo_adj_3m", pl.lit(9.0))
    assert not out["ok"] and list(out["fora"]) == ["return_yahoo_adj_3m"]
    out = spoil("mom_12_1", pl.col("mom_12_1") + 1e-6)
    assert not out["ok"] and out["momento"]["diferentes_da_serie"] == [list(row)]
    out = spoil("mom_adjustment", pl.lit("b3_mensal"))
    assert not out["ok"] and out["momento"]["fora_sem_causa"] == [list(row)]
    out = spoil("beta_capm", pl.lit(None, pl.Float64))
    assert not out["ok"] and out["sinais_perdidos"] == [[*row, "beta_capm"]]
    # o rótulo de completo numa série que quebra no meio
    broken = series.with_columns(pl.when(pl.col("date").cast(pl.String) >= "2022-02-15").then(pl.col("adjustment_segment") + 1).otherwise(pl.col("adjustment_segment")).alias("adjustment_segment"))
    assert sinais.compare_formation(old, new, broken)[0]["momento"]["rotulo_sem_serie_completa"]


def test_a_serie_que_perde_mes_e_a_chave_sem_os_retornos_param(world):
    c, series = load(CONFIG), signal_series(load(CONFIG))
    gone = series.filter(~pl.col("date").cast(pl.String).str.starts_with("2021-03") | (pl.col("provider_symbol") != "CO23.B3"))
    assert sinais.lost_months(series, series, ["CO23.SA"]).is_empty()
    assert sinais.lost_months(series, gone, ["CO13.SA", "CO23.SA", None]).rows() == [("CO23.B3", date(2021, 3, 1))]

    class Fake:
        path = staticmethod(c.path)
        raw = {"sinais_b3": True}
    with pytest.raises(SystemExit, match="retornos_novos"):
        sinais.ligada(Fake)
    Fake.raw = {**c.raw, "sinais_b3": False}
    with pytest.raises(SystemExit, match="só aceita true"):
        sinais.ligada(Fake)


def test_a_janela_com_documento_sai_na_lista_e_a_suspensa_com_a_serie_completa_para():
    """Revisão do PR 195, B1 e B2: cada momento fora da série por causa de um documento vai ao recibo; a suspensão que a série completa desmente reprova."""
    days = [date(2020 + (m - 1) // 12, (m - 1) % 12 + 1, 28) for m in range(1, 25)]
    series = pl.DataFrame({"provider_symbol": "XX3.B3", "date": days, "adjusted_close": [10. + i for i in range(24)], "adjustment_segment": 0, "volume": 1.})
    row = {"company_id": "X", "provider_symbol": "XX3.SA", "formation_date": date(2021, 12, 31), "occurrence_start": "2019-01-01", "entry_3m": days[15], "exit_3m": days[18],
           "return_correction_type_3m": "document", "return_correction_evidence_3m": "E02", "return_yahoo_adj_3m": .5, "mom_12_1": .3, "mom_adjustment": "janela_corrigida", "mom_start_date": days[11], "mom_end_date": days[22]}
    check = lambda **change: sinais.momentum_check(pl.DataFrame([row | change], schema_overrides={"return_yahoo_adj_3m": pl.Float64, "return_correction_type_3m": pl.String}), series)
    listed = check()
    assert listed["ok"] and listed["fora_com_causa"] == {sinais.DOCUMENT: 1} and listed["suspensa_com_serie_completa"] == []
    (case,) = listed[sinais.DOCUMENT]
    assert (case["entrada"], case["saida"], case["retorno_do_documento"]) == (str(days[15]), str(days[18]), .5)
    assert case["retorno_da_serie"] == pytest.approx(28 / 25 - 1) and case["momento"] == .3
    paused = check(return_correction_type_3m="suspend", return_yahoo_adj_3m=None)
    assert not paused["ok"] and paused["suspensa_com_serie_completa"] == [["XX3.SA", str(days[15]), str(days[18])]]
    # a suspensa pela tabela dos direitos já foi lida: não para, o momento sai da série com a causa e vai à lista
    read = check(return_correction_type_3m="suspend", return_yahoo_adj_3m=None, return_correction_evidence_3m=return_rules.RIGHTS_KINDS["direito"] + ": direito ex em 2021-05-01",
                 mom_12_1=None, mom_adjustment="restrito")
    assert read["ok"] and read["fora_com_causa"] == {sinais.DOCUMENT: 1} and read[sinais.DOCUMENT][0]["retorno_do_documento"] is None
    # e o motor não tira dela os meses da série
    windows = pl.DataFrame({"provider_symbol": ["XX3.SA"] * 2, "w_entry": [days[15], days[2]], "w_exit": [days[18], days[5]], "w_type": ["suspend", "b3_series"], "w_return": [None, .9]})
    assert market_signals.b3_contradicted(windows, series).rows() == [("XX3.SA", days[15], days[18])]
