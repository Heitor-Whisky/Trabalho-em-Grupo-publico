"""A cadeia da base inteira (marketdata/cadeia_base), da preflight à cópia, num mundo sintético pequeno (tests/cadeia_sintetica.py): seis companhias, duas
rodadas do painel, a base anterior feita pelo motor. Confere as ligações entre as etapas, a vigia dos insumos, os recibos e os portões, que antes só a
rodada no PC exercitava (decisão do pesquisador de 12/12/2026: a cadeia numa amostra pequena no CI). As particularidades dos dados reais ficam com a
prova por sha256 no PC (versionado/audits/cadeia_base_20261212)."""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadeia_sintetica as mundo  # noqa: E402

from marketdata.cadeia_base import base, cli, comum, insumos, preflight  # noqa: E402
from marketdata.cadeia_base.config import load  # noqa: E402
from marketdata.services import estimation_preparation, formation_panel  # noqa: E402

CONFIG = Path("config/cadeia_base/sintetica.json")
STEPS = [("preflight", []), ("celulas-painel", []), ("configurar-formacao", []), ("@formation", "A"), ("@formation", "B"), ("comparar-formacao", []),
         ("controle-marcas", []), ("camadas", []), ("configurar-base", []), ("@prepare", None), ("recontar-cenarios", ["--lado", "a"]),
         ("recontar-cenarios", ["--lado", "b"]), ("recalcular-marcas", []), ("trava", []), ("copiar", [])]


