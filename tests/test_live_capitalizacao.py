"""A capitalização única no pacote (marketdata/live/capitalizacao.py): o ouro contra corrigir.py de 03/12/2026 e o log da marca da base_capunica,
e uma tabela sintética para cada regra e cada trava."""
import argparse
import copy
import io
import json
import re
import shutil
from datetime import date
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq
import pytest

from marketdata.live import capitalizacao as cap
from marketdata.live import update
from marketdata.utils.files import compute_file_sha256

ROOT = Path(__file__).resolve().parents[1]
REGRAS = ROOT / "versionado/live/capitalizacao"
ESPERADO = REGRAS / "esperado/capunica_20261203.json"
ORIGEM = ROOT / "versionado/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet"
GRAVADO = ROOT / "versionado/research/ff3_capitalizacao_unica_20261203"
V15 = ROOT / "versionado/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet"
V15_3 = ROOT / "versionado/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
LOG_GRAVADO = ROOT / "versionado/audits/base_capunica_20261204/marcas/log_marca.csv"
# o sha256 do parquet de 03/12 com o created_by normalizado (cap.sha256_parquet_dados): a identidade dos dados, igual em qualquer build
PARQUET_03_12_DADOS = "a9d0e11b598a9b9c83c11547034b237682e7565ef6a412cc3cfa90cb3efdb11e"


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
    # o parquet de 03/12 é o versionado, com o sha256 gravado
    assert compute_file_sha256(GRAVADO / cap.SAIDA_TABELA) == gravado[cap.SAIDA_TABELA] == "360f93d5bbc3dbada1077e76e5bd621b1ed98b26ac39e028736d6b5aaced9714"
    # o parquet novo é o de 03/12 byte a byte, salvo o created_by do rodapé, que traz o build do polars (build <unknown> no PC, o hash do build no
    # contêiner, ambos polars 2.1.0); com o mesmo created_by, o arquivo inteiro é o mesmo
    dados = cap.sha256_parquet_dados(saida / cap.SAIDA_TABELA)
    assert dados == cap.sha256_parquet_dados(GRAVADO / cap.SAIDA_TABELA) == PARQUET_03_12_DADOS
    assert manifest["saidas_sha256_dados"] == {cap.SAIDA_TABELA: PARQUET_03_12_DADOS}
    if pq.read_metadata(saida / cap.SAIDA_TABELA).created_by == pq.read_metadata(GRAVADO / cap.SAIDA_TABELA).created_by:
        assert manifest["saidas_sha256"][cap.SAIDA_TABELA] == gravado[cap.SAIDA_TABELA]
    assert manifest["saidas_sha256"][cap.SAIDA_CORRECOES] == "62469687668ccbd6c9fcd76bfef10c528c006271af7672c3e26ae0f2e3406833"
    recibo = json.loads((saida / "recibo.json").read_text("utf8"))
    esperado = json.loads(ESPERADO.read_text("utf8"))
    assert {k: recibo[k] for k in cap.ESPERADO_CONTAGENS} == {k: esperado[k] for k in cap.ESPERADO_CONTAGENS}
    assert manifest["decididas"] == 363 and manifest["linhas"] == 64391


def test_a_identidade_dos_dados_do_parquet_nao_depende_do_build(tmp_path):
    # o PC (polars 2.1.0, build <unknown>) grava o parquet de 03/12 com outro created_by; os dados e o sha256 normalizado são os mesmos
    import struct
    b = (GRAVADO / cap.SAIDA_TABELA).read_bytes()
    n = struct.unpack("<I", b[-8:-4])[0]
    cb = pq.read_metadata(GRAVADO / cap.SAIDA_TABELA).created_by.encode()
    pc = b"Polars (python) version 2.1.0 (build <unknown>)"
    rodape = b[-8 - n:-8].replace(bytes([len(cb)]) + cb, bytes([len(pc)]) + pc)
    (tmp_path / "pc.parquet").write_bytes(b[:-8 - n] + rodape + struct.pack("<I", len(rodape)) + b"PAR1")
    assert compute_file_sha256(tmp_path / "pc.parquet") != compute_file_sha256(GRAVADO / cap.SAIDA_TABELA)
    assert pl.read_parquet(tmp_path / "pc.parquet").equals(pl.read_parquet(GRAVADO / cap.SAIDA_TABELA), null_equal=True)
    assert cap.sha256_parquet_dados(tmp_path / "pc.parquet") == PARQUET_03_12_DADOS
    # um byte de dados diferente muda o sha256 normalizado
    outro = bytearray(b)
    outro[100] ^= 1
    (tmp_path / "outro.parquet").write_bytes(bytes(outro))
    assert cap.sha256_parquet_dados(tmp_path / "outro.parquet") != PARQUET_03_12_DADOS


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
                revisao=None, fre=None, eventos=None, extremos=None, log_auditoria=None, log_anterior=None, mes_cobertura=None, ultimo_mes_congelado=None,
                fre_capital=None, patrimonio=None, sem_teste_c=None)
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


# --- mês novo (etapa 4: D1, D2, D3 e D5) ---------------------------------------------------------------------------------------------------------

VIGENTE = GRAVADO / cap.SAIDA_TABELA


def test_o_calendario_da_b3_da_a_data_d_de_todos_os_meses_completos_e_2026_10_nao_e_completo():
    t = pl.read_parquet(ORIGEM, columns=["company_id", "ano_mes", "finalidade", "d"])
    completa = cap.linha_completa(t)
    assert t.filter(~completa)["ano_mes"].unique().to_list() == ["2026-10"]
    meses = cap.meses_completos(t)
    assert len(meses) == 202 and [m for m, ok in meses.items() if not ok] == ["2026-10"]
    assert cap.ultimo_mes_completo(t) == "2026-09"
    assert cap.ultimo_pregao("2026-10") == date(2026, 10, 30) and cap.ultimo_pregao("2017-02") == date(2017, 2, 24)  # Carnaval
    assert cap.ultimo_pregao("2023-12") == date(2023, 12, 28)  # o último dia útil do ano não tem pregão
    with pytest.raises(SystemExit, match="depois do último pregão"):
        cap.linha_completa(t.head(1).with_columns(pl.lit(date(2010, 1, 31)).alias("d"), pl.lit("2010-01").alias("ano_mes")))  # domingo


def _mn(ano_mes, d, me, cid=CID, finalidade="mensal", **extra):
    y, m = int(ano_mes[:4]), int(ano_mes[5:7])
    a = date(y + (m == 12), m % 12 + 1, 1).toordinal() - 1
    return {"company_id": cid, "ano_mes": ano_mes, "finalidade": finalidade, "d": d, "a": date.fromordinal(a), "me_documental": me} | extra


MN_SCHEMA = {"company_id": pl.String, "ano_mes": pl.String, "finalidade": pl.String, "d": pl.Date, "a": pl.Date, "me_documental": pl.Float64,
             "correcao_v17": pl.String, "me_documental_antes_v17": pl.Float64, "classe_pn_fora_do_conjunto": pl.Float64, "q_PN": pl.Float64,
             "q_PNA": pl.Float64, "q_PNB": pl.Float64, "q_PNC": pl.Float64, "q_PND": pl.Float64, "p_PN": pl.Float64, "estimada_PN": pl.Boolean,
             "doc_PN": pl.String, "tipo_doc_PN": pl.String, "pub_PN": pl.Date, "q_ON": pl.Float64, "p_ON": pl.Float64, "mktcap_serie_v2": pl.Float64}


def _mt(*linhas):
    return pl.DataFrame(list(linhas), schema=MN_SCHEMA)


def _vigente_e_nova():
    vig = _mt(_mn("2026-08", date(2026, 8, 31), 100.0), _mn("2026-09", date(2026, 9, 30), 110.0, correcao_v17="fre_defasado", me_documental_antes_v17=55.0),
              _mn("2026-10", date(2026, 10, 1), 120.0))
    nova = _mt(_mn("2026-08", date(2026, 8, 31), 90.0), _mn("2026-09", date(2026, 9, 30), 55.0), _mn("2026-10", date(2026, 10, 30), 125.0),
               _mn("2026-11", date(2026, 11, 30), 130.0))
    return vig, nova


def test_emenda_congela_o_passado_lista_a_diferenca_sem_aplicar_e_troca_o_mes_incompleto():
    regras, _ = _regras()
    vig, nova = _vigente_e_nova()
    u = cap.ultimo_mes_completo(vig)
    assert u == "2026-09"
    tabela, dif = cap.emendar(vig, nova, u, regras)
    assert tabela.filter(pl.col("ano_mes") <= u).drop(cap.ENTROU).equals(vig.filter(pl.col("ano_mes") <= u))  # passado alterado: nada aplicado
    assert tabela.filter(pl.col("ano_mes") > u).select("ano_mes", "d", "me_documental").rows() == [
        ("2026-10", date(2026, 10, 30), 125.0), ("2026-11", date(2026, 11, 30), 130.0)]
    assert tabela[cap.ENTROU].to_list() == [None, None, "2026-09", "2026-09"]
    rows = {r["ano_mes"]: r for r in dif.iter_rows(named=True)}
    assert set(rows) == {"2026-08", "2026-10"}  # 2026-09: a linha-base nova é igual à linha-base da vigente (antes da correção da v17)
    assert rows["2026-08"]["tipo"] == "valor_diferente" and not rows["2026-08"]["aplicado"] and rows["2026-08"]["me_base_nova"] == 90.0
    assert rows["2026-10"]["tipo"] == "substituida_mes_incompleto" and rows["2026-10"]["aplicado"]
    assert (rows["2026-10"]["me_vigente"], rows["2026-10"]["me_base_nova"]) == (120.0, 125.0)
    # a correção da v17 continua no mês congelado, mesmo com a linha-base nova diferente dela
    assert tabela.filter(pl.col("ano_mes") == "2026-09")["me_documental"].to_list() == [110.0]


def test_emenda_so_congela_mes_completo_e_recusa_coluna_desconhecida():
    regras, _ = _regras()
    vig, nova = _vigente_e_nova()
    with pytest.raises(SystemExit, match="não é mês completo"):
        cap.emendar(vig, nova, "2026-10", regras)
    with pytest.raises(SystemExit, match="colunas que a tabela vigente não tem"):
        cap.emendar(vig, nova.with_columns(pl.lit(1).alias("coluna_nova")), "2026-09", regras)
    with pytest.raises(SystemExit, match="nenhuma linha|não tem linha depois"):
        cap.emendar(vig, nova.filter(pl.col("ano_mes") <= "2026-09"), "2026-09", regras)
    with pytest.raises(SystemExit, match="EMENDA congelar"):
        cap.emendar(vig, nova, "2026-09", regras | {"EMENDA": "substituir"})


SCHULZ = {"company_id": CID, "regra": {"tipo": "classe_a_somar", "coluna_quantidade": "classe_pn_fora_do_conjunto", "coluna_preco": "p_PN",
                                       "colunas_fora_da_soma": ["q_PN", "q_PNA", "q_PNB", "q_PNC", "q_PND"]},
          "documento": "FRE 1", "sha256": "a" * 64, "motivo": "classe fora da soma"}


def test_emenda_lista_a_linha_vigente_que_a_base_nova_nao_traz_como_retirada():
    regras, _ = _regras()
    vig, nova = _vigente_e_nova()
    outra = "BR_CVM_000002"
    vig = pl.concat([vig, _mt(_mn("2026-09", date(2026, 9, 30), 7.0, cid=outra), _mn("2026-10", date(2026, 10, 1), 8.0, cid=outra))])
    nova = pl.concat([nova, _mt(_mn("2026-09", date(2026, 9, 30), 7.0, cid=outra))])  # a outra companhia some em 2026-10
    tabela, dif = cap.emendar(vig, nova, "2026-09", regras)
    assert tabela.filter((pl.col("company_id") == outra) & (pl.col("ano_mes") > "2026-09")).height == 0
    r = dif.filter(pl.col("company_id") == outra).row(0, named=True)
    assert dif.filter(pl.col("company_id") == outra).height == 1
    assert (r["tipo"], r["aplicado"], r["me_vigente"], r["me_base_nova"], r["d_base_nova"]) == ("retirada_sem_linha_nova", True, 8.0, None, None)
    assert dif.filter(pl.col("company_id") == CID, pl.col("ano_mes") == "2026-10")["tipo"].to_list() == ["substituida_mes_incompleto"]


def test_emenda_para_se_a_linha_nova_le_o_futuro():
    regras, _ = _regras()
    vig, nova = _vigente_e_nova()
    with pytest.raises(SystemExit, match="look-ahead.*pub_PN"):  # documento entregue depois da data de conhecimento a (31/10)
        cap.emendar(vig, nova.with_columns(pl.when(pl.col("ano_mes") == "2026-10").then(pl.lit(date(2026, 11, 10))).alias("pub_PN")), "2026-09", regras)
    with pytest.raises(SystemExit, match="look-ahead.*d depois de a"):
        cap.emendar(vig, nova.with_columns(pl.when(pl.col("ano_mes") == "2026-11").then(pl.lit(date(2026, 12, 1))).otherwise(pl.col("a")).alias("a"),
                                           pl.when(pl.col("ano_mes") == "2026-11").then(pl.lit(date(2026, 12, 2))).otherwise(pl.col("d")).alias("d")),
                    "2026-09", regras)
    # no passado congelado a linha-base nova não passa pela trava: nada dela entra
    cap.emendar(vig, nova.with_columns(pl.when(pl.col("ano_mes") == "2026-08").then(pl.lit(date(2026, 11, 10))).alias("pub_PN")), "2026-09", regras)


def _estrutural(**pn):
    base = dict(classe_pn_fora_do_conjunto=200.0, q_PN=0.0, q_PNA=0.0, p_PN=2.0, doc_PN="9", tipo_doc_PN="ITR", pub_PN=date(2026, 8, 13))
    vig = _mt(_mn("2026-09", date(2026, 9, 30), 100.0, **base))
    nova = _mt(_mn("2026-09", date(2026, 9, 30), 100.0, **base), _mn("2026-10", date(2026, 10, 30), 100.0, **(base | pn)))
    regras, _ = _regras()
    tabela, _ = cap.emendar(vig, nova, "2026-09", regras)
    return tabela


def _vazio():
    return pl.DataFrame(schema={c: pl.String for c in cap.ERRO_PROVADO_COLUNAS})


def test_correcao_de_estrutura_vale_no_mes_novo_e_para_se_o_documento_a_contradiz():
    est = {"regras": [SCHULZ], "pendentes": []}
    t = _estrutural()
    dec = cap.decisoes_mes_novo(t, "2026-09", _vazio(), est)
    out = cap.aplicar_mes_novo(t, dec)
    assert out.select("ano_mes", "me_documental", "correcao_mes_novo").rows() == [("2026-09", 100.0, None), ("2026-10", 500.0, "estrutural:classe_a_somar")]
    assert out.columns[-3:] == cap.REGISTRO_MES_NOVO
    with pytest.raises(SystemExit, match="estrutura contradita"):  # o documento novo traz a PN na soma
        cap.decisoes_mes_novo(_estrutural(classe_pn_fora_do_conjunto=None, q_PN=200.0), "2026-09", _vazio(), est)
    with pytest.raises(SystemExit, match="estrutura contradita"):
        cap.decisoes_mes_novo(_estrutural(q_PNA=5.0), "2026-09", _vazio(), est)
    sem_preco = cap.decisoes_mes_novo(_estrutural(p_PN=None), "2026-09", _vazio(), est)
    assert sem_preco.select("@depois", "@correcao").rows() == [(None, "estrutural:NA:classe_sem_preco")]
    estimado = cap.decisoes_mes_novo(_estrutural(estimada_PN=True), "2026-09", _vazio(), est)
    assert estimado.select("@depois", "@correcao").rows() == [(None, "estrutural:NA:classe_sem_preco")]
    sem_valor = cap.decisoes_mes_novo(_estrutural(me_documental=None), "2026-09", _vazio(), est)
    assert sem_valor.select("@antes", "@depois", "@correcao").rows() == [(None, None, "estrutural:NA:linha_sem_valor")]
    escala = {"regras": [{**SCHULZ, "regra": {"tipo": "escala_classe", "classe": "ON", "fator": 1000, "quantidade_lida": 10}}], "pendentes": []}
    t = _estrutural().with_columns(pl.lit(10.0).alias("q_ON"), pl.lit(3.0).alias("p_ON"))
    assert cap.decisoes_mes_novo(t, "2026-09", _vazio(), escala)["@depois"].to_list() == [100.0 + 999 * 10 * 3.0]
    with pytest.raises(SystemExit, match="estrutura contradita"):
        cap.decisoes_mes_novo(t.with_columns(pl.lit(10_000.0).alias("q_ON")), "2026-09", _vazio(), escala)
    estimada = t.with_columns(pl.lit(True).alias("estimada_ON"))  # o preço estimado não entra, como em classe_a_somar
    assert cap.decisoes_mes_novo(estimada, "2026-09", _vazio(), escala).select("@depois", "@correcao").rows()[-1] == (None, "estrutural:NA:classe_sem_preco")


def test_pendente_fica_na_com_causa_e_o_erro_provado_do_mes_vence_a_estrutura():
    pend = {"regras": [], "pendentes": [{"company_id": CID, "documento": "ITR 1", "sha256": "b" * 64, "motivo": "m", "causa": "pendente_triagem"}]}
    t = _estrutural()
    dec = cap.decisoes_mes_novo(t, "2026-09", _vazio(), pend)
    assert dec.select("ano_mes", "@antes", "@depois", "@correcao").rows() == [("2026-10", 100.0, None, "estrutural:NA:pendente_triagem")]
    reg = pl.DataFrame([{"company_id": CID, "ano_mes": "2026-10", "antes": "100.0", "depois": "321.0", "documento": "ITR 2", "sha256": "c" * 64,
                         "motivo": "m", "camada": "curadoria_202612"}])
    dec = cap.decisoes_mes_novo(t, "2026-09", cap.validar_erro_provado(reg), {"regras": [SCHULZ], "pendentes": pend["pendentes"][:0]})
    assert dec.select("@depois", "@correcao").rows() == [(321.0, "A:erro_provado:curadoria_202612")]
    assert cap.aplicar_mes_novo(t, dec).filter(pl.col("ano_mes") == "2026-10")["me_documental"].to_list() == [321.0]
    with pytest.raises(SystemExit, match="não casa"):
        cap.aplicar_mes_novo(t, cap.decisoes_mes_novo(t, "2026-09", cap.validar_erro_provado(reg.with_columns(pl.lit("99").alias("antes"))),
                                                      {"regras": [], "pendentes": []}))
    # erro provado de mês congelado não é aplicado: o mês fica como na vigente
    antigo = reg.with_columns(pl.lit("2026-09").alias("ano_mes"))
    assert cap.decisoes_mes_novo(t, "2026-09", cap.validar_erro_provado(antigo), {"regras": [], "pendentes": []}).height == 0
    # ... mas não some em silêncio: a última linha do registro de cada companhia e mês congelado tem de ser o valor da tabela, senão vai à curadoria
    casos = cap.erro_provado_no_passado(t, "2026-09", cap.validar_erro_provado(antigo))
    assert casos.select("ano_mes", "me_documental", "caso", "erro_provado_depois", "erro_provado_camada").rows() == [
        ("2026-09", 100.0, "erro_provado_congelado_nao_aplicado", 321.0, "curadoria_202612")]
    igual = pl.concat([antigo, antigo.with_columns(pl.lit("100").alias("depois"), pl.lit("curadoria_202701").alias("camada"))])
    assert cap.erro_provado_no_passado(t, "2026-09", cap.validar_erro_provado(igual)).height == 0  # a última linha bate com a tabela
    sem_linha = antigo.with_columns(pl.lit("2026-07").alias("ano_mes"))
    assert cap.erro_provado_no_passado(t, "2026-09", cap.validar_erro_provado(sem_linha))["caso"].to_list() == ["erro_provado_congelado_sem_linha"]


def test_linha_do_registro_depois_do_fim_da_base_ainda_nao_se_aplica_e_dentro_dela_sem_linha_para():
    # a base nova vai até 2026-10: a linha de 2026-11 do registro ainda não se aplica (não é erro) e é listada; a de 2026-10 vale
    t = _estrutural()
    reg = pl.DataFrame([{"company_id": CID, "ano_mes": m, "antes": "100.0", "depois": "321.0", "documento": "FRE 1", "sha256": "c" * 64,
                         "motivo": "m", "camada": "curadoria_202612"} for m in ("2026-10", "2026-11")])
    reg = cap.validar_erro_provado(reg)
    dec = cap.decisoes_mes_novo(t, "2026-09", reg, {"regras": [], "pendentes": []})
    assert dec.select("ano_mes", "@correcao").rows() == [("2026-10", "A:erro_provado:curadoria_202612")]
    assert cap.erro_provado_ainda_nao_aplicavel(t, "2026-09", reg).rows() == [(CID, "2026-11", "curadoria_202612")]
    # o antes continua conferido nas linhas que se aplicam
    with pytest.raises(SystemExit, match="não casa"):
        cap.aplicar_mes_novo(t, cap.decisoes_mes_novo(t, "2026-09", reg.with_columns(pl.lit("99").alias("antes")), {"regras": [], "pendentes": []}))
    # dentro do intervalo da base (2026-10), companhia que a base não traz: inconsistência, para
    outra = reg.with_columns(pl.lit("BR_CVM_999999").alias("company_id"))
    with pytest.raises(SystemExit, match="linha-base nova não tem"):
        cap.decisoes_mes_novo(t, "2026-09", outra, {"regras": [], "pendentes": []})
    assert cap.erro_provado_ainda_nao_aplicavel(t, "2026-09", outra).rows() == [("BR_CVM_999999", "2026-11", "curadoria_202612")]
    # base sem mês novo: toda linha depois do congelado ainda não se aplica
    so_setembro = t.filter(pl.col("ano_mes") <= "2026-09")
    assert cap.decisoes_mes_novo(so_setembro, "2026-09", reg, {"regras": [], "pendentes": []}).height == 0
    assert cap.erro_provado_ainda_nao_aplicavel(so_setembro, "2026-09", reg).height == 2


