"""A cadeia da capitalização da FF3 no pacote (marketdata/ff3): os scripts são os do FF3 2.24, os comum.py só mudam caminhos, e uma etapa real roda pelo
executor num mundo sintético pequeno, com a vigia dos insumos declarados e a gravação fora da pasta da versão."""
import ast
import csv
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from marketdata.ff3 import executar
from marketdata.ff3.config import PASTA, load

ROOT = Path(__file__).resolve().parents[1]
FONTE = ROOT / "versionado/audits/ff3_fonte_20261213"
ADAPTADOS = {"comum.py", "versao.py"}
# a única linha mudada fora dos adaptados: o caminho datado dos candidatos da formação v11.1 vem da configuração (C4: o pacote não escreve pasta datada)
LINHAS_TROCADAS = {"v2_03_pregoes.py": {'CANDIDATOS = __import__("comum").RESTAURADOS_V224 / "data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv"      # v2.24: restaurado do git':
                                        'CANDIDATOS = __import__("comum").CANDIDATOS      # marketdata: da configuração ("datados"; na 2.24, candidatos_formacao_v11_1.csv restaurado do git)'}}
ORIGEM = {"etapas": "scripts", "camada": "camada_dados/scripts"}


def _lf(p: Path) -> bytes:
    return p.read_bytes().replace(b"\r\n", b"\n")


def _arvore() -> dict:
    with open(FONTE / "arvore.csv", encoding="utf8", newline="") as f:
        return {(r["versao"], r["caminho"]): r["sha256"] for r in csv.DictReader(f)}


def test_scripts_sao_os_da_2_24():
    """Cada script copiado é o do FF3 2.24 (com LF), e a cópia em versionado/ é a do PC (sha256 da árvore)."""
    arvore = _arvore()
    vistos = []
    for pasta, origem in ORIGEM.items():
        for p in sorted((PASTA / pasta).glob("*.py")):
            txt = FONTE / "ff3_v2_24" / origem / f"{p.name}.txt"
            assert hashlib.sha256(txt.read_bytes()).hexdigest() == arvore[("ff3_v2_24", f"{origem}/{p.name}")], p.name
            if p.name not in ADAPTADOS:
                original = _lf(txt).decode("utf8")
                for antes, depois in LINHAS_TROCADAS.get(p.name, {}).items():
                    assert original.count(antes) == 1
                    original = original.replace(antes, depois)
                assert p.read_text("utf8") == original, f"{pasta}/{p.name} difere do FF3 2.24"
            vistos.append(f"{pasta}/{p.name}")
    esperados = [f"camada/{e}.py" for e in executar.CAMADA] + [f"etapas/{e}.py" for e in executar.ETAPAS] + ["etapas/motor_quantidades.py"]
    assert set(esperados) <= set(vistos)
    assert set(vistos) - set(esperados) == {"camada/comum.py", "etapas/comum.py", "etapas/versao.py"}


def _defs(arvore: ast.Module) -> dict:
    out = {}
    for n in arvore.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out[n.name] = n
    return out


@pytest.mark.parametrize("pasta", ["etapas", "camada"])
def test_comum_so_muda_caminhos(pasta):
    """As funções e classes do comum.py são as do FF3; só mudam _na_variante (grava sempre fora da versão) e Etapa.codigo (a pasta dos módulos), e entra
    _datado (o caminho de pasta datada pela configuração)."""
    antes = _defs(ast.parse(_lf(FONTE / "ff3_v2_24" / ORIGEM[pasta] / "comum.py.txt").decode("utf8")))
    depois = _defs(ast.parse((PASTA / pasta / "comum.py").read_text("utf8")))
    assert set(depois) - set(antes) == {"_datado", "_espelho"} and set(antes) <= set(depois)
    for nome, n in antes.items():
        if nome == "_na_variante":
            continue
        if nome == "Etapa":
            ma = {m.name: ast.dump(m) for m in n.body if isinstance(m, ast.FunctionDef) and m.name != "codigo"}
            md = {m.name: ast.dump(m) for m in depois[nome].body if isinstance(m, ast.FunctionDef) and m.name != "codigo"}
            assert ma == md
            continue
        assert ast.dump(n) == ast.dump(depois[nome]), f"{pasta}/comum.py: {nome} mudou"


# ---------------------------------------------------------------- mundo sintético: a etapa e05 (sucessões) pelo executor

CUR = ["ticker_antigo", "ticker_novo", "ultimo_pregao_antigo", "primeiro_pregao_novo", "k", "prova", "caso_evidencia", "vida_antiga", "vida_nova"]


