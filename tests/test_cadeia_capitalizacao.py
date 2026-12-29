"""A capitalização nova entra na base num passo com controle próprio (marketdata/cadeia_base/capitalizacao.py): a cadeia inteira num mundo pequeno, da
preflight à cópia, com a tabela trocada depois da trava, e os controles que têm de reprovar."""
import argparse
import json
import shutil
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadeia_sintetica as mundo  # noqa: E402

from marketdata.cadeia_base import capitalizacao, cli, comum, copiar, decisoes, insumos, preflight  # noqa: E402
from marketdata.cadeia_base.config import load  # noqa: E402
from marketdata.services import estimation_preparation, formation_panel  # noqa: E402

CONFIG = Path("config/cadeia_base/sintetica.json")
A, B, C = mundo.COMPANIES[:3]
CAP, OLD_CAP = (f"data/research/{n}/capitalizacao_documental.parquet" for n in ("cap_nova", "cap_antiga"))
BASE_LINE = {(B, "2021-12"): 4321.0}  # a linha-base mudou, sem correção do pacote
CHANGE = {(A, "2021-06"): 9000.0, (B, "2021-06"): None, (C, "2022-03"): 777.0, (C, "2020-05"): 1.0}  # troca, perde, troca e um mês que a formação não lê
LATE = {(C, "2022-03")}  # corrigida por documento entregue depois do mês


@pytest.fixture(scope="module")
def approved_world(tmp_path_factory):
    """O mundo com a cadeia rodada até a trava e a base com a capitalização nova preparada e ainda não conferida (as etapas lentas, uma vez só)."""
    root = tmp_path_factory.mktemp("mundo")
    with pytest.MonkeyPatch.context() as m:
        _environment(m, root)
        mundo.montar(root, capitalizacao=True, divida=True)
        mundo.capitalization(root / CAP, CHANGE, BASE_LINE, root / OLD_CAP, LATE)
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
    late = new.filter(pl.col(capitalizacao.PROOF) == "true")
    return capitalizacao.compare(s, json.loads((capitalizacao.base_folder(c) / "base.json").read_text("utf8")), rows, marked, late)


def test_a_formacao_muda_so_o_valor_de_mercado_e_a_marca_segue_o_log(world):
    receipt = json.loads((world.O / "capitalizacao/formacao.json").read_text("utf8"))
    assert receipt["tudo_ok"] and receipt["B"]["painel"]["mudancas"] == {"perde": 1, "troca": 3} and receipt["B"]["manifest"]["preenchidos_ok"]
    marks = pl.read_csv(capitalizacao.folder(world) / "camadas/marcas.csv", infer_schema_length=0).filter(pl.col(capitalizacao.MARK) == "true")
    assert sorted(marks.select(comum.KEY).rows()) == [(A, "2021-06-30"), (B, "2021-06-30"), (C, "2022-03-31")]
    assert receipt["B"]["explicacao"]["por_correcao_e_mudanca"] == {"erro_provado|perde": 1, "erro_provado|troca": 2, "linha_base|troca": 1}
    edges = pl.read_csv(world.O / "capitalizacao/ganharam_e_perderam_valor.csv", infer_schema_length=0)
    assert edges.select(*comum.KEY, "mudanca", "correcao").rows() == [(B, "2021-06-30", "perde", "erro_provado")]


def test_o_controle_aprova_e_reprova_o_que_a_tabela_nao_explica(world):
    out = compare(world, sides(world))
    assert out["tudo_ok"], out
    moved = out["tabelas"]["observacoes_auditadas"]["colunas_mudadas"]
    assert {"market_value", "ln_me", "bm", capitalizacao.MARK} <= set(moved) and moved["market_value"] == 4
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
    # a variável apagada onde o valor de mercado ainda a dá; onde o próprio valor ficou vazio (B 2021-06), ela pode ficar
    out = spoiled("observacoes_auditadas", lambda f: f.with_columns(pl.when(pl.col("company_id") == C).then(None).otherwise(pl.col("ln_me")).alias("ln_me")))
    assert not out["tudo_ok"] and out["variaveis_fora"]["observacoes_auditadas"]["ln_me"] > 1
    out = spoiled("base_principal", lambda f: f.with_columns(pl.col("bm_winsor") * 2))
    assert not out["tudo_ok"] and "bm_winsor" in out["winsorizacao"]["fora_dos_limites"]
    out = spoiled("limites", lambda t: t | {"_winsor": t["_winsor"].with_columns(pl.col("upper") + 1)})
    assert not out["tudo_ok"] and out["winsorizacao"]["limites_mudados_sem_causa"]
    out = spoiled("sensibilidade", lambda f: f.with_columns(pl.col("observations") + 1))
    assert not out["tudo_ok"] and "main" in out["sensibilidade"]["fora"]