def test_o_detector_so_aponta():
    regras, _ = _regras()
    t = _estrutural().with_columns(pl.lit(1000.0).alias("mktcap_serie_v2"))
    antes = t.clone()
    casos = cap.apontar(t, "2026-09", {"regras": [], "pendentes": []}, regras)
    assert casos.select("ano_mes", "caso").rows() == [("2026-10", "serie_diverge; classe_pn_fora_do_conjunto_sem_regra")]
    assert t.equals(antes, null_equal=True)
    assert cap.apontar(t, "2026-09", {"regras": [SCHULZ], "pendentes": []}, regras)["caso"].to_list() == ["serie_diverge"]


# --- registro do erro provado (D5) ----------------------------------------------------------------------------------------------------------------

# as camadas copiadas por montar_erro_provado; as revisões novas (com camada própria) entram depois delas no registro
CAMADAS_COPIADAS = ("correcao_v17", "correcao_bloco8", "correcao_auditoria", "unica_A", "correcao_v15_3")
CURADORIA_MES_NOVO = "curadoria_mes_novo_20261207"
CURADORIA_PASTA = ROOT / "versionado/audits/curadoria_mes_novo_20261207"
TRIAGEM_20A50 = "triagem_faixa_20a50_20261208"
TRIAGEM_PASTA = ROOT / "versionado/audits/capitalizacao_faixa_20a50_20261208"
CONFERENCIA_O = "conferencia_o_20261210"
CONFERENCIA_O_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_o2"
CONFERENCIA_O3 = "conferencia_o3_20261210"
CONFERENCIA_O3_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_o3"
CONFERENCIA_P3 = "conferencia_p3_20261210"
CONFERENCIA_P3_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p3"
CONFERENCIA_P3B = "conferencia_p3b_20261210"
CONFERENCIA_P3B_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p3b"
CONFERENCIA_P3C = "conferencia_p3c_20261210"
CONFERENCIA_P3C_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p3c"
CONFERENCIA_P4B = "conferencia_p4b_20261210"
CONFERENCIA_P4B_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p4b"
CONFERENCIA_P7 = "conferencia_p7_20261211"
CONFERENCIA_P7_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p7"
CONFERENCIA_P8 = "conferencia_p8_20261211"
CONFERENCIA_P8_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p8"
CONFERENCIA_P12B = "conferencia_p12b_20261211"
CONFERENCIA_P12B_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p12b"
CONFERENCIA_P14 = "conferencia_p14_20261211"
CONFERENCIA_P14_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p14"
CONFERENCIA_P16 = "conferencia_p16_20261211"
CONFERENCIA_P16_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p16"
CONFERENCIA_P18 = "conferencia_p18_20261211"
CONFERENCIA_P18_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_p18"
CONFERENCIA_T1 = "conferencia_t1_20261211"
CONFERENCIA_T1_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_t1"
CONFERENCIA_T2 = "conferencia_t2_20261211"
CONFERENCIA_T2_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_t2/saida"
CONFERENCIA_Q1 = "conferencia_q1_20261211"
CONFERENCIA_Q1_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_q1/validacao"
CONFERENCIA_Q2 = "conferencia_q2_20261212"
CONFERENCIA_E7 = "conferencia_e7_20261213"  # Kroton 2012-09 (E7, 13/12/2026)
CONFERENCIA_E8 = "conferencia_e8_20261213"  # Fiação São José e Veste (E8, 13/12/2026)
CONFERENCIA_E6 = "conferencia_e6_20261213"  # provas soltas de quantidade (E6, 13/12/2026)
CONFERENCIA_E6B = "conferencia_e6b_20261213"  # entrega das ações novas da Lupatech, CEEE-D e Bombril (E6b, 14/12/2026)
CONFERENCIA_GOL = "conferencia_gol_20261214"  # GOL: ON a 1/35 da PN (estatuto) e aumento de 2025 (14/12/2026)
CONFERENCIA_E6E = "conferencia_e6e_20261214"  # GOL: ON e PN do documento de 2015-03 a 2016-03 (E6e e E6f, 14/12/2026)
CONFERENCIA_E5D = "conferencia_e5d_20261214"  # tesouraria: 6 documentos com posição superada (E5d, 14/12/2026)
CONFERENCIA_Q2_PASTA = ROOT / "versionado/audits/conferencia_20261209/pc/parte_q2/todos"


