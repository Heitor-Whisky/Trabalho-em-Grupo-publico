"""A cadeia da capitalização da FF3 no pacote (marketdata/ff3): os scripts são os do FF3 2.24, os comum.py só mudam caminhos, e uma etapa real roda pelo
executor num mundo sintético pequeno, com a vigia dos insumos declarados e a gravação fora da pasta da versão."""
import ast
import csv
import re
import hashlib
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import polars as pl
import pytest

from marketdata.ff3 import executar
from marketdata.ff3.config import PASTA, REGRAS, REGRAS_2_24, load

ROOT = Path(__file__).resolve().parents[1]
FONTE = ROOT / "versionado/audits/ff3_fonte_20261213"
ADAPTADOS = {"comum.py", "versao.py"}
TROCAS_V2_05 = json.loads((ROOT / "tests" / "ff3_trocas_v2_05.json").read_text("utf8"))
# as linhas mudadas fora dos adaptados e dos da 2.25: o caminho datado dos candidatos da formação v11.1 vem da configuração (C4: o pacote não escreve pasta datada)
LINHAS_TROCADAS = {"v2_03_pregoes.py": {'CANDIDATOS = __import__("comum").RESTAURADOS_V224 / "data/audits/formacao_v11_1_20261004/candidatos_formacao_v11_1.csv"      # v2.24: restaurado do git':
                                        'CANDIDATOS = __import__("comum").CANDIDATOS      # marketdata: da configuração ("datados"; na 2.24, candidatos_formacao_v11_1.csv restaurado do git)'},
                   # a data ex documentada dos eventos que só o FRE registra (chave "eventos_data_ex"): a função nova e a chamada
                   "v2_05_eventos.py": TROCAS_V2_05}
ORIGEM = {"etapas": "scripts", "camada": "camada_dados/scripts"}
# os scripts com as regras da 2.25: o texto é o do FF3 2.25, com as chaves que faltavam e a correção do recuo do v2_06 (desvios conferidos contra o
# arquivo abaixo, que é a revisão do que mudou em relação ao FF3 2.25). O e04 (igual na 2.24 e na 2.25) entra pela chave TESOURARIA_POSICAO_MAIS_RECENTE (fase E, E5j):
# a posição de tesouraria para leitura deixa a espécie indeterminada
# o motor_quantidades (também igual nas duas) entra pelas chaves EVENTO_DE_CLASSE_UMA_VEZ (fase E, E5ah) e CONVERSAO_PARCIAL_DESFEITA (revisão do PR 144)
DA_2_25 = {"e02_documentos_acoes.py", "v2_06_acoes.py", "e04_capitalizacao.py", "motor_quantidades.py"}
DESVIOS_2_25 = ROOT / "tests" / "ff3_desvios_2_25.diff"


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
            if p.stem == executar.REFERENCIA:               # etapa do pacote, não do FF3
                continue
            txt = FONTE / "ff3_v2_24" / origem / f"{p.name}.txt"
            assert hashlib.sha256(txt.read_bytes()).hexdigest() == arvore[("ff3_v2_24", f"{origem}/{p.name}")], p.name
            if p.name not in ADAPTADOS | DA_2_25:
                original = _lf(txt).decode("utf8")
                for antes, depois in LINHAS_TROCADAS.get(p.name, {}).items():
                    assert original.count(antes) == 1
                    original = original.replace(antes, depois)
                assert p.read_text("utf8") == original, f"{pasta}/{p.name} difere do FF3 2.24"
            vistos.append(f"{pasta}/{p.name}")
    esperados = [f"camada/{e}.py" for e in executar.CAMADA] + [f"etapas/{e}.py" for e in executar.ETAPAS] + ["etapas/motor_quantidades.py"]
    assert set(esperados) <= set(vistos)
    assert set(vistos) - set(esperados) == {"camada/comum.py", "etapas/comum.py", "etapas/versao.py"}


def _desvios_2_25() -> str:
    import difflib
    out = []
    for pasta, origem in ORIGEM.items():
        for nome in sorted(DA_2_25):
            p = PASTA / pasta / nome
            if not p.exists():
                continue
            original = _lf(FONTE / "ff3_v2_25" / origem / f"{nome}.txt").decode("utf8").splitlines(keepends=True)
            out += difflib.unified_diff(original, p.read_text("utf8").splitlines(keepends=True), f"ff3_v2_25/{origem}/{nome}", f"marketdata/ff3/{pasta}/{nome}", n=1)
    return "".join(out)


def test_regras_da_2_25_sao_as_do_ff3():
    """e02 e v2_06 são os scripts do FF3 2.25; o que mudou (chaves das regras sem chave e a correção do recuo) é exatamente tests/ff3_desvios_2_25.diff."""
    arvore = _arvore()
    for pasta, origem in ORIGEM.items():
        for nome in DA_2_25:
            if (PASTA / pasta / nome).exists():                         # o texto da 2.25 em versionado/ é o que o PC copiou (sha256 da árvore)
                assert hashlib.sha256((FONTE / "ff3_v2_25" / origem / f"{nome}.txt").read_bytes()).hexdigest() == arvore[("ff3_v2_25", f"{origem}/{nome}")]
    assert _desvios_2_25() == DESVIOS_2_25.read_text("utf8"), "regere com: python -c \"from tests.test_ff3_pacote import _desvios_2_25 as d; print(d(), end='')\""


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
    assert set(depois) - set(antes) == {"_datado", "_espelho"} | ({"eventos_da_quantidade"} if pasta == "etapas" else set()) and set(antes) <= set(depois)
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
           | {"EVIDENCIAS_TG": [], "EVENTOS_B": []}, "regras": dict(REGRAS_2_24)}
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


def test_a_rodada_grava_o_codigo_e_as_regras_de_cada_etapa(tmp_path):
    from marketdata.live.capitalizacao import codigo_da_ff3
    c = load(_mundo(tmp_path))
    assert executar.rodar(c, ["e05_sucessoes"]) == 0
    tabela, arquivo = c.saida / "dados" / "capitalizacao_documental.parquet", c.saida / "codigo_da_rodada.json"
    assert codigo_da_ff3(tabela) is None  # faltam etapas: a origem da linha-base não é conhecida inteira
    for etapa in executar.NOMES:
        executar.registrar_codigo(c, etapa)
    etapas = codigo_da_ff3(tabela)
    assert set(etapas) == set(executar.NOMES) and etapas["e05_sucessoes"]["regras"] == REGRAS_2_24 and len({e["codigo"] for e in etapas.values()}) == 1
    (c.saida / "dados" / "instrumentos.parquet").unlink()
    assert executar.rodar(c, ["e05_sucessoes"]) != 0
    assert codigo_da_ff3(tabela) is None  # a etapa refeita que falha perde o registro da vez anterior
    arquivo.unlink()
    assert codigo_da_ff3(tabela) is None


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


def test_curados_do_checkout_sao_declarados(tmp_path):
    """O curado que a configuração cita é insumo declarado: a cadeia estrita o lê sem parar, o sha256 fica no registro da rodada (fora do método) e o ``declarar`` não o
    repete. Toda chave da 2.25 que aponta para um CSV curado do checkout está em CURADOS."""
    from marketdata.ff3.config import CURADOS
    arquivo = _mundo(tmp_path, declarar_v22=False)
    v22 = tmp_path / "raiz" / "ff3" / "ff3_v2_2" / "dados" / "continuidade_v22.parquet"
    arquivo.write_text(json.dumps(json.loads(arquivo.read_text("utf8")) | {"conversoes_curadas": str(v22)}), encoding="utf8")   # o arquivo que a etapa abre e o CSV não declara
    c = load(arquivo)
    assert executar.rodar(c, ["e05_sucessoes"]) == 0
    assert json.loads((c.saida / "aberturas" / "e05_sucessoes.json").read_text("utf8"))["limpa"]
    registro = json.loads((c.saida / "codigo_da_rodada.json").read_text("utf8"))
    assert set(registro["curados"]["e05_sucessoes"]) == {"continuidade_v22.parquet"} and "curados" not in registro["etapas"]["e05_sucessoes"]
    with open(executar.declarar(c)["arquivo"], encoding="utf8", newline="") as f:
        assert not [r for r in csv.DictReader(f) if r["caminho"].endswith("continuidade_v22.parquet")]
    v25 = json.loads((ROOT / "config/ff3/v2_25_pacote.json").read_text("utf8"))
    assert {k for k, v in v25.items() if isinstance(v, str) and v.startswith("versionado/") and v.endswith(".csv")} == set(CURADOS)
    assert all(p.is_file() for p in load(ROOT / "config/ff3/v2_25_pacote.json").curados())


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


def test_linhas_que_diferem(tmp_path):
    arquivo = _mundo(tmp_path)
    c = load(arquivo)
    assert executar.rodar(c, ["e05_sucessoes"]) == 0
    ref = tmp_path / "ref"
    ref.mkdir()
    s = pl.read_parquet(c.saida / "dados" / "sucessoes_instrumentos.parquet").sort("ticker_origem")
    s.slice(1).with_columns(pl.when(pl.col("ticker_origem") == "EEEE3").then(9.0).otherwise(pl.col("k")).alias("k")).reverse() \
        .write_parquet(ref / "sucessoes_instrumentos.parquet")      # referência sem AAAA3 e com outro k em EEEE3
    pl.read_parquet(c.saida / "dados" / "instrumentos.parquet").write_parquet(ref / "instrumentos.parquet")
    arquivo.write_text(json.dumps(json.loads(arquivo.read_text("utf8")) | {"referencia": {"dados": str(ref)}}), encoding="utf8")
    c = load(arquivo)
    executar.conferir(c)
    assert executar.conferir_linhas(c) == {"tabelas_diferentes": 1, "linhas_diferentes": 3}
    d = pl.read_parquet(c.saida / "conferencia" / "linhas" / "dados__sucessoes_instrumentos.parquet")
    assert sorted(d.filter(pl.col("lado") == "so_no_pacote")["ticker_origem"].to_list()) == ["AAAA3", "EEEE3"]
    assert d.filter(pl.col("lado") == "so_na_referencia")["k"].to_list() == [9.0]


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


def _modulo(nome, texto, caminho):
    import types
    m = types.ModuleType(nome)
    m.__file__ = str(caminho)
    exec(compile(texto, str(caminho), "exec"), m.__dict__)
    return m


def _series_2_24_e_pacote(tmp_path, monkeypatch, regras):
    """O serie() da camada v2_06 da 2.24 e o do pacote, com o comum do pacote (a configuração do mundo sintético e as regras dadas)."""
    import importlib.util
    c = load(_mundo(tmp_path))
    cam = c.caminhos() | {"regras": regras}
    monkeypatch.setenv("MARKETDATA_FF3_CAMINHOS", json.dumps(cam))
    spec = importlib.util.spec_from_file_location("comum", PASTA / "camada" / "comum.py")
    comum = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "comum", comum)
    spec.loader.exec_module(comum)
    v224 = _modulo("v2_06_acoes_224", _lf(FONTE / "ff3_v2_24/camada_dados/scripts/v2_06_acoes.py.txt").decode("utf8"), FONTE / "v2_06_acoes.py")
    pacote = _modulo("v2_06_acoes_pacote", (PASTA / "camada" / "v2_06_acoes.py").read_text("utf8"), PASTA / "camada" / "v2_06_acoes.py")
    return v224.serie, pacote.serie


def test_camada_um_ato_em_duas_classes_de_pn(tmp_path, monkeypatch):
    """E5ai (011592): na camada, a bonificação registrada na PNA e na PNB com razões iguais a 1% (não idênticas), no mesmo dia ou a até 10 dias, vale uma vez."""
    import polars as pl
    D = date.fromisoformat
    linhas = [("a", "PNA", "2018-12-21", 1.0909091693), ("a", "PNB", "2018-12-21", 1.0909090909), ("a", "ON", "2018-12-21", 1.0909091693),
              ("b", "PNB", "2022-04-22", 1.1), ("b", "PNA", "2022-04-25", 1.0999999), ("c", "PNA", "2018-12-21", 1.1), ("c", "PNB", "2018-12-21", 2.0),
              ("d", "PN", "2018-12-21", 1.1), ("d", "PN", "2018-12-24", 1.1), ("e", "PNA", "2018-12-21", 1.1), ("e", "PNB", "2019-01-21", 1.1)]
    for chave, esperado in ((True, {"a": 1.0909090909, "b": 1.1, "c": 2.2, "d": 1.21, "e": 1.21}), (False, {"a": 1.0909090909 ** 2, "b": 1.21, "c": 2.2, "d": 1.21, "e": 1.21})):
        pasta = tmp_path / str(chave)
        pasta.mkdir()
        _series_2_24_e_pacote(pasta, monkeypatch, dict(REGRAS_2_24) | {"EVENTO_DE_CLASSE_UMA_VEZ": chave})
        pac = _modulo("v2_06_acoes_pacote", (PASTA / "camada" / "v2_06_acoes.py").read_text("utf8"), PASTA / "camada" / "v2_06_acoes.py")
        pac.DADOS = pasta
        pl.DataFrame([(c, k, D(d), r, "ok", "BONIFICACAO", "FRE") for c, k, d, r in linhas], schema=["company_id", "classe", "data_ex", "razao", "status", "label", "fonte"],
                     orient="row").write_parquet(pasta / "eventos.parquet")
        ev = pac.eventos_especie()
        assert ev.columns == ["company_id", "especie", "data_ex", "razao", "label", "fonte"]
        assert {c: ev.filter(pl.col("company_id") == c, pl.col("especie") == "PN")["razao"].product() for c in "abcde"} == pytest.approx(esperado, rel=1e-6)
        assert ev.filter(pl.col("especie") == "ON").height == 1


def test_v2_08_serie_de_referencia_com_os_eventos_do_razao(tmp_path, monkeypatch):
    """Chave SERIE_DE_REFERENCIA_PELO_RAZAO (E5aj): o v2_08 roda o v2_06 e o v2_07 com os eventos do razão, sem regravar a camada; aponta o ITR que muda de escala e o
    evento que a âncora seguinte desfaz. Desligada, não faz nada."""
    import math
    D = date.fromisoformat
    monkeypatch.syspath_prepend(str(PASTA / "camada"))
    pac = None
    for chave in (False, True):
        for nome in ("v2_06_acoes", "v2_07_montar", "v2_08"):
            monkeypatch.delitem(sys.modules, nome, raising=False)
        (tmp_path / str(chave)).mkdir()
        _series_2_24_e_pacote(tmp_path / str(chave), monkeypatch, dict(REGRAS_2_24) | {"SERIE_DE_REFERENCIA_PELO_RAZAO": chave})
        pac = _modulo("v2_08", (PASTA / "camada" / "v2_08_serie_referencia.py").read_text("utf8"), PASTA / "camada" / "v2_08_serie_referencia.py")
        if not chave:
            pac.main()
            assert not pac.REFERENCIA.exists()
    acoes, dados = pac.acoes, pac.comum.DADOS
    pl.DataFrame({"company_id": ["a", "b"], "especie": ["ON", "ON"], "data_ex": [D("2015-01-19"), D("2016-01-04")], "razao": [0.01, 1.1]}).write_parquet(pac.EVENTOS_DO_RAZAO)
    pl.DataFrame([("c", "UNT", D("2018-11-22"), 0.1), ("c", "PN", D("2018-11-23"), 0.1), ("d", "UNT", D("2018-11-22"), 0.5), ("d", "PN", D("2018-11-22"), 0.1)],
                 schema=["company_id", "classe", "data_ex", "razao_composta"], orient="row").write_parquet(pac.COMPOSICAO)
    pl.DataFrame([("b", "ON", D("2016-01-04"), 1.1, "ok", "BONIFICACAO", "FRE")], schema=["company_id", "classe", "data_ex", "razao", "status", "label", "fonte"],
                 orient="row").write_parquet(dados / "eventos.parquet")
    pl.DataFrame({"company_id": ["a"], "ano_mes": ["2015-01"], "mktcap_total": [100.0]}).write_parquet(dados / "mktcap_mensal.parquet")
    esq = {"company_id": pl.String, "data": pl.Date, "especie": pl.String, "emitidas": pl.Float64, "tesouraria": pl.Float64, "fonte": pl.String, "entrega": pl.Date}
    itr = pl.DataFrame([("a", D("2015-03-31"), "ON", 1e3, 0.0, "ITR/DFP", D("2015-05-10"))], schema=esq, orient="row")
    fre = pl.DataFrame([("a", D("2014-06-02"), "ON", 1e7, None, "FRE", D("2014-06-02"))], schema=esq, orient="row")
    monkeypatch.setattr(acoes, "ancoras_itr", lambda: itr)
    monkeypatch.setattr(acoes, "snapshots_fre", lambda: None)
    monkeypatch.setattr(acoes, "ancoras_fre", lambda _s: fre)
    vistos = []

    def v2_06():
        vistos.append(acoes.eventos_especie().sort("company_id").select("company_id", "razao").rows())
        assert (acoes.DADOS / "eventos.parquet").exists() and (acoes.DADOS / "acoes_diarias.parquet").parent != dados
        pl.DataFrame(schema={"data_ex": pl.Date, "razao": pl.Float64, "company_id": pl.String, "especie": pl.String}).write_parquet(acoes.DADOS / "eventos_inferidos.parquet")
        pl.DataFrame({"company_id": ["a", "b", "b"], "especie": ["ON"] * 3, "data": [D("2015-03-31"), D("2016-03-31"), D("2016-06-30")], "fonte": ["ITR/DFP"] * 3,
                      "ancora": [1e5, 1e6, 1.1e6], "projetada": [1e5, 1.1e6, 1.1e6], "dif_log": [0.0, -math.log(1.1), 0.0],
                      "tratamento": ["confere", "defasagem_de_base_ignorada", "confere"]}) \
            .write_parquet(acoes.DADOS / "conferencia_ancoras.parquet")
    monkeypatch.setattr(acoes, "main", v2_06)
    monkeypatch.setattr(pac.montar, "main", lambda: pl.DataFrame({"company_id": ["a"], "ano_mes": ["2015-01"], "data_mes": [D("2015-01-30")], "entidade_acoes": ["a"], "ticker_mais_liquido": ["A3"],
                         "mktcap_total": [1.0], "mktcap_classes_negociadas": [1.0], "mktcap_classes_sem_cotacao_estimado": [0.0], "preco_mais_liquida": [1.0], "ticker_ON": ["A3"],
                         "dias_desde_ultimo_negocio_ON": [0], "mktcap_ON": [1.0]})
                        .write_parquet(pac.montar.DADOS / "mktcap_mensal.parquet"))
    pac.main()
    assert vistos == [[("a", 0.01), ("b", 1.1)]]
    ler = lambda n: pl.read_parquet(pac.REFERENCIA / f"{n}.parquet")
    assert ler("mktcap_mensal")["mktcap_total"].to_list() == [1.0] and pl.read_parquet(dados / "mktcap_mensal.parquet")["mktcap_total"].to_list() == [100.0]
    # 1.000 no ITR contra 10 milhões do FRE: sem o grupamento de 100 para 1, a escala mais próxima é x1000 (1 milhão); com ele, a referência é 100 mil: segue x1000
    assert ler("escala_itr_diferente").height == 0
    assert ler("eventos_desmentidos").select("company_id", "na_camada", "suspeito").rows() == [("b", True, False)]          # a segunda âncora confere: atraso
    conf = ler("conferencia_ancoras").with_columns(pl.when(pl.col("company_id") == "b").then(-math.log(1.1)).otherwise(0.0).alias("dif_log"))
    ev = pl.read_parquet(pac.EVENTOS_DO_RAZAO)
    assert pac.eventos_desmentidos(ev, ev.head(0), conf).select("company_id", "na_camada", "suspeito").rows() == [("b", False, True)]
    # a serie() de verdade: evento errado de 0,5 e três FRE de 1.000 ações (perto da data ex, defasagem ignorada; longe, a série reinicia), e o atraso com reinício
    for ex, qs, esperado in (("2019-07-01", (1000.0, 1000.0, 1000.0), True), ("2019-02-01", (1000.0, 1000.0, 1000.0), True), ("2019-02-01", (1000.0, 1000.0, 500.0), False)):
        ancs = [(D(t), q, "FRE", D(t)) for t, q in zip(("2018-08-01", "2019-08-01", "2020-08-01"), qs)]
        cf = pl.DataFrame(acoes.serie(ancs, [(D(ex), 0.5)], [], D("2010-01-04"), D("2026-11-30"))[1], infer_schema_length=None).with_columns(company_id=pl.lit("z"), especie=pl.lit("ON"))
        ez = pl.DataFrame({"company_id": ["z"], "especie": ["ON"], "data_ex": [D(ex)], "razao": [0.5]})
        assert pac.eventos_desmentidos(ez, ez, cf)["suspeito"].to_list() == [esperado], (ex, qs)
    assert ler("eventos_so_da_unit")["company_id"].to_list() == ["d"] and ler("eventos_inferidos").height == 0
    for ruim in (None, 0.0, -1.0):
        with pytest.raises(SystemExit, match="eventos_especie"):
            pac.conferir_eventos(ev.with_columns(pl.lit(ruim, pl.Float64).alias("razao")))
    assert not (pac.REFERENCIA / "tmp").exists() and "v2_08_serie_referencia" in json.loads((pac.comum.BASE / "manifest.json").read_text("utf8"))
    dif = pac.escala_diferente(itr.with_columns(pl.lit(2e3).alias("emitidas")), fre, pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "data_ex": pl.Date, "razao": pl.Float64}),
                               pl.DataFrame({"company_id": ["a"], "especie": ["ON"], "data_ex": [D("2015-01-19")], "razao": [1e-4]}))
    assert dif.select("camada", "razao").rows() == [("ITR/DFP_milhares", "ITR/DFP")]


def test_v2_08_leva_o_preco_velho_a_base_do_fim_do_mes(tmp_path, monkeypatch):
    """E5ao, 011215 e 021725: grupamento de 10 para 1 depois do último negócio. O preço de antes vai à base de depois, na classe e no valor estimado da espécie sem cotação;
    com negócio na data ex ou depois, ou com o preço vencido (sem valor na classe), nada muda no total."""
    D = date.fromisoformat
    monkeypatch.syspath_prepend(str(PASTA / "camada"))
    _series_2_24_e_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"SERIE_DE_REFERENCIA_PELO_RAZAO": True})
    pac = _modulo("v2_08b", (PASTA / "camada" / "v2_08_serie_referencia.py").read_text("utf8"), PASTA / "camada" / "v2_08_serie_referencia.py")
    ev = pl.DataFrame({"company_id": ["a", "a"], "especie": ["ON", "PN"], "data_ex": [D("2016-06-06")] * 2, "razao": [0.1, 0.1]})

    def linha(cia, dias, valor=100.0):
        return {"company_id": cia, "data_mes": D("2016-06-30"), "entidade_acoes": cia, "ticker_mais_liquido": "A5", "mktcap_total": 150.0, "mktcap_classes_negociadas": 100.0,
                "mktcap_classes_sem_cotacao_estimado": 50.0, "preco_mais_liquida": 1.0, "ticker_ON": None, "dias_desde_ultimo_negocio_ON": None, "mktcap_ON": None,
                "ticker_PNA": "A5", "dias_desde_ultimo_negocio_PNA": dias, "mktcap_PNA": valor}
    m = pl.DataFrame([linha("a", 45), linha("a", 24), linha("a", 0), linha("b", 45)],
                     schema_overrides={"ticker_ON": pl.String, "dias_desde_ultimo_negocio_ON": pl.Int64, "mktcap_ON": pl.Float64})
    r = pac.preco_na_base_do_mes(m, ev)
    assert r["mktcap_total"].to_list() == pytest.approx([1500.0, 150.0, 150.0, 150.0]) and r["preco_ajustado_por_evento"].to_list() == [True, False, False, False]
    assert r.row(0, named=True)["preco_mais_liquida"] == pytest.approx(10.0) and r.row(0, named=True)["mktcap_PNA"] == pytest.approx(1000.0)
    assert r[1:].drop("preco_ajustado_por_evento").equals(m[1:])
    vencida = m[:1].with_columns(ticker_mais_liquido=pl.lit("A3"), mktcap_PNA=pl.lit(None, pl.Float64))
    assert pac.preco_na_base_do_mes(vencida, ev)["mktcap_total"].to_list() == [150.0]


def test_v2_08_roda_entre_o_e02_e_o_e04():
    i = executar.NOMES.index
    assert i("e02_documentos_acoes") + 1 == i(executar.REFERENCIA) < i("e04_capitalizacao") and executar.script("camada", executar.REFERENCIA).is_file()


def _caso(rnd):
    """Uma companhia/espécie sintética: âncoras positivas (ITR/DFP, FRE, B3) que conferem, erram por escala, por evento ou mudam de nível; eventos,
    aumentos e saltos de preço."""
    from datetime import timedelta
    t0, t1 = date(2011, 1, 3), date(2026, 11, 30)
    dia = lambda: t0 + timedelta(days=rnd.randrange(0, (t1 - t0).days))
    evs = sorted((dia(), rnd.choice([2.0, 0.5, 10.0, 0.1, 1.25, 3.0])) for _ in range(rnd.randrange(0, 4)))
    incs = sorted((dia(), rnd.choice([1e6, 5e7, 2e6, 3e8])) for _ in range(rnd.randrange(0, 3)))
    ancs, q = [], 1e8 * rnd.choice([1, 3, 7.5])
    for d in sorted({dia() for _ in range(rnd.randrange(1, 9))}):
        f = rnd.choice(["ITR/DFP", "ITR/DFP", "FRE", "ITR/DFP_milhares"])
        fator = 1.0
        for de, r in evs:
            if de <= d:
                fator *= r
        x = q * fator * rnd.choice([1, 1, 1, 1, 1000, 0.001, 10, 1.5, 2.0, 0.5, 1.003, 1 / 3])
        if rnd.random() < 0.2:
            q = q * rnd.choice([1.4, 0.7])
        ancs.append((d, x, f, d + timedelta(days=45) if f.startswith("ITR") else d))
    if rnd.random() < 0.5:
        ancs.append((t1 + timedelta(days=1), ancs[-1][1] * rnd.choice([1, 2.0, 1000]), "B3_atual", None))
    barras = sorted((dia(), rnd.choice([0.0, 0.01, -0.02, 0.69, -0.69, 2.3])) for _ in range(rnd.randrange(0, 30)))
    return ancs, evs, incs, t0, t1, barras


def test_v2_06_com_as_regras_desligadas_e_a_da_2_24(tmp_path, monkeypatch):
    """Com todas as regras desligadas, o serie() do pacote (texto da 2.25 com as chaves) dá os mesmos passos, conferência e eventos inferidos que o da 2.24,
    em 3.000 casos sintéticos (as âncoras zero não chegam ao serie() com ZERO_E_PASSO desligada, como na 2.24)."""
    import random
    s224, spac = _series_2_24_e_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))
    rnd = random.Random(20261213)
    tratamentos = set()
    for _ in range(3000):
        ancs, evs, incs, t0, t1, barras = _caso(rnd)
        a = s224([x[:3] for x in ancs], evs, incs, t0, t1, barras)
        b = spac(ancs, evs, incs, t0, t1, barras, [(ancs[0][0], 1e9)], frozenset())
        assert a == b, ancs
        tratamentos |= {c_["tratamento"] for c_ in a[1]}
    assert {"confere", "itr_em_milhares_corrigido", "mudanca_de_capital_nao_datada", "escala_suspeita_ignorada", "ancora_isolada_ignorada"} <= tratamentos


def test_v2_06_regras_ligadas_mudam_a_serie(tmp_path, monkeypatch):
    """Ligadas, as regras da 2.25 aparecem: âncora zero é passo para zero e o capital em reais no lugar da quantidade é ignorado."""
    from datetime import timedelta
    regras = dict(REGRAS_2_24) | {"ZERO_E_PASSO": True, "CAPITAL_EM_REAIS_IGNORADO": True, "ZERO_REGRA": "atual"}
    _, spac = _series_2_24_e_pacote(tmp_path, monkeypatch, regras)
    t0, t1 = date(2011, 1, 3), date(2026, 11, 30)
    d = [date(2015, 3, 31) + timedelta(days=90 * i) for i in range(5)]
    passos, conf, _ = spac([(d[0], 1e8, "ITR/DFP", d[0]), (d[1], 0.0, "ITR/DFP", d[1]), (d[2], 0.0, "ITR/DFP", d[2])], [], [], t0, t1, [], [], frozenset())
    assert passos[-1][1] == 0.0 and "zero_documentado" in {c_["tratamento"] for c_ in conf}
    ancs = [(d[0], 1e8, "ITR/DFP", d[0]), (d[1], 5e9, "ITR/DFP", d[1])]          # o capital de R$ 5 bilhões do FRE no campo de quantidade
    passos, conf, _ = spac(ancs, [], [], t0, t1, [], [(d[0], 5e9)], frozenset())
    assert "capital_em_reais_ignorado" in {c_["tratamento"] for c_ in conf} and all(q == 1e8 for _, q in passos if _ >= d[0])
    _, spac_224 = _series_2_24_e_pacote(tmp_path / "b", monkeypatch, dict(REGRAS_2_24))
    assert spac_224(ancs, [], [], t0, t1, [], [(d[0], 5e9)], frozenset())[0][-1][1] == 5e9      # desligada: mudança de capital não datada, como na 2.24


def test_declarar_lista_o_que_a_rodada_leu(tmp_path):
    c = load(_mundo(tmp_path))
    assert executar.rodar(c, ["e05_sucessoes"]) == 0
    r = executar.declarar(c)
    with open(r["arquivo"], encoding="utf8", newline="") as f:
        linhas = list(csv.DictReader(f))
    caminhos = [x["caminho"] for x in linhas]
    assert "ff3/ff3_v2_2/dados/continuidade_v22.parquet" in caminhos and "ff3/ff3_v2_24/fontes/reorganizacoes/sucessoes_curadas.csv" in caminhos
    assert not [x for x in caminhos if x.startswith("saida/")]       # o que a própria rodada gravou não é insumo
    v22 = tmp_path / "raiz" / "ff3" / "ff3_v2_2" / "dados" / "continuidade_v22.parquet"
    assert {x["sha256"] for x in linhas if x["caminho"].endswith("continuidade_v22.parquet")} == {hashlib.sha256(v22.read_bytes()).hexdigest()}


def test_configuracoes_das_regras(tmp_path):
    """A 2.24 desliga todas as regras; a 2.25 liga as decididas em 07/12/2026 (POTENCIA_BRUTA e RAD_NA_PRINCIPAL ficam desligadas, ZERO_REGRA "i"). Uma
    configuração sem alguma chave, com chave a mais ou com VERSOES_RAD sem a pasta dos trechos é recusada."""
    assert load(ROOT / "config/ff3/v2_24_pacote.json").dados["regras"] == REGRAS_2_24
    r25 = load(ROOT / "config/ff3/v2_25_pacote.json").dados["regras"]
    assert {k for k, v in r25.items() if v is False} == {"REGRA_A_POTENCIA_BRUTA", "RAD_NA_PRINCIPAL"} and r25["ZERO_REGRA"] == "i"
    base = json.loads((ROOT / "config/ff3/v2_25_pacote.json").read_text("utf8"))
    for ruim in ({"regras": {k: v for k, v in base["regras"].items() if k != "ZERO_E_PASSO"}}, {"regras": base["regras"] | {"NOVA": True}},
                 {"regras": base["regras"] | {"ZERO_E_PASSO": 1}}, {"rad_versoes": ""}, {"regras": base["regras"] | {"FRE_TODA_HISTORIA": False}},
                 {"regras": base["regras"] | {"ZERO_E_PASSO": False, "REINICIO_COM_TESTES": False}},     # PORTAO sem FRE_TODA; ZERO_REGRA "i" sem zero
                 {"regras": base["regras"] | {"VERSOES_RAD": False, "RAD_NA_PRINCIPAL": False}}):     # tesouraria do RAD sem as versões do RAD
        arq = tmp_path / "ruim.json"
        arq.write_text(json.dumps(base | ruim), encoding="utf8")
        with pytest.raises(SystemExit):
            load(arq)
    assert set(REGRAS) == set(r25)


def test_e02_triagem_com_as_regras_desligadas_e_a_da_2_24(tmp_path, monkeypatch):
    """Com as regras desligadas, a triagem do e02 do pacote (texto da 2.25 com as chaves) dá o mesmo que a da 2.24, em companhias sintéticas com FREs de
    aprovação antes e depois do documento seguinte, eventos e erros de escala (sonda da revisão independente de 13/12/2026)."""
    import importlib.util
    import random
    from datetime import timedelta
    c = load(_mundo(tmp_path))
    monkeypatch.setenv("MARKETDATA_FF3_CAMINHOS", json.dumps(c.caminhos() | {"regras": dict(REGRAS_2_24)}))
    monkeypatch.syspath_prepend(str(PASTA / "etapas"))
    spec = importlib.util.spec_from_file_location("comum", PASTA / "etapas" / "comum.py")
    comum = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "comum", comum)
    spec.loader.exec_module(comum)
    ref = _modulo("e02_224", _lf(FONTE / "ff3_v2_24/scripts/e02_documentos_acoes.py.txt").decode("utf8"), PASTA / "etapas" / "e02_224.py")
    pac = _modulo("e02_pacote", (PASTA / "etapas" / "e02_documentos_acoes.py").read_text("utf8"), PASTA / "etapas" / "e02_documentos_acoes.py")
    rnd = random.Random(7)
    t0 = date(2011, 1, 3)
    linhas = descartadas = 0
    for _ in range(4):
        rows, evs = [], []
        for ci in range(120):
            for esp in ("ON", "PN"):
                q, d = 1e8 * rnd.choice([1, 3, 7.5]), t0 + timedelta(days=rnd.randrange(0, 400))
                for k in range(rnd.randrange(1, 14)):
                    d = d + timedelta(days=rnd.randrange(1, 200))
                    if rnd.random() < 0.15:
                        r = rnd.choice([2.0, 0.5, 10.0, 0.1, 50.0])
                        evs.append((f"C{ci:04d}", esp, d - timedelta(days=rnd.randrange(1, 30)), r))
                        q *= r
                    tipo = rnd.choice(["ITR", "DFP", "FRE", "FRE"])
                    x = q * rnd.choice([1, 1, 1, 1, 1, 1000, 0.001, 10, 60, 1 / 60, 6, 1 / 6, 1.5, 2.0, 0.5, 0])
                    if rnd.random() < 0.2:
                        q *= rnd.choice([1.4, 0.7, 3])
                    ap = d - timedelta(days=rnd.randrange(-200, 200)) if tipo == "FRE" and rnd.random() < 0.8 else None
                    rows.append((f"C{ci:04d}", esp, f"{ci}{esp}{k}", rnd.choice([1, 1, 2]), tipo, d, d + timedelta(days=rnd.choice([0, 30, 45])), x, ap))
        emit = pl.DataFrame(rows, schema={"company_id": pl.String, "especie": pl.String, "doc_id": pl.String, "versao": pl.Int64, "tipo_doc": pl.String,
                                          "data_ref_efetiva": pl.Date, "data_pub": pl.Date, "emitidas": pl.Float64, "data_autorizacao_17_1": pl.Date}, orient="row")
        emit = emit.with_columns(pl.col("data_ref_efetiva").alias("data_ref")).sort(*pac.ORDEM_DOCS)
        ev = pl.DataFrame(evs, schema={"company_id": pl.String, "especie": pl.String, "data_ex": pl.Date, "razao": pl.Float64}, orient="row").sort(
            "company_id", "especie", "data_ex")
        a, b = ref.triagem(emit, ev).sort(*pac.ORDEM_DOCS), pac.triagem(emit, ev).sort(*pac.ORDEM_DOCS)
        assert a.equals(b, null_equal=True)
        linhas += a.height
        descartadas += int(a["descartado_por_inconsistencia"].sum())
    assert linhas > 5000 and descartadas > 100


def test_e02_le_a_composicao_do_formato_pequeno_do_rad(tmp_path, monkeypatch):
    """Fechamento da coleta do RAD (14/12/2026): o ITR do formato pequeno (<cvm>ITR<dd-mm-aaaa>vN.xml, XML inteiro guardado como trecho) tem o quadro
    <ComposicaoCapital> (com o nó CaptalIntegralizado, grafado assim pela CVM) e passa a ser lido como o trecho literal; outro nome de arquivo não muda."""
    import importlib.util
    c = load(_mundo(tmp_path))
    monkeypatch.setenv("MARKETDATA_FF3_CAMINHOS", json.dumps(c.caminhos() | {"regras": dict(REGRAS_2_24)}))
    monkeypatch.syspath_prepend(str(PASTA / "etapas"))
    spec = importlib.util.spec_from_file_location("comum", PASTA / "etapas" / "comum.py")
    comum = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "comum", comum)
    spec.loader.exec_module(comum)
    pac = _modulo("e02_pacote", (PASTA / "etapas" / "e02_documentos_acoes.py").read_text("utf8"), PASTA / "etapas" / "e02_documentos_acoes.py")
    xml = (b"<Documento><ComposicaoCapital><CaptalIntegralizado><Ordinarias>2846929</Ordinarias><Preferenciais>2375293</Preferenciais>"
           b"</CaptalIntegralizado><Tesouraria><Ordinarias>0</Ordinarias><Preferenciais>12</Preferenciais></Tesouraria></ComposicaoCapital></Documento>")
    x = pac._capital_de_xml([("001570ITR30-09-2023v1.xml", xml)])
    assert x["QuantidadeAcaoOrdinariaCapitalIntegralizado"] == 2846929 and x["QuantidadeAcaoPreferencialCapitalIntegralizado"] == 2375293
    assert x["QuantidadeAcaoPreferencialTesouraria"] == 12
    assert pac._capital_de_xml([("ComposicaoCapital_trecho.xml", xml)]) == x
    assert "QuantidadeAcaoOrdinariaCapitalIntegralizado" not in pac._capital_de_xml([("outro_arquivo.xml", xml)])