def _csv(p: Path, cols: list, rows: list) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


def _mundo(tmp_path: Path, declarar_v22: bool = True) -> Path:
    raiz = tmp_path / "raiz"
    versao = raiz / "ff3" / "ff3_v2_24"
    (versao / "insumos" / "restaurados").mkdir(parents=True)
    (raiz / "tg").mkdir()
    saida = raiz / "saida"
    (saida / "dados").mkdir(parents=True)
    pl.DataFrame({"ticker": ["AAAA3", "BBBB3", "CCCC3", "DDDD3", "EEEE3"], "vida_curada": [None] * 5, "instrumento_id": ["i1", "i2", "i3", "i4", "i5"],
                  "primeiro_pregao": [date(2010, 1, 4)] * 5, "ultimo_pregao": [date(2026, 11, 30)] * 5}).write_parquet(saida / "dados" / "instrumentos.parquet")
    v22 = raiz / "ff3" / "ff3_v2_2" / "dados"
    v22.mkdir(parents=True)
    pl.DataFrame({"ticker": ["AAAA3"], "ticker_sucessor": ["BBBB3"], "ultimo_pregao_antigo": [date(2015, 5, 4)], "primeiro_pregao_novo": [date(2015, 5, 5)],
                  "k_juncao": [1.0], "prova": ["documentada_oficial"], "modo_juncao": ["renomeacao"], "fontes_oficiais": ["fato relevante"],
                  "razao_estimada_por_preco": [1.01]}).write_parquet(v22 / "continuidade_v22.parquet")
    f = versao / "fontes"
    _csv(f / "reorganizacoes" / "sucessoes_curadas.csv", CUR, [["CCCC3", "DDDD3", "2019-12-17", "2019-12-18", "1", "documentada_oficial", "CASO_C", "", ""]])
    _csv(f / "saidas_v24" / "sucessoes_curadas_v24.csv", CUR + ["modo"], [["DDDD3", "EEEE3", "2020-01-10", "2020-01-13", "2", "documentada_oficial", "CASO_D", "", "", "conversao"]])
    # a curadoria aplicada da v2.5: a cópia da pasta da versão (a da rodada antiga) e a que a rodada nova gravou na própria saída; vale a da saída
    _csv(f / "recuperacoes_v25" / "aplicar" / "sucessoes_curadas_v25.csv", CUR + ["modo"], [["EEEE3", "AAAA3", "2021-03-01", "2021-03-02", "3", "documentada_oficial", "ANTIGA", "", "", "incorporacao"]])
    _csv(saida / "fontes" / "recuperacoes_v25" / "aplicar" / "sucessoes_curadas_v25.csv", CUR + ["modo"],
         [["EEEE3", "AAAA3", "2021-03-01", "2021-03-02", "4", "documentada_oficial", "NOVA", "", "", "incorporacao"]])
    v22_sha = hashlib.sha256((v22 / "continuidade_v22.parquet").read_bytes()).hexdigest()
    declarados = [["ff3/ff3_v2_24/fontes/", ""]] + ([["ff3/ff3_v2_2/dados/continuidade_v22.parquet", v22_sha]] if declarar_v22 else [])
    _csv(tmp_path / "insumos.csv", ["caminho", "sha256"], declarados)
    cfg = {"raiz": str(raiz), "ff3": "ff3", "versao": "ff3/ff3_v2_24", "insumos": "ff3/ff3_v2_24/insumos", "restaurados": "ff3/ff3_v2_24/insumos/restaurados",
           "projeto": "tg", "saida": "saida", "criterio": "contemporanea", "python": sys.executable,
           "versao_rotulos": {"rotulo": "2.24", "rotulo_anterior": "2.23", "pacote": "ff3_v3_11"}, "insumos_declarados": str(tmp_path / "insumos.csv"),
           "datados": {k: f"ff3/ff3_v2_24/insumos/restaurados/{k.lower()}" for k in ("E08", "E19", "CENSO", "CADASTRO", "DECISOES_RETORNO", "CANDIDATOS")}
           | {"EVIDENCIAS_TG": [], "EVENTOS_B": []}}
    arquivo = tmp_path / "ff3.json"
    arquivo.write_text(json.dumps(cfg), encoding="utf8")
    return arquivo