def _regras_ate(pasta: Path, camadas) -> Path:
    """Uma cópia da pasta de regras com o registro do erro provado restrito às camadas dadas. As linhas da curadoria do mês novo trazem como antes
    o me_documental da rodada real do FF3 2.24 (que não está aqui): os testes com a base fabricada da origem de 03/12 não podem depender delas."""
    pasta.mkdir(parents=True, exist_ok=True)
    for n in ("regras.json", "conferidos.json", cap.ERRO_PROVADO_FONTES):
        (pasta / n).write_bytes((REGRAS / n).read_bytes())
    # a origem de 03/12 e a linha-base da v15.3 já trazem a camada v12.3 (a ON da GOL a 1/35 da PN desde 2016-04): a regra de direitos econômicos
    # de estruturais.json, feita para a linha-base bruta do FF3, dividiria a ON de novo (ver o teste da GOL contra a v15 sobre a saída bruta de 16/10)
    est = json.loads((REGRAS / cap.ESTRUTURAIS).read_text("utf8"))
    est["regras"] = [e for e in est["regras"] if e["regra"]["tipo"] != "direitos_economicos"]
    (pasta / cap.ESTRUTURAIS).write_text(json.dumps(est, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    (pasta / cap.ERRO_PROVADO).write_text(reg.filter(pl.col("camada").is_in(list(camadas))).write_csv(), encoding="utf8", newline="")
    datas = pl.read_csv(REGRAS / cap.ERRO_PROVADO_DATAS, infer_schema_length=0)
    (pasta / cap.ERRO_PROVADO_DATAS).write_text(datas.filter((pl.col("arquivo") == cap.ERRO_PROVADO) & pl.col("camada").is_in(list(camadas))).write_csv(),
                                                encoding="utf8", newline="")
    return pasta


def test_o_registro_do_erro_provado_e_a_copia_das_camadas_com_sha256_conferido(tmp_path):
    reg = cap.montar_erro_provado(ROOT)
    # as linhas copiadas das camadas são as do registro, byte a byte (uma revisão nova com documento entra depois delas, com camada própria)
    gravado = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    assert gravado.filter(pl.col("camada").is_in(reg["camada"].unique().implode())).write_csv() == reg.write_csv()
    assert (REGRAS / cap.ERRO_PROVADO).read_text("utf8").startswith(reg.write_csv())
    assert dict(reg.group_by("camada").len().iter_rows()) == {"correcao_v17": 77, "correcao_bloco8": 3, "correcao_auditoria": 22, "unica_A": 126,
                                                              "correcao_v15_3": 127}
    assert tuple(reg["camada"].unique(maintain_order=True)) == CAMADAS_COPIADAS
    # depois das camadas copiadas, só camadas próprias de revisão nova
    assert gravado.slice(reg.height)["camada"].unique(maintain_order=True).to_list() == [CURADORIA_MES_NOVO, TRIAGEM_20A50, CONFERENCIA_O, CONFERENCIA_O3,
                                                                                   CONFERENCIA_P3, CONFERENCIA_P3B,
                                                                                   CONFERENCIA_P3C, CONFERENCIA_P4B, CONFERENCIA_P7, CONFERENCIA_P8, CONFERENCIA_P12B,
                                                                                   CONFERENCIA_P14, CONFERENCIA_P16, CONFERENCIA_P18, CONFERENCIA_T1, CONFERENCIA_Q1, CONFERENCIA_T2,
                                                                                   CONFERENCIA_Q2, CONFERENCIA_E7, CONFERENCIA_E8, CONFERENCIA_E6,
                                                                                   CONFERENCIA_E6B, CONFERENCIA_GOL, CONFERENCIA_E6E, CONFERENCIA_E5D]
    # cada camada bate com as colunas de registro da tabela de origem (o antes e o depois de cada correção)
    origem = pl.read_parquet(ORIGEM)
    for camada, antes in (("correcao_v17", "me_documental_antes_v17"), ("correcao_bloco8", "me_documental_antes_bloco8"),
                          ("correcao_auditoria", "me_documental_antes_auditoria")):
        r = reg.filter(pl.col("camada") == camada).with_columns(pl.col("antes", "depois").cast(pl.Float64))
        j = r.join(origem.filter(pl.col("finalidade") == "mensal").filter(pl.col(camada).is_not_null()), on=["company_id", "ano_mes"], how="full")
        assert j.height == r.height and j["company_id"].null_count() == 0
        assert not j.filter(cap._diferente(pl.col("antes"), pl.col(antes))).height, camada
    a = reg.filter(pl.col("camada") == "unica_A").with_columns(pl.col("antes", "depois").cast(pl.Float64))
    unica = pl.read_csv(GRAVADO / cap.SAIDA_CORRECOES).filter(pl.col("correcao_unica") == "A:erro_provado")
    j = a.join(unica, on=["company_id", "ano_mes"])
    assert j.height == 126 and not j.filter(cap._diferente(pl.col("depois"), pl.col("me_documental"))).height
    # v15.3: o antes é o me_documental mensal da v15, o depois o da v15.3 e o da tabela de 03/12 (nenhuma camada posterior mexeu nesses meses)
    v = reg.filter(pl.col("camada") == "correcao_v15_3").with_columns(pl.col("antes", "depois").cast(pl.Float64))
    for caminho, coluna in ((V15, "antes"), (V15_3, "depois"), (GRAVADO / cap.SAIDA_TABELA, "depois")):
        m = pl.read_parquet(caminho).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
        j = v.join(m, on=["company_id", "ano_mes"], how="left")
        assert j.height == 127 and not j.filter(pl.col("me_documental").is_null() | (pl.col(coluna) != pl.col("me_documental"))).height, caminho
    assert reg.filter(pl.col("camada") != "correcao_v15_3").join(v, on=["company_id", "ano_mes"], how="semi").height == 0
    assert v.filter(pl.col("company_id") == "BR_CVM_025259")["documento"].unique().to_list() == [
        "FRE 104942 (C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_2020.zip)"]
    assert v.filter(pl.col("company_id") == "BR_CVM_027707")["sha256"].str.count_matches(r"\|").to_list() == [1] * 6  # o documento do mês e o da volta
    # fonte com sha256 diferente do registrado para
    fontes = json.loads((REGRAS / cap.ERRO_PROVADO_FONTES).read_text("utf8"))
    fontes["camadas"][0]["correcoes"]["sha256"] = "0" * 64
    (tmp_path / "f.json").write_text(json.dumps(fontes), encoding="utf8")
    with pytest.raises(SystemExit, match="sha256 diferente do registrado"):
        cap.montar_erro_provado(ROOT, tmp_path / "f.json")


def test_complemento_e_substituicao_do_registro_so_valem_com_atestado(tmp_path):
    fontes = json.loads((REGRAS / cap.ERRO_PROVADO_FONTES).read_text("utf8"))
    bloco8 = next(c for c in fontes["camadas"] if c["camada"] == "correcao_bloco8")
    v15_3 = next(c for c in fontes["camadas"] if c["camada"] == "correcao_v15_3")
    casos = [(bloco8["complementos"][0], "sha256", "c" * 64, "não está em"), (bloco8["complementos"][0], "documento", "999", "muda o documento"),
             (v15_3, "substituicoes", [], "sem substituição"), (v15_3["substituicoes"][0], "documento", "999999", "não está em"),
             (v15_3["substituicoes"][0], "atestado_em", "versionado/audits/escala_v15_3_documentos_20261207/LEIA_ME.md", "pede um atestado .csv")]
    for alvo, chave, valor, erro in casos:
        antigo, alvo[chave] = alvo[chave], valor
        (tmp_path / "f.json").write_text(json.dumps(fontes), encoding="utf8")
        with pytest.raises(SystemExit, match=erro):
            cap.montar_erro_provado(ROOT, tmp_path / "f.json")
        alvo[chave] = antigo


def test_substituicao_com_atestado_csv_exige_documento_zip_e_sha256_numa_linha(tmp_path):
    # a Enjoei (FRE 105300 sem quantidade) é provada pelo FRE 104942, com a linha que levantar_104942.py gravou no PC em 07/12/2026
    fontes = json.loads((REGRAS / cap.ERRO_PROVADO_FONTES).read_text("utf8"))
    s = next(c for c in fontes["camadas"] if c["camada"] == "correcao_v15_3")["substituicoes"][0]
    assert "pendente" not in s and s["atestado_em"] == "data/audits/enjoei_fre_104942_20261207/documento.csv"
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    assert not reg["motivo"].str.contains("Conferência pendente").any()
    enjoei = reg.filter((pl.col("company_id") == "BR_CVM_025259") & (pl.col("camada") == "correcao_v15_3"))  # a P14 encadeia outra camada
    assert enjoei["sha256"].unique().to_list() == ["17d2d911201f64dc8ff501104ce8fe343cd4ab3bdb41ea03eb6bfc2c4f6b80ab"]
    # o atestado .csv: a linha que levantar_104942.py grava (formato de documentos.csv)
    docs = pl.read_csv(ROOT / "versionado/audits/escala_v15_3_documentos_20261207/documentos.csv", infer_schema_length=0)
    linha = docs.filter(pl.col("id_doc") == "105300").with_columns(
        pl.lit("104942").alias("id_doc"), pl.lit("16").alias("versao"), pl.lit("197855783.0").alias("qt_on"), pl.lit(s["zip"]).alias("zip"),
        pl.lit("17d2d911201f64dc8ff501104ce8fe343cd4ab3bdb41ea03eb6bfc2c4f6b80ab").alias("zip_sha256"), pl.lit("encontrado").alias("situacao"),
        pl.lit("").alias("causa"))
    s["atestado_em"] = (tmp_path / "documento.csv").as_posix()
    (tmp_path / "f.json").write_text(json.dumps(fontes), encoding="utf8")
    linha.write_csv(tmp_path / "documento.csv")
    novo = cap.montar_erro_provado(ROOT, tmp_path / "f.json").filter(pl.col("company_id") == "BR_CVM_025259")
    assert novo.height == 6 and not novo["motivo"].str.contains("Conferência pendente").any()
    assert novo["sha256"].unique().to_list() == ["17d2d911201f64dc8ff501104ce8fe343cd4ab3bdb41ea03eb6bfc2c4f6b80ab"]
    for coluna, valor, erro in (("zip_sha256", "0" * 64, "zip_sha256"), ("zip", "outro.zip", "zip"), ("qt_on", "197855.0", "qt_on"),
                                ("situacao", "encontrado_sem_quantidade", "situacao"), ("id_doc", "999", "numa linha só")):
        linha.with_columns(pl.lit(valor).alias(coluna)).write_csv(tmp_path / "documento.csv")
        with pytest.raises(SystemExit, match=erro):
            cap.montar_erro_provado(ROOT, tmp_path / "f.json")
    # atestado .csv e pendente juntos não valem
    linha.write_csv(tmp_path / "documento.csv")
    s["pendente"] = "x"
    (tmp_path / "f.json").write_text(json.dumps(fontes), encoding="utf8")
    with pytest.raises(SystemExit, match="ao mesmo tempo"):
        cap.montar_erro_provado(ROOT, tmp_path / "f.json")


def test_sha256_dados_de_insumo_que_nao_se_normaliza_fica_null_com_causa(tmp_path):
    # um insumo parquet válido sem created_by (outra ferramenta) não para a execução: o campo é informativo; a tabela de saída continua parando
    import pyarrow as pa
    import pyarrow.parquet as pq_
    pq_.write_table(pa.table({"x": [1]}), tmp_path / "a.parquet")
    assert cap._sha256_dados_insumo(tmp_path / "a.parquet")["sha256_dados"]
    cb = pq.read_metadata(tmp_path / "a.parquet").created_by
    t = pa.table({"x": [1]})
    pq_.write_table(t.replace_schema_metadata({"nota": cb}), tmp_path / "b.parquet")  # o texto do created_by repetido nos metadados
    fora = cap._sha256_dados_insumo(tmp_path / "b.parquet")
    assert pl.read_parquet(tmp_path / "b.parquet").height == 1 and fora["sha256_dados"] is None and "created_by" in fora["sha256_dados_causa"]


def test_as_linhas_da_curadoria_do_mes_novo_tem_documento_sha256_e_valor():
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    cur = reg.filter(pl.col("camada") == CURADORIA_MES_NOVO)
    assert cur.height == 6 and reg.height == 1061  # + 36 da E5d (posição superada em 6 documentos de tesouraria, 14/12/2026); + 17 da GOL (13 do desdobro de 2015 e 4 de 2025-07 a 2025-10) e 1 da Bombril 2020-04 (E6d, 14/12/2026); + 17 da E6b (entrega das ações novas, 14/12/2026); + 87 da E6 e − 1 da CVC 2021-08 (regra da entrega, 13/12/2026); + 74 da E8 (São José e Veste, 13/12/2026); + 1 da Kroton 2012-09 (E7, 13/12/2026); + 6 da Renova, 4 da regra A e 4 da 008605 (conferência Q1, 11/12/2026); + 227 da tesouraria (T2); + 128 do caso inverso (Q2, 12/12/2026)
    assert sorted(cur.select("company_id", "ano_mes").rows()) == [
        ("BR_CVM_016101", "2026-10"), ("BR_CVM_020478", "2026-11"), ("BR_CVM_023574", "2026-10"), ("BR_CVM_023574", "2026-11"),
        ("BR_CVM_025534", "2026-10"), ("BR_CVM_027650", "2026-11")]
    assert set(cur["ano_mes"]) == {"2026-10", "2026-11"}
    assert cur["sha256"].str.contains(r"^[0-9a-f]{64}$").all() and cur["documento"].str.strip_chars().str.len_chars().min() > 0
    assert cur["motivo"].str.strip_chars().str.len_chars().min() > 0
    assert (cur["depois"].cast(pl.Float64) > 0).all() and cur["antes"].cast(pl.Float64).is_not_null().all()
    cap.validar_erro_provado(cur)
    # as mesmas linhas da revisão, byte a byte com erro_provado_curadoria.csv da auditoria
    fonte = pl.read_csv(CURADORIA_PASTA / "erro_provado_curadoria.csv", infer_schema_length=0)
    assert fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() == cur.write_csv()


def test_o_registro_recusa_valor_sem_documento():
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    cap.validar_erro_provado(reg)
    com_valor = reg.filter(pl.col("depois").is_not_null()).head(1)
    with pytest.raises(SystemExit, match="sha256 ausente"):
        cap.validar_erro_provado(com_valor.with_columns(pl.lit(None, pl.String).alias("sha256")))
    with pytest.raises(SystemExit, match="sem documento"):
        cap.validar_erro_provado(com_valor.with_columns(pl.lit(" ").alias("documento")))
    with pytest.raises(SystemExit, match="repetida"):
        cap.validar_erro_provado(pl.concat([com_valor, com_valor]))
    # sha256 sempre (decisão "Exigir sempre", 07/12/2026), também quando o depois é vazio (a linha vira NA com causa); + 5 da Fiação São José 2011-04 a 08 (E8)
    sem_valor = reg.filter(pl.col("depois").is_null())
    assert sem_valor.height == 8 and sem_valor["sha256"].null_count() == 0 and reg["sha256"].null_count() == 0
    with pytest.raises(SystemExit, match="sha256 ausente"):
        cap.validar_erro_provado(sem_valor.head(1).with_columns(pl.lit(None, pl.String).alias("sha256")))
    # a Brisanet de 2024-12, que o Bloco 8 anulou citando o ITR 143189: o zip e o sha256 conferidos no PC em 07/12/2026
    b = reg.filter((pl.col("company_id") == "BR_CVM_027693") & (pl.col("ano_mes") == "2024-12")).row(0, named=True)
    assert b["sha256"] == "c2fb52cb213cf5fc09e75a47aec60fffe027e0e49ad630744861907842237189" and b["documento"].startswith("143189 (")


def test_estruturais_exigem_documento_sha256_e_motivo():
    est = cap.ler_estruturais(REGRAS)
    assert [e["company_id"] for e in est["regras"]] == [f"BR_CVM_{c}" for c in ("014664", "019569", "008672", "017892", "020257", "021490", "022551", "024112", "025208")]
    assert [e["company_id"] for e in est["pendentes"]] == ["BR_CVM_021148"]
    with pytest.raises(SystemExit, match="sem documento, sha256 ou motivo"):
        cap.validar_estruturais(est | {"regras": [SCHULZ | {"sha256": "x"}]})
    with pytest.raises(SystemExit, match="mais de uma entrada"):
        cap.validar_estruturais({"regras": [SCHULZ, SCHULZ], "pendentes": []})
    with pytest.raises(SystemExit, match="fora dos tipos"):
        cap.validar_estruturais({"regras": [SCHULZ | {"regra": {"tipo": "outro"}}], "pendentes": []})


# --- mês novo de ponta a ponta, com a tabela vigente de 03/12 ------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def regras_copiadas(tmp_path_factory):
    """A pasta de regras com o registro só nas camadas copiadas (as que a origem de 03/12 já reflete); ver _regras_ate."""
    return _regras_ate(tmp_path_factory.mktemp("regras_copiadas"), CAMADAS_COPIADAS)


@pytest.fixture
def sem_controle_tesouraria():
    """Para os testes do mês novo que medem outra coisa sobre a origem real: o controle pararia em sete documentos ainda não lidos (o 160730 da 027910 entre eles)."""
    with _sem_controle_tesouraria():
        yield


@pytest.fixture(scope="module")
def mes_novo(tmp_path_factory, regras_copiadas):
    pasta = tmp_path_factory.mktemp("mes_novo")
    # a linha-base nova: a origem de 03/12 com 2026-10 completo (o preço passa a ser do último pregão)
    nova = pl.read_parquet(ORIGEM).with_columns(pl.when(pl.col("ano_mes") == "2026-10").then(pl.lit(date(2026, 10, 30))).otherwise(pl.col("d")).alias("d"))
    nova.write_parquet(pasta / "nova.parquet")
    with _sem_controle_tesouraria():  # sem as conferências T1 e T2 o controle pararia (o 160730 da 027910 entre eles) (teste próprio abaixo)
        manifest = cap.executar("mn", pasta / "nova.parquet", regras_copiadas, None, pasta / "saida", anterior=VIGENTE, meses_cobertura=["2026-10"],
                                raiz=ROOT, sem_teste_c=True)
    return pasta, manifest


def test_mes_novo_para_na_tesouraria_suspeita_que_o_vizinho_da_mesma_grandeza_escondia(tmp_path, regras_copiadas):
    # auditoria de 08/12/2026, achado 4: o 160730 da 027910 vem depois do 157669, também suspeito; contra o vizinho mais próximo ele passava
    # as conferências T1 e T2 (11-12/2026) leram esses documentos; sem a lista de tesouraria_conferida, o controle volta a parar neles
    regras = tmp_path / "regras"
    shutil.copytree(regras_copiadas, regras)
    conf = json.loads((regras / "conferidos.json").read_text("utf8"))
    conf.pop(cap.TESOURARIA_CONFERIDA)
    (regras / "conferidos.json").write_text(json.dumps(conf, ensure_ascii=False), encoding="utf8")
    with pytest.raises(SystemExit, match=r"tesouraria em escala trocada"):
        cap.executar("x", ORIGEM, regras, None, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT, sem_teste_c=True)
    lista = pl.read_csv(tmp_path / "s.tesouraria_escala_suspeita.csv", infer_schema_length=0)
    assert ("BR_CVM_027910", "160730") in set(lista.select("company_id", "documento").iter_rows())
    assert not (tmp_path / "s").exists()


def test_mes_novo_congela_ate_2026_09_e_troca_2026_10(mes_novo, regras_copiadas, sem_controle_tesouraria):
    pasta, manifest = mes_novo
    assert manifest["modo"] == "mes_novo" and manifest["ultimo_mes_congelado"] == "2026-09" and manifest["ultimo_mes_congelado_derivado"]
    assert manifest["novas"] == 280 and manifest["meses_incompletos_na_saida"] == []
    # as 355 linhas do registro nos meses congelados batem com a tabela vigente (a última camada de cada companhia e mês)
    assert manifest["erro_provado_congelado_nao_aplicado"] == 0 and manifest["retiradas_sem_linha_nova"] == 0
    vig = pl.read_parquet(VIGENTE)
    out = pl.read_parquet(pasta / "saida" / cap.SAIDA_TABELA)
    assert out.filter(pl.col("ano_mes") <= "2026-09").select(vig.columns).equals(vig.filter(pl.col("ano_mes") <= "2026-09"), null_equal=True)
    dif = pl.read_csv(pasta / "saida" / cap.SAIDA_DIFERENCAS)
    assert manifest["diferencas_por_tipo"] == {"substituida_mes_incompleto": 280, "valor_diferente": 102}
    # toda diferença no passado é linha que uma camada corrigiu (a linha-base nova, aqui, já traz v17, Bloco 8 e auditoria)
    passado = dif.filter(pl.col("tipo") == "valor_diferente")
    assert passado["correcoes_vigentes"].null_count() == 0 and not passado["aplicado"].any()
    c = pl.read_csv(pasta / "saida" / cap.SAIDA_CORRECOES_MES_NOVO)
    assert c.select("company_id", "correcao", "mudanca").rows() == [("BR_CVM_014664", "estrutural:classe_a_somar", "valor_para_valor"),
                                                                     ("BR_CVM_021148", "estrutural:NA:pendente_triagem", "valor_para_vazio")]
    s = out.filter((pl.col("company_id") == "BR_CVM_014664") & (pl.col("ano_mes") == "2026-10")).row(0, named=True)
    assert abs(s["me_documental"] - (s["me_documental_antes_mes_novo"] + s["classe_pn_fora_do_conjunto"] * s["p_PN"])) < 1e-3
    assert (pasta / "saida" / cap.SAIDA_LOG).read_text("utf8").splitlines()[1:] == [
        "BR_CVM_014664,2026-10,mes_novo:estrutural:classe_a_somar,valor_valor", "BR_CVM_021148,2026-10,mes_novo:estrutural:NA:pendente_triagem,valor_na"]
    assert manifest["regras"]["erro_provado.csv"]["sha256"] == compute_file_sha256(regras_copiadas / cap.ERRO_PROVADO)
    again = cap.executar("mn", pasta / "nova.parquet", regras_copiadas, None, pasta / "saida", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT, sem_teste_c=True)
    assert again["ja_gravado"]
    assert manifest["erro_provado_ainda_nao_aplicavel"]["ultimo_mes_da_base"] == "2026-10"
    assert manifest["erro_provado_ainda_nao_aplicavel"]["linhas"] == 0


def test_as_linhas_de_2026_11_da_curadoria_ainda_nao_se_aplicam_a_base_que_termina_em_2026_10(tmp_path, mes_novo, sem_controle_tesouraria):
    # o registro com as camadas copiadas e as linhas de 2026-11 da curadoria (as de 2026-10 trazem o antes da rodada real, que não está aqui)
    pasta, _ = mes_novo
    regras = _regras_ate(tmp_path / "regras", (*CAMADAS_COPIADAS, CURADORIA_MES_NOVO))
    reg = pl.read_csv(regras / cap.ERRO_PROVADO, infer_schema_length=0)
    reg = reg.filter((pl.col("camada") != CURADORIA_MES_NOVO) | (pl.col("ano_mes") == "2026-11"))
    (regras / cap.ERRO_PROVADO).write_text(reg.write_csv(), encoding="utf8", newline="")
    datas = pl.read_csv(regras / cap.ERRO_PROVADO_DATAS, infer_schema_length=0)
    datas = datas.join(reg.select("company_id", "ano_mes", "camada"), on=["company_id", "ano_mes", "camada"], how="semi")
    (regras / cap.ERRO_PROVADO_DATAS).write_text(datas.write_csv(), encoding="utf8", newline="")
    m = cap.executar("mn", pasta / "nova.parquet", regras, None, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT,
                     sem_teste_c=True)
    assert m["erro_provado_ainda_nao_aplicavel"]["linhas"] == 3 and m["erro_provado_ainda_nao_aplicavel"]["lista"] == [
        ["BR_CVM_020478", "2026-11", CURADORIA_MES_NOVO], ["BR_CVM_023574", "2026-11", CURADORIA_MES_NOVO], ["BR_CVM_027650", "2026-11", CURADORIA_MES_NOVO]]
    assert m["correcoes_por_tipo_e_mudanca"] == {"estrutural:NA:pendente_triagem|valor_para_vazio": 1, "estrutural:classe_a_somar|valor_para_valor": 1}



def test_duas_execucoes_em_cadeia_preservam_o_passado_e_as_colunas_do_mes_novo(tmp_path, mes_novo, regras_copiadas, sem_controle_tesouraria):
    # a saída de 2026-10 vira a vigente de um 2026-11 fabricado (as linhas de 2026-10 copiadas, com o preço do último pregão de novembro)
    pasta, _ = mes_novo
    nova = pl.read_parquet(pasta / "nova.parquet")
    nov = nova.filter(pl.col("ano_mes") == "2026-10").with_columns(pl.lit("2026-11").alias("ano_mes"), pl.lit(date(2026, 11, 30)).alias("d"),
                                                                     pl.lit(date(2026, 11, 30)).alias("a"))
    pl.concat([nova, nov]).write_parquet(tmp_path / "nova2.parquet")
    vig1 = pasta / "saida" / cap.SAIDA_TABELA
    m = cap.executar("mn2", tmp_path / "nova2.parquet", regras_copiadas, None, tmp_path / "saida2", anterior=vig1, meses_cobertura=["2026-11"], raiz=ROOT,
                     sem_teste_c=True)
    assert m["ultimo_mes_congelado"] == "2026-10" and m["novas"] == 280 and m["diferencas_por_tipo"].get("substituida_mes_incompleto", 0) == 0
    um, dois = pl.read_parquet(vig1), pl.read_parquet(tmp_path / "saida2" / cap.SAIDA_TABELA)
    assert dois.filter(pl.col("ano_mes") <= "2026-10").select(um.columns).equals(um, null_equal=True)  # o passado, com as colunas _mes_novo, idêntico
    c = pl.read_csv(tmp_path / "saida2" / cap.SAIDA_CORRECOES_MES_NOVO)
    assert c.select("company_id", "ano_mes", "correcao").rows() == [("BR_CVM_014664", "2026-11", "estrutural:classe_a_somar"),
                                                                     ("BR_CVM_021148", "2026-11", "estrutural:NA:pendente_triagem")]
    logs = json.loads((tmp_path / "saida2" / "logs_marca.json").read_text("utf8"))["logs"]
    assert logs[-2].endswith("saida/" + cap.SAIDA_LOG) and logs[-1].endswith("saida2/" + cap.SAIDA_LOG)


def test_congelar_antes_do_ultimo_mes_completo_para_se_perderia_correcao(tmp_path, mes_novo, regras_copiadas):
    pasta, _ = mes_novo
    with pytest.raises(SystemExit, match="perderia as decisões"):
        cap.executar("x", pasta / "nova.parquet", regras_copiadas, None, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT,
                     sem_teste_c=True, ultimo_mes_congelado="2025-03")  # 2025-06 e 2025-12 têm correcao_unica
    assert not (tmp_path / "s").exists()


def test_mes_novo_para_se_o_mes_da_formacao_nao_e_completo(tmp_path, regras_copiadas):
    # a origem de 03/12 como linha-base nova: o 2026-10 tem o preço de 01/10 (rodada no meio do mês)
    with _sem_controle_tesouraria(), pytest.raises(SystemExit, match="não é mês completo na tabela de saída"):
        cap.executar("x", ORIGEM, regras_copiadas, None, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT, sem_teste_c=True)
    assert not (tmp_path / "s").exists() and not (tmp_path / "s.parcial").exists()


def test_mes_novo_recusa_insumo_da_reproducao_e_congelado_incompleto(tmp_path, regras_copiadas):
    with pytest.raises(SystemExit, match="esperado não se aplica"):
        cap.executar("x", ORIGEM, REGRAS, ESPERADO, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT, sem_teste_c=True)
    with pytest.raises(SystemExit, match="posterior ao último mês completo"):
        cap.executar("x", ORIGEM, regras_copiadas, None, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT, sem_teste_c=True,
                     ultimo_mes_congelado="2026-10")
    with pytest.raises(SystemExit, match="só vale com a tabela vigente"):
        cap.executar("x", ORIGEM, REGRAS, ESPERADO, tmp_path / "s", meses_cobertura=["2026-10"], raiz=ROOT, ultimo_mes_congelado="2026-09")
    assert not (tmp_path / "s").exists()


def test_o_subcomando_liga_o_mes_novo_com_anterior(tmp_path):
    with pytest.raises(SystemExit, match="capitalizacao pede --esperado"):
        update.run(_args(esperado=None, saida=tmp_path / "s", mes_cobertura=["2026-10"]))
    with pytest.raises(SystemExit, match="esperado não se aplica"):
        update.run(_args(anterior=str(VIGENTE), saida=tmp_path / "s", mes_cobertura=["2026-10"]))
    with pytest.raises(SystemExit, match="--ultimo-mes-congelado só vale em capitalizacao"):
        update.run(_args(acao="comparar", ultimo_mes_congelado="2026-09"))
    from marketdata.fundamentals.command import update_arguments

    parser = argparse.ArgumentParser()
    update_arguments(parser)
    a = parser.parse_args(["capitalizacao", "r", "--base-capitalizacao", "b.parquet", "--anterior", "v.parquet", "--regras", "p", "--saida", "s",
                           "--mes-cobertura", "2026-11", "--ultimo-mes-congelado", "2026-10"])
    assert a.anterior == "v.parquet" and a.ultimo_mes_congelado == "2026-10" and a.esperado is None


# --- fontes de C para meses novos (etapa 5: D7 e D8) ---------------------------------------------------------------------------------------------

INDICE_FRE = "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;CATEG_DOC;ID_DOC;DT_RECEB;LINK_DOC"
CAPITAL_FRE = "CNPJ_Companhia;Data_Referencia;Versao;ID_Documento;Nome_Companhia;Tipo_Capital;Data_Autorizacao_Aprovacao;Valor_Capital;Prazo_Integralizacao"


def _zip_fre(pasta: Path, ano: int, docs, sem_capital=False) -> Path:
    """Um pacote do FRE de ano, no formato dos dados abertos (latin1, ;): docs é [(id_doc, cd_cvm, entrega, [(tipo, aprovacao, valor)])]."""
    import zipfile

    indice = [INDICE_FRE] + [f"00;{ano}-01-01;1;Cia;{cd};FRE;{i};{entrega};x" for i, cd, entrega, _ in docs]
    capital = [CAPITAL_FRE] + [f"00;{ano}-01-01;1;{i};Cia;{t};{ap};{v};" for i, _, _, qs in docs for t, ap, v in qs]
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f"fre_cia_aberta_{ano}.zip"
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr(f"fre_cia_aberta_{ano}.csv", "\r\n".join(indice).encode("latin1"))
        if not sem_capital:
            z.writestr(f"fre_cia_aberta_capital_social_{ano}.csv", "\r\n".join(capital).encode("latin1"))
    return caminho


def test_capital_conhecido_so_le_o_ultimo_documento_entregue_ate_a(tmp_path):
    integ, aut = "Capital Integralizado", "Capital Autorizado"
    z21 = _zip_fre(tmp_path, 2021, [(100, "1", "2021-05-10", [(integ, "2021-04-01", 1000), (aut, "2021-04-01", 9999), (integ, "2030-01-01", 5000)])])
    z22 = _zip_fre(tmp_path, 2022, [(200, "1", "2022-06-01", [(integ, "2022-01-01", 2000), (integ, "2022-03-01", 1500)]),
                                     (400, "2", "2022-07-01", [(integ, "2022-01-01", 40)]), (1000, "2", "2022-07-01", [(integ, "2022-01-01", 70)])])
    z24 = _zip_fre(tmp_path, 2024, [(300, "1", "2025-01-10", [(integ, "", 3000)]), (301, "1", "2024-11-30", [(integ, "2024-11-01", 0)])])
    ate = pl.DataFrame({"company_id": ["BR_CVM_000001"] * 6 + ["BR_CVM_000002"],
                        "a": [date(2021, 5, 9), date(2021, 5, 10), date(2022, 5, 31), date(2022, 6, 1), date(2024, 12, 31), date(2025, 1, 31),
                              date(2022, 7, 31)]})
    out = cap.capital_conhecido([z21, z22, z24], ate)
    assert out.select("company_id", "a").equals(ate)  # a ordem de ate fica
    # antes da entrega, nada; o autorizado e a aprovação depois da entrega ficam fora; vale a aprovação mais recente do documento (1500, não 2000);
    # o documento de 2024 entregue em 2025 não vale em 2024-12-31 (sem informação do futuro), e o de valor zero não entra
    assert out["capital"].to_list() == [None, 1000.0, 1000.0, 1500.0, 1500.0, 3000.0, 70.0]  # empate de entrega: o maior ID_DOC (1000, não 400)
    assert out["doc_capital"].to_list()[1:4] == ["100", "100", "200"] and out["sha256_fre"][1] == compute_file_sha256(z21)
    # uma data só vale para todas as companhias
    assert dict(cap.capital_conhecido([z21, z22], date(2022, 6, 30)).select("company_id", "capital").iter_rows()) == {"BR_CVM_000001": 1500.0,
                                                                                                                   "BR_CVM_000002": None}
    with pytest.raises(SystemExit, match="sem fre_cia_aberta_capital_social_2023.csv"):
        cap.ler_capital_fre([_zip_fre(tmp_path / "ruim", 2023, [], sem_capital=True)])


def _painel(pasta: Path, linhas) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(linhas, schema={"company_id": pl.String, "knowledge_date": pl.String, "reference_date": pl.String, "equity_total": pl.Float64},
                 orient="row").write_parquet(pasta / "painel_fundamentos.parquet")
    return pasta / "painel_fundamentos.parquet"


def test_patrimonio_conhecido_usa_a_data_de_conhecimento_e_nunca_a_celula_conhecida_depois(tmp_path, monkeypatch):
    painel = _painel(tmp_path, [("X", "2020-03-10", "2019-12-31", 100.0), ("X", "2020-05-10", "2019-09-30", 70.0), ("X", "2020-05-10", "2020-03-31", -5.0),
                                ("X", "2020-08-14", "2020-06-30", None)])
    ate = pl.DataFrame({"company_id": ["X"] * 4, "a": [date(2020, 3, 9), date(2020, 3, 10), date(2020, 6, 30), date(2020, 9, 30)]})
    out = cap.patrimonio_conhecido(painel, ate)
    # nada antes da primeira data; empate de conhecimento: a referência mais recente; PL negativo volta como é; célula vazia não conta
    assert out["equity_total"].to_list() == [None, 100.0, -5.0, -5.0]
    # um release (pasta com release.json) pela camada de leitura: a célula que ela só conhece depois da linha (conhecimento_celulas) não vale antes
    pl.DataFrame({"company_id": ["X"], "reference_date": ["2020-03-31"], "variable": ["equity_total"], "known_from": ["2020-08-01"]}).write_parquet(
        tmp_path / "conhecimento.parquet")
    from marketdata.fundamentals.release import ANCHORS

    arquivos = {k: (tmp_path / "ausente").as_posix() for k in ANCHORS["v17"]} | {"panel": painel.as_posix(), "knowledge": (tmp_path / "conhecimento.parquet").as_posix()}
    (tmp_path / "release.json").write_text(json.dumps({"nome": "teste_pl", "files": arquivos}), encoding="utf8")
    monkeypatch.setenv("MARKETDATA_ROOT", str(tmp_path))
    out = cap.patrimonio_conhecido(tmp_path, ate.with_columns(pl.Series("a", [date(2020, 3, 10), date(2020, 6, 30), date(2020, 7, 31), date(2020, 8, 1)])))
    assert out["equity_total"].to_list() == [100.0, 70.0, 70.0, -5.0]  # até 01/08 vale a linha de 2019-09-30, conhecida no mesmo dia
    assert out["reference_date"].to_list()[1:] == [date(2019, 9, 30), date(2019, 9, 30), date(2020, 3, 31)]


@pytest.mark.skipif(not (ROOT / "versionado/exports/v17_20261030/painel_fundamentos.parquet").is_file(), reason="sem o painel da v17")
def test_patrimonio_conhecido_na_v17_respeita_as_celulas_conhecidas_depois():
    # BR_CVM_003190: o PL de 2012-09-30 e de 2012-12-31 só é conhecido em 21/11/2014 (conhecimento_celulas_v17); a linha diz 21/12/2012 e 30/04/2013
    ate = pl.DataFrame({"company_id": ["BR_CVM_003190"] * 3, "a": [date(2013, 1, 31), date(2013, 5, 31), date(2014, 12, 31)]})
    out = cap.patrimonio_conhecido("v17", ate)
    assert out["reference_date"].to_list()[:2] == [date(2012, 6, 30), date(2012, 6, 30)]
    assert out["reference_date"][2] == date(2014, 9, 30) and (out["conhecido_em"] <= out["a"]).all()


class _Resposta:
    def __init__(self, success, status_code=None, error_message=None):
        self.success, self.status_code, self.error_message = success, status_code, error_message


def _http_fre(monkeypatch, pacotes: dict, pedidos: list):
    """O httpx de marketdata.sources.base com um transporte simulado: nenhum acesso à rede. pacotes: {ano: bytes do ZIP}; outro ano, 404."""
    import httpx

    from marketdata.sources import base

    def responder(request):
        pedidos.append(str(request.url))
        ano = int(cap.FRE_ZIP.search(request.url.path).group(1))
        return httpx.Response(200, content=pacotes[ano]) if ano in pacotes else httpx.Response(404)

    real = httpx.Client
    monkeypatch.setattr(base.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(responder), **kw))
    return base.BaseDownloader(retries=1)


def test_baixar_fre_grava_a_safra_com_sha256_e_aceita_so_o_ano_corrente_ausente(tmp_path, monkeypatch):
    fontes = tmp_path / "fontes"
    pacotes = {a: _zip_fre(fontes, a, [(a, "1", f"{a}-05-10", [("Capital Integralizado", f"{a}-04-01", a)])]).read_bytes() for a in (2024, 2025)}
    pedidos = []
    dl = _http_fre(monkeypatch, pacotes, pedidos)
    reg = cap.baixar_fre([2024, 2025, 2026], tmp_path / "fre", downloader=dl, hoje=date(2026, 1, 15))
    assert pedidos == [cap.FRE_URL.format(ano=a) for a in (2024, 2025, 2026)]
    assert reg["anos"]["2026"]["status"] == "ausente_404" and reg["baixado_em"] == "2026-01-15"
    assert reg["anos"]["2025"]["sha256"] == compute_file_sha256(tmp_path / "fre" / "fre_cia_aberta_2025.zip")
    assert json.loads((tmp_path / "fre" / cap.FRE_REGISTRO).read_text("utf8")) == reg and not (tmp_path / "fre.parcial").exists()
    cap_lido = cap.capital_conhecido(tmp_path / "fre", date(2025, 12, 31))
    assert cap_lido["capital"].to_list() == [2025.0]
    with pytest.raises(SystemExit, match="existe"):
        cap.baixar_fre([2024], tmp_path / "fre", downloader=dl, hoje=date(2026, 1, 15))
    # um ano passado sem pacote para, e a pasta parcial fica para conferência
    with pytest.raises(SystemExit, match="FRE 2023"):
        cap.baixar_fre([2023, 2024], tmp_path / "fre2", downloader=dl, hoje=date(2026, 1, 15))
    assert (tmp_path / "fre2.parcial").is_dir() and not (tmp_path / "fre2").exists()
    # um pacote sem o quadro de capital é recusado
    pacotes[2022] = _zip_fre(fontes / "ruim", 2022, [], sem_capital=True).read_bytes()
    with pytest.raises(SystemExit, match="FRE 2022"):
        cap.baixar_fre([2022], tmp_path / "fre3", downloader=dl, hoje=date(2026, 1, 15))
    # o sha256 do registro é conferido na leitura
    (tmp_path / "fre" / "fre_cia_aberta_2024.zip").write_bytes(pacotes[2025])
    with pytest.raises(SystemExit, match="sha256 diferente"):
        cap.ler_capital_fre(tmp_path / "fre")
    with pytest.raises(SystemExit, match="anos de 2010"):
        cap.baixar_fre([2009], tmp_path / "fre4", downloader=dl, hoje=date(2026, 1, 15))


def _novas_c(*linhas):
    return pl.DataFrame([{"company_id": c, "ano_mes": "2026-11", "finalidade": "mensal", "a": date(2026, 11, 30), "me_documental": me} for c, me in linhas])


def test_parte_c_do_mes_novo_so_com_as_duas_razoes_acima_do_limite_e_patrimonio_positivo():
    regras, conferidos = _regras()
    capital = pl.DataFrame([(c, date(2026, 5, 1), "9", None, 100.0, "fre_cia_aberta_2026.zip", "ab") for c in ("A", "B", "C", "D", "E")],
                           schema=cap.CAPITAL_SCHEMA, orient="row")
    patrimonio = pl.DataFrame([(c, date(2026, 8, 10), date(2026, 6, 30), e, date(2026, 8, 10)) for c, e in (("A", 100.0), ("B", 1e9), ("C", -100.0),
                                                                                                               ("E", 100.0), ("F", 100.0))],
                              schema=cap.PATRIMONIO_SCHEMA, orient="row")
    tabela = pl.concat([_novas_c(("A", 1e6), ("B", 1e6), ("C", 1e6), ("D", 1e6), ("E", 1e6), ("F", 1e6), ("G", None)),
                        _novas_c(("A", 1e9)).with_columns(pl.lit("2026-10").alias("ano_mes"))])  # mês congelado: fora
    conferidos = copy.deepcopy(conferidos)
    conferidos["fator_provado"] = [{"company_id": "E", "ano_mes": "2026-11", "documentos": [{"doc": "x"}], "motivo": "fator provado"}]
    fix, teste = cap.parte_c_mes_novo(tabela, "2026-10", capital, patrimonio, regras, conferidos)
    assert fix.select("company_id", "@correcao").rows() == [("A", "C:NA:escala_contradiz_capital")] and fix["@documento"][0].startswith("FRE 9 entregue 2026-05-01")
    assert dict(teste.select("company_id", "teste").iter_rows()) == {
        "A": "testada", "B": "testada", "C": "fora_do_alcance:patrimonio_nao_positivo", "D": "fora_do_alcance:sem_patrimonio", "E": "testada",
        "F": "fora_do_alcance:sem_capital", "G": "sem_valor"}
    assert cap.teste_c_contagens(teste)["testada|True"] == 1 and teste.filter(pl.col("company_id") == "E")["fator_provado"][0]


def _fre_pasta(pasta: Path, docs_2025, baixado_em="2026-11-05") -> Path:
    """Uma pasta como a de baixar_fre, de 2010 a 2026, com os documentos de docs_2025 no pacote de 2025."""
    anos = {}
    for ano in range(cap.FRE_ANO_INICIAL, 2027):
        z = _zip_fre(pasta, ano, docs_2025 if ano == 2025 else [])
        anos[str(ano)] = {"status": "ok", "arquivo": z.name, "sha256": compute_file_sha256(z)}
    (pasta / cap.FRE_REGISTRO).write_text(json.dumps({"fonte": cap.FRE_URL, "baixado_em": baixado_em, "anos": anos}), encoding="utf8")
    return pasta


def test_mes_novo_com_as_fontes_de_c_poe_na_a_escala_errada_e_lista_o_alcance(tmp_path, mes_novo, regras_copiadas, sem_controle_tesouraria):
    pasta_mn, _ = mes_novo
    integ = "Capital Integralizado"
    fre = _fre_pasta(tmp_path / "fre", [(1, "27570", "2025-05-10", [(integ, "2025-04-01", 100)]), (2, "13854", "2025-05-10", [(integ, "2025-04-01", 100)])])
    painel = _painel(tmp_path / "pl", [("BR_CVM_027570", "2026-08-10", "2026-06-30", 100.0), ("BR_CVM_013854", "2026-08-10", "2026-06-30", -100.0)])
    m = cap.executar("c", pasta_mn / "nova.parquet", regras_copiadas, None, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT,
                     fre_capital=fre, patrimonio=painel)
    t = m["teste_c"]
    assert t["limite"] == 1000 and t["por_teste_e_hit"] == {"fora_do_alcance:patrimonio_nao_positivo|False": 1, "fora_do_alcance:sem_capital|False": 276,
                                                              "sem_valor|False": 2, "testada|True": 1}  # sem valor: a Tenda (pendente, NA) e a 080152 (vazia na base)
    assert t["fontes"]["fre_capital"]["baixado_em"] == "2026-11-05" and t["fontes"]["patrimonio"]["conhecimento"] is None
    c = pl.read_csv(tmp_path / "s" / cap.SAIDA_CORRECOES_MES_NOVO)
    assert c.filter(pl.col("company_id") == "BR_CVM_027570").select("correcao", "mudanca").row(0) == ("C:NA:escala_contradiz_capital", "valor_para_vazio")
    assert pl.read_csv(tmp_path / "s" / cap.SAIDA_TESTE_C).height == 280
    assert "BR_CVM_027570,2026-10,mes_novo:C:NA:escala_contradiz_capital,valor_na" in (tmp_path / "s" / cap.SAIDA_LOG).read_text("utf8")
    # a parte C não passa por cima de uma linha que a estrutura já decidiu (a Schulz): para e vai à curadoria
    fre2 = _fre_pasta(tmp_path / "fre2", [(3, "14664", "2025-05-10", [(integ, "2025-04-01", 1)])])
    painel2 = _painel(tmp_path / "pl2", [("BR_CVM_014664", "2026-08-10", "2026-06-30", 1.0)])
    with pytest.raises(SystemExit, match="já decidiram"):
        cap.executar("c", pasta_mn / "nova.parquet", regras_copiadas, None, tmp_path / "s2", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT,
                     fre_capital=fre2, patrimonio=painel2)
    # travas das fontes: FRE baixado antes da última data, ano faltando, fontes pela metade
    with pytest.raises(SystemExit, match="baixe de novo"):
        cap.executar("c", pasta_mn / "nova.parquet", regras_copiadas, None, tmp_path / "s3", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT,
                     fre_capital=_fre_pasta(tmp_path / "fre3", [], baixado_em="2026-10-31"), patrimonio=painel)
    (fre / "fre_cia_aberta_2013.zip").unlink()
    reg = json.loads((fre / cap.FRE_REGISTRO).read_text("utf8"))
    reg["anos"]["2013"] = {"status": "ausente_404"}
    (fre / cap.FRE_REGISTRO).write_text(json.dumps(reg), encoding="utf8")
    with pytest.raises(SystemExit, match=r"sem o FRE dos anos \[2013\]"):
        cap.executar("c", pasta_mn / "nova.parquet", regras_copiadas, None, tmp_path / "s4", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT,
                     fre_capital=fre, patrimonio=painel)
    with pytest.raises(SystemExit, match="a parte C pede as duas fontes"):
        cap.executar("c", pasta_mn / "nova.parquet", regras_copiadas, None, tmp_path / "s5", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT, fre_capital=fre)
    with pytest.raises(SystemExit, match="a parte C pede as duas fontes"):
        cap.executar("c", pasta_mn / "nova.parquet", regras_copiadas, None, tmp_path / "s6", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT)
    with pytest.raises(SystemExit, match="só valem com a tabela vigente"):
        cap.executar("c", ORIGEM, REGRAS, ESPERADO, tmp_path / "s7", meses_cobertura=["2026-10"], raiz=ROOT, sem_teste_c=True)
    assert not any((tmp_path / f"s{i}").exists() for i in range(2, 8))



def test_em_janeiro_o_fre_do_ano_novo_pode_faltar_e_os_anteriores_nao(tmp_path):
    anos = {str(a): {"status": "ok", "arquivo": f"fre_cia_aberta_{a}.zip", "sha256": "x"} for a in range(cap.FRE_ANO_INICIAL, 2027)}
    anos["2027"] = {"status": "ausente_404"}
    (tmp_path / cap.FRE_REGISTRO).write_text(json.dumps({"baixado_em": "2027-02-02", "anos": anos}), encoding="utf8")
    assert cap.conferir_fre_cobre(tmp_path, date(2027, 1, 31))["anos"]["2027"]["status"] == "ausente_404"
    anos["2026"] = {"status": "ausente_404"}
    (tmp_path / cap.FRE_REGISTRO).write_text(json.dumps({"baixado_em": "2027-02-02", "anos": anos}), encoding="utf8")
    with pytest.raises(SystemExit, match=r"sem o FRE dos anos \[2026\]"):
        cap.conferir_fre_cobre(tmp_path, date(2027, 1, 31))


def test_baixar_fre_recusa_pasta_dentro_do_projeto():
    with pytest.raises(SystemExit, match="dentro do projeto"):
        cap.baixar_fre([2024], ROOT / "fre_nao_criar", downloader=object(), hoje=date(2026, 1, 15), raiz=ROOT)
    assert not (ROOT / "fre_nao_criar").exists()


def test_o_subcomando_fre_capital_e_as_flags_das_fontes_de_c(tmp_path):
    from marketdata.fundamentals.command import update_arguments

    parser = argparse.ArgumentParser()
    update_arguments(parser)
    a = parser.parse_args(["capitalizacao", "r", "--base-capitalizacao", "b.parquet", "--anterior", "v.parquet", "--regras", "p", "--saida", "s",
                           "--mes-cobertura", "2026-11", "--fre-capital", "f", "--patrimonio", "latest"])
    assert a.fre_capital == Path("f") and a.patrimonio == "latest" and a.sem_teste_c is None
    assert parser.parse_args(["fre-capital", "r", "--saida", "s"]).acao == "fre-capital"
    with pytest.raises(SystemExit, match="fre-capital pede --saida"):
        update.run(_args(acao="fre-capital", base_capitalizacao=None, regras=None, esperado=None))
    with pytest.raises(SystemExit, match="--regras não vale em fre-capital"):
        update.run(_args(acao="fre-capital", base_capitalizacao=None, esperado=None, saida=tmp_path / "f"))
    with pytest.raises(SystemExit, match="--sem-teste-c só vale em capitalizacao"):
        update.run(_args(acao="comparar", base_capitalizacao=None, regras=None, esperado=None, sem_teste_c=True))


# --- reprodução de casos_extremos.csv (no PC) ----------------------------------------------------------------------------------------------------

FRE_2010_2020 = ROOT / "data/audits/capital_2011_2019_20261129/fontes"
PAINEL_BLOCO8_3 = ROOT / "data/live/bloco8_3/painel_fundamentos.parquet"
EXTREMOS = ROOT / cap.INSUMOS_PADRAO["extremos"]
_FALTA_PC = [p for p in [*(FRE_2010_2020 / f"fre_cia_aberta_{a}.zip" for a in range(2010, 2021)), PAINEL_BLOCO8_3] if not p.is_file()]


def _medir_extremos(origem: pl.DataFrame, zips: list, painel) -> pl.DataFrame:
    """casos_extremos.csv como medir_limite.py.txt o fez, com capital_conhecido e patrimonio_conhecido."""
    c = origem.select(*cap.KEY, "a", "me_documental").filter(pl.col("me_documental") > 0)
    k = cap.capital_conhecido(zips, c.select("company_id", "a"))
    p = cap.patrimonio_conhecido(painel, c.select("company_id", "a"))
    t = pl.concat([c, k.select("entrega", "doc_capital", "capital"), p.select("knowledge_date", "reference_date", "equity_total")], how="horizontal")
    t = t.with_columns((pl.col("me_documental") / pl.col("capital")).alias("me_sobre_capital"),
                       (pl.col("me_documental") / pl.when(pl.col("equity_total") > 0).then(pl.col("equity_total"))).alias("me_sobre_pl"))
    return t.filter((pl.col("me_sobre_capital") > 100) | (pl.col("me_sobre_pl") > 100) | (pl.col("me_sobre_capital") < .01) | (pl.col("me_sobre_pl") < .01))


def _diferencas_extremos(x: pl.DataFrame, gravado: pl.DataFrame) -> dict:
    """As diferenças, coluna a coluna, entre a medição refeita (x) e casos_extremos.csv lido como texto (gravado); vazio quando batem."""
    outras = [c for c in x.columns if c not in cap.KEY]
    j = gravado.join(x.select(*cap.KEY, *[pl.col(c).cast(pl.String).alias(c + "@n") for c in outras]), on=cap.KEY, how="full", coalesce=True)
    dif = {"linhas": j.filter(pl.col("a@n").is_null() | pl.col("a").is_null()).select(cap.KEY).rows()}
    for col in ("a", "entrega", "knowledge_date", "reference_date"):
        dif[col] = j.filter(pl.col(col).str.slice(0, 10).ne_missing(pl.col(col + "@n").str.slice(0, 10))).select(cap.KEY).rows()
    dif["doc_capital"] = j.filter(pl.col("doc_capital").ne_missing(pl.col("doc_capital@n"))).select(cap.KEY).rows()
    for col in ("me_documental", "capital", "equity_total", "me_sobre_capital", "me_sobre_pl"):
        v, n = pl.col(col).cast(pl.Float64), pl.col(col + "@n").cast(pl.Float64)
        dif[col] = j.filter((v.is_null() != n.is_null()) | ((v - n).abs() > 1e-9 * v.abs())).select(cap.KEY).rows()
    return {k: v for k, v in dif.items() if v}


def test_a_medicao_dos_extremos_le_o_formato_do_script(tmp_path):
    # o caminho do teste do PC numa tabela sintética: a linha da escala errada sai com as duas razões; a normal, não
    z = _zip_fre(tmp_path, 2016, [(56253, "15369", "2016-05-12", [("Capital Integralizado", "2016-04-01", 1722965684.34)])])
    painel = _painel(tmp_path, [("BR_CVM_015369", "2016-08-10", "2016-06-30", 1599845000.0)])
    origem = pl.DataFrame({"company_id": ["BR_CVM_015369"] * 2, "ano_mes": ["2016-09", "2016-04"], "finalidade": ["mensal"] * 2,
                           "a": [date(2016, 9, 30), date(2016, 4, 30)], "me_documental": [641102813272800.0, 5e9]})
    x = _medir_extremos(origem, [z], painel)
    gravado = pl.read_csv(io.StringIO(
        "company_id,ano_mes,finalidade,d,a,me_documental,preco_mais_liquida,entrega,doc_capital,capital,knowledge_date,reference_date,equity_total,"
        "me_sobre_capital,me_sobre_pl\nBR_CVM_015369,2016-09,mensal,2016-09-30,2016-09-30,641102813272800.0,3.05,2016-05-12,56253,1722965684.34,"
        "2016-08-10,2016-06-30,1599845000.0,372092.61861670867,400728.0788281365\n"), infer_schema_length=0)
    assert _diferencas_extremos(x, gravado) == {}
    assert _diferencas_extremos(x, gravado.with_columns(pl.lit("56254").alias("doc_capital"))) == {"doc_capital": [("BR_CVM_015369", "2016-09", "mensal")]}


@pytest.mark.skipif(bool(_FALTA_PC), reason="pede os ZIPs do FRE de 2010 a 2020 (data/audits/capital_2011_2019_20261129/fontes) e o painel de "
                    "data/live/bloco8_3, que só estão no PC (não versionados)")
def test_reproduz_casos_extremos_linha_a_linha():
    """capital_conhecido e patrimonio_conhecido refazem casos_extremos.csv de medir_limite.py.txt (29/11/2026), linha a linha: as linhas com
    me_documental > 0 da origem, o capital dos FREs de 2010 a 2020 e o PL de data/live/bloco8_3, qualquer das duas razões acima de 100 ou abaixo de
    1/100. As linhas de B (vazias na origem) ficam de fora, como no script. Uma diferença mostra a linha e a coluna."""
    origem = pl.read_parquet(ORIGEM)
    b = pl.read_csv(GRAVADO / cap.SAIDA_CORRECOES, infer_schema_length=0).filter(pl.col("correcao_unica").str.starts_with("B")).select(cap.KEY)
    x = _medir_extremos(origem.join(b, on=cap.KEY, how="anti"), [FRE_2010_2020 / f"fre_cia_aberta_{a}.zip" for a in range(2010, 2021)], PAINEL_BLOCO8_3)
    g = pl.read_csv(EXTREMOS, infer_schema_length=0)
    assert g.height == 760
    assert _diferencas_extremos(x, g) == {}


# --- base inteira (decisão de 07/12/2026: refazer a base inteira, nada congelado) -----------------------------------------------------------------

LINHA_BASE_V15_3 = ROOT / "versionado/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"


def _bi_reg(*linhas):
    return cap.validar_erro_provado(pl.DataFrame([{"company_id": cid, "ano_mes": m, "antes": a, "depois": d, "documento": "ITR 1", "sha256": "c" * 64,
                                                   "motivo": "m", "camada": "curadoria_202612"} for cid, m, a, d in linhas],
                                                 schema={c: pl.String for c in cap.ERRO_PROVADO_COLUNAS}))


def _bi_tabela():
    return _mt(_mn("2026-08", date(2026, 8, 31), 100.0), _mn("2026-09", date(2026, 9, 30), 200.0), _mn("2026-10", date(2026, 10, 30), 300.0),
               _mn("2026-10", date(2026, 10, 30), 999.0, cid="BR_CVM_000002")).drop("correcao_v17", "me_documental_antes_v17")  # a saída crua do FF3


def test_base_inteira_aplica_o_registro_onde_a_base_tem_o_antes_e_so_lista_onde_ja_tem_o_depois():
    reg = _bi_reg((CID, "2026-08", "100", "150"), (CID, "2026-09", "190", "200"), (CID, "2026-11", "1", "2"))
    fix, ja, div, futuro = cap.erro_provado_base_inteira(_bi_tabela(), reg)
    assert fix.select("ano_mes", "@antes", "@depois", "@correcao").rows() == [("2026-08", 100.0, 150.0, "A:erro_provado:curadoria_202612")]
    assert ja.select("ano_mes", "me_linha_base", "caso").rows() == [("2026-09", 200.0, "ja_na_base")]
    assert div.height == 0 and futuro.rows() == [(CID, "2026-11", "curadoria_202612")]  # depois do fim da base: ainda não se aplica


def test_base_inteira_para_quando_o_registro_nao_bate_com_a_base_nem_tem_a_linha():
    reg = _bi_reg((CID, "2026-08", "90", "150"), ("BR_CVM_000002", "2026-09", "1", "2"))
    _, _, div, _ = cap.erro_provado_base_inteira(_bi_tabela(), reg)
    assert div.select("company_id", "ano_mes", "caso").rows() == [(CID, "2026-08", "valor_da_base_nao_e_antes_nem_depois"),
                                                                   ("BR_CVM_000002", "2026-09", "sem_linha_na_base")]
    assert cap.ERRO_PROVADO_DIVERGENTE == "parar"
    with pytest.raises(cap.ErroProvadoDivergente) as e:
        cap.calcular_base_inteira(_bi_tabela(), reg, {"regras": [], "pendentes": []}, _regras()[0], _regras()[1], [], [], None, None)
    assert e.value.divergentes.height == 2


def _bi_lista(*linhas):
    return pl.DataFrame([dict(zip(cap.CONTRA_BASE_COLUNAS, x)) for x in linhas], schema={c: pl.String for c in cap.CONTRA_BASE_COLUNAS} | {"me_linha_base": pl.Float64})


def test_o_terceiro_valor_segue_o_desfecho_lido_enquanto_a_base_nao_muda():
    """Pesquisador, 24/12/2026, "O documento mais novo na data": a divergência lida não para a base; a não lida, ou lida sobre outro valor da base, para."""
    reg = _bi_reg((CID, "2026-08", "90", "150"), (CID, "2026-09", "190", "210"), (CID, "2026-10", "1", "2"))
    doc = ("ITR 1, entregue em 2026-08-10", "2026-08-10", "m")
    lista = _bi_lista((CID, "2026-08", "mensal", 100.0, "linha_base", "documento_mais_novo", *doc), (CID, "2026-09", "mensal", 200.0, "registro", "leitura_da_base", *doc),
                      (CID, "2026-10", "mensal", 299.0, "linha_base", "documento_mais_novo", *doc))
    fix, ja, div, _ = cap.erro_provado_base_inteira(_bi_tabela(), reg, contra_base=lista)
    assert fix.select("ano_mes", "@antes", "@depois", "@correcao").rows() == [("2026-09", 200.0, 210.0, "A:erro_provado:curadoria_202612")]
    assert ja.select("ano_mes", "me_linha_base", "caso").rows() == [("2026-08", 100.0, "vale_a_linha_base")]
    assert div.select("ano_mes", "me_linha_base").rows() == [("2026-10", 300.0)]  # lida sobre 299: a base mudou desde então
    assert cap.contagem_contra_base(lista, _bi_tabela())["base_mudou_desde_a_leitura"] == [f"{CID} 2026-10 mensal"]
    # a linha que espera a regra de estrutura, e a regra não alcança
    espera = _bi_lista((CID, "2026-08", "mensal", 100.0, "estrutura", "estrutura", *doc))
    with pytest.raises(SystemExit, match="esperam a regra"):
        cap.calcular_base_inteira(_bi_tabela(), reg.head(1), {"regras": [], "pendentes": []}, _regras()[0], _regras()[1], [], [], None, None, contra_base=espera)


def test_onde_vale_a_base_a_dezembro_nao_herda_e_a_suspeita_da_tesouraria_continua(monkeypatch):
    tab = _mt(_mn("2026-12", date(2026, 12, 30), 100.0), _mn("2026-12", date(2026, 12, 30), 90.0, finalidade="dezembro_formacao")).drop("correcao_v17", "me_documental_antes_v17")
    reg, vistos = _bi_reg((CID, "2026-12", "90", "150")), []
    monkeypatch.setattr(cap, "conferir_tesouraria_escala", lambda t, r, c: vistos.append(r.height))
    monkeypatch.setattr(cap, "estruturais_base_inteira", lambda b, e, decididas, p: (_ for _ in ()).throw(StopIteration(decididas)))
    for vale, causa, herdeiras, registro in (("linha_base", "documento_mais_novo", set(), 0), ("registro", "leitura_da_base", {(CID, "2026-12", "mensal"), (CID, "2026-12", "dezembro_formacao")}, 1)):
        with pytest.raises(StopIteration) as e:
            cap.calcular_base_inteira(tab, reg, {}, {}, {}, [], [], None, None, contra_base=_bi_lista((CID, "2026-12", "mensal", 100.0, vale, causa, "ITR 1", "2026-08-10", "m")))
        assert e.value.value == herdeiras and vistos[-1] == registro


@pytest.mark.parametrize("troca,erro", [
    ({}, None), ({"ano_mes": "2026-07"}, "fora do registro"), ({"causa": "base_vazia"}, "não é um desfecho"), ({"motivo": ""}, "sem documento ou motivo"),
    ({"me_linha_base": None}, "com a base em None"), ({"causa": "arredondamento"}, "passa do arredondamento"), ({"causa": "arredondamento", "me_linha_base": "150.001"}, None),
    ({"data_documento": "2026-09-01"}, "depois da data da linha"), ({"data_documento": "2026-08-01"}, "e a prova de 2026-08-05"), ({"causa": "prova_depois_da_data"}, "a prova é de"),
    ({"vale": "registro"}, "e a prova de 2026-08-05"), ({"vale": "registro", "data_documento": "2026-08-01"}, None)])
def test_a_lista_contra_a_base_so_entra_com_datas_e_valores_que_lhe_deem_razao(tmp_path, troca, erro):
    reg = _bi_reg((CID, "2026-08", "90", "150"))
    datas = pl.DataFrame([{"arquivo": cap.ERRO_PROVADO, "company_id": CID, "ano_mes": "2026-08", "camada": "curadoria_202612", "data_prova": "2026-08-05"}])
    linha = dict(zip(cap.CONTRA_BASE_COLUNAS, (CID, "2026-08", "mensal", "100", "linha_base", "documento_mais_novo", "ITR 2", "2026-08-10", "m"))) | troca
    assert cap.ler_contra_base(tmp_path, reg, _bi_reg(), datas).height == 0  # sem o arquivo, a base para em toda divergência, como antes
    pl.DataFrame([linha]).write_csv(tmp_path / cap.ERRO_PROVADO_CONTRA_BASE)
    if erro is None:
        assert cap.ler_contra_base(tmp_path, reg, _bi_reg(), datas).height == 1
    else:
        with pytest.raises(SystemExit, match=erro):
            cap.ler_contra_base(tmp_path, reg, _bi_reg(), datas)


def test_a_lista_publicada_confere_com_o_registro_e_a_data_da_linha():
    pasta = ROOT / "versionado/live/capitalizacao"
    reg, dez = cap.ler_erro_provado(pasta), cap.ler_erro_provado_dezembro(pasta)
    assert cap.ler_contra_base(pasta, reg, dez, cap.ler_erro_provado_datas(pasta, reg, dez)).height == 468
    assert (cap.data_da_linha("2024-02", "mensal"), cap.data_da_linha("2024-12", "dezembro_formacao")) == ("2024-02-29", "2025-06-30")


def test_registro_de_dezembro_corrige_so_a_linha_da_formacao_e_nao_bloqueia_a_mensal(tmp_path):
    """Decisão de 11/12/2026 ("Estender o registro a dezembro"): erro_provado_dezembro.csv corrige a linha dezembro_formacao do mesmo mês, nunca a
    mensal; a mensal do mesmo mês continua decidida pelos passos seguintes. Sem o arquivo, o registro de dezembro é vazio; mês fora de dezembro para."""
    tab = _mt(_mn("2026-11", date(2026, 11, 30), 100.0), _mn("2026-12", date(2026, 12, 30), 110.0),
              _mn("2026-12", date(2026, 12, 30), 2100.0, finalidade="dezembro_formacao")).drop("correcao_v17", "me_documental_antes_v17")
    dez = _bi_reg((CID, "2026-12", "2100", "120"))
    fix, ja, div, futuro = cap.erro_provado_base_inteira(tab, dez, "dezembro_formacao")
    assert fix.select("ano_mes", "finalidade", "@antes", "@depois", "@correcao").rows() == [
        ("2026-12", "dezembro_formacao", 2100.0, 120.0, "A:dezembro_formacao:erro_provado:curadoria_202612")]
    assert ja.height == div.height == futuro.height == 0
    assert cap.aplicar_base_inteira(tab, fix).select("finalidade", "me_documental").rows() == [("mensal", 100.0), ("mensal", 110.0),
                                                                                              ("dezembro_formacao", 120.0)]
    _, _, div_m, _ = cap.erro_provado_base_inteira(tab, dez)  # o mesmo registro lido como mensal não bate: a mensal tem 110
    assert div_m["caso"].to_list() == ["valor_da_base_nao_e_antes_nem_depois"]
    _, ja_d, _, _ = cap.erro_provado_base_inteira(tab.with_columns(pl.when(pl.col("finalidade") == "dezembro_formacao").then(120.0)
                                                                  .otherwise(pl.col("me_documental")).alias("me_documental")), dez, "dezembro_formacao")
    assert ja_d["caso"].to_list() == ["dezembro_formacao:ja_na_base"]
    assert cap.ler_erro_provado_dezembro(tmp_path).height == 0
    na = _bi_reg((CID, "2026-12", "2100", ""))  # o depois vazio entre aspas é o mesmo vazio (NA com causa), também na aplicação
    fix_na, _, _, _ = cap.erro_provado_base_inteira(tab, na, "dezembro_formacao")
    assert fix_na.select("@antes", "@depois").rows() == [(2100.0, None)]
    dez.write_csv(tmp_path / cap.ERRO_PROVADO_DEZEMBRO)
    assert cap.ler_erro_provado_dezembro(tmp_path).rows() == dez.rows()
    _bi_reg((CID, "2026-11", "100", "90")).write_csv(tmp_path / cap.ERRO_PROVADO_DEZEMBRO)
    with pytest.raises(SystemExit, match="só linhas de dezembro"):
        cap.ler_erro_provado_dezembro(tmp_path)


def test_dezembro_herda_a_prova_mensal_so_com_o_valor_igual_ao_antes():
    """Decisão do pesquisador de 11/12/2026 (cartão "Herdar quando o valor é igual"): a dezembro_formacao igual ao antes do registro mensal
    herda a prova; diferente dos dois, não; o registro de dezembro vence. Conferido na P13 (parte C): as 23 batem com a mensal antes da correção."""
    assert cap.DEZEMBRO_HERDA_MENSAL is True
    tab = _mt(_mn("2026-11", date(2026, 11, 30), 100.0), _mn("2026-12", date(2026, 12, 30), 110.0),
              _mn("2026-12", date(2026, 12, 30), 110.0, finalidade="dezembro_formacao"),
              _mn("2026-12", date(2026, 12, 30), 50.0, cid="BR_CVM_000002"),
              _mn("2026-12", date(2026, 12, 30), 51.0, cid="BR_CVM_000002", finalidade="dezembro_formacao")).drop("correcao_v17", "me_documental_antes_v17")
    reg = _bi_reg((CID, "2026-12", "110", "11"), ("BR_CVM_000002", "2026-12", "50", "5"))
    h = cap.dezembro_herda_mensal(tab, reg)
    assert h.select("company_id", "finalidade", "@antes", "@depois", "@correcao").rows() == [
        (CID, "dezembro_formacao", 110.0, 11.0, "A:dezembro_formacao:herdado_da_mensal:erro_provado:curadoria_202612")]
    assert cap.dezembro_herda_mensal(tab, reg, {(CID, "2026-12")}).height == 0


def test_o_registro_de_dezembro_e_o_da_conferencia_p11():
    """008605 em 2022-12 (conferência P11, 11/12/2026): a linha dezembro_formacao vira NA com causa; o arquivo é o proposto pelo PC."""
    reg = cap.ler_erro_provado_dezembro(ROOT / "versionado/live/capitalizacao")
    p11 = cap.validar_erro_provado(pl.read_csv(ROOT / "versionado/audits/conferencia_20261209/pc/parte_p11/erro_provado_dezembro_proposto_p11.csv",
                                               infer_schema_length=0))
    p13 = cap.validar_erro_provado(pl.read_csv(ROOT / "versionado/audits/conferencia_20261209/pc/parte_p13/erro_provado_dezembro_proposto_p13.csv",
                                               infer_schema_length=0))
    p14 = cap.validar_erro_provado(pl.read_csv(CONFERENCIA_P14_PASTA / "erro_provado_dezembro_proposto_p14.csv", infer_schema_length=0))
    p16 = cap.validar_erro_provado(pl.read_csv(CONFERENCIA_P16_PASTA / "erro_provado_dezembro_proposto_p16.csv", infer_schema_length=0))
    q1 = cap.validar_erro_provado(pl.concat([pl.read_csv(CONFERENCIA_Q1_PASTA / "erro_provado_dezembro_proposto_q1.csv", infer_schema_length=0),
                                             pl.read_csv(CONFERENCIA_Q1_PASTA.parent / "passo5/erro_provado_dezembro_regra_a_proposto.csv",
                                                         infer_schema_length=0),
                                             pl.read_csv(CONFERENCIA_Q1_PASTA.parent / "passo5/erro_provado_dezembro_008605_proposto.csv",
                                                         infer_schema_length=0)]))
    e8 = cap.validar_erro_provado(pl.read_csv(ROOT / "versionado/audits/fase_e_20261213/pc/parte_e8/erro_provado_dezembro_proposto_e8.csv", infer_schema_length=0))
    e6 = cap.validar_erro_provado(pl.read_csv(ROOT / "versionado/audits/fase_e_20261213/pc/parte_e6/erro_provado_dezembro_proposto_e6.csv", infer_schema_length=0))
    assert reg.rows() == p11.rows() + p13.rows() + p14.rows() + p16.rows() + q1.rows() + e8.rows() + e6.rows()  # E6: 014605 e 019305 2016-12  # E8 (13/12/2026): Fiação São José 2010-12 a 2015-12 NA, 2016-12 pelo estatuto  # Q1: Renova 2015-12 (divisão das classes e preço pela unit)  # P16: FCA 015369 2015-12 NA (escala_contradiz_capital)  # P14: 020141 2015-12 pelo FRE ref 2015 v10 (posição de 31/12 que fecha com o balanço)  # P13 (11/12/2026): 10 linhas refeitas pela posição de 31/12, com documento entregue até 30/06
    assert reg.select("company_id", "ano_mes", "antes", "depois", "camada").row(0) == (
        "BR_CVM_008605", "2022-12", "2106325280.0", None, "conferencia_p11_20261211")
    assert reg.group_by("camada").len().sort("camada").rows() == [("conferencia_e6_20261213", 2), ("conferencia_e8_20261213", 7), ("conferencia_p11_20261211", 1), ("conferencia_p13_20261211", 10),
                                                                 ("conferencia_p14_20261211", 1), ("conferencia_p16_20261211", 1),
                                                                 ("conferencia_q1_20261211", 5)]


def test_base_inteira_so_aplica_a_estrutura_depois_da_entrega_do_documento_que_a_prova():
    base = dict(classe_pn_fora_do_conjunto=200.0, q_PN=0.0, q_PNA=0.0, p_PN=2.0, doc_PN="9", tipo_doc_PN="ITR", pub_PN=date(2026, 8, 13))
    t = _mt(_mn("2026-08", date(2026, 8, 31), 100.0, **base), _mn("2026-09", date(2026, 9, 30), 100.0, **base),
            _mn("2026-10", date(2026, 10, 30), 100.0, **base))
    regra = SCHULZ | {"entrega": "2026-09-15"}
    fix, antes = cap.estruturais_base_inteira(t, {"regras": [regra], "pendentes": []}, set())
    assert fix.select("ano_mes", "@depois", "@correcao").rows() == [("2026-09", 500.0, "estrutural:classe_a_somar"),
                                                                     ("2026-10", 500.0, "estrutural:classe_a_somar")]
    assert antes.select("ano_mes", "caso").rows() == [("2026-08", "estrutura_antes_da_prova")]  # sem prova em a: só aponta, o valor não muda
    fix, _ = cap.estruturais_base_inteira(t, {"regras": [regra], "pendentes": []}, {(CID, "2026-09", "mensal")})  # o erro provado vence a estrutura
    assert fix["ano_mes"].to_list() == ["2026-10"]
    pend = {"company_id": CID, "documento": "ITR 1", "sha256": "b" * 64, "motivo": "m", "causa": "pendente_triagem", "entrega": "2026-10-01"}
    fix, _ = cap.estruturais_base_inteira(t, {"regras": [], "pendentes": [pend]}, set())
    assert fix.select("ano_mes", "@depois", "@correcao").rows() == [("2026-10", None, "estrutural:NA:pendente_triagem")]
    with pytest.raises(SystemExit, match="sem entrega"):
        cap.estruturais_base_inteira(t, {"regras": [SCHULZ], "pendentes": []}, set())
    with pytest.raises(SystemExit, match="entrega fora do formato"):
        cap.validar_estruturais({"regras": [], "pendentes": [pend | {"entrega": "01/10/2026"}]})


def test_base_inteira_recusa_linha_base_com_colunas_de_correcao():
    t = _mt(_mn("2026-08", date(2026, 8, 31), 100.0, correcao_v17="x", me_documental_antes_v17=1.0))
    with pytest.raises(SystemExit, match="saída crua do FF3"):
        cap.calcular_base_inteira(t, _vazio(), {"regras": [], "pendentes": []}, _regras()[0], _regras()[1], [], [], None, None)


def _sem_controle_tesouraria():
    """Os testes da base inteira sobre a linha-base real que medem outra coisa: o controle da tesouraria em escala pararia nos documentos ainda não
    conferidos (Wetzel, TAM, Grendene, Nexpe, T4F, 027910). O controle tem testes próprios (test_controle_da_tesouraria_*)."""
    vazio = pl.DataFrame(schema=cap.TESOURARIA_ESCALA_SCHEMA | {"resolvida_por": pl.String})
    mp = pytest.MonkeyPatch()
    mp.setattr(cap, "conferir_tesouraria_escala", lambda *a, **k: vazio)
    return _desfazer(mp)


class _desfazer:
    def __init__(self, mp):
        self.mp = mp

    def __enter__(self):
        return self.mp

    def __exit__(self, *exc):
        self.mp.undo()


@pytest.fixture(scope="module")
def base_inteira(tmp_path_factory, regras_copiadas):
    """A base inteira sobre a linha-base da v15.3 (a saída do FF3 com as correções anteriores à v17), com o registro nas camadas copiadas e sem C."""
    pasta = tmp_path_factory.mktemp("base_inteira")
    with _sem_controle_tesouraria():
        m = cap.executar_base_inteira("bi", LINHA_BASE_V15_3, regras_copiadas, pasta / "saida", meses_cobertura=["2026-09"], sem_teste_c=True,
                                      comparar=VIGENTE, raiz=ROOT, sem_liquidez_classe=True)
    return pasta, m


def test_base_inteira_reproduz_a_tabela_de_03_12_menos_as_regras_que_passam_a_valer_em_todo_mes(base_inteira):
    pasta, m = base_inteira
    esperado = json.loads(ESPERADO.read_text("utf8"))
    por = m["correcoes_por_tipo_e_mudanca"]
    assert {k.split("|")[1]: n for k, n in por.items() if k.startswith("A:erro_provado:unica_A")} == esperado["A"]  # 119/5/2, como em 03/12
    assert m["causas_B"] == esperado["causas_B"] and m["eventos_B"] == esperado["eventos_B"] and m["salto_conferido_sem_salto"] == []
    assert m["erro_provado_ja_na_base"] == 127  # a v15.3 já está na linha-base
    assert m["erro_provado_ainda_nao_aplicavel"]["linhas"] == 0 and m["teste_c"]["nao_rodou"]
    dif = pl.read_csv(pasta / "saida" / cap.SAIDA_DIFERENCAS_VIGENTE, infer_schema_length=0)
    assert dif["tipo"].unique().to_list() == ["valor_diferente"]
    por_causa = dict(dif.group_by(pl.col("correcao_base_inteira").fill_null("sem_C_aqui")).len().iter_rows())
    # Schulz: a classe U somada em todo mês desde a entrega do FRE 25917 (04/04/2013), e não só nos de formação (a errata da 0o);
    # Tenda: NA desde a entrega do ITR 2T26 (05/08/2026), fora 2026-09 (erro provado do Bloco 8); 015369: as 6 linhas de C, que aqui não roda
    # herança da prova mensal (cartão "Herdar quando o valor é igual", 11/12/2026): as dezembro_formacao iguais ao antes das camadas copiadas
    herdadas = {"A:dezembro_formacao:herdado_da_mensal:erro_provado:correcao_v15_3": 4, "A:dezembro_formacao:herdado_da_mensal:erro_provado:correcao_v17": 12,
                "A:dezembro_formacao:herdado_da_mensal:erro_provado:unica_A": 6}
    # 110 mensais e, desde 22/12/2026, as 5 dezembro_formacao da Schulz que diferem do antes da mensal e por isso não herdam a prova dela
    # e, desde 23/12/2026 (B2), as 17 dezembro_formacao das quatro companhias que só negociavam pela unit, que estavam sem valor,
    # e 2 da Iguatemi (2021-11 e a dezembro_formacao de 2021), com a PN pela unit desde o estatuto de 19/10/2021
    assert por_causa == {"estrutural:classe_a_somar": 115, "estrutural:classes_pela_unit": 17, "estrutural:classe_pela_unit": 2, "estrutural:NA:pendente_triagem": 2, "sem_C_aqui": 6} | herdadas
    pela_unit = dif.filter(pl.col("correcao_base_inteira") == "estrutural:classes_pela_unit")
    assert set(pela_unit["finalidade"]) == {cap.DEZEMBRO} and set(pela_unit["company_id"]) == {"BR_CVM_017892", "BR_CVM_020257", "BR_CVM_021490", "BR_CVM_022551"}
    assert set(dif.filter(pl.col("correcao_base_inteira").str.contains("herdado_da_mensal"))["finalidade"]) == {"dezembro_formacao"}
    assert set(dif.filter(pl.col("correcao_base_inteira") == "estrutural:classe_a_somar")["company_id"]) == {"BR_CVM_014664"}
    soma = dif.filter(pl.col("correcao_base_inteira") == "estrutural:classe_a_somar")
    assert soma.filter(pl.col("finalidade") == "mensal")["ano_mes"].min() == "2013-04"
    assert soma.filter(pl.col("finalidade") == cap.DEZEMBRO)["ano_mes"].to_list() == ["2012-12", "2014-12", "2015-12", "2017-12", "2022-12"]
    assert set(dif.filter(pl.col("correcao_base_inteira").is_null())["company_id"]) == {"BR_CVM_015369"}
    casos = pl.read_csv(pasta / "saida" / cap.SAIDA_CASOS, infer_schema_length=0)
    antes = casos.filter((pl.col("caso") == "estrutura_antes_da_prova") & (pl.col("company_id") == "BR_CVM_014664"))
    mensais = antes.filter(pl.col("finalidade") == "mensal")
    assert mensais.height == 23 and mensais["ano_mes"].min() == "2011-05" and mensais["ano_mes"].max() == "2013-03"
    assert antes.filter(pl.col("finalidade") == cap.DEZEMBRO)["ano_mes"].to_list() == ["2010-12", "2011-12"]


def test_base_inteira_com_c_poe_na_as_linhas_de_escala_errada_em_qualquer_mes(tmp_path, regras_copiadas):
    integ = "Capital Integralizado"
    fre = tmp_path / "fre"
    anos = {}
    for ano in range(cap.FRE_ANO_INICIAL, 2027):
        z = _zip_fre(fre, ano, [(1, "15369", "2016-01-15", [(integ, "2015-12-01", 1_000_000)])] if ano == 2015 else [])
        anos[str(ano)] = {"status": "ok", "arquivo": z.name, "sha256": compute_file_sha256(z)}
    (fre / cap.FRE_REGISTRO).write_text(json.dumps({"fonte": cap.FRE_URL, "baixado_em": "2026-11-05", "anos": anos}), encoding="utf8")
    painel = _painel(tmp_path / "pl", [("BR_CVM_015369", "2016-03-30", "2015-12-31", 1_000_000.0)])
    with _sem_controle_tesouraria():
        m = cap.executar_base_inteira("bi_c", LINHA_BASE_V15_3, regras_copiadas, tmp_path / "s", meses_cobertura=["2026-09"], fre_capital=fre,
                                      patrimonio=painel, comparar=VIGENTE, raiz=ROOT, sem_liquidez_classe=True)
    assert m["teste_c"]["por_teste_e_hit"]["testada|True"] == 6 and m["diferencas_vigente_por_tipo"] == {"valor_diferente": 158}  # 112 + 22 dezembro herdadas + 5 dezembro da Schulz + 17 dezembro pela unit + 2 da Iguatemi
    c = pl.read_csv(tmp_path / "s" / cap.SAIDA_CORRECOES_BASE_INTEIRA, infer_schema_length=0)
    hit = c.filter(pl.col("correcao") == "C:NA:escala_contradiz_capital")
    assert hit["ano_mes"].to_list() == ["2016-05", "2016-06", "2016-07", "2016-08", "2016-09", "2016-10"]  # as mesmas de 03/12
    assert "base_inteira:C:NA:escala_contradiz_capital" in (tmp_path / "s" / cap.SAIDA_LOG).read_text("utf8")


def test_base_inteira_grava_a_lista_da_divergencia_e_para_sem_a_pasta_de_saida(tmp_path):
    regras = _regras_ate(tmp_path / "regras", (*CAMADAS_COPIADAS, CURADORIA_MES_NOVO))  # 2026-10 da curadoria: o antes é o da rodada 2.24
    with _sem_controle_tesouraria(), pytest.raises(SystemExit, match="3 linhas do registro não batem"):
        cap.executar_base_inteira("bi", LINHA_BASE_V15_3, regras, tmp_path / "s", meses_cobertura=["2026-09"], sem_teste_c=True, raiz=ROOT,
                                  sem_liquidez_classe=True)
    lista = pl.read_csv(tmp_path / "s.erro_provado_divergente.csv")
    assert lista["ano_mes"].unique().to_list() == ["2026-10"] and lista.height == 3
    assert not (tmp_path / "s").exists() and not (tmp_path / "s.parcial").exists()


def test_o_subcomando_liga_a_base_inteira_e_recusa_o_que_nao_se_aplica(tmp_path):
    kw = dict(base_inteira=True, base_capitalizacao=LINHA_BASE_V15_3, esperado=None, comparar=None, mes_cobertura=["2026-09"])
    with pytest.raises(SystemExit, match="--base-inteira não aceita --esperado"):
        update.run(_args(**(kw | {"esperado": ESPERADO, "saida": tmp_path / "s"})))
    with pytest.raises(SystemExit, match="--base-inteira não aceita --anterior"):
        update.run(_args(**(kw | {"anterior": str(VIGENTE), "saida": tmp_path / "s"})))
    with pytest.raises(SystemExit, match="capitalizacao pede --saida"):
        update.run(_args(**kw))
    with pytest.raises(SystemExit, match="--comparar só vale com --base-inteira"):
        update.run(_args(comparar=VIGENTE, saida=tmp_path / "s", mes_cobertura=["2026-10"]))
    with pytest.raises(SystemExit, match="a liquidez da classe pede as cotações diárias da B3"):
        update.run(_args(**(kw | {"saida": tmp_path / "s"})))
    with pytest.raises(SystemExit, match="a parte C pede as duas fontes"):
        update.run(_args(**(kw | {"saida": tmp_path / "s", "sem_liquidez_classe": True})))
    with pytest.raises(SystemExit, match="--cotahist e --sem-liquidez-classe só valem com --base-inteira"):
        update.run(_args(sem_liquidez_classe=True, saida=tmp_path / "s", mes_cobertura=["2026-10"]))
    from marketdata.fundamentals.command import update_arguments

    parser = argparse.ArgumentParser()
    update_arguments(parser)
    a = parser.parse_args(["capitalizacao", "r", "--base-inteira", "--base-capitalizacao", "b.parquet", "--regras", "p", "--saida", "s",
                           "--mes-cobertura", "2026-11", "--sem-teste-c", "--comparar", "v.parquet", "--cotahist", "c.parquet", "c2009.parquet"])
    # vários parquets de cotações (o extrato de 2010 em diante e o de 2009; decisão de 10/12/2026)
    assert a.base_inteira and a.comparar == Path("v.parquet") and a.cotahist == [Path("c.parquet"), Path("c2009.parquet")] and a.sem_liquidez_classe is None


def test_base_inteira_compoe_as_camadas_da_mesma_linha_em_cadeia():
    reg = cap.validar_erro_provado(pl.DataFrame(
        [{"company_id": CID, "ano_mes": "2026-08", "antes": "150", "depois": "170", "documento": "FRE 2", "sha256": "d" * 64, "motivo": "m", "camada": "unica_A"},
         {"company_id": CID, "ano_mes": "2026-08", "antes": "100", "depois": "150", "documento": "ITR 1", "sha256": "c" * 64, "motivo": "m", "camada": "correcao_v12_3"}],
        schema={c: pl.String for c in cap.ERRO_PROVADO_COLUNAS}))
    fix, ja, div, _ = cap.erro_provado_base_inteira(_bi_tabela(), reg)  # a base tem 100: a cadeia inteira, na ordem das camadas
    assert fix.select("@antes", "@depois", "@correcao").rows() == [(100.0, 170.0, "A:erro_provado:correcao_v12_3+unica_A")]
    assert "ITR 1" in fix["@documento"][0] and "FRE 2" in fix["@documento"][0]
    meio = _bi_tabela().with_columns(pl.when(pl.col("ano_mes") == "2026-08").then(150.0).otherwise(pl.col("me_documental")).alias("me_documental"))
    fix, _, _, _ = cap.erro_provado_base_inteira(meio, reg)  # o FF3 já corrigiu o primeiro erro: só o resto da cadeia
    assert fix.select("@antes", "@depois", "@correcao").rows() == [(150.0, 170.0, "A:erro_provado:unica_A")]
    quebrada = reg.with_columns(pl.when(pl.col("camada") == "unica_A").then(pl.lit("140")).otherwise(pl.col("antes")).alias("antes"))
    with pytest.raises(SystemExit, match="cadeia quebrada"):
        cap.erro_provado_base_inteira(_bi_tabela(), quebrada)


# as regras das camadas v12.3 e v12.4 (decisão de 08/12/2026, "Regras no pacote, com documento"), com a entrega no primeiro mês de cada camada
REGRAS_V12 = {"BR_CVM_019569": {"tipo": "direitos_economicos", "classe": "ON", "classe_do_preco": "PN", "numerador": 1, "denominador": 35},
              "BR_CVM_024112": {"tipo": "direitos_economicos", "classe": "ON", "classe_do_preco": "PN", "numerador": 1, "denominador": 75},
              "BR_CVM_025208": {"tipo": "direitos_economicos", "classe": "ON", "classe_do_preco": "PN", "numerador": 1, "denominador": 10},
              "BR_CVM_017892": {"tipo": "classes_pela_unit", "unit": "STBP11", "acoes_por_unit": 5},
              "BR_CVM_020257": {"tipo": "classes_pela_unit", "unit": "TAEE11", "acoes_por_unit": 3},
              "BR_CVM_021490": {"tipo": "classes_pela_unit", "unit": "ALUP11", "acoes_por_unit": 3},
              "BR_CVM_022551": {"tipo": "classes_pela_unit", "unit": "ABRE11", "acoes_por_unit": 3},
              "BR_CVM_008672": {"tipo": "classe_pela_unit", "unit": "IGTI11", "classe": "PN", "composicao": {"ON": 1, "PN": 2}}}
V12_3 = ROOT / "versionado/research/ff3_capitalizacao_v12_3_20261018/correcoes_capitalizacao.csv"
V12_4 = ROOT / "versionado/research/ff3_capitalizacao_v12_4_20261018/correcoes_capitalizacao_v12_4.csv"
SAIDA_FF3_20261016 = ROOT / "versionado/research/ff3_capitalizacao_20261016/capitalizacao_documental_contemporanea.parquet"
TABELA_V15 = ROOT / "versionado/research/ff3_capitalizacao_v15_20261024/capitalizacao_documental_contemporanea.parquet"


def test_as_regras_de_unit_e_de_direitos_economicos_reproduzem_as_camadas_v12_3_e_v12_4():
    k = ["company_id", "ano_mes"]
    v123 = pl.read_csv(V12_3, infer_schema_length=0)
    regra = pl.concat([v123.filter(pl.col("tipo").is_in(["direitos_economicos_classe", "classe_pela_unit"])).select(k), pl.read_csv(V12_4, infer_schema_length=0).select(k)])
    isoladas = v123.filter(~pl.col("tipo").is_in(["direitos_economicos_classe", "classe_pela_unit"])).select(k).unique()  # vão ao registro
    inicio = dict(regra.group_by("company_id").agg(pl.col("ano_mes").min()).iter_rows())
    est = cap.validar_estruturais({"regras": [{"company_id": c, "documento": "a levantar", "sha256": "a" * 64, "motivo": "m", "entrega": inicio[c] + "-01",
                                               "regra": r} | ({"fim": "2026-01-15"} if c == "BR_CVM_024112" else {}) for c, r in REGRAS_V12.items()],
                                   "pendentes": []})
    raw = pl.read_parquet(SAIDA_FF3_20261016)
    fix, _ = cap.estruturais_base_inteira(raw.filter(pl.col("finalidade") == "mensal"), est, {(*x, "mensal") for x in isoladas.iter_rows()}, cap.ler_cotacoes_unit(ROOT / cap.COTACOES_UNIT, est))
    v15 = pl.read_parquet(TABELA_V15).filter(pl.col("finalidade") == "mensal").select(*k, pl.col("me_documental").alias("v15"))
    feitas = fix.filter(pl.col("@depois").is_not_null() | pl.col("@antes").is_not_null())
    esperadas = regra.unique().join(isoladas, on=k, how="anti")
    assert sorted(feitas.select(k).rows()) == sorted(esperadas.rows())  # as mesmas 472 linhas (474 menos as 2 da Iguatemi com escala, que vão ao registro)
    j = feitas.join(v15, on=k)
    assert j.height == esperadas.height and ((j["@depois"] - j["v15"]).abs() <= 1e-9 * j["v15"].abs()).all()
    # o que sobrar só pode ser vazio que continua vazio: a unit sem pregão na data
    assert set(fix.join(feitas.select(k), on=k, how="anti")["@correcao"]) <= {"estrutural:NA:unit_sem_preco"}


B2_PASTA = ROOT / "versionado/audits/capitalizacao_base_inteira_20261208"


def test_as_regras_das_sete_companhias_no_registro_reproduzem_a_v15_so_com_documento():
    """B2 da fase F (23/12/2026): as entradas de estruturais.json, com a entrega do documento que prova a estrutura, dão nas mensais os mesmos valores
    da v15, e um mês a mais (Iguatemi 2021-11, o primeiro com a unit em pregão). A Track & Field de 2020-10 lê o ITR de antes da oferta, sem PN: a
    linha não mostra a estrutura e vai à curadoria. As duas linhas da Iguatemi com a quantidade dez vezes maior vão ao registro, não à regra."""
    k = ["company_id", "ano_mes"]
    est = cap.ler_estruturais(REGRAS)
    sete = [e for e in est["regras"] if e["company_id"] in REGRAS_V12 and e["company_id"] != "BR_CVM_019569"]
    assert {e["company_id"]: e["regra"] for e in sete} == {c: r for c, r in REGRAS_V12.items() if c != "BR_CVM_019569"}
    regras = {"regras": sete, "pendentes": []}
    fix, casos = cap.estruturais_base_inteira(pl.read_parquet(SAIDA_FF3_20261016), regras, {("BR_CVM_008672", m, "mensal") for m in ("2021-12", "2022-01")},
                                              cap.ler_cotacoes_unit(ROOT / cap.COTACOES_UNIT, regras))
    assert fix.filter(pl.col("@depois").is_null()).height == 0
    m, dez = (fix.filter(pl.col("finalidade") == f) for f in ("mensal", cap.DEZEMBRO))
    assert dict(m.group_by("company_id").len().iter_rows()) == {"BR_CVM_017892": 63, "BR_CVM_020257": 60, "BR_CVM_021490": 28, "BR_CVM_022551": 28,
                                                                "BR_CVM_024112": 92, "BR_CVM_025208": 72, "BR_CVM_008672": 8}
    assert dict(dez.group_by("company_id").len().iter_rows()) == {"BR_CVM_017892": 6, "BR_CVM_020257": 5, "BR_CVM_021490": 3, "BR_CVM_022551": 3,
                                                                  "BR_CVM_024112": 9, "BR_CVM_025208": 6, "BR_CVM_008672": 1}
    v15 = pl.read_parquet(TABELA_V15).filter(pl.col("finalidade") == "mensal").select(*k, pl.col("me_documental").alias("v15"))
    j = m.join(v15, on=k).filter(((pl.col("@depois") - pl.col("v15")).abs() > 1e-9 * pl.col("v15").abs()) | pl.col("v15").is_null())
    assert j.select(k).rows() == [("BR_CVM_008672", "2021-11")]
    assert casos.select("company_id", "ano_mes", "caso").rows() == [("BR_CVM_025208", "2020-10", cap.SEM_CLASSE_DO_PRECO)]
    # as units dizem o mesmo que composicao_units.json: o mesmo documento, entrega e fim, e as ações do pacote
    units = {u["company_id"]: u for u in json.loads((REGRAS / "composicao_units.json").read_text("utf8"))["units"]}
    for e in sete:
        if e["regra"]["tipo"] in cap.TIPOS_COM_UNIT:
            u = units[e["company_id"]]
            assert [e.get(c) for c in ("documento", "sha256", "entrega", "fim")] == [u.get(c) for c in ("documento", "sha256", "entrega", "fim")]
            assert e["regra"]["unit"] == u["unit"] and e["regra"].get("acoes_por_unit", 3) == sum(u["composicao"].values())


def test_o_levantamento_b2_tem_documento_em_cada_linha_e_a_conta_fecha():
    regras = pl.read_csv(B2_PASTA / "regras_a_documentar.csv", infer_schema_length=0)
    est = {e["company_id"]: e for e in cap.ler_estruturais(REGRAS)["regras"]}
    for r in regras.iter_rows(named=True):
        assert [r[c] for c in ("documento", "entrega", "sha256")] == [est[r["company_id"]][c] for c in ("documento", "entrega", "sha256")]
    linhas = pl.read_csv(B2_PASTA / "linhas_para_o_registro.csv", infer_schema_length=0)
    assert dict(linhas.group_by("destino").len().iter_rows()) == {"ja_na_2_25": 39, "registrada": 4, "regra": 4, "fica_com_valor": 2}
    assert linhas["documento"].null_count() == 0
    indice = {r["documento"]: r for r in pl.read_csv(B2_PASTA / "indice_documentos.csv", infer_schema_length=0).iter_rows(named=True)}
    raw = pl.read_parquet(SAIDA_FF3_20261016).select("company_id", "ano_mes", "finalidade", "me_documental", "p_ON", "q_ON", "doc_ON")
    # as 40 que esperavam a FF3 2.25: 39 ela já lê certo, e a 025747 de 2026-02 fica como está
    j = linhas.filter((pl.col("destino") == "ja_na_2_25") | ((pl.col("company_id") == "BR_CVM_025747") & (pl.col("ano_mes") == "2026-02"))).join(raw, on=["company_id", "ano_mes", "finalidade"], how="left")
    assert j.height == 40
    # nenhuma outra linha lê a mesma quantidade errada do mesmo documento, mensal ou de dezembro (na 025747 o documento está certo, só ficou velho)
    lidas = j.filter(pl.col("doc_ON").is_not_null() & (pl.col("company_id") != "BR_CVM_025747")).select("company_id", "doc_ON", "q_ON").unique()
    iguais = raw.join(lidas, on=["company_id", "doc_ON", "q_ON"], how="semi").select("company_id", "ano_mes", "finalidade")
    assert iguais.join(linhas, on=["company_id", "ano_mes", "finalidade"], how="anti").rows() == []
    for r in j.iter_rows(named=True):
        ids, shas = re.findall(r"(?:^| \| )(?:FRE|ITR|DFP|IPE) (\d+)", r["documento"]), r["sha256"].split(" | ")
        assert ids and shas[:len(ids)] == [indice[i]["sha256"] for i in ids] and len(shas) == r["documento"].count(" | ") + 1 and all(cap.SHA.fullmatch(s) for s in r["sha256"].split(" | "))
        assert r["data_prova"] == max(indice[i]["entrega"] for i in ids)
        assert (r["antes"] is None) == (r["me_documental"] is None)
        if r["antes"] is not None:
            assert float(r["antes"]) == pytest.approx(r["me_documental"], rel=1e-9)
        if r["quantidade_ON"] is not None and r["company_id"] != "BR_CVM_008672":  # a Iguatemi soma a PN pela unit
            assert float(r["depois_documental"]) == pytest.approx(float(r["quantidade_ON"]) * r["p_ON"], rel=1e-9)


def test_a_regra_da_gol_no_registro_reproduz_a_v12_3_sobre_a_saida_bruta_e_o_erro_provado_cobre_o_resto():
    """GOL (14/12/2026, cartão "Fração do estatuto"): a ON sem pregão próprio vale PN/35 desde o estatuto de 23/03/2015. Sobre a saída bruta do FF3 de
    16/10, com as 17 linhas do erro provado da GOL fora (13 de 2015-03 a 2016-03, com a ON de antes do desdobramento na linha, e 4 de 2025-07 a 2025-10), a regra
    muda só 2016-04 a 2026-05, igual à v15 (que tem a camada v12.3) em todos os meses."""
    est = cap.ler_estruturais(REGRAS)
    gol = [e for e in est["regras"] if e["company_id"] == "BR_CVM_019569"]
    assert len(gol) == 1 and gol[0]["regra"] == REGRAS_V12["BR_CVM_019569"] and gol[0]["entrega"] == gol[0]["vigencia"] == "2015-03-23"
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0).filter(pl.col("company_id") == "BR_CVM_019569")
    assert dict(reg.group_by("camada").len().iter_rows()) == {CONFERENCIA_GOL: 4, CONFERENCIA_E6E: 13}
    # 2015-03 a 2016-03: ON e PN em circulação do documento (E6f), com as PN novas desde a homologação de 04/09/2015 (+23% a partir de 2015-09)
    e6e = reg.filter(pl.col("camada") == CONFERENCIA_E6E).with_columns((pl.col("depois").cast(pl.Float64) / pl.col("antes").cast(pl.Float64) - 1).alias("v"))
    assert (e6e["ano_mes"].min(), e6e["ano_mes"].max()) == ("2015-03", "2016-03") and e6e.filter(pl.col("ano_mes") >= "2015-09")["v"].min() > 0.22
    fix, casos = cap.estruturais_base_inteira(pl.read_parquet(SAIDA_FF3_20261016), {"regras": gol, "pendentes": []}, {(*x, "mensal") for x in reg.select("company_id", "ano_mes").iter_rows()})
    assert casos.height == 0  # a ata de 23/03/2015 é a vigencia: a linha de 12/2014 é de antes do desdobramento e não vai à curadoria
    dez, fix = (fix.filter(pl.col("finalidade") == f) for f in (cap.DEZEMBRO, "mensal"))
    # a dezembro_formacao (22/12/2026): de 2015 a 2025, com a ON a 1/35 da PN; 2014-12 (a = 30/06/2015) é de antes do desdobramento e não muda
    assert dez["ano_mes"].to_list() == [f"{y}-12" for y in range(2015, 2026)]
    assert dez.filter(pl.col("ano_mes") == "2019-12")["@depois"].item() == pytest.approx(12_971_820_784.0, rel=1e-9)
    assert fix.height == 118 and (fix["ano_mes"].min(), fix["ano_mes"].max()) == ("2016-04", "2026-05")
    v15 = pl.read_parquet(TABELA_V15).filter((pl.col("finalidade") == "mensal") & (pl.col("company_id") == "BR_CVM_019569")).select("ano_mes", pl.col("me_documental").alias("v15"))
    j = fix.join(v15, on="ano_mes")
    assert j.height == 118 and ((j["@depois"] - j["v15"]).abs() <= 1e-9 * j["v15"].abs()).all()


