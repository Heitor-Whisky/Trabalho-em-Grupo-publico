"""Os retornos novos entram na base num passo com controle próprio (marketdata/cadeia_base/retornos.py): a cadeia inteira num mundo pequeno, com a
capitalização nova antes e a cópia no fim, e os controles que têm de reprovar."""
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadeia_sintetica as mundo  # noqa: E402
from test_cadeia_capitalizacao import CAP, CHANGE, CONFIG, OLD_CAP, _environment, run, step  # noqa: E402

from marketdata.cadeia_base import capitalizacao, cli, comum, decisoes, retornos  # noqa: E402
from marketdata.cadeia_base.config import load  # noqa: E402
from marketdata.services import return_rules  # noqa: E402
from marketdata.services.market_signals import event_dates  # noqa: E402

A, B, C = mundo.COMPANIES[:3]
GONE = mundo.COMPANIES[-1]
NEW = "data/research/ret_novo"
MOVED = [(B, "2021-06-30"), (GONE, "2022-06-30")]  # a janela que passa à B3 com outro valor e a da saída da bolsa; as outras passam à B3 com o mesmo
DECLARED = {"sem_comparacao": {"quebra_b3": 1}, "formula_antiga": {}, "simbolos_sem_serie": []}
KEPT = (C, "2021-12-31")  # provento grande, mas a série da B3 quebra na janela


@pytest.fixture(scope="module")
def approved_world(tmp_path_factory):
    """A cadeia até a base com os retornos novos preparada e ainda não conferida (as etapas lentas, uma vez só)."""
    root = tmp_path_factory.mktemp("mundo")
    with pytest.MonkeyPatch.context() as m:
        _environment(m, root)
        mundo.montar(root, capitalizacao=True, retornos=True)
        mundo.capitalization(root / CAP, CHANGE, against=root / OLD_CAP)
        mundo.b3_series(root / "data/research/mercado/precos.parquet", root / NEW / "series_b3.parquet", cash={(B, "2021-08-10"): .12, (C, "2022-02-10"): .2},
                        breaks={(C, "2022-02-15")}, special=(mundo.UNLISTED[0], "2022-02"))
        mundo.exit_registry(root / NEW / "registro.csv")
        mundo.installments(root / NEW / "parcelas.csv")
        raw = json.loads((root / CONFIG).read_text("utf8"))
        raw["capitalizacao_nova"] = {"tabela": "data/research/cap_nova/capitalizacao_documental.parquet", "log_marca": "data/research/cap_nova/log_marca.csv"}
        raw["retornos_novos"] = {"registro": f"{NEW}/registro.csv", "series_b3": [f"{NEW}/series_b3.parquet"], "declaracao": f"{NEW}/declaracao.json", "parcelas": f"{NEW}/parcelas.csv"}
        mundo.write_json(root / CONFIG, raw)
        m.chdir(root)
        plan = cli.ordem(load(CONFIG), CONFIG)
        first = plan.index(step("configurar-retornos"))
        run(plan[:first])
        with pytest.raises(SystemExit, match="sem declaração.*quebra_b3"):  # a janela que a B3 não compara para a etapa até ser declarada
            run([plan[first]])
        mundo.write_json(root / NEW / "declaracao.json", DECLARED)
        run(plan[first:plan.index(step("conferir-retornos"))])
    return root


@pytest.fixture
def world(approved_world, monkeypatch):
    _environment(monkeypatch, approved_world)
    monkeypatch.chdir(approved_world)
    return load(CONFIG)


def sides(c):
    return {"a": decisoes.read_side(retornos.origin(c)["base"] / "resultado"), "b": decisoes.read_side(retornos.base_folder(c) / "resultado")}


def compare(c, s, delta=None, cells=None):
    delta = pl.read_parquet(retornos.folder(c) / "formacao/B/correcoes_novas.parquet") if delta is None else delta
    cells = pl.read_csv(c.O / "retornos/celulas_mudadas.csv", infer_schema_length=0) if cells is None else cells
    return retornos.compare(s, json.loads((retornos.base_folder(c) / "base.json").read_text("utf8")), cells, delta)


def panels(c):
    return [pl.read_parquet(p / "B/resultado/painel_formacao.parquet") for p in (retornos.origin(c)["formacao"], retornos.folder(c) / "formacao")]