def test_a_base_leva_a_marca_da_prova_posterior_e_so_nas_linhas_dela(world):
    receipt = comum.read_json(world.O / "capitalizacao/formacao.json")["marcas"]
    assert (receipt["prova_posterior"], receipt["meses_com_prova_posterior_na_tabela"]) == (1, 1)
    marks = pl.read_csv(capitalizacao.folder(world) / "camadas/marcas.csv", infer_schema_length=0)
    assert marks.filter(pl.col(capitalizacao.PROOF) == "true").select(comum.KEY).rows() == [(C, "2022-03-31")]
    s = sides(world)
    assert capitalizacao.PROOF not in s["a"]["base_principal"].columns and capitalizacao.PROOF in s["b"]["base_principal"].columns
    out = compare(world, s)
    assert out["tudo_ok"] and out["tabelas"]["observacoes_auditadas"]["prova_posterior"] == 1
    s["b"]["observacoes_auditadas"] = s["b"]["observacoes_auditadas"].with_columns(pl.lit(False).alias(capitalizacao.PROOF))
    out = compare(world, s)
    assert not out["tudo_ok"] and out["tabelas"]["observacoes_auditadas"]["fora"] == {capitalizacao.PROOF: 1}
    s["b"]["observacoes_auditadas"] = s["b"]["observacoes_auditadas"].drop(capitalizacao.PROOF)
    assert not compare(world, s)["tudo_ok"]
    # a tabela sem a data da prova não apaga em silêncio a marca que a base anterior já traz
    with pytest.raises(SystemExit, match="data da prova"):
        capitalizacao.new_marks(marks, marks.with_columns(pl.col("formation_date").alias("market_value_date")), marks.clear().with_columns(pl.lit("").alias("ano_mes")))


def test_o_valor_lido_tem_de_ser_o_da_tabela_em_toda_linha(world):
    paths = [f / "B/resultado/painel_formacao.parquet" for f in (world.FORMATION, capitalizacao.folder(world) / "formacao")]
    old, new = (pl.read_parquet(p) for p in paths)
    values = ["market_value", "market_value_date"]
    tables = [capitalizacao.monthly(world.ROOT / f"data/research/{n}/capitalizacao_documental.parquet", values) for n in ("cap_antiga", "cap_nova")]
    out, changed = capitalizacao.compare_values(old, new, *tables)
    assert out["ok"] and changed.height == 4
    wrong = new.with_columns(pl.when((pl.col("company_id") == A) & pl.col("market_value").is_not_null()).then(pl.col("market_value") * 2).otherwise(pl.col("market_value"))
                             .alias("market_value"))
    out, _ = capitalizacao.compare_values(old, wrong, *tables)
    assert not out["ok"] and list(out["fora_da_tabela"]) == ["depois:market_value"]
    out, _ = capitalizacao.compare_values(old, new.with_columns(pl.col("assets") + 1), *tables)
    assert not out["ok"] and out["colunas_fora"] == ["assets"]