def test_a_estrutura_vale_na_dezembro_formacao_pela_data_que_a_linha_prova():
    """Achado da FF3 2.25 (22/12/2026): a estrutura só alcançava a mensal. Nos direitos econômicos a estrutura tem de estar em vigor em d (preço e
    quantidade de dezembro); na classe a somar, que a própria linha mostra, basta a prova entregue em a (30 de junho)."""
    def dez(ano, me, **extra):
        return _mn(f"{ano}-12", date(ano, 12, 30), me, finalidade=cap.DEZEMBRO, **extra) | {"a": date(ano + 1, 6, 30)}

    on = dict(q_ON=10.0, q_PN=1.0, p_PN=35.0, estimada_ON=True, me_ON=350.0, me_PN=35.0)
    e = {"company_id": CID, "documento": "x", "sha256": "a" * 64, "motivo": "m", "entrega": "2020-03-23", "fim": "2022-03-01",
         "regra": REGRAS_V12["BR_CVM_019569"]}
    t = pl.DataFrame([dez(y, 385.0, **on) for y in (2019, 2020, 2021, 2022)] + [_mn("2020-12", date(2020, 12, 30), 385.0, **on)])
    fix, antes = cap.estruturais_base_inteira(t, {"regras": [e], "pendentes": []}, set())
    # 2019-12 (a depois da entrega, d antes) só aponta; 2021-12 (d antes do fim, a depois) ainda vale; 2022-12 depois do fim
    assert fix.select("ano_mes", "finalidade", "@depois").rows() == [("2020-12", "mensal", 45.0), ("2020-12", cap.DEZEMBRO, 45.0), ("2021-12", cap.DEZEMBRO, 45.0)]
    assert antes.select("ano_mes", "finalidade", "caso").rows() == [("2019-12", cap.DEZEMBRO, "estrutura_sem_vigencia_provada")]
    # vigencia (revisão do PR 146, M2): a estrutura já existia em dezembro e a prova só chegou em março
    fix, antes = cap.estruturais_base_inteira(t, {"regras": [e | {"vigencia": "2019-05-01"}], "pendentes": []}, set())
    assert fix["ano_mes"].to_list() == ["2020-12", "2019-12", "2020-12", "2021-12"] and antes.height == 0
    with pytest.raises(SystemExit, match="vigencia sem entrega"):
        cap.validar_estruturais({"regras": [e | {"vigencia": "2022-03-01"}], "pendentes": []})
    # a unit sem valor na linha também vai à curadoria quando a vigência não está provada
    unit = e | {"entrega": "2020-03-23", "regra": REGRAS_V12["BR_CVM_020257"]}
    u = pl.DataFrame([dez(2019, None, q_ON=2.0, q_PN=1.0, p_ON=None, p_PN=None, estimada_ON=True, estimada_PN=True)])
    fix, antes = cap.estruturais_base_inteira(u, {"regras": [unit], "pendentes": []}, set(), {("TAEE11", date(2019, 12, 30)): 30.0})
    assert fix.height == 0 and antes["caso"].to_list() == ["estrutura_sem_vigencia_provada"]
    fix, _ = cap.estruturais_base_inteira(t, {"regras": [e], "pendentes": []}, {(CID, "2020-12", "mensal")})  # a prova da mensal não segura a de dezembro
    assert fix["finalidade"].to_list() == [cap.DEZEMBRO] * 2
    soma = dict(classe_pn_fora_do_conjunto=200.0, q_PN=0.0, q_PNA=0.0, p_PN=2.0, doc_PN="9", tipo_doc_PN="FRE", pub_PN=date(2020, 3, 1))
    fix, _ = cap.estruturais_base_inteira(_mt(dez(2019, 100.0, **soma)), {"regras": [SCHULZ | {"entrega": "2020-04-04"}], "pendentes": []}, set())
    assert fix.select("ano_mes", "@depois").rows() == [("2019-12", 500.0)]
    # fim entre d e a (M1): vale a estrutura que a linha ainda mostra; se o documento lido já traz a classe no lugar certo, a linha fica como está
    com_fim = {"regras": [SCHULZ | {"entrega": "2013-04-04", "fim": "2020-03-15"}], "pendentes": []}
    fix, _ = cap.estruturais_base_inteira(_mt(dez(2019, 100.0, **soma)), com_fim, set())
    assert fix["@depois"].to_list() == [500.0]
    certo = soma | dict(classe_pn_fora_do_conjunto=None, q_PN=200.0)
    fix, antes = cap.estruturais_base_inteira(_mt(dez(2019, 500.0, **certo)), com_fim, set())
    assert fix.height == 0 and antes.select("ano_mes", "caso", "me_documental").rows() == [("2019-12", cap.FIM_ENTRE_D_E_A, 500.0)]  # não fica calada
    # nos direitos econômicos, a linha cuja quantidade já é a de depois da conversão (sem a classe do preço) não leva a fração
    convertida = dict(q_ON=45.0, q_PN=0.0, p_PN=35.0, estimada_ON=True, me_ON=45.0, me_PN=0.0)
    t = pl.DataFrame([dez(2021, 45.0, **convertida)])
    fix, antes = cap.estruturais_base_inteira(t, {"regras": [e], "pendentes": []}, set())
    assert fix.height == 0 and antes["caso"].to_list() == [cap.FIM_ENTRE_D_E_A]
    # sem fim por perto, a linha sem ação da classe do preço também não mostra a estrutura (a Track & Field de 2020-10): caso, e no mês novo a execução para
    t = pl.DataFrame([_mn("2020-12", date(2020, 12, 30), 45.0, **convertida)])
    fix, antes = cap.estruturais_base_inteira(t, {"regras": [e], "pendentes": []}, set())
    assert fix.height == 0 and antes.select("caso", "me_documental").rows() == [(cap.SEM_CLASSE_DO_PRECO, 45.0)]