def test_o_passo_parte_da_capitalizacao_nova_e_corrige_so_as_janelas_das_regras(world):
    assert retornos.origin(world)["base"] == capitalizacao.base_folder(world)
    receipt = json.loads((world.O / "retornos/configuracao.json").read_text("utf8"))
    kinds = receipt["B"]["novas_por_tipo"]
    assert set(kinds) == {"b3_series", "opa_cash_exit"} and kinds["opa_cash_exit"] == 1 and kinds["b3_series"] > 50 and receipt["B"]["ficam_no_yahoo"] == {"quebra_b3": 1}
    assert {n: receipt["B"][n]["por_causa"] for n in retornos.DECLARED_FIELDS} | {"simbolos_sem_serie": receipt["B"]["simbolos_sem_serie"]} == DECLARED
    listed = pl.read_csv(world.O / "retornos/janelas_sem_comparacao_B.csv", infer_schema_length=0)
    assert listed.select(*comum.KEY, "causa").rows() == [(*KEPT, "quebra_b3")]
    old, new = panels(world)
    typed = new.with_columns(pl.col("formation_date").cast(pl.String))
    rows = typed.filter(pl.col("return_correction_type_3m").is_in(["suspend", "opa_cash_exit"])).select(*comum.KEY, "return_correction_type_3m").rows()
    assert sorted(rows) == sorted([(A, "2021-03-31", "suspend"), (*MOVED[1], "opa_cash_exit")])  # a suspensão fora do registro fica
    # toda janela com retorno está na B3, menos a que a série não fecha
    yahoo = typed.filter(pl.col("return_yahoo_adj_3m").is_not_null() & pl.col("return_correction_type_3m").is_null() & pl.col("provider_symbol").str.ends_with(".SA"))
    assert yahoo.select(comum.KEY).rows() == [KEPT]
    # e só a que mudou de valor chega ao momento e aos betas
    delta = pl.read_parquet(retornos.folder(world) / "formacao/B/correcoes_novas.parquet")
    assert sorted(retornos.signal_windows(*(retornos._keyed(f) for f in (old, new, delta))).rows()) == sorted(MOVED)
    marks = pl.read_csv(retornos.folder(world) / "camadas/marcas.csv", infer_schema_length=0)
    assert marks.filter(pl.col(retornos.MARK) == "true").select(comum.KEY).rows() == [KEPT]
    assert (marks[capitalizacao.MARK] == "true").sum() == 3  # a marca da capitalização nova segue


