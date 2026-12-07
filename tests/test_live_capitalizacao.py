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
                revisao=None, fre=None, eventos=None, extremos=None, log_auditoria=None, log_anterior=None, mes_cobertura=None, ultimo_mes_congelado=None)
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


def test_o_detector_so_aponta():
    regras, _ = _regras()
    t = _estrutural().with_columns(pl.lit(1000.0).alias("mktcap_serie_v2"))
    antes = t.clone()
    casos = cap.apontar(t, "2026-09", {"regras": [], "pendentes": []}, regras)
    assert casos.select("ano_mes", "caso").rows() == [("2026-10", "serie_diverge; classe_pn_fora_do_conjunto_sem_regra")]
    assert t.equals(antes, null_equal=True)
    assert cap.apontar(t, "2026-09", {"regras": [SCHULZ], "pendentes": []}, regras)["caso"].to_list() == ["serie_diverge"]


# --- registro do erro provado (D5) ----------------------------------------------------------------------------------------------------------------

def test_o_registro_do_erro_provado_e_a_copia_das_camadas_com_sha256_conferido(tmp_path):
    reg = cap.montar_erro_provado(ROOT)
    # as linhas copiadas das camadas são as do registro, byte a byte (uma revisão nova com documento entra depois delas, com camada própria)
    gravado = pl.read_csv(REGRAS / cap.ERRO_PROVADO, infer_schema_length=0)
    assert gravado.filter(pl.col("camada").is_in(reg["camada"].unique().implode())).write_csv() == reg.write_csv()
    assert (REGRAS / cap.ERRO_PROVADO).read_text("utf8").startswith(reg.write_csv())
    assert dict(reg.group_by("camada").len().iter_rows()) == {"correcao_v17": 77, "correcao_bloco8": 3, "correcao_auditoria": 22, "unica_A": 126}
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
    # fonte com sha256 diferente do registrado para
    fontes = json.loads((REGRAS / cap.ERRO_PROVADO_FONTES).read_text("utf8"))
    fontes["camadas"][0]["correcoes"]["sha256"] = "0" * 64
    (tmp_path / "f.json").write_text(json.dumps(fontes), encoding="utf8")
    with pytest.raises(SystemExit, match="sha256 diferente do registrado"):
        cap.montar_erro_provado(ROOT, tmp_path / "f.json")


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
    # o depois vazio (a linha vira NA com causa) aceita sha256 vazio: a Brisanet de 2024-12, que o Bloco 8 anulou citando o ITR 143189 sem sha256
    assert reg.filter(pl.col("sha256").is_null())[["company_id", "ano_mes", "depois"]].rows() == [("BR_CVM_027693", "2024-12", None)]


def test_estruturais_exigem_documento_sha256_e_motivo():
    est = cap.ler_estruturais(REGRAS)
    assert [e["company_id"] for e in est["regras"]] == ["BR_CVM_014664"] and [e["company_id"] for e in est["pendentes"]] == ["BR_CVM_021148"]
    with pytest.raises(SystemExit, match="sem documento, sha256 ou motivo"):
        cap.validar_estruturais(est | {"regras": [SCHULZ | {"sha256": "x"}]})
    with pytest.raises(SystemExit, match="mais de uma entrada"):
        cap.validar_estruturais({"regras": [SCHULZ, SCHULZ], "pendentes": []})
    with pytest.raises(SystemExit, match="fora dos tipos"):
        cap.validar_estruturais({"regras": [SCHULZ | {"regra": {"tipo": "outro"}}], "pendentes": []})


# --- mês novo de ponta a ponta, com a tabela vigente de 03/12 ------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def mes_novo(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("mes_novo")
    # a linha-base nova: a origem de 03/12 com 2026-10 completo (o preço passa a ser do último pregão)
    nova = pl.read_parquet(ORIGEM).with_columns(pl.when(pl.col("ano_mes") == "2026-10").then(pl.lit(date(2026, 10, 30))).otherwise(pl.col("d")).alias("d"))
    nova.write_parquet(pasta / "nova.parquet")
    manifest = cap.executar("mn", pasta / "nova.parquet", REGRAS, None, pasta / "saida", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT)
    return pasta, manifest


def test_mes_novo_congela_ate_2026_09_e_troca_2026_10(mes_novo):
    pasta, manifest = mes_novo
    assert manifest["modo"] == "mes_novo" and manifest["ultimo_mes_congelado"] == "2026-09" and manifest["ultimo_mes_congelado_derivado"]
    assert manifest["novas"] == 280 and manifest["meses_incompletos_na_saida"] == []
    # as 228 linhas do registro nos meses congelados batem com a tabela vigente (a última camada de cada companhia e mês)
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
    assert manifest["regras"]["erro_provado.csv"]["sha256"] == compute_file_sha256(REGRAS / cap.ERRO_PROVADO)
    again = cap.executar("mn", pasta / "nova.parquet", REGRAS, None, pasta / "saida", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT)
    assert again["ja_gravado"]


def test_mes_novo_para_se_o_mes_da_formacao_nao_e_completo(tmp_path):
    # a origem de 03/12 como linha-base nova: o 2026-10 tem o preço de 01/10 (rodada no meio do mês)
    with pytest.raises(SystemExit, match="não é mês completo na tabela de saída"):
        cap.executar("x", ORIGEM, REGRAS, None, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT)
    assert not (tmp_path / "s").exists() and not (tmp_path / "s.parcial").exists()


def test_mes_novo_recusa_insumo_da_reproducao_e_congelado_incompleto(tmp_path):
    with pytest.raises(SystemExit, match="esperado não se aplica"):
        cap.executar("x", ORIGEM, REGRAS, ESPERADO, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT)
    with pytest.raises(SystemExit, match="posterior ao último mês completo"):
        cap.executar("x", ORIGEM, REGRAS, None, tmp_path / "s", anterior=VIGENTE, meses_cobertura=["2026-10"], raiz=ROOT, ultimo_mes_congelado="2026-10")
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