def test_direitos_economicos_param_se_a_classe_ganha_preco_proprio_e_terminam_no_fim():
    linha = dict(q_ON=10.0, q_PN=1.0, p_PN=35.0, estimada_ON=True, me_ON=350.0, me_PN=35.0)
    e = {"company_id": CID, "documento": "x", "sha256": "a" * 64, "motivo": "m", "entrega": "2020-01-01", "fim": "2026-09-15",
         "regra": REGRAS_V12["BR_CVM_019569"]}
    t = pl.DataFrame([_mn("2026-08", date(2026, 8, 31), 385.0, **linha), _mn("2026-09", date(2026, 9, 30), 385.0, **linha)])
    fix, _ = cap.estruturais_base_inteira(t, {"regras": [e], "pendentes": []}, set())
    assert fix.select("ano_mes", "@depois").rows() == [("2026-08", 35.0 + 10.0)]  # 10 ON valem 10/35 PN; 2026-09 depois do fim
    with pytest.raises(SystemExit, match="estrutura contradita"):
        cap.estruturais_base_inteira(t.with_columns(pl.lit(False).alias("estimada_ON")), {"regras": [e], "pendentes": []}, set())


# --- controle da tesouraria em escala trocada (decisão do pesquisador de 08/12/2026, "Registrar e criar controle") ----------------------------------