def test_e05_pela_cadeia(tmp_path):
    c = load(_mundo(tmp_path))
    assert executar.rodar(c, ["e05_sucessoes"]) == 0
    s = pl.read_parquet(c.saida / "dados" / "sucessoes_instrumentos.parquet").sort("ticker_origem")
    assert s["ticker_origem"].to_list() == ["AAAA3", "CCCC3", "DDDD3", "EEEE3"]
    assert s.filter(pl.col("ticker_origem") == "EEEE3")["k"].to_list() == [4.0]  # a curadoria que a rodada gravou, não a da pasta da versão
    assert s.filter(pl.col("ticker_origem") == "AAAA3")["origem"].to_list() == ["v22 (continuidade ticker→ticker)"]
    man = json.loads((c.saida / "manifest.json").read_text("utf8"))["e05_sucessoes"]
    assert man["criterio_evidencia_quantidade"] == "contemporanea"
    assert set(man["codigo"]) == {"comum.py", "versao.py", "e05_sucessoes.py"}
    resumo = json.loads((c.saida / "aberturas" / "e05_sucessoes.json").read_text("utf8"))
    assert resumo["limpa"] and resumo["fora"] == 0
    with open(c.saida / "aberturas" / "e05_sucessoes.csv", encoding="utf8") as f:
        lidos = {Path(r["caminho"]).name for r in csv.DictReader(f)}
    assert {"instrumentos.parquet", "continuidade_v22.parquet", "sucessoes_curadas.csv", "sucessoes_curadas_v24.csv", "sucessoes_curadas_v25.csv"} <= lidos
    assert not (tmp_path / "raiz" / "ff3" / "ff3_v2_24" / ".pipeline.lock").exists()
    assert sorted(p.name for p in (tmp_path / "raiz" / "ff3" / "ff3_v2_24").iterdir()) == ["fontes", "insumos"]  # a pasta da versão só foi lida


def test_vigia_para_insumo_nao_declarado(tmp_path):
    c = load(_mundo(tmp_path, declarar_v22=False))
    assert executar.rodar(c, ["e05_sucessoes"]) != 0
    resumo = json.loads((c.saida / "aberturas" / "e05_sucessoes.json").read_text("utf8"))
    assert resumo["fora"] == 1 and not resumo["limpa"]
    assert not (c.saida / "dados" / "sucessoes_instrumentos.parquet").exists()
    # só registrar: a etapa anda, e o registro diz o que ficou fora
    assert executar.rodar(c, ["e05_sucessoes"], exigir=False) == 0
    resumo = json.loads((c.saida / "aberturas" / "e05_sucessoes.json").read_text("utf8"))
    assert resumo["modo"] == "so_registrar" and resumo["fora"] == 1 and not resumo["limpa"]


def test_conferir_compara_com_a_referencia(tmp_path):
    arquivo = _mundo(tmp_path)
    c = load(arquivo)
    assert executar.rodar(c, ["e05_sucessoes"]) == 0
    ref = tmp_path / "ref"
    ref.mkdir()
    s = pl.read_parquet(c.saida / "dados" / "sucessoes_instrumentos.parquet")
    s.reverse().write_parquet(ref / "sucessoes_instrumentos.parquet")  # outra ordem de linhas: mesmo conteúdo
    s.write_parquet(ref / "instrumentos.parquet")  # outra tabela no lugar: diferente
    cfg = json.loads(arquivo.read_text("utf8")) | {"referencia": {"dados": str(ref)}}
    arquivo.write_text(json.dumps(cfg), encoding="utf8")
    r = executar.conferir(load(arquivo))
    assert r["tabelas"] == {"igual": 1, "igual_12_algarismos": 0, "diferente": 1, "so_no_pacote": 0} and not r["tudo_ok"]
    # float que só difere no último bit conta como igual até 12 algarismos, listado à parte
    assert s["k"].dtype == pl.Float64
    s.with_columns((pl.col("k") * (1 + 5e-16)).alias("k")).write_parquet(ref / "sucessoes_instrumentos.parquet")
    r = executar.conferir(load(arquivo))
    assert r["tabelas"]["igual_12_algarismos"] == 1 and r["iguais_so_ate_12_algarismos"] == ["sucessoes_instrumentos.parquet"]


def test_saida_dentro_da_versao_recusada(tmp_path):
    arquivo = _mundo(tmp_path)
    cfg = json.loads(arquivo.read_text("utf8")) | {"saida": "ff3/ff3_v2_24/saida"}
    arquivo.write_text(json.dumps(cfg), encoding="utf8")
    with pytest.raises(SystemExit, match="só lida"):
        load(arquivo)


def test_insumos_conferidos_pelo_sha256(tmp_path):
    c = load(_mundo(tmp_path))
    r = executar.conferir_insumos(c)
    assert r["aprovado"] and r["ok"] == 2
    pl.DataFrame({"x": [1]}).write_parquet(tmp_path / "raiz" / "ff3" / "ff3_v2_2" / "dados" / "continuidade_v22.parquet")
    r = executar.conferir_insumos(c)
    assert not r["aprovado"] and r["sha256_diferente"] == 1