def test_lista_dos_sem_quadro_tem_causa_para_cada_documento():
    """A lista curada do fechamento da coleta do RAD: um documento por linha, cada um com causa de um tipo conhecido."""
    p = ROOT / "versionado" / "insumos" / "ff3" / "rad_conferencia" / "sem_quadro_conferidos.csv"
    d = pl.read_csv(p, infer_schema_length=0)
    assert d["id_rad"].n_unique() == d.height and d["causa"].null_count() == 0
    tipos = {"so_capital_autorizado", "so_capital_autorizado_zerado", "so_distribuicao_do_capital", "sem_quadro", "documento_quebrado_no_rad"}
    assert set(d["causa"].str.split(":").list.first().to_list()) <= tipos


def test_versoes_rad_fecham_com_a_conferencia_curada(tmp_path, monkeypatch):
    """Fechamento da coleta do RAD: a lista confere com conferencia_coleta.json; o FRE com quadro entra, o sem quadro e o quebrado no RAD (conferidos à mão
    em sem_quadro_conferidos.csv) ficam fora com a causa, e um documento sem trecho que não está na lista curada para a rodada."""
    import importlib.util
    import types
    mundo = _mundo(tmp_path)
    cfg = json.loads(mundo.read_text("utf8"))
    rad, conf_dir = tmp_path / "rad", tmp_path / "conf"
    cfg["regras"] = dict(REGRAS_2_24) | {"VERSOES_RAD": True}
    cfg["rad_versoes"], cfg["rad_conferencia"] = str(rad), str(conf_dir)
    mundo.write_text(json.dumps(cfg), encoding="utf8")
    c = load(mundo)
    lista_dir = c.caminho(cfg["versao"]) / "fontes" / "recuperacoes_v225" / "rad_versoes"
    lista_dir.mkdir(parents=True)
    cab = ["id_rad", "company_id", "tipo_doc", "ano_fre", "versao", "versao_maxima", "data_entrega", "data_referencia"]
    linhas = [["1", "C1", "FRE", "2015", "2", "2", "2015-05-30", "2015-01-01"], ["2", "C1", "FRE", "2016", "1", "1", "2016-05-30", "2016-01-01"],
              ["3", "C2", "FRE", "2023", "12", "17", "2023-07-21", "2023-03-31"], ["4", "C1", "FRE", "2019", "1", "1", "2019-05-30", "2019-01-01"],
              ["5", "C3", "FRE", "2017", "1", "1", "2017-06-01", "2017-01-01"], ["6", "C4", "FRE", "2018", "1", "1", "2018-06-01", "2018-01-01"],
              ["7", "C5", "FRE", "2020", "1", "1", "2020-06-01", "2020-01-01"], ["8", "C6", "FRE", "2020", "1", "1", "2020-06-01", "2020-01-01"],
              ["9", "C7", "FRE", "2020", "1", "1", "2020-06-01", "2020-01-01"]]
    _csv(lista_dir / "lista.csv", cab, linhas)
    quadro = (b"<CapitalSocial><CodigoTipoCapital>3</CodigoTipoCapital><DataAutorizacaoCapital>2015-04-01</DataAutorizacaoCapital>"
              b"<QuantidadeAcoesOrdinarias>1.000</QuantidadeAcoesOrdinarias><QuantidadeAcoesPreferenciais>2.000</QuantidadeAcoesPreferenciais>"
              b"<ValorCapitalSocial>10</ValorCapitalSocial></CapitalSocial>")
    so_autorizado = quadro.replace(b"<CodigoTipoCapital>3<", b"<CodigoTipoCapital>4<")
    tre = []
    pn_zero = so_autorizado.replace(b">2.000<", b">0<")
    for i, b in (("1", quadro), ("2", so_autorizado), ("4", so_autorizado), ("5", so_autorizado), ("6", pn_zero), ("7", so_autorizado), ("8", so_autorizado), ("9", so_autorizado)):
        (rad / "trechos" / i).mkdir(parents=True)
        (rad / "trechos" / i / "x__CapitalSocial.xml").write_bytes(b)
        tre.append([i, "True", "True", "", json.dumps({"x__CapitalSocial.xml": hashlib.sha256(b).hexdigest()}), "ok"])
    _csv(rad / "trechos.csv", ["id_rad", "versao_confere", "bytes_identicos", "erro", "trechos_sha256", "conferencia"], tre)
    conf_dir.mkdir()
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    (conf_dir / "conferencia_coleta.json").write_text(json.dumps({"lista_sha256": sha(lista_dir / "lista.csv"), "lista_linhas": 9,
                                                                  "trechos_csv_sha256": sha(rad / "trechos.csv")}), encoding="utf8")
    sq = ["id_rad", "causa"]
    D = date.fromisoformat
    comp = [["C3", D("2017-03-01"), "1000", "9999", "ITR", D("2016-12-31"), 1], ["C3", D("2017-04-01"), "7", "2000", "ITR", D("2017-03-31"), 1],  # A1: ON e PN em documentos diferentes
            ["C4", D("2018-03-01"), "1000", "2000", "ITR", D("2017-12-31"), 1],                                                        # A1: PN zero no FRE, 2.000 no vizinho
            ["C5", D("2019-12-01"), "1000", "2000", "ITR", D("2019-09-30"), 1], ["C5", D("2020-03-01"), "1100", "2000", "ITR", D("2019-12-31"), 1],
            ["C5", D("2021-01-15"), "1000", "2000", "ITR", D("2020-09-30"), 1],         # Q1: o anterior tem contrário no meio; vale o posterior, limpo (A2: posterior)
            ["C6", D("2019-12-01"), "1000", "2000", "ITR", D("2019-09-30"), 1], ["C6", D("2020-03-01"), "1100", "2000", "ITR", D("2019-12-31"), 1],  # Q1: só o contrário
            ["C7", D("2019-12-01"), "1000", "2000", "ITR", D("2019-09-30"), 1], ["C7", D("2020-03-01"), "1", "2", "ITR", D("2019-12-31"), 1]]  # N1: o do meio em milhares
    curados = [[i, "so_capital_autorizado: teto"] for i in ("5", "6", "7", "8", "9")]

    def rodar(curados):
        _csv(conf_dir / "sem_quadro_conferidos.csv", sq, curados)
        monkeypatch.setenv("MARKETDATA_FF3_CAMINHOS", json.dumps(c.caminhos()))
        monkeypatch.syspath_prepend(str(PASTA / "etapas"))
        spec = importlib.util.spec_from_file_location("comum", PASTA / "etapas" / "comum.py")
        comum = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, "comum", comum)
        spec.loader.exec_module(comum)
        comum.LOGS.mkdir(parents=True, exist_ok=True)
        pac = _modulo("e02_pacote", (PASTA / "etapas" / "e02_documentos_acoes.py").read_text("utf8"), PASTA / "etapas" / "e02_documentos_acoes.py")
        v2 = {"fre_capital": pl.DataFrame(schema={"company_id": pl.String, "Tipo_Capital": pl.String, "data_entrega": pl.String,
                                                  "Quantidade_Acoes_Ordinarias": pl.String, "Quantidade_Acoes_Preferenciais": pl.String}),
              "cvm_composicao": pl.DataFrame(comp, schema={"company_id": pl.String, "data_entrega": pl.Date, "QT_ACAO_ORDIN_CAP_INTEGR": pl.String,
                                                           "QT_ACAO_PREF_CAP_INTEGR": pl.String, "doc": pl.String, "data_ref": pl.Date, "versao": pl.Int64}, orient="row")}
        fre_rad, itr_rad, _, _ = pac._versoes_rad(types.SimpleNamespace(ler_bytes=lambda p: Path(p).read_bytes(), ler_v2=lambda n: v2[n]))
        # vizinhos: os documentos que a cadeia usa (o FRE do RAD com quadro e os ITR de comp)
        itr_docs = pl.DataFrame([{"company_id": c_, "tipo_doc": tipo, "doc_id": f"{c_}-{ref}", "versao": ver, "data_pub": d_, "especie": e_, "emitidas": float(q_)}
                                 for c_, d_, on_, pn_, tipo, ref, ver in comp for e_, q_ in (("ON", on_), ("PN", pn_))])
        conf = pac._confirmar_autorizados(fre_rad, itr_docs)
        return pl.concat([fre_rad, conf]), itr_rad, pac._RAD_CACHE["r"][2]

    with pytest.raises(SystemExit, match="sem trecho conferido"):
        rodar([["2", "so_capital_autorizado: teto"]])
    with pytest.raises(SystemExit, match="sem quadro"):        # só autorizado e não conferido à mão: a rodada para
        rodar([["2", "so_capital_autorizado: teto"], ["3", "documento_quebrado_no_rad: página com erro"]])
    # conferidos à mão: o de 2016 é confirmado pelo FRE de 2015 (mesma quantidade, 366 dias); o de 2019 não tem documento a 400 dias e fica fora
    fre, _itr, reg = rodar([["2", "so_capital_autorizado: teto"], ["3", "documento_quebrado_no_rad: página com erro"], ["4", "so_capital_autorizado: teto"]] + curados)
    assert set(fre["doc_id"]) == {"1", "2", "7", "9"} and fre.filter(pl.col("doc_id") == "2")["tipo_capital"].to_list() == ["Capital Autorizado (confirmado)"] * 2
    decisao = {r["id_rad"]: r for r in reg.iter_rows(named=True)}
    assert decisao["1"]["decisao"] == "incluido" and decisao["3"]["decisao"].startswith("documento_quebrado_no_rad")
    # A2: quem confirmou, quando e com que quantidade; o FRE de 2015 do RAD é anterior
    d2 = decisao["2"]
    assert d2["decisao"].startswith("incluido: capital autorizado confirmado") and d2["confirmado_por"] == "FRE 1 v2"
    assert (d2["confirmacao_data"], d2["confirmacao_ON"], d2["confirmacao_PN"], d2["confirmacao_posterior"]) == (D("2015-05-30"), 1000.0, 2000.0, False)
    for i in ("4", "5", "6"):       # 4 sem vizinho; 5 com ON e PN em documentos diferentes; 6 com PN zero contra 2.000
        assert decisao[i]["decisao"].startswith("so_capital_autorizado_nao_confirmado"), i
    d7 = decisao["7"]               # Q1 + A2: o confirmador anterior tem contrário no meio; vale o posterior
    assert d7["decisao"].startswith("incluido") and d7["confirmacao_data"] == D("2021-01-15") and d7["confirmacao_posterior"] is True
    d8 = decisao["8"]               # Q1: só o confirmador com contrário no meio: fica fora, com a causa e o confirmador barrado
    assert d8["decisao"].startswith("so_capital_autorizado_documento_contrario_no_meio") and d8["confirmacao_data"] == D("2019-12-01")
    d9 = decisao["9"]               # N1: o documento do meio é o mesmo número em milhares: não barra
    assert d9["decisao"].startswith("incluido") and d9["confirmacao_data"] == D("2019-12-01") and d9["confirmacao_posterior"] is False


def _e02_pacote(tmp_path, monkeypatch, regras):
    """O e02 do pacote com o comum do mundo sintético e as regras dadas."""
    import importlib.util
    c = load(_mundo(tmp_path))
    monkeypatch.setenv("MARKETDATA_FF3_CAMINHOS", json.dumps(c.caminhos() | {"regras": regras}))
    monkeypatch.syspath_prepend(str(PASTA / "etapas"))
    spec = importlib.util.spec_from_file_location("comum", PASTA / "etapas" / "comum.py")
    comum = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "comum", comum)
    spec.loader.exec_module(comum)
    return _modulo("e02_pacote", (PASTA / "etapas" / "e02_documentos_acoes.py").read_text("utf8"), PASTA / "etapas" / "e02_documentos_acoes.py")


def test_classes_das_versoes_do_rad(tmp_path, monkeypatch):
    """Chave CLASSES_DAS_VERSOES_DO_RAD (002437 10/2026): a divisão da PN em classes sai do quadro escolhido do FRE do RAD, nos dois formatos, e completa os dados abertos;
    fica fora, com a causa, o que não fecha com o total, o quadro provado errado, o documento de letras trocadas e a segunda versão do dia."""
    m = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))
    D = date.fromisoformat
    antigo = (b"<CapitalSocial><CodigoTipoCapital>3</CodigoTipoCapital><DataAutorizacaoCapital>2010-04-30T00:00:00</DataAutorizacaoCapital><QuantidadeAcoesOrdinarias>905000000"
              b"</QuantidadeAcoesOrdinarias><QuantidadeAcoesPreferenciais>227333563</QuantidadeAcoesPreferenciais><CapitaisSocialPorClasse><X><CodigoClasseAprf>1</CodigoClasseAprf>"
              b"<QuantidadeAcoes>146920</QuantidadeAcoes></X><X><CodigoClasseAprf>2</CodigoClasseAprf><QuantidadeAcoes>227186643</QuantidadeAcoes></X><X><CodigoClasseAprf>115"
              b"</CodigoClasseAprf><QuantidadeAcoes>905000000</QuantidadeAcoes></X></CapitaisSocialPorClasse></CapitalSocial>")
    c = m._capital_fre_trecho([("CapitalSocial.xml", antigo)])
    assert c["classes"] == {"PNA": 146920.0, "PNB": 227186643.0} and sum(c["classes"].values()) == c["PN"]
    reg = lambda tipo, on, pn, cls: (f"<TipoCapital>{tipo}</TipoCapital><DataAutorizacao>20/10/2026</DataAutorizacao><QtdAcoesOrdinarias>{on}</QtdAcoesOrdinarias><QtdAcoesPreferenciais>{pn}"
                                     "</QtdAcoesPreferenciais>" + "".join(f"<CapitalSocialClasseAcoes><ClasseAcaoPreferencial>{k}</ClasseAcaoPreferencial><QtdAcao>{q}</QtdAcao></CapitalSocialClasseAcoes>"
                                                                          for k, q in cls))
    novo = "<InformacoesCapitalSocial>" + reg("Capital Emitido", "1", "7", [(1, "7")]) + reg("Capital Integralizado", "2.476.889.187", "319.660.075", [(3, "319.660.074"), (19, "1")]) \
        + "</InformacoesCapitalSocial>"
    c = m._capital_fre_trecho([("InformacoesCapitalSocial_1", novo.encode())])
    assert c["classes"] == {"PNC": 319660074.0, "PNS": 1.0} and c["PN"] == 319660075.0
    assert c["quadros"] == [(319660075.0, {"PNC": 319660074.0, "PNS": 1.0}), (7.0, {"PNA": 7.0})]
    # leitura curada: o quadro cuja soma é o total certo; sem nenhum, o escolhido contra o total certo
    assert m.quadro_das_classes(c["quadros"]) == c["quadros"][0] and m.quadro_das_classes(c["quadros"], 7.0) == c["quadros"][1]
    assert m.quadro_das_classes(c["quadros"], 50.0) == (50.0, c["quadros"][0][1])
    abertos = [("E", "156737", 5, D("2026-05-06"), 300.0, {"PNA": 100.0, "PNB": 200.0}), ("T", "1", 1, D("2020-01-01"), 120.0, {"PNA": 50.0, "PNB": 70.0}),
               ("T", "2", 1, D("2020-02-01"), 9000.0, {"PNA": 50.0}), ("T", "3", 1, D("2020-03-01"), 120.0, {"PNA": 50.0, "PNB": 70.0}), ("U", "4", 1, D("2020-03-01"), 9.0, {"PNA": 5.0})]
    rad = [("E", "161886", 17, D("2026-10-28"), 300.0, {"PNC": 299.0, "PNS": 1.0}), ("E", "156737", 5, D("2026-05-06"), 300.0, {"PNA": 100.0, "PNB": 200.0}),
           ("E", "7", 6, D("2026-05-06"), 10.0, {"PNC": 10.0}), ("E", "8", 16, D("2026-10-28"), 300.0, {"PNC": 300.0}), ("E", "9", 9, D("2026-07-01"), 300.0, {"PNC": 150.0}),
           ("E", "10", 10, D("2026-07-02"), 300.0, {}), ("E", "11", 11, D("2026-07-03"), 5.0, {"PNC": 5.0}), ("E", "14", 12, D("2026-07-04"), 50.0, {"PNC": 5.0}),
           ("T", "12", 2, D("2020-06-01"), 120.0, {"PNA": 70.0, "PNB": 50.0}), ("T", "13", 3, D("2020-07-01"), 120.0, {"PNA": 50.0, "PNB": 70.0}),
           ("V", "15", 1, D("2020-07-01"), 3.0, {"PNA": 1.0, "PNB": 2.0})]
    ac, r, saem = m.classes_das_versoes_do_rad(abertos, rad, {("E", "11"), ("T", "3")}, {("E", "14")})
    assert saem == {("T", "2"), ("T", "3")} and [x for x in ac if x[0] == "E"] == [("E", "161886", 17, D("2026-10-28"), "PNC", 299.0), ("E", "161886", 17, D("2026-10-28"), "PNS", 1.0)]
    assert {x[1]: x[5] for x in r if x[4] == "rad"} == {
        "161886": "incluido", "156737": "ja_nos_dados_abertos", "7": "outra_versao_do_mesmo_dia", "8": "outra_versao_do_mesmo_dia", "9": "soma_das_classes_difere_do_total",
        "10": "quadro_sem_classes", "11": "quadro_provado_errado", "14": "quadro_provado_errado", "12": "incluido", "13": "incluido", "15": "incluido"}      # 15: classes só no RAD
    assert {x[1]: x[5] for x in r if x[4] == "dados_abertos"} == {"156737": "incluido", "1": "incluido", "2": "soma_das_classes_difere_do_total", "3": "quadro_provado_errado"}   # 4: uma classe só
    # letras trocadas: decide a maioria do que já foi entregue, também contra os dados abertos; a troca de letra de verdade, o empate e as classes de mesma quantidade não saem
    lt = m.documentos_de_letra_trocada
    ab = lambda doc, a, b: [("X", doc, int(doc), "PNA", a), ("X", doc, int(doc), "PNB", b)]
    assert lt(ab("1", 5.0, 9.0) + ab("2", 5.0, 9.0) + ab("3", 9.0, 5.0)) == {("X", "3")} and lt(ab("1", 5.0, 9.0) + ab("3", 9.0, 5.0)) == set()
    assert lt(ab("1", 9.0, 5.0) + ab("2", 5.0, 9.0) + ab("3", 5.0, 9.0)) == set()          # no dia da primeira, nada a desmentia
    assert lt([("X", "1", 1, "PND", 7.0), ("X", "2", 2, "PND", 7.0), ("X", "3", 3, "PNA", 7.0)]) == set() and lt(ab("1", 8.0, 8.0) + ab("2", 8.0, 8.0)) == set()
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8"))["regras"] for v in ("25", "24"))
    assert v25["CLASSES_DAS_VERSOES_DO_RAD"] is True and v24["CLASSES_DAS_VERSOES_DO_RAD"] is False


def test_classes_do_capital_emitido(tmp_path, monkeypatch):
    """Chave CLASSES_DO_CAPITAL_EMITIDO (004782): um quadro só por documento, nunca o autorizado; vale a autorização mais recente e, na mesma data, o integralizado; sem
    classe com quantidade, cede ao seguinte; só no autorizado, sai."""
    m = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))
    cap = pl.DataFrame([("A", "1", "10", "Capital Autorizado", "2012-01-01"), ("A", "1", "11", "Capital Integralizado", "2010-01-01"), ("A", "1", "12", "Capital Integralizado", "2011-01-01"),
                        ("A", "1", "13", "Capital Emitido", "2011-01-01"), ("D", "4", "40", "Capital Integralizado", "2014-01-01"), ("D", "4", "41", "Capital Subscrito", "2020-01-01"), ("B", "2", "20", "Capital Integralizado", "2011-01-01"), ("B", "2", "21", "Capital Emitido", "2011-01-01"),
                        ("C", "3", "30", "Capital Autorizado", "2011-01-01")],
                       orient="row", schema=["company_id", "ID_Documento", "ID_Capital_Social", "Tipo_Capital", "Data_Autorizacao_Aprovacao"]) \
        .with_columns(pl.lit("20").alias("Quantidade_Acoes_Preferenciais"))
    pna, pnb = "Preferencial Classe A", "Preferencial Classe B"
    cls = pl.DataFrame([("A", "1", "10", pna, "2579644"), ("A", "1", "10", pnb, "20871668"), ("A", "1", "11", pna, "7"), ("A", "1", "12", pna, "1534888"), ("A", "1", "12", pnb, "1797735"),
                        ("A", "1", "13", pna, "9"), ("D", "4", "40", pna, "3"), ("D", "4", "41", pna, "4"), ("B", "2", "20", pna, "0"), ("B", "2", "21", pna, "5"), ("C", "3", "30", pna, "5")],
                       orient="row", schema=["company_id", "ID_Documento", "ID_Capital_Social", "Tipo_Classe_Acao_Preferencial", "Quantidade_Acoes"])
    out = m.classes_do_capital_emitido(cls, cap)
    assert sorted(out.select("company_id", "ID_Capital_Social", "Quantidade_Acoes").rows()) == [("A", "12", "1534888"), ("A", "12", "1797735"), ("B", "21", "5"), ("D", "41", "4")]
    assert out["pn_total"].unique().to_list() == [20.0]
    # leitura curada: vale o quadro cuja soma das classes é o total certo; se nenhum fecha, o de sempre
    out = m.classes_do_capital_emitido(cls, cap, {("A", "1"): 9, ("B", "2"): 70})
    assert sorted(out.select("company_id", "ID_Capital_Social", "pn_total").rows()) == [("A", "13", 9.0), ("B", "21", 70.0), ("D", "41", 20.0)]
    # o autorizado que outro documento confirmou como emitido (005991 FRE 4007) vale, mas só no FRE sem outro quadro com classe
    out = m.classes_do_capital_emitido(cls, cap, None, {("C", "3"), ("A", "1")})
    assert sorted(out.select("company_id", "ID_Capital_Social").unique().rows()) == [("A", "12"), ("B", "21"), ("C", "30"), ("D", "41")]
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8"))["regras"] for v in ("25", "24"))
    assert v25["CLASSES_DO_CAPITAL_EMITIDO"] is True and v24["CLASSES_DO_CAPITAL_EMITIDO"] is False


def test_e02_descartes_curados(tmp_path, monkeypatch):
    """Chave "descartes_curados": o lote do checkout soma-se ao da 2.14; linha que não acha a leitura é apontada; sem a chave, nada."""
    m = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))

    class Etapa:
        def ler_csv(self, p, **k):
            return pl.read_csv(p, **k)
    comum, base = sys.modules["comum"], m.descartes_documentais(Etapa())
    emit = pl.DataFrame({"company_id": ["A", "A"], "doc_id": ["1", "1"], "especie": ["ON", "PN"]})
    assert comum.DESCARTES_CURADOS is None and m.descartes_sem_documento(emit) == []
    arq = tmp_path / "descartes.csv"
    _csv(arq, ["caso", "company_id", "especie", "doc_id", "campos", "evidencia_disponivel_desde"], [["x", "A", "PN", "1", "emitidas", "2016-11-10"], ["y", "A", "PN", "2", "emitidas", "2016-11-10"]])
    monkeypatch.setattr(comum, "DESCARTES_CURADOS", arq)
    s = m.descartes_documentais(Etapa())
    assert s.height == base.height + 2 and s.schema == base.schema and s.tail(1)["evidencia_disponivel_desde"].item() == date(2016, 11, 10)
    assert m.descartes_sem_documento(emit) == [("A", "2", "PN")]
    # os da 2.14 valem desde a evidência; os curados, desde a entrega do documento, antes da prova
    dd = pl.concat([s.tail(1), s.tail(1).with_columns(pl.lit("9").alias("doc_id"))])
    assert m.descartes_no_corte(dd, date(2016, 11, 9))["doc_id"].to_list() == ["2"] and m.descartes_no_corte(dd, date(2016, 11, 10))["doc_id"].to_list() == ["2", "9"]
    monkeypatch.setattr(comum, "DESCARTES_CURADOS", None)
    assert m.descartes_no_corte(dd, date(2016, 11, 9)).height == 0


def test_e02_leituras_curadas(tmp_path, monkeypatch):
    """Chave "leituras_curadas": a leitura do arquivo troca pela certa, em unidades ou em milhares (na mesma escala); outra quantidade fica; sem a chave, nada."""
    m = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))

    class Etapa:
        def ler_csv(self, p, **k):
            return pl.read_csv(p, **k)
    df = pl.DataFrame({"company_id": ["A"] * 5, "doc_id": ["1", "1", "2", "3", "4"], "especie": ["ON", "PN", "ON", "ON", "PN"], "emitidas": [1361.0, 1587.0, 100.0, 7.0, 0.0]})
    feitas = set()
    assert m.leituras_curadas(Etapa()) == {} and m.corrigir_leituras(df, {}, feitas).equals(df)
    arq = tmp_path / "leituras.csv"
    _csv(arq, ["company_id", "especie", "doc_id", "quantidade_lida", "quantidade_certa"],
         [["A", "ON", "1", "1361000", "1587000"], ["A", "PN", "1", "1587000", "1361000"], ["A", "ON", "2", "100", "350"], ["A", "ON", "3", "8", "80"], ["A", "PN", "4", "0", "5"]])
    monkeypatch.setattr(sys.modules["comum"], "LEITURAS_CURADAS", arq)
    lc = m.leituras_curadas(Etapa())
    assert m.corrigir_leituras(df, lc, feitas)["emitidas"].to_list() == [1587.0, 1361.0, 350.0, 7.0, 5.0]
    assert set(lc) - feitas == {("A", "3", "ON")}                       # a linha que não acha a quantidade para a rodada (main)


def test_e02_fluxo_igual_ao_total_depois_do_evento(tmp_path, monkeypatch):
    """Chave FLUXO_TOTAL_APOS_O_EVENTO (005380 05/2018): 975.000 ON com desdobramento de 10 para 1 e "aumento" de 9.750.000 no 17.2 são o mesmo evento; um aumento de
    outra quantidade, ou longe do evento, continua aumento."""
    D, S = date.fromisoformat, pl.String
    cols = ("company_id", "ID_Documento", "Tipo_Subscricao", "Data_Emissao", "Data_Deliberacao", "data_entrega", "Quantidade_Total_Acoes", "Valor_Total_Emissao", "Preco_Emissao",
            "Fator_Cotacao", "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais")
    aum = pl.DataFrame([(c_, c_, "Particular", d, None, "2018-05-30", q, None, None, "Unidade", q, "0") for c_, d, q in
                        (("A", "2018-04-30", "9750000"), ("B", "2018-04-30", "8000000"), ("C", "2017-04-30", "9750000"))], schema={k: S for k in cols}, orient="row")
    red = pl.DataFrame(schema={k: S for k in ("company_id", "ID_Documento", "Data_Reducao", "data_entrega", "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais")})

    class _E:
        def ler_v2(self, nome):
            return {"fre_aumento": aum, "fre_reducao": red}[nome]
    led = pl.DataFrame({"company_id": list("ABC"), "especie": ["ON"] * 3, "label": ["DESDOBRAMENTO"] * 3, "data_ex": [D("2018-05-02")] * 3, "razao": [10.0] * 3, "evento_id": list("abc")})
    emit = pl.DataFrame({"company_id": list("ABC"), "especie": ["ON"] * 3, "data_ref": [D("2016-12-31")] * 3, "emitidas": [975000.0] * 3, "descartado_por_inconsistencia": [False] * 3})
    for ligada in (True, False):
        pac = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {"FLUXO_TOTAL_APOS_O_EVENTO": ligada})
        fl = pac.fluxos(_E(), led, emit).filter(pl.col("especie") == "ON").sort("company_id")
        assert fl["duplicata_de_bonificacao"].to_list() == [ligada, False, False] and fl["evento_duplicado"].to_list() == ["a" if ligada else None, None, None]


def test_eventos_da_quantidade(tmp_path, monkeypatch):
    """Arquivo "eventos_sem_quantidade" (006173 07/2011): sai do cálculo das ações emitidas o evento que não muda o total da companhia; linha do arquivo sem o evento no
    razão para a rodada."""
    D = date.fromisoformat
    _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))
    comum = sys.modules["comum"]
    comp = pl.DataFrame([("C", "ON", D("2018-11-20"), 0.5), ("C", "UNT", D("2018-11-21"), 0.1), ("D", "ON", D("2018-11-20"), 0.1)],
                        schema=["company_id", "classe", "data_ex", "razao_composta"], orient="row")
    assert comum.eventos_da_quantidade(comp).equals(comp)
    arq = tmp_path / "sem.csv"
    monkeypatch.setattr(comum, "EVENTOS_SEM_QUANTIDADE", arq)
    _csv(arq, ["company_id", "classe", "data_ex"], [["C", "ON", "2018-11-20"]])
    assert comum.eventos_da_quantidade(comp).height == comp.height - 1
    _csv(arq, ["company_id", "classe", "data_ex"], [["C", "ON", "2018-11-22"]])
    with pytest.raises(SystemExit, match="sem o evento no razão"):
        comum.eventos_da_quantidade(comp)


def test_e04_conversao_desmentida_e_leitura_corrigida(tmp_path, monkeypatch):
    """CONVERSAO_DESMENTIDA_PELO_BALANCO (008818: MMAQ3 e MMAQ4 em 27/12/2024): a conversão inferida cai com o primeiro balanço que ainda traz a espécie de origem, e a data
    é a entrega dele; balanço sem a espécie, ou a mais de 400 dias, não a desmente. Leitura corrigida: a prova só marca a linha de antes dela."""
    m, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    doc = lambda tipo, ref, pub, q, fora=False: {"tipo": tipo, "doc_id": tipo + ref, "ref_doc": D(ref), "pub_versao": D(pub), "q": q, "descartado": fora}
    v, antes, dfp = D("2024-12-27"), doc("ITR", "2024-09-30", "2024-11-14", 1000.0), doc("DFP", "2024-12-31", "2025-03-21", 1000.0)
    itr = doc("ITR", "2025-03-31", "2025-05-10", 1000.0)

    def f(docs, dest=lambda x: 600.0, **k):
        return m.prova_contra_a_conversao(docs, [{**x, "q": dest(x)} for x in docs], v, **k)
    assert f([antes, dfp]) == f([antes, dfp, itr]) == D("2025-03-21")
    assert f([antes]) is None and f([dfp]) is None and f([antes, {**dfp, "descartado": True}]) is None
    assert f([antes, {**dfp, "q": 0.0}, itr]) is None and f([antes, dfp, {**itr, "q": 0.0}]) is None                          # um quadro velho não basta
    assert f([antes, dfp], lambda x: 600.0 if x is antes else 1600.0) is None                                                  # o destino recebeu as ações
    assert m.prova_contra_a_conversao([antes, dfp], [], v) is None                                                             # sem a outra espécie, nada se conclui
    assert f([antes, {**dfp, "tipo": "FRE"}]) is None and f([antes, doc("DFP", "2026-12-31", "2027-03-21", 1000.0)]) is None
    grup = lambda d1, d2: 0.1
    assert f([antes, {**dfp, "q": 100.0}], lambda x: x["q"], fator=grup) == D("2025-03-21") and f([antes, {**dfp, "q": 100.0}]) is None      # mesma base
    p = {("A", "ON", "1"): D("2014-05-30")}
    q = [(D("2015-09-21"), D("2015-12-15"), D("2015-12-15"), 1353832578.0), (D("2014-03-28"), D("2014-12-02"), D("2014-12-02"), 1142129842.0)]
    h = lambda d, a=None: m.prova_da_mudanca_sem_data(q, D(d), D(a or d))
    nada = (None, None, None)
    assert h("2015-09-30") == h("2015-11-30") == (D("2015-12-15"), 1353832578.0, D("2015-12-15")) and h("2015-08-31") == h("2015-12-31") == h("2015-11-30", "2015-12-31") == nada
    assert h("2014-03-31") == h("2014-11-28") == (D("2014-12-02"), 1142129842.0, D("2014-12-02")) and h("2014-02-28") == h("2014-12-30") == nada
    # o limite de 20% compara na mesma base: 009989 em 2014 passa dele (NA), em 2015 não; com um grupamento no meio, só a mudança de capital conta
    z = lambda total, on, pn=0.0, ev=(), d="2014-03-31", ref="2014-12-02": m.razao_da_mudanca_sem_data(total, {"ON": on, "PN": pn}, ev, D(d), D(ref))
    lim = 1 + m.LIMITE_MOVIMENTO_SEM_DOCUMENTO
    assert z(1142129842.0, 780863314.0, 150588206.0) > lim > z(1353832578.0, 1142129842.0) and z(100.0, 130.0) == 1.3 and z(100.0, 0.0) is None is z(100.0, None, None)
    gr = lambda dt, *cl: [(D(dt), c, 0.1, D(dt)) for c in cl]
    assert abs(z(100.0, 800.0, 200.0, gr("2014-06-02", "ON", "PNA", "PNB")) - 1) < 1e-9 and z(100.0, 1000.0, 0.0, gr("2014-03-31", "ON")) == 10
    assert abs(z(100.0, 0.0, 1000.0, gr("2014-06-02", "PNA") + gr("2014-06-03", "PNB")) - 1) < 1e-9                             # o mesmo ato em dois dias conta uma vez
    assert z(100.0, 1000.0, 0.0, gr("2014-12-03", "ON")) == 10 and abs(z(820.0, 200.0, 800.0, gr("2014-06-02", "ON")) - 1) < 1e-9
    g = lambda docs, a: m.prova_da_leitura_corrigida(p, "A", docs, D(a))
    assert g({"ON": "1"}, "2012-01-31") == D("2014-05-30") and g({"ON": 1}, "2012-01-31") == D("2014-05-30")
    assert g({"ON": "1"}, "2014-05-30") is None and g({"PN": "1"}, "2012-01-31") is None and g({"ON": "2"}, "2012-01-31") is None


def test_e04_marca_da_leitura_descartada(tmp_path, monkeypatch):
    """"descartes_curados": entre a entrega do documento errado e a prova, a linha que o usaria leva a data da prova; depois dela, ou se outro documento é o usado, não."""
    m, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    doc = lambda i, ref, pub, fora: {"doc_id": i, "versao": 1, "tipo": "FRE", "ref": D(ref), "pub": D(pub), "q": 1.0, "descartado": fora, "evid_excl": "documental_posterior" if fora else None}
    docs = [doc("1", "2016-06-30", "2016-08-10", False), doc("2", "2016-08-29", "2016-08-29", True), {**doc("3", "2016-08-29", "2016-08-29", True), "evid_excl": "interna_x"}]
    marca = lambda a, d: m.prova_distribuicao_rad(m.descartadas_com_prova(docs, {"2": D("2016-11-14"), "3": D("2016-11-14")}), docs, D(a), D(d))
    assert [x["doc_id"] for x in m.descartadas_com_prova(docs, {"2": D("2016-11-14"), "3": D("2016-11-14")})] == ["2"]
    d_ = D("2016-09-30")
    assert m.leitura_do_documento(docs, "2", d_, d_) is None and m.leitura_do_documento(docs, "3", d_, d_)["doc_id"] == "3"      # A2 da revisão do PR 135
    assert marca("2016-09-30", "2016-09-30") == D("2016-11-14") and marca("2016-11-30", "2016-11-30") is None and marca("2016-08-15", "2016-08-15") is None


def test_e04_marca_da_tesouraria_descartada(tmp_path, monkeypatch):
    """Descarte só da tesouraria (004537, ITR 94518 entregue em 30/06/2020 e corrigido em 09/07/2020): a linha entre a entrega e a prova leva a data da prova, com ou sem
    outra posição; depois da prova, antes da entrega ou com posição mais recente em uso, não."""
    m, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    doc = lambda i, ref, pub: {"doc_id": i, "versao": 1, "tipo": "ITR", "ref": D(ref), "pub": D(pub), "q": 1.0, "descartado": False}
    docs = [doc("91592", "2019-12-31", "2020-03-30"), doc("94518", "2020-03-31", "2020-06-30"), doc("97000", "2020-06-30", "2020-08-14")]
    prova = {"94518": D("2020-07-09")}
    marca = lambda ta, a: m.prova_da_tesouraria_descartada(ta, docs, prova, D(a), D(a))
    assert marca(docs[0], "2020-06-30") == D("2020-07-09") == marca(None, "2020-06-30")
    assert marca(docs[0], "2020-05-31") is None and marca(docs[0], "2020-07-31") is None and marca(docs[2], "2020-08-31") is None
    longe = {"94518": D("2020-12-31")}
    assert m.prova_da_tesouraria_descartada(docs[2], docs, longe, D("2020-08-31"), D("2020-08-31")) is None                  # a posição em uso é mais recente
    # o documento descartado é o da âncora: a seleção o prefere a outra posição mais perto de d (revisão do PR 144, M1)
    perto, d_ = {**doc("93000", "2020-05-31", "2020-06-20"), "tipo": "FRE"}, D("2020-06-30")
    assert m.prova_da_tesouraria_descartada(perto, docs, prova, d_, d_) is None and m.prova_da_tesouraria_descartada(perto, docs, prova, d_, d_, "94518") == D("2020-07-09")


