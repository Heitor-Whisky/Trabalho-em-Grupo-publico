"""Conferências no PC: uma por vez (também contra a rodada), com teto de memória, e o contrato aplicado como na rodada, com o mesmo resultado."""
import json
import os
import subprocess
import sys
import textwrap
import time

import polars as pl
import pytest

from marketdata.live import conferencia
from marketdata.services.analytical_contract import apply_contract
from test_analytical_contract_per_observation import contract, frame


@pytest.fixture(autouse=True)
def trava(tmp_path, monkeypatch):
    caminho = tmp_path / "trava" / "pesado.lock"
    monkeypatch.setenv(conferencia.TRAVA_ENV, str(caminho))
    return caminho


@pytest.mark.parametrize("mode", ["accepted_observation_quarters", "accepted_series_complete"])
def test_aplicar_contrato_grava_o_mesmo_que_apply_contract(tmp_path, mode):
    origem = tmp_path / "particao.parquet"
    frame().write_parquet(origem)
    esperado, mudancas = apply_contract(frame(), contract(mode))
    # o contrato como dicionário e como arquivo
    for n, c in enumerate([contract(mode), tmp_path / "contrato.json"]):
        (tmp_path / "contrato.json").write_text(json.dumps(contract(mode)), encoding="utf8")
        recibo = conferencia.aplicar_contrato(origem, c, tmp_path / f"saida{n}.parquet", mudancas=tmp_path / f"mudancas{n}.parquet", linhas=7)
        gravado = pl.read_parquet(tmp_path / f"saida{n}.parquet")
        assert recibo["linhas"] == esperado.height and recibo["linhas_mudancas"] == mudancas.height
        assert gravado.schema == esperado.schema and gravado.equals(esperado)
        assert pl.read_parquet(tmp_path / f"mudancas{n}.parquet").equals(mudancas)
    assert conferencia.comparar_celulas(tmp_path / "saida0.parquet", tmp_path / "saida1.parquet")["diferentes"] == 0


def test_comparar_celulas_le_so_as_colunas_e_acha_a_diferenca(tmp_path):
    a = frame()
    a.write_parquet(tmp_path / "a.parquet")
    b = a.with_columns(pl.when((pl.col("company_id") == "A") & (pl.col("variable") == "other") & (pl.col("reference_date") == "2022-03-31"))
                       .then(pl.lit(99.0)).otherwise(pl.col("value")).alias("value"),
                       pl.col("reasons").list.reverse())  # a ordem da lista não conta
    b = b.filter(~((pl.col("company_id") == "B") & (pl.col("variable") == "source_quarter") & (pl.col("reference_date") == "2021-12-31")))
    b.write_parquet(tmp_path / "b.parquet")
    r = conferencia.comparar_celulas(tmp_path / "a.parquet", tmp_path / "b.parquet")
    assert r["linhas_a"] == a.height and r["linhas_b"] == a.height - 1
    assert (r["so_a"], r["so_b"]) == (1, 0)
    assert r["por_coluna"]["value"] == 2 and r["por_coluna"]["reasons"] == 1  # a célula sem par difere em todas as colunas
    assert r["diferentes"] == 2
    assert conferencia.comparar_celulas(tmp_path / "a.parquet", tmp_path / "b.parquet", filtro=pl.col("company_id") == "A")["diferentes"] == 1


def test_tarefa_roda_em_outro_processo(tmp_path):
    (tmp_path / "modulo_da_conferencia.py").write_text("import os\ndef f(x):\n    return {'pid': os.getpid(), 'dobro': 2 * x}\n", encoding="utf8")
    r = conferencia.tarefa("modulo_da_conferencia", "f", {"x": 21}, caminho=tmp_path)
    assert r["dobro"] == 42 and r["pid"] != os.getpid()
    with pytest.raises(RuntimeError, match="falhou"):
        conferencia.tarefa("modulo_da_conferencia", "nao_existe", {}, caminho=tmp_path)


def test_uma_por_vez(trava):
    with conferencia.uma_por_vez("primeira") as meu:
        assert conferencia.dono_da_trava()["oque"] == "primeira" == meu["oque"]
        with pytest.raises(conferencia.Ocupado, match="primeira"):
            with conferencia.uma_por_vez("segunda"):
                pass
    assert not trava.exists() and conferencia.dono_da_trava() is None
    # a trava de um processo que morreu é retomada
    morto = subprocess.Popen([sys.executable, "-c", "pass"])
    morto.wait()
    trava.parent.mkdir(parents=True, exist_ok=True)
    trava.write_text(json.dumps({"pid": morto.pid, "started_at": 1.0, "oque": "morta"}), encoding="utf8")
    with conferencia.uma_por_vez("terceira"):
        assert conferencia.dono_da_trava()["oque"] == "terceira"


def _segura_a_trava(segundos):
    codigo = textwrap.dedent(f"""
        import time
        from marketdata.live import conferencia
        with conferencia.uma_por_vez("outra"):
            print("pronta", flush=True)
            time.sleep({segundos})
    """)
    p = subprocess.Popen([sys.executable, "-c", codigo], stdout=subprocess.PIPE, text=True, env=conferencia._ambiente())
    assert p.stdout.readline().strip() == "pronta"
    return p


def test_esperar_a_vez(trava):
    outra = _segura_a_trava(1.5)
    with pytest.raises(conferencia.Ocupado, match="outra"):
        with conferencia.uma_por_vez("sem esperar"):
            pass
    inicio = time.monotonic()
    with conferencia.uma_por_vez("esperando", esperar=True, espera=0.1):
        assert time.monotonic() - inicio > 0.5 and conferencia.dono_da_trava()["oque"] == "esperando"
    outra.wait()


