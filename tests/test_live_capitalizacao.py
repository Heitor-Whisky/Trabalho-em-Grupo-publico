"""A capitalização única no pacote (marketdata/live/capitalizacao.py): o ouro contra corrigir.py de 03/12/2026 e o log da marca da base_capunica,
e uma tabela sintética para cada regra e cada trava."""
import argparse
import copy
import json
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import capitalizacao as cap
from marketdata.live import update
from marketdata.utils.files import compute_file_sha256

ROOT = Path(__file__).resolve().parents[1]
REGRAS = ROOT / "data/live/capitalizacao"
ESPERADO = REGRAS / "esperado/capunica_20261203.json"
ORIGEM = ROOT / "data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet"
GRAVADO = ROOT / "data/research/ff3_capitalizacao_unica_20261203"
LOG_GRAVADO = ROOT / "data/audits/base_capunica_20261204/marcas/log_marca.csv"


@pytest.fixture(scope="module")
def ouro(tmp_path_factory):
    saida = tmp_path_factory.mktemp("capitalizacao") / "repro"
    manifest = cap.executar("repro", ORIGEM, REGRAS, ESPERADO, saida, raiz=ROOT, meses_cobertura=["2026-10"])
    return saida, manifest


def test_reproduz_a_capitalizacao_unica_de_03_12(ouro):
    saida, manifest = ouro
    gravado = json.loads((GRAVADO / "manifest.json").read_text("utf8"))["saidas_sha256"]
    novo = pl.read_parquet(saida / cap.SAIDA_TABELA)
    antigo = pl.read_parquet(GRAVADO / cap.SAIDA_TABELA)
    # célula a célula, qualquer que seja a versão da biblioteca
    assert novo.equals(antigo, null_equal=True)
    origem = pl.read_parquet(ORIGEM)
    mudou = novo["me_documental"].ne_missing(origem["me_documental"])
    assert int(mudou.sum()) == 237
    assert novo.filter(mudou)["me_documental"].equals(antigo.filter(mudou)["me_documental"])
    for nome in ("correcoes_capitalizacao_unica.csv", "c_nao_testadas.csv", "revisao_b_documento_seguinte.csv"):
        assert compute_file_sha256(saida / nome) == gravado[nome], nome
    # o sha256 do parquet depende da versão do polars: no contêiner (polars 2.1.0) é o de 03/12
    if pl.__version__ == "2.1.0":
        assert compute_file_sha256(saida / cap.SAIDA_TABELA) == gravado[cap.SAIDA_TABELA] == "360f93d5bbc3dbada1077e76e5bd621b1ed98b26ac39e028736d6b5aaced9714"
    assert manifest["saidas_sha256"][cap.SAIDA_CORRECOES] == "62469687668ccbd6c9fcd76bfef10c528c006271af7672c3e26ae0f2e3406833"
    recibo = json.loads((saida / "recibo.json").read_text("utf8"))
    esperado = json.loads(ESPERADO.read_text("utf8"))
    assert {k: recibo[k] for k in cap.ESPERADO_CONTAGENS} == {k: esperado[k] for k in cap.ESPERADO_CONTAGENS}
    assert manifest["decididas"] == 363 and manifest["linhas"] == 64391


def test_o_log_da_marca_e_o_da_base_capunica_byte_a_byte(ouro):
    saida, _ = ouro
    assert (saida / cap.SAIDA_LOG).read_bytes() == LOG_GRAVADO.read_bytes()
    assert len(LOG_GRAVADO.read_text("utf8").splitlines()) == 260  # 259 linhas e o cabeçalho, 4 colunas
    logs = json.loads((saida / "logs_marca.json").read_text("utf8"))["logs"]
    assert logs[:3] == cap.INSUMOS_PADRAO["logs_anteriores"] and logs[-1].endswith("repro/log_marca.csv")