def test_e02_fluxo_data_e_entrega_do_mesmo_fre(tmp_path, monkeypatch):
    """Revisão do PR 117 (M3; chave FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE): o aumento informado por dois FRE fica com a data mais antiga e a entrega do FRE que a
    informa (002437: deliberação de 11/01/2011 só no FRE de 28/05/2012; o FRE de 18/05/2011 traz a emissão de 16/03/2011); desligada, a entrega mais antiga."""
    D = date.fromisoformat
    S = pl.String
    aum = pl.DataFrame({"company_id": ["A", "A"], "ID_Documento": ["8288", "18280"], "Tipo_Subscricao": ["Pública", "Pública"],
                        "Data_Emissao": ["2011-03-16", None], "Data_Deliberacao": [None, "2011-01-11"], "data_entrega": ["2011-05-18", "2012-05-28"],
                        "Quantidade_Total_Acoes": ["182026770", "182026770"], "Valor_Total_Emissao": [None, None], "Preco_Emissao": [None, None],
                        "Fator_Cotacao": ["Unidade", "Unidade"], "Quantidade_Acoes_Ordinarias": ["182026770", "182026770"], "Quantidade_Acoes_Preferenciais": ["0", "0"]},
                       schema={k: S for k in ("company_id", "ID_Documento", "Tipo_Subscricao", "Data_Emissao", "Data_Deliberacao", "data_entrega", "Quantidade_Total_Acoes",
                                              "Valor_Total_Emissao", "Preco_Emissao", "Fator_Cotacao", "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais")})
    red = pl.DataFrame(schema={k: S for k in ("company_id", "ID_Documento", "Data_Reducao", "data_entrega", "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais")})

    class _E:
        def ler_v2(self, nome):
            return {"fre_aumento": aum, "fre_reducao": red}[nome]
    led = pl.DataFrame(schema={"company_id": S, "especie": S, "label": S, "data_ex": pl.Date, "razao": pl.Float64, "evento_id": S})
    emit = pl.DataFrame({"company_id": ["A"], "especie": ["ON"], "data_ref": [D("2010-09-30")], "emitidas": [722996757.0], "descartado_por_inconsistencia": [False]})
    for ligada, entrega in ((True, D("2012-05-28")), (False, D("2011-05-18"))):
        pac = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {"FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE": ligada})
        fl = pac.fluxos(_E(), led, emit).filter(pl.col("especie") == "ON")
        assert fl.height == 1 and (fl["data"][0], fl["data_pub_primeira"][0]) == (D("2011-01-11"), entrega)

def test_e02_d35_quadro_depois_da_aprovacao(tmp_path, monkeypatch):
    """Leitura da 025461 2026-10 (chave D35_QUADRO_DEPOIS_DA_APROVACAO): três FRE iguais com o quadro 17.1 de 30/04/2026 e o grupamento 1:20 aprovado em 27/07
    e ex em 28/08 no meio; a D35 os tomava como base posterior ao evento. Com a chave, quadro autorizado antes da aprovação não é base pós-evento."""
    D = date.fromisoformat
    ev = pl.DataFrame({"company_id": ["A"], "especie": ["ON"], "data_ex": [D("2026-08-28")], "razao": [0.05]})
    linhas = [("v6", D("2026-08-26")), ("v7", D("2026-09-14")), ("v8", D("2026-10-23"))]
    emit = pl.DataFrame({"company_id": ["A"] * 3, "especie": ["ON"] * 3, "tipo_doc": ["FRE"] * 3, "doc_id": [d for d, _ in linhas], "versao": [1, 1, 1],
                         "data_ref": [r for _, r in linhas], "data_pub": [r for _, r in linhas], "emitidas": [54196748.0] * 3,
                         "data_autorizacao_17_1": [D("2026-04-30")] * 3})
    for ligada, base in ((False, "pos_evento_antecipado_confirmado"), (True, "sem_evento_no_intervalo")):
        pac = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {"D35_QUADRO_DEPOIS_DA_APROVACAO": ligada})
        pac._APROV_D35 = {("A", D("2026-08-28")): D("2026-07-27")}
        r = pac.alinhar_base(emit, ev).filter(pl.col("doc_id") == "v6")
        assert r["base_do_documento"][0] == base
    pac._APROV_D35 = {}                                    # sem a data de aprovação no razão, vale como antes
    assert pac.alinhar_base(emit, ev).filter(pl.col("doc_id") == "v6")["base_do_documento"][0] == "pos_evento_antecipado_confirmado"


def test_e02_fre_so_o_aumento_pelo_proprio_17_1(tmp_path, monkeypatch):
    """Leitura O1 de 22/12/2026 (chave FRE_SO_O_AUMENTO_PELO_17_1): o 17.1 lido é só a emissão nova quando o próprio FRE traz um bloco mais antigo e maior e a
    quantidade é a do 17.2; sai desde a entrega, salvo se um ITR/DFP a repete."""
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"FRE_DESMENTIDO_PELO_SEGUINTE": True, "FRE_SO_O_AUMENTO": True, "FRE_SO_O_AUMENTO_PELO_17_1": True})
    D = date.fromisoformat
    base, oferta, lote = (D("2010-09-24"), 234113715.0, 232125907.0), (D("2011-06-30"), 18500000.0, 111000000.0), (D("2011-08-02"), 1252200.0, 7513200.0)

    def so(lido, *q, tipo="Capital Subscrito"):
        return pac._quadro_so_da_emissao((*lido, tipo), *q)
    assert so(oferta, [base, oferta], [oferta], [])                                                         # 017973 FRE 10111
    assert not so(oferta, [base, oferta], [oferta], [], tipo="Capital Integralizado")                       # 012319, 015369: integralizado é o total
    soma = (D("2011-08-02"), 19752200.0, 118513200.0)
    assert so(soma, [base, soma], [oferta, lote], [])                                                       # 017973 FRE 11465: oferta e lote suplementar
    assert so(oferta, [base, oferta], [oferta], [D("2010-09-24")])                                          # evento na data do bloco antigo já está nele
    assert not so(oferta, [base, oferta], [oferta], [D("2011-03-01")])                                      # grupamento ou redução depois do bloco antigo
    assert not so(oferta, [base, oferta], [lote], [])                                                       # a quantidade não é a do 17.2
    total = (D("2011-06-30"), 252613715.0, 343125907.0)
    assert not so(total, [base, total], [oferta], []) and not so((None, 1.0, 0.0), [base], [oferta], [])    # total certo; sem data de autorização
    # 022284: nenhum bloco é maior que a emissão; a regra não alcança
    assert not so((D("2011-04-27"), 123e6, 0.0), [(D("2011-02-07"), 21580396.0, 0.0)], [(D("2011-04-27"), 123e6, 0.0)], [])
    bloco = lambda t, d, a, b: (f"<CapitalSocial><CodigoTipoCapital>{t}</CodigoTipoCapital><DataAutorizacaoCapital>{d}T00:00:00</DataAutorizacaoCapital>"
                                f"<QuantidadeAcoesOrdinarias>{a}</QuantidadeAcoesOrdinarias><QuantidadeAcoesPreferenciais>{b}</QuantidadeAcoesPreferenciais></CapitalSocial>")
    aum = ("<HistoricoAcrescimoCapitalEmissor><FormularioReferencia><DataDeliberacao>0001-01-01T00:00:00</DataDeliberacao></FormularioReferencia><DataDeliberacao>2011-06-30T00:00:00"
           "</DataDeliberacao><QuantidadeAcaoOrdinaria>18500000</QuantidadeAcaoOrdinaria><QuantidadeAcaoPreferencial>111000000</QuantidadeAcaoPreferencial></HistoricoAcrescimoCapitalEmissor>")
    red = "<X><DataDeliberacao>0001-01-01T00:00:00</DataDeliberacao><DataDeliberacao>2009-05-04T00:00:00</DataDeliberacao></X>"
    blobs = [("CapitalSocial.xml", (bloco(4, "2011-07-01", 900000000, 0) + bloco(2, "2011-06-30", 18500000, 111000000) + bloco(3, "2010-09-24", 234113715, 232125907)).encode()),
             ("AumentoCapitalEmissor.xml", aum.encode()), ("ReducaoCapitalEmissor.xml", red.encode())]
    assert pac._quadros_17_trecho(blobs) == ([oferta, base], [oferta], [None, D("2009-05-04")])
    c = pac._capital_fre_trecho(blobs)
    assert so((c["aprov"], c["ON"], c["PN"]), *pac._quadros_17_trecho(blobs))
    # os mesmos quadros nos dados abertos
    S = pl.String
    on, pn = "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais"
    tab = {"fre_capital": pl.DataFrame({"ID_Documento": ["9", "9"], "Tipo_Capital": ["Capital Subscrito", "Capital Integralizado"], "Data_Autorizacao_Aprovacao": ["2011-06-30", "2010-09-24"],
                                        on: ["18500000", "234113715"], pn: ["111000000", "232125907"]}),
           "fre_aumento": pl.DataFrame({"ID_Documento": ["9"], "Tipo_Subscricao": ["Subscrição pública"], "Data_Deliberacao": ["2011-06-30"], "Data_Emissao": ["2011-07-01"],
                                        on: ["18500000"], pn: ["111000000"]}),
           "fre_desdobramento": pl.DataFrame(schema={"ID_Documento": S, "Data_Aprovacao": S}), "fre_reducao": pl.DataFrame(schema={"ID_Documento": S, "Data_Reducao": S})}

    class _E:
        def ler_v2(self, nome):
            return tab[nome]
    f = pl.DataFrame({"company_id": ["A"], "ID_Documento": ["9"], "Versao": ["2"], "aprov": [D("2011-06-30")], on: ["18500000"], pn: ["111000000"],
                      "Tipo_Capital": ["Capital Subscrito"]})
    assert pac._so_da_emissao_nos_dados_abertos(_E(), f) == {("A", "9", 2)}
    # na cadeia: sem prova posterior quando nada confirma; confirmado pelo balanço seguinte, fica com a data; confirmado antes, fica sem marca
    linhas = []

    def doc(cid, tipo, did, pub, q, ref=None):
        for e_, q_ in (("ON", q), ("PN", 0.0)):
            linhas.append({"company_id": cid, "tipo_doc": tipo, "doc_id": did, "versao": 1, "especie": e_, "data_pub": D(pub), "data_ref": D(ref or pub), "emitidas": q_,
                           "data_autorizacao_17_1": D("2011-06-30") if tipo == "FRE" else None})
    for cid, antes, depois in (("A", 1000.0, 1230.0), ("B", 1000.0, 200.0), ("C", 200.0, 200.0)):
        doc(cid, "ITR", cid + "1", "2011-05-10", antes, "2011-03-31")
        doc(cid, "FRE", cid + "2", "2011-07-12", 200.0)
        doc(cid, "ITR", cid + "3", "2011-11-10", depois, "2011-09-30")
    doc("D", "FRE", "D2", "2011-07-12", 200.0)                                  # sem outro documento
    doc("E", "ITR", "E1", "2011-05-10", 1000.0, "2011-03-31")
    doc("E", "FRE", "E2", "2011-07-12", 200.0)
    doc("E", "DFP", "E3", "2012-09-10", 200.0, "2011-12-31")                    # confirma depois de 200 dias
    pac._SO_A_EMISSAO = {(c_, c_ + "2", 1) for c_ in "ABCDE"}
    kd = ["company_id", "tipo_doc", "doc_id", "versao"]
    fora = pac.fre_desmentidos(pl.DataFrame(linhas, infer_schema_length=None), kd)
    assert sorted(set(fora["doc_id"].to_list())) == ["A2", "D2"]
    assert {(r["causa"], r["data_prova"]) for r in pac._DESMENTIDOS_D225} == {("fre_informa_so_o_aumento_pelo_proprio_17_1", D("2011-07-12"))}
    assert [(r["doc_id"], r["data_confirmacao"]) for r in pac._CONFIRMADOS_D225] == [("B2", D("2011-11-10")), ("E2", D("2012-09-10"))]
    pac._SO_A_EMISSAO = set()
    assert pac.fre_desmentidos(pl.DataFrame(linhas, infer_schema_length=None), kd).height == 0


def test_e02_le_17_3_e_distribuicao_das_versoes_do_rad(tmp_path, monkeypatch):
    """Leituras da 011258, 016993 e 013765 (chaves C6_17_3_DO_RAD, DISTRIBUICAO_NO_RAD, VIZINHO_COM_QUADRO_DESATUALIZADO): o 17.3 do formato antigo do RAD
    (011258 FRE 3744 v5, grupamento 10.000:1) e a distribuição de capital nos dois formatos (016993 FRE 2295: |ln| > 2; formato novo em número brasileiro)."""
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))
    D = date.fromisoformat
    ev = (b"<ArrayOfHistoricoEventoSocietario><HistoricoEventoSocietario><FormularioReferencia><DataAprovacao>0001-01-01T00:00:00</DataAprovacao>"
          b"</FormularioReferencia><DataAprovacao>2010-12-03T00:00:00</DataAprovacao><CodigoTipoEvento>2</CodigoTipoEvento>"
          b"<QuantidadeAcaoOrdinariaAntesAprovacao>886959131950</QuantidadeAcaoOrdinariaAntesAprovacao>"
          b"<QuantidadeAcaoPreferencialAntesAprovacao>210029997060</QuantidadeAcaoPreferencialAntesAprovacao>"
          b"<QuantidadeAcaoOrdinariaDepoisAprovacao>88695913</QuantidadeAcaoOrdinariaDepoisAprovacao>"
          b"<QuantidadeAcaoPreferencialDepoisAprovacao>21002999</QuantidadeAcaoPreferencialDepoisAprovacao></HistoricoEventoSocietario>"
          b"</ArrayOfHistoricoEventoSocietario>")
    assert pac._eventos_17_3_trecho([("DesdobramentoGrupamentoBonificacao.xml", ev)]) == [
        {"aprov_ev": D("2010-12-03"), "ON_a": 886959131950.0, "PN_a": 210029997060.0, "ON_d": 88695913.0, "PN_d": 21002999.0}]
    assert pac._eventos_17_3_trecho([("DesdobramentoGrupamentoBonificacao.xml", b"<ArrayOfHistoricoEventoSocietario />")]) == []
    assert pac._eventos_17_3_trecho([("CapitalSocial.xml", b"")]) is None                         # formato novo: sem o quadro
    antigo = (b"<DistribuicaoCapitalSocial><Documento></Documento><QuantidadeAcoesOrdinarias>350832</QuantidadeAcoesOrdinarias>"
              b"<QuantidadeTotalAcoes>22540478</QuantidadeTotalAcoes><PercentualTotalAcoes>61.007</PercentualTotalAcoes></DistribuicaoCapitalSocial>")
    assert abs(pac._total_implicito_trecho([("DistribuicaoCapitalSocial.xml", antigo)]) - 22540478 / 0.61007) < 1e-3     # ponto decimal, não milhar
    assert math.log(14705369591 / pac._total_implicito_trecho([("DistribuicaoCapitalSocial.xml", antigo)])) > 2      # quadro de antes do grupamento 1.000:1
    novo = (b"<DistribuicaoCapital><QtdTotalAcoes>9</QtdTotalAcoes><AcoesCirculacao><QtdTotalAcoes>1.191.642.404</QtdTotalAcoes>"
            b"<PercentualTotalAcoes>88,32</PercentualTotalAcoes></AcoesCirculacao></DistribuicaoCapital>")
    assert abs(pac._total_implicito_trecho([("DistribuicaoCapital_1", novo)]) - 1191642404 / 0.8832) < 1e-3
    assert pac._total_implicito_trecho([("DistribuicaoCapital_1", novo.replace(b"88,32", b"0"))]) is None


def test_e02_c6_com_evento_no_meio_vale_na_referencia(tmp_path, monkeypatch):
    """Leitura da 012653 FRE 34021 (chave C6_17_3_DO_RAD): o FRE já traz a bonificação aprovada em 07/01/2014 (ex 26/03), mas um desdobramento 5:1 tem data
    ex em 25/03, a véspera da bonificação: com a chave, o número levado à base anterior vale na referência do FRE, e não na véspera da data ex."""
    D = date.fromisoformat
    ev = pl.DataFrame({"company_id": ["A", "A"], "especie": ["ON", "ON"], "data_ex": [D("2014-03-25"), D("2014-03-26")], "razao": [5.0, 345.1 / 316.8]})
    emit = pl.DataFrame({"company_id": ["A"], "especie": ["ON"], "tipo_doc": ["FRE"], "doc_id": ["34021"], "versao": [1], "data_ref": [D("2014-01-20")],
                         "data_pub": [D("2014-01-20")], "emitidas": [345.1e6], "data_autorizacao_17_1": [D("2014-01-07")], "evento_pos_aprovado_em": [D("2014-01-07")],
                         "evento_pos_razao": [345.1 / 316.8]})
    for ligada, ref in ((False, D("2014-03-25")), (True, D("2014-01-20"))):
        pac = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {"C6_17_3_DO_RAD": ligada})
        r = pac.alinhar_base(emit, ev)
        assert (r["base_do_documento"][0], r["data_ref_efetiva"][0]) == ("pos_evento_quadro_17_1_antecipado", ref)
        assert abs(r["emitidas"][0] - 316.8e6) < 1


def test_e02_fre_com_quadro_desatualizado_nao_julga_o_vizinho(tmp_path, monkeypatch):
    """Leitura da 013765 (chave VIZINHO_COM_QUADRO_DESATUALIZADO): o FRE 2243 do RAD (quadro de 2007, 483 mil ON, três eventos aprovados depois no próprio 17.3)
    e o FRE 3485 (115,9 mi) se derrubavam um ao outro; com a chave, o 2243 não julga o 3485 e só ele cai."""
    D = date.fromisoformat
    ev = pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "data_ex": pl.Date, "razao": pl.Float64})
    emit = pl.DataFrame({"company_id": ["A", "A"], "especie": ["ON", "ON"], "tipo_doc": ["FRE", "FRE"], "doc_id": ["2243", "3485"], "versao": [1, 1],
                         "data_ref": [D("2010-08-31"), D("2010-11-30")], "data_pub": [D("2010-08-31"), D("2010-11-30")], "data_ref_efetiva": [D("2010-08-31"), D("2010-11-30")],
                         "emitidas": [483000.0, 115.92e6], "data_autorizacao_17_1": [D("2007-07-31"), D("2010-04-05")]})
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"VIZINHO_COM_QUADRO_DESATUALIZADO": True})
    assert pac.triagem(emit, ev)["descartado_por_inconsistencia"].to_list() == [True, True]
    pac._QUADRO_DESATUALIZADO = {("A", "2243", 1, "ON")}
    assert pac.triagem(emit, ev)["descartado_por_inconsistencia"].to_list() == [True, False]


def test_e02_balanco_antigo_reapresentado_nao_condena_documento_novo(tmp_path, monkeypatch):
    """Fase E, E5av (chave REAPRESENTACAO_ANTIGA_NAO_CONDENA): na 027626, o ITR de 03/2024 reapresentado em 01/2025 (1.000.000) condenava o FRE de 02/2025 (197.585.471)."""
    D = date.fromisoformat
    ev = pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "data_ex": pl.Date, "razao": pl.Float64})

    def triar(chave, linhas):
        emit = pl.DataFrame([{"company_id": "A", "especie": "ON", "tipo_doc": t, "doc_id": str(k), "versao": v, "data_ref": D(r), "data_pub": D(p), "data_ref_efetiva": D(r),
                              "emitidas": float(q), "data_autorizacao_17_1": None} for k, (t, v, r, p, q) in enumerate(linhas)], schema_overrides={"data_autorizacao_17_1": pl.Date})
        pac = _e02_pacote(tmp_path / f"{chave}{len(list(tmp_path.iterdir()))}", monkeypatch, dict(REGRAS_2_24) | {"REAPRESENTACAO_ANTIGA_NAO_CONDENA": chave})
        r = pac.triagem(emit, ev).sort("data_pub")
        assert ("livrado_do_documento" in r.columns) == chave
        if chave:
            livres[:] = r.select("doc_id", "livrado_do_documento", "livrado_ln_razao", "livrado_para_leitura", "ln_razao_anterior").filter(pl.col("livrado_do_documento").is_not_null()).rows()
            assert [x[4] for x in pac._LIVRADOS] == [x[0] for x in livres]
            # E5aw (011215): na primeira passada, que escolhe os FRE de comparação da quantidade impossível, a regra não vale
            assert all(pac.triagem(emit, ev, primeira=True).filter(pl.col("doc_id") == x[0])["descartado_por_inconsistencia"].item() for x in livres)
        return list(zip(r["descartado_por_inconsistencia"], r["evidencia_exclusao"]))

    livres = []
    itr, velho = ("ITR", 1, "2024-06-30", "2024-08-14", 1e6), ("ITR", 2, "2024-03-31", "2025-01-07", 1e6)
    fre = ("FRE", 6, "2025-02-28", "2025-02-28", 197585471)
    ok, cai = (False, "nenhuma"), (True, "contemporanea")
    assert triar(False, [itr, velho, fre]) == [ok, ok, cai]
    assert triar(True, [itr, velho, fre]) == [ok, ok, ok]
    # o livrado guarda quem o condenava e a razão; sem outro vizinho, vai para leitura
    ln = math.log(197.585471)
    assert livres[0][:2] == ("2", "ITR 1 v2") and livres[0][3] == "sem_outro_vizinho" and abs(livres[0][2] - ln) < 1e-9 and abs(livres[0][4] - ln) < 1e-9
    # razão de mil vezes: livrado, mas para leitura (025720, 46.000 contra 46.000.000)
    assert triar(True, [itr, velho, ("ITR", 1, "2024-09-30", "2025-01-10", 1000)])[-1] == ok and livres[0][3] == "sem_outro_vizinho+razao_de_mil"
    # a versão 1 entregue na ordem e o FRE reapresentado seguem julgando; a reapresentação da mesma data também
    assert triar(True, [itr, fre])[-1] == cai
    assert triar(True, [itr, ("FRE", 2, "2024-03-31", "2025-01-07", 1e6), fre])[-1] == cai
    assert triar(True, [itr, ("ITR", 2, "2025-02-28", "2025-02-28", 1e6), ("FRE", 6, "2025-02-28", "2025-03-01", 197585471)])[-1] == cai
    # erro de verdade: sem o balanço antigo, o documento seguinte ainda o derruba
    erro = ("ITR", 1, "2024-09-30", "2025-01-10", 1000)
    assert triar(True, [itr, velho, erro, ("ITR", 1, "2024-12-31", "2025-03-01", 1e6)])[2] == (True, "posterior") and not livres
    # só livra: o balanço antigo que concorda com o documento continua a segurá-lo
    assert triar(True, [itr, ("ITR", 1, "2024-09-30", "2024-11-14", 2e6), velho, ("ITR", 1, "2025-03-31", "2025-05-10", 5e8)])[1] == ok


def test_e02_balanco_liquido_da_tesouraria(tmp_path, monkeypatch):
    """Ensaio do PR 152 (chave BALANCO_LIQUIDO_DA_TESOURARIA; 006211 03/2015): as emitidas do balanço já vêm sem a tesouraria, e a soma dá as do último FRE entregue."""
    D, S = date.fromisoformat, pl.String
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"BALANCO_LIQUIDO_DA_TESOURARIA": True})
    sem_ev = pl.DataFrame(schema={"company_id": S, "especie": S, "data_ex": pl.Date, "razao": pl.Float64})

    def corrigir(emitidas, tesouraria, fres=(("2015-04-23", 124973750.0),), ev=sem_ev, pub="2015-05-14", antes=()):
        l_ = [("2015-03-31", pub, emitidas, tesouraria), *antes]
        itr = pl.DataFrame({"company_id": ["006211"] * len(l_), "especie": ["ON"] * len(l_), "tipo_doc": ["ITR"] * len(l_), "doc_id": [str(46925 - i) for i in range(len(l_))],
                            "versao": [1] * len(l_), "data_ref": [D(x[0]) for x in l_], "data_pub": [D(x[1]) for x in l_], "emitidas": [x[2] for x in l_], "tesouraria": [x[3] for x in l_]})
        fre = pl.DataFrame([{"company_id": "006211", "especie": "ON", "doc_id": str(i), "versao": 1, "data_ref": D(p), "data_pub": D(p), "emitidas": q} for i, (p, q) in enumerate(fres)])
        pac._LIQUIDOS.clear()
        r = pac.somar_tesouraria_do_liquido(itr, fre, ev)
        assert r.drop("emitidas").equals(itr.drop("emitidas")) and sum(x["doc_id"] == "46925" for x in pac._LIQUIDOS) == (r["emitidas"][0] != emitidas)
        return r["emitidas"][0]

    assert corrigir(121974000.0, 3000000.0) == 124974000.0
    assert corrigir(124974000.0, 3000000.0) == 124974000.0                       # já traz as emitidas
    assert corrigir(121970000.0, 3000000.0) == 121970000.0                       # a soma não fecha com o FRE
    assert corrigir(124972000.0, 2000.0) == 124972000.0                          # tesouraria do tamanho do arredondamento
    assert corrigir(124973339.0, 411.0) == 124973750.0 and corrigir(124973340.0, 412.0) == 124973340.0   # em unidades, a tolerância é de uma ação
    assert corrigir(121974000.0, 3000000.0, pub="2015-04-22") == 121974000.0     # FRE ainda não entregue
    assert corrigir(121974000.0, 3000000.0, fres=(("2014-01-02", 124973750.0),)) == 121974000.0          # FRE distante
    # revisão do PR 152 (M1): metade da tesouraria cancelada e metade mantida (008087 03/2014), também quando o balanço seguinte repete o quadro
    dez, mar = ("2014-12-31", "2015-03-20", 124974000.0, 6001000.0), ("2015-02-28", "2015-04-30", 121974000.0, 3000000.0)
    assert corrigir(121974000.0, 3000000.0, antes=[dez]) == corrigir(121974000.0, 3000000.0, antes=[mar, dez]) == 121974000.0
    # o anterior também é líquido, tem outra tesouraria, ou ainda não foi entregue; e o cancelamento que só vem no FRE seguinte (020974 06/2011) não impede a soma
    assert corrigir(121974000.0, 3000000.0, antes=[("2014-12-31", "2015-03-20", 118974000.0, 6000000.0)]) == 124974000.0
    assert corrigir(121974000.0, 3000000.0, antes=[("2014-12-31", "2015-03-20", 124974000.0, 2800000.0)]) == 124974000.0
    assert corrigir(121974000.0, 3000000.0, antes=[("2014-12-31", "2015-06-20", 124974000.0, 6000000.0)]) == 124974000.0
    assert corrigir(121974000.0, 3000000.0, fres=(("2015-04-23", 124973750.0), ("2015-06-01", 121973750.0))) == 124974000.0
    ev = pl.DataFrame({"company_id": ["006211"], "especie": ["ON"], "data_ex": [D("2015-04-10")], "razao": [2.0]})
    assert corrigir(121974000.0, 3000000.0, ev=ev) == 121974000.0


def test_e02_distribuicao_quadro_adiantado_fica(tmp_path, monkeypatch):
    """Revisão do PR 128 (B2; 010960 FRE 57136): o quadro (2.529.419) já está na base do grupamento 0,02 com data ex em 01/06/2016, um dia depois da
    entrega, e a distribuição é a de antes (126,5 mi); o balanço levado até depois da data ex bate com o quadro, e a versão fica."""
    D = date.fromisoformat
    S = pl.String
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"DISTRIBUICAO_NO_RAD": True})
    fre_rad = pl.DataFrame({"company_id": ["010960"] * 2, "especie": ["ON", "PN"], "doc_id": ["57136"] * 2, "versao": [1, 1]},
                           schema={"company_id": S, "especie": S, "doc_id": S, "versao": pl.Int64})
    itr = pl.DataFrame({"company_id": ["010960"] * 2, "tipo_doc": ["ITR"] * 2, "doc_id": ["i"] * 2, "versao": [1, 1], "data_ref": [D("2016-03-31")] * 2,
                        "especie": ["ON", "PN"], "emitidas": [94450200.0, 32020750.0]})
    pac._RAD_CACHE.update({"r": (fre_rad, None, pl.DataFrame(schema={"id_rad": S, "decisao": S}), None), "dsd": [],
                           "ruins": [{"company_id": "010960", "ano_fre": "2016", "ID_Documento": "57136", "Versao": "1", "entrega": D("2016-05-31"),
                                      "Quantidade_Total_Acoes": 2529419.0, "total_implicito": 126471030.0, "dif_log_distribuicao": -3.9}]})
    for evs, sai in (({}, {("010960", "57136", 1)}), ({("010960", e_): [(D("2016-06-01"), 0.02)] for e_ in ("ON", "PN")}, set())):
        pac._EV_D225 = evs
        pac._RAD_CACHE["r"] = (fre_rad, None, pl.DataFrame(schema={"id_rad": S, "decisao": S}), None)
        pac._RAD_CACHE["ruins"] = [dict(pac._RAD_CACHE["ruins"][0])] if pac._RAD_CACHE["ruins"] else [{"company_id": "010960", "ano_fre": "2016", "ID_Documento": "57136",
                                   "Versao": "1", "entrega": D("2016-05-31"), "Quantidade_Total_Acoes": 2529419.0, "total_implicito": 126471030.0, "dif_log_distribuicao": -3.9}]
        assert pac._distribuicao_confirmada(itr) == sai


def test_e02_distribuicao_nao_tira_documento_com_leitura_curada(tmp_path, monkeypatch):
    """Ensaio do PR 152 (014524 FRE 69050): o quadro traz só a emissão, e um balanço novo confirma a distribuição; com leitura ou descarte curado das emitidas, a
    versão fica para a curadoria corrigir; o descarte só da tesouraria não a protege, e o FRE de outra companhia com o mesmo número continua julgado."""
    D, S = date.fromisoformat, pl.String
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"DISTRIBUICAO_NO_RAD": True})
    itr = pl.DataFrame({"company_id": ["014524"], "tipo_doc": ["ITR"], "doc_id": ["73441"], "versao": [1], "data_ref": [D("2017-09-30")], "especie": ["ON"], "emitidas": [204011012.0]})
    fre_rad = pl.DataFrame({"company_id": ["014524"], "especie": ["ON"], "doc_id": ["69050"], "versao": [1]}, schema={"company_id": S, "especie": S, "doc_id": S, "versao": pl.Int64})
    ruim = {"company_id": "014524", "ano_fre": "2017", "ID_Documento": "69050", "Versao": "1", "entrega": D("2017-10-10"), "Quantidade_Total_Acoes": 15833674.0,
            "total_implicito": 204011012.0, "dif_log_distribuicao": -2.56}
    curado = tmp_path / "curado.csv"
    pac._EV_D225 = {}
    for chave, companhia, campos, sai in ((None, None, "", True), ("LEITURAS_CURADAS", "014524", None, False), ("DESCARTES_CURADOS", "014524", "emitidas;tesouraria", False),
                                          ("DESCARTES_CURADOS", "014524", "tesouraria", True), ("LEITURAS_CURADAS", "000001", None, True)):
        for k in ("LEITURAS_CURADAS", "DESCARTES_CURADOS"):
            monkeypatch.setattr(sys.modules["comum"], k, curado if k == chave else None)
        curado.write_text("company_id,doc_id" + (f"\n{companhia},69050" if campos is None else f",campos\n{companhia},69050,{campos}") + "\n", "utf8")
        pac._RAD_CACHE.update({"r": (fre_rad, None, pl.DataFrame(schema={"id_rad": S, "decisao": S}), None), "dsd": [], "ruins": [dict(ruim)]})
        assert pac._distribuicao_confirmada(itr) == ({("014524", "69050", 1)} if sai else set())


def test_e02_versao_enet_com_17_3_da_ultima(tmp_path, monkeypatch):
    """Leitura da 012653 03/2014 (chave VERSOES_ENET_COM_17_3_DA_ULTIMA): a versão intermediária 34988 (entregue em 05/03/2014) recebe o 17.3 da última versão
    36049 com os eventos aprovados até a entrega; o evento aprovado depois não entra, e a versão que já tem 17.3 próprio não recebe outro."""
    D = date.fromisoformat
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"VERSOES_ENET_COM_17_3_DA_ULTIMA": True})
    dsd = pl.DataFrame({"company_id": ["012653"] * 3, "doc_id": ["36049", "36049", "777"], "aprov_ev": [D("2014-01-07"), D("2014-03-20"), D("2014-01-07")],
                        "especie": ["ON"] * 3, "q_antes": [316827563.0, 345102174.0, 1.0], "q_depois": [345102174.0, 1684897850.0, 2.0]})
    base = [("012653", "34988", "36049", D("2014-03-05")), ("012653", "777", "36049", D("2014-03-05"))]
    t = pac._17_3_da_ultima(dsd, base)
    assert t.rows() == [("012653", "34988", D("2014-01-07"), "ON", 316827563.0, 345102174.0)]


def test_e02_distribuicao_sem_fluxo_no_meio(tmp_path, monkeypatch):
    """Leitura B1 da revisão do PR 128 (018309, chave DISTRIBUICAO_SEM_FLUXO_NO_MEIO): o único balanço (ITR de 2020, em milhares) vem depois de aumentos de
    capital e bate com a distribuição por coincidência; com a chave ele não decide e a versão fica, com a causa; sem a chave, sai."""
    D = date.fromisoformat
    S = pl.String
    itr = pl.DataFrame({"company_id": ["018309"] * 2, "tipo_doc": ["ITR"] * 2, "doc_id": ["94448"] * 2, "versao": [1, 1], "data_ref": [D("2020-03-31")] * 2,
                        "data_pub": [D("2020-05-15")] * 2, "especie": ["ON", "PN"], "emitidas": [2204620569.0, 4453438.0]})
    fre_rad = pl.DataFrame({"company_id": ["018309"] * 2, "especie": ["ON", "PN"], "doc_id": ["2357"] * 2, "versao": [1, 1]},
                           schema={"company_id": S, "especie": S, "doc_id": S, "versao": pl.Int64})
    ruim = {"company_id": "018309", "ano_fre": "2010", "ID_Documento": "2357", "Versao": "1", "entrega": D("2010-08-31"), "Quantidade_Total_Acoes": 63850934.0,
            "total_implicito": 2221246.0, "dif_log_distribuicao": 3.36, "ON": 59397496.0, "PN": 4453438.0}
    for chave, sai in ((False, {("018309", "2357", 1)}), (True, set())):
        pac = _e02_pacote(tmp_path / str(chave), monkeypatch, dict(REGRAS_2_24) | {"DISTRIBUICAO_NO_RAD": True, "DISTRIBUICAO_SEM_FLUXO_NO_MEIO": chave})
        pac._EV_D225 = {}
        pac._FLUXOS_D42 = {("018309", "ON"): [(D("2013-07-01"), D("2014-05-30"), 1.8e9)]}
        pac._RAD_CACHE.update({"r": (fre_rad, None, pl.DataFrame(schema={"id_rad": S, "decisao": S}), None), "dsd": [], "ruins": [dict(ruim)]})
        assert pac._distribuicao_confirmada(itr) == sai
    assert "aumento ou redução de capital no meio" in pac._RAD_CACHE["r"][2]["decisao"][0]
    # prova _r29 (020370): o FRE que informa só o aumento (quadro = um aumento registrado) segue julgado pelo balanço, mesmo com o aumento no meio
    pac._FLUXOS_D42 = {("018309", "ON"): [(D("2010-07-01"), D("2010-08-31"), 59397496.0), (D("2013-07-01"), D("2014-05-30"), 1.8e9)]}
    pac._RAD_CACHE.update({"r": (fre_rad, None, pl.DataFrame(schema={"id_rad": S, "decisao": S}), None), "ruins": [dict(ruim)]})
    assert pac._distribuicao_confirmada(itr) == {("018309", "2357", 1)}
    # prova _r29b (020370 FRE 3961): o aumento tem data anterior à entrega, mas só um FRE posterior o registra; com data posterior, não conta
    for data_, so_aum in ((D("2010-07-01"), D("2011-02-16")), (D("2010-09-15"), None)):
        pac._FLUXOS_D42 = {("018309", "ON"): [(data_, D("2011-02-16"), 59397496.0), (data_, D("2011-05-30"), 59397496.0)]}
        assert pac._quadro_e_aumento("018309", ruim, D("2010-08-31")) == so_aum
    # um aumento antigo sozinho conta mesmo com mais de 12 aumentos depois dele (021300 FRE 33201)
    pac._FLUXOS_D42 = {("018309", "ON"): [(D("2009-01-01"), D("2010-06-30"), 59397496.0)] + [(date(2010, 1, k_), D("2010-06-30"), 1e9 * k_) for k_ in range(1, 15)]}
    assert pac._quadro_e_aumento("018309", ruim, D("2010-08-31")) == D("2010-06-30")
    # na soma, vale a entrega do último aumento a ser registrado
    pac._FLUXOS_D42 = {("018309", "ON"): [(D("2010-01-04"), D("2010-06-30"), 30000000.0), (D("2010-07-01"), D("2011-05-30"), 29397496.0)]}
    assert pac._quadro_e_aumento("018309", {**ruim, "PN": None, "ON": 59397496.0, "Quantidade_Total_Acoes": 5e6}, D("2010-08-31")) == D("2011-05-30")
    # revisão do PR 131 (A1): a saída que depende da exceção leva a mais tardia entre a entrega do balanço e a do FRE que registra o aumento
    for reg_, prova in ((D("2021-04-30"), D("2021-04-30")), (D("2011-02-16"), D("2020-05-15"))):
        pac._FLUXOS_D42 = {("018309", "ON"): [(D("2010-07-01"), reg_, 59397496.0), (D("2013-07-01"), D("2014-05-30"), 1.8e9)]}
        pac._RAD_CACHE.update({"r": (fre_rad, None, pl.DataFrame(schema={"id_rad": S, "decisao": S}), None), "ruins": [dict(ruim)]})
        assert pac._distribuicao_confirmada(itr) == {("018309", "2357", 1)}
        assert pac._tabela_distribuicao_rad().select("data_prova", "aumento_registrado_em").row(0) == (prova, reg_)
    assert pac._quadro_e_aumento("018309", {"ON": None, "PN": None, "Quantidade_Total_Acoes": 59397496.0 + 4453438.0}, D("2010-08-31")) is None