def test_a_janela_que_passa_a_b3_ganha_o_rotulo_novo(world):
    base = {n: pl.read_parquet(p / "resultado/base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
            for n, p in (("antes", retornos.origin(world)["base"]), ("depois", retornos.base_folder(world)))}
    labels = lambda f, *k: {(r[0], r[1]): r[2:] for r in f.select(*comum.KEY, "return_cross_check", "janela_com_alerta", "provento_repetido_estado").rows()}
    old = labels(base["antes"])
    assert old.pop(mundo.UNLISTED) == (None, False, None)  # sem linha na tabela: nada foi conferido, e a base dizia sem alerta
    assert set(old.values()) == {("divergencia_1_5pp", True, "nao_se_aplica")}
    after = labels(base["depois"])
    assert after.pop(KEPT) == ("divergencia_1_5pp", True, "nao_se_aplica")  # a que ficou no Yahoo não muda
    assert after.pop(MOVED[1]) == ("saida_opa_dinheiro", False, "nao_se_aplica")  # não tinha retorno, nem linha nos alertas
    assert after.pop(mundo.UNLISTED) == ("corrigido_para_b3", True, "nao_testado")  # ganha linha, e com ela o alerta da recuperação judicial
    before = {(r[0], r[1]): r[2:] for r in pl.read_csv(world.O / "retornos/rotulos_novos.csv", infer_schema_length=0).rows()}
    assert before[MOVED[1]] == (None, "saida_opa_dinheiro") and before[MOVED[0]] == ("divergencia_1_5pp", "corrigido_para_b3")
    assert before[mundo.UNLISTED] == (None, "corrigido_para_b3")
    assert set(after.values()) == {("corrigido_para_b3", False, "nao_testado")}
    receipt = json.loads((world.O / "retornos/formacao.json").read_text("utf8"))
    assert receipt["janelas_com_rotulo_novo"] > 50 and receipt["janelas_que_ganharam_linha"] == {"corrigido_para_b3": 1, "saida_opa_dinheiro": 1}
    returns = pl.read_parquet(retornos.folder(world) / "formacao/B/resultado/retornos_formacao.parquet").filter((pl.col("horizon_months") == 3) & pl.col("return_yahoo_adj").is_not_null())
    assert sum(receipt["janelas_por_rotulo"].values()) >= returns.height


def test_toda_janela_com_retorno_ganha_linha_nos_alertas_pela_regra_das_outras(tmp_path):
    entry, middle, leave = date(2021, 7, 1), date(2021, 8, 10), date(2021, 10, 1)
    symbols = {"A": "AAAA3.B3", "B": "BBBB3.SA", "C": "CCCC3.SA", "D": "DDDD3.SA", "E": "EEEE3.B3", "F": "FFFF3.SA", "G": "GGGG3.SA"}
    bars = [dict(provider_symbol=s.replace(".SA", ".B3"), date=d, adjusted_close=p, adjustment_segment=int(c == "B" and d > entry), events="REST CAP DIN" if c in "CF" and d == middle else "",
                 ex_marks="", distribution_changed=False, ratio_event=False, cash_event=False, break_reason="spinoff_or_subscription" if c == "B" and d == middle else None,
                 bdi_code="08" if c == "A" and d == middle else "02")
            for c, s in symbols.items() for d, p in ((entry, 10.0), (middle, 10.5), (leave, 11.0))]
    path = tmp_path / "series.parquet"
    pl.DataFrame(bars, schema_overrides={"break_reason": pl.String}).write_parquet(path)
    day = date(2021, 6, 30)
    returns = pl.DataFrame([dict(company_id=c, formation_date=day, horizon_months=3, provider_symbol=s, entry=entry, exit=leave, return_yahoo_adj=None if c == "G" else 0.1)
                            for c, s in symbols.items()], schema_overrides={"return_yahoo_adj": pl.Float64})
    corrections = pl.DataFrame({"company_id": ["D", "E", "G"], "formation_date": [day] * 3, "correction_type": ["b3_series", "b3_series", "suspend"]})
    alerts = pl.DataFrame({"company_id": ["F"], "formation_date": [day], "return_cross_check": ["yahoo_confirmado"], "situacao_especial_na_janela": [False],
                           "restituicao_capital_na_janela": [False], "dias": [3], "por_decisao": [True]})
    assert retornos.unlabeled(alerts, returns)["company_id"].to_list() == list("ABCDE")
    out, added, redone = retornos.complete_alerts(alerts, returns, corrections, [path])
    # a janela que já tinha linha fica com o rótulo dela, que pode vir de decisão, e com a marca de evento da série de hoje
    assert redone.rows() == [("F", "2021-06-30", "restituicao_capital_na_janela")]
    assert out.head(1).equals(alerts.with_columns(pl.lit(True).alias("restituicao_capital_na_janela")))
    assert out.schema == alerts.schema and retornos.unlabeled(out, returns).is_empty()
    assert dict(added.select("company_id", "return_cross_check").iter_rows()) == {
        "A": "somente_b3", "B": "sem_comparacao_b3_quebra", "C": "concordante", "D": "corrigido_para_b3", "E": "somente_b3"}  # a suspensa G fica sem linha
    assert added.filter(pl.col("situacao_especial_na_janela"))["company_id"].to_list() == ["A"]
    assert added.filter(pl.col("restituicao_capital_na_janela"))["company_id"].to_list() == ["C"]
    assert not added["por_decisao"].any() and added["dias"].null_count() == 5
    with pytest.raises(SystemExit, match="sem rótulo previsto"):
        retornos.complete_alerts(alerts, returns, corrections.with_columns(pl.lit("nova").alias("correction_type")), [path])
    pl.read_parquet(path).drop("bdi_code").write_parquet(path)
    with pytest.raises(SystemExit, match="bdi_code"):
        retornos.complete_alerts(alerts, returns, corrections, [path])


def test_o_rotulo_novo_sai_do_tipo_da_correcao():
    alerts = pl.DataFrame({"company_id": list("ABCDE"), "formation_date": [date(2021, 6, 30)] * 5, "return_cross_check": ["concordante", "somente_b3", "concordante", "divergencia_1_5pp", None],
                           "bdi58_na_janela": [True] * 5, "dias": [1] * 5})
    delta = pl.DataFrame({"company_id": list("ABCEFG"), "formation_date": [date(2021, 6, 30)] * 6,
                          "correction_type": ["b3_series", "b3_series", "suspend", "opa_cash_exit", "b3_series", "suspend"]})
    out, moved = retornos.relabel_alerts(alerts, delta)
    assert out["return_cross_check"].to_list() == ["corrigido_para_b3", "somente_b3", "concordante", "divergencia_1_5pp", "saida_opa_dinheiro"]
    assert out.schema == alerts.schema and moved["company_id"].to_list() == ["A", "E"] and moved["rotulo_anterior"].to_list() == ["concordante", None]
    # o teste do provento repetido valia para a série da B3: a que era do Yahoo passa a não testada
    assert retornos.untested(alerts.select("company_id", "formation_date"), moved)["company_id"].to_list() == list("BCDE")


def test_o_controle_da_formacao_reprova_o_que_as_correcoes_nao_explicam(world):
    old, new = panels(world)
    delta = pl.read_parquet(retornos.folder(world) / "formacao/B/correcoes_novas.parquet")
    out, _ = retornos.compare_formation(old, new, delta, {})
    assert out["ok"], out
    out, _ = retornos.compare_formation(old, new, delta.filter(pl.col("company_id") != B), {})
    assert not out["ok"] and "return_yahoo_adj_3m" in out["fora"]
    moved = pl.concat_str("company_id", pl.col("formation_date").cast(pl.String)).is_in([a + b for a, b in MOVED])
    out, _ = retornos.compare_formation(old, new.with_columns(pl.col("assets") + 1), delta, {})
    assert not out["ok"] and list(out["fora"]) == ["assets"]
    out, _ = retornos.compare_formation(old, new, delta.with_columns(pl.when(moved).then(pl.col("exit_adjusted") * 1.01).otherwise(pl.col("exit_adjusted")).alias("exit_adjusted")), {})
    assert not out["ok"] and out["correcoes_sem_o_valor"] == [list(k) for k in MOVED]
    # um sinal só pode mudar depois da janela corrigida, na companhia dela ou em quem a sucede
    def signal(company, day):
        hit = (pl.col("company_id") == company) & (pl.col("formation_date").cast(pl.String) == day)
        return new.with_columns(pl.when(hit).then(9.0).otherwise(pl.col("beta_capm")).alias("beta_capm"))
    assert retornos.compare_formation(old, signal(B, "2021-09-30"), delta, {})[0]["ok"]
    assert not retornos.compare_formation(old, signal(B, "2021-06-30"), delta, {})[0]["ok"]
    assert not retornos.compare_formation(old, signal(C, "2021-09-30"), delta, {})[0]["ok"]
    links = retornos.linked_companies({"market_signals": {"signal_previous_selection_predecessors": [{"company_id": C, "predecessor": B}]}})
    assert links == {B: {B, C}} and retornos.compare_formation(old, signal(C, "2021-09-30"), delta, links)[0]["ok"]


def test_o_controle_da_base_aprova_e_reprova_o_que_as_correcoes_nao_explicam(world):
    out = compare(world, sides(world))
    assert out["tudo_ok"], out
    assert out["elegibilidade"]["entram"] == 1 and out["tabelas"]["base_principal"]["linhas"]["entraram"] == 1

    def spoiled(name, edit):
        s = sides(world)
        s["b"][name] = edit(s["b"][name])
        return compare(world, s)
    out = spoiled("base_principal", lambda f: f.with_columns(pl.col("roa_pct") + 1))
    assert not out["tudo_ok"] and "roa_pct" in out["tabelas"]["base_principal"]["fora"]
    out = spoiled("base_principal", lambda f: f.filter(pl.col("company_id") != A))
    assert not out["tudo_ok"] and out["tabelas"]["base_principal"]["linhas"]["sem_prova"]
    out = spoiled("base_principal", lambda f: f.with_columns(pl.col("return_future_pct_winsor") * 2))
    assert not out["tudo_ok"] and "return_future_pct_winsor" in out["winsorizacao"]["fora_dos_limites"]
    out = spoiled("limites", lambda t: t | {"_winsor": t["_winsor"].with_columns(pl.col("upper") + 1)})
    assert not out["tudo_ok"] and out["winsorizacao"]["limites_mudados_sem_causa"]
    out = spoiled("observacoes_auditadas", lambda f: f.with_columns(pl.when((pl.col("company_id") == B) & (pl.col("formation_date").cast(pl.String).str.slice(0, 10) == MOVED[0][1])).then(pl.col("return_future_pct") + 1).otherwise(pl.col("return_future_pct"))
                                                                     .alias("return_future_pct")))
    assert not out["tudo_ok"] and out["retorno_fora_da_correcao"] == [list(MOVED[0])]
    out = spoiled("sensibilidade", lambda f: f.with_columns(pl.col("observations") + 50))
    assert not out["tudo_ok"] and "main" in out["sensibilidade"]["fora"]
    # sem a correção da saída na lista, a linha que entrou fica sem prova
    delta = pl.read_parquet(retornos.folder(world) / "formacao/B/correcoes_novas.parquet")
    out = compare(world, sides(world), delta=delta.filter(pl.col("company_id") != GONE))
    assert not out["tudo_ok"] and out["elegibilidade"]["sem_prova"] == [list(MOVED[1])]


def test_a_copia_leva_a_base_com_os_retornos_novos_e_so_com_a_conferencia(world):
    with pytest.raises(SystemExit, match="vigia|conferencia"):
        run([step("copiar")])
    plan = cli.ordem(world, CONFIG)
    run(plan[plan.index(step("conferir-retornos")):])
    base = pl.read_parquet(world.NEW_BASE / "base_principal.parquet")
    before = pl.read_parquet(capitalizacao.base_folder(world) / "resultado/base_principal.parquet")
    assert base.height == before.height + 1 and retornos.MARK in base.columns
    assert (world.NEW_BASE / "marcas.csv").read_bytes() == (retornos.folder(world) / "camadas/marcas.csv").read_bytes()


# --- as correções, sem a cadeia ---------------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def market(tmp_path_factory):
    root = tmp_path_factory.mktemp("mercado")
    return root, mundo.market(root)["prices"]


def test_a_serie_da_b3_tem_de_estar_na_formula_do_dia_ex_decidida(market):
    root, prices = market
    cash = {(B, "2021-08-10"): .12}
    assert retornos.load_bars([mundo.b3_series(prices, root / "canonica.parquet", cash)], mundo.installments()).height
    with pytest.raises(SystemExit, match="dia-ex"):
        retornos.load_bars([mundo.b3_series(prices, root / "reinvestida.parquet", cash, formula="reinvest")], mundo.installments())
    with pytest.raises(SystemExit, match="duas séries"):
        retornos.load_bars([root / "canonica.parquet", mundo.b3_series(prices, root / "outra.parquet")], mundo.installments())


def test_a_serie_sem_as_parcelas_iguais_para_a_etapa(market):
    root, prices = market
    series = mundo.b3_series(prices, root / "parcelas.parquet", {(B, "2021-08-10"): .12})
    paid = pl.read_parquet(series).filter(pl.col("cash_per_share") > 0)
    value, company = paid["cash_per_share"].item(), dict(company_id=B, typeStock=paid["share_type"].item(), lastDatePriorEx="09/08/2021")
    table = lambda total, **change: mundo.installments(**company, total_data=repr(total), **change)
    assert retornos.load_bars([series], table(value)).height  # tudo o que a data paga está na série
    for prova in ("pendente", "yahoo_uma"):
        assert retornos.load_bars([series], table(2 * value, prova=prova)).height
    # a parcela que falta vale menos que o outro provento do dia: só o total da data a vê
    small = f"{value / 10:.10f}".replace(".", ",")
    with pytest.raises(SystemExit, match="parcelas iguais"):
        retornos.load_bars([series], table(1.1 * value, valueCash=small))


def test_as_linhas_do_cenario_das_saidas_saem_com_prova():
    rows = lambda *keys: pl.DataFrame([dict(scenario=s, company_id=k, formation_date=d) for k, d in keys for s in ("deslistagem_menos_30", "deslistagem_menos_100")]
                                      + [dict(scenario="e10_limite_inferior", company_id="X", formation_date="2020-03-31")])
    delta = lambda *keys: pl.DataFrame(keys, schema={"company_id": pl.String, "formation_date": pl.String, "correction_type": pl.String}, orient="row")
    audited = pl.DataFrame({"company_id": [A, B, C], "formation_date": [date(2021, 3, 31)] * 3, "return_status_3m": ["adjustment_break_in_window", "ok", "adjusted_close_missing_at_endpoint"]})
    out = retornos.exit_rows(rows((A, "2021-03-31"), (C, "2021-03-31")), rows((A, "2021-09-30"), (C, "2021-03-31")), audited, delta())
    assert out == {"saem": [[A, "2021-03-31"]], "entram": [[A, "2021-09-30"]], "sem_prova": []}
    unproven = lambda before, after, *keys: retornos.exit_rows(before, after, audited, delta(*keys))["sem_prova"]
    gone, one = rows((C, "2021-03-31")), [[C, "2021-03-31"]]
    # sai: só com retorno novo na própria janela ou numa posterior
    assert unproven(gone, rows()) == unproven(gone, rows(), (C, "2014-03-31", "b3_series")) == unproven(gone, rows(), (C, "2021-06-30", "suspend")) == one
    assert unproven(gone, rows(), (C, "2021-03-31", "b3_series")) == unproven(gone, rows(), (C, "2021-06-30", "b3_series")) == []
    # a troca de um retorno por outro não é retorno novo
    before = pl.DataFrame({"company_id": [B, C], "formation_date": ["2021-03-31"] * 2, "return_future_pct": [4.0, None]})
    changed = delta((B, "2021-03-31", "b3_series"), (B, "2021-03-31", "suspend"), (C, "2021-03-31", "opa_cash_exit"))
    assert retornos.new_or_lost(changed, before).rows() == [(B, "2021-03-31", "suspend"), (C, "2021-03-31", "opa_cash_exit")]
    # entra: só com suspensão na própria janela ou numa anterior, ou depois de uma linha que saiu com prova
    assert unproven(rows(), gone) == unproven(rows(), gone, (C, "2021-03-31", "b3_series")) == unproven(rows(), gone, (C, "2021-06-30", "suspend")) == one
    assert unproven(rows(), gone, (C, "2020-12-31", "suspend")) == []
    assert unproven(rows((A, "2021-03-31")), rows((A, "2020-12-31"))) == [[A, "2020-12-31"]]
    with pytest.raises(SystemExit, match="linhas adicionais"):
        retornos.exit_rows(gone, None, audited, delta())


def test_o_registro_substitui_a_suspensao_e_para_em_qualquer_outra_correcao(market):
    root, prices = market
    bars = retornos.load_bars([mundo.b3_series(prices, root / "serie.parquet")], mundo.installments())
    previous = pl.read_parquet(mundo.return_corrections(prices, root / "antigas.parquet"))
    windows = previous.select("company_id", "formation_date", "provider_symbol", "entry", "exit", pl.lit(None, pl.Float64).alias("return_yahoo_adj"),
                              pl.col("correction_type").alias("return_correction_type"))
    registry = pl.read_csv(mundo.exit_registry(root / "registro.csv"), infer_schema_length=0)
    out = retornos.build(windows, previous, registry, bars)
    assert dict(out["tabela"].select("company_id", "correction_type").rows()) == {A: "suspend", GONE: "opa_cash_exit"} and out["delta"].height == 1
    # o motivo da suspensão que saiu fica na evidência e no recibo
    evidence = out["delta"]["evidence"].item()
    assert out["substituidas"].select("company_id", "motivo_antigo").rows() == [(GONE, "suspensa (sintética)")] and evidence.endswith(retornos.REPLACED + "suspensa (sintética)")
    with pytest.raises(SystemExit, match="já tem correção"):
        retornos.build(windows, previous.with_columns(pl.lit("documental").alias("correction_type")), registry, bars)
    outside = pl.read_csv(mundo.exit_registry(root / "fora.csv", formation_date="2015-06-30"), infer_schema_length=0)
    with pytest.raises(SystemExit, match="sem janela"):
        retornos.build(windows, previous, outside, bars)
    assert retornos.build(windows, previous, outside, bars, partial=True)["sem_janela"]["formation_date"].to_list() == [date(2015, 6, 30)]


def test_a_saida_do_registro_em_janela_sem_papel_vai_a_lista_e_nao_vira_correcao(market):
    root, prices = market
    bars = retornos.load_bars([mundo.b3_series(prices, root / "serie.parquet")], mundo.installments())
    previous = pl.read_parquet(mundo.return_corrections(prices, root / "antigas.parquet"))
    windows = previous.select("company_id", "formation_date", pl.when(pl.col("company_id") != GONE).then(pl.col("provider_symbol")).alias("provider_symbol"), "entry", "exit",
                              pl.lit(None, pl.Float64).alias("return_yahoo_adj"), pl.col("correction_type").alias("return_correction_type"))
    registry = pl.read_csv(mundo.exit_registry(root / "registro.csv"), infer_schema_length=0)
    out = retornos.build(windows, previous.filter(pl.col("company_id") != GONE), registry, bars)
    assert out["sem_papel"]["company_id"].to_list() == [GONE] and out["sem_janela"].is_empty() and out["delta"].is_empty()


def test_todo_sinal_que_o_motor_grava_esta_na_lista_do_controle():
    # as duas colunas que faltavam reprovavam 34 células certas na v17 (auditoria do programa de 24/12/2026, A9)
    assert {"beta_months_predecessor", "beta_months_previous_selection"} <= retornos.SIGNAL_COLUMNS


def test_o_direito_de_subscricao_entra_pela_tabela_e_para_no_conflito(market):
    root, prices = market
    serie = mundo.b3_series(prices, root / "com_direito.parquet", rights={(A, "2022-05-16")})
    bars = retornos.load_bars([serie], mundo.installments())
    corrections = pl.read_parquet(mundo.return_corrections(prices, root / "antigas_2.parquet"))
    of_a = bars.filter(pl.col("provider_symbol") == mundo.TICKERS[A] + ".B3")
    entry, exit_ = (next(d for d in of_a["date"] if d >= x) for x in (date(2022, 4, 1), date(2022, 6, 30)))
    window = dict(company_id=A, formation_date=date(2022, 3, 31), provider_symbol=mundo.TICKERS[A] + ".SA", entry=entry, exit=exit_, return_yahoo_adj=0.5)
    others = corrections.select("company_id", "formation_date", "provider_symbol", "entry", "exit", pl.lit(None, pl.Float64).alias("return_yahoo_adj"))
    windows = pl.concat([others, pl.DataFrame([window])])
    registry = pl.read_csv(mundo.exit_registry(root / "registro_2.csv"), infer_schema_length=0)
    table = lambda **k: pl.read_csv(mundo.subscription_rights(root / "direitos.csv", **k), infer_schema_length=0)
    off, empty = (retornos.build(windows, corrections, registry, bars, rights=r) for r in (None, table().clear()))
    assert all(off[k].equals(empty[k]) for k in off)
    # sem a tabela a janela fica no Yahoo, com a marca; com ela, sai das duas listas
    assert off["yahoo"]["company_id"].to_list() == [A] and off["sem_comparacao"]["causa"].to_list() == ["quebra_b3"] and off["delta"].height == 1
    on = retornos.build(windows, corrections, registry, bars, rights=table())
    assert not on["yahoo"].height and not on["sem_comparacao"].height
    assert dict(on["delta"].select("company_id", "correction_type").rows()) == {A: "documental", GONE: "opa_cash_exit"}
    assert on["delta"].filter(pl.col("company_id") == GONE).equals(off["delta"].select(on["delta"].columns))
    # a cadeia seguinte lê a mesma tabela: a janela mostra o retorno corrigido, e a regra se mede contra o do provedor
    again = windows.with_columns(pl.when(pl.col("formation_date") == date(2022, 3, 31)).then(pl.lit(0.5)).alias("return_original"),
                                 pl.when(pl.col("formation_date") == date(2022, 3, 31)).then(pl.lit(on["delta"].filter(pl.col("company_id") == A)["return"].item())).alias("return_yahoo_adj"))
    assert not retornos.build(again, on["tabela"], registry, bars, rights=table())["delta"].height
    with pytest.raises(SystemExit, match="já tem correção com outro valor"):
        retornos.build(again, on["tabela"], registry, bars, rights=table(preco_do_direito="3"))
    # o provedor deixou de ter o papel: a janela entra pela B3, e a cadeia seguinte a reconhece
    quarter = pl.col("formation_date") == date(2022, 3, 31)
    gone = windows.with_columns(pl.when(~quarter).then(pl.col("return_yahoo_adj")).alias("return_yahoo_adj"))
    alone = retornos.build(gone, corrections, registry, bars, rights=table())
    assert "Yahoo sem retorno" in alone["delta"].filter(pl.col("company_id") == A)["evidence"].item()
    after = gone.with_columns(pl.lit(None, pl.Float64).alias("return_original"),
                              pl.when(quarter).then(pl.lit(alone["delta"].filter(pl.col("company_id") == A)["return"].item())).alias("return_yahoo_adj"))
    assert not retornos.build(after, alone["tabela"], registry, bars, rights=table())["delta"].height
    # a janela que ainda não fechou no último pregão espera, e não para a etapa
    still = gone.with_columns(pl.when(~quarter).then(pl.col("exit")).alias("exit"))
    held = retornos.build(still, corrections, registry, bars, rights=table())
    assert held["abertas"]["company_id"].to_list() == [A] and held["delta"]["company_id"].to_list() == [GONE]
    with pytest.raises(SystemExit, match="no registro da saída da bolsa e na tabela dos direitos"):
        retornos.build(windows, corrections, registry, bars, rights=table(company_id=GONE, formation_date="2022-06-30"))
    with pytest.raises(SystemExit, match="direito de subscrição sem janela"):
        retornos.build(windows, corrections, registry, bars, rights=table(formation_date="2015-03-31"))
    assert retornos.build(windows, corrections, registry, bars, partial=True, rights=table(formation_date="2015-03-31"))["yahoo"].height == 1


def test_o_sinal_posterior_so_muda_dentro_do_que_o_motor_le():
    delta = pl.DataFrame({"company_id": [A], "formation_date": ["2015-03-31"]})
    rows = pl.DataFrame({"company_id": [A] * 4 + [B], "formation_date": ["2015-03-31", "2016-06-30", "2016-09-30", "2020-09-30", "2016-06-30"]})
    late = lambda months, links={}: sorted(retornos.later_rows(rows, delta, links, months).rows())
    assert late(15) == [(A, "2016-06-30")]
    assert late(63) == [(A, "2016-06-30"), (A, "2016-09-30")]
    assert late(15, {A: {A, B}}) == [(A, "2016-06-30"), (B, "2016-06-30")]


def test_o_cenario_so_muda_pelas_janelas_corrigidas_e_pelas_variaveis_dele():
    delta = pl.DataFrame({"company_id": [A], "formation_date": ["2021-03-31"]})
    cells = pl.DataFrame({"company_id": [A, B, C], "formation_date": ["2021-06-30"] * 3, "coluna": ["beta_capm", "beta_capm", "mom_12_1"]})
    cfg = {"features": [{"name": "x", "source": "assets"}], "sensitivity_scenarios": [["a", {}], ["b", {"features": [{"name": "beta", "source": "beta_capm"}]}]]}
    assert retornos.scenario_limits(cfg, cells, delta) == {"a": 1, "b": 3}


def test_o_cenario_sem_os_papeis_so_da_b3_passa_a_ler_o_simbolo():
    flag = {"column": "entry_price_source_3m", "values": ["b3_cotahist_total_return"], "code": retornos.B3_SOURCED, "explanation": "papel sem série no Yahoo"}
    other = {"column": "x", "code": "x", "explanation": "x"}
    cfg = {"features": [], "sensitivity_scenarios": [["main", {}], ["sem_retornos_b3", {"exclusion_flags": [flag]}], ["outro", {"exclusion_flags": [other]}]]}
    new = retornos.without_b3_only(cfg, ["AAAA3.SA", "BBBB4.B3", None])
    assert new["sensitivity_scenarios"][1][1]["exclusion_flags"] == [flag | {"column": "provider_symbol", "values": ["BBBB4.B3"]}]
    assert new["sensitivity_scenarios"][2] == cfg["sensitivity_scenarios"][2] and retornos.without_b3_only(new, ["CCCC3.B3"])["sensitivity_scenarios"][1][1]["exclusion_flags"][0]["values"] == ["CCCC3.B3"]
    # a janela do Yahoo que a base de origem já trazia pela B3 volta ao cenário
    before = pl.DataFrame({"company_id": [B, C], "formation_date": ["2021-03-31"] * 2, "price_source": ["b3_cotahist_total_return"] * 2, "provider_symbol": ["BBBB3.SA", "CCCC4.B3"]})
    none = pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.String, "coluna": pl.String})
    assert retornos.scenario_limits(new, none, none.select(comum.KEY), before) == {"main": 0, "sem_retornos_b3": 1, "outro": 0}