def test_rodar_de_novo_na_mesma_pasta_e_idempotente_e_outra_saida_para(ouro, tmp_path):
    saida, _ = ouro
    assert cap.executar("repro", ORIGEM, REGRAS, ESPERADO, saida, raiz=ROOT, meses_cobertura=["2026-10"])["ja_gravado"]
    (saida / "recibo.json").write_text("{}", encoding="utf8")
    try:
        with pytest.raises(SystemExit, match="existe com outras saídas"):
            cap.executar("repro", ORIGEM, REGRAS, ESPERADO, saida, raiz=ROOT, meses_cobertura=["2026-10"])
    finally:
        (saida.with_name(saida.name + ".parcial") / "recibo.json").replace(saida / "recibo.json")


def test_contagem_ou_insumo_diferente_do_esperado_para(tmp_path):
    esperado = json.loads(ESPERADO.read_text("utf8"))
    esperado["C"] = {"valor_para_vazio": 5}
    (tmp_path / "esperado.json").write_text(json.dumps(esperado), encoding="utf8")
    with pytest.raises(SystemExit, match="diferente do esperado"):
        cap.executar("x", ORIGEM, REGRAS, tmp_path / "esperado.json", tmp_path / "saida", raiz=ROOT, meses_cobertura=["2026-10"])
    assert not (tmp_path / "saida").exists() and not (tmp_path / "saida.parcial").exists()
    rec = {k: esperado[k] for k in cap.ESPERADO_CONTAGENS} | {"insumos_sha256": {"base": "0" * 64}}
    with pytest.raises(SystemExit, match="insumo base"):
        cap.conferir_esperado(rec, esperado | {"C": rec["C"]})


# --- regras ----------------------------------------------------------------------------------------------------------------------------------------

def _regras():
    return cap.ler_regras(REGRAS)


def test_regras_que_citam_companhia_sao_recusadas():
    regras, conferidos = _regras()
    cap.validar_regras(copy.deepcopy(regras))
    with pytest.raises(SystemExit, match="cita companhia"):
        cap.validar_regras(regras | {"ESCOPO_B": [*regras["ESCOPO_B"], "BR_CVM_007544|2011-06"]})
    with pytest.raises(SystemExit, match="cita companhia"):
        cap.validar_regras(regras | {"EVENTOS": [*regras["EVENTOS"], "007544"]})
    with pytest.raises(SystemExit, match="faltam"):
        cap.validar_regras({k: v for k, v in regras.items() if k != "LIMITE_C"})
    sem_motivo = copy.deepcopy(conferidos)
    sem_motivo["salto_conferido"][0]["motivo"] = " "
    with pytest.raises(SystemExit, match="sem documento ou motivo"):
        cap.validar_conferidos(sem_motivo)
    sem_doc = copy.deepcopy(conferidos)
    sem_doc["fator_provado"] = [{"company_id": "BR_CVM_000001", "ano_mes": "2020-03", "documentos": [], "motivo": "x"}]
    with pytest.raises(SystemExit, match="sem documento ou motivo"):
        cap.validar_conferidos(sem_doc)


def test_parte_a_exige_documento_sha256_e_motivo():
    base = {"company_id": "BR_CVM_000001", "formacao": "2015-06-30", "veredito": "erro_provado", "documentos": "ata", "sha256": "ab", "motivo": "m",
            "valor_de_mercado_antes": "10", "valor_de_mercado_depois": "20"}
    fix = cap.parte_a(None, pl.DataFrame([base, base | {"veredito": "base_certa", "documentos": ""}]))
    assert fix.rows() == [("BR_CVM_000001", "2015-06", "mensal", 10.0, 20.0, "A:erro_provado")]
    with pytest.raises(SystemExit, match="sem documento"):
        cap.parte_a(None, pl.DataFrame([base | {"sha256": ""}]))


# --- parte B, sintética --------------------------------------------------------------------------------------------------------------------------

CID = "BR_CVM_000001"


def _pos(doc, tipo, aprovacao, entrega, total, capital, on=None, pn=0, classes="", versao=1):
    on = total - pn if on is None else on
    return {"doc": str(doc), "company_id": CID, "versao": str(versao), "entrega": entrega, "sha256": "s" + str(doc), "ordem": "0", "codigo_tipo": "0",
            "tipo": tipo, "aprovacao": aprovacao, "valor_capital": str(capital), "on": str(on), "pn": str(pn), "total": str(total), "classes": classes}