def test_a_divida_sem_arrendamento_leva_a_propria_linhagem(world, monkeypatch):
    """A base da trava não lê a dívida sem arrendamento, e a camada da linhagem não a traz: sem a camada própria o preparo recusava a base (ensaio de 29/12/2026).
    Só a linhagem troca de arquivo, com as linhas da outra e as da dívida nova."""
    run([step("conferir-capitalizacao")])
    monkeypatch.setitem(world.raw, "decisoes_da_base", {"debt_without_leases": True})
    folder = decisoes.folder(world)
    try:
        out = decisoes.configurar(world)
        assert out["chaves_mudadas"] == ["features", "inputs", "output"] and out["linhagem"]["acrescentada"] == decisoes.DEBT_NEW
        old, new = pl.read_parquet(world.LAYERS / "metadados.parquet"), pl.read_parquet(folder / "metadados.parquet")
        assert decisoes.DEBT_NEW not in old["variable"] and new.filter(pl.col("variable") != decisoes.DEBT_NEW).equals(old)
        estimation_preparation.execute(folder / "base.json")
        summary = decisoes.conferir(world)
        assert summary["tudo_ok"] and summary["conferencia"]["divida"]["linhas"] > 0 and summary["conferencia"]["manifest"]["insumos_iguais"]
        # revisão do PR 275, A1: a cópia recusa a linhagem mexida depois da conferência
        layer = folder / "metadados.parquet"
        good = layer.read_bytes()
        try:
            monkeypatch.setattr(copiar, "vigia_limpa", lambda c, etapas: [])  # as etapas rodaram aqui fora da vigia
            new.with_columns(pl.col("value") + 1).write_parquet(layer)
            with pytest.raises(SystemExit, match=r"insumo mudado depois do preparo da base \(lineage\)"):
                copiar.main(world)
            assert not world.NEW_BASE.exists()
        finally:
            layer.write_bytes(good)
        # sem o registro da troca, o insumo diferente reprova; linhagem mexida depois da configuração para
        both = {"a": decisoes.read_side(capitalizacao.base_folder(world) / "resultado"), "b": decisoes.read_side(folder / "resultado")}
        assert not decisoes.manifest_check(both["a"], both["b"])["ok"]
        new.with_columns(pl.col("value") + 1).write_parquet(folder / "metadados.parquet")
        with pytest.raises(SystemExit, match="não é a da trava mais a da dívida nova"):
            decisoes.conferir(world)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        shutil.rmtree(world.O / "decisoes", ignore_errors=True)
        (world.O / "capitalizacao/conferencia.json").unlink()  # o teste da cópia começa sem ela


def test_a_copia_leva_a_base_com_a_capitalizacao_nova_e_so_com_a_conferencia(world, monkeypatch):
    """O fim da cadeia: sem a conferência nada é copiado; com ela, a base copiada é a nova, com a marca nova, e a vigia passou limpa em toda etapa."""
    with pytest.raises(SystemExit, match="vigia|conferencia"):
        run([step("copiar")])
    plan = cli.ordem(world, CONFIG)
    run([step("conferir-capitalizacao")])
    # as decisões da base partem da base com a capitalização nova, não da que a trava aprovou
    monkeypatch.setitem(world.raw, "decisoes_da_base", {"fca_situation": True})
    monkeypatch.setattr(decisoes, "apply", lambda cfg, _: cfg | {"quality_flags": cfg["quality_flags"] | {"fca_situation": True}})
    assert Path(decisoes.configurar(world)["origem"]) == capitalizacao.base_folder(world) / "base.json"
    assert json.loads((decisoes.folder(world) / "base.json").read_text("utf8"))["inputs"]["row_flags"].endswith("base_capitalizacao/camadas/marcas.csv")
    monkeypatch.undo()
    _environment(monkeypatch, world.ROOT)
    monkeypatch.chdir(world.ROOT)
    run(plan[plan.index(step("conferir-capitalizacao")) + 1:])
    base = pl.read_parquet(world.NEW_BASE / "base_principal.parquet")
    old = pl.read_parquet(world.RUN_BASE / "resultado/base_principal.parquet")
    assert base.height == old.height and not base["market_value"].equals(old["market_value"])
    assert (world.NEW_BASE / "marcas.csv").read_bytes() == (capitalizacao.folder(world) / "camadas/marcas.csv").read_bytes()
    ran = [e for e in insumos.ETAPAS if e not in (*insumos.ETAPAS_DECISOES, *insumos.ETAPAS_MERCADO, *insumos.ETAPAS_RETORNOS, *insumos.ETAPAS_SINAIS)]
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