def test_espelho_troca_o_prefixo(tmp_path):
    arquivo = _mundo(tmp_path)
    espelho = tmp_path / "espelho"
    import shutil
    shutil.copytree(tmp_path / "raiz" / "ff3" / "ff3_v2_2", espelho)
    cfg = json.loads(arquivo.read_text("utf8")) | {"espelhos": {"ff3/ff3_v2_2": str(espelho)}}
    arquivo.write_text(json.dumps(cfg), encoding="utf8")
    c = load(arquivo)
    assert c.caminho("ff3/ff3_v2_2/dados/continuidade_v22.parquet") == espelho / "dados" / "continuidade_v22.parquet"
    assert c.caminho("ff3/ff3_v2_24/fontes") == tmp_path / "raiz" / "ff3" / "ff3_v2_24" / "fontes"
    assert executar.conferir_insumos(c)["aprovado"]


def test_configuracao_da_2_24():
    """A configuração do PC carrega, declara os 18.940 insumos da cadeia (os 18.081 dos manifestos da 2.24, sem eB1/eB3/eB4 e sem o que a própria cadeia
    grava, e as 859 respostas da B3 e o cadastro v1 que o v2_06/v2_07 leem sem registrar no manifesto) e o eB2 lê a COTAHIST com
    o parser deste checkout, que é o mesmo arquivo da 2.24 (sha256 com CRLF igual ao do manifesto)."""
    c = load(ROOT / "config/ff3/v2_24_pacote.json")
    linhas = c.declarados_csv()
    caminhos = [r["caminho"] for r in linhas]
    assert len(caminhos) == len(set(caminhos)) == 18940
    assert not [x for x in caminhos if "/variantes/" in x or "/camada_dados/dados/" in x or x.endswith(".py")]
    with open(FONTE / "cadeia_insumos_v2_24.csv", encoding="utf8", newline="") as f:
        cadeia = list(csv.DictReader(f))
    parser = {r["sha256"] for r in cadeia if r["caminho"].endswith("marketdata/sources/b3/cotahist.py")}
    assert parser == {hashlib.sha256((ROOT / "marketdata/sources/b3/cotahist.py").read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()}
    assert c.caminhos()["constantes"]["MARKETDATA"] == str(ROOT / "marketdata")


def test_espelho_chega_as_pastas_que_o_comum_monta(tmp_path, monkeypatch):
    """Um espelho do projeto (ex.: round3/raw) vale também para as pastas que o comum monta a partir de PROJ (zips da CVM da camada e da COTAHIST do eB2);
    na prova de 13/12/2026, sem isso, a v2_04 não achou os DFP/ITR de 2011-2019 e a conferência não pegou nenhuma abertura fora da declaração."""
    import importlib.util
    arquivo = _mundo(tmp_path)
    espelho = tmp_path / "espelho_round3"
    espelho.mkdir()
    (espelho / "COTAHIST_A2011.ZIP").write_bytes(b"x")
    arquivo.write_text(json.dumps(json.loads(arquivo.read_text("utf8")) | {"espelhos": {"tg/data/research/round3/raw": str(espelho)}}), encoding="utf8")
    c = load(arquivo)
    monkeypatch.setenv("MARKETDATA_FF3_CAMINHOS", json.dumps(c.caminhos()))
    for pasta, nome in (("camada", "CVM_ZIPS"), ("etapas", "COTAHIST_ZIPS")):
        monkeypatch.syspath_prepend(str(PASTA / pasta))
        spec = importlib.util.spec_from_file_location(f"comum_{pasta}", PASTA / pasta / "comum.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        valor = getattr(m, nome)
        assert (espelho in valor) if nome == "CVM_ZIPS" else (espelho / "COTAHIST_A2011.ZIP" in valor), (nome, valor)


def test_declarado_nao_lido_reprova(tmp_path):
    arquivo = _mundo(tmp_path)
    c = load(arquivo)
    assert executar.rodar(c, ["e05_sucessoes"]) == 0
    extra = tmp_path / "raiz" / "ff3" / "nao_lido.csv"
    extra.write_text("x\n", encoding="utf8")
    with open(tmp_path / "insumos.csv", "a", encoding="utf8", newline="") as f:
        f.write("ff3/nao_lido.csv,\n")
    c = load(arquivo)
    assert executar.declarados_nao_lidos(c) == ["ff3/nao_lido.csv"]