def prepare(tmp_path, monkeypatch, **options):
    """O mundo montado em tmp_path, com a raiz como pasta de trabalho, as variáveis de ambiente do CLAUDE.md e o checkout do código tido por limpo (no CI
    ele é; numa máquina com mudança local o preflight reprovaria, como deve)."""
    for k, v in {"MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(comum, "local_changes", lambda c: [])
    monkeypatch.setattr(preflight, "local_changes", lambda c: [])
    mundo.montar(tmp_path, **options)
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def world(tmp_path, monkeypatch):
    return prepare(tmp_path, monkeypatch)


def run(steps, until: str = None) -> int:
    """As etapas na ordem de cli.ordem, no mesmo processo; para na primeira que reprova (código diferente de zero ou SystemExit)."""
    c = load(CONFIG)
    parser = argparse.ArgumentParser()
    cli.adicionar_argumentos(parser)
    for etapa, extra in steps:
        if etapa == "@formation":
            formation_panel.execute(c.FORMATION / f"{extra}/formacao.json")
        elif etapa == "@prepare":
            estimation_preparation.execute(c.RUN_BASE / "base.json")
        else:
            rc = cli.executar(parser.parse_args([str(CONFIG), etapa, *extra]))
            if rc:
                return rc
        if etapa == until:
            break
    return 0


def test_the_plan_is_the_order_this_test_runs(world):
    """O teste roda as etapas na ordem que ``plano`` imprime para o PC."""
    c = load(CONFIG)
    expected = []
    for etapa, extra in STEPS:
        if etapa == "@formation":
            expected.append(f"python -m marketdata formation {(c.FORMATION / extra / 'formacao.json').as_posix()}")
        elif etapa == "@prepare":
            expected.append(f"python -m marketdata prepare-estimation {(c.RUN_BASE / 'base.json').as_posix()}")
        else:
            expected.append(" ".join(["python -m marketdata cadeia-base", CONFIG.as_posix(), etapa, *extra]))
    assert cli.ordem(c, CONFIG) == expected


def test_the_whole_chain_runs_on_a_small_world_and_copies_the_base(world):
    assert run(STEPS) == 0
    c = load(CONFIG)
    # a base nova foi copiada, com a configuração e as camadas que ela lê, e é a base anterior (os dados da r2 são os da r1)
    assert c.NEW_BASE.exists() and (c.NEW_BASE / "base_rodada.json").exists() and (c.NEW_BASE / "marcas.csv").exists()
    old, new = (pl.read_parquet(p / "base_principal.parquet") for p in (c.OLD_BASE, c.NEW_BASE))
    assert new.height == old.height > 0 and new.equals(old)
    lock = json.loads((c.O / "trava_aceitar_com_motivos_proprios.json").read_text("utf8"))
    assert lock["tudo_ok"] and lock["variante"]["nome"] == "aceitar_com_motivos_proprios" and lock["release"] == "r2_base"
    # a vigia registrou cada etapa, cada lado da recontagem à parte, sem abertura fora da declaração
    ran = [e for e in insumos.ETAPAS if e not in (*insumos.ETAPAS_DECISOES, *insumos.ETAPAS_CAPITALIZACAO, *insumos.ETAPAS_MERCADO, *insumos.ETAPAS_RETORNOS, *insumos.ETAPAS_SINAIS)]  # o mundo pequeno não as liga
    assert insumos.vigia_limpa(c, insumos.registros(ran)) == []
    assert {p.stem for p in (c.O / "aberturas").glob("*.json")} == set(insumos.registros(ran))
    # a cadeia não roda de novo sobre a base copiada (as etapas que gravam param; a das células só lê)
    for step in (STEPS[2], STEPS[10], STEPS[13]):
        with pytest.raises(SystemExit, match="já foi copiada ou publicada"):
            run([step])


def test_a_first_version_the_old_round_lacked_proves_the_rows_it_brings(tmp_path, monkeypatch):
    """A rodada nova acha a versão 1 de três demonstrações: as linhas que entram na amostra são provadas pelo documento, citado, e sem ele a trava reprova."""
    from marketdata.cadeia_base import trava

    prepare(tmp_path, monkeypatch, versao1=True)
    assert run(STEPS, until="trava") == 0
    c = load(CONFIG)
    lock = json.loads((c.O / "trava_aceitar_com_motivos_proprios.json").read_text("utf8"))
    rows = pl.read_csv(c.O / "trava_aceitar_com_motivos_proprios/causas/linhas_amostra_provas.csv", infer_schema_length=0)
    company, refs = mundo.LATE
    assert lock["tudo_ok"] and rows.height and set(rows["company_id"]) == {company} and set(rows["provada"]) == {"true"}
    assert lock["amostra_principal"]["b"]["linhas"] > lock["amostra_principal"]["a"]["linhas"]
    docs = {r for text in rows["regras"] for r in text.split(",")}
    assert docs and all(d.startswith(f"documento_novo:{company}|") and d.split("|")[2] in refs and d.split("|")[3] == "1" for d in docs)
    assert lock["controle_negativo"]["documento_de_outra_companhia"] == {"linhas": rows.height, "ainda_provadas": [], "ok": True}
    own = lock["controles_motivos_proprios"]  # os motivos próprios dos cenários, pela demonstração nova, com o controle do documento alheio
    assert own["ok"] and sum(r["pela_demonstracao"] for r in own["por_cenario"]) > 0
    monkeypatch.setattr(trava, "document_proofs", lambda *a: None)
    with pytest.raises(SystemExit, match="difere da"):
        run([("trava", [])])


def test_the_counts_per_date_are_a_recount_of_the_formation_panel(world):
    """por_data.csv não tem companhia: companhia que passa a ter linha numa data muda a contagem, e vale porque a contagem é a do painel."""
    from marketdata.cadeia_base import formacao

    assert run(STEPS, until="@formation") == 0  # para depois da formação A
    folder = load(CONFIG).FORMATION / "A/resultado"
    counts = formacao.read(folder / "por_data.csv")
    assert set(counts.columns) <= {"formation_date", "companies", "returns_observed", "instrument_carried", *formation_panel.REASONS}
    assert counts.equals(formacao.recount(folder, counts))
    panel = pl.read_parquet(folder / "painel_formacao.parquet")
    panel[1:].write_parquet(folder / "painel_formacao.parquet")
    fewer = formacao.recount(folder, counts)
    assert not counts.equals(fewer) and fewer["companies"].cast(int).sum() == panel.height - 1
    odd = counts.with_columns(pl.lit("0").alias("coluna_desconhecida"))
    assert not odd.equals(formacao.recount(folder, odd))


@pytest.mark.parametrize("mexida, reprova", [("linha_nova", None), ("contagem_errada", "contagem"), ("contagem_parada", "contagem"), ("linha_repetida", "painel"),
                                             ("resumo_errado", "manifesto"), ("outro_campo", "manifesto")])
def test_the_comparison_accepts_new_rows_in_the_summaries_only_when_the_panel_has_them(tmp_path, mexida, reprova):
    """Uma linha nova de companhia com documento novo muda as contagens de por_data.csv e do manifest: valem só se são as do painel gravado."""
    from types import SimpleNamespace

    from marketdata.cadeia_base import formacao

    rows = [("1", "2020-03-31", "2019-12-31"), ("2", "2020-03-31", "2019-12-31"), ("2", "2020-06-30", "2020-03-31")]
    kept = {"antiga": rows[:2], "nova": rows}
    if mexida == "contagem_parada":
        kept["antiga"] = rows
    if mexida == "linha_repetida":
        kept["nova"] = [*rows, rows[1]]
    folders = {side: tmp_path / side / "A/resultado" for side in kept}
    for side, lines in kept.items():
        folders[side].mkdir(parents=True)
        panel = pl.DataFrame(lines, schema=["company_id", "formation_date", "reference_date"], orient="row").with_columns(
            pl.lit("observed").alias("return_status_3m"), pl.lit(None, pl.String).alias("instrument_carried_from"))
        counts = panel.group_by("formation_date").agg(pl.len().alias("companies"), pl.len().alias("returns_observed"), pl.lit(0).alias("instrument_carried"))
        summary = {"rows": panel.height, "return_status": [{"return_status_3m": "observed", "len": panel.height}], "calendar_days": 10, "config": {"output": side},
                   "inputs": {f"{side}/painel_fundamentos.parquet": side}}
        if side == "nova" and mexida == "contagem_errada":
            counts = counts.with_columns(pl.col("companies") + 1)
        if side == "nova" and mexida == "contagem_parada":
            panel = panel[:2]
            summary |= {"rows": 2, "return_status": [{"return_status_3m": "observed", "len": 2}]}
        if side == "nova" and mexida == "resumo_errado":
            summary["rows"] += 1
        if side == "nova" and mexida == "outro_campo":
            summary["calendar_days"] = 11
        panel.write_parquet(folders[side] / "painel_formacao.parquet")
        counts.sort("formation_date").write_csv(folders[side] / "por_data.csv")
        (folders[side] / "manifest.json").write_text(json.dumps(summary), encoding="utf8")
    c = SimpleNamespace(OLD_FORMATION=tmp_path / "antiga", FORMATION=tmp_path / "nova", PANEL=tmp_path / "p.parquet", ROOT=tmp_path, ENGINE=tmp_path / "motor")
    cells = pl.DataFrame(schema={k: pl.String for k in ("company_id", "reference_date", "coluna", "antes", "depois", "classe", "regras")})
    out, _ = formacao.compare(c, "A", cells, [], "antiga", "nova", ["2"], [])
    assert out["ok"] is (reprova is None), out
    assert out["por_tabela"]["por_data.csv"]["ok"] is (reprova != "contagem")
    assert out["por_tabela"]["painel_formacao.parquet"]["ok"] is (reprova != "painel")
    assert out["manifesto"]["ok"] is (reprova != "manifesto")
    if reprova is None:
        assert out["manifesto"]["resumos_recontados"] == ["return_status", "rows"] and not out["manifesto"]["fora_do_esperado"]


def test_every_summary_the_v17_formation_took_from_its_panel_is_recounted():
    from marketdata.cadeia_base import formacao

    folder = Path(__file__).resolve().parents[1] / "versionado/audits/formacao_v17_20261030/resultado"
    recorded = formacao.flat({k: v for k, v in json.loads((folder / "manifest.json").read_text("utf8")).items() if k != "inputs"})
    counts = formacao.recount_manifest(formacao.read(folder / "painel_formacao.parquet"))
    assert {"return_corrections_applied", "return_corrections_by_type", "beyond_panel_reference_horizon_dates", "rows"} <= set(counts) <= set(recorded)
    assert {k: formacao._unordered(v) for k, v in counts.items()} == {k: formacao._unordered(recorded[k]) for k in counts}
    # uma data além do horizonte sai igual à que o motor grava, em qualquer ordem
    panel = pl.DataFrame({"company_id": ["1", "2"], "formation_date": ["2020-06-30", "2020-03-31"], "reference_date": ["a", "b"], "return_status_3m": ["x", "x"],
                          "instrument_carried_from": [None, None], "beyond_panel_reference_horizon": [True, True]})
    assert formacao._unordered(formacao.recount_manifest(panel)["beyond_panel_reference_horizon_dates"]) == formacao._unordered(["2020-03-31", "2020-06-30"])


def test_a_panel_cell_without_a_cause_in_the_release_stops_the_chain(world):
    """Uma célula do painel novo que mudou sem causa no release (mudancas_vs_<anterior>): a etapa das células reprova e nada mais anda."""
    c = load(CONFIG)
    panel = pl.read_parquet(c.PANEL)
    panel.with_columns(pl.when(pl.int_range(pl.len()) == 3).then(pl.col("cash") * 2).otherwise(pl.col("cash")).alias("cash")).write_parquet(c.PANEL)
    receipt = json.loads(c.RECEIPT.read_text("utf8"))
    receipt["sha256"]["painel_fundamentos.parquet"] = mundo.sha(c.PANEL)  # o recibo é o do painel mudado: só a causa falta
    c.RECEIPT.write_text(json.dumps(receipt), encoding="utf8")
    with pytest.raises(SystemExit, match="célula do painel sem causa"):
        run(STEPS, until="celulas-painel")
    result = json.loads((c.O / "conferencia_painel.json").read_text("utf8"))
    assert not result["tudo_ok"] and result["por_classe"] == {"inesperada": 1}
    with pytest.raises(SystemExit, match="conferencia_painel.json não aprovou"):
        run(STEPS[2:3])


@pytest.mark.parametrize("columns, covered", [(["supplier_finance_short"], True), (["*"], False), (["supplier_*"], False)])
def test_a_new_panel_column_is_covered_by_a_rule_with_marks(world, columns, covered):
    """Uma regra com marcas cobre a coluna nova só pelo nome exato: com curinga, quem a limita são as marcas das células, que a coluna nova não tem."""
    c = load(CONFIG)
    pl.read_parquet(c.PANEL).with_columns(pl.lit(1.0).alias("supplier_finance_short")).write_parquet(c.PANEL)
    pl.concat([pl.read_parquet(c.DICTIONARY), pl.DataFrame({"variable": ["supplier_finance_short"]})]).write_parquet(c.DICTIONARY)
    folder = c.CURATED_LIVE / "regras_release"
    folder.mkdir(parents=True, exist_ok=True)
    mundo.write_json(folder / "marcada.json", {"id": "marcada", "data": "2026-12-23", "decisao": "d", "descricao": "x", "documentos": ["versionado/live/regras_release/marcada.json"],
                                              "variaveis": columns, "colunas": columns, "marcas": ["supplier_finance"]})
    receipt = json.loads(c.RECEIPT.read_text("utf8"))
    receipt["regras"] = [{"id": "marcada", "arquivo": "versionado/live/regras_release/marcada.json"}]
    receipt["sha256"] |= {p.name: mundo.sha(p) for p in (c.PANEL, c.DICTIONARY) if p.name in receipt["sha256"]}
    c.RECEIPT.write_text(json.dumps(receipt), encoding="utf8")
    if covered:
        assert run(STEPS, until="celulas-painel") == 0
    else:
        with pytest.raises(SystemExit, match="coluna nova"):
            run(STEPS, until="celulas-painel")
    assert json.loads((c.O / "conferencia_painel.json").read_text("utf8"))["colunas_novas_com_regra"] == {"supplier_finance_short": "marcada" if covered else None}


def test_a_stage_that_reads_an_undeclared_file_stops(world, monkeypatch):
    """A vigia na cadeia de verdade: a etapa das células lendo um arquivo que ela não declarou para, e o registro dela fica sujo para a cópia."""
    assert run(STEPS, until="preflight") == 0
    c = load(CONFIG)
    stray = world / "data/research/fora_da_declaracao.parquet"
    pl.DataFrame({"a": [1]}).write_parquet(stray)
    from marketdata.cadeia_base import celulas_painel

    original = celulas_painel.main
    monkeypatch.setattr(celulas_painel, "main", lambda c_: (pl.read_parquet(stray), original(c_)))
    with pytest.raises(SystemExit, match="fora dos insumos declarados"):
        run(STEPS[1:2])
    assert [b.split(":")[0] for b in insumos.vigia_limpa(c, ["celulas-painel"])] == ["celulas-painel"]


def new_corrections(root, rows) -> None:
    """A tabela das correções novas (as colunas de versionado/live/correcoes_valor) e a chave na configuração da cadeia."""
    path = root / "data/research/correcoes/novas.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame([dict(company_id=c, reference_date=d, variable=v, action="documented_value", reason="valor da nota explicativa", evidence="ITR sintético, nota 1",
                       valor_original=old, new_value=new) for c, d, v, old, new in rows]).write_csv(path)
    raw = json.loads((root / CONFIG).read_text("utf8"))
    mundo.write_json(root / CONFIG, raw | {"correcoes_novas": path.relative_to(root).as_posix()})