def _fre(*rows):
    return pl.DataFrame(list(rows), schema={k: pl.String for k in _pos(1, "emitido", "2010-01-01", "2010-01-01", 1, 1)})


def _docs(fre):
    return fre.select("doc", "company_id", "entrega").unique().sort("doc")


def _linha(ano_mes, d, a, me=None, **precos):
    return {"company_id": CID, "ano_mes": ano_mes, "finalidade": "mensal", "me_documental": me, "d": d, "a": a, "pub_ON": None, "pub_PN": None,
            "p_ON": precos.get("p_ON"), "p_PN": precos.get("p_PN"), "estimada_PN": precos.get("estimada_PN")}


def _tabela(*linhas):
    return pl.DataFrame(list(linhas), schema={"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "me_documental": pl.Float64,
                                              "d": pl.Date, "a": pl.Date, "pub_ON": pl.Date, "pub_PN": pl.Date, "p_ON": pl.Float64, "p_PN": pl.Float64,
                                              "estimada_PN": pl.String})


def _b(tabela, fre, eventos=None, conferidos=None):
    regras, conf = _regras()
    return cap.parte_b(tabela, cap.posicoes_fre(fre), _docs(fre), eventos or {}, regras, conferidos if conferidos is not None else {"salto_conferido": [], "fator_provado": []})


D, A = date(2011, 6, 30), date(2011, 7, 31)


def test_so_aumento_sem_outra_posicao_fica_na_e_com_outra_da_mesma_data_vale_ela():
    regras, _ = _regras()
    antigo = _pos(1, "emitido", "2010-01-01", "2010-06-01", 1000, 1000)
    aumento = _pos(2, "emitido", "2011-01-01", "2011-03-01", 100, 100)
    ps = cap.posicoes_fre(_fre(antigo, aumento))[CID]
    assert cap.escolher(ps, date(2011, 6, 30), regras) == (None, "posicao_so_aumento")
    total = _pos(2, "integralizado", "2011-01-01", "2011-03-01", 1100, 1100)
    ps = cap.posicoes_fre(_fre(antigo, aumento, total))[CID]
    p, causa = cap.escolher(ps, date(2011, 6, 30), regras)
    assert causa is None and p["tipo"] == "integralizado" and p["total"] == 1100
    # a alternativa recusada em 05/12/2026: a posição escolhida só aumento sempre vira NA
    assert cap.escolher(ps, date(2011, 6, 30), regras | {"AUMENTO_OUTRA_POSICAO": False}) == (None, "posicao_so_aumento")


def _evento(dias_antes_da_entrega, entrega=date(2011, 3, 1), razao=2.0, classe="ON"):
    ex = date.fromordinal(entrega.toordinal() - dias_antes_da_entrega)
    return {"label": "DESDOBRAMENTO", "razao": razao, "classe": classe, "aprov_ev": date.fromordinal(ex.toordinal() - 20), "ultimo_com": ex}


def test_evento_a_31_dias_ja_esta_no_fre_e_a_10_dias_so_passa_com_prova():
    regras, _ = _regras()
    pos = _pos(2, "emitido", "2010-06-01", "2011-03-01", 2000, 2000)
    ps = cap.posicoes_fre(_fre(pos))[CID]
    fat, desc, causa = cap.eventos_da_linha([_evento(31)], ps[0], ps, D, A, regras)
    assert causa is None and fat == {} and desc.startswith("ja_no_fre")
    fat, desc, causa = cap.eventos_da_linha([_evento(10)], ps[0], ps, D, A, regras)
    assert causa == "evento_sem_prova" and fat is None
    anterior = _pos(1, "emitido", "2010-06-01", "2011-02-01", 1000, 2000)  # entregue antes da data ex, com metade das ações: o FRE escolhido já traz o evento
    ps = cap.posicoes_fre(_fre(anterior, pos))[CID]
    escolhido = next(p for p in ps if p["doc"] == "2")
    fat, desc, causa = cap.eventos_da_linha([_evento(10)], escolhido, ps, D, A, regras)
    assert causa is None and desc.startswith("provado_no_fre") and "FRE 1" in desc