def test_o_limite_so_muda_pela_variavel_que_mudou():
    table = lambda x, y: {"_w": pl.DataFrame({"variable": ["x", "y"], "d": ["2021-03-31"] * 2, "lower": [0.0, 0.0], "upper": [x, y]})}
    check = lambda new, dates=frozenset(), own=None: retornos.limits_check(table(1.0, 1.0), new, "d", set(dates), own)
    assert check(table(2.0, 1.0), own={"x": {"2021-03-31"}}) == [] == check(table(2.0, 2.0), {"2021-03-31"})
    assert len(check(table(2.0, 2.0), own={"x": {"2021-03-31"}})) == 1 and len(check(table(2.0, 1.0), own={"x": {"2021-06-30"}})) == 1


def test_as_janelas_que_as_regras_nao_alcancam_saem_contadas_com_a_causa(market):
    root, prices = market
    paid = {(A, "2021-08-10"): .3, (B, "2021-08-10"): .3}
    full = retornos.load_bars([mundo.b3_series(prices, root / "nova.parquet", paid)], mundo.installments())
    mundo.b3_series(prices, root / "velha.parquet", paid, formula="reinvest")
    old = pl.read_parquet(root / "velha.parquet")
    gone = mundo.TICKERS[C] + ".B3"
    bars = full.filter(pl.col("provider_symbol") != gone)  # um arquivo esquecido na configuração
    entry, exit_ = (next(d for d in full["date"].unique().sort() if d >= x) for x in (date(2021, 7, 1), date(2021, 9, 30)))

    def window(company, suffix, source):
        t = source.filter(pl.col("provider_symbol") == mundo.TICKERS[company] + ".B3")
        value = lambda d: t.filter(pl.col("date") == d)["adjusted_close"].item()
        return dict(company_id=company, formation_date=date(2021, 6, 30), provider_symbol=mundo.TICKERS[company] + suffix, entry=entry, exit=exit_,
                    return_yahoo_adj=value(exit_) / value(entry) - 1)
    windows = pl.DataFrame([window(A, ".B3", old), window(B, ".SA", old), window(C, ".SA", full)])
    # a janela de B já está na série da B3, na fórmula antiga; a de A tem preço direto dela; a de C não tem série
    previous = pl.DataFrame([{**window(B, ".SA", old), "evidence": "série da B3", "correction_type": "b3_series"}]).drop("return_yahoo_adj")
    registry = pl.read_csv(mundo.exit_registry(root / "vazio.csv"), infer_schema_length=0).clear()
    out = retornos.build(windows, previous, registry, bars)
    assert out["sem_comparacao"].select("company_id", "causa").rows() == [(C, "sem_serie_b3")] and not out["yahoo"].height
    # as duas são refeitas pela série canônica: a de B troca a correção anterior, a de A ganha uma
    assert not out["formula_antiga"].height and out["refeitas"]["company_id"].to_list() == sorted([A, B])
    assert out["tabela"].equals(out["refeitas"].select(out["tabela"].columns)) and out["delta"].equals(out["refeitas"].select(out["delta"].columns))
    decided = {c: window(c, "", full)["return_yahoo_adj"] for c in (A, B)}
    assert all(abs(x - decided[c]) < 1e-12 for c, x in out["refeitas"].select("company_id", "return").rows())
    texts = dict(out["refeitas"].select("company_id", "evidence").rows())
    # a formação acha o dia-ex no texto, e só ele: a data da decisão cairia dentro da janela aberta em dezembro de 2026
    assert all(event_dates(t, entry, exit_, strict=True) == [date(2021, 8, 10)] for t in texts.values())
    assert not any(event_dates(t, date(2026, 10, 1), date(2027, 1, 4), strict=True) for t in (*texts.values(), return_rules.RULE))
    assert texts[B].endswith(retornos.BEFORE + "série da B3") and retornos.BEFORE not in texts[A]
    # sem volume na ponta a correção não vale: a janela que difere fica listada, com a causa
    dry = retornos.build(windows, previous, registry, bars.with_columns(pl.when((pl.col("provider_symbol") == mundo.TICKERS[A] + ".B3") & (pl.col("date") == exit_))
                                                                        .then(0.0).otherwise(pl.col("volume")).alias("volume")))
    assert dry["formula_antiga"].select("company_id", "grupo", "causa").rows() == [(A, "preco_direto_b3", "sem_conta_sem_volume_b3")] and dry["refeitas"].height == 1
    same = retornos.build(pl.DataFrame([window(A, ".B3", full), window(B, ".SA", full), window(C, ".SA", full)]), previous, registry, full)
    assert not same["sem_comparacao"].height and not same["formula_antiga"].height and not same["refeitas"].height