def test_distribuicao_rad_data_da_prova(tmp_path, monkeypatch):
    """Revisão do PR 128 (M1): a versão do RAD que sai pela distribuição grava o balanço que a confirma e a data da prova (entrega dele); no e04 da contemporânea,
    a linha entre a entrega do FRE e a da prova cuja seleção da âncora escolheria a versão tirada leva a data da prova."""
    D = date.fromisoformat
    S = pl.String
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"DISTRIBUICAO_NO_RAD": True})
    pac._EV_D225 = {}
    fre_rad = pl.DataFrame({"company_id": ["030000"] * 2, "especie": ["ON", "PN"], "doc_id": ["f1"] * 2, "versao": [1, 1]},
                           schema={"company_id": S, "especie": S, "doc_id": S, "versao": pl.Int64})
    itr = pl.DataFrame({"company_id": ["030000"] * 2, "tipo_doc": ["ITR"] * 2, "doc_id": ["i2"] * 2, "versao": [1, 1], "data_ref": [D("2016-06-30")] * 2,
                        "data_pub": [D("2016-08-12")] * 2, "especie": ["ON", "PN"], "emitidas": [100e6, 26e6]})
    pac._RAD_CACHE.update({"r": (fre_rad, None, pl.DataFrame(schema={"id_rad": S, "decisao": S}), None), "dsd": [],
                           "ruins": [{"company_id": "030000", "ano_fre": "2016", "ID_Documento": "f1", "Versao": "1", "entrega": D("2016-05-31"),
                                      "Quantidade_Total_Acoes": 2.52e6, "total_implicito": 126e6, "dif_log_distribuicao": -3.9, "ON": 2e6, "PN": 0.52e6}]})
    assert pac._distribuicao_confirmada(itr) == {("030000", "f1", 1)}
    t = pac._tabela_distribuicao_rad()
    assert t.select("doc_id", "data_pub", "prova_tipo", "prova_doc_id", "prova_data_ref", "data_prova", "ON").row(0) == (
        "f1", D("2016-05-31"), "ITR", "i2", D("2016-06-30"), D("2016-08-12"), 2e6)
    assert "confirmada pelo ITR i2" in pac._RAD_CACHE["r"][2]["decisao"][0]
    e04 = _modulo("e04_pacote", (PASTA / "etapas" / "e04_capitalizacao.py").read_text("utf8"), PASTA / "etapas" / "e04_capitalizacao.py")
    ext = [{"doc_id": "f1", "versao": 1, "tipo": "FRE", "ref": D("2016-05-31"), "pub": D("2016-05-31"), "descartado": False, "_prova": D("2016-08-12")}]
    docs = [{"doc_id": "i1", "versao": 1, "tipo": "ITR", "ref": D("2016-03-31"), "pub": D("2016-05-10"), "descartado": False}]
    assert e04.prova_distribuicao_rad(ext, docs, D("2016-06-30"), D("2016-06-30")) == D("2016-08-12")      # o FRE de 31/05 seria a âncora
    assert e04.prova_distribuicao_rad(ext, docs, D("2016-08-31"), D("2016-08-31")) is None                # a prova já foi entregue
    assert e04.prova_distribuicao_rad(ext, docs, D("2016-05-15"), D("2016-05-15")) is None                # o FRE ainda não foi entregue
    perto = docs + [{"doc_id": "i9", "versao": 1, "tipo": "ITR", "ref": D("2016-06-30"), "pub": D("2016-07-20"), "descartado": False}]
    assert e04.prova_distribuicao_rad(ext, perto, D("2016-07-31"), D("2016-07-31")) is None               # a seleção escolhe outro documento


def test_e02_fre_emitidas_com_o_17_3_e_a_distribuicao_do_rad(tmp_path, monkeypatch):
    """fre_emitidas com as duas chaves: a versão do RAD usa o próprio 17.3 (C6: quadro já depois do grupamento, 011258 FRE 3744 v5); a versão cujo total do
    quadro difere da distribuição sai só quando o ITR/DFP mais próximo, sem evento no meio, confirma a distribuição (016993 FRE 2295), e fica quando ele
    confirma o quadro (011258 FRE 4484, quadro certo e distribuição de antes do grupamento) ou quando não há balanço (prova _r27a do PR 128). O balanço vale a
    qualquer distância, levado pelos eventos do razão (016993: o único ITR/DFP vizinho é de 30/06/2012, 670 dias depois do FRE 2295; revisão do PR 128, A1), e em
    milhares conta multiplicado por mil (_r27e); quadro igual ao de depois de um evento do próprio 17.3 fica (011258 FRE 3744), o de antes não (016993)."""
    D = date.fromisoformat
    S = pl.String
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"C6_17_3_DO_RAD": True, "DISTRIBUICAO_NO_RAD": True, "VIZINHO_COM_QUADRO_DESATUALIZADO": True})
    linhas = [("011258", "3744", 5, D("2010-12-09"), D("2010-11-30"), 88695913.0, 21002999.0), ("016993", "2295", 1, D("2010-08-31"), D("1999-04-30"), 14705369591.0, 0.0),
              ("011258", "4484", 1, D("2011-03-31"), D("2010-12-03"), 88695913.0, 21002999.0), ("020000", "7", 1, D("2011-03-31"), D("2010-01-01"), 5e9, 0.0)]
    fre_rad = pl.DataFrame([{"company_id": c_, "especie": e_, "tipo_doc": "FRE", "doc_id": d_, "versao": v_, "data_ref": en_, "data_pub": en_, "emitidas": q_,
                             "tipo_capital": "Capital Integralizado", "ano_fre": 2010, "aprov": au_, "valor_capital": None}
                            for c_, d_, v_, en_, au_, on_, pn_ in linhas for e_, q_ in (("ON", on_), ("PN", pn_))],
                           schema={"company_id": S, "especie": S, "tipo_doc": S, "doc_id": S, "versao": pl.Int64, "data_ref": pl.Date, "data_pub": pl.Date,
                                   "emitidas": pl.Float64, "tipo_capital": S, "ano_fre": pl.Int32, "aprov": pl.Date, "valor_capital": pl.Float64})
    reg0 = pl.DataFrame(schema={"id_rad": S, "decisao": S})
    ruim = lambda c_, d_, en_, tot_, ti_: {"company_id": c_, "ano_fre": "2010", "ID_Documento": d_, "Versao": "1", "entrega": en_, "Quantidade_Total_Acoes": tot_,
                                          "total_implicito": ti_, "dif_log_distribuicao": math.log(tot_ / ti_)}
    itr = pl.DataFrame({"company_id": ["016993", "016993", "011258", "011258"], "tipo_doc": ["ITR"] * 4, "doc_id": ["i1", "i1", "i2", "i2"], "versao": [1] * 4,
                        "data_ref": [D("2012-06-30")] * 2 + [D("2011-03-31")] * 2, "especie": ["ON", "PN", "ON", "PN"],
                        "emitidas": [350.832, 36596.538, 88695913.0, 21002999.0]})        # 016993: ITR em milhares
    pac._RAD_CACHE.update({"r": (fre_rad, None, reg0, None), "autorizados": [], "itr": (itr, None),
                           "dsd": [{"company_id": "011258", "doc_id": "3744", "versao": 5, "aprov_ev": D("2010-12-03"), "ON_a": 886959131950.0, "PN_a": 210029997060.0,
                                    "ON_d": 88695913.0, "PN_d": 21002999.0},
                                   {"company_id": "016993", "doc_id": "2295", "versao": 1, "aprov_ev": D("2007-07-26"), "ON_a": 14705369591.0, "PN_a": 0.0,
                                    "ON_d": 14705370.0, "PN_d": 0.0}],
                           "com_173": {("011258", "3744", 5), ("016993", "2295", 1)},
                           "ruins": [ruim("016993", "2295", D("2010-08-31"), 14705369591.0, 36947363.0), ruim("011258", "4484", D("2011-03-31"), 109698912.0, 1.0969e12),
                                     ruim("020000", "7", D("2011-03-31"), 5e9, 1e6), {**ruim("011258", "3744", D("2010-12-09"), 109698912.0, 1.0969e12), "Versao": "5"}]})
    cap = pl.DataFrame(schema={k: S for k in ("company_id", "ano_fre", "Tipo_Capital", "Data_Autorizacao_Aprovacao", "data_entrega", "ID_Documento", "Versao",
                                              "Quantidade_Total_Acoes", "Quantidade_Acoes_Ordinarias", "Quantidade_Acoes_Preferenciais", "Valor_Capital")})
    dist = pl.DataFrame(schema={k: S for k in ("company_id", "ano_fre", "Quantidade_Total_Acoes_Circulacao", "Percentual_Total_Acoes_Circulacao")})
    desd = pl.DataFrame(schema={k: S for k in ("company_id", "ID_Documento", "Data_Aprovacao", "Quantidade_Acoes_Ordinarias_Antes_Aprovacao",
                                               "Quantidade_Acoes_Preferenciais_Antes_Aprovacao", "Quantidade_Acoes_Ordinarias_Depois_Aprovacao",
                                               "Quantidade_Acoes_Preferenciais_Depois_Aprovacao")})

    class _E:
        def ler_v2(self, nome):
            return {"fre_capital": cap, "fre_distribuicao": dist, "fre_desdobramento": desd}[nome]
    out, ruins = pac.fre_emitidas(_E())
    t = out.filter(pl.col("doc_id") == "3744", pl.col("especie") == "ON")
    assert (t["evento_pos_aprovado_em"][0], round(t["evento_pos_razao"][0], 6)) == (D("2010-12-03"), 1e-4)
    assert sorted(out["doc_id"].unique().to_list()) == ["3744", "4484", "7"]          # 2295 sai; 4484 (balanço confirma o quadro) e 7 (sem balanço) ficam
    assert ruins["ID_Documento"].to_list() == ["2295"]
    assert pac._RAD_CACHE["r"][2].filter(pl.col("decisao").str.starts_with("mantido")).height == 3          # 3744: quadro explicado pelo próprio 17.3


def test_e04_marcas_fre_posterior(tmp_path, monkeypatch):
    """Revisão do PR 117 (N4) e do PR 121 (B1, B2): a marca de prova posterior vale só quando o FRE desmentido é um dos que só a principal tira no corte
    vigente e a seleção da âncora com os FRE que só a principal tira o escolhe; a de confirmação posterior, quando a âncora é o próprio FRE confirmado depois."""
    _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"FRE_DESMENTIDO_PELO_SEGUINTE": True})
    e04 = _modulo("e04_pacote", (PASTA / "etapas" / "e04_capitalizacao.py").read_text("utf8"), PASTA / "etapas" / "e04_capitalizacao.py")
    D = date.fromisoformat
    des = [(D("2020-01-31"), D("2020-05-10"), "f1", D("2020-01-31"))]
    sop = ([D("2020-01-31"), D("2020-03-31")], [{"f1"}, set()])
    m = e04.marcas_fre_posterior(des, [], sop, D("2020-02-29"), {"f1"}, {"i0"})
    assert (m["fre_desmentido_prova_posterior"], m["fre_desmentido_data_prova"]) == (True, D("2020-05-10"))
    assert not e04.marcas_fre_posterior(des, [], sop, D("2020-02-29"), {"i9"}, {"i9"})["fre_desmentido_prova_posterior"]   # a seleção escolheria outro
    assert not e04.marcas_fre_posterior(des, [], sop, D("2020-04-30"), {"f1"}, {"i0"})["fre_desmentido_prova_posterior"]   # o próprio corte já o tira
    assert not e04.marcas_fre_posterior(des, [], None, D("2020-02-29"), {"f1"}, {"i0"})["fre_desmentido_prova_posterior"]  # companhia sem registro
    assert not e04.marcas_fre_posterior(des, [], sop, D("2020-05-31"), {"f1"}, {"i0"})["fre_desmentido_prova_posterior"]   # depois da prova
    conf = [(D("2021-01-31"), D("2021-05-10"), "r4")]
    c = e04.marcas_fre_posterior([], conf, None, D("2021-02-28"), set(), {"r4"})
    assert (c["fre_confirmacao_posterior"], c["fre_data_confirmacao"]) == (True, D("2021-05-10"))
    assert not e04.marcas_fre_posterior([], conf, None, D("2021-02-28"), set(), {"i5"})["fre_confirmacao_posterior"]      # âncora é outro documento
    # documento depois retificado (008672 08/2022): FRE que o registro do corte tira e a principal mantém, âncora da linha, com a entrega da última versão
    soc = ([D("2022-08-31"), D("2022-09-30")], [{"119201": D("2022-09-13")}, {}])
    r = e04.marcas_fre_posterior([], [], None, D("2022-08-31"), set(), {"119201"}, soc)
    assert (r["fre_mantido_por_informacao_posterior"], r["fre_data_informacao_posterior"]) == (True, D("2022-09-13"))
    assert not e04.marcas_fre_posterior([], [], None, D("2022-09-30"), set(), {"119201"}, soc)["fre_mantido_por_informacao_posterior"]
    assert not e04.marcas_fre_posterior([], [], None, D("2022-08-31"), set(), {"i7"}, soc)["fre_mantido_por_informacao_posterior"]
    # sem retificação identificada: a data é o primeiro corte seguinte em que o registro do corte já não tira o FRE
    soc2 = ([D("2023-09-30"), D("2023-10-31"), D("2023-11-30")], [{"f9": None}, {"f9": None}, {}])
    r2 = e04.marcas_fre_posterior([], [], None, D("2023-09-30"), set(), {"f9"}, soc2)
    assert (r2["fre_mantido_por_informacao_posterior"], r2["fre_data_informacao_posterior"]) == (True, D("2023-11-30"))
    # revisão do PR 123 (B1): FRE confirmado depois leva a data exata da confirmação
    r3 = e04.marcas_fre_posterior([], [(D("2023-09-15"), D("2023-11-07"), "f9")], None, D("2023-09-30"), set(), {"f9"}, soc2)
    assert (r3["fre_data_informacao_posterior"], r3["fre_data_confirmacao"]) == (D("2023-11-07"), D("2023-11-07"))

def test_e04_tesouraria_da_serie_das_emitidas(tmp_path, monkeypatch):
    """Chave TESOURARIA_DA_SERIE_DAS_EMITIDAS (E5ac): a posição seguinte só entra quando muda a mesma quantidade em que as emitidas da linha diferem das do documento da
    tesouraria. Números da 011312 (ações novas em tesouraria) e de um cancelamento, com e sem evento de ações no meio."""
    _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"TESOURARIA_DA_SERIE_DAS_EMITIDAS": True})
    e04 = _modulo("e04_pacote", (PASTA / "etapas" / "e04_capitalizacao.py").read_text("utf8"), PASTA / "etapas" / "e04_capitalizacao.py")
    D = date.fromisoformat

    def doc(id_, ref, pub, q, **k):
        return {"doc_id": id_, "ref": D(ref), "ref_sel": D(ref), "pub": D(pub), "q": q, "tipo": "ITR", "versao": 1, "descartado": False, **k}

    def regra(anc, ta, emit, tes, eventos=(), a="2021-05-31", conv=(), fluxos=()):
        em = e04.MQ.Empresa(list(eventos), list(fluxos), list(conv), [], [])
        q = sum(e04.MQ.projetar(em, "ON", anc["q"], anc["ref"], D("2021-05-28"), D(a), "emit", None, prova=D(a))[0].values())
        r = e04.tesouraria_da_serie_das_emitidas(em, "ON", q, anc, ta, emit, [ta, *tes], D(a), D("2021-05-28"))
        return r["doc_id"] if r is not None else None
    itr1, fre = doc("itr1", "2021-03-31", "2021-05-12", 5796.478e6), doc("fre", "2021-05-28", "2021-05-28", 6440.497e6)
    t1, t2 = doc("itr1", "2021-03-31", "2021-05-12", 0.03e6), doc("itr2", "2021-06-30", "2021-08-11", 644.02e6)
    assert regra(fre, t1, [itr1, fre], [t2]) == "itr2"
    # aumento de capital comum: a tesouraria não se move; ou move outra quantidade
    assert regra(fre, t1, [itr1, fre], [dict(t2, q=0.03e6)]) is None
    assert regra(fre, t1, [itr1, fre], [dict(t2, q=500e6)]) is None
    # vale a primeira posição seguinte, e não outra adiante que coincida; nem posição a mais de 400 dias, nem estado que deixou de valer
    assert regra(fre, t1, [itr1, fre], [dict(t2, doc_id="itr2", q=0.03e6), doc("itr3", "2021-09-30", "2021-11-10", 644.02e6)]) is None
    assert regra(fre, t1, [itr1, fre], [doc("dfp", "2022-12-31", "2023-03-30", 644.02e6)]) is None
    assert regra(fre, t1, [itr1, fre], [dict(t2, estado_ate=D("2021-09-01"))]) is None
    # mesmo documento, ou documento da tesouraria sem emitidas: não há o que comparar
    assert regra(itr1, t1, [itr1, fre], [t2]) is None
    assert regra(fre, t1, [fre], [t2]) is None
    # cancelamento: o FRE já tirou as ações das emitidas, e o ITR ainda as mostra em tesouraria
    e0, f0 = doc("i", "2021-03-31", "2021-05-12", 1000e6), doc("f", "2021-05-28", "2021-05-28", 900e6)
    ti, tj = doc("i", "2021-03-31", "2021-05-12", 100e6), doc("j", "2021-06-30", "2021-08-11", 0.0)
    assert regra(f0, ti, [e0, f0], [tj]) == "j"
    # revisão do PR 134 (A1): âncora depois da linha, já sem as ações canceladas; o cancelamento registrado volta às emitidas da linha, que está na série antiga
    depois, red = doc("f", "2021-06-20", "2021-06-20", 900e6), [(D("2021-06-10"), "ON", -100e6, D("2021-06-20"))]
    assert regra(depois, ti, [e0, depois], [tj], a="2021-07-31", fluxos=red) is None
    assert regra(depois, ti, [e0, depois], [tj], a="2021-07-31") == "j"
    # diferença de até 1% não é julgada
    assert regra(dict(f0, q=992e6), dict(ti, q=8e6), [e0, f0], [tj]) is None
    # grupamento de 10 para 1 depois da data da linha: a posição seguinte volta à base da linha
    grup = [(D("2021-06-15"), "ON", 0.1, D("2021-06-10"))]
    assert regra(fre, t1, [itr1, fre], [dict(t2, q=64.402e6)], grup) == "itr2"
    assert regra(fre, t1, [itr1, fre], [t2], grup) is None
    # evento entre a tesouraria e a linha ainda não comprovado em a: não julga
    tarde = [(D("2021-04-15"), "ON", 0.1, D("2021-07-10"))]
    assert regra(dict(fre, q=644.0497e6), t1, [itr1, fre], [dict(t2, q=64.402e6)], tarde) is None
    # conversão entre espécies no meio: não julga
    assert regra(fre, t1, [itr1, fre], [t2], conv=[(D("2021-06-10"), "PN", "ON", 1.0, None, None)]) is None


def test_motor_conversao_parcial_desfeita():
    """Chave CONVERSAO_PARCIAL_DESFEITA (revisão do PR 144, A1): para trás, a conversão parcial com quantidade e razão se desfaz; sem uma delas, a espécie fica indeterminada."""
    mq = _modulo("motor_pacote", (PASTA / "etapas" / "motor_quantidades.py").read_text("utf8"), PASTA / "etapas" / "motor_quantidades.py")
    D = date.fromisoformat

    def q(esp, q0, conv=("ON", "PN", 1.0, 1627706.0), liga=True, r="2020-03-31", d="2019-12-31", eventos=(), classes=(), transf=None, kind="emit", pv="2020-03-25"):
        em = mq.Empresa([(D(t), c, z, D(t)) for t, c, z in eventos], [], [(D("2020-03-24"), *conv, D(pv))], [], [(D("2018-01-01"), dict(classes))] if classes else [])
        em.desfaz_conversao = liga
        st, inf = mq.projetar(em, esp, q0, D(r), D(d), D("2020-06-30"), kind, transf, prova=D("2020-06-30"))
        return {c: round(v, 4) for c, v in st.items()}, inf["indeterminado"], inf["n_conversoes_desfeitas"]
    # 021636: do ITR de 31/03/2020 para 12/2019
    assert q("ON", 31352518.0) == ({"ON": 32980224.0}, False, 1) and q("PN", 10367206.0) == ({"PN": 8739500.0}, False, 1)
    assert q("ON", 31352518.0, liga=False)[1:] == q("PN", 10367206.0, liga=False)[1:] == (True, 0)
    # a companhia só tem PNA: com o destino na letra, desfaz; com "PN", a classe não está no estado e fica indeterminada (E5at)
    assert q("PN", 10367206.0, ("ON", "PNA", 1.0, 1627706.0), classes={"PNA": 1.0}) == ({"PNA": 8739500.0}, False, 1)
    assert q("PN", 10367206.0, classes={"PNA": 1.0}) == ({"PNA": 10367206.0}, True, 0)
    # ida e volta, com a razão e um desdobramento depois da conversão
    conv, ev = ("PN", "ON", 0.9, 100.0), [("2020-03-28", "ON", 2.0), ("2020-03-28", "PN", 2.0)]
    ida = lambda e, q0, t=None: q(e, q0, conv, r="2019-12-31", d="2020-03-31", eventos=ev, transf=t)[0][e]
    pn, on = ida("PN", 1000.0), ida("ON", 500.0, {(D("2020-03-24"), "conversao", "ON"): 90.0})
    assert (pn, on) == (1800.0, 1180.0) and q("PN", pn, conv, eventos=ev)[0] == {"PN": 1000.0} and q("ON", on, conv, eventos=ev)[0] == {"ON": 500.0}
    # sem quantidade, sem razão, destino menor que o recebido ou classe de destino fora do estado: indeterminada
    for esp, q0, c in (("ON", 9.0, ("PN", "ON", 1.0, None)), ("ON", 9.0, ("PN", "ON", None, 5.0)), ("ON", 9.0, ("PN", "ON", 1.0, 50.0)), ("PN", 9.0, ("PN", "ON", None, 5.0))):
        assert q(esp, q0, c) == ({esp: 9.0}, True, 0), c
    assert q("PN", 100.0, ("ON", "PN", 1.0, 5.0), classes={"PNA": 0.7, "PNB": 0.3}) == ({"PNA": 70.0, "PNB": 30.0}, True, 0)
    # a origem sem divisão em classes reparte; a tesouraria não adere à conversão parcial; a não comprovada não entra
    assert q("PN", 100.0, ("PN", "ON", 1.0, 10.0), classes={"PNA": 0.7, "PNB": 0.3}) == ({"PNA": 77.0, "PNB": 33.0}, False, 1)
    assert q("ON", 50.0, kind="tes") == ({"ON": 50.0}, False, 0) and q("ON", 50.0, pv="2020-07-31") == ({"ON": 50.0}, False, 0)


def test_e04_conversao_curada_com_classe_que_nao_existe(tmp_path, monkeypatch):
    """Revisão do PR 144 (E5at): a classe da linha curada tem de existir nos documentos da companhia na data; "PN" de origem é a espécie inteira."""
    m, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    v, cl = D("2020-03-24"), {"A": [(D("2011-05-11"), {"PNA": 10.0, "PNB": 5.0}), (D("2021-05-14"), {"PNA": 10.0})]}
    f = lambda co, cd, cid="A", d=v: m.conversoes_sem_classe([(cid, d, co, cd)], cl)
    assert f("ON", "PN") == [("A", v, "ON", "PN", ["PNA"])] and f("PNB", "ON") and not f("ON", "PNA") and not f("PN", "ON") and not f("PNA", "ON")
    assert not f("PNB", "ON", d=D("2012-01-01")) and not f("ON", "PN", cid="sem documento de classes")


def test_motor_evento_de_classe_uma_vez():
    """Chave EVENTO_DE_CLASSE_UMA_VEZ (E5ah): sem a divisão da PN em classes, o mesmo ato registrado em duas classes multiplica a espécie uma vez."""
    mq = _modulo("motor_pacote", (PASTA / "etapas" / "motor_quantidades.py").read_text("utf8"), PASTA / "etapas" / "motor_quantidades.py")
    D = date.fromisoformat

    def q(eventos, uma_vez=True, classes=(), q0=1000.0, r="2018-09-27", d="2020-03-31", esp="PN", a="2020-03-31"):
        em = mq.Empresa([(D(t), c, z, D(p)) for t, c, z, p in eventos], [], [], [], [(D("2018-01-01"), dict(classes))] if classes else [])
        em.evento_uma_vez = uma_vez
        st, inf = mq.projetar(em, esp, q0, D(r), D(d), D(a), "emit", None, prova=D(a))
        return round(sum(st.values()), 4), inf["n_eventos_repetidos"]
    # 021636: grupamento de 10 para 1 na PN (17.3 do FRE) e na unit (curado)
    par = [("2018-11-22", "PN", 0.10000343, "2018-11-22"), ("2018-11-22", "UNT", 0.1, "2018-11-22")]
    assert q(par, False) == (10.0003, 0) and q(par) == (100.0034, 1)
    # projeção para trás: desfaz uma vez
    assert q(par, q0=100.00343, r="2020-03-31", d="2018-09-27") == (1000.0, 1)
    # 021490: datas a 7 dias; 012696 e 014320: PNA e PNB
    assert q([("2019-04-22", "UNT", 1.065, "2019-04-01"), ("2019-04-29", "PN", 1.065, "2019-04-01")]) == (1065.0, 1)
    ab = [("2019-07-28", "PNA", 40.0, "2019-07-01"), ("2019-07-28", "PNB", 40.0, "2019-07-01")]
    assert q(ab) == (40000.0, 1)
    # com a divisão em classes, cada evento segue na sua classe
    assert q(ab, classes={"PNA": 0.7, "PNB": 0.3}) == q(ab, False, classes={"PNA": 0.7, "PNB": 0.3}) == (40000.0, 0)
    # revisão do PR 138 (A1): com a divisão, a classe que o documento não traz, a unit ou o evento da PN inteira também não repetem o ato nas classes já alcançadas
    dois = {"PNA": 0.7, "PNB": 0.3}

    def dia(*cs):
        return [("2019-06-06", c_, 0.1, "2019-06-01") for c_ in cs]
    for cs in (("PNA", "PNB", "PNC"), ("PNA", "PNB", "UNT"), ("UNT", "PNA", "PNB"), ("PNC", "PNA", "PNB"), ("PN", "PNA"), ("PNA", "PN")):
        assert q(dia(*cs), classes=dois)[0] == 100.0 and q(dia(*cs), q0=100.0, r="2020-03-31", d="2018-09-27", classes=dois)[0] == 1000.0, cs
    assert q(dia("PNA", "PNB"), classes=dois) == (100.0, 0) and q(dia("PNA"), classes=dois) == (370.0, 0)
    # atos diferentes: razão ou data diferente, ou a mesma classe, seguem os dois
    assert q([("2019-07-28", "PNA", 40.0, "2019-07-01"), ("2019-07-28", "PNB", 2.0, "2019-07-01")]) == (80000.0, 0)
    assert q([("2019-04-22", "UNT", 1.04, "2019-04-01"), ("2019-05-29", "PN", 1.04, "2019-04-01")]) == (1081.6, 0)
    assert q([("2019-04-22", "PN", 1.04, "2019-04-01"), ("2019-04-23", "PN", 1.04, "2019-04-01")]) == (1081.6, 0)
    # um dos dois ainda não comprovado na data: vale o outro
    assert q([par[0], (*par[1][:3], "2020-06-30")]) == (100.0034, 0)


def test_e02_acumulado_da_especie_com_um_ato_em_duas_classes(tmp_path, monkeypatch):
    """Revisão do PR 138 (A2): 011398, grupamento de 100 para 1 na PNA em 19/01/2015 e na PNB em 20/01/2015: o acumulado da PN é 0,01, e não 0,0001."""
    import polars as pl
    D = date.fromisoformat
    linhas = [("a", "PNA", "2015-01-19", 0.01), ("a", "PNB", "2015-01-20", 0.01), ("a", "ON", "2015-01-19", 0.01), ("b", "PNA", "2022-04-22", 1.1), ("b", "PNB", "2022-04-25", 1.0999999),
              ("c", "PNA", "2015-01-19", 0.01), ("c", "PNB", "2015-02-20", 0.01), ("d", "PN", "2015-01-19", 2.0), ("d", "PN", "2015-01-20", 2.0), ("e", "PNA", "2015-01-19", 2.0), ("e", "PNB", "2015-01-19", 2.0)]
    comp = pl.DataFrame([(c, k, D(d), r) for c, k, d, r in linhas], schema=["company_id", "classe", "data_ex", "razao_composta"], orient="row")

    class Falsa:
        def ler_dado(self, nome):
            return comp
    for chave, esperado in ((True, {"a": 0.01, "b": 1.1, "c": 0.0001, "d": 4.0, "e": 2.0}), (False, {"a": 0.0001, "b": 1.21, "c": 0.0001, "d": 4.0, "e": 2.0})):
        (tmp_path / str(chave)).mkdir()
        pac = _e02_pacote(tmp_path / str(chave), monkeypatch, dict(REGRAS_2_24) | {"EVENTO_DE_CLASSE_UMA_VEZ": chave})
        ev = pac.eventos_especie(Falsa())[0]
        pn = {c: ev.filter(pl.col("company_id") == c, pl.col("especie") == "PN")["razao"].product() for c in "abcde"}
        assert pn == pytest.approx(esperado, rel=1e-6)
        assert ev.filter(pl.col("especie") == "ON").height == 1


def test_e04_tesouraria_sem_o_cancelado(tmp_path, monkeypatch):
    """Chave TESOURARIA_SEM_O_CANCELADO (E5ad): cancelamento provado por ato, seguido de recompra. A tesouraria antiga perde a queda das emitidas; sem ato, só a marca."""
    _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"TESOURARIA_SEM_O_CANCELADO": True})
    e04 = _modulo("e04_pacote", (PASTA / "etapas" / "e04_capitalizacao.py").read_text("utf8"), PASTA / "etapas" / "e04_capitalizacao.py")
    D = date.fromisoformat
    d, a = D("2021-05-28"), D("2021-05-31")

    def doc(id_, ref, q):
        return {"doc_id": id_, "ref": D(ref), "ref_sel": D(ref), "pub": D(ref), "q": q, "tipo": "ITR", "versao": 1, "descartado": False}

    def regra(anc_q, tes_q, curados, eventos=()):
        em = e04.MQ.Empresa(list(eventos), [], [], [], [])
        itr, fre, ta = doc("i", "2021-03-31", 1000e6), doc("f", "2021-05-28", anc_q), doc("i", "2021-03-31", tes_q)
        q, c = e04.tesouraria_sem_o_cancelado(em, "ON", anc_q, fre, ta, [itr, fre], curados, a, d)
        return (round(q) if q is not None else None), (c["doc"] if isinstance(c, dict) else c)

    def ato(q, ref="2021-03-31", doc_="ato", entrega="2021-05-10", ate=None):
        return {"ref": D(ref), "q": q, "doc": doc_, "entrega": D(entrega), "ate": D(ate) if ate else None}
    assert regra(960e6, 50e6, [ato(40e6)]) == (10e6, "ato")
    # a quantidade do ato bate a 0,5%; a tesouraria cai o mesmo que as emitidas, e a circulação é a do documento da tesouraria (950 mi)
    assert regra(960e6, 50e6, [ato(40.1e6)]) == (10e6, "ato")
    # ato maior que a queda: a companhia emitiu ações no meio (020931 2013-10), e sai da tesouraria a quantidade do ato, se já entregue e se cabe nela
    assert regra(960e6, 50e6, [ato(45e6)]) == (5e6, "ato")
    assert regra(960e6, 50e6, [ato(45e6, entrega="2021-06-10")]) == regra(960e6, 50e6, [ato(60e6)]) == (None, "sem_ato")
    # soma de dois atos (014460, 016101): só vale igual à queda; com só o primeiro cancelamento nas emitidas, tiraria demais
    assert regra(960e6, 50e6, [ato(45e6, doc_="1;2")]) == (None, "sem_ato") and regra(960e6, 50e6, [ato(40e6, doc_="1;2")]) == (10e6, "1;2")
    # ato menor que a queda não a explica
    assert regra(960e6, 50e6, [ato(35e6)]) == (None, "sem_ato")
    # sem ato, ou com o ato de outra posição de tesouraria: fica como está, com a marca
    assert regra(960e6, 50e6, []) == regra(960e6, 50e6, [ato(40e6, ref="2020-12-31")]) == (None, "sem_ato")
    # dois cancelamentos sobre a mesma posição: vale o total que bate com a queda
    assert regra(960e6, 50e6, [ato(15e6, doc_="so_o_primeiro"), ato(40e6, doc_="os_dois"), ato(45e6, doc_="maior")]) == (10e6, "os_dois")
    # queda um pouco acima da tesouraria (arredondamento) não a deixa negativa; sem ato, a queda que não cabe nela, o aumento e a diferença de até 1% não levam marca
    assert regra(960e6, 39.9e6, [ato(40e6)]) == (0, "ato")
    assert regra(960e6, 30e6, []) == regra(1040e6, 50e6, [ato(40e6)]) == regra(992e6, 50e6, []) == (None, None)
    # revisão do PR 152 (M2): o ato igual à queda vale abaixo de 1% e também quando a companhia comprou mais antes de cancelar tudo (023825 05/2025)
    assert regra(992e6, 50e6, [ato(8e6)]) == (42e6, "ato") and regra(960e6, 30e6, [ato(40e6)]) == (0, "ato")
    # e vale para a tesouraria de posição posterior à curada e anterior ao ato (022020 05/2016), nunca para a de depois dele nem para a anterior à curada
    assert regra(960e6, 50e6, [ato(40e6, ref="2020-12-31", ate="2021-05-10")]) == (10e6, "ato")
    assert regra(960e6, 50e6, [ato(40e6, ref="2020-12-31", ate="2021-03-31")]) == regra(960e6, 50e6, [ato(40e6, ref="2021-04-30", ate="2021-05-10")]) == (None, "sem_ato")
    # M3 e M4: ato maior que a queda vale abaixo de 1% se a queda é pelo menos metade dele (020990 12/2022); a marca alcança a queda de até 1,25 vez a tesouraria (022020 08/2015)
    assert regra(992e6, 50e6, [ato(9e6)]) == (41e6, "ato") and regra(992e6, 50e6, [ato(17e6)]) == (None, None)
    assert regra(960e6, 35e6, []) == regra(960e6, 32e6, []) == (None, "sem_ato") and regra(960e6, 31.9e6, []) == (None, None)
    # desdobramento de 2 para 1 entre a tesouraria e a linha: o curado está na base da referência da tesouraria, e a posição devolvida também
    assert regra(1920e6, 50e6, [ato(40e6)], [(D("2021-04-15"), "ON", 2.0, D("2021-04-10"))]) == (10e6, "ato")


