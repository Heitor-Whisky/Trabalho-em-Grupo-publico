"""A cadeia da base inteira (marketdata/cadeia_base), da preflight à cópia, num mundo sintético pequeno (tests/cadeia_sintetica.py): seis companhias, duas
rodadas do painel, a base anterior feita pelo motor. Confere as ligações entre as etapas, a vigia dos insumos, os recibos e os portões, que antes só a
rodada no PC exercitava (decisão do pesquisador de 12/12/2026: a cadeia numa amostra pequena no CI). As particularidades dos dados reais ficam com a
prova por sha256 no PC (versionado/audits/cadeia_base_20261212)."""
import argparse
import json
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadeia_sintetica as mundo  # noqa: E402

from marketdata.cadeia_base import cli, comum, insumos, preflight  # noqa: E402
from marketdata.cadeia_base.config import load  # noqa: E402
from marketdata.services import estimation_preparation, formation_panel  # noqa: E402

CONFIG = Path("config/cadeia_base/sintetica.json")
STEPS = [("preflight", []), ("celulas-painel", []), ("configurar-formacao", []), ("@formation", "A"), ("@formation", "B"), ("comparar-formacao", []),
         ("controle-marcas", []), ("camadas", []), ("configurar-base", []), ("@prepare", None), ("recontar-cenarios", ["--lado", "a"]),
         ("recontar-cenarios", ["--lado", "b"]), ("recalcular-marcas", []), ("trava", []), ("copiar", [])]


@pytest.fixture
def world(tmp_path, monkeypatch):
    """O mundo montado em tmp_path, com a raiz como pasta de trabalho, as variáveis de ambiente do CLAUDE.md e o checkout do código tido por limpo (no CI
    ele é; numa máquina com mudança local o preflight reprovaria, como deve)."""
    for k, v in {"MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(comum, "local_changes", lambda c: [])
    monkeypatch.setattr(preflight, "local_changes", lambda c: [])
    mundo.montar(tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path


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
    ran = [e for e in insumos.ETAPAS if e not in (*insumos.ETAPAS_DECISOES, *insumos.ETAPAS_CAPITALIZACAO, *insumos.ETAPAS_MERCADO, *insumos.ETAPAS_RETORNOS)]  # o mundo pequeno não as liga
    assert insumos.vigia_limpa(c, insumos.registros(ran)) == []
    assert {p.stem for p in (c.O / "aberturas").glob("*.json")} == set(insumos.registros(ran))
    # a cadeia não roda de novo sobre a base copiada (as etapas que gravam param; a das células só lê)
    for step in (STEPS[2], STEPS[10], STEPS[13]):
        with pytest.raises(SystemExit, match="já foi copiada ou publicada"):
            run([step])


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