def test_classe_sem_preco_proprio_ou_com_preco_estimado_fica_na_e_com_preco_ganha_valor():
    fre = _fre(_pos(1, "emitido", "2010-06-01", "2011-03-01", 300, 300, on=100, pn=200))
    sem_preco = _tabela(_linha("2011-06", D, A, p_ON=2.0))
    fix, cont = _b(sem_preco, fre)
    assert fix["@correcao"].to_list() == ["B:NA:classe_sem_preco"]
    estimada = _tabela(_linha("2011-06", D, A, p_ON=2.0, p_PN=1.0, estimada_PN="ON"))
    assert _b(estimada, fre)[0]["@correcao"].to_list() == ["B:NA:classe_sem_preco"]
    com_preco = _tabela(_linha("2011-06", D, A, p_ON=2.0, p_PN=1.0))
    fix, cont = _b(com_preco, fre)
    assert fix.select("@correcao", "@depois", "@fre_quantidades_unica", "@tesouraria_unica").row(0) == ("B:recuo_fre", 400.0, "ON=100;PN=200", "sem_tes")
    assert cont["causas_B"] == {"B:recuo_fre": 1}


def test_documento_mais_novo_nao_lido_fica_na():
    fre = _fre(_pos(1, "emitido", "2010-06-01", "2011-03-01", 100, 100))
    t = _tabela(_linha("2011-06", D, A, p_ON=2.0)).with_columns(pl.lit(date(2011, 5, 1)).alias("pub_ON"))
    assert _b(t, fre)[0]["@correcao"].to_list() == ["B:NA:documento_mais_novo_nao_lido"]


def test_salto_de_preco_acima_do_fator_para_sem_conferencia_e_passa_com_ela():
    fre = _fre(_pos(1, "emitido", "2010-06-01", "2011-05-15", 100, 100))
    t = _tabela(_linha("2011-05", date(2011, 5, 31), date(2011, 6, 30), me=100.0, p_ON=1.0), _linha("2011-06", D, A, p_ON=3.0))
    with pytest.raises(SystemExit, match="preço salta 3.0 vezes"):
        _b(t, fre)
    conf = {"salto_conferido": [{"company_id": CID, "ano_mes": "2011-06", "documentos": [{"doc": "1"}], "motivo": "conferido"}], "fator_provado": []}
    assert _b(t, fre, conferidos=conf)[0]["@depois"].to_list() == [300.0]
    calmo = t.with_columns(pl.when(pl.col("ano_mes") == "2011-06").then(1.5).otherwise(pl.col("p_ON")).alias("p_ON"))
    with pytest.raises(SystemExit, match="diferente dos saltos achados"):
        _b(calmo, fre, conferidos=conf)


# --- parte C, sintética --------------------------------------------------------------------------------------------------------------------------

def _c(capital, equity, me=5_000_000.0):
    regras, conferidos = _regras()
    t = _tabela(_linha("2015-06", date(2015, 6, 30), date(2015, 7, 31), me=me, p_ON=1.0))
    ext = pl.DataFrame({"company_id": [CID], "ano_mes": ["2015-06"], "finalidade": ["mensal"], "me_documental": [me], "capital": [capital], "equity_total": [equity]})
    fix, nao, teste = cap.parte_c(t, pl.DataFrame(schema=cap.FIX_SCHEMA), {}, ext, t, regras, conferidos)
    return fix, teste


def test_parte_c_so_com_as_duas_razoes_acima_do_limite_e_patrimonio_positivo():
    fix, teste = _c(1000.0, 1000.0)
    assert fix["@correcao"].to_list() == ["C:NA:escala_contradiz_capital"] and teste == {"extremos|True": 1, "nao_testada_aqui": 0}
    assert _c(1000.0, 1_000_000.0)[0].height == 0  # só a razão do capital acima de 1000
    assert _c(1_000_000.0, 1000.0)[0].height == 0  # só a do patrimônio
    assert _c(1000.0, -1000.0)[0].height == 0  # patrimônio negativo: fora do alcance