def test_conferir_registra_o_pico_e_recusa_a_segunda(tmp_path, trava):
    script = tmp_path / "leve.py"
    script.write_text("import sys\nprint('ok', sys.argv[1:])\n", encoding="utf8")
    log = tmp_path / "log.jsonl"
    assert conferencia.conferir(script, ["x"], log=log) == 0
    registro = json.loads(log.read_text(encoding="utf8").splitlines()[-1])
    assert registro["codigo"] == 0 and registro["argumentos"] == ["x"] and not registro["passou_do_teto"] and registro["pico_gb"] >= 0
    assert not trava.exists()
    outra = _segura_a_trava(3)
    try:
        assert conferencia.conferir(script, log=log) == conferencia.OCUPADO
    finally:
        outra.kill()
        outra.wait()


def test_conferir_encerra_acima_do_teto(tmp_path):
    script = tmp_path / "pesado.py"
    # um filho (como tarefa ou aplicar_contrato) que passa do teto: a árvore inteira conta e é encerrada
    script.write_text(textwrap.dedent("""
        import subprocess, sys, time
        filho = "b = bytearray(600 * 2**20)\\nfor i in range(0, len(b), 4096): b[i] = 1\\nimport time\\ntime.sleep(60)"
        subprocess.run([sys.executable, "-c", filho])
        print("não devia chegar aqui", flush=True)
    """), encoding="utf8")
    inicio = time.monotonic()
    assert conferencia.conferir(script, teto=0.4, log=tmp_path / "log.jsonl") == conferencia.PASSOU_DO_TETO
    assert time.monotonic() - inicio < 30
    registro = json.loads((tmp_path / "log.jsonl").read_text(encoding="utf8"))
    assert registro["passou_do_teto"] and registro["pico_gb"] > 0.4


def test_a_rodada_nao_comeca_durante_uma_conferencia(tmp_path):
    from marketdata.live import update

    with conferencia.uma_por_vez("conferir k3_2_rodar.py"):
        with pytest.raises(RuntimeError, match="a rodada não começou: .*k3_2_rodar"):
            update.execute("rotulo_que_nao_existe", root=tmp_path)


def test_comando_conferir(tmp_path):
    script = tmp_path / "s.py"
    script.write_text("import sys\nsys.exit(int(sys.argv[1]))\n", encoding="utf8")
    r = subprocess.run([sys.executable, "-m", "marketdata", "conferir", "--teto", "2", "--log", str(tmp_path / "l.jsonl"), str(script), "7"],
                       env=conferencia._ambiente(), capture_output=True, text=True)
    assert r.returncode == 7, r.stdout + r.stderr
    assert json.loads((tmp_path / "l.jsonl").read_text(encoding="utf8"))["teto_gb"] == 2.0


def test_na_vez_segura_a_trava_e_reconhece_a_de_um_ancestral(trava, tmp_path, monkeypatch):
    with conferencia.na_vez("formation x"):
        assert conferencia.dono_da_trava()["oque"] == "formation x"
        # dentro do mesmo processo, ou num processo filho (um script do conferir que chama o comando), o trabalho já está na vez
        with conferencia.na_vez("prepare-estimation y") as outra:
            assert outra is None and conferencia.dono_da_trava()["oque"] == "formation x"
        filho = "from marketdata.live import conferencia as c\nwith c.na_vez('filho') as meu:\n    print(meu)"
        assert subprocess.run([sys.executable, "-c", filho], capture_output=True, text=True).stdout.strip() == "None"
    assert not trava.exists()
    # a trava de outro processo vivo recusa
    outro = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        from marketdata.utils.files import process_started_at
        trava.write_text(json.dumps({"pid": outro.pid, "started_at": process_started_at(outro.pid), "oque": "rodada"}), encoding="utf8")
        with pytest.raises(conferencia.Ocupado, match="rodada"):
            with conferencia.na_vez("formation x"):
                pass
    finally:
        outro.kill()
        outro.wait()
    # fora do PC (sem a pasta das execuções e sem a variável) não há trava
    monkeypatch.delenv(conferencia.TRAVA_ENV)
    monkeypatch.setattr(conferencia, "ENGINE_ROOT", tmp_path / "nao_existe")
    with conferencia.na_vez("formation x") as meu:
        assert meu is None
    assert not (tmp_path / "nao_existe").exists()


@pytest.mark.parametrize("comando", ["formation", "prepare-estimation"])
def test_os_comandos_do_motor_nao_comecam_com_a_trava_de_outro(trava, tmp_path, monkeypatch, comando):
    from marketdata import cli
    from marketdata.services import estimation_preparation, formation_panel

    vistos = []
    monkeypatch.setattr(formation_panel, "main", lambda argv: vistos.append(conferencia.dono_da_trava()["oque"]))
    monkeypatch.setattr(estimation_preparation, "execute", lambda config: vistos.append(conferencia.dono_da_trava()["oque"]) or {"summary": {}})
    monkeypatch.setattr(sys, "argv", ["marketdata", comando, "x.json"])
    cli.main()
    assert vistos == [f"{comando} x.json"] and not trava.exists()

    def ocupada(*a, **k):
        raise conferencia.Ocupado("trabalho pesado em curso: rodada")

    monkeypatch.setattr(conferencia, "uma_por_vez", ocupada)
    with pytest.raises(SystemExit, match="não começou"):
        cli.main()
    assert len(vistos) == 1