def test_so_a_saida_da_base_inteira_com_o_proprio_log_entra(world):
    """A saída do mês novo tem os mesmos arquivos, mas o log só do mês novo: apagaria a marca das outras correções."""
    folder = world.path(CAP).parent
    manifest, log = folder / "manifest.json", folder / "log_marca.csv"
    original, rows = manifest.read_bytes(), log.read_bytes()
    raw = json.loads(original)
    try:
        mundo.write_json(manifest, raw | {"modo": "mes_novo"})
        with pytest.raises(SystemExit, match="pede a saída da base inteira"):
            capitalizacao.checked_inputs(world)
        mundo.write_json(manifest, raw)
        capitalizacao.check_log(world)
        log.write_bytes(rows[:rows.rstrip().rfind(b"\n") + 1])
        with pytest.raises(SystemExit, match="não é o log que a própria tabela dá"):
            capitalizacao.check_log(world)
        log.write_bytes(rows)
        mundo.write_json(manifest, raw | {"saidas_sha256": {n: h for n, h in raw["saidas_sha256"].items() if n != capitalizacao.DIFFERENCES}})
        with pytest.raises(SystemExit, match="capitalizacao_nova.diferencas"):
            capitalizacao.checked_inputs(world)
    finally:
        manifest.write_bytes(original)
        log.write_bytes(rows)


def test_a_lista_das_diferencas_tem_de_ser_contra_a_tabela_que_a_formacao_leu(world, monkeypatch, tmp_path):
    raw = json.loads((world.path(CAP).parent / "manifest.json").read_text("utf8"))
    monkeypatch.setattr(capitalizacao, "table_manifest", lambda c: raw | {"insumos": {"comparar": {"sha256": "outra"}}})
    monkeypatch.setattr(capitalizacao, "folder", lambda c: c.BASE_STAGING / "base_capitalizacao_outra")
    monkeypatch.setattr(capitalizacao, "guard_published", lambda c: None)  # outro teste do módulo já copiou a base
    with pytest.raises(SystemExit, match="contra outra tabela"):
        capitalizacao.configurar(world)


def test_todo_valor_mudado_tem_de_estar_na_lista_com_o_mesmo_antes_e_depois(world):
    differences = pl.read_csv(world.path(CAP).parent / capitalizacao.DIFFERENCES, infer_schema_length=0)
    changed = pl.read_csv(world.O / "capitalizacao/linhas_mudadas.csv", infer_schema_length=0).drop("correcao").with_columns(
        pl.col("market_value_antes", "market_value_depois").cast(pl.Float64))
    assert capitalizacao.explained(changed, differences)[0]["ok"]
    out, _ = capitalizacao.explained(changed, differences.filter(pl.col("company_id") != A))
    assert not out["ok"] and out["sem_explicacao"] == [[A, "2021-06-30"]]
    for column in ("me_vigente", "me_base_inteira"):
        out, _ = capitalizacao.explained(changed, differences.with_columns(pl.when(pl.col("company_id") == C).then(pl.lit("5.0")).otherwise(pl.col(column)).alias(column)))
        assert not out["ok"] and out["sem_explicacao"] == [[C, "2022-03-31"]]
    # a lista não traz diferença de arredondamento (tolerância dela); some só o que está dentro
    tiny = changed.filter(pl.col("company_id") == A).with_columns((pl.col("market_value_antes") * (1 + 1e-9)).alias("market_value_depois"))
    out, _ = capitalizacao.explained(tiny, differences.clear())
    assert out["ok"] and out["por_correcao_e_mudanca"] == {"arredondamento|troca": 1}


def test_a_marca_antiga_de_valor_mudado_fora_do_log_vai_para_a_lista():
    changed = pl.DataFrame({"company_id": ["X", "Y", "Z", "W"], "formation_date": ["2021-06-30"] * 4, "mudanca": ["troca", "troca", "troca", "so_data_ou_referencia"]})
    marks = pl.DataFrame({"company_id": ["X", "Y", "Z", "W"], "formation_date": ["2021-06-30"] * 4, capitalizacao.MARK: ["false", "true", "false", "false"],
                          "capitalizacao_unit": ["true", "true", "false", "true"], "capitalizacao_corrigida": ["true", "false", "false", "false"]})
    out = capitalizacao.unexplained_marks(changed, marks)
    assert out.select("company_id", "marcas_antigas").rows() == [("X", "capitalizacao_unit|capitalizacao_corrigida")]