# --- aplicar e cobertura -------------------------------------------------------------------------------------------------------------------------

def _origem():
    return _tabela(_linha("2015-06", date(2015, 6, 30), date(2015, 7, 31), me=10.0, p_ON=1.0))


def _fix(antes, depois):
    return cap.normalizar(pl.DataFrame({"company_id": [CID], "ano_mes": ["2015-06"], "finalidade": ["mensal"], "@antes": [antes], "@depois": [depois],
                                        "@correcao": ["A:erro_provado"]}))


def test_aplicar_so_muda_me_documental_e_para_se_o_antes_nao_bate_ou_a_linha_repete():
    out = cap.aplicar(_origem(), _fix(10.0, 20.0))
    assert out["me_documental"].to_list() == [20.0] and out.columns[-len(cap.RECORD):] == cap.RECORD
    with pytest.raises(SystemExit, match="não casa"):
        cap.aplicar(_origem(), _fix(11.0, 20.0))
    with pytest.raises(SystemExit, match="não casa"):
        cap.aplicar(_origem(), _fix(None, 20.0))  # vazio só bate com vazio
    with pytest.raises(SystemExit, match="mais de uma parte"):
        cap.aplicar(_origem(), pl.concat([_fix(10.0, 20.0), _fix(10.0, 30.0)]))


def test_cobertura_para_no_mes_sem_linhas_e_lista_a_companhia_que_some():
    t = pl.DataFrame({"company_id": ["X", "Y", "X", "Y", "X"], "ano_mes": ["2026-08", "2026-08", "2026-09", "2026-09", "2026-10"],
                      "finalidade": ["mensal", "mensal", "mensal", "mensal", "mensal"]})
    assert cap.cobertura(t, "2026-10") == {"mes": "2026-10", "linhas": 1, "mes_anterior": "2026-09", "linhas_mes_anterior": 2, "somem": ["Y"]}
    assert cap.cobertura(t, "2026-09")["somem"] == []
    with pytest.raises(SystemExit, match="não tem nenhuma linha mensal"):
        cap.cobertura(t, "2026-11")
    with pytest.raises(SystemExit, match="não tem nenhuma linha mensal"):
        cap.cobertura(t.with_columns(pl.lit("trimestral").alias("finalidade")), "2026-10")


# --- subcomando ----------------------------------------------------------------------------------------------------------------------------------

def _args(**kw):
    base = dict(acao="capitalizacao", rotulo="x", anterior="latest", regra=None, base_capitalizacao=ORIGEM, regras=REGRAS, esperado=ESPERADO, saida=None,
                revisao=None, fre=None, eventos=None, extremos=None, log_auditoria=None, log_anterior=None, mes_cobertura=None)
    return argparse.Namespace(**(base | kw))


def test_o_subcomando_recusa_argumento_obrigatorio_ausente_insumo_ausente_e_flag_fora_de_lugar(tmp_path):
    with pytest.raises(SystemExit, match="capitalizacao pede --saida"):
        update.run(_args())
    with pytest.raises(SystemExit, match="insumo ausente: fre_1_lido"):
        update.run(_args(saida=tmp_path / "s", fre=[tmp_path / "nao_existe"], mes_cobertura=["2026-10"]))
    with pytest.raises(SystemExit, match="--saida só vale em capitalizacao"):
        update.run(_args(acao="comparar", saida=tmp_path / "s"))
    from marketdata.fundamentals.command import update_arguments

    parser = argparse.ArgumentParser()
    update_arguments(parser)
    a = parser.parse_args(["capitalizacao", "r", "--base-capitalizacao", "b.parquet", "--regras", "p", "--esperado", "e.json", "--saida", "s",
                           "--fre", "f1", "--fre", "f2", "--mes-cobertura", "2026-10"])
    assert a.acao == "capitalizacao" and a.fre == [Path("f1"), Path("f2")] and a.mes_cobertura == ["2026-10"]