def test_as_linhas_da_triagem_20a50_sao_as_da_auditoria_e_batem_com_a_capitalizacao():
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    tri = reg.filter(pl.col("camada") == TRIAGEM_20A50)
    fonte = pl.read_csv(TRIAGEM_PASTA / "erro_provado_proposto.csv", infer_schema_length=0)
    assert tri.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and tri.height == 11
    cap.validar_erro_provado(tri)
    # o antes é o me_documental mensal da v15.3 (e de todas as tabelas seguintes): a correção casa na base inteira
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = tri.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0
    assert (j["depois"] > j["antes"]).all()  # tirar ações que não existem só baixa o valor; a correção sobe


def test_as_linhas_da_conferencia_o_sao_as_do_pc_e_batem_com_a_v15_3():
    """Decisão do pesquisador (10/12/2026, cartão "Registrar como erro provado"): a quantidade desmentida pelo documento na trava da liquidez.
    Ficam as 9 com efeito material (011070 2015-09, 014605 2016-11 a 2017-02, 000094 2016-12 a 2017-03)."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    o = reg.filter(pl.col("camada") == CONFERENCIA_O)
    fonte = pl.read_csv(CONFERENCIA_O_PASTA / "erro_provado_proposto.csv", infer_schema_length=0)
    assert o.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and o.height == 9
    assert sorted(set(o["company_id"])) == ["BR_CVM_000094", "BR_CVM_011070", "BR_CVM_014605"]
    cap.validar_erro_provado(o)
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = o.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0


def test_as_linhas_da_conferencia_o3_sao_as_do_pc_e_batem_com_a_v15_3():
    """Conferência O3 (10/12/2026), com documentos do RAD: 014451 de 2015-10 a 2016-04 (capital de antes do aumento homologado em
    23/09/2015) e 008672 de 2017-03 a 2017-05 (ações em tesouraria canceladas). As correções abaixo de 0,01% ficam fora, como na O2."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    o = reg.filter(pl.col("camada") == CONFERENCIA_O3)
    fonte = pl.read_csv(CONFERENCIA_O3_PASTA / "erro_provado_registrado_o3.csv", infer_schema_length=0)
    assert o.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and o.height == 9
    assert sorted(set(o["company_id"])) == ["BR_CVM_008672", "BR_CVM_014451"]
    cap.validar_erro_provado(o)
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = o.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0
    assert (((j["depois"] / j["antes"]) - 1).abs() > 0.001).all()