def test_a_marca_da_prova_posterior_cobre_as_correcoes_da_propria_ff3():
    """Pesquisador, 24/12/2026, cartão "Marcar todas, numa coluna só": além do registro do erro provado, marca o mês que a FF3 corrigiu com documento
    entregue depois dele. A coluna da FF3 só marca com a data da prova posterior à data de informação da linha; o FRE só confirmado depois não marca. O FRE mantido por
    informação posterior marca sempre (revisão independente do PR 213, A1): a data até o mês é de documento que não confirma o número (023574)."""
    from datetime import date
    row = lambda month, **k: dict(company_id="X", ano_mes=month, a=date(int(month[:4]), int(month[5:]), 28), finalidade=k.pop("finalidade", "mensal"),
                                  erro_provado_prova_posterior=k.pop("erro", None), erro_provado_data_prova=k.pop("erro_data", None),
                                  fre_desmentido_prova_posterior=k.pop("fre", False), fre_desmentido_data_prova=k.pop("fre_data", None),
                                  tesouraria_prova_posterior_ON=k.pop("tes", False), tesouraria_data_prova_ON=k.pop("tes_data", None),
                                  fre_mantido_por_informacao_posterior=k.pop("mantido", False), fre_data_informacao_posterior=k.pop("mantido_data", None),
                                  fre_confirmacao_posterior=k.pop("confirmado", False), fre_data_confirmacao=k.pop("confirmado_data", None))
    table = pl.DataFrame([row("2020-01"),
                          row("2020-02", erro=True, erro_data="2020-06-01"),
                          row("2020-03", fre=True, fre_data=date(2020, 5, 15)),
                          row("2020-04", fre=True, fre_data=date(2020, 5, 15), tes=True, tes_data=date(2020, 8, 14)),
                          row("2020-05", mantido=True, mantido_data=date(2019, 11, 12), confirmado=True, confirmado_data=date(2020, 9, 30)),  # a data até o mês não vale: fica a da confirmação
                          row("2020-10", mantido=True, mantido_data=date(2019, 11, 12)),      # marca, e a data até o mês não é gravada
                          row("2020-06", mantido=True, mantido_data=date(2020, 9, 13)),
                          row("2020-07", mantido=True),                                        # sem data identificada: marca, por cautela
                          row("2020-08", confirmado=True, confirmado_data=date(2020, 12, 1)),  # só confirmado depois: não marca
                          row("2020-09", fre=True, fre_data=date(2020, 12, 1), finalidade="dezembro_formacao")],
                         schema_overrides={"erro_provado_prova_posterior": pl.Boolean, "erro_provado_data_prova": pl.String, "fre_desmentido_data_prova": pl.Date,
                                           "tesouraria_data_prova_ON": pl.Date, "fre_data_informacao_posterior": pl.Date, "fre_data_confirmacao": pl.Date})
    late = capitalizacao.late_proof(table).sort("ano_mes")
    assert late.select("ano_mes", "colunas", "data_prova").rows() == [
        ("2020-02", "erro_provado_prova_posterior", "2020-06-01"),
        ("2020-03", "fre_desmentido_prova_posterior", "2020-05-15"),
        ("2020-04", "fre_desmentido_prova_posterior;tesouraria_prova_posterior_ON", "2020-08-14"),
        ("2020-05", "fre_mantido_por_informacao_posterior", "2020-09-30"),
        ("2020-06", "fre_mantido_por_informacao_posterior", "2020-09-13"),
        ("2020-07", "fre_mantido_por_informacao_posterior", None),
        ("2020-10", "fre_mantido_por_informacao_posterior", None)]
    report = capitalizacao.proof_columns_report(table, late)
    assert report["meses_por_coluna"]["fre_desmentido_prova_posterior"] == 2 and "leitura_corrigida_prova_posterior" in report["ausentes_da_tabela"]
    assert capitalizacao.late_proof(table.drop("erro_provado_prova_posterior")) is None
    assert "fre_confirmacao_posterior" not in capitalizacao.PROOF_COLUMNS