def test_e02_fre_desmentido_pelo_itr_dfp_seguinte(tmp_path, monkeypatch):
    """Cartão de 20/12/2026 ("Fora se o seguinte desmente"): o FRE que muda a quantidade e não é repetido pelo primeiro ITR/DFP entregue até 200 dias depois,
    que repete a antiga, fica fora com a data da prova; os outros casos não mudam."""
    pac = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"FRE_DESMENTIDO_PELO_SEGUINTE": True, "FRE_SO_O_AUMENTO": True})
    D = date.fromisoformat
    kd = ["company_id", "tipo_doc", "doc_id", "versao"]
    linhas = []

    def doc(cid, tipo, did, pub, on, pn=0.0, ref=None, aprov="2019-12-31"):
        for e_, q_ in (("ON", on), ("PN", pn)):
            linhas.append({"company_id": cid, "tipo_doc": tipo, "doc_id": did, "versao": 1, "especie": e_, "data_pub": D(pub), "data_ref": D(ref or pub), "emitidas": q_,
                           "data_autorizacao_17_1": D(aprov) if tipo == "FRE" and aprov else None})
    doc("A", "ITR", "a1", "2019-11-10", 100.0, 50.0)
    doc("A", "FRE", "a2", "2020-01-31", 150.0, 50.0)
    doc("A", "ITR", "a3", "2020-05-10", 100.0, 50.0)      # desmente: repete a antiga em todas as espécies
    doc("B", "ITR", "b1", "2019-11-10", 100.0)
    doc("B", "FRE", "b2", "2020-01-31", 150.0)
    doc("B", "ITR", "b3", "2020-05-10", 150.0)            # repete o FRE: fica
    doc("C", "ITR", "c1", "2019-11-10", 100.0)
    doc("C", "FRE", "c2", "2020-01-31", 150.0)
    doc("C", "ITR", "c3", "2020-09-30", 100.0)            # o primeiro ITR/DFP passa de 200 dias: fica
    doc("D", "ITR", "d1", "2019-11-10", 100.0)
    doc("D", "FRE", "d2", "2020-01-31", 150.0)
    doc("D", "ITR", "d3", "2020-05-10", 120.0)            # nenhum dos dois: fica
    doc("E", "ITR", "e1", "2019-11-10", 150000.0)
    doc("E", "FRE", "e2", "2020-01-31", 150.0)
    doc("E", "ITR", "e3", "2020-05-10", 150000.0)         # bate com o FRE em escala de mil (N1): não desmente
    doc("F", "ITR", "f1", "2019-11-10", 100.0)
    doc("F", "FRE", "f2", "2020-01-31", 100.0)
    doc("F", "ITR", "f3", "2020-05-10", 100.0)            # o FRE não muda a quantidade: fica
    # 2ª prova do PR 117: balanço de referência anterior à aprovação do capital no FRE não prova; o primeiro posterior decide
    doc("G", "ITR", "g1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("G", "FRE", "g2", "2020-01-31", 150.0, aprov="2020-01-15")
    doc("G", "DFP", "g3", "2020-03-20", 100.0, ref="2019-12-31")     # referência antes da aprovação: não prova
    doc("G", "ITR", "g4", "2020-05-10", 150.0, ref="2020-03-31")     # o primeiro que podia trazer o aumento confirma: fica
    doc("H", "ITR", "h1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("H", "FRE", "h2", "2020-01-31", 150.0, aprov="2020-01-15")
    doc("H", "DFP", "h3", "2020-03-20", 150.0, ref="2019-12-31")
    doc("H", "ITR", "h4", "2020-05-10", 100.0, ref="2020-03-31")     # o primeiro posterior à aprovação desmente: sai, provado por h4
    doc("I", "ITR", "i1", "2019-11-10", 100.0)
    doc("I", "FRE", "i2", "2020-01-31", 150.0, aprov=None)           # sem data de aprovação: sem prova possível, fica
    doc("I", "ITR", "i3", "2020-05-10", 100.0)
    # 3ª prova do PR 117: balanço de referência entre a aprovação e a entrega do FRE não prova
    doc("L", "ITR", "l1", "2019-08-10", 100.0, ref="2019-06-30")
    doc("L", "FRE", "l2", "2020-05-31", 150.0, aprov="2020-01-15")
    doc("L", "ITR", "l3", "2020-08-10", 100.0, ref="2020-03-31")     # referência antes da entrega: não prova, fica
    # 4ª prova: balanço entre a aprovação e a entrega que repete o FRE confirma, mesmo que o seguinte à entrega repita o anterior (011312/106730)
    doc("N", "ITR", "n1", "2019-08-10", 100.0, ref="2019-06-30")
    doc("N", "FRE", "n2", "2020-05-31", 150.0, aprov="2020-01-15")
    doc("N", "ITR", "n3", "2020-06-10", 150.0, ref="2020-03-31")
    doc("N", "ITR", "n4", "2020-08-10", 100.0, ref="2020-06-30")
    # revisão (A1): a reapresentação do FRE errado, antes do ITR/DFP, não compara com a primeira versão: as duas saem
    doc("P", "ITR", "p1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("P", "FRE", "p2", "2020-01-31", 150.0, aprov="2020-01-15")
    doc("P", "FRE", "p3", "2020-02-20", 150.0, aprov="2020-01-15")
    doc("P", "ITR", "p4", "2020-05-10", 100.0, ref="2020-03-31")
    # revisão (A2): o FRE seguinte repete, com a mesma aprovação, o número já desmentido: fora desde a entrega, com a prova do anterior;
    # o que o ITR/DFP seguinte confirma fica
    doc("Q", "ITR", "q1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("Q", "FRE", "q2", "2020-01-31", 150.0, aprov="2020-01-15")
    doc("Q", "ITR", "q3", "2020-05-10", 100.0, ref="2020-03-31")
    doc("Q", "FRE", "q4", "2021-01-31", 150.0, aprov="2020-01-15")     # sem ITR/DFP seguinte: sai pela prova do q2
    doc("R", "ITR", "r1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("R", "FRE", "r2", "2020-01-31", 150.0, aprov="2020-01-15")
    doc("R", "ITR", "r3", "2020-05-10", 100.0, ref="2020-03-31")
    doc("R", "FRE", "r4", "2021-01-31", 150.0, aprov="2020-01-15")
    doc("R", "ITR", "r5", "2021-05-10", 150.0, ref="2021-03-31")     # confirma o r4: fica
    # revisão (M2): evento de ações entre o anterior e a prova: sem ajuste não se compara, o FRE fica (021490)
    doc("S", "ITR", "s1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("S", "FRE", "s2", "2020-01-31", 104.0, aprov="2020-01-15")
    doc("S", "ITR", "s3", "2020-05-10", 100.0, ref="2020-03-31")
    # 5ª prova: balanço que informa as ações sem a tesouraria (balanço + tesouraria própria = FRE) confirma o FRE (021350)
    doc("U", "ITR", "u1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("U", "FRE", "u2", "2020-01-31", 153.4, aprov="2020-01-15")
    doc("U", "ITR", "u3", "2020-05-10", 100.0, ref="2020-03-31")    # 100 + tesouraria 53,4 = 153,4
    # evento que não explica o FRE não impede (025658: FRE com o número de antes do grupamento de 15 para 1)
    doc("T", "ITR", "t1", "2019-11-10", 1500.0, ref="2019-09-30")
    doc("T", "FRE", "t4", "2020-01-31", 1600.0, aprov="2020-01-15")   # 1500 / 15 = 100: o grupamento não explica o FRE
    doc("T", "ITR", "t5", "2020-05-10", 1500.0, ref="2020-03-31")
    # diferença de uma espécie pequena perto do total de ações não é mudança (Vale: 12 PN)
    doc("M", "ITR", "m1", "2019-11-10", 5e9, 12.0)
    doc("M", "FRE", "m2", "2020-01-31", 5e9, 0.0)
    doc("M", "ITR", "m3", "2020-05-10", 5e9, 12.0)
    # prova _r14 (d): a prova bate com o FRE somados os fluxos posteriores à entrega (020990): não desmente, confirmado depois
    doc("V", "ITR", "v1", "2021-11-10", 1000.0, ref="2021-09-30")
    doc("V", "FRE", "v2", "2022-01-31", 1300.0, aprov="2022-01-15")
    doc("V", "ITR", "v3", "2022-05-10", 1000.0, ref="2022-03-31")
    # cartão de 20/12/2026 16:55 UTC ("Fora, com a data da prova"): o FRE informa só o aumento (020362: 54 mi; anterior 87,8; seguinte 141,8);
    # o fluxo é registrado depois (entrega 15/09/2020), e a data da prova é a mais tardia
    doc("W", "ITR", "w1", "2019-11-10", 87.8, ref="2019-09-30")
    doc("W", "FRE", "w2", "2020-05-31", 54.0, aprov="2020-01-31")
    doc("W", "ITR", "w3", "2020-08-10", 141.8, ref="2020-06-30")
    # revisão do PR 117 (N3): o ITR/DFP seguinte confirma o FRE depois do grupamento (FRE x fator = balanço): o FRE que repete o número já
    # desmentido fica, com a data da confirmação (021180: grupamento de 50 para 1)
    doc("X", "ITR", "x1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("X", "FRE", "x2", "2020-01-31", 150.0, aprov="2020-01-15")
    doc("X", "ITR", "x3", "2020-05-10", 100.0, ref="2020-03-31")
    doc("X", "FRE", "x4", "2021-01-31", 150.0, aprov="2020-01-15")
    doc("X", "ITR", "x5", "2021-05-10", 3.0, ref="2021-03-31")       # 150 / 50 = 3: confirma o x4
    # cartão de 21/12/2026 00:14 UTC ("Tirar sem limite de dias"): sem ITR/DFP em 200 dias, a prova do "só o aumento" é o primeiro ITR/DFP seguinte (014524,
    # 021091), também somados os fluxos registrados entre a entrega do FRE e a referência da prova
    doc("Y", "ITR", "y1", "2019-11-10", 87.8, ref="2019-09-30")
    doc("Y", "FRE", "y2", "2020-05-31", 54.0, aprov="2020-01-31")
    doc("Y", "DFP", "y3", "2021-03-10", 141.8, ref="2020-12-31")
    doc("Z", "ITR", "z1", "2019-11-10", 100.0, ref="2019-09-30")
    doc("Z", "FRE", "z2", "2020-05-31", 50.0, aprov="2020-01-31")
    doc("Z", "DFP", "z3", "2021-03-10", 180.0, ref="2020-12-31")      # 100 + 50 + 30 (aumento de 01/08/2020)
    emit = pl.DataFrame(linhas)
    ev = pl.DataFrame({"company_id": ["S", "T", "X"], "especie": ["ON", "ON", "ON"], "data_ex": [D("2020-01-20"), D("2019-12-01"), D("2021-02-15")],
                       "razao": [1.04, 1 / 15, 1 / 50]})
    pac._FLUXOS_D42 = {("V", "ON"): [(D("2022-02-20"), D("2022-05-20"), -300.0)], ("W", "ON"): [(D("2020-01-31"), D("2020-09-15"), 54.0)],
                      ("Y", "ON"): [(D("2020-01-31"), D("2020-09-15"), 54.0)],
                      ("Z", "ON"): [(D("2020-01-31"), D("2020-09-15"), 50.0), (D("2020-08-01"), D("2020-09-15"), 30.0)]}
    tes = pl.DataFrame({"company_id": ["U"], "tipo_doc": ["ITR"], "doc_id": ["u3"], "versao": [1], "especie": ["ON"], "tesouraria": [53.4]})
    fora = pac.fre_desmentidos(emit, kd, ev, tes)
    assert sorted(set(fora["doc_id"])) == ["a2", "h2", "p2", "p3", "q2", "q4", "r2", "t4", "w2", "x2", "y2", "z2"] and sorted(fora.filter(pl.col("doc_id") == "a2")["especie"]) == ["ON", "PN"]
    reg = {x["doc_id"]: x for x in pac._DESMENTIDOS_D225}
    assert (reg["y2"]["causa"], reg["y2"]["prova_doc_id"], reg["y2"]["data_prova"]) == ("fre_informa_so_o_aumento", "y3", D("2021-03-10"))
    assert (reg["z2"]["causa"], reg["z2"]["prova_doc_id"], reg["z2"]["data_prova"]) == ("fre_informa_so_o_aumento", "z3", D("2021-03-10"))
    assert (reg["p3"]["causa"], reg["p3"]["anterior_doc_id"], reg["p3"]["prova_doc_id"]) == ("desmentido_pelo_itr_dfp_seguinte", "p1", "p4")
    assert (reg["q4"]["causa"], reg["q4"]["anterior_doc_id"], reg["q4"]["prova_doc_id"], reg["q4"]["data_prova"]) == ("repete_fre_ja_desmentido", "q1", "q3", D("2020-05-10"))
    # N2: o r4 repete o número já desmentido, mas o ITR/DFP seguinte confirma: vale desde a entrega, registrado com a data da confirmação
    conf = {x["doc_id"]: x for x in pac._CONFIRMADOS_D225}
    assert sorted(conf) == ["r4", "v2", "x4"]
    assert (conf["x4"]["confirmacao_doc_id"], conf["x4"]["data_confirmacao"]) == ("x5", D("2021-05-10"))
    assert (conf["r4"]["confirmacao_doc_id"], conf["r4"]["data_confirmacao"]) == ("r5", D("2021-05-10"))
    assert (conf["v2"]["confirmacao_doc_id"], conf["v2"]["data_confirmacao"], conf["v2"]["motivo"]) == ("v3", D("2022-05-20"), "prova_com_fluxos_posteriores")
    assert (reg["w2"]["causa"], reg["w2"]["anterior_doc_id"], reg["w2"]["prova_doc_id"], reg["w2"]["data_prova"]) == ("fre_informa_so_o_aumento", "w1", "w3", D("2020-09-15"))
    r, r2 = reg["a2"], reg["h2"]
    assert (r["doc_id"], r["anterior_doc_id"], r["prova_doc_id"], r["data_prova"]) == ("a2", "a1", "a3", D("2020-05-10"))
    assert (r2["doc_id"], r2["anterior_doc_id"], r2["prova_doc_id"], r2["data_autorizacao_17_1"]) == ("h2", "h1", "h4", D("2020-01-15"))


def test_e02_penultimo_documento_nao_compara_o_quadro_17_1(tmp_path, monkeypatch):
    """Chave D42_UM_SO_ATE_O_QUADRO (024112 02/2026): o documento anterior já é o último até a autorização do quadro; o penúltimo, que por acaso tem o número do
    quadro, não prova que ele é de antes do grupamento. O quadro que repete o anterior continua reconhecido como velho."""
    D = date.fromisoformat
    base = {"versao": 1, "especie": "ON", "ref_base_fre": None, "evento_pos_razao": None, "evento_pos_aprovado_em": None}

    def doc(c, tipo, i, ref, q, au=None):
        return base | {"company_id": c, "tipo_doc": tipo, "doc_id": i, "data_ref": D(ref), "data_pub": D(ref), "emitidas": q, "data_autorizacao_17_1": D(au) if au else None}
    emit = pl.DataFrame([doc("G", "ATA", "g1", "2026-01-12", 55082793840936.0), doc("G", "FRE", "g2", "2026-01-26", 693984596507447.0, "2026-01-19"),
                         doc("G", "FRE", "g3", "2026-02-27", 54730851778811.0, "2026-02-18"),
                         doc("H", "ITR", "h1", "2025-11-10", 900.0), doc("H", "FRE", "h2", "2026-01-26", 7500.0, "2026-01-19"),
                         doc("H", "FRE", "h3", "2026-02-27", 7500.0, "2026-02-18")], infer_schema_length=None)
    ev = pl.DataFrame({"company_id": ["G", "H"], "especie": ["ON"] * 2, "data_ex": [D("2026-02-20")] * 2, "razao": [1 / 75] * 2})
    for ligada, ref in ((False, "2026-02-18"), (True, "2026-02-27")):
        pac = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {"D42_UM_SO_ATE_O_QUADRO": ligada})
        out = {r["doc_id"]: r for r in pac.alinhar_base(emit, ev).iter_rows(named=True)}
        assert out["g3"]["data_ref_efetiva"] == D(ref)
        assert (out["h3"]["base_do_documento"], out["h3"]["data_ref_efetiva"]) == ("fre_quadro_17_1_base_anterior_reconciliada", D("2026-02-18"))


def test_e02_quadro_17_1_aprovado_antes_do_fluxo(tmp_path, monkeypatch):
    """Cartão de 20/12/2026 ("Não subtrair"): FRE cujo quadro 17.1, aprovado antes de um aumento registrado até a entrega, repete a quantidade do documento
    anterior vale na véspera do aumento (o motor não desconta na projeção para trás um aumento que o quadro não inclui). Com a chave desligada, nada muda."""
    D = date.fromisoformat
    for ligada in (True, False):
        pac = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {"QUADRO_ANTES_DO_FLUXO": ligada})
        pac._FLUXOS_D42 = {("G", "ON"): [(D("2020-01-31"), D("2020-01-31"), 54e6)], ("H", "ON"): [(D("2020-01-31"), D("2020-01-31"), 54e6)],
                           # 002437: o mesmo aumento datado pela emissão num FRE e pela deliberação noutro (a projeção usa a mais antiga)
                           ("J", "ON"): [(D("2020-01-20"), D("2020-01-31"), 182e6), (D("2019-11-20"), D("2020-01-31"), 182e6)],
                           # 014915: redução que zera a quantidade não move a referência
                           ("K", "ON"): [(D("2020-01-20"), D("2020-01-31"), -87.8e6)],
                           # 007811: o "aumento" é o total do quadro de um FRE posterior (total no campo do aumento): não move
                           ("L", "ON"): [(D("2020-01-20"), D("2021-01-31"), 240.9e6)],
                           # aumento de 100% (igual ao total de antes) move
                           ("M", "ON"): [(D("2020-01-20"), D("2020-01-31"), 87.8e6)],
                           # 020362: outro FRE informa só o aumento como total (menor que o quadro) e o ITR seguinte traz quadro + aumento: move
                           ("N", "ON"): [(D("2020-01-20"), D("2020-01-31"), 54e6)]}
        base = {"versao": 1, "especie": "ON", "ref_base_fre": None, "evento_pos_razao": None, "evento_pos_aprovado_em": None}
        emit = pl.DataFrame([
            base | {"company_id": "G", "tipo_doc": "ITR", "doc_id": "g1", "data_ref": D("2019-09-30"), "data_pub": D("2019-11-10"), "emitidas": 87.8e6, "data_autorizacao_17_1": None},
            base | {"company_id": "G", "tipo_doc": "FRE", "doc_id": "g2", "data_ref": D("2020-01-31"), "data_pub": D("2020-01-31"), "emitidas": 87.8e6,
                    "data_autorizacao_17_1": D("2008-04-30")},
            # o quadro já inclui o aumento (não repete o anterior): nada muda
            base | {"company_id": "H", "tipo_doc": "ITR", "doc_id": "h1", "data_ref": D("2019-09-30"), "data_pub": D("2019-11-10"), "emitidas": 33.8e6, "data_autorizacao_17_1": None},
            base | {"company_id": "H", "tipo_doc": "FRE", "doc_id": "h2", "data_ref": D("2020-01-31"), "data_pub": D("2020-01-31"), "emitidas": 87.8e6,
                    "data_autorizacao_17_1": D("2008-04-30")},
            base | {"company_id": "J", "tipo_doc": "ITR", "doc_id": "j1", "data_ref": D("2019-09-30"), "data_pub": D("2019-11-10"), "emitidas": 723e6, "data_autorizacao_17_1": None},
            base | {"company_id": "J", "tipo_doc": "FRE", "doc_id": "j2", "data_ref": D("2020-01-31"), "data_pub": D("2020-01-31"), "emitidas": 723e6,
                    "data_autorizacao_17_1": D("2008-04-30")},
            base | {"company_id": "K", "tipo_doc": "ITR", "doc_id": "k1", "data_ref": D("2019-09-30"), "data_pub": D("2019-11-10"), "emitidas": 87.8e6, "data_autorizacao_17_1": None},
            base | {"company_id": "K", "tipo_doc": "FRE", "doc_id": "k2", "data_ref": D("2020-01-31"), "data_pub": D("2020-01-31"), "emitidas": 87.8e6,
                    "data_autorizacao_17_1": D("2008-04-30")},
            base | {"company_id": "L", "tipo_doc": "ITR", "doc_id": "l1", "data_ref": D("2019-09-30"), "data_pub": D("2019-11-10"), "emitidas": 177.8e6, "data_autorizacao_17_1": None},
            base | {"company_id": "L", "tipo_doc": "FRE", "doc_id": "l2", "data_ref": D("2020-01-31"), "data_pub": D("2020-01-31"), "emitidas": 177.8e6,
                    "data_autorizacao_17_1": D("2008-04-30")},
            base | {"company_id": "L", "tipo_doc": "FRE", "doc_id": "l3", "data_ref": D("2021-01-31"), "data_pub": D("2021-01-31"), "emitidas": 240.9e6,
                    "data_autorizacao_17_1": D("2020-12-30")},
            base | {"company_id": "M", "tipo_doc": "ITR", "doc_id": "m1", "data_ref": D("2019-09-30"), "data_pub": D("2019-11-10"), "emitidas": 87.8e6, "data_autorizacao_17_1": None},
            base | {"company_id": "M", "tipo_doc": "FRE", "doc_id": "m2", "data_ref": D("2020-01-31"), "data_pub": D("2020-01-31"), "emitidas": 87.8e6,
                    "data_autorizacao_17_1": D("2008-04-30")},
            base | {"company_id": "N", "tipo_doc": "ITR", "doc_id": "n1", "data_ref": D("2019-09-30"), "data_pub": D("2019-11-10"), "emitidas": 87.8e6, "data_autorizacao_17_1": None},
            base | {"company_id": "N", "tipo_doc": "FRE", "doc_id": "n2", "data_ref": D("2020-01-31"), "data_pub": D("2020-01-31"), "emitidas": 87.8e6,
                    "data_autorizacao_17_1": D("2008-04-30")},
            base | {"company_id": "N", "tipo_doc": "FRE", "doc_id": "n3", "data_ref": D("2020-02-28"), "data_pub": D("2020-02-28"), "emitidas": 54e6,
                    "data_autorizacao_17_1": D("2020-01-20")},
            base | {"company_id": "N", "tipo_doc": "ITR", "doc_id": "n4", "data_ref": D("2020-03-31"), "data_pub": D("2020-05-10"), "emitidas": 141.8e6, "data_autorizacao_17_1": None},
        ])
        ev = pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "data_ex": pl.Date, "razao": pl.Float64})
        out = {r["doc_id"]: r for r in pac.alinhar_base(emit, ev).iter_rows(named=True)}
        if ligada:
            assert (out["g2"]["base_do_documento"], out["g2"]["data_ref_efetiva"]) == ("pre_fluxo_quadro_17_1_desatualizado", D("2020-01-30"))
            assert (out["j2"]["base_do_documento"], out["j2"]["data_ref_efetiva"]) == ("pre_fluxo_quadro_17_1_desatualizado", D("2019-11-19"))
            assert out["m2"]["data_ref_efetiva"] == out["n2"]["data_ref_efetiva"] == D("2020-01-19")
        else:
            assert out["g2"]["data_ref_efetiva"] == D("2020-01-31")
        assert out["h2"]["data_ref_efetiva"] == out["k2"]["data_ref_efetiva"] == out["l2"]["data_ref_efetiva"] == D("2020-01-31")


def test_e02_le_a_tesouraria_de_cada_versao_do_fre_do_rad(tmp_path, monkeypatch):
    """Fase E, E5h (cartão do pesquisador de 15/12/2026, "Posição mais recente, ajustada"): o trecho de movimentação da tesouraria de uma versão do FRE do RAD dá
    o saldo final por espécie e exercício (só ações; classes da mesma espécie somam; exercício em curso com referência na entrega)."""
    import importlib.util
    c = load(_mundo(tmp_path))
    monkeypatch.setenv("MARKETDATA_FF3_CAMINHOS", json.dumps(c.caminhos()))
    monkeypatch.syspath_prepend(str(PASTA / "etapas"))
    spec = importlib.util.spec_from_file_location("comum", PASTA / "etapas" / "comum.py")
    comum = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "comum", comum)
    spec.loader.exec_module(comum)
    pac = _modulo("e02_pacote_tes", (PASTA / "etapas" / "e02_documentos_acoes.py").read_text("utf8"), PASTA / "etapas" / "e02_documentos_acoes.py")

    def bloco(vm, esp, fim, q):
        return (f"<MovimentacaoValoresMobiliariosMantidosTesouraria><CodigoValorMobiliario>{vm}</CodigoValorMobiliario><CodigoEspecieAcao>{esp}</CodigoEspecieAcao>"
                f"<DataFimExercicioSocial>{fim}T00:00:00</DataFimExercicioSocial><QuantidadeFisicaSaldoFinal>{q}</QuantidadeFisicaSaldoFinal>"
                "</MovimentacaoValoresMobiliariosMantidosTesouraria>")
    xml = ("<Lista>" + bloco(1, 1, "2018-12-31", "32030599") + bloco(1, 2, "2018-12-31", "100") + bloco(1, 2, "2018-12-31", "50")
           + bloco(3, 1, "2018-12-31", "999") + bloco(1, 1, "2019-12-31", "31000") + "</Lista>").encode()
    out = pac._tesouraria_fre_trecho([("MovimentacaoValoresMobiliariosMantidosTesouraria.xml", xml), ("CapitalSocial.xml", b"<x/>")], date(2019, 5, 31))
    assert out == {("ON", date(2018, 12, 31)): 32030599.0, ("PN", date(2018, 12, 31)): 150.0, ("ON", date(2019, 5, 31)): 31000.0}

    # E5i, item 1: movimentações em cadeia da mesma classe não somam (FRE 8358 da 017655); classes diferentes com saldo coincidente somam
    def elo(esp, cl, ini, fin):
        return (f"<MovimentacaoValoresMobiliariosMantidosTesouraria><CodigoValorMobiliario>1</CodigoValorMobiliario><CodigoEspecieAcao>{esp}</CodigoEspecieAcao>"
                f"<CodigoClasseAcaoPreferencial>{cl}</CodigoClasseAcaoPreferencial><DataFimExercicioSocial>2010-12-31T00:00:00</DataFimExercicioSocial>"
                f"<QuantidadeFisicaSaldoInicial>{ini}</QuantidadeFisicaSaldoInicial><QuantidadeFisicaSaldoFinal>{fin}</QuantidadeFisicaSaldoFinal>"
                "</MovimentacaoValoresMobiliariosMantidosTesouraria>")
    xml = ("<Lista>" + elo(1, "", "3070731", "3036149") + elo(1, "", "3036149", "3020880") + elo(2, "1", "0", "500") + elo(2, "2", "500", "700") + "</Lista>").encode()
    out = pac._tesouraria_fre_trecho([("MovimentacaoValoresMobiliariosMantidosTesouraria.xml", xml)], date(2011, 5, 31))
    assert out == {("ON", date(2010, 12, 31)): 3020880.0, ("PN", date(2010, 12, 31)): 1200.0}
    # exercício em curso sem data (0001-01-01 no XML do RAD): referência = último exercício datado + 1 ano ou a entrega, a menor; a datada da mesma referência vence
    M = "MovimentacaoValoresMobiliariosMantidosTesouraria.xml"
    xml = ("<Lista>" + bloco(1, 1, "0001-01-01", "77") + "</Lista>").encode()
    assert pac._tesouraria_fre_trecho([(M, xml)], date(2011, 5, 31)) == {("ON", date(2011, 5, 31)): 77.0}
    xml = ("<Lista>" + bloco(1, 1, "2010-12-31", "60") + bloco(1, 1, "0001-01-01", "77") + "</Lista>").encode()
    assert pac._tesouraria_fre_trecho([(M, xml)], date(2011, 5, 31)) == {("ON", date(2010, 12, 31)): 60.0, ("ON", date(2011, 5, 31)): 77.0}
    xml = ("<Lista>" + bloco(1, 1, "2010-12-31", "60") + bloco(1, 1, "2011-12-31", "65") + bloco(1, 1, "0001-01-01", "60") + "</Lista>").encode()
    assert pac._tesouraria_fre_trecho([(M, xml)], date(2012, 1, 15)) == {("ON", date(2010, 12, 31)): 60.0, ("ON", date(2011, 12, 31)): 65.0, ("ON", date(2012, 1, 15)): 60.0}
    xml = ("<Lista>" + bloco(1, 1, "2010-12-31", "60") + bloco(1, 1, "0001-01-01", "60") + "</Lista>").encode()
    assert pac._tesouraria_fre_trecho([(M, xml)], date(2012, 1, 15)) == {("ON", date(2010, 12, 31)): 60.0, ("ON", date(2011, 12, 31)): 60.0}


def test_e02_tesouraria_do_fre_contraditoria_ou_impossivel_vai_para_leitura(tmp_path, monkeypatch):
    """Fase E, E5i/E5j: versões do mesmo FRE com posições que nenhuma base de evento explica (conhecido na entrega da segunda), tesouraria negativa, que alcança as
    emitidas da espécie no mesmo FRE e na data da posição (ou de espécie sem ações) e o mesmo saldo que o ITR/DFP da data põe na outra espécie vão para a lista."""
    import importlib.util
    c = load(_mundo(tmp_path))
    monkeypatch.setenv("MARKETDATA_FF3_CAMINHOS", json.dumps(c.caminhos()))
    monkeypatch.syspath_prepend(str(PASTA / "etapas"))
    spec = importlib.util.spec_from_file_location("comum", PASTA / "etapas" / "comum.py")
    comum = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "comum", comum)
    spec.loader.exec_module(comum)
    pac = _modulo("e02_pacote_tes2", (PASTA / "etapas" / "e02_documentos_acoes.py").read_text("utf8"), PASTA / "etapas" / "e02_documentos_acoes.py")
    D = date.fromisoformat
    linhas = [  # (cia, espécie, ref, ano_fre, doc, entrega, q)
        ("A", "ON", "2014-12-31", 2015, "1", "2015-05-30", 100.0), ("A", "ON", "2014-12-31", 2015, "2", "2015-09-01", 200.0),   # contraditórias
        ("B", "ON", "2012-12-31", 2013, "3", "2013-05-30", -5.0),                                                                 # negativa
        ("C", "ON", "2011-12-31", 2012, "4", "2012-05-30", 1000.0),                                                               # = emitidas no FRE e na data
        ("D", "PN", "2011-12-31", 2012, "5", "2012-05-30", 10.0),                                                                 # PN sem PN
        ("E", "PN", "2014-03-31", 2014, "6", "2014-05-30", 300.0),                                                                # ITR pôs 300 na ON
        ("F", "ON", "2014-12-31", 2015, "7", "2015-05-30", 50.0), ("F", "ON", "2014-12-31", 2015, "8", "2015-09-01", 50.0),      # iguais: fica
        ("G", "ON", "2014-12-31", 2015, "9", "2015-05-30", 100.0), ("G", "ON", "2014-12-31", 2015, "10", "2015-09-01", 200.0),   # desdobramento 1:2 no meio
        ("H", "ON", "2010-12-31", 2011, "11", "2011-05-30", 1000.0),                                                              # >= emitidas no FRE, não na data
        ("I", "ON", "2010-12-31", 2011, "12", "2011-05-30", 32774246.0),     # = FRE; documento mais antigo da janela com 6.120 a mais, o mais próximo igual (021393)
        ("J", "ON", "2014-12-31", 2015, "13", "2015-05-30", 1000.0), ("J", "ON", "2014-12-31", 2015, "14", "2015-09-01", 1800.0),   # 800 ações em 1 bi: imaterial
    ]
    tes = pl.DataFrame([{"company_id": a, "especie": e, "data_ref": D(r), "ano_fre": y, "doc_id": d, "tesouraria": q, "versao": 1, "tipo_doc": "FRE_tesouraria",
                         "data_pub": D(p)} for a, e, r, y, d, p, q in linhas])
    emit = pl.DataFrame([{"company_id": a, "doc_id": d, "especie": e, "tipo_doc": t, "emitidas": q, "data_ref": D(r), "data_pub": D(p), "descartado_por_inconsistencia": False}
                         for a, d, e, t, q, r, p in
                         [("A", "1", "ON", "FRE", 1e4, "2015-05-30", "2015-05-30"), ("A", "2", "ON", "FRE", 1e4, "2015-09-01", "2015-09-01"),
                          ("B", "3", "ON", "FRE", 1e6, "2013-05-30", "2013-05-30"), ("C", "4", "ON", "FRE", 1000.0, "2012-05-30", "2012-05-30"),
                          ("C", "d4", "ON", "DFP", 1000.0, "2011-12-31", "2012-03-30"), ("D", "5", "ON", "FRE", 1e6, "2012-05-30", "2012-05-30"),
                          ("E", "6", "ON", "FRE", 1e6, "2014-05-30", "2014-05-30"), ("E", "6", "PN", "FRE", 1e6, "2014-05-30", "2014-05-30"),
                          ("H", "11", "ON", "FRE", 900.0, "2011-05-30", "2011-05-30"), ("H", "d11", "ON", "DFP", 5000.0, "2010-12-31", "2011-03-30"),
                          ("I", "12", "ON", "FRE", 32774246.0, "2011-05-30", "2011-05-30"), ("I", "f12", "ON", "FRE", 32780366.0, "2010-09-15", "2010-09-15"),
                          ("I", "d12", "ON", "DFP", 32774246.0, "2010-12-31", "2011-03-30"), ("J", "13", "ON", "FRE", 1e9, "2015-05-30", "2015-05-30"),
                          ("J", "14", "ON", "FRE", 1e9, "2015-09-01", "2015-09-01")]])
    itr = pl.DataFrame([{"company_id": "E", "especie": "ON", "data_ref": D("2014-03-31"), "tesouraria": 300.0, "data_pub": D("2014-06-15")},
                        {"company_id": "E", "especie": "PN", "data_ref": D("2014-03-31"), "tesouraria": 0.0, "data_pub": D("2014-06-15")}])
    ev = pl.DataFrame([{"company_id": "G", "especie": "ON", "data_ex": D("2015-07-01"), "razao": 2.0}])
    ler = pac._tesouraria_fre_para_leitura(tes, emit, itr, ev)
    causa = {(r["company_id"], r["doc_id"]): (r["causa_leitura"], r["leitura_desde"]) for r in ler.iter_rows(named=True)}
    assert causa == {("A", "1"): ("fre_contraditorio_entre_versoes", D("2015-09-01")), ("A", "2"): ("fre_contraditorio_entre_versoes", D("2015-09-01")),
                     ("B", "3"): ("tesouraria_negativa", D("2013-05-30")), ("C", "4"): ("tesouraria_alcanca_as_emitidas", D("2012-05-30")),
                     ("D", "5"): ("tesouraria_em_especie_sem_acoes", D("2012-05-30")), ("E", "6"): ("mesmo_saldo_na_outra_especie", D("2014-06-15")),
                     ("I", "12"): ("tesouraria_alcanca_as_emitidas", D("2011-05-30"))}
    # cadeia e bloco repetido nos dados abertos e no RAD (mesma função)
    assert pac._saldos_sem_elos([("x", 3.0, 2.0), ("x", 2.0, 1.0)]) == [1]
    assert pac._saldos_sem_elos([("x", 2.0, 1.0), ("x", 3.0, 2.0)]) == [0]                      # ordem inversa (020974)
    assert pac._saldos_sem_elos([("x", 0.0, 5.0), ("x", 0.0, 5.0), ("y", 5.0, 7.0)]) == [0, 2]  # repetido conta uma vez; classes diferentes somam


def _e04_puro(tmp_path, monkeypatch):
    _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))          # o comum da configuração sintética
    return _modulo("e04_pacote", (PASTA / "etapas" / "e04_capitalizacao.py").read_text("utf8"), PASTA / "etapas" / "e04_capitalizacao.py")