def test_as_linhas_da_conferencia_p3_sao_as_do_pc_e_batem_com_a_v15_3():
    """Conferência P3 (10/12/2026, decisão do pesquisador, cartão "Registrar e seguir a Kroton"): as PN convertidas em ON por assembleia e ainda
    contadas na linha. 017973 de 2012-12 a 2013-02 (AGE de 30/11/2012, grupamento de 7 para 1: 134.351.938 ON e nenhuma PN) e 008672 em 2018-02
    (AGE de 18/01/2018, 0,9 ON por PN: 87.889.174 ON)."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P3)
    fonte = pl.read_csv(CONFERENCIA_P3_PASTA / "erro_provado_proposto_p3.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 4
    assert p.select("company_id", "ano_mes").rows() == [("BR_CVM_017973", "2012-12"), ("BR_CVM_017973", "2013-01"), ("BR_CVM_017973", "2013-02"),
                                                         ("BR_CVM_008672", "2018-02")]
    cap.validar_erro_provado(p)
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = p.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0
    assert (((j["depois"] / j["antes"]) - 1).abs() > 0.01).all()


def test_as_linhas_da_conferencia_p3b_sao_as_do_pc_e_batem_com_a_v15_3():
    """Conferência P3b (10/12/2026, cartão "Registrar e seguir a Kroton"): os meses vizinhos da Kroton. 2012-10 e 2012-11 sem as ações emitidas
    na incorporação das holdings da Unopar (01/10/2012), +11,7%; 2013-03 e 2013-04 com as PN extintas em 30/11/2012 ao preço da ON, −54,0%."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P3B)
    fonte = pl.read_csv(CONFERENCIA_P3B_PASTA / "erro_provado_proposto_p3b.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 4
    assert p["ano_mes"].to_list() == ["2012-10", "2012-11", "2013-03", "2013-04"] and set(p["company_id"]) == {"BR_CVM_017973"}
    cap.validar_erro_provado(p)
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = p.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0
    assert (((j["depois"] / j["antes"]) - 1).abs() > 0.1).all()


def test_as_linhas_da_conferencia_p3c_sao_as_do_pc_e_batem_com_a_v15_3():
    """Conferência P3c (10/12/2026, cartão "Registrar e seguir a Kroton"): 2012-03 e 2012-04 com as quantidades de 2011; a oferta de 05/03/2012
    está na versão 21 do FRE de 2011, entregue em 12/03/2012 (RAD): 355.089.922 ON e 488.231.433 PN, +94,5%."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P3C)
    fonte = pl.read_csv(CONFERENCIA_P3C_PASTA / "erro_provado_proposto_p3c.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 2
    assert p["ano_mes"].to_list() == ["2012-03", "2012-04"] and set(p["company_id"]) == {"BR_CVM_017973"}
    cap.validar_erro_provado(p)
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = p.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0
    assert (((j["depois"] / j["antes"]) - 1).abs() > 0.5).all()


def test_as_linhas_da_conferencia_p4b_sao_as_do_pc_e_batem_com_a_v15_3():
    """Conferência P4b (10/12/2026, cartão "Registrar as 12, preço da linha"): 014605 de 2017-03 a 2018-02 sem o aumento homologado em
    24/11/2016 (FRE 74949 v13: 73.478.111 ON e 139.432.535 PN), +25,00%; a mesma base das linhas de 2016-11 a 2017-02 da camada O."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P4B)
    fonte = pl.read_csv(CONFERENCIA_P4B_PASTA / "erro_provado_proposto_p4b.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 12
    assert set(p["company_id"]) == {"BR_CVM_014605"} and p["ano_mes"].min() == "2017-03" and p["ano_mes"].max() == "2018-02"
    cap.validar_erro_provado(p)
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = p.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0
    assert (((j["depois"] / j["antes"]) - 1.25).abs() < 0.001).all()


def test_as_linhas_da_conferencia_p7_sao_as_do_pc_e_batem_com_a_v15_3():
    """Conferência P7 (11/12/2026): 008605 de 2016-07 a 2017-01 com a quantidade de antes do grupamento de 30 para 1 de 27/04/2016 e o preço
    de depois; o FRE ref 2016 entregue até cada mês (v1, v2, v3) já trazia 69.448/138.896 e, desde 14/10/2016, 80.448/160.896."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P7)
    fonte = pl.read_csv(CONFERENCIA_P7_PASTA / "erro_provado_proposto_p7.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 7
    assert set(p["company_id"]) == {"BR_CVM_008605"} and p["ano_mes"].min() == "2016-07" and p["ano_mes"].max() == "2017-01"
    cap.validar_erro_provado(p)
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = p.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0
    # a quantidade nova é a antiga dividida por 30 (até 2016-09) ou a do aumento de 14/10/2016, com o mesmo preço da linha
    fator = j["depois"] / j["antes"]
    assert ((fator[:3] - 1 / 30).abs() < 1e-9).all() and ((fator[3:] - 241344 / 6250320).abs() < 1e-9).all()


def test_as_linhas_da_conferencia_p8_sao_as_do_pc_e_batem_com_a_v15_3():
    """Conferência P8 (11/12/2026): 021440 com a quantidade do ITR de 30/09/2022 sem o aumento de 27/10/2022, o grupamento de 8 para 1 de
    14/12/2022 e o aumento de 08/02/2023; quantidade do FRE ref 2022 entregue até cada mês (v5, v7, v9, v12). A 2023-03 fica fora (nula na v15.3)."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P8)
    fonte = pl.read_csv(CONFERENCIA_P8_PASTA / "erro_provado_proposto_p8.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 5
    assert set(p["company_id"]) == {"BR_CVM_021440"} and p["ano_mes"].to_list() == ["2022-11", "2022-12", "2023-01", "2023-02", "2023-04"]
    cap.validar_erro_provado(p)
    m = pl.read_parquet(LINHA_BASE_V15_3).filter(pl.col("finalidade") == "mensal").select("company_id", "ano_mes", "me_documental")
    j = p.with_columns(pl.col("antes", "depois").cast(pl.Float64)).join(m, on=["company_id", "ano_mes"], how="left")
    assert j.filter((pl.col("me_documental") - pl.col("antes")).abs() > 0.01).height == 0
    fator = (j["depois"] / j["antes"]).to_list()
    assert all(abs(f - 848591865 / 68851000) < 1e-3 for f in fator[:3]) and all(abs(f - 113426924 / 68851000) < 1e-3 for f in fator[3:])


def test_as_linhas_da_conferencia_p12b_sao_as_do_pc():
    """Conferência P12b (11/12/2026, cartão "Registrar como erro provado"): com a composição das units do FRE (RNEW11, ALUP11), a quantidade da
    linha desmentida pelo FRE vigente vezes o preço por ação da unit. 021636 2016-06 e 2016-12 encadeiam a camada única A (o antes é o depois dela)."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P12B)
    fonte = pl.read_csv(CONFERENCIA_P12B_PASTA / "erro_provado_proposto_p12b.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 10
    assert sorted(p.select("company_id", "ano_mes").rows()) == [("BR_CVM_021490", "2016-09")] + [
        ("BR_CVM_021636", m) for m in ("2016-06", "2016-07", "2016-08", "2016-09", "2016-10", "2016-11", "2016-12", "2017-01", "2017-02")]
    cap.validar_erro_provado(p)
    cap.validar_erro_provado(reg)


def test_as_linhas_da_conferencia_p14_sao_as_do_pc_e_encadeiam_a_v15_3():
    """Conferência P14 (11/12/2026): 025259 de 2020-11 a 2021-02 com 195.468.382 ON depois do IPO de 05/11/2020 (FRE ref 2020 v4, entregue em
    27/11/2020); a correcao_v15_3 tinha parado na posição de 30/09. Cada linha encadeia a correcao_v15_3 (o antes é o depois dela), +30,7%."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P14)
    fonte = pl.read_csv(CONFERENCIA_P14_PASTA / "erro_provado_proposto_p14.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 4
    assert p.select("company_id", "ano_mes").rows() == [("BR_CVM_025259", m) for m in ("2020-11", "2020-12", "2021-01", "2021-02")]
    v15 = reg.filter(pl.col("camada") == "correcao_v15_3").select("company_id", "ano_mes", pl.col("depois").alias("d15"))
    j = p.join(v15, on=["company_id", "ano_mes"]).with_columns(pl.col("antes", "depois", "d15").cast(pl.Float64))
    assert j.height == 4 and (j["antes"] == j["d15"]).all() and all(abs(f - 195468382 / 149533000) < 1e-3 for f in (j["depois"] / j["antes"]))
    cap.validar_erro_provado(reg)


def test_as_linhas_da_conferencia_p16_sao_as_do_pc():
    """Conferência P16 (11/12/2026): Bemobi (025500) de 2021-02 a 2021-04 com 18,3 bi de ON do ITR 3T20, de antes do grupamento de 13/10/2020 e da
    oferta de 08/02/2021; o FRE entregue no mês dá 90.909.092 ON: depois = 90.909.092 x o preço da linha (-99,5%)."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P16)
    fonte = pl.read_csv(CONFERENCIA_P16_PASTA / "erro_provado_proposto_p16.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 3
    assert p.select("company_id", "ano_mes").rows() == [("BR_CVM_025500", m) for m in ("2021-02", "2021-03", "2021-04")]
    assert all(abs(f / 90909092 * 18339103855 - 1) < 1e-6 for f in (p["depois"].cast(pl.Float64) / p["antes"].cast(pl.Float64)))
    cap.validar_erro_provado(reg)


def test_as_linhas_da_conferencia_p18_sao_as_do_pc():
    """Conferência P18 (11/12/2026): Sequoia (025160) de 2020-10 a 2020-12 com 4.942.408.361 ON do ITR 2T20, de antes do grupamento 50:1 (AGE de
    15/09/2020) e da oferta de 05/10/2020; o FRE entregue no mês (v3, v4, v5) dá 126.918.336 ON: depois = 126.918.336 x o preço da linha."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_P18)
    fonte = pl.read_csv(CONFERENCIA_P18_PASTA / "erro_provado_proposto_p18.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 3
    assert p.select("company_id", "ano_mes").rows() == [("BR_CVM_025160", m) for m in ("2020-10", "2020-11", "2020-12")]
    assert all(abs(f / 126918336 * 4942408361 - 1) < 1e-6 for f in (p["depois"].cast(pl.Float64) / p["antes"].cast(pl.Float64)))
    cap.validar_erro_provado(reg)


def test_as_linhas_da_conferencia_q1_sao_as_do_pc():
    """Conferência Q1 (11/12/2026): Renova (021636) em 2013-08 sem o aumento de 12/08/2013 e as conversões de ON em PN; de 2015-12 a 2016-04 com a
    divisão entre as classes de antes da conversão de 18/12/2015 (o total certo). Depois = quantidade do documento x o preço por ação da RNEW11
    (unit / 3), como na P12b; a linha dezembro_formacao de 2015-12 vai ao registro de dezembro."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_Q1)
    fonte = pl.concat([pl.read_csv(CONFERENCIA_Q1_PASTA / "erro_provado_proposto_q1.csv", infer_schema_length=0),
                       pl.read_csv(CONFERENCIA_Q1_PASTA.parent / "passo5/erro_provado_regra_a_proposto.csv", infer_schema_length=0),
                       pl.read_csv(CONFERENCIA_Q1_PASTA.parent / "passo5/erro_provado_008605_proposto.csv", infer_schema_length=0)])
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 14
    assert p.select("company_id", "ano_mes").rows()[:6] == [("BR_CVM_021636", m) for m in ("2013-08", "2015-12", "2016-01", "2016-02", "2016-03", "2016-04")]
    # regra A (decisões de 11/12/2026, "Conta, desde a homologação" e "Date of the act"): a linha entre a deliberação e a ata que homologa já
    # contava as ações do aumento; depois = (quantidade da linha - ações do aumento, pela ata) x o preço da linha
    assert p.select("company_id", "ano_mes").rows()[6:10] == [("BR_CVM_019305", "2017-05"), ("BR_CVM_021342", "2013-05"), ("BR_CVM_021342", "2013-06"),
                                                              ("BR_CVM_020478", "2015-05")]
    # 008605 (cartão "New quantity x 23.00"): as 122.190.540 ON e 160.896 PN da ata do Conselho de 06/09/2022 ao último negócio até o fim do mês
    assert p.select("company_id", "ano_mes").rows()[10:] == [("BR_CVM_008605", f"2022-{m}") for m in ("09", "10", "11", "12")]
    cap.validar_erro_provado(reg)
    dez = pl.read_csv(REGRAS / cap.ERRO_PROVADO_DEZEMBRO, infer_schema_length=0).filter(pl.col("camada") == CONFERENCIA_Q1)
    fonte = pl.concat([pl.read_csv(CONFERENCIA_Q1_PASTA / "erro_provado_dezembro_proposto_q1.csv", infer_schema_length=0),
                       pl.read_csv(CONFERENCIA_Q1_PASTA.parent / "passo5/erro_provado_dezembro_regra_a_proposto.csv", infer_schema_length=0),
                       pl.read_csv(CONFERENCIA_Q1_PASTA.parent / "passo5/erro_provado_dezembro_008605_proposto.csv", infer_schema_length=0)])
    assert dez.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and dez.select("company_id", "ano_mes").rows() == [
        ("BR_CVM_021636", "2015-12"), ("BR_CVM_019623", "2019-12"), ("BR_CVM_020354", "2012-12"), ("BR_CVM_020354", "2014-12"), ("BR_CVM_008605", "2022-12")]


def test_as_linhas_da_conferencia_q2_sao_as_do_pc():
    """Conferência Q2 (12/12/2026, caso inverso da regra A, decisões de 11/12/2026 "Conta, desde a homologação", "Date of the act" e "Ler as atas
    dos 514 aumentos"): a linha mensal posterior à ata que homologou o aumento ainda não contava as ações dele. Depois = quantidade com o aumento
    (a da ata) x o preço da linha, só em companhias de uma classe; as de dezembro já traziam a quantidade de depois."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_Q2)
    fonte = pl.read_csv(CONFERENCIA_Q2_PASTA / "erro_provado_lotetodos.csv", infer_schema_length=0)
    # CVC 2021-08 saiu (13/12/2026, cartão "Contar desde a entrega"): o preço do mês é de antes da entrega das ações novas (E9e)
    fonte = fonte.filter(~((pl.col("company_id") == "BR_CVM_023310") & (pl.col("ano_mes") == "2021-08")))
    # 022500 2016-01 saiu pela mesma regra (24/12/2026): homologação em 29/01 às 18h e primeiro pregão das ações novas em 02/02/2016
    fonte = fonte.filter(~((pl.col("company_id") == "BR_CVM_022500") & (pl.col("ano_mes") == "2016-01")))
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 126 and p["company_id"].n_unique() == 35
    assert (p["depois"].cast(pl.Float64) > p["antes"].cast(pl.Float64)).all()  # sempre faltavam ações
    cap.validar_erro_provado(reg)


def test_as_linhas_e_os_documentos_da_conferencia_t1_sao_os_do_pc():
    """Conferência T1 (11/12/2026): três provas por documento (composição, balanço, FRE do RAD). As 17 linhas de escala trocada vão ao registro; das
    136 tesourarias certas, entram as 92 com balanço ou FRE; as 44 certas só pela composição (vizinhos ITR/DFP, o mesmo hábito de digitação pode
    se repetir) esperam a nota explicativa."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_T1)
    fonte = pl.read_csv(CONFERENCIA_T1_PASTA / "erro_provado_proposto_t1.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 17
    assert set(p["company_id"]) == {"BR_CVM_016390", "BR_CVM_019615", "BR_CVM_022055", "BR_CVM_022454"}
    assert p["motivo"].str.contains("tesouraria").all() and (p["depois"].cast(pl.Float64) > p["antes"].cast(pl.Float64)).all()
    cap.validar_erro_provado(reg)
    _, conferidos = _regras()
    conf = {(e["company_id"], e["documento"]): e for e in conferidos[cap.TESOURARIA_CONFERIDA] if "conferência T1" in e["motivo"]}
    prop = json.loads((CONFERENCIA_T1_PASTA / "tesouraria_conferida_proposta.json").read_text("utf8"))[cap.TESOURARIA_CONFERIDA]
    fracos = json.loads((CONFERENCIA_T1_PASTA / "tesouraria_conferida_so_composicao_t1.json").read_text("utf8"))["documentos"]
    assert len(prop) == 136 and len(conf) == 92 and len(fracos) == 44
    assert {(e["company_id"], e["documento"]) for e in prop} == set(conf) | {(e["company_id"], e["documento"]) for e in fracos}
    assert all(conf[(e["company_id"], e["documento"])] == e for e in prop if (e["company_id"], e["documento"]) in conf)
    assert {e["company_id"] for e in fracos} == {"BR_CVM_002437", "BR_CVM_011991", "BR_CVM_016616", "BR_CVM_027910"}


def test_as_linhas_e_os_documentos_da_conferencia_t2_sao_os_do_pc():
    """Conferência T2 (12/12/2026, leitura no RAD): das 44 certas só pela composição, a CEG (016616, 12.206 ON e não 12.206 mil) e a Wetzel (011991,
    107 ON e 217 PN) estavam em escala trocada; Celgpar (021393) com tesouraria zero; Metisa (008753) pela posição mais recente entregue; Oi
    (011312) pela DFP 2018; e o erro contrário (tesouraria mil vezes menor) de 019909, 020044, 019100 e 025070. 19 documentos certos."""
    reg = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    p = reg.filter(pl.col("camada") == CONFERENCIA_T2)
    fonte = pl.read_csv(CONFERENCIA_T2_PASTA / "erro_provado_proposto_t2.csv", infer_schema_length=0)
    assert p.write_csv() == fonte.select(cap.ERRO_PROVADO_COLUNAS).write_csv() and p.height == 227
    assert dict(p.group_by("company_id").len().iter_rows()) == {
        "BR_CVM_008753": 11, "BR_CVM_011312": 3, "BR_CVM_011991": 21, "BR_CVM_016616": 73, "BR_CVM_019100": 12, "BR_CVM_019909": 3,
        "BR_CVM_020044": 3, "BR_CVM_021393": 97, "BR_CVM_025070": 4}
    assert p["motivo"].str.contains("tesouraria").all()
    cap.validar_erro_provado(reg)
    _, conferidos = _regras()
    conf = {(e["company_id"], e["documento"]): e for e in conferidos[cap.TESOURARIA_CONFERIDA]}
    prop = json.loads((CONFERENCIA_T2_PASTA / "tesouraria_conferida_proposta_t2.json").read_text("utf8"))[cap.TESOURARIA_CONFERIDA]
    # 111 das conferências T1 e T2 e 66 documentos da FF3 2.25, lidos em 24/12/2026, mais 2 da rodada definitiva
    assert len(prop) == 19 and len(conf) == 111 + 66 + 2 and all(conf[(e["company_id"], e["documento"])] == e for e in prop)
    de_2_25 = json.loads((ROOT / "versionado/audits/tesouraria_conferida_20261224/tesouraria_conferida.json").read_text("utf8"))
    assert len(de_2_25) == 66 and all(conf[(e["company_id"], e["documento"])] == e for e in de_2_25)
    definitiva = json.loads((ROOT / "versionado/audits/tesouraria_conferida_20261224/tesouraria_conferida_definitiva.json").read_text("utf8"))
    assert len(definitiva) == 2 and all(conf[(e["company_id"], e["documento"])] == e for e in definitiva)
    # nenhum documento da CEG nem da Wetzel ficou como conferido
    assert not {c for c, _ in conf} & {"BR_CVM_016616", "BR_CVM_011991"}


def test_controle_da_tesouraria_acha_os_documentos_da_triagem_e_para_nos_nao_conferidos(tmp_path):
    base = pl.read_parquet(LINHA_BASE_V15_3)
    sus = cap.tesouraria_escala_suspeita(base)
    docs = set(sus.select("company_id", "documento").unique().iter_rows())
    assert ("BR_CVM_006505", "107539") in docs and ("BR_CVM_016101", "145879") in docs and ("BR_CVM_016101", "155755") in docs
    # com o vizinho de outra grandeza (auditoria de 08/12/2026), entram o meio das sequências (Grendene ITR 3T19, 88803) e a tesouraria sem referência
    assert ("BR_CVM_019615", "88803") in docs and ("BR_CVM_021393", "16548") in docs
    # piso de 2% das emitidas (decisão do pesquisador de 08/12/2026): 150 documentos de 30 companhias na linha-base da v15.3
    assert len(docs) == 150 and len({c for c, _ in docs}) == 30
    assert {"BR_CVM_006505", "BR_CVM_011312", "BR_CVM_011991", "BR_CVM_016101", "BR_CVM_016390", "BR_CVM_019615", "BR_CVM_019909", "BR_CVM_021180",
            "BR_CVM_021393", "BR_CVM_022357", "BR_CVM_022454", "BR_CVM_027677", "BR_CVM_027910"} <= {c for c, _ in docs}
    reg = cap.ler_erro_provado(REGRAS)
    _, conferidos = _regras()
    # com as conferências T1 e T2 (11-12/2026) a linha-base da v15.3 não para mais
    r2 = cap.conferir_tesouraria_escala(base, reg, conferidos)
    assert r2.height == sus.height and dict(r2.group_by("resolvida_por").len().iter_rows()) == {
        f"erro_provado:{TRIAGEM_20A50}": 11, "erro_provado:correcao_auditoria": 1, "erro_provado:unica_A": 1, f"erro_provado:{CONFERENCIA_T1}": 17,
        f"erro_provado:{CONFERENCIA_T2}": 225, f"erro_provado:{CONFERENCIA_E5D}": 36, cap.TESOURARIA_CONFERIDA: 391}
    # o estado depois da T1, antes da T2: sem as 227 linhas da T2 e sem os 19 documentos que ela conferiu
    prop_t2 = {(e["company_id"], e["documento"]) for e in json.loads((CONFERENCIA_T2_PASTA / "tesouraria_conferida_proposta_t2.json").read_text("utf8"))[
        cap.TESOURARIA_CONFERIDA]}
    reg = reg.filter(~pl.col("camada").is_in([CONFERENCIA_T2, CONFERENCIA_E5D]))  # a E5d (14/12/2026) vem depois da T2
    conferidos = conferidos | {cap.TESOURARIA_CONFERIDA: [e for e in conferidos[cap.TESOURARIA_CONFERIDA]
                                                           if (e["company_id"], e["documento"]) not in prop_t2]}
    with pytest.raises(cap.TesourariaEscalaSuspeita) as e:
        cap.conferir_tesouraria_escala(base, reg, conferidos)
    falta = e.value.lista
    # as 11 linhas do registro resolvem Casas Bahia e Gafisa, e as 17 da conferência T1 Grendene, TAM, T4F e 022055; o resto espera a leitura
    assert not falta["company_id"].is_in(["BR_CVM_006505", "BR_CVM_016101", "BR_CVM_019615", "BR_CVM_016390", "BR_CVM_022454", "BR_CVM_022055"]).any()
    # mais duas linhas com correção da própria tesouraria em camadas anteriores (002437 2025-12, auditoria; 019100 2017-03, única) e os 92
    # documentos conferidos pela T1 com balanço ou FRE: param 330 linhas de 9 companhias (as 188 sem prova ou de outra causa e as 142 só pela composição)
    assert falta.height == 330 and falta["company_id"].n_unique() == 9
    # documento lido e certo (tesouraria_conferida) resolve; sem motivo é recusado
    pend = falta.select("company_id", "documento").unique().rows()
    conf = conferidos | {cap.TESOURARIA_CONFERIDA: conferidos[cap.TESOURARIA_CONFERIDA] + [{"company_id": c, "documento": d, "motivo": "teste"}
                                                                                           for c, d in pend]}
    cap.validar_conferidos(conf)
    r = cap.conferir_tesouraria_escala(base, reg, conf)
    assert r.height == sus.height and dict(r.group_by("resolvida_por").len().iter_rows()) == {
        f"erro_provado:{TRIAGEM_20A50}": 11, "erro_provado:correcao_auditoria": 1, "erro_provado:unica_A": 1, f"erro_provado:{CONFERENCIA_T1}": 17,
        cap.TESOURARIA_CONFERIDA: sus.height - 30}
    with pytest.raises(SystemExit, match="sem documento ou motivo"):
        cap.validar_conferidos(conferidos | {cap.TESOURARIA_CONFERIDA: [{"company_id": "BR_CVM_011991", "documento": "94067"}]})
    # só os meses depois de desde
    assert cap.conferir_tesouraria_escala(base, reg, conferidos, "2026-12").height == 0


def _tesouraria_em_sequencia(valores, emitidas=1e9):
    return pl.DataFrame([{"company_id": "X", "ano_mes": f"2024-{i + 1:02d}", "finalidade": "mensal", "doc_ON": str(100 + i), "tes_ON": float(t),
                          "emitidas_ON": emitidas} for i, t in enumerate(valores)])


@pytest.mark.parametrize("valores, suspeitos", [
    ([300e3, 300e6, 300e3], ["101"]),                                  # um documento errado entre dois certos
    ([300e3, 300e6, 310e6, 320e6, 330e6, 300e3], ["101", "102", "103", "104"]),  # a sequência de errados é pega inteira, não só as pontas
    ([0, 0, 300e6, 310e6], ["102", "103"]),                            # a primeira tesouraria já na escala errada: sem referência e acima do limite
    ([80e6, 81e6, 82e6], []),                                          # tesouraria estável abaixo do limite sem referência
    ([1e6, 5e6, 20e6, 60e6, 90e6], []),                                # tesouraria que cresce aos poucos não é troca de escala
    ([30e3, 30e6, 30e3], ["101"]),                                     # 3% das emitidas: acima do piso de 2% (decisão de 08/12/2026)
    ([10e3, 10e6, 10e3], []),                                          # abaixo de TES_FRACAO_MIN das emitidas
])
def test_controle_da_tesouraria_pega_sequencia_e_primeira_tesouraria(valores, suspeitos):
    assert cap.tesouraria_escala_suspeita(_tesouraria_em_sequencia(valores))["documento"].to_list() == suspeitos


def test_controle_da_tesouraria_so_resolve_com_linha_do_registro_sobre_a_tesouraria():
    base = _tesouraria_em_sequencia([300e3, 300e6, 300e3])
    def reg(motivo):
        return pl.DataFrame([{"company_id": "X", "ano_mes": "2024-02", "antes": 1.0, "depois": 2.0, "documento": "d", "sha256": "s", "motivo": motivo,
                              "camada": "teste"}])
    with pytest.raises(cap.TesourariaEscalaSuspeita):  # uma linha do registro sobre outro erro do mesmo mês não resolve
        cap.conferir_tesouraria_escala(base, reg("preco_em_escala_errada: outro erro"), {})
    r = cap.conferir_tesouraria_escala(base, reg("tesouraria_em_unidades_lida_como_milhares: ITR lido"), {})
    assert r["resolvida_por"].to_list() == ["erro_provado:teste"]


def test_controle_da_tesouraria_grava_a_lista_e_a_base_inteira_para_sem_a_pasta_de_saida(tmp_path):
    regras = _regras_ate(tmp_path / "regras", (*CAMADAS_COPIADAS, TRIAGEM_20A50))
    with pytest.raises(SystemExit, match="tesouraria em escala trocada"):
        cap.executar_base_inteira("bi", LINHA_BASE_V15_3, regras, tmp_path / "s", meses_cobertura=["2026-09"], sem_teste_c=True, raiz=ROOT,
                                  sem_liquidez_classe=True)
    lista = pl.read_csv(tmp_path / "s.tesouraria_escala_suspeita.csv", infer_schema_length=0)
    assert list(lista.columns) == list(cap.TESOURARIA_ESCALA_SCHEMA) and lista.height > 0
    assert not lista["company_id"].is_in(["BR_CVM_006505", "BR_CVM_016101"]).any()
    assert not (tmp_path / "s").exists() and not (tmp_path / "s.parcial").exists()


def test_toda_linha_do_erro_provado_tem_a_data_da_prova():
    # decisão do pesquisador de 13/12/2026 (cartão "Corrige, com a data da prova"): a data fica gravada, a correção continua no mês
    reg, dez = cap.ler_erro_provado(REGRAS), cap.ler_erro_provado_dezembro(REGRAS)
    datas = cap.ler_erro_provado_datas(REGRAS, reg, dez)
    assert datas.height == reg.height + dez.height


def test_data_da_prova_ausente_ou_sobrando_para(tmp_path):
    reg = pl.DataFrame({"company_id": ["BR_CVM_000001"], "ano_mes": ["2015-03"], "camada": ["c"], "documento": ["ITR 1234 (entregue em 2015-05-10)"],
                        "sha256": [""], "motivo": ["m"]})
    vazio = reg.clear()
    linha = {"arquivo": cap.ERRO_PROVADO, "company_id": "BR_CVM_000001", "ano_mes": "2015-03", "camada": "c", "data_prova": "2015-05-10",
             "documentos_datados": "1", "ids_sem_data": "", "sha_linha": cap.sha_linha_erro_provado("ITR 1234 (entregue em 2015-05-10)", "", "m")}
    with pytest.raises(SystemExit, match="ausente"):
        cap.ler_erro_provado_datas(tmp_path, reg, vazio)
    pl.DataFrame([linha]).write_csv(tmp_path / cap.ERRO_PROVADO_DATAS)
    assert cap.ler_erro_provado_datas(tmp_path, reg, vazio).height == 1
    with pytest.raises(SystemExit, match="sem data"):
        cap.ler_erro_provado_datas(tmp_path, pl.concat([reg, reg.with_columns(pl.lit("2015-04").alias("ano_mes"))]), vazio)
    with pytest.raises(SystemExit, match="sem linha no registro"):
        cap.ler_erro_provado_datas(tmp_path, vazio, vazio)
    # a linha do registro que troca de motivo sem trocar de chave
    with pytest.raises(SystemExit, match="sha_linha"):
        cap.ler_erro_provado_datas(tmp_path, reg.with_columns(pl.lit("outro motivo").alias("motivo")), vazio)
    pl.DataFrame([linha | {"data_prova": "10/05/2015"}]).write_csv(tmp_path / cap.ERRO_PROVADO_DATAS)
    with pytest.raises(SystemExit, match="formato"):
        cap.ler_erro_provado_datas(tmp_path, reg, vazio)
    # o texto da linha escreve uma entrega posterior à data gravada: o extrator perdeu um documento (revisão do PR 90, A1)
    pl.DataFrame([linha | {"data_prova": "2015-05-09"}]).write_csv(tmp_path / cap.ERRO_PROVADO_DATAS)
    with pytest.raises(SystemExit, match="entrega escrita"):
        cap.ler_erro_provado_datas(tmp_path, reg, vazio)
    # número citado sem data numa linha sem prova posterior: pode ser o documento posterior (2ª conferência do PR 90, R1)
    reg_mar = reg.with_columns(pl.lit("2015-05").alias("ano_mes"))
    pl.DataFrame([linha | {"ano_mes": "2015-05", "ids_sem_data": "999"}]).write_csv(tmp_path / cap.ERRO_PROVADO_DATAS)
    with pytest.raises(SystemExit, match="sem data"):
        cap.ler_erro_provado_datas(tmp_path, reg_mar, vazio)
    pl.DataFrame([linha | {"ids_sem_data": "999"}]).write_csv(tmp_path / cap.ERRO_PROVADO_DATAS)
    assert cap.ler_erro_provado_datas(tmp_path, reg, vazio).height == 1  # 2015-03 com prova de 2015-05-10: posterior, passa


def test_entregas_escritas_no_texto_do_registro():
    texto = ("ITR 2022-03-31 (114969, entregue em 12/05/2022) | A v2 (94671, 09/07/2020) | FRE 123434 v11 (09/02/2023) | "
             "movimentacao_tesouraria_rad 96890 v4 posição 2019-12-31 entregue 2020-09-08 | aumento aprovado em 2021-06-23 | ITR 1T15 de 2015-03-31")
    assert cap.entregas_escritas(texto) == ["2020-07-09", "2020-09-08", "2022-05-12", "2023-02-09"]


def test_nenhuma_entrega_escrita_no_registro_e_posterior_a_data_da_prova():
    # a condição A1 da revisão do PR 90, sem o PC: o arquivo de datas versionado passa pela trava do texto e pelo sha da linha
    reg, dez = cap.ler_erro_provado(REGRAS), cap.ler_erro_provado_dezembro(REGRAS)
    datas = cap.ler_erro_provado_datas(REGRAS, reg, dez)
    for r in pl.concat([reg, dez]).join(datas, on=["company_id", "ano_mes", "camada"]).iter_rows(named=True):
        escritas = cap.entregas_escritas(r["documento"] + " || " + r["motivo"])
        assert not escritas or escritas[-1] <= r["data_prova"], (r["company_id"], r["ano_mes"], r["camada"])


def test_marca_a_prova_so_na_correcao_aplicada():
    datas = pl.DataFrame({"arquivo": [cap.ERRO_PROVADO, cap.ERRO_PROVADO, cap.ERRO_PROVADO, cap.ERRO_PROVADO_DEZEMBRO, cap.ERRO_PROVADO],
                          "company_id": ["A", "A", "B", "C", "C"], "ano_mes": ["2015-03", "2015-03", "2016-12", "2017-12", "2017-12"],
                          "camada": ["x", "y", "x", "z", "x"], "data_prova": ["2015-03-20", "2015-06-01", "2016-12-31", "2018-04-30", "2017-12-01"]})
    tabela = pl.DataFrame({"company_id": ["A", "A", "A", "B", "B", "C", "C", "D"],
                           "ano_mes": ["2015-02", "2015-03", "2015-03", "2016-12", "2016-12", "2017-12", "2017-12", "2015-03"],
                           "finalidade": ["mensal", "mensal", "dezembro_formacao", "mensal", "dezembro_formacao", "mensal", "dezembro_formacao", "mensal"],
                           "correcao_base_inteira": [None, "A:erro_provado:x+y", None, "A:erro_provado:x",
                                                     "A:dezembro_formacao:herdado_da_mensal:erro_provado:x", None,
                                                     "A:dezembro_formacao:erro_provado:z", "B:recuo_fre"]})
    out = cap.marcar_data_prova(tabela, datas)
    # A 2015-03 de dezembro: o registro alcança, mas a linha não herdou (sem correção aplicada): sem marca; C mensal: já na base, sem marca
    assert out["erro_provado_data_prova"].to_list() == [None, "2015-06-01", None, "2016-12-31", "2016-12-31", None, "2018-04-30", None]
    assert out["erro_provado_prova_posterior"].to_list() == [None, True, None, False, False, None, True, None]
    with pytest.raises(SystemExit, match="sem data da prova"):
        cap.marcar_data_prova(tabela.with_columns(pl.lit("A:erro_provado:w").alias("correcao_base_inteira")), datas)


def test_mes_novo_marca_so_a_linha_nova_e_guarda_a_congelada():
    datas = pl.DataFrame({"arquivo": [cap.ERRO_PROVADO, cap.ERRO_PROVADO], "company_id": ["A", "A"], "ano_mes": ["2026-09", "2026-10"],
                          "camada": ["x", "x"], "data_prova": ["2027-01-10", "2026-11-05"]})
    tabela = pl.DataFrame({"company_id": ["A", "A"], "ano_mes": ["2026-09", "2026-10"], "finalidade": ["mensal", "mensal"],
                           "correcao_mes_novo": ["A:erro_provado:x", "A:erro_provado:x"],
                           "erro_provado_data_prova": ["2026-12-01", None], "erro_provado_prova_posterior": [True, None]})
    out = cap.marcar_data_prova(tabela, datas, "correcao_mes_novo", depois_de="2026-09")
    assert out["erro_provado_data_prova"].to_list() == ["2026-12-01", "2026-11-05"]
    assert out["erro_provado_prova_posterior"].to_list() == [True, True]


def test_a_classe_somada_pela_estrutura_entra_na_medida_da_liquidez_e_as_duas_viram_uma_decisao():
    """Pesquisador, 24/12/2026, cartão "Aplicar, pelo preço da líquida" (auditoria do programa, achado D2): a linha em que a estrutura soma a classe mais
    líquida (014664: a PN, que a FF3 deixa fora do conjunto) tinha uma classe só para a regra da liquidez, e a classe quase sem negócio valia pelo último
    negócio isolado. A liquidez passa a ver a classe somada; a linha continua com uma decisão só, a da estrutura com a liquidez."""
    linha = lambda cid, mes, fin="mensal", me=1320.0: dict(company_id=cid, ano_mes=mes, finalidade=fin, q_ON=100.0, q_PN=0.0, p_ON=12.0, p_PN=3.0,
                                                           me_ON=1200.0, me_PN=0.0, classe_pn_fora_do_conjunto=40.0, me_documental=me)
    t = pl.DataFrame([linha(CID, "2021-06", me=1200.0), linha(CID, "2021-06", "dezembro_formacao", 1200.0), linha(CID, "2021-07", me=1200.0),
                      linha("BR_CVM_000002", "2021-06")])
    decisao = lambda mes, fin="mensal", depois=1320.0, correcao=cap.CLASSE_SOMADA: {
        "company_id": CID, "ano_mes": mes, "finalidade": fin, "@antes": 1200.0, "@depois": depois, "@correcao": correcao, "@documento": "FRE 1"}
    fix_e = pl.DataFrame([decisao("2021-06"), decisao("2021-06", "dezembro_formacao"), decisao("2021-07", depois=None, correcao="estrutural:NA:classe_sem_preco")],
                         schema=cap.BI_SCHEMA)
    vista, somadas = cap._com_a_classe_somada(t, fix_e, {"regras": [SCHULZ | {"entrega": "2013-04-04"}], "pendentes": []})
    assert somadas == {(CID, "2021-06")} and vista.columns == t.columns and vista.schema == t.schema
    assert vista.select("q_PN", "me_PN", "me_documental").rows() == [(40.0, 120.0, 1320.0), (0.0, 0.0, 1200.0), (0.0, 0.0, 1200.0), (0.0, 0.0, 1320.0)]
    assert cap._com_a_classe_somada(t, fix_e.clear(), {"regras": [SCHULZ], "pendentes": []})[1] == set()
    # a liquidez decide a linha sobre o valor depois da estrutura (140 ações a 3,00): as duas viram uma decisão, com o antes da linha-base
    fix_l = pl.DataFrame([{"company_id": CID, "ano_mes": "2021-06", "finalidade": "mensal", "@antes": 1320.0, "@depois": 420.0, "@correcao": "liquidez_classe",
                           "@documento": "COTAHIST B3"},
                          {"company_id": "BR_CVM_000002", "ano_mes": "2021-06", "finalidade": "mensal", "@antes": 1320.0, "@depois": 420.0,
                           "@correcao": "liquidez_classe", "@documento": "COTAHIST B3"}], schema=cap.BI_SCHEMA)
    decisoes, resto = cap._estrutura_e_liquidez(fix_e, fix_l, somadas)
    assert decisoes.height == fix_e.height and resto["company_id"].to_list() == ["BR_CVM_000002"]
    junta = decisoes.filter(pl.col("ano_mes") == "2021-06", pl.col("finalidade") == "mensal").row(0, named=True)
    assert (junta["@antes"], junta["@depois"], junta["@correcao"]) == (1200.0, 420.0, "estrutural:classe_a_somar+liquidez_classe")
    assert junta["@documento"] == "FRE 1 || COTAHIST B3"
    assert decisoes.filter(pl.col("finalidade") == "dezembro_formacao")["@correcao"].to_list() == [cap.CLASSE_SOMADA]  # a liquidez só trata a mensal
    assert cap._estrutura_e_liquidez(fix_e, fix_l.filter(pl.col("company_id") != CID), somadas)[0].equals(fix_e)
    with pytest.raises(SystemExit, match="o antes da liquidez não é o depois da estrutura"):
        cap._estrutura_e_liquidez(fix_e, fix_l.with_columns(pl.lit(999.0).alias("@antes")), somadas)