def test_a_declaracao_pede_as_duas_contagens(tmp_path):
    assert retornos.declaration(tmp_path / "nao_ha.json") == {"sem_comparacao": {}, "formula_antiga": {}, "simbolos_sem_serie": []}
    path = tmp_path / "d.json"
    for bad in ({}, {"sem_comparacao": {}, "formula_antiga": {}}, DECLARED | {"sem_comparacao": {"quebra_b3": True}}, DECLARED | {"sem_comparacao": 3}, DECLARED | {"simbolos_sem_serie": 1}):
        mundo.write_json(path, bad)
        with pytest.raises(SystemExit, match="pede exatamente"):
            retornos.declaration(path)
    assert retornos.undeclared(DECLARED | {"sem_comparacao": {"quebra_b3": 2}}, DECLARED) == {"sem_comparacao": [{"quebra_b3": 2}, {"quebra_b3": 1}]}
    # um símbolo sai e outro entra com a mesma contagem
    assert retornos.undeclared(DECLARED | {"simbolos_sem_serie": ["A"]}, DECLARED | {"simbolos_sem_serie": ["B"]}) == {"simbolos_sem_serie": [["A"], ["B"]]}


def test_o_cenario_do_ultimo_negocio_so_entra_com_saida_sem_valor():
    cfg = {"extra_row_scenarios": {"delisting": {"returns_pct": [-30]}}}
    assert retornos.with_scenario({}, False) == {}
    assert retornos.with_scenario(cfg, False)["extra_row_scenarios"]["delisting"] == {"returns_pct": [-30], "exclude_still_trading": True}
    on = retornos.with_scenario(cfg, True)
    assert on["extra_row_scenarios"]["delisting"] == {"returns_pct": [-30], "exclude_still_trading": True, "last_trade_returns_pct": [-100]}
    assert retornos.with_scenario(on, True) == on  # a base anterior já o trazia
    for wrong in ({"extra_row_scenarios": {"delisting": {"last_trade_returns_pct": [-50]}}}, {}):
        with pytest.raises(SystemExit):
            retornos.with_scenario(wrong, True)


@pytest.mark.parametrize("raw", [{}, {"registro": "x"}, {"registro": "x", "series_b3": ["y"]}, {"registro": "x", "series_b3": [], "declaracao": "z", "parcelas": "w"},
                                 {"registro": "x", "series_b3": "y", "declaracao": "z", "parcelas": "w"},
                                 {"registro": "x", "series_b3": ["y"], "declaracao": "z"}, "x",
                                 {"registro": "x", "series_b3": ["y"], "declaracao": "z", "direitos": "d"},
                                 {"registro": "x", "series_b3": ["y"], "declaracao": "z", "parcelas": "w", "direitos": ""},
                                 {"registro": "x", "series_b3": ["y"], "declaracao": "z", "parcelas": "w", "outra": "d"}])
def test_a_chave_incompleta_para_a_cadeia(raw):
    class Fake:
        path = staticmethod(Path)
    Fake.raw = {"retornos_novos": raw}
    with pytest.raises(SystemExit, match="retornos_novos pede"):
        retornos.ligada(Fake)