def test_e04_aumento_curado_vale_na_homologacao(tmp_path, monkeypatch):
    """Chave "fluxos_curados" (014133: FRE data o aumento em 20/12/2017, homologação entregue em 23/02/2018): vale na homologação, salvo com âncora ou evento no meio."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    fl = [(D("2017-12-20"), "ON", 12.0, D("2018-02-23")), (D("2017-12-20"), "PN", 11.0, D("2018-02-23")), (D("2016-01-04"), "ON", 1.0, D("2016-05-30"))]
    homol = {("ON", D("2017-12-20")): D("2018-02-23"), ("PN", D("2017-12-20")): D("2018-02-23")}
    f = lambda ev, ref, *q: e04.fluxos_na_homologacao(fl, homol, ev, "ON", D(ref), *q)
    na = ([(D("2018-02-23"), "ON", 12.0, D("2018-02-23"))] + fl[1:], False)                                   # só a espécie projetada muda de data
    assert f([], "2017-09-30") == na and f([], "2018-03-31") == na                                            # âncora antes ou depois das duas datas
    # âncora no meio (revisão do PR 133, A1): decide a quantidade; anteriores recebe os fluxos na homologação (sem) e na data do FRE (com)
    visto = []
    ant = lambda sem_, com_, antes_de: visto.append((sem_, com_, antes_de)) or [(10.0, 22.0)]
    assert f([], "2017-12-31", 10.0, ant) == na and visto == [(na[0], fl, D("2017-12-20"))]                                         # sem as ações: vai para a homologação (016101)
    assert f([], "2017-12-31", 22.0, ant) == (fl, False)                                                      # já com as ações: fica (014133, FRE de 03/01/2018)
    assert f([], "2017-12-31", 15.0, ant) == (fl, True) and f([], "2017-12-31", 10.0, lambda *x_: []) == (fl, True)
    assert f([(D("2018-01-10"), "ON", 0.1, D("2018-01-02"))], "2017-09-30") == (fl, False)
    assert f([(D("2018-01-10"), "PN", 0.1, D("2018-01-02"))], "2017-09-30") == na


def test_e04_ato_lido_encerra_a_divergencia_entre_fre(tmp_path, monkeypatch):
    """_r51, 011258 (PN de 11/01/2018): depois da ata que confere com um dos números, o FRE com outro número não conta; sem ata, ou ata que não confere com nenhum, nada muda."""
    f, D = _e04_puro(tmp_path, monkeypatch).sequencia_ate_o_ato, date.fromisoformat
    ata, errado, certo = (D("2018-01-11"), 8232412.0), (D("2018-04-26"), 18232412.0), (D("2020-04-29"), 8232412.0)
    assert f([ata, errado, certo], [ata]) == [ata] and f([errado, certo], []) == [errado, certo]
    antes = (D("2017-12-27"), 18232412.0)
    assert f([antes, ata, certo], [ata]) == [antes, ata] and f([errado, certo], [(D("2018-01-11"), 5.0)]) == [errado, certo]


def test_e04_ancora_fora_do_intervalo_com_ou_sem_o_aumento(tmp_path, monkeypatch):
    """Revisão do PR 133, A3 a A6: âncora de antes do aumento que já o inclui não o conta de novo (022500); a de depois da homologação com o quadro de antes recebe o aumento
    (014451), na base da âncora; repetir o documento anterior não basta quando este já trazia o aumento; com menos ações do que só o aumento, a linha leva a marca
    (012572); aumento igual ou menor que 1% não decide."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    fre, h, ev_ = "2014-06-24", "2014-06-24", []

    def confere(ref, q, delta=40.0, docs=(("2014-05-01", 100.0),), meio=(), total=None, eventos=ev_, quadro=None, no_ato=None):
        fl = [(D(fre), "ON", delta, D(h))]
        homol = {("ON", D(fre)): D(h)}
        base = e04.fluxos_na_homologacao(fl, homol, eventos, "ON", D(ref))[0]

        def levar(q_, r_, fl_):
            return e04.MQ.projetar(e04.MQ.Empresa(eventos, fl_, [], [], []), "ON", q_, D(r_), D(ref), D("2030-01-01"), "emit", None)[0]["ON"]

        def anteriores(sem_, com_, antes_de):
            return ((levar(q_, r_, sem_), levar(q_, r_, com_)) for r_, q_ in docs if D(r_) < antes_de)
        saida, soma, duvida = e04.conferir_aumento_na_ancora(fl, base, homol, eventos, "ON", D(ref), q, anteriores, lambda h_: list(meio), lambda ch_: total, quadro=quadro and D(quadro),
                                                              total_no_ato=lambda ch_: no_ato)
        return saida[0][0].isoformat(), soma, duvida
    fica = (fre, 0.0, False)
    assert confere("2014-06-23", 140.0) == ("2014-06-23", 0.0, False)                 # já inclui: fora de (âncora, d]
    assert confere("2014-06-23", 100.0) == fica
    assert confere("2014-01-31", 140.0, docs=(("2013-12-31", 100.0),)) == fica        # mais de 120 dias antes
    assert confere("2014-06-23", 100.5, delta=0.5) == fica
    assert confere("2014-09-15", 100.0) == (fre, 40.0, False)                         # quadro de antes: o aumento soma-se à âncora
    assert confere("2014-09-15", 140.0) == fica
    assert confere("2014-09-15", 30.0) == (fre, 0.0, True) and confere("2016-09-15", 30.0) == fica
    # 022500 (_r32): o documento anterior já trazia o aumento; a última quantidade diferente, mais o aumento, dá a âncora
    ja = (("2014-05-30", 363051086.0), ("2014-03-31", 363051086.0), ("2013-12-31", 256384419.0))
    assert confere("2014-06-23", 363051086.0, 106666667.0, ja) == ("2014-06-23", 0.0, False)
    assert confere("2014-07-23", 363051086.0, 106666667.0, ja) == fica
    grup = [(D("2015-12-01"), "ON", 0.02, D("2015-11-01"))]
    assert confere("2015-12-31", 363051086.0 / 50, 106666667.0, ja, eventos=grup) == fica
    assert confere("2014-09-15", 100.0, docs=(("2014-05-30", 100.0), ("2013-12-31", 80.0))) == (fre, 40.0, False)
    # aumentos seguidos de tamanho parecido (_r66, 015636): 98.105.660 + 2.135.697 cai a 0,5% da âncora, mas a mudança anterior (1.675.907) não é este aumento
    seguidos = (("2014-05-30", 99781567.0), ("2013-12-31", 98105660.0))
    assert confere("2014-06-23", 99782000.0, 2135697.0, seguidos) == fica and confere("2014-06-25", 99782000.0, 2135697.0, seguidos) == (fre, 2135697.0, False)
    assert confere("2014-06-23", 101917264.0, 2135697.0, seguidos) == ("2014-06-23", 0.0, False)
    # a âncora igual à soma já trazia outro aumento, de tamanho parecido e ainda sem documento (_r67, 020060 02/2019): 369.542 não é 375.225; em milhares, é
    outro = (("2014-05-30", 15853203.0),)
    assert confere("2014-06-23", 16222745.0, 375225.0, outro) == fica
    assert confere("2014-06-23", 16228000.0, 375225.0, outro) == ("2014-06-23", 0.0, False)
    # o aumento entra na base da âncora, com o evento no meio (020354, 021482: a âncora certa não leva marca)
    split = [(D("2014-08-01"), "ON", 0.1, D("2014-07-01"))]
    assert confere("2014-09-15", 14.0, eventos=split) == fica
    s_ = confere("2014-09-15", 10.0, eventos=split)
    assert s_[1] == pytest.approx(4.0) and not s_[2]
    # guardas: documento do meio já o incluía, ou o quadro traz só um aumento; o total escrito no ato resolve (015458, 012319)
    assert confere("2014-09-15", 100.0, meio=(140.0,)) == (fre, 0.0, True) and confere("2014-09-15", 100.0, meio=(100.0,)) == (fre, 40.0, False)
    assert confere("2014-09-15", 100.0, delta=100.0) == (fre, 0.0, True)
    assert confere("2014-09-15", 100.0, meio=(140.0,), total=140.0) == (fre, 40.0, False)
    assert confere("2014-09-15", 100.0, delta=100.0, total=200.0) == (fre, 100.0, False) and confere("2014-09-15", 100.0, delta=100.0, total=150.0) == (fre, 0.0, True)
    assert confere("2014-09-15", 100.0, total=180.0) == (fre, 80.0, False)            # o quadro também não trazia o aumento anterior (012319 em 2017)
    # âncora igual ao total do ato já inclui o aumento, mesmo igual ao documento anterior entregue depois da homologação com o capital novo (_r50: 025500, 011258)
    antes_novo = (("2014-05-30", 140.0),)
    assert confere("2014-09-15", 140.0, docs=antes_novo) == (fre, 40.0, False) and confere("2014-09-15", 140.0, docs=antes_novo, total=140.0) == fica
    # âncora de antes do aumento igual ao total do ato: já o inclui, sem documento anterior que decida (011258, PN de 12/2017); com evento no meio, não
    assert confere("2014-05-31", 140.0, docs=(), no_ato=140.0) == ("2014-05-31", 0.0, False) and confere("2014-05-31", 100.0, docs=(), no_ato=140.0) == fica
    assert confere("2014-05-31", 140.0, docs=(), no_ato=140.0, eventos=[(D("2014-06-10"), "ON", 2.0, D("2014-06-01"))]) == fica
    # sem documento anterior, o próprio ato decide: âncora igual ao total menos o aumento é o quadro de antes (025704); outra quantidade não decide
    assert confere("2014-06-24", 100.0, docs=(), total=140.0) == (fre, 40.0, False) and confere("2014-06-24", 140.0, docs=(), total=140.0) == fica
    assert confere("2014-06-24", 110.0, docs=(), total=140.0) == fica and confere("2014-06-24", 100.0, docs=()) == fica
    assert confere("2014-09-15", 100.0, docs=(), meio=(140.0,), total=140.0) == (fre, 0.0, True)
    assert confere("2014-09-15", 100.0, docs=(), total=14.0, eventos=split) == fica
    # sem total e sem quantidade anterior, decide a data do quadro da âncora (025208); com quantidade anterior que não bate, nada muda
    assert confere("2014-06-25", 100.0, docs=(), quadro="2014-04-01") == (fre, 40.0, False) and confere("2014-06-25", 100.0, docs=(), quadro=fre) == fica
    assert confere("2014-06-25", 100.0, docs=(("2014-05-01", 70.0),), quadro="2014-04-01") == fica and confere("2014-09-15", 10.0, docs=(), eventos=split, quadro="2014-04-01") == fica
    assert confere("2014-09-15", 100.0, docs=(), meio=(140.0,), quadro="2014-04-01") == (fre, 0.0, True)
    # aumento do FRE que repete o de fluxos_documentados conta uma vez (021040)
    doc_ = [(D("2019-10-28"), 40000000.0), (D("2019-11-29"), 5450000.0)]
    assert e04.aumento_ja_documentado(D("2019-10-28"), 40000000.0, doc_) and not e04.aumento_ja_documentado(D("2019-11-29"), 45450000.0, doc_)
    assert not e04.aumento_ja_documentado(D("2019-10-29"), 40000000.0, doc_) and not e04.aumento_ja_documentado(D("2019-10-28"), 0.0, doc_)
    # dois aumentos da mesma homologação entram ou faltam juntos (020060: 9.393.834, 14.659.783 e 15.130.239)
    fl = [(D("2018-02-28"), "ON", q_, D("2018-03-06")) for q_ in (5265949.0, 470456.0)]
    hm, a_ref = {("ON", D("2018-02-28")): D("2018-03-06")}, D("2018-03-19")
    na_h = e04.fluxos_na_homologacao(fl, hm, [], "ON", a_ref)[0]
    for q_, soma_ in ((9393834.0, 5736405.0), (15130239.0, 0.0)):
        for t_ in (None, lambda ch_: 15130239.0):
            assert e04.conferir_aumento_na_ancora(fl, na_h, hm, [], "ON", a_ref, q_, lambda s_, c_, d_: iter([tuple(9393834.0 + sum(f_[2] for f_ in x_) for x_ in (s_, c_))]), None, t_)[1:] == (soma_, False)
    # só até 18 meses depois da homologação (021636, nove anos; 011312, dois a três)
    assert confere("2015-12-24", 100.0) == (fre, 40.0, False) and confere("2015-12-25", 100.0) == fica and confere("2021-12-31", 100.0, total=140.0) == fica


def test_e04_razao_do_movimento_sem_documento(tmp_path, monkeypatch):
    """Chave MOVIMENTO_SEM_DOCUMENTO_NA: a razão vale para mais e para menos; redução que zera a espécie não conta; espécie nova sem preço compara as quantidades."""
    r = _e04_puro(tmp_path, monkeypatch).razao_movimento_sem_documento
    assert r([(100.0, 10.0, 300.0), (0.0, None, None)]) == pytest.approx(30.0)                # 018309
    assert r([(100.0, 10.0, 5.0), (0.0, 0.0, 0.0)]) == pytest.approx(2.0)
    assert r([(100.0, 10.0, 11.0), (100.0, 10.0, 10.0)]) == pytest.approx(1.05)               # o efeito é no valor total
    assert r([(100.0, 10.0, 0.0), (50.0, 5.0, 5.0)]) == pytest.approx(1.0)                    # redução que zera a espécie: erro de preenchimento
    assert r([(100.0, 10.0, 10.0), (0.0, 0.0, 10.0)]) == pytest.approx(2.0)
    assert r([(0.0, 0.0, 10.0)]) == float("inf") and r([(0.0, None, None)]) is None


def test_e04_aumento_entre_o_quadro_e_a_entrega_do_fre(tmp_path, monkeypatch):
    """Chave ANCORA_COM_QUADRO_ANTERIOR (020362 01/2020): o FRE entregue depois do aumento, com o quadro aprovado antes e a quantidade do documento anterior, não o inclui."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    anc = {"tipo": "FRE", "aut_17_1": D("2008-03-25"), "ref": D("2020-01-31"), "q": 87.8e6}
    fl = [(D("2020-01-31"), "ON", 54e6, D("2020-06-11"))]

    def f(anc=anc, fl=fl, d="2020-01-31", a="2020-01-31", curados=(), atos=(), q_ant=87.8e6, totais=()):
        return e04.aumentos_fora_do_quadro_da_ancora(anc, fl, "ON", D(d), D(a), set(curados), atos, lambda antes_de: q_ant, totais)
    assert f() == fl and f(d="2020-05-29", a="2020-05-31") == fl
    assert f(a="2020-06-11") == []                                                             # já provado: QUADRO_ANTES_DO_FLUXO cuida
    assert f(curados=[D("2020-01-31")]) == []                                                  # tem documento curado, com regra própria
    assert f(anc={**anc, "aut_17_1": D("2020-01-31")}) == [] and f(anc={**anc, "aut_17_1": None}) == []
    assert f(anc={**anc, "tipo": "ITR"}) == []
    assert f(anc={**anc, "q": 141.8e6}) == [] and f(q_ant=None) == []                          # a quantidade mudou, ou não há com que comparar
    assert f(atos=[D("2015-01-02")]) == [] and f(atos=[D("2008-03-25"), D("2020-02-01")]) == fl
    assert f(d="2020-01-30") == []                                                             # o aumento é posterior à data da linha
    # o total no campo do aumento conta só a diferença, uma vez; o aumento que dobra o capital conta inteiro
    dia, prova = D("2020-01-31"), D("2020-06-11")
    dobro, tot = [(dia, "ON", 87.8e6, prova)], [(dia, "ON", 119e6, prova)]
    assert f(fl=dobro, totais=[(D("2020-06-30"), 87.8e6)]) == [] and f(fl=dobro, totais=[(D("2019-12-31"), 87.8e6)]) == dobro
    assert f(fl=dobro, totais=[(dia, 87.8e6), (D("2020-06-30"), 175.6e6)]) == dobro            # um documento atrasado repete o capital de antes, e o seguinte mostra a soma
    assert f(fl=tot, totais=[(D("2020-06-30"), 119e6)]) == [(dia, "ON", 31.2e6, prova)]
    assert f(fl=[(dia, "ON", 31.2e6, prova)] + tot, totais=[(D("2020-06-30"), 119e6)]) == [(dia, "ON", 31.2e6, prova)]
    assert f(totais=[(dia, 54e6)]) == fl                                                       # menor que o capital: é o FRE que escreveu só o aumento
    assert f(fl=[(D("2020-01-31"), "PN", 54e6, D("2020-06-11"))]) == [] and f(fl=[(D("2020-01-31"), "ON", 4e5, D("2020-06-11"))]) == []


def test_e04_quantidade_desmentida_por_documento_posterior(tmp_path, monkeypatch):
    """Chave QUANTIDADE_DESMENTIDA_DEPOIS (007811 07/2024): o ITR de 30/06, entregue em agosto, mostra o capital novo; o documento seguinte confirma."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat

    def doc(tipo, i, data, pub, q, **k):
        return {"tipo": tipo, "doc_id": i, "ref": D(pub if tipo == "FRE" else data), "ref_doc": D(pub if tipo == "FRE" else data), "aut_17_1": D(data) if tipo == "FRE" else None,
                "pub": D(pub), "q": q, "descartado": False, "estado_ate": None, **k}
    anc = doc("FRE", "135887", "2018-03-28", "2024-04-24", 21.0)
    itr, itr2 = doc("ITR", "140924", "2024-06-30", "2024-08-13", 246.0), doc("ITR", "142804", "2024-09-30", "2024-11-08", 246.0)

    def f(docs, d="2024-07-31", a="2024-07-31"):
        r = e04.quantidade_desmentida_depois([anc, *docs], anc, 21.0, D(d), D(a), lambda x: x["q"])
        return r and (r[0], r[1]["doc_id"], r[2], r[3])
    assert f([itr, itr2]) == (246.0, "140924", True, "posicao")
    assert f([itr]) == (246.0, "140924", False, "posicao")                                    # sem confirmação: só a marca
    assert f([itr, {**itr2, "q": 21.0}]) is None                                               # em 30/09 o capital ainda era o da linha
    assert f([itr, {**itr2, "q": 30.0}]) == (246.0, "140924", False, "posicao")
    assert f([itr, itr2], d="2024-05-31", a="2024-05-31") is None                              # a prova é de data posterior à da linha
    assert f([itr, itr2], a="2024-08-13") is None and f([{**itr, "descartado": True}]) is None
    assert f([{**itr, "q": 21.0}, itr2]) is None                                               # o documento seguinte confirma a linha
    fre = doc("FRE", "1", "2024-07-10", "2024-10-01", 300.0)
    assert f([fre, itr2]) == (300.0, "1", True, "so_fre") and f([{**fre, "aut_17_1": D("2024-08-10")}, itr2]) is None
    assert f([{**fre, "aut_17_1": D("2018-03-28")}]) is None                                   # o mesmo quadro da âncora
    # 017973 11/2012: a AGE de 30/11 só vale em 05/12, e a ata curada, na mesma data do quadro do FRE seguinte, mostra que a quantidade da linha ainda valia
    k = [doc("FRE", "23223", "2012-11-30", "2012-12-14", 134.0), doc("FRE", "24013", "2012-11-30", "2013-01-31", 134.0)]
    ata, velho = doc("ATA", "358960", "2012-11-30", "2012-11-30", 364.0), doc("FRE", "21839", "2012-09-28", "2012-10-23", 364.0)
    g = lambda docs, anc_: e04.quantidade_desmentida_depois([velho, *docs], anc_, 364.0, D("2012-11-30"), D("2012-11-30"), lambda x: x["q"])
    assert g(k, velho)[2:] == (True, "so_fre") and g([*k, ata], velho) is None and g([*k, ata], ata) is None
    assert f([{**itr, "pub": D("2025-12-31")}]) is None
    assert f([fre, itr, itr2]) == (246.0, "140924", True, "posicao")                           # a posição vence o quadro do FRE
    # quadro aprovado em 20/06 e homologado depois de 30/09: o ITR de 30/09 com o capital da linha anula, em qualquer ordem de entrega, também se já era conhecido
    fre20, dfp = doc("FRE", "2", "2024-06-20", "2024-11-20", 31.5), doc("DFP", "3", "2024-12-31", "2025-03-20", 31.5)
    velho = doc("ITR", "4", "2024-09-30", "2024-11-10", 21.0)
    assert f([fre20, dfp]) == (31.5, "2", True, "so_fre") and f([velho, fre20, dfp]) is None and f([{**velho, "pub": D("2025-01-10")}, fre20, dfp]) is None
    assert f([velho, fre20, dfp], d="2024-11-15", a="2024-11-15") is None
    assert f([{**velho, "descartado": True}, fre20, dfp]) == (31.5, "2", True, "so_fre")
    is_ = []
    e04.quantidade_desmentida_depois([anc, velho, fre20, dfp], anc, 21.0, D("2024-07-31"), D("2024-07-31"), lambda x: x["q"], is_)
    assert [(x["doc_id"], y["doc_id"], r_) for x, y, r_ in is_] == [("2", "4", 1.5)]           # a anulação fica marcada
    assert e04.razao_movimento_sem_documento([(100.0, 50.0, 25.0)]) == 2.0 == e04.razao_movimento_sem_documento([(100.0, 50.0, 100.0)])      # queda conta como alta


def test_e04_eventos_do_preco_em_outra_classe_de_pn(tmp_path, monkeypatch):
    """E5ap, 011070: o evento da PNA vale para o preço da PN quando a PNA não negocia na época; o da PN vale para a PNB; um ato por vez; a ON não recebe evento de PN."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    ex, ex2, perto, antigo = D("2015-09-29"), D("2015-10-05"), D("2015-09-17"), D("2012-03-01")

    def f(evs, **neg):
        out, conf = e04.eventos_do_preco({("a", c): v for c, v in evs.items()}, {("a", c): [d] for c, d in neg.items()})
        return {c: v for (_, c), v in out.items()}, [(x[2], x[4]) for x in conf]
    s = f({"PNA": [(ex, 5.0)], "ON": [(ex, 5.0)]}, PN=perto, ON=perto)
    assert s[0]["PN"] == [(ex, 5.0)] and s[1] == []
    assert "PN" not in f({"PNA": [(ex, 5.0)]}, PN=perto, PNA=perto)[0]                         # a letra negocia: o evento é dela
    assert f({"PNA": [(ex, 5.0)]}, PN=perto, PNA=antigo)[0]["PN"] == [(ex, 5.0)]               # a letra parou de negociar anos antes
    s = f({"PNA": [(ex, 5.0)]}, PNB=perto, ON=perto)[0]
    assert "ON" not in s and "PNB" not in s                                                    # nunca de uma letra para outra
    assert f({"PN": [(ex, 5.0)]}, PNB=perto)[0]["PNB"] == [(ex, 5.0)]
    assert f({"PN": [(ex, 5.0)], "PNA": [(ex2, 5.0)]}, PN=perto)[0]["PN"] == [(ex, 5.0)]
    assert f({"PN": [(ex, 5.0)], "PNA": [(ex2, 2.0)]}, PN=perto)[0]["PN"] == [(ex, 5.0), (ex2, 2.0)]
    assert f({"PNA": [(ex, 5.0)], "PNB": [(ex2, 5.0)]}, PN=perto)[0]["PN"] == [(ex, 5.0)]      # o mesmo ato, com seis dias entre as letras
    s = f({"PNA": [(ex, 5.0)], "PNB": [(D("2015-09-30"), 2.0)]}, PN=perto)
    assert "PN" not in s[0] and s[1] == [("PNA", 5.0), ("PNB", 2.0)]                           # razões diferentes a um dia: nenhuma entra


def test_e04_mesmo_documento_nas_especies(tmp_path, monkeypatch):
    """Chave EMITIDAS_DO_MESMO_DOCUMENTO: mesma soma com divisão diferente usa um documento só; total diferente, espécie ausente ou soma que já bate não mudam."""
    f, d = _e04_puro(tmp_path, monkeypatch).mesmo_documento_nas_especies, date(2018, 12, 28)

    def caso(a, b, ref_a=date(2019, 5, 30), ref_b=date(2019, 3, 27), indet=False):
        tab = {i: {e: None if q is None else {"doc_id": i, "q": q, "ref": r} for e, q in zip(("ON", "PN"), par)} for i, par, r in (("A", a, ref_a), ("B", b, ref_b))}
        s = f({"ON": tab["A"]["ON"], "PN": tab["B"]["PN"]}, lambda i, e: tab[i][e], lambda e, x: None if indet else x["q"], d)
        return {e: x["doc_id"] for e, x in s.items()}
    assert caso((15359181.0, 0.0), (12408814.0, 2950367.0)) == {"ON": "B", "PN": "B"}          # 015458: o FRE de 03/2019 é o mais próximo
    assert caso((15359181.0, 0.0), (12408814.0, 2950367.0), ref_a=date(2018, 12, 31)) == {"ON": "A", "PN": "A"}
    assert caso((100.0, 0.0), (100.0, 50.0)) == {}                                            # totais diferentes: aumento ou redução, não conversão
    assert caso((18583004.0, None), (9291502.0, 18582348.0)) == {}                            # 012319 09/2014: o ato só traz a ON
    assert caso((60.0, 40.0), (60.1, 40.0)) == {} and caso((15.0, 0.0), (12.0, 3.0), indet=True) == {}
    assert f({"ON": {"doc_id": "A", "q": 1.0, "ref": d}, "PN": None}, None, None, d) == {}


def _v2_05_pacote(tmp_path, monkeypatch):
    _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))
    monkeypatch.setitem(sys.modules, "comum", _modulo("comum", (PASTA / "camada" / "comum.py").read_text("utf8"), PASTA / "camada" / "comum.py"))
    return _modulo("v2_05_pacote", (PASTA / "camada" / "v2_05_eventos.py").read_text("utf8"), PASTA / "camada" / "v2_05_eventos.py")


def test_v2_05_data_ex_documentada(tmp_path, monkeypatch):
    """Chave "eventos_data_ex": a data do documento vale para o evento do FRE da companhia, aprovação e razão; sem a chave nada muda; linha sem evento para a rodada."""
    m, D = _v2_05_pacote(tmp_path, monkeypatch), date.fromisoformat
    ev = pl.DataFrame({"company_id": ["A", "A", "B"], "classe": ["ON", "PN", "ON"], "data_aprovacao": [D("2022-12-14")] * 3, "razao": [0.12499999985, 0.125, 0.125],
                       "data_ex": [None, D("2023-03-01"), None], "erro_salto": [None, 0.05, None], "ticker_salto": [None, "X4", None], "sinal_cotahist": [None, True, None]},
                      schema_overrides={"data_ex": pl.Date, "erro_salto": pl.Float64, "ticker_salto": pl.String, "sinal_cotahist": pl.Boolean})
    assert m.data_ex_documentada(ev, None) is ev
    arq = tmp_path / "ex.csv"
    _csv(arq, ["company_id", "data_aprovacao_fre", "razao", "data_ex"], [["A", "2022-12-14", "0.125", "2023-02-09"]])
    s = m.data_ex_documentada(ev, arq)
    assert s["data_ex"].to_list() == [D("2023-02-09"), D("2023-02-09"), None] and s.columns == ev.columns and s["erro_salto"].to_list() == [None, None, None]
    assert s["razao"].to_list() == ev["razao"].to_list()
    _csv(arq, ["company_id", "data_aprovacao_fre", "razao", "data_ex", "razao_documento"], [["A", "2022-12-14", "0.125", "2023-02-09", "0.12"], ["B", "2022-12-14", "0.125", "2023-02-10", ""]])
    s = m.data_ex_documentada(ev, arq)          # a razão do documento, quando escrita, vale no lugar da do FRE (020125)
    assert s["razao"].to_list() == [0.12, 0.12, 0.125] and s["data_ex"].to_list() == [D("2023-02-09"), D("2023-02-09"), D("2023-02-10")] and s.columns == ev.columns
    _csv(arq, ["company_id", "data_aprovacao_fre", "razao", "data_ex"], [["A", "2022-12-14", "0.1", "2023-02-09"]])
    with pytest.raises(SystemExit, match="sem evento do FRE"):
        m.data_ex_documentada(ev, arq)


def test_eventos_data_ex_da_2_25():
    """Cada data ex tem documento, sha256 e trecho, e o documento foi entregue até o dia seguinte à data ex (a ata da 008605 saiu um dia depois); a data é a escrita no
    documento ou, sem negociação em volta, a da assembleia; a 2.24 não lê o arquivo."""
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8")) for v in ("25", "24"))
    assert "eventos_data_ex" not in v24
    for r in csv.DictReader((ROOT / v25["eventos_data_ex"]).read_text("utf8").splitlines()):
        assert len(r["sha256"]) == 64 and r["trecho_literal"] and r["numProtocolo"] and float(r["razao"]) > 0, r["company_id"]
        assert r["data_aprovacao_fre"] <= r["data_ex"] and r["prova_da_data"] in ("literal", "sem_negociacao", "data_base", "aprovacao"), r["company_id"]
        # 025500: grupamento de antes da listagem (10/02/2021), sem negociação; o documento é o da oferta, de 09/02/2021
        if r["prova_da_data"] == "aprovacao":       # evento de antes das linhas alcançadas, provado pelo 17.3; a data ex exata não muda nenhuma
            assert r["data_ex"] == r["data_aprovacao_fre"] and "a posição usada" in r["observacao"], r["company_id"]
            continue
        assert (date.fromisoformat(r["documento_data_entrega"]) - date.fromisoformat(r["data_ex"])).days <= {"BR_CVM_025500": 119}.get(r["company_id"], 1), r["company_id"]


def test_eventos_fora_do_razao_que_alcancam_linha():
    """O evento sem data ex alcança a linha cuja posição é de antes dele e cuja data é igual ou posterior; o lido sai; duplicata da B3 e evento no razão não entram."""
    from marketdata.ff3 import eventos_fora_do_razao as efr
    D = date.fromisoformat
    ev = pl.DataFrame({"company_id": ["A", "A", "B"], "data_aprovacao": [D("2020-10-13"), D("2020-10-13"), D("2020-01-01")], "classe": ["ON", "PN", "ON"], "label": "GRUPAMENTO",
                       "razao": [0.5, 0.5, 2.0], "status": ["ex_nao_localizado", "ex_nao_localizado", "ok"]})
    desc = pl.DataFrame({"company_id": ["B", "C"], "data_aprovacao": [D("2020-01-01"), D("2020-01-01")], "classe": ["ON", "ON"], "label": "DESDOBRAMENTO", "razao": [1.13, 3.0],
                         "motivo": ["razao_quebrada", "duplicata_de_evento_b3"]})
    linha = {"finalidade": "mensal", "emitidas_PN": 0.0, "ref_PN": D("2020-09-30"), "doc_PN": "1", "tes_PN": None, "tes_ref_PN": None, "tes_doc_PN": None, "doc_ON": "1", "tes_doc_ON": "1"}
    cap = pl.DataFrame([{**linha, "company_id": c, "ano_mes": d[:7], "d": D(d), "emitidas_ON": 100.0, "ref_ON": D(r), "tes_ON": 0.0, "tes_ref_ON": D(r)}
                        for c, d, r in (("A", "2020-09-30", "2020-06-30"), ("A", "2020-10-13", "2020-09-30"), ("A", "2020-12-30", "2020-10-13"), ("B", "2020-02-28", "2019-12-31"), ("C", "2020-02-28", "2019-12-31"))],
                       schema_overrides={"tes_PN": pl.Float64, "tes_ref_PN": pl.Date, "tes_doc_PN": pl.String})
    fora = efr.fora_do_razao(ev, desc)
    sem_data = ev.with_columns(pl.when(pl.col("company_id") == "A").then(None).otherwise(pl.col("data_aprovacao")).alias("data_aprovacao"))
    assert efr.fora_do_razao(sem_data, desc).height == 1 and efr.sem_data_de_aprovacao(sem_data, desc) == 2 and efr.sem_data_de_aprovacao(ev, desc) == 0       # contados, não calados
    x = efr.linhas_alcancadas(fora, cap)
    assert fora.height == 3 and x.select("company_id", "ano_mes", "posicao", "valor_com_evento").rows() == [("A", "2020-10", "emitidas", 50.0), ("B", "2020-02", "emitidas", pytest.approx(113.0))]
    razao = pl.DataFrame({"company_id": ["A", "A", "B"], "classe": ["ON", "PNA", "ON"], "data_ex": [D("2020-11-16"), D("2022-01-03"), D("2020-01-02")], "razao": [0.5, 0.5, 2.0]})
    assert efr.sem_os_do_razao(fora, razao).select("company_id", "classe").sort("company_id").rows() == [("A", "PN"), ("B", "ON")]     # outra data e outra razão ficam
    lidos = pl.DataFrame({"company_id": ["A", "B"], "data_aprovacao_fre": ["2020-10-13", "2020-01-01"], "razao": ["0.5", "2"]})
    assert efr.nao_lidas(x, lidos)["company_id"].to_list() == ["B"]                            # outra razão na mesma data não vale como leitura
    lista = list(csv.DictReader((ROOT / "versionado/insumos/ff3/eventos_fora_do_razao_lidos_2_25.csv").read_text("utf8").splitlines()))
    assert lista and all(r["situacao"] in ("certa", "pendente") and r["causa"] for r in lista)
    no_razao = {(r["company_id"], r["data_aprovacao_fre"]) for r in csv.DictReader((ROOT / "versionado/insumos/ff3/eventos_data_ex_2_25.csv").read_text("utf8").splitlines())}
    assert not no_razao & {(r["company_id"], r["data_aprovacao_fre"]) for r in lista}


def test_e04_aumento_repetido_na_homologacao(tmp_path, monkeypatch):
    """O mesmo aumento, datado pela aprovação num FRE e pela homologação no seguinte, conta uma vez; o próprio fluxo curado e outro aumento parecido ficam."""
    f, D = _e04_puro(tmp_path, monkeypatch).aumento_repetido_na_homologacao, date.fromisoformat
    c = [(D("2016-03-24"), D("2016-06-20"), 23328707.0)]
    assert f(D("2016-06-20"), 23328707.0, c) and f(D("2016-06-22"), 23333334.0, c)
    assert not f(D("2016-03-24"), 23333334.0, c) and not f(D("2016-06-20"), 11472612.0, c) and not f(D("2017-03-31"), 23328707.0, c) and not f(D("2016-06-20"), 1.0, ())
    assert not f(D("2022-09-22"), 36741524.0, [(D("2021-12-22"), D("2021-12-22"), 36887787.0)])     # 016861: outro aumento
    assert not f(D("2016-03-25"), 100.0, [(D("2016-03-24"), D("2016-03-25"), 100.0)])                # aprovação e homologação juntas: não separa


def test_e04_total_da_ata_na_sucessao(tmp_path, monkeypatch):
    """025003 (JSL para Simpar, 09/2020): o total da ata da operação vale desde a entrega; movimento da sucessora entre a ata e o primeiro pregão para a rodada."""
    f, D = _e04_puro(tmp_path, monkeypatch).total_da_ata_na_sucessao, date.fromisoformat
    ata, p = (206032081.0, D("2020-08-05"), "781706"), D("2020-09-18")
    antes, depois = [(D("2020-08-05"), "ON", 57940374.0, D("2020-08-05"))], [(D("2020-10-06"), "ON", 133611.0, None)]
    assert f(ata, [], antes + depois, "ON", p, D("2020-09-30")) == 206032081.0 and f(None, [], antes, "ON", p, D("2020-09-30")) is None
    assert f((206032081.0, D("2020-09-10"), "1"), [], [], "ON", p, D("2020-09-09")) is None                 # antes da entrega não se conhece
    for ev, fl in (([(D("2020-09-01"), "ON", 2.0)], []), ([], [(D("2020-09-01"), "ON", 1.0, None)])):
        with pytest.raises(SystemExit):
            f(ata, ev, fl, "ON", p, D("2020-09-30"))
        assert f(ata, [(x[0], "PN", *x[2:]) for x in ev], [(x[0], "PN", *x[2:]) for x in fl], "ON", p, D("2020-09-30")) == 206032081.0
    with pytest.raises(SystemExit):
        f((1.0, D("2020-09-20"), "1"), [], [], "ON", p, D("2020-09-30"))


def test_e04_sucessao_sem_a_unit(tmp_path, monkeypatch):
    """Chave SUCESSAO_SEM_A_UNIT (025640 03/2021, a antiga AES Tietê): 0,2 por ON e por PN; a unit (1 por 1) é feita das mesmas ações e somava a PN de novo."""
    e04 = _e04_puro(tmp_path, monkeypatch)
    on, pn, unit = ("A", "ON", "ON", 0.2, None, None), ("A", "PN", "ON", 0.2, None, None), ("A", "UNT", "ON", 1.0, None, None)
    assert e04.sucessao_sem_a_unit([unit, on, pn]) == [on, pn]
    so_unit = ("B", "UNT", "ON", 1.0, None, None)                                    # sem linha das ações, a da unit é a única informação e fica
    assert e04.sucessao_sem_a_unit([on, so_unit]) == [on, so_unit]


def test_e04_aumento_somado_a_outro_da_mesma_homologacao(tmp_path, monkeypatch):
    """O FRE que soma na data da homologação o aumento de outra data de aprovação fica só com o desta data (027740); soma diferente ou outra homologação não mudam."""
    f, D = _e04_puro(tmp_path, monkeypatch).aumento_sem_os_da_mesma_homologacao, date.fromisoformat
    h = D("2017-12-21")
    c = [(D("2017-10-02"), h, 799633206.0), (h, h, 1732538613.0)]
    assert f(h, 2532171819.0, c) == 1732538613.0 and f(h, 1732538613.0, c) == 1732538613.0 and f(D("2017-10-02"), 799633206.0, c) == 799633206.0
    assert f(h, 2600000000.0, c) == 2600000000.0 and f(h, 2532171819.0, c[1:]) == 2532171819.0 and f(h, 2532171819.0, ()) == 2532171819.0
    assert f(h, 2532171819.0, [(D("2017-10-02"), D("2017-11-30"), 799633206.0), c[1]]) == 2532171819.0


def test_e04_data_das_acoes_escrita_no_documento(tmp_path, monkeypatch):
    """Coluna "data_das_acoes" de fluxos_curados: o aumento conta na data escrita e na base dela, mesmo com o desdobramento da mesma assembleia no meio (022330: 24.001.000
    vezes 25, mais 29.000.000 já desdobradas = 629.025.000); o quadro que já o traz não muda."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    MQ, t, h, chave = e04.MQ, D("2011-10-14"), D("2011-10-25"), {("ON", D("2011-10-14"))}
    ev, fl, homol = [(D("2011-10-17"), "ON", 25.0, D("2011-10-14"))], [(t, "ON", 29000000.0, h)], {("ON", t): h}
    assert e04.fluxos_na_homologacao(fl, homol, ev, "ON", D("2011-06-06"))[0] == fl                                      # sem a data escrita, o evento no meio segura
    novo = e04.fluxos_na_homologacao(fl, homol, ev, "ON", D("2011-06-06"), na_base=chave)[0]
    assert novo == [(h, "ON", 29000000.0, h)]

    def leva(q, ref, d, fl_):
        return sum(MQ.projetar(MQ.Empresa(ev, fl_, [], [], []), "ON", q, ref, d, d, "emit", {}, prova=d)[0].values())
    assert leva(24001000.0, D("2011-06-06"), D("2011-10-31"), novo) == 629025000.0
    ref = D("2011-11-22")                                                                                              # FRE 13108, com o total de depois
    pares = lambda sem_, com_, _a: iter([tuple(leva(24001000.0, D("2011-06-06"), ref, x_) for x_ in (sem_, com_))])
    for q, soma in ((629025000.0, 0.0), (600025000.0, 29000000.0)):                                                    # o quadro certo não muda; o de antes do aumento recebe-o
        assert e04.conferir_aumento_na_ancora(fl, novo, homol, ev, "ON", ref, q, pares, na_base=chave) == (novo, soma, False)