def test_a_documented_correction_enters_the_base_with_its_own_cause(world):
    """A correção nova muda só a célula dela na base (e a razão que a usa), com causa na trava; a que o painel já traz certa é dispensada."""
    old = pl.read_parquet(load(CONFIG).OLD_BASE / "base_principal.parquet")
    panel = pl.read_parquet(load(CONFIG).PANEL).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    row = old.row(old.height // 2, named=True)
    company, day = row["company_id"], str(row["reference_date"])[:10]
    cell = panel.filter((pl.col("company_id") == company) & (pl.col("reference_date") == day))
    cash, assets = cell["cash"][0], cell["assets"][0]
    new_corrections(world, [(company, day, "cash", cash, cash * 1.5), (company, day, "assets", assets * 2, assets)])
    assert run(STEPS) == 0
    c = load(CONFIG)
    summary = json.loads((c.O / "base/configuracao.json").read_text("utf8"))["correcoes_novas"]
    assert summary["acrescentadas"] == 1 and summary["dispensadas"] == [[company, day, "assets"]]
    new = pl.read_parquet(c.NEW_BASE / "base_principal.parquet")
    j = old.join(new, on=comum.KEY, suffix="_b")
    changed = j.filter(pl.col("cash_assets_pct").ne_missing(pl.col("cash_assets_pct_b")))
    assert changed.select("company_id").rows() == [(company,)] and changed["cash_assets_pct_b"][0] == pytest.approx(cash * 150 / assets)
    lock = json.loads((c.O / "trava_aceitar_com_motivos_proprios.json").read_text("utf8"))
    assert lock["tudo_ok"] and "correcoes_novas" in lock["celulas_por_causa"]


def test_a_correction_over_another_value_stops_the_chain(world):
    """O painel com um terceiro valor (nem o errado citado, nem o certo) para a cadeia: o documento tem de ser lido de novo."""
    row = pl.read_parquet(load(CONFIG).OLD_BASE / "base_principal.parquet").row(0, named=True)
    new_corrections(world, [(row["company_id"], str(row["reference_date"])[:10], "cash", -1.0, -2.0)])
    with pytest.raises(SystemExit, match="não traz o valor que a correção nova cita"):
        run(STEPS, until="configurar-base")


def test_new_corrections_never_repeat_an_inherited_one():
    panel = pl.DataFrame({"company_id": ["A"], "reference_date": ["2020-03-31"], "cash": [0.0]})
    new = pl.DataFrame({"company_id": ["A"], "reference_date": ["2020-03-31"], "variable": ["cash"], "action": ["documented_value"], "reason": ["r"], "evidence": ["e"],
                        "valor_original": ["0"], "new_value": ["5"]})
    kept, added, spared = base.add_corrections(new.head(0), new, panel)
    assert added.height == kept.height == 1 and not spared.height
    for inherited, table in ((new, new), (new.head(0), pl.concat([new, new]))):
        with pytest.raises(SystemExit, match="repetida, ou de célula que a base anterior já corrige"):
            base.add_corrections(inherited, table, panel)
    with pytest.raises(SystemExit, match="só com action"):
        base.add_corrections(new.head(0), new.with_columns(pl.lit("na").alias("action")), panel)


def test_the_documented_table_comes_from_the_v17_panel():
    """A tabela versionada é a que o programa monta do painel da formação da v17, e cada linha ainda acha lá o valor errado."""
    folder = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("montar_correcoes_notas", folder / "versionado/audits/causas_estresse_20261223/montar_correcoes_notas.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    panel = pl.read_parquet(folder / script.PANEL)
    text = (folder / script.OUT).read_text("utf8")
    assert script.table(panel).write_csv() == text
    table = pl.read_csv(folder / script.OUT, infer_schema_length=0)
    kept, added, spared = base.add_corrections(table.head(0), table, panel)
    assert added.height == 66 and not spared.height