def test_e04_fluxo_que_nao_ocorreu(tmp_path, monkeypatch):
    """Chave "fluxos_curados", efeito "nao_ocorreu": sai só o movimento do mesmo sinal e quantidade (1%); a marca vale só para a linha com informação de antes da prova."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    f, p = e04.fluxo_nao_ocorreu, D("2022-05-10")
    assert f(75000000.0, [(75000000.0, p)]) == p and f(-18000000.0, [(-18000000.0, p)]) == p
    assert f(18000000.0, [(-18000000.0, p)]) is None and f(1775.0, [(75000000.0, p)]) is None and f(75000000.0, ()) is None and f(None, [(1.0, p)]) is None
    m, nao = e04.prova_do_que_nao_houve, {(D("2022-03-25"), "ON", p)}
    assert m(nao, {"ON": D("2021-12-31")}, D("2022-04-30"), D("2022-04-29")) == p                # antes da prova: marca
    assert m(nao, {"ON": D("2021-12-31")}, D("2022-05-31"), D("2022-05-31")) is None             # depois da prova
    assert m(nao, {"ON": D("2022-03-31")}, D("2022-04-30"), D("2022-04-29")) is None             # a âncora é posterior: o movimento não entraria
    assert m(nao, {"ON": D("2022-03-31")}, D("2022-04-30"), D("2022-03-01")) == p                # projeção para trás
    assert m(nao, {"PN": D("2021-12-31")}, D("2022-04-30"), D("2022-04-29")) is None


def test_e04_atos_dos_16_aumentos(tmp_path, monkeypatch):
    """Atos lidos em 24/12/2026, com as linhas do arquivo curado: o FRE com o quadro de antes, entregue no dia do ato ou depois, recebe o aumento (023140 04/2013, 022187 10/2010),
    e o mês seguinte não o conta duas vezes; a 022780 só entra como "substitui", porque a âncora cai entre a aprovação e a ata, sem documento anterior; a âncora de antes projeta."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    arq = ROOT / json.loads((ROOT / "config/ff3/v2_25_pacote.json").read_text("utf8"))["fluxos_curados"]
    curado = {(r["company_id"][-6:], r["especie"], r["numProtocolo"]): r for r in csv.DictReader(arq.read_text("utf8").splitlines())}

    def linha(chave, ref, q, docs, d, quadro=None, efeito=None):
        r, esp = curado[chave], chave[1]
        t, ent, delta = D(r["data_fluxo"]), D(r["documento_data_entrega"]), float(r["quantidade_documento_especie"])
        das = D(r["data_das_acoes"]) if r["data_das_acoes"] else None
        total = float(r["total_depois_especie"]) if r["total_depois_especie"] else None
        ref, d = D(ref), D(d)
        if (efeito or r["efeito"]) == "substitui":
            fl, homol = [(das or max(t, ent), esp, delta, ent)], {}
        else:
            fl, homol = [(t, esp, delta, ent)], {(esp, t): das or ent}

        def levar(q_, r_, fl_, ate):
            return e04.MQ.projetar(e04.MQ.Empresa([], fl_, [], [], []), esp, q_, r_, ate, D("2030-01-01"), "emit", None)[0][esp]

        def anteriores(sem_, com_, antes_de):
            return ((levar(q_, D(r_), sem_, ref), levar(q_, D(r_), com_, ref)) for r_, q_ in docs if D(r_) < antes_de)
        base, duvida = e04.fluxos_na_homologacao(fl, homol, [], esp, ref, q, anteriores)
        base, soma, duvida_2 = e04.conferir_aumento_na_ancora(fl, base, homol, [], esp, ref, q, anteriores, lambda h_: [levar(q_, D(r_), base, ref) for r_, q_ in docs if h_ <= D(r_) < ref],
                                                              lambda ch_: total, quadro=quadro and D(quadro), total_no_ato=lambda ch_: total)
        return levar(q + soma, ref, base, d), duvida or duvida_2
    assert linha(("023140", "ON", "377213"), "2013-04-26", 70000000.0, (), "2013-04-30", "2013-04-03") == (116376811.0, False)
    assert linha(("023140", "ON", "377213"), "2013-05-29", 122173912.0, (("2013-04-26", 70000000.0),), "2013-05-31", "2013-05-07") == (122173912.0, False)
    hrt = ("022187", "ON", "263191")
    assert linha(hrt, "2010-10-29", 2557060.0, (), "2010-10-29", "2010-08-31") == (4495849.0, False)
    assert linha(hrt, "2010-11-18", 4495849.0, (("2010-10-29", 2557060.0),), "2010-11-30", "2010-08-31") == (4495849.0, False)
    uni = ("022780", "ON", "333180")
    assert linha(uni, "2012-04-26", 56950000.0, (), "2012-04-30") == (66086364.0, False) and linha(uni, "2012-05-31", 66086364.0, (("2012-04-26", 56950000.0),), "2012-05-31") == (66086364.0, False)
    assert linha(uni, "2012-04-26", 56950000.0, (), "2012-04-30", efeito="confere") == (56950000.0, True)
    pn = (("2017-12-19", 2926236825.0), ("2017-11-28", 2884448445.0))
    assert linha(("012653", "PN", "594868"), "2018-01-30", 2958509585.0, pn, "2018-01-31") == (3425207185.0, False)
    assert linha(("012653", "PN", "594868"), "2018-02-16", 3425207185.0, (("2018-01-30", 2958509585.0), *pn), "2018-02-28") == (3425207185.0, False)
    # a Taesa com a âncora em 18/07 (data efetiva do quadro) ou em 19/07 (entrega)
    for ref in ("2012-07-18", "2012-07-19"):
        assert linha(("020257", "ON", "345194"), ref, 203517711.0, (("2012-06-11", 203517711.0),), "2012-07-31") == (227517711.0, False)
        assert linha(("020257", "PN", "345194"), ref, 59981196.0, (("2012-06-11", 59981196.0),), "2012-07-31") == (107981196.0, False)
    for chave, ref, q, d, certo in ((("016101", "ON", "1088928"), "2023-04-03", 51139921.0, "2023-04-28", 60416860.0), (("019305", "ON", "1416018"), "2025-07-29", 126841532.0, "2025-08-29", 136841532.0),
                                    (("021237", "ON", "1294916"), "2024-10-23", 1813269000.0, "2024-10-31", 1932591767.0), (("021300", "ON", "535641"), "2016-10-13", 162735921.0, "2016-10-31", 202735921.0),
                                    (("021431", "ON", "1499161"), "2026-03-23", 633420823.0, "2026-03-31", 704009059.0), (("022470", "ON", "1210903"), "2024-01-31", 6748926848.0, "2024-03-28", 7389952489.0)):
        assert linha(chave, ref, q, (), d) == (certo, False) and certo == float(curado[chave]["total_depois_especie"]), chave
    assert any(r["company_id"] == "BR_CVM_019305" and r["doc_id"] == "151684" for r in csv.DictReader((ROOT / "versionado/insumos/ff3/descartes_curados_2_25.csv").read_text("utf8").splitlines()))
    # erro provado, 24/12/2026: a 011762 conta no primeiro pregão (26/10/2017), com o FRE do dia do ato no quadro antigo; a 022500 só em 02/02/2016, e janeiro fica com a quantidade de antes
    vul, bph = ("011762", "ON", "583471"), ("022500", "ON", "499288")
    assert linha(vul, "2017-10-24", 185230346.0, (("2017-08-21", 185230346.0),), "2017-10-31", "2016-03-16") == (245756346.0, False)
    assert linha(vul, "2017-11-06", 245756346.0, (("2017-10-24", 185230346.0), ("2017-08-21", 185230346.0)), "2017-11-30", "2017-10-24") == (245756346.0, False)
    assert linha(bph, "2016-01-30", 7261021.0, (("2015-12-08", 7261021.0),), "2016-01-29", "2015-10-26") == (7261021.0, False)
    assert linha(bph, "2016-02-26", 113081127.0, (("2016-01-30", 7261021.0), ("2015-12-08", 7261021.0)), "2016-02-29", "2016-01-29") == (113081127.0, False)
    # segunda parte: a ata de 19/09/2012 conta 1.386.206 ações que o FRE de 28/09 não traz; a DFP de 2016 da 020702 já traz a conversão de março, que não entra de novo e sai de dezembro
    mnv, viv = ("020931", "ON", "351793"), ("020702", "ON", "554506")
    assert linha(mnv, "2012-09-28", 105772338.0, (("2012-08-16", 105772338.0), ("2012-06-15", 105351638.0)), "2012-09-28", "2012-07-20") == (108807556.0, False)
    assert linha(mnv, "2012-10-31", 108807556.0, (("2012-09-28", 105772338.0), ("2012-08-16", 105772338.0)), "2012-10-31", "2012-09-19") == (108807556.0, False)
    dfp = (("2016-10-07", 3414193.0),)
    assert linha(viv, "2016-12-31", 4298000.0, dfp, "2017-03-31") == (4298000.0, False) and linha(viv, "2016-12-31", 4298000.0, dfp, "2016-12-29") == (3414062.0, False)
    assert linha(viv, "2017-04-07", 4298124.0, (("2016-12-31", 4298000.0), *dfp), "2017-04-28", "2017-03-27") == (4298124.0, False)


def test_gol_2015_aumento_so_depois_da_homologacao():
    """019569: os FRE de 07 e 08/2015 contam o aumento aprovado em 14/07/2015 e homologado em 04/09/2015; a leitura curada volta ao integralizado do mesmo quadro, e a diferença é o aumento inteiro."""
    ler = lambda p: list(csv.DictReader((ROOT / p).read_text("utf8").splitlines()))
    leit = {r["doc_id"]: r for r in ler("versionado/insumos/ff3/leituras_curadas_2_25.csv") if r["company_id"] == "BR_CVM_019569" and r["doc_id"] in ("49208", "50370")}
    assert len(leit) == 2 and {r["especie"] for r in leit.values()} == {"PN"}
    for r in leit.values():
        assert int(r["quantidade_lida"]) - int(r["quantidade_certa"]) == 64065611
        assert "<QuantidadeAcoesPreferenciais>139318357</QuantidadeAcoesPreferenciais>" in r["trecho_literal"].split(" | ")[1]
    for r in ler("versionado/audits/ff3_gol_2015_20261224/valores_esperados.csv"):
        assert int(r["emitidas_PN_depois"]) == 139318357 and int(r["emitidas_PN_depois"]) - int(r["tesouraria_PN"]) == int(r["q_PN_depois"])


def test_erro_provado_da_2_25_tem_os_valores_esperados():
    """Segundo lote do erro provado (24/12/2026): cada linha esperada muda por um documento curado; a quantidade de depois é a emitida menos a tesouraria, e o valor segue o preço de antes."""
    ff3, esp = ROOT / "versionado/insumos/ff3", ROOT / "versionado/audits/ff3_erro_provado_20261224/valores_esperados.csv"
    ler = lambda p: list(csv.DictReader(p.read_text("utf8").splitlines()))
    linhas, desc, leit = ler(esp), ler(ff3 / "descartes_curados_2_25.csv"), {r["caso"]: r for r in ler(ff3 / "leituras_curadas_2_25.csv")}
    assert len(linhas) == len({(r["company_id"], r["ano_mes"], r["finalidade"]) for r in linhas}) == 110
    for r in linhas:
        e, t, q, me = (float(r[k]) for k in ("emitidas_ON_depois", "tesouraria_ON_depois", "q_ON_depois", "me_documental_depois"))
        assert q == e - t > 0 and me > 0, r
        if r["me_documental_antes"]:
            soma = lambda s: float(r[f"q_ON_{s}"]) + float(r[f"q_PN_{s}"])
            assert abs(me / soma("depois") / (float(r["me_documental_antes"]) / soma("antes")) - 1) < 0.005, r     # com PN, o preço médio muda com o peso das espécies
        else:
            assert r["causa_antes"], r
    tes = {c: {r["doc_id"] for r in desc if r["company_id"] == f"BR_CVM_{c}" and r["campos"] == "tesouraria"} for c in ("016616", "019615", "022349", "022187", "021148")}
    assert len(tes["016616"]) == 26 and tes["019615"] == {"88803"} and tes["022349"] >= {"98404"} and tes["022187"] >= {"123803"} and tes["021148"] == {"160151", "160192"}
    assert [leit[k]["quantidade_certa"] for k in ("L_008605_122271_ON", "L_008605_122271_PN", "L_022500_21419_ON", "L_022500_19701_ON", "L_022500_21061_ON")] == ["122190540", "160896", "254649970", "237973719", "239649970"]


def test_lote_rad_2_tem_os_valores_esperados():
    """Segundo lote do RAD (24/12/2026): cada linha esperada fecha com o preço, e a quantidade de depois está escrita numa linha curada entregue até o fim do mês (ou numa leitura curada, com a prova na linha)."""
    ff3, aud = ROOT / "versionado/insumos/ff3", ROOT / "versionado/audits/ff3_quantidades_lote_rad_2_20261224"
    ler = lambda p: list(csv.DictReader(p.read_text("utf8").splitlines()))
    linhas, curadas = ler(aud / "valores_esperados.csv"), ler(ff3 / "quantidades_curadas_2_25.csv")
    leituras = {(r["company_id"], r["especie"], float(r["quantidade_certa"])) for r in ler(ff3 / "leituras_curadas_2_25.csv")}
    num = lambda v: float(v or 0)
    assert len(linhas) == len({(r["company_id"], r["ano_mes"], r["finalidade"]) for r in linhas}) == 57
    assert len({r["company_id"] for r in linhas}) == 24 and sum(not r["me_documental_antes"] for r in linhas) == 40
    sem_linha = set()
    for r in linhas:
        a, m = map(int, r["ano_mes"].split("-"))
        fim = (date(a + m // 12, m % 12 + 1, 1) - timedelta(days=1)).isoformat()
        me = 0.0
        for e in ("ON", "PN"):
            q = num(r[f"q_{e}_depois"])
            assert q == num(r[f"emitidas_{e}_depois"]) - num(r[f"tesouraria_{e}_depois"]) >= 0, r
            me += q * num(r[f"p_{e}"])
            if num(r[f"emitidas_{e}_depois"]) and not any(c["company_id"] == r["company_id"] and c["especie"] == e and num(c["emitidas"]) == num(r[f"emitidas_{e}_depois"]) and c["data_pub"] <= fim for c in curadas) \
               and (r["company_id"], e, num(r[f"emitidas_{e}_depois"])) not in leituras:
                sem_linha.add((r["company_id"], r["ano_mes"], e))
        assert me > 0 and abs(me - num(r["me_documental_depois"])) < 0.01, r
    # emitidas do FRE já aceito (a nota só dá a tesouraria), grupamento de 20 para 1 depois da ata, e cancelamento com prova posterior
    assert sem_linha == {("BR_CVM_011312", "2022-05", "ON"), ("BR_CVM_021440", "2012-12", "ON"), ("BR_CVM_021440", "2013-03", "ON"), ("BR_CVM_021440", "2013-04", "ON"),
                         ("BR_CVM_011975", "2026-06", "ON"), ("BR_CVM_011975", "2026-06", "PN"), ("BR_CVM_027910", "2026-09", "ON"),
                         ("BR_CVM_027910", "2026-09", "PN")}


def test_triagem_nao_descarta_a_azul_depois_da_conversao(tmp_path, monkeypatch):
    """024112, 01/2026: sem a ata da conversão (75 ON por PN), o FRE de 26/01/2026 fica mais de 50 vezes acima do anterior e cai; com a ata curada, fica. O FRE sem apoio segue caindo."""
    import polars as pl
    m = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))
    ata = next(r for r in csv.DictReader((ROOT / "versionado/insumos/ff3/quantidades_curadas_2_25.csv").read_text("utf8").splitlines()) if r["caso"] == "Q_024112_1466570_ON")
    docs = [("FRE", "153536", "2025-11-24", 2128965121.0), ("FRE", "153978", "2025-12-23", 2128965121.0), ("ATA", ata["doc_id"], ata["data_pub"], float(ata["emitidas"])), ("FRE", "154460", "2026-01-26", 693984596507447.0)]

    def caem(ds):
        e = pl.DataFrame([{"company_id": "BR_CVM_024112", "especie": "ON", "tipo_doc": t, "doc_id": d, "versao": 1, "data_pub": date.fromisoformat(p), "data_ref": date.fromisoformat(p),
                           "data_ref_efetiva": date.fromisoformat(p), "data_autorizacao_17_1": None, "emitidas": q} for t, d, p, q in ds], schema_overrides={"data_autorizacao_17_1": pl.Date})
        ev = pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "data_ex": pl.Date, "razao": pl.Float64})
        return set(m.triagem(e, ev).filter(pl.col("descartado_por_inconsistencia"))["doc_id"])
    assert caem([*docs[:2], docs[3]]) == {"154460"} and caem(docs) == set()


def test_e04_aumento_curado_com_conversao_no_meio(tmp_path, monkeypatch):
    """015458: aumento homologado em 02/2017 (total no ato) e conversão de PN em ON em 07/2017; o FRE de depois com o quadro de antes do aumento, ou de antes da conversão, vale
    o total do ato com a conversão, nas duas espécies e sem depender da ordem em que são projetadas; o quadro certo não muda."""
    e04, D = _e04_puro(tmp_path, monkeypatch), date.fromisoformat
    MQ, a, ref, h = e04.MQ, D("2017-10-31"), D("2017-10-01"), D("2017-02-03")
    cv = [(D("2017-07-03"), "PN", "ON", 1.0, 7288314.0, D("2017-07-13"))]
    antes, total = {"ON": 1996476.0, "PN": 3990633.0}, {"ON": 5120500.0, "PN": 10238681.0}
    fl = [(D("2016-11-24"), e_, total[e_] - antes[e_], h) for e_ in ("ON", "PN")]
    homol, tr = {(e_, D("2016-11-24")): h for e_ in ("ON", "PN")}, e04.transferencias_conhecidas(cv, a)
    assert tr == {(D("2017-07-03"), "conversao", "ON"): 7288314.0} and e04.transferencias_conhecidas(cv, D("2017-07-05")) == {}
    base = [(h, *f_[1:]) for f_ in fl]

    def soma(esp, q):
        def leva(q_, r_, fl_, cv_):
            st, inf = MQ.projetar(MQ.Empresa([], fl_, cv_, [], []), esp, q_, r_, ref, a, "emit", tr, prova=a)
            return None if inf["indeterminado"] else sum(st.values())

        def pares(cv_):
            def g(sem_, com_, _antes):
                p_ = tuple(leva(antes[esp], D("2016-06-30"), x_, cv_) for x_ in (sem_, com_))
                return iter([] if any(q_ is None or q_ <= 0 for q_ in p_) else [p_])
            return g
        return e04.conferir_aumento_na_ancora(fl, base, homol, [], esp, ref, q, pares(cv), lambda h_: [], lambda ch_: leva(total[esp], h, base, cv), pares([]))
    for esp, certo in (("ON", 12408814.0), ("PN", 2950367.0)):
        for q in (antes[esp], total[esp], certo):
            fl_, s_, duv = soma(esp, q)
            assert q + s_ == certo and not duv, (esp, q)


def test_insumos_curados_tem_colunas_certas():
    """Vírgula sem aspas num trecho deslocava as colunas: o csv.DictReader aceitava e o e02 parava na leitura (E5ak). Toda linha tem as colunas do cabeçalho, e o polars lê."""
    import polars as pl
    arquivos = sorted((ROOT / "versionado" / "insumos" / "ff3").glob("*.csv"))
    assert arquivos
    for a in arquivos:
        with open(a, encoding="utf8", newline="") as f:
            linhas = list(csv.reader(f))
        assert {len(r) for r in linhas} == {len(linhas[0])}, a.name
        assert pl.read_csv(a, infer_schema_length=0).height == len(linhas) - 1, a.name


def test_descartes_curados_da_2_25():
    """Cada descarte tem prova com sha256 e trecho, e nenhum se repete; a 2.24 não lê o arquivo."""
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8")) for v in ("25", "24"))
    assert "descartes_curados" not in v24
    linhas = list(csv.DictReader((ROOT / v25["descartes_curados"]).read_text("utf8").splitlines()))
    assert linhas and len({(r["company_id"], r["doc_id"], r["especie"]) for r in linhas}) == len({r["caso"] for r in linhas}) == len(linhas)
    for r in linhas:
        assert r["especie"] in ("ON", "PN") and set(r["campos"].split(";")) <= {"emitidas", "tesouraria"}, r["caso"]
        assert len(r["sha256"]) == 64 and r["trecho_literal"] and r["motivo"] and r["evidencia_doc"] and date.fromisoformat(r["evidencia_disponivel_desde"]), r["caso"]


def test_leituras_curadas_da_2_25():
    """Cada leitura corrigida muda a quantidade, tem prova com sha256 e trecho (sem CPF) e não se repete nem está nos descartes; idem o evento sem quantidade; a 2.24 não lê."""
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8")) for v in ("25", "24"))
    assert not {"leituras_curadas", "eventos_sem_quantidade"} & set(v24)
    ler = lambda k: list(csv.DictReader((ROOT / v25[k]).read_text("utf8").splitlines()))
    linhas, chave = ler("leituras_curadas"), lambda r: (r["company_id"], r["doc_id"], r["especie"])
    assert len(linhas) >= 40 and len({chave(r) for r in linhas}) == len({r["caso"] for r in linhas}) == len(linhas)
    assert not {chave(r) for r in linhas} & {chave(r) for r in ler("descartes_curados")}
    for r in linhas:
        assert r["especie"] in ("ON", "PN") and int(r["quantidade_certa"]) > 0 and int(r["quantidade_lida"]) != int(r["quantidade_certa"]), r["caso"]
    for r in linhas + ler("eventos_sem_quantidade"):
        assert re.fullmatch(r"[0-9a-f]{64}", r["sha256"]) and r["trecho_literal"] and r["motivo"] and r["evidencia_doc"] and date.fromisoformat(r["evidencia_disponivel_desde"])
        assert not re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", r["trecho_literal"] + r["nota"])


def test_tesouraria_fre_curada_da_2_25(tmp_path, monkeypatch):
    """Tesouraria do FRE que soma ON e PN na linha das ON: a divisão do próprio documento fecha a soma e entra em cada espécie; a data sem divisão sai; a 2.24 não lê."""
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8")) for v in ("25", "24"))
    assert "tesouraria_fre_curada" not in v24
    linhas = list(csv.DictReader((ROOT / v25["tesouraria_fre_curada"]).read_text("utf8").splitlines()))
    assert len({r["caso"] for r in linhas}) == len({(r["doc_id"], r["data_ref"]) for r in linhas}) == len(linhas) == 48
    for r in linhas:
        assert re.fullmatch(r"[0-9a-f]{64}", r["sha256"]) and r["trecho_literal"] and r["nota"] and date.fromisoformat(r["data_ref"])
        assert bool(r["on_certa"]) == bool(r["pn_certa"]) and (not r["on_certa"] or int(r["on_certa"]) + int(r["pn_certa"]) == int(r["on_lida"])), r["caso"]
    m = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))
    D = date
    df = pl.DataFrame({"company_id": ["A", "A", "A", "B"], "doc_id": ["1", "1", "1", "1"], "especie": ["ON", "PN", "ON", "ON"],
                       "data_ref": [D(2010, 12, 31), D(2010, 12, 31), D(2009, 12, 31), D(2010, 12, 31)], "tesouraria": [30.0, 0.0, 20.0, 30.0]})
    assert m.dividir_tesouraria_fre(df, {}).equals(df)
    tc = {("A", "1", "2010-12-31"): (30.0, 10.0, 20.0), ("A", "1", "2009-12-31"): (20.0, None, None)}
    assert m.dividir_tesouraria_fre(df, tc).select("company_id", "especie", "tesouraria").rows() == [("A", "ON", 10.0), ("A", "PN", 20.0), ("B", "ON", 30.0)]
    with pytest.raises(SystemExit, match="já não traz"):
        m.dividir_tesouraria_fre(df, {("A", "1", "2010-12-31"): (31.0, 10.0, 21.0)})
    with pytest.raises(SystemExit, match="sem a leitura"):
        m.dividir_tesouraria_fre(df, {**tc, ("C", "9", "2010-12-31"): (3.0, 1.0, 2.0)})
    outro = df.filter(pl.col("company_id") == "A", pl.col("especie") == "ON").with_columns(pl.lit("2").alias("doc_id"))
    with pytest.raises(SystemExit, match="fora do arquivo"):
        m.dividir_tesouraria_fre(pl.concat([df, outro]), tc)


def test_quantidades_curadas_da_2_25(tmp_path, monkeypatch):
    """Total de ações escrito em ata ou proposta: cada documento traz todas as espécies da companhia (a 016101, a 020710, a 021148, a 022799, a 026069 e as lidas em 22/12/2026 só têm ON, e a ata da 024112 de 01/2026 extingue as PN), com sha256, e a quantidade no trecho; entra nos lotes documentais do e02."""
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8")) for v in ("25", "24"))
    assert "quantidades_curadas" not in v24
    linhas = list(csv.DictReader((ROOT / v25["quantidades_curadas"]).read_text("utf8").splitlines()))
    assert len({r["caso"] for r in linhas}) == len(linhas) >= 7
    especies = {}
    for r in linhas:
        especies.setdefault((r["company_id"], r["doc_id"]), []).append(r["especie"])
    assert all(sorted(e) == (["ON"] if d == "1466570" or c in ("BR_CVM_016101", "BR_CVM_020710", "BR_CVM_021148", "BR_CVM_022799", "BR_CVM_026069", "BR_CVM_015423", "BR_CVM_020702",
                                       "BR_CVM_006505", "BR_CVM_023310", "BR_CVM_025160", "BR_CVM_007811", "BR_CVM_003050", "BR_CVM_023485",
                                       "BR_CVM_009393", "BR_CVM_022349", "BR_CVM_025461", "BR_CVM_004723", "BR_CVM_021067", "BR_CVM_016292", "BR_CVM_020788", "BR_CVM_020990", "BR_CVM_020044", "BR_CVM_022020", "BR_CVM_024228", "BR_CVM_020141", "BR_CVM_024058", "BR_CVM_025135", "BR_CVM_025496", "BR_CVM_021130", "BR_CVM_003050", "BR_CVM_004030", "BR_CVM_025690", "BR_CVM_025763", "BR_CVM_019909", "BR_CVM_025836", "BR_CVM_019739", "BR_CVM_022608", "BR_CVM_023825", "BR_CVM_024848", "BR_CVM_026034", "BR_CVM_020346", "BR_CVM_024384", "BR_CVM_023248", "BR_CVM_014176", "BR_CVM_020540", "BR_CVM_020702", "BR_CVM_020907", "BR_CVM_023310", "BR_CVM_024821", "BR_CVM_019445", "BR_CVM_021881", "BR_CVM_016306", "BR_CVM_025011", "BR_CVM_020931", "BR_CVM_026123", "BR_CVM_021040",
                                       "BR_CVM_020877", "BR_CVM_020478", "BR_CVM_025500", "BR_CVM_020010", "BR_CVM_025445", "BR_CVM_027677", "BR_CVM_020087", "BR_CVM_025275", "BR_CVM_022500", "BR_CVM_013986", "BR_CVM_017434", "BR_CVM_019623", "BR_CVM_021440", "BR_CVM_025283",
                                       "BR_CVM_025658", "BR_CVM_026077") else ["ON", "PN"]) for (c, d), e in especies.items())
    for r in linhas:
        assert re.fullmatch(r"[0-9a-f]{64}", r["sha256"]) and date.fromisoformat(r["data_ref"]) <= date.fromisoformat(r["data_pub"]), r["caso"]
        no_trecho = {int(x.replace(".", "")) for x in re.findall(r"\d{1,3}(?:\.\d{3})+", r["trecho_literal"])}      # na 014524 o ato escreve a PN por classe (A e B)
        if r["doc_id"] in ("462773", "339220", "809031", "814600", "1461427", "281254",
                           "1084549", "1121041", "1148270", "1180603", "1322290", "1259736", "1290646", "1324054", "358960", "1426142", "mantidas_1451", "mantidas_3074",
                           "512195", "523029", "262751", "406245", "mantidas_259062", "mantidas_392165", "mantidas_1310156", "mantidas_1167992",
                           "1503157", "1517998", "1532531", "1543231", "1554639", "1565423", "1575805", "1442369", "1455077", "1465678", "1475611", "1555263", "1566742", "1576465",
                           "notas_113441", "notas_114301"):           # o ato traz só a mudança (da tesouraria ou das emitidas); o total de emitidas é o do FRE que a observação cita
            no_trecho |= {int(x.replace(".", "")) for x in re.findall(r"\d{1,3}(?:\.\d{3})+", r["observacao"])}
        assert not r["mudanca_possivel_desde"] or r["company_id"] == "BR_CVM_009989", r["caso"]      # só a mudança sem data provada: com ela preenchida, a linha de antes fica NA
        assert int(r["emitidas"]) in no_trecho | {0} | {a + b for a in no_trecho for b in no_trecho if a != b and r["caso"] in ("Q_014524_580662_PN", "Q_004537_598798_ON", "Q_004537_598798_PN")} | {a * 1000 for a in no_trecho if r["company_id"] == "BR_CVM_005983"}, r["caso"]      # a 005983 escreve "4.500 mil"
        assert not re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", r["trecho_literal"] + r["observacao"]), r["caso"]
    m = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24))

    class Etapa:
        def ler_csv(self, p, **k):
            return pl.read_csv(p, **k)
    antes = m.quantidades_curadas(Etapa())
    monkeypatch.setattr(sys.modules["comum"], "QUANTIDADES_CURADAS", ROOT / v25["quantidades_curadas"])
    depois = m.quantidades_curadas(Etapa())
    assert depois.height == antes.height + len(linhas) and depois.schema == antes.schema
    assert depois.tail(1).select("doc_id", "emitidas", "tesouraria").row(0) == (linhas[-1]["doc_id"], float(linhas[-1]["emitidas"]), float(linhas[-1]["tesouraria"]) if linhas[-1]["tesouraria"] else None)


def test_fluxos_curados_da_2_25():
    """Cada linha tem documento, sha256 e trecho; "confere" bate com o FRE a 1%; "substitui" é a quantidade do documento, diferente da do FRE; "nao_ocorreu" é o movimento
    que o documento prova não ter havido (quantidade zero); sem CPF no trecho."""
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8")) for v in ("25", "24"))
    assert v25["fluxos_curados"] == "versionado/insumos/ff3/fluxos_curados_2_25.csv" and "fluxos_curados" not in v24
    linhas = list(csv.DictReader((ROOT / v25["fluxos_curados"]).read_text("utf8").splitlines()))
    assert len(linhas) >= 190 and len({(r["company_id"], r["especie"], r["data_fluxo"], r["delta_fre"], r["numProtocolo"]) for r in linhas}) == len(linhas)
    for r in linhas:
        # o FRE do modelo novo (2023 em diante) não traz o quadro 17.2: sem quantidade a comparar, só "substitui"
        q, fre = float(r["quantidade_documento_especie"]), abs(float(r["delta_fre"] or 0))
        assert fre > 0 or (r["efeito"] == "substitui" and (r["data_fluxo"] >= "2023-06-01" or (r["company_id"] in ("BR_CVM_017892", "BR_CVM_007595", "BR_CVM_020265", "BR_CVM_012572", "BR_CVM_016101") and "sem fluxo do 17.2" in r["observacao"]))) or r["efeito"] == "sucessao", r["company_id"]
        assert len(r["sha256"]) == 64 and r["trecho_literal"] and r["numProtocolo"], r["company_id"]
        if r["efeito"] == "nao_ocorreu":
            assert q == 0 and fre > 0 and r["observacao"], r["company_id"]
            continue
        if r["efeito"] == "incorporacao":       # as ações emitidas pela incorporadora no lugar do limite k x circulação: data_fluxo é o primeiro pregão delas
            assert q == fre > 0 and r["data_das_acoes"] == r["data_fluxo"] and r["trecho_das_acoes"], r["company_id"]
            continue
        if r["efeito"] == "sucessao":           # o total da ata da sucessora que aprova a troca; data_fluxo é o primeiro pregão dela; sem movimento do FRE a comparar
            assert q > 0 and not r["delta_fre"] and r["documento_data_entrega"] <= r["data_fluxo"] and f"{q:,.0f}".replace(",", ".") in r["trecho_literal"], r["company_id"]
            continue
        # o FRE pode datar o aumento depois do ato (017434 e 017493: subscrição encerrada em 14/04/2011, FRE em 29/04), e o aviso da bonificação pode sair antes da assembleia (002453)
        assert (date.fromisoformat(r["data_fluxo"]) - date.fromisoformat(r["documento_data_entrega"])).days <= {"BR_CVM_003174": 28}.get(r["company_id"], 20), r["company_id"]
        assert bool(r["total_depois_especie"]) == bool(r["trecho_total"]) and (not r["total_depois_especie"] or float(r["total_depois_especie"]) > q), r["company_id"]
        assert bool(r["data_das_acoes"]) == bool(r["trecho_das_acoes"]) and (not r["data_das_acoes"] or r["efeito"] in ("confere", "substitui")), r["company_id"]
        if r["data_das_acoes"]:
            # 003174: o FRE junta em 11/03/2011 a emissão de 08/02 e a de 11/03; 021300: o FRE data em 01/11/2016 o aumento homologado em 31/10
            assert {"BR_CVM_003174": -31, "BR_CVM_021300": -1}.get(r["company_id"], 0) <= (date.fromisoformat(r["data_das_acoes"]) - date.fromisoformat(r["data_fluxo"])).days <= {"BR_CVM_016632": 91, "BR_CVM_020990": 62, "BR_CVM_022020": 62, "BR_CVM_027740": 80}.get(r["company_id"], 60), r["company_id"]    # crédito em 07/11/2011; entrega em 21/12/2017
        assert r["efeito"] in ("confere", "substitui") and (fre > 0 and abs(q / fre - 1) <= 0.01) == (r["efeito"] == "confere") or r["company_id"] in ("BR_CVM_004146", "BR_CVM_022306", "BR_CVM_021300", "BR_CVM_022780"), r["company_id"]     # 022306: 10 ações a menos no FRE; a ata prova o número. 021300 e 022780: a mesma quantidade em outra data
        assert not re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", r["trecho_literal"] + r["observacao"]), r["company_id"]


def test_cancelamentos_curados_da_2_25():
    """Cada linha tem documento (com sha256, ou o id do FRE) e trecho, e a quantidade está no trecho (soma de atos: a soma das partes); uma linha por companhia, espécie e tesouraria."""
    v25, v24 = (json.loads((ROOT / f"config/ff3/v2_{v}_pacote.json").read_text("utf8")) for v in ("25", "24"))
    assert v25["cancelamentos_curados"] == "versionado/insumos/ff3/cancelamentos_curados_2_25.csv" and "cancelamentos_curados" not in v24
    linhas = list(csv.DictReader((ROOT / v25["cancelamentos_curados"]).read_text("utf8").splitlines()))
    assert len(linhas) == len({(r["company_id"], r["especie"], r["ref_tesouraria"]) for r in linhas}) == 100
    for r in linhas:
        q = int(r["quantidade_cancelada"])
        assert q > 0 and r["especie"] in ("ON", "PN") and r["trecho_literal"], r["company_id"]
        if r["efeito"] == "cancelamento_aprovado":
            assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in r["sha256"].split(";")) and len(r["sha256"].split(";")) == len(r["numProtocolo"].split(";")), r["company_id"]
        else:       # lido nas tabelas do FRE, sem PDF: o documento é o id do FRE
            assert re.fullmatch(r"FRE:\d+", r["numProtocolo"]) and not r["sha256"], r["company_id"]
        # o balanço de posição posterior ao ato só entra quando ainda traz as ações canceladas (017949 09/2023), dito na observação
        assert date.fromisoformat(r["documento_data_entrega"]) > date.fromisoformat(r["ref_tesouraria"]) or "ainda traz as ações" in r["observacao"], r["company_id"]
        assert all(date.fromisoformat(x) for x in r["data_deliberacao"].split(";") if x), r["company_id"]
        assert r["efeito"] in ("cancelamento_aprovado", "movimentacao_fre", "reducao_fre", "item_15_1_fre"), r["company_id"]
        nums = [int(x.replace(".", "")) for x in re.findall(r"\d{1,3}(?:\.\d{3})+", r["trecho_literal"])] + [int(float(x)) for x in re.findall(r"\d{6,}\.0", r["trecho_literal"])]
        # 011592 e 017949 (PNA + PNB) e 020745 (base antes da bonificação): a conta está na observação
        assert q in nums or sum(nums) == q or f"{q:,}".replace(",", ".") in r["observacao"] or r["company_id"] == "BR_CVM_011592", (r["company_id"], q, nums)
        assert not re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", r["trecho_literal"] + r["observacao"]), r["company_id"]


def test_conversoes_curadas_versionadas_sao_o_original_mais_as_provadas_pelos_fre():
    """Fase E (E5o): a cópia versionada de conversoes_curadas.csv (chave "conversoes_curadas" da 2.25) é o arquivo do FF3 com o comprovado_em da 017892 preenchido e
    as conversões PN->ON 1:1 da 014826 (2020) e da 002429 (2020), provadas pelos FRE (ON + PN antes = ON depois), mais as da 015458 (2017 e 2018), 008672 (2018), 019100 (2016), provadas
    pelo ato, a criação da PN da 006505 (2013), provada pela conta exata das quantidades, e a ON->PN da 021636 (2020) e a PNC->ON da 002437 (10/2026), pelos comunicados do IPE; a 2.24 lê o original."""
    orig = (FONTE / "fontes_cadeia/ff3_v2_24/fontes/reorganizacoes/conversoes_curadas.csv").read_text("utf8").splitlines()
    nova = (ROOT / "versionado/insumos/ff3/conversoes_curadas.csv").read_text("utf8").splitlines()
    assert hashlib.sha256((FONTE / "fontes_cadeia/ff3_v2_24/fontes/reorganizacoes/conversoes_curadas.csv").read_bytes()).hexdigest().startswith("f2132016")
    assert nova[0] == orig[0] and nova[2:5] == orig[2:5] and nova[1] == orig[1] + "2016-08-16"
    novas = list(csv.DictReader(nova[5:], fieldnames=orig[0].split(",")))
    assert [(r["company_id"], r["classe_origem"], r["classe_destino"], r["data_vigencia"], r["k"], r["comprovado_em"]) for r in novas] == [
        ("BR_CVM_014826", "PN", "ON", "2020-02-29", "1.0", "2020-02-21"), ("BR_CVM_002429", "PN", "ON", "2020-12-12", "1.0", "2020-12-08"),
        ("BR_CVM_015458", "PN", "ON", "2017-07-03", "1.0", "2017-07-13"), ("BR_CVM_019100", "PN", "ON", "2016-04-21", "1.0", "2016-04-20"),
        ("BR_CVM_006505", "ON", "PN", "2013-11-28", "1.0", "2013-11-25"), ("BR_CVM_004723", "PN", "ON", "2022-06-03", "1.0", "2022-05-31"),
        ("BR_CVM_021636", "ON", "PNA", "2020-03-24", "1.0", "2020-03-25"),
        ("BR_CVM_002437", "PNC", "ON", "2026-10-29", "1.0", "2026-10-29"),
        ("BR_CVM_015458", "PN", "ON", "2018-12-12", "1.0", "2018-12-06"), ("BR_CVM_008672", "PN", "ON", "2018-03-01", "0.9", "2018-02-22")]
    assert (124040 + 248079) * 5 == 1860595
    assert 322687786 * 4 == 659164518 + 631586626
    v25 = json.loads((ROOT / "config/ff3/v2_25_pacote.json").read_text("utf8"))
    v24 = json.loads((ROOT / "config/ff3/v2_24_pacote.json").read_text("utf8"))
    assert v25["conversoes_curadas"] == "versionado/insumos/ff3/conversoes_curadas.csv" and "conversoes_curadas" not in v24


def _tes_base(tmp_path, monkeypatch, ligada):
    """020842 sintética: DFP de 31/12/2015 entregue depois do grupamento 5:1 de 15/01/2016, tesouraria 1.300.000 contra 15.508.800 no ITR anterior (cancelados)."""
    e02 = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {"TESOURARIA_BASE_DAS_EMITIDAS": ligada})
    D = date.fromisoformat
    tes = pl.DataFrame([
        {"company_id": "M", "especie": "ON", "doc_id": "itr", "versao": 1, "tipo_doc": "ITR", "data_ref": D("2015-09-30"), "data_pub": D("2015-11-10"), "tesouraria": 15508800.0, "escala_corrigida_x1000": False},
        {"company_id": "M", "especie": "ON", "doc_id": "dfp", "versao": 1, "tipo_doc": "DFP", "data_ref": D("2015-12-31"), "data_pub": D("2016-03-20"), "tesouraria": 1300000.0, "escala_corrigida_x1000": False},
        {"company_id": "M", "especie": "ON", "doc_id": "fre", "versao": 1, "tipo_doc": "FRE", "data_ref": D("2015-12-31"), "data_pub": D("2016-05-31"), "tesouraria": 560880.0, "escala_corrigida_x1000": False},
        {"company_id": "P", "especie": "ON", "doc_id": "p1", "versao": 1, "tipo_doc": "ITR", "data_ref": D("2015-09-30"), "data_pub": D("2015-11-10"), "tesouraria": 1000.0, "escala_corrigida_x1000": False},
        {"company_id": "P", "especie": "ON", "doc_id": "p2", "versao": 1, "tipo_doc": "DFP", "data_ref": D("2015-12-31"), "data_pub": D("2016-03-20"), "tesouraria": 900.0, "escala_corrigida_x1000": False}])
    emit = pl.DataFrame([
        {"company_id": "M", "especie": "ON", "doc_id": "dfp", "versao": 1, "base_do_documento": "indeterminada", "data_ref_efetiva": D("2015-12-31"), "fator_para_base_anterior": None},
        {"company_id": "M", "especie": "ON", "doc_id": "fre", "versao": 1, "base_do_documento": "pos_evento", "data_ref_efetiva": D("2016-05-31"), "fator_para_base_anterior": None},
        {"company_id": "P", "especie": "ON", "doc_id": "p2", "versao": 1, "base_do_documento": "pos_evento", "data_ref_efetiva": D("2016-03-20"), "fator_para_base_anterior": None}], schema_overrides={"fator_para_base_anterior": pl.Float64})
    ev = pl.DataFrame([{"company_id": c, "especie": "ON", "data_ex": D("2016-01-15"), "razao": 0.2} for c in ("M", "P")])
    r = e02.alinhar_base_tesouraria(tes, emit, ev)
    return {x["doc_id"]: (x["base_tesouraria"], x["origem_base_tesouraria"], x["data_ref_efetiva"]) for x in r.iter_rows(named=True)}


def test_e02_tesouraria_na_base_das_emitidas_do_mesmo_documento(tmp_path, monkeypatch):
    """Cartão de 20/12/2026 (E5v, "A mesma base das emitidas"): no ITR/DFP a tesouraria segue a base que o alinhar_base provou para as emitidas do mesmo
    documento; sem prova, fica na data do balanço. O FRE (quadros diferentes) segue a comparação com o documento anterior. Desligada, a 2.24."""
    D = date.fromisoformat
    lig = _tes_base(tmp_path, monkeypatch, True)
    assert lig["dfp"] == ("pre_evento", "data_do_balanco_sem_prova_nas_emitidas", D("2015-12-31"))     # 020842: não multiplica por 5
    assert lig["p2"] == ("pos_evento", "mesma_base_das_emitidas", D("2016-03-20"))                    # emitidas provadas depois do evento
    assert lig["fre"][1] == "entrega_anterior_da_mesma_referencia"                                   # FRE segue a comparação
    des = _tes_base(tmp_path, monkeypatch, False)
    assert des["dfp"] == ("pos_evento", "documento_anterior", D("2016-01-15"))                       # 2.24: menor distância, sem folga
    assert des["p2"][:2] == ("pre_evento", "documento_anterior")


def _tes_vizinhos(tmp_path, monkeypatch, ligada):
    """E5z sintética: escala (006505, 019615, 011312), sinal (022349, 023507) e espécie (024112, 002453)."""
    e02 = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {k: ligada for k in (
        "TESOURARIA_ESCALA_PELOS_VIZINHOS", "TESOURARIA_NEGATIVA_PELO_MODULO", "TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR", "TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA",
        "TESOURARIA_VIZINHA_DISTANTE_IGUAL")})
    D = date.fromisoformat

    def t(c, e, doc, tipo, ref, pub, q, x=False):
        return {"company_id": c, "especie": e, "doc_id": doc, "versao": 1, "tipo_doc": tipo, "data_ref": D(ref), "data_pub": D(pub), "tesouraria": q,
                "escala_corrigida_x1000": x, "estado_tesouraria": "zero_documentado" if q == 0 else ("positivo" if q > 0 else "negativo_inconsistente")}
    tes = pl.DataFrame([
        # A (006505): 300 mil antes e depois; o ITR do meio, x1000, vira 300 mi (18,8% de 1,6 bi)
        t("A", "ON", "a1", "ITR", "2021-03-31", "2021-05-10", 300000.0, True), t("A", "ON", "a2", "ITR", "2021-06-30", "2021-08-11", 300000000.0, True),
        t("A", "ON", "a3", "ITR", "2021-09-30", "2021-11-10", 300000.0, True),
        # B (019615): dois x1000 seguidos; vizinhas fora deles: 1,9 mi e 150 mil
        t("B", "ON", "b1", "ITR", "2018-09-30", "2018-11-10", 1905000.0, True), t("B", "ON", "b2", "ITR", "2019-09-30", "2019-10-24", 130000000.0, True),
        t("B", "ON", "b3", "DFP", "2019-12-31", "2020-02-13", 370000000.0, True), t("B", "ON", "b4", "ITR", "2020-03-31", "2020-05-10", 150000.0, True),
        # C (011312): x1000 real, o FRE anterior em unidades traz a mesma quantidade
        t("C", "ON", "c0", "FRE_tesouraria", "2015-12-31", "2016-05-31", 148282004.0), t("C", "ON", "c1", "ITR", "2016-06-30", "2016-08-11", 148282000.0, True),
        # D: x1000 acima de 10% sem vizinha nenhuma
        t("D", "ON", "d1", "ITR", "2016-06-30", "2016-08-11", 50000000.0, True),
        # N (022349): +65 mil, -65 mil, -4 mil, +4 mil
        t("N", "ON", "n1", "ITR", "2020-03-31", "2020-05-10", 65000.0, True), t("N", "ON", "n2", "ITR", "2020-06-30", "2020-08-13", -65000.0, True),
        t("N", "ON", "n3", "ITR", "2020-09-30", "2020-11-12", -4000.0, True), t("N", "ON", "n4", "DFP", "2020-12-31", "2021-03-01", 4000.0, True),
        # O: negativa sem vizinha igual
        t("O", "ON", "o1", "ITR", "2023-03-31", "2023-05-10", 1000.0), t("O", "ON", "o2", "ITR", "2023-06-30", "2023-08-10", -181400.0),
        # S (024112): o ITR põe o saldo em PN, a DFP em ON, o FRE da mesma data em PN
        t("S", "ON", "s1", "ITR", "2020-09-30", "2020-11-10", 0.0), t("S", "PN", "s1", "ITR", "2020-09-30", "2020-11-10", 265462.0),
        t("S", "ON", "s2", "DFP", "2020-12-31", "2021-03-01", 265461.0), t("S", "PN", "s2", "DFP", "2020-12-31", "2021-03-01", 0.0),
        t("S", "PN", "s3", "FRE_tesouraria", "2020-12-31", "2021-05-31", 265462.0),
        # T (002453): a DFP põe em ON o saldo do ITR anterior em PN, sem FRE; o ITR seguinte repete ON (fica PN pelo anterior já conferido)
        t("T", "ON", "t1", "ITR", "2024-09-30", "2024-11-10", 0.0), t("T", "PN", "t1", "ITR", "2024-09-30", "2024-11-10", 1100000.0),
        t("T", "ON", "t2", "DFP", "2024-12-31", "2025-03-21", 1100000.0), t("T", "PN", "t2", "DFP", "2024-12-31", "2025-03-21", 0.0),
        t("T", "ON", "t3", "ITR", "2025-03-31", "2025-05-10", 1100000.0), t("T", "PN", "t3", "ITR", "2025-03-31", "2025-05-10", 0.0),
        # U: o FRE da mesma data confirma a espécie nova do documento
        t("U", "ON", "u1", "ITR", "2024-09-30", "2024-11-10", 0.0), t("U", "PN", "u1", "ITR", "2024-09-30", "2024-11-10", 5000.0),
        t("U", "ON", "u2", "DFP", "2024-12-31", "2025-03-21", 5000.0), t("U", "PN", "u2", "DFP", "2024-12-31", "2025-03-21", 0.0),
        t("U", "ON", "u3", "FRE_tesouraria", "2024-12-31", "2025-05-31", 5000.0),
        # V (024112 ITR 03/2026): o saldo pula para ON, mas o próprio ITR não tem PN emitida: fica
        t("V", "ON", "v1", "ITR", "2025-12-31", "2026-03-10", 0.0), t("V", "PN", "v1", "ITR", "2025-12-31", "2026-03-10", 88679.0),
        t("V", "ON", "v2", "ITR", "2026-03-31", "2026-05-10", 88679.0), t("V", "PN", "v2", "ITR", "2026-03-31", "2026-05-10", 0.0),
        # X (013986): o ITR do meio traz 280 mi (22%, um dígito a mais) entre 28,2 e 31,0 mi; Y (006173): primeiro ITR com 9,6 mi (10,2%), a DFP seguinte confirma
        t("X", "ON", "x1", "ITR", "2025-12-31", "2026-03-10", 28208827.0), t("X", "ON", "x2", "ITR", "2026-03-31", "2026-04-29", 280207650.0),
        t("X", "ON", "x3", "ITR", "2026-06-30", "2026-08-10", 30980893.0),
        t("Y", "PN", "y1", "ITR", "2011-09-30", "2011-11-11", 9608901.0), t("Y", "PN", "y2", "DFP", "2011-12-31", "2012-03-20", 9608901.0)])
    em_ = [("A", "ON", "a2", 1597354000.0), ("B", "ON", "b2", 902160000.0), ("B", "ON", "b3", 902160000.0), ("C", "ON", "c1", 668034000.0), ("D", "ON", "d1", 100000000.0),
           ("X", "ON", "x2", 1264117615.0), ("Y", "PN", "y1", 94275078.0),
           ("V", "ON", "v2", 1000000000.0), ("V", "PN", "v2", 0.0)]
    emit = pl.DataFrame([{"company_id": c, "especie": e, "tipo_doc": "ITR", "doc_id": d, "versao": 1, "emitidas": q} for (c, e, d, q) in em_]).with_columns(
        pl.when(pl.col("doc_id") == "b3").then(pl.lit("DFP")).otherwise(pl.col("tipo_doc")).alias("tipo_doc"))
    ev = pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "data_ex": pl.Date, "razao": pl.Float64})
    r = e02._conferir_tesouraria_pelos_vizinhos(tes, emit, ev)
    return {(x["doc_id"], x["especie"]): (x["tesouraria"], x["estado_tesouraria"], x["conferencia_tesouraria_vizinhos"]) for x in r.iter_rows(named=True)}


def test_e02_tesouraria_conferida_pelas_vizinhas(tmp_path, monkeypatch):
    """Cartões de 21/12/2026 09:17 UTC (E5z): escala "O valor que bate com os vizinhos", espécie "A do FRE ou do anterior", sinal "Sem sinal, se um vizinho
    confirmar"; e de 11:50 UTC, "NA até um documento confirmar". Desligadas, nada muda."""
    lig = _tes_vizinhos(tmp_path, monkeypatch, True)
    assert lig[("a2", "ON")] == (300000.0, "positivo", "escala_do_documento_na_ordem_da_vizinha")
    assert lig[("a1", "ON")][2] is None                                                       # abaixo de 10%: não é conferida
    assert lig[("b2", "ON")][:2] == (130000.0, "positivo") and lig[("b3", "ON")][0] == 370000.0
    assert lig[("c1", "ON")] == (148282000.0, "positivo", "escala_x1000_na_ordem_da_vizinha")  # real: o FRE em unidades confirma
    assert lig[("d1", "ON")][1:] == ("indeterminada_escala_sem_vizinha",) * 2
    assert lig[("n2", "ON")] == (65000.0, "positivo", "negativa_pelo_modulo_igual_a_vizinha")
    assert lig[("n3", "ON")][:2] == (4000.0, "positivo")                                       # a seguinte (DFP) confirma
    assert lig[("o2", "ON")][1] == "indeterminada_negativa_sem_vizinha_igual"
    assert lig[("s2", "PN")] == (265461.0, "positivo", "especie_do_fre_da_mesma_referencia") and lig[("s2", "ON")][0] == 0.0
    assert lig[("t2", "PN")] == (1100000.0, "positivo", "especie_do_documento_anterior") and lig[("t2", "ON")][0] == 0.0
    assert lig[("t3", "PN")][0] == 1100000.0 and lig[("t3", "ON")][0] == 0.0                  # segue o anterior já conferido
    assert lig[("u2", "ON")] == (5000.0, "positivo", None)                                     # o FRE confirma a espécie do documento
    assert lig[("x2", "ON")][1] == "indeterminada_acima_de_10pct_sem_documento_que_confirme"   # cartão de 11:50 UTC
    assert lig[("y1", "PN")] == (9608901.0, "positivo", None)                                  # nova, mas a DFP seguinte traz o mesmo número
    assert lig[("v2", "ON")] == (88679.0, "positivo", None)                                    # sem PN emitida no próprio ITR
    des = _tes_vizinhos(tmp_path, monkeypatch, False)
    assert des[("a2", "ON")] == (300000000.0, "positivo", None) and des[("n2", "ON")][0] == -65000.0 and des[("s2", "ON")][0] == 265461.0


def test_e02_tesouraria_vizinha_distante_so_confirma_pelo_mesmo_numero(tmp_path, monkeypatch):
    """Revisão do PR 129 (M1): sem vizinha a até 400 dias, a mais próxima de cada lado confirma a qualquer distância, se traz o mesmo número (2%)."""
    D = date.fromisoformat

    def roda(ligada):
        e02 = _e02_pacote(tmp_path / str(ligada), monkeypatch, dict(REGRAS_2_24) | {
            "TESOURARIA_ESCALA_PELOS_VIZINHOS": True, "TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA": True, "TESOURARIA_VIZINHA_DISTANTE_IGUAL": ligada})

        def t(c, doc, tipo, ref, q, x=False):
            return {"company_id": c, "especie": "PN", "doc_id": doc, "versao": 1, "tipo_doc": tipo, "data_ref": D(ref), "data_pub": D(ref), "tesouraria": q,
                    "escala_corrigida_x1000": x, "estado_tesouraria": "positivo" if q else "zero_documentado"}
        F = "FRE_tesouraria"
        tes = pl.DataFrame([
            t("A", "a0", F, "2018-12-31", 2352100.0), t("A", "a1", "ITR", "2020-03-31", 2352000.0, True), t("A", "a2", "DFP", "2020-12-31", 0.0),   # 002429
            t("B", "b0", F, "2018-12-31", 2352.0), t("B", "b1", "ITR", "2020-03-31", 2352000.0, True),            # o número sem o x1000 é o igual
            t("C", "c0", F, "2018-12-31", 2000000.0), t("C", "c1", "ITR", "2020-03-31", 2352000.0, True),         # mesma ordem, outro número
            t("E", "e0", F, "2017-12-31", 2352100.0), t("E", "e1", F, "2018-12-31", 0.0), t("E", "e2", "ITR", "2020-03-31", 2352000.0, True),   # zero no meio
            t("G", "g0", F, "2018-12-31", 1176050.0), t("G", "g1", "ITR", "2020-03-31", 2352000.0, True),         # desdobramento 2:1 no meio
            t("H", "h0", F, "2018-12-31", 2352100.0), t("H", "h1", "ITR", "2020-03-31", 2352000.0),               # sem x1000: só a regra dos 10%
            t("I", "i0", F, "2018-12-31", 2352100.0), t("I", "i1", "DFP", "2019-12-31", 900000.0), t("I", "i2", "ITR", "2020-03-31", 2352000.0),   # vizinha perto que não bate
        ])
        emit = tes.filter(pl.col("tipo_doc") == "ITR").select("company_id", "especie", "tipo_doc", "doc_id", "versao").with_columns(pl.lit(12810000.0).alias("emitidas"))
        ev = pl.DataFrame([{"company_id": "G", "especie": "PN", "data_ex": D("2019-06-03"), "razao": 2.0}])
        r = e02._conferir_tesouraria_pelos_vizinhos(tes, emit, ev)
        return {x["doc_id"]: (x["tesouraria"], x["estado_tesouraria"], x["conferencia_tesouraria_vizinhos"]) for x in r.iter_rows(named=True)}
    lig, des = roda(True), roda(False)
    assert lig["a1"] == lig["g1"] == (2352000.0, "positivo", "escala_x1000_igual_a_vizinha_distante")
    assert lig["b1"] == (2352.0, "positivo", "escala_do_documento_igual_a_vizinha_distante")
    assert lig["h1"] == (2352000.0, "positivo", "acima_de_10pct_igual_a_vizinha_distante")
    assert all(lig[d][1] == "indeterminada_escala_sem_vizinha" for d in ("c1", "e2"))
    assert lig["i2"][1] == "indeterminada_acima_de_10pct_sem_documento_que_confirme"
    assert all(des[d][1] == "indeterminada_escala_sem_vizinha" for d in ("a1", "b1", "c1", "e2", "g1")) and des["h1"][1].startswith("indeterminada_")


def test_e02_tesouraria_item_15_1_so_confirma_e_so_depois_de_entregue(tmp_path, monkeypatch):
    """Revisão do PR 129 (M5; 011991): o item 15.1 do FRE decide a escala pelo mesmo número (2%), só do FRE entregue até o corte, e não vira posição."""
    D = date.fromisoformat

    def roda(ligada, corte=None):
        e02 = _e02_pacote(tmp_path / f"{ligada}{corte}", monkeypatch, dict(REGRAS_2_24) | {
            "TESOURARIA_ESCALA_PELOS_VIZINHOS": True, "TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA": True, "TESOURARIA_VIZINHA_DISTANTE_IGUAL": True,
            "TESOURARIA_ITEM_15_1_CONFIRMA": ligada})
        arq = tmp_path / "item.csv"
        arq.write_text("company_id,especie,id_rad,data_entrega,quantidade\n" + "".join(f"{c},ON,{i},{e},{q}\n" for c, i, e, q in (
            ("A", 1, "2019-08-01", 107), ("A", 2, "2020-07-30", 107), ("B", 3, "2020-07-30", 107000), ("C", 4, "2020-07-30", 5000), ("E", 5, "2018-06-11", 107),
            ("G", 6, "2020-07-30", 107), ("H", 7, "2020-07-30", 0), ("I", 8, "2020-07-30", 107000))), "utf8")
        monkeypatch.setattr(sys.modules["comum"], "TESOURARIA_ITEM_15_1", arq)

        def t(c, doc, tipo, ref, q, x=True):
            return {"company_id": c, "especie": "ON", "doc_id": doc, "versao": 1, "tipo_doc": tipo, "data_ref": D(ref), "data_pub": D(ref), "tesouraria": q,
                    "escala_corrigida_x1000": x, "estado_tesouraria": "positivo"}
        tes = pl.DataFrame([t(c, c.lower(), "ITR", "2020-03-31", 107000.0) for c in "ABCEGH"] + [t("G", "g0", "FRE_tesouraria", "2017-12-31", 107000.0, False),
                                                                                              t("I", "i", "ITR", "2020-03-31", 107000.0, False)])
        emit = tes.filter(pl.col("tipo_doc") == "ITR").select("company_id", "especie", "tipo_doc", "doc_id", "versao").with_columns(pl.lit(686000.0).alias("emitidas"))
        ev = pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "data_ex": pl.Date, "razao": pl.Float64})
        r = e02._conferir_tesouraria_pelos_vizinhos(tes, emit, ev, corte)
        assert r.height == tes.height                                                      # o item 15.1 não vira posição
        return {x["doc_id"]: (x["tesouraria"], x["estado_tesouraria"], x["conferencia_tesouraria_vizinhos"]) for x in r.iter_rows(named=True)}
    lig, antes, des = roda(True), roda(True, D("2020-06-30")), roda(False)
    na = "indeterminada_escala_sem_vizinha"
    assert lig["a"] == antes["a"] == (107.0, "positivo", "escala_do_documento_igual_a_item_15_1_do_fre")          # no corte de 06/2020, pelo FRE de 08/2019
    assert lig["b"] == (107000.0, "positivo", "escala_x1000_igual_a_item_15_1_do_fre") and antes["b"][1] == na    # o FRE que confirma ainda não foi entregue
    assert all(lig[d][1] == na for d in ("c", "e", "g", "h"))      # outro número; FRE a mais de 400 dias; as duas fontes se contradizem; zero não confirma
    assert lig["i"] == (107000.0, "positivo", "acima_de_10pct_igual_a_item_15_1_do_fre")
    assert all(des[d][1].startswith("indeterminada_") for d in ("a", "b", "c", "e", "h", "i"))


def test_item_15_1_curado_e_a_leitura_da_e5a():
    """O CSV curado traz as linhas da leitura do item 15.1 (parte_e5a), com a entrega e o sha256 de cada FRE; a 011991 diz 107 ON e 217 PN em todos os FRE desde 2019."""
    ler = lambda p: list(csv.DictReader((ROOT / p).read_text("utf8").splitlines()))
    cur = ler("versionado/insumos/ff3/rad_conferencia/tesouraria_item_15_1.csv")
    orig = ler("versionado/audits/fase_e_20261213/pc/parte_e5a/item15_1_rad.csv")
    assert {(int(r["company_id"][-6:]), r["especie"], r["id_rad"], r["data_entrega"], r["quantidade"], r["sha256"]) for r in cur} >= {
        (int(r["cd_cvm"]), r["classe"], r["id"], r["entregue"][:10], r["quantidade"], r["sha256"]) for r in orig}
    w = {(r["especie"], float(r["quantidade"])) for r in cur if r["company_id"] == "BR_CVM_011991" and r["data_entrega"] >= "2019"}
    assert w == {("ON", 107.0), ("PN", 217.0)}
    for r in cur:                                      # o próprio item prova a escala: quantidade / total da classe = percentual do XML (até 0,001 ponto; 0,005 quando a companhia o escreve com duas casas)
        if float(r["capital_classe"] or 0) > 0:
            assert abs(100 * float(r["quantidade"]) / float(r["capital_classe"]) - float(r["percentual_xml"])) <= (0.005 if r["percentual_xml"].endswith("0000") else 0.001), r


def test_documentos_extra_da_2_25_sao_as_10_dfp_declaradas():
    """Fase E (E5t/E5u): a 2.25 lê da pasta "documentos_extra" as 10 DFP de 31/12 baixadas do RAD (cartão de 20/12/2026, "Só os 10 das linhas NA"),
    cada uma declarada com sha256 e bytes; a 2.24 não tem a chave."""
    v25 = json.loads((ROOT / "config/ff3/v2_25_pacote.json").read_text("utf8"))
    v24 = json.loads((ROOT / "config/ff3/v2_24_pacote.json").read_text("utf8"))
    assert "documentos_extra" not in v24
    pasta = v25["documentos_extra"][0]
    with open(ROOT / "config/ff3/insumos_v2_25.csv", encoding="utf8", newline="") as f:
        dec = [r for r in csv.DictReader(f) if r["caminho"].startswith(pasta + "/")]
    nomes = sorted(r["caminho"].rsplit("/", 1)[1] for r in dec)
    assert len(nomes) == 10 and all(re.match(r"^CVM\d{6}_\d{4}-\d{2}-\d{2}_DFP_\d+\.zip$", n) for n in nomes)
    assert {n.split("_")[-1][:-4] for n in nomes} == {"35957", "34636", "25161", "5891", "53954", "5365", "6769", "8800", "8617", "9688"}
    assert all(len(r["sha256"]) == 64 and int(r["bytes"]) > 0 for r in dec)
    assert all(r["caminho"].startswith(pasta + "/docs/") for r in dec)


def test_balancos_ausentes_da_2_25_declarados_um_a_um():
    """Os 11.982 balanços das duas listas (cartões de 23/12/2026) estão declarados nas pastas de documentos_extra, um arquivo por documento, com sha256 e bytes."""
    pastas = json.loads((ROOT / "config/ff3/v2_25_pacote.json").read_text("utf8"))["documentos_extra"][1:]
    with open(ROOT / "config/ff3/insumos_v2_25.csv", encoding="utf8", newline="") as f:
        dec = [r for r in csv.DictReader(f) if r["caminho"].startswith(tuple(p + "/" for p in pastas))]
    lista = [r["doc_id"] for n in ("lista_7687", "lista_4295")
             for r in csv.DictReader((ROOT / f"versionado/audits/ff3_balancos_ausentes_20261223/{n}.csv").read_text("utf8").splitlines())]
    assert len(dec) == len(lista) == 11982
    assert {re.search(r"_(\d+)\.zip$", r["caminho"]).group(1) for r in dec} == set(lista)
    assert all(re.fullmatch(r"[0-9a-f]{64}", r["sha256"]) and int(r["bytes"]) > 0 for r in dec)


@pytest.mark.parametrize("ligada", [False, True])
def test_companhia_do_documento_pelo_indice(tmp_path, monkeypatch, ligada):
    """Chave COMPANHIA_PELO_INDICE: o ITR da Dommo Energia traz o registro antigo (023493) e o índice da CVM o liga, pelo CNPJ, à 027740; fora do índice, vale o XML."""
    import zipfile
    from types import SimpleNamespace
    e02 = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"COMPANHIA_PELO_INDICE": ligada})
    docs = tmp_path / "extra" / "docs"
    docs.mkdir(parents=True)
    for nome in ("027740_2015-08-13_ITR_49776", "027740_2015-11-16_ITR_1"):
        with zipfile.ZipFile(docs / f"{nome}.zip", "w") as z:
            z.writestr("FormularioDemonstracaoFinanceiraITR.xml", "<CodigoCvm>02349-3</CodigoCvm><DataReferenciaDocumento>2015-06-30T00:00:00</DataReferenciaDocumento>")
            z.writestr("ComposicaoCapitalSocialDemonstracaoFinanceiraNegocios.xml", "<C><CodigoEscalaQuantidade>1</CodigoEscalaQuantidade><QuantidadeAcaoOrdinariaCapitalIntegralizado>100"
                       "</QuantidadeAcaoOrdinariaCapitalIntegralizado><QuantidadeAcaoOrdinariaTesouraria>0</QuantidadeAcaoOrdinariaTesouraria></C>")
    monkeypatch.setattr(sys.modules["comum"], "DOCUMENTOS_EXTRA", [docs.parent])
    indice = pl.DataFrame({"ID_DOC": ["49776"], "company_id": ["BR_CVM_027740"], "DT_RECEB": [date(2015, 8, 13)], "versao": [2], "CD_CVM": ["023493"]})
    E = SimpleNamespace(ler_v2=lambda _: indice, ler_bytes=lambda p: Path(p).read_bytes())
    linhas, reg = e02.itr_dfp_arquivados(E, set())
    assert ("codigo_cvm_xml" in reg.columns) is ligada
    assert dict(linhas.filter(pl.col("especie") == "ON").select("doc_id", "company_id").iter_rows()) == {"49776": "BR_CVM_027740" if ligada else "BR_CVM_023493", "1": "BR_CVM_023493"}
    multilaser = {"75031": ("BR_CVM_026034", 902123)}
    assert [e02._companhia_pelo_indice(x, "75031", multilaser) for x in ("902123", "090212", "026034")] == ["BR_CVM_026034"] * 3
    with pytest.raises(SystemExit, match="023493"):         # companhia de fato diferente não é trocada calada
        e02._companhia_pelo_indice("023493", "75031", multilaser)


def _antecipado(tmp_path, monkeypatch, ligada):
    """025399 sintética: grupamento 25:1 com data ex em 08/10/2024; o FRE de 16/09/2024 já traz a quantidade agrupada (9.140.947 = 228.523.689 / 25) e o ITR de
    30/09/2024, entregue depois da data ex, também. Companhia Q: FRE antes da data ex com a quantidade antiga (não é antecipado). Companhia R: aumento de capital
    que coincide com a razão de um evento a mais de 120 dias (fora da janela)."""
    regras = dict(REGRAS_2_24) | {"ANTECIPADO_PELA_QUANTIDADE": ligada, "TESOURARIA_BASE_DAS_EMITIDAS": ligada}
    e02 = _e02_pacote(tmp_path / str(ligada), monkeypatch, regras)
    D = date.fromisoformat
    lin = []

    def doc(cid, tipo, did, ref, pub, q):
        lin.append({"company_id": cid, "especie": "ON", "doc_id": did, "versao": 1, "tipo_doc": tipo, "data_ref": D(ref), "data_pub": D(pub), "emitidas": q})
    doc("S", "ITR", "s1", "2024-06-30", "2024-08-10", 228523689.0)
    doc("S", "FRE", "s2", "2024-09-16", "2024-09-16", 9140947.0)
    doc("S", "ITR", "s3", "2024-09-30", "2024-11-12", 9140947.0)
    doc("Q", "ITR", "q1", "2024-06-30", "2024-08-10", 228523689.0)
    doc("Q", "FRE", "q2", "2024-09-16", "2024-09-16", 228523689.0)
    doc("T", "ITR", "t1", "2023-12-31", "2024-03-20", 1000.0)
    doc("T", "ITR", "t2", "2024-03-31", "2024-05-10", 1100.0)    # aumento de capital real de 10%: o mais recente já tem a quantidade
    doc("T", "FRE", "t3", "2024-09-16", "2024-09-16", 1100.0)
    doc("R", "ITR", "r1", "2024-03-31", "2024-05-10", 1000000.0)
    doc("R", "FRE", "r2", "2024-06-01", "2024-06-01", 2000000.0)
    emit = pl.DataFrame(lin)
    ev = pl.DataFrame([{"company_id": "S", "especie": "ON", "data_ex": D("2024-10-08"), "razao": 0.04},
                       {"company_id": "Q", "especie": "ON", "data_ex": D("2024-10-08"), "razao": 0.04},
                       {"company_id": "R", "especie": "ON", "data_ex": D("2024-12-01"), "razao": 2.0},
                       {"company_id": "T", "especie": "ON", "data_ex": D("2024-10-08"), "razao": 1.1}])
    r = e02.alinhar_base(emit, ev)
    return {x["doc_id"]: (x["base_do_documento"], x["data_ref_efetiva"], x["emitidas"]) for x in r.iter_rows(named=True)}


def test_e02_documento_antes_da_data_ex_com_a_quantidade_nova_esta_na_base_nova(tmp_path, monkeypatch):
    """Cartão de 20/12/2026 23:58 UTC (E5x, "Tratar como já na base nova"): o FRE entregue antes da data ex cuja quantidade é a anterior vezes a razão vale na
    véspera da data ex dividido pela razão, e não prova a base antiga para o ITR seguinte (025399). Desligada, a 2.24."""
    D = date.fromisoformat
    lig = _antecipado(tmp_path, monkeypatch, True)
    assert lig["s2"][0] == "pos_evento_antecipado_pela_quantidade" and lig["s2"][1] == D("2024-10-07") and abs(lig["s2"][2] - 228523675.0) < 1.0
    assert lig["s3"][0] == "pos_evento"                       # o ITR de 30/09 deixa de sair "pré" contra o FRE agrupado
    assert lig["q2"][0] == "sem_evento_no_intervalo"          # quantidade antiga: não é antecipado
    assert lig["r2"][0] == "sem_evento_no_intervalo"          # evento a mais de 120 dias da entrega
    assert lig["t3"][0] == "sem_evento_no_intervalo"          # o ITR anterior mais recente já tem a quantidade (E5y: 000094, 021490)
    des = _antecipado(tmp_path, monkeypatch, False)
    assert des["s2"][0] == "sem_evento_no_intervalo" and des["s3"][0] == "pre_evento"


def test_e02_tesouraria_do_itr_antecipado_segue_as_emitidas(tmp_path, monkeypatch):
    """Cartões de 20/12/2026: o ITR antecipado pela quantidade está inteiro na base nova; a tesouraria vai à véspera da data ex dividida pela razão."""
    e02 = _e02_pacote(tmp_path, monkeypatch, dict(REGRAS_2_24) | {"ANTECIPADO_PELA_QUANTIDADE": True, "TESOURARIA_BASE_DAS_EMITIDAS": True})
    D = date.fromisoformat
    tes = pl.DataFrame([{"company_id": "S", "especie": "ON", "doc_id": "i", "versao": 1, "tipo_doc": "ITR", "data_ref": D("2024-06-30"), "data_pub": D("2024-09-20"),
                         "tesouraria": 2284.0, "escala_corrigida_x1000": False}])
    emit = pl.DataFrame([{"company_id": "S", "especie": "ON", "doc_id": "i", "versao": 1, "base_do_documento": "pos_evento_antecipado_pela_quantidade",
                          "data_ref_efetiva": D("2024-10-07"), "fator_para_base_anterior": 0.04}])
    ev = pl.DataFrame([{"company_id": "S", "especie": "ON", "data_ex": D("2024-10-08"), "razao": 0.04}])
    r = e02.alinhar_base_tesouraria(tes, emit, ev).row(0, named=True)
    assert (r["base_tesouraria"], r["origem_base_tesouraria"], r["data_ref_efetiva"]) == ("pos_evento_antecipado_pela_quantidade", "mesma_base_das_emitidas", D("2024-10-07"))
    assert abs(r["tesouraria"] - 57100.0) < 1e-6
