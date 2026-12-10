"""A liquidez da classe na capitalização (decisões do pesquisador de 08/12/2026): 9 dos 11 meses anteriores."""
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import capitalizacao as cap
from marketdata.live import liquidez_classe as lq

ROOT = Path(__file__).resolve().parents[1]
COTAHIST_REPO = ROOT / "data/research/cotahist_b3_20261002/cotacoes.parquet"  # extrato: só as séries das formações (452 de ações)
REGRA = lq.ler_regra(ROOT / "data/live/capitalizacao")
MESES = [f"2020-{m:02d}" for m in range(1, 13)]
ANTES = [f"2019-{m:02d}" for m in range(1, 13)]  # as cotações começam um ano antes da tabela, para a janela das primeiras linhas


def _cotacoes(negocios: dict) -> pl.DataFrame:
    """{(código, isin): {mês: preço}}: um pregão no dia 20 de cada mês com negócio."""
    linhas = [{"data": date(int(m[:4]), int(m[5:]), 20), "codneg": cod, "codisi": isin, "preult": p, "totneg": 3,
               "voltot": 1e6 if isin.endswith("ACNOR1") else 1000.0}
              for (cod, isin), meses in negocios.items() for m, p in meses.items()]
    return pl.DataFrame(linhas, schema=lq.COTACOES)


def _tabela(pn: dict, on_preco=10.0, q_pn=100.0, q_on=100.0, cid="BR_CVM_000001") -> pl.DataFrame:
    """Uma companhia com ON líquida e PN: pn = {mês: preço próprio do mês, ou None quando a linha diz que não negociou}."""
    linhas = []
    for m in MESES:
        p = pn.get(m)
        linhas.append({"company_id": cid, "ano_mes": m, "finalidade": "mensal", "q_ON": q_on, "q_PN": q_pn, "p_ON": on_preco, "p_PN": p,
                       "estimada_ON": None, "estimada_PN": True if p is None else None, "me_ON": q_on * on_preco,
                       "me_PN": q_pn * (p if p is not None else on_preco), "preco_mais_liquida": on_preco,
                       "me_documental": q_on * on_preco + q_pn * (p if p is not None else on_preco)})
    return pl.DataFrame(linhas, schema_overrides={"p_PN": pl.Float64, "estimada_ON": pl.Boolean, "estimada_PN": pl.Boolean})


ON = ("XPTO3", "BRXPTOACNOR1")
PN = ("XPTO4", "BRXPTOACNPR9")


def _rodar(pn_linha: dict, pn_b3: dict, **kw):
    tabela = _tabela(pn_linha, **kw)
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: pn_b3})
    classes, mapa = lq.medir(tabela, cot, REGRA)
    fix, casos = lq.decisoes(classes, REGRA)
    return tabela, classes, mapa, fix, casos


def test_a_regra_registrada_e_a_decisao_de_9_dos_11_meses():
    assert REGRA["MESES_ANTERIORES"] == 11 and REGRA["MESES_MINIMOS"] == 9
    for ruim in ({"MESES_MINIMOS": 12}, {"TOLERANCIA_SOMA": 0}, {"outra": 1}):
        with pytest.raises(SystemExit):
            lq.validar_regra({**REGRA, **ruim})
    assert lq.ler_regra(ROOT / "tests") is None


def test_classe_com_negocio_no_mes_mas_em_menos_de_9_dos_11_meses_vale_pelo_preco_da_mais_liquida():
    poucos = {m: 4.0 for m in ("2020-03", "2020-06", "2020-12")}  # em dezembro: 2 dos 11 meses anteriores
    tabela, classes, mapa, fix, casos = _rodar(poucos, poucos)
    assert mapa.filter(pl.col("aceita"))["serie"].sort().to_list() == ["XPTOACNOR", "XPTOACNPR"]
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["meses_anteriores_com_negocio"] == 2 and dez["origem"] == "passa_a_preco_da_mais_liquida" and dez["preco_novo"] == 10.0
    assert classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "ON")["origem"].to_list() == ["mais_liquida"]
    # a linha subiria de 1.400 para 2.000 (43%): acima de ALTA_MAXIMA, não muda e vai à curadoria
    assert fix.filter(pl.col("ano_mes") == "2020-12").height == 0
    assert casos.filter(pl.col("ano_mes") == "2020-12")["caso"].to_list() == ["liquidez_classe_alta_acima_do_limite"]
    # liberada por uma pessoa, com documento, a linha segue a regra; a queda acima de QUEDA_MAXIMA também fica na trava
    livre = {("BR_CVM_000001", "2020-12"): {"documento": "FRE 1", "sha256": "a" * 64}}
    fix, casos = lq.decisoes(classes, REGRA, conferidas=livre)
    linha = fix.filter(pl.col("ano_mes") == "2020-12").row(0, named=True)
    assert (linha["@antes"], linha["@depois"]) == (1400.0, 2000.0) and "trava liberada: FRE 1" in linha["@documento"]
    assert casos.filter(pl.col("ano_mes") == "2020-12").height == 0
    caro = {m: 96.0 for m in ("2020-03", "2020-06", "2020-12")}  # 10.600 para 2.000: queda de 81%
    _, classes, _, fix, casos = _rodar(caro, caro)
    assert fix.filter(pl.col("ano_mes") == "2020-12").height == 0
    assert casos.filter(pl.col("ano_mes") == "2020-12")["caso"].to_list() == ["liquidez_classe_queda_acima_do_limite"]


def test_a_lista_de_liberacao_exige_documento_sha256_e_motivo(tmp_path):
    import json
    assert lq.ler_conferidas(tmp_path) == {}
    e = {"company_id": "BR_CVM_000001", "ano_mes": "2020-12", "documento": "FRE 1", "sha256": "a" * 64, "motivo": "m"}
    (tmp_path / lq.CONFERIDAS).write_text(json.dumps({"conferidas": [e]}), encoding="utf8")
    assert set(lq.ler_conferidas(tmp_path)) == {("BR_CVM_000001", "2020-12")}
    for ruim in ([e | {"sha256": "curto"}], [e | {"documento": ""}], [e, e]):
        (tmp_path / lq.CONFERIDAS).write_text(json.dumps({"conferidas": ruim}), encoding="utf8")
        with pytest.raises(SystemExit):
            lq.ler_conferidas(tmp_path)


def test_a_classe_iliquida_mais_cara_cai_para_o_preco_da_mais_liquida_e_so_me_documental_muda():
    poucos = {m: 14.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela, classes, mapa, fix, casos = _rodar(poucos, poucos)
    linha = fix.filter(pl.col("ano_mes") == "2020-12").row(0, named=True)
    assert linha["@antes"] == 100 * 10.0 + 100 * 14.0 and linha["@depois"] == 2000.0 and linha["@correcao"] == lq.CORRECAO
    assert "PN passa_a_preco_da_mais_liquida (2 de 11 meses, 14.00 -> 10.00, série XPTOACNPR)" in linha["@documento"]
    depois = cap.aplicar_base_inteira(tabela, fix.cast(cap.BI_SCHEMA))
    assert depois.filter(pl.col("ano_mes") == "2020-12")["me_documental"].to_list() == [2000.0]
    assert depois["p_PN"].to_list() == tabela["p_PN"].to_list()


def test_classe_liquida_fica_com_o_proprio_preco_e_sem_negocio_no_mes_usa_o_ultimo_da_janela():
    todos = {m: 9.0 for m in MESES}
    tabela, classes, mapa, fix, casos = _rodar(todos, {m: 9.0 for m in ANTES + MESES})
    assert fix.height == 0 and set(classes.filter(pl.col("classe") == "PN")["origem"]) == {"igual"}
    # negocia em 10 dos 11 meses anteriores e não em dezembro: a linha a estimava pelo preço da ON (10) e passa ao último próprio (9)
    sem_dezembro = {m: 9.0 for m in MESES[:-1]}
    tabela, classes, mapa, fix, casos = _rodar({**sem_dezembro, "2020-12": None}, {**{m: 9.0 for m in ANTES}, **sem_dezembro})
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["sem_negocio_no_mes"] and dez["origem"] == "passa_a_preco_proprio" and dez["preco_novo"] == 9.0 and dez["ultima_data"] == date(2020, 11, 20)
    assert fix.filter(pl.col("ano_mes") == "2020-12")["@depois"].to_list() == [1900.0]


def test_classe_sem_serie_da_b3_nao_e_medida_e_fica_como_esta():
    poucos = {m: 96.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela = _tabela(poucos)
    classes, mapa = lq.medir(tabela, _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}}), REGRA)
    assert set(classes.filter(pl.col("classe") == "PN")["origem"]) == {"nao_medida"}
    assert lq.decisoes(classes, REGRA)[0].height == 0


def test_linha_ja_decidida_e_soma_que_nao_fecha_vao_a_lista_sem_mudar():
    poucos = {m: 96.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela, classes, mapa, fix, casos = _rodar(poucos, poucos)
    fix2, casos2 = lq.decisoes(classes, REGRA, {("BR_CVM_000001", "2020-12")})
    assert fix2.filter(pl.col("ano_mes") == "2020-12").height == 0
    assert casos2.filter(pl.col("ano_mes") == "2020-12")["caso"].to_list() == ["liquidez_classe_linha_ja_decidida"]
    torta = classes.with_columns(me_documental=pl.col("me_documental") * 11)  # 005380: quantidade por classe e a do valor de mercado diferem
    fix3, casos3 = lq.decisoes(torta, REGRA)
    assert fix3.height == 0 and set(casos3["caso"]) == {"liquidez_classe_soma_nao_fecha"}


def test_preco_proprio_anterior_a_mudanca_de_quantidade_nao_e_usado():
    sem_dezembro = {m: 9.0 for m in MESES[:-1]}
    tabela = _tabela({**sem_dezembro, "2020-12": None}).with_columns(
        q_PN=pl.when(pl.col("ano_mes") == "2020-12").then(10.0).otherwise(pl.col("q_PN")))  # grupamento de 10 para 1 em dezembro
    tabela = tabela.with_columns(me_documental=pl.when(pl.col("ano_mes") == "2020-12").then(100 * 10.0 + 10 * 10.0).otherwise(pl.col("me_documental")),
                                 me_PN=pl.when(pl.col("ano_mes") == "2020-12").then(100.0).otherwise(pl.col("me_PN")))
    classes, _ = lq.medir(tabela, _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: {**{m: 9.0 for m in ANTES}, **sem_dezembro}}), REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == "preco_proprio_antes_de_evento_de_quantidade" and dez["preco_novo"] == 10.0


def test_as_cotacoes_tem_de_cobrir_o_ultimo_mes_e_aceitam_os_dois_formatos(tmp_path):
    tabela = _tabela({m: 9.0 for m in MESES})
    cot = _cotacoes({ON: {m: 10.0 for m in MESES[:-1]}})
    with pytest.raises(SystemExit, match="vão até 2020-11"):
        lq.conferir_cobertura(tabela, cot, REGRA)
    info = lq.conferir_cobertura(tabela, _cotacoes({ON: {m: 10.0 for m in MESES}}), REGRA)
    assert info["janela_de"] == "2019-02" and "2020-01" in info["meses_da_tabela_com_janela_incompleta"]
    cot.write_parquet(tmp_path / "a.parquet")
    assert lq.ler_cotacoes(tmp_path / "a.parquet").equals(cot)
    outro = cot.select(date=pl.col("data").cast(pl.String), ticker="codneg", isin="codisi", close_raw="preult", trades_count="totneg", volume="voltot",
                       market_type_code=pl.lit("010"))
    outro.write_parquet(tmp_path / "b.parquet")
    assert lq.ler_cotacoes(tmp_path / "b.parquet").equals(cot)
    pl.concat([cot, cot]).write_parquet(tmp_path / "c.parquet")
    with pytest.raises(SystemExit, match="repetido"):
        lq.ler_cotacoes(tmp_path / "c.parquet")


def test_le_o_layout_do_cotahist(tmp_path):
    import zipfile
    linha = list(" " * 245)

    def por(inicio, texto):
        linha[inicio - 1:inicio - 1 + len(texto)] = texto
    por(1, "01"), por(3, "20201120"), por(11, "02"), por(13, "XPTO4"), por(25, "010"), por(109, "0000000000960"), por(148, "00003")
    por(171, "000000000000096000"), por(231, "BRXPTOACNPR9")
    opcao = linha.copy()
    opcao[24:27] = "070"
    with zipfile.ZipFile(tmp_path / "COTAHIST_A2020.ZIP", "w") as z:
        z.writestr("COTAHIST_A2020.TXT", "00COTAHIST.2020\n" + "".join(linha) + "\n" + "".join(opcao) + "\n99COTAHIST.2020\n")
    lido = lq.ler_cotahist([tmp_path / "COTAHIST_A2020.ZIP"])
    assert lido.to_dicts() == [{"data": date(2020, 11, 20), "codneg": "XPTO4", "codisi": "BRXPTOACNPR9", "preult": 9.6, "totneg": 3, "voltot": 960.0, "especi": ""}]


def test_base_inteira_pede_as_cotacoes_ou_a_dispensa_dita(tmp_path):
    regras = ROOT / "data/live/capitalizacao"
    for kw in ({}, {"cotahist": ROOT / cap.COTACOES_UNIT, "sem_liquidez_classe": True}):
        with pytest.raises(SystemExit, match="liquidez da classe pede"):
            cap.executar_base_inteira("x", tmp_path / "nao_existe.parquet", regras, tmp_path / "s", meses_cobertura=["2026-09"], sem_teste_c=True,
                                      raiz=ROOT, **kw)


def test_linha_sem_cotacao_nos_meses_anteriores_fica_como_esta():
    poucos = {m: 96.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela = _tabela(poucos)
    classes, _ = lq.medir(tabela, _cotacoes({ON: {m: 10.0 for m in MESES}, PN: poucos}), REGRA)  # as cotações começam no mês da primeira linha
    assert set(classes.filter(pl.col("ano_mes") < "2020-12")["origem"]) == {"janela_sem_cotacao"}
    assert classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == ["passa_a_preco_da_mais_liquida"]


# --- a base inteira com a regra, sobre a linha-base da v15.3 e o extrato da COTAHIST do repositório -----------------------------------------------

def test_base_inteira_aplica_a_liquidez_depois_da_estrutura_e_pede_as_cotacoes_ou_a_recusa_dita(tmp_path):
    from tests import test_live_capitalizacao as t
    regras = t._regras_ate(tmp_path / "regras", t.CAMADAS_COPIADAS)
    (regras / lq.REGRA).write_bytes((t.REGRAS / lq.REGRA).read_bytes())
    kw = dict(meses_cobertura=["2026-09"], sem_teste_c=True, raiz=t.ROOT)
    with pytest.raises(SystemExit, match="pede as cotações diárias da B3"):
        cap.executar_base_inteira("bi", t.LINHA_BASE_V15_3, regras, tmp_path / "s0", **kw)
    with t._sem_controle_tesouraria():
        m = cap.executar_base_inteira("bi", t.LINHA_BASE_V15_3, regras, tmp_path / "s", cotahist=COTAHIST_REPO, **kw)
        sem = cap.executar_base_inteira("bi", t.LINHA_BASE_V15_3, regras, tmp_path / "s2", sem_liquidez_classe=True, **kw)
    assert "nao_rodou" in sem["liquidez_classe"] and lq.REGRA in sem["regras"]
    liq = m["liquidez_classe"]
    assert liq["regra"] == REGRA["version"] and liq["cobertura"]["meses_da_tabela_com_janela_incompleta"] == [f"2010-{k:02d}" for k in range(1, 12)]
    # o extrato do repositório só traz as séries das formações: a maior parte das classes fica sem medida, e como está
    assert liq["classes_por_origem"]["passa_a_preco_da_mais_liquida"] == 3307 and liq["classes_por_origem"]["passa_a_preco_proprio"] == 325
    assert liq["classes_por_origem"]["janela_sem_cotacao"] == 243 and liq["classes_nao_medidas"] == 14604
    # a referência medida na B3, sem liquidez mínima (cartão "Aceitar como está"), a unit, o tipo do ISIN, a série de outra companhia e o
    # preço carregado (09/12/2026): 56 classes ficam com a unit e 83 sem referência; a mais líquida é medida sem o maior pregão
    assert liq["classes_por_origem"]["abaixo_do_limite_com_unit_mais_liquida"] == 56 and liq["classes_por_origem"]["abaixo_do_limite_sem_preco_de_referencia"] == 83
    assert liq["classes_com_preco_carregado_sem_marca"] == 2294
    assert liq["linhas_mudadas"] == 2909 and liq["companhias_mudadas"] == 57
    assert liq["casos"] == {"liquidez_classe_alta_acima_do_limite": 60, "liquidez_classe_linha_ja_decidida": 4, "liquidez_classe_queda_acima_do_limite": 70,
                            "liquidez_classe_unit_e_o_papel_liquido": 56}
    tab, ref = pl.read_parquet(tmp_path / "s" / cap.SAIDA_TABELA), pl.read_parquet(tmp_path / "s2" / cap.SAIDA_TABELA)
    chave = ["company_id", "ano_mes", "finalidade"]
    j = tab.join(ref, on=chave, suffix="_sem")
    assert j.height == tab.height == ref.height
    difere = j.filter(pl.col("me_documental").ne_missing(pl.col("me_documental_sem")))
    # só as linhas da regra mudam, e nelas só me_documental e o registro; o erro provado, a estrutura e B dão o mesmo com e sem a regra
    assert difere.height == 2909 and set(difere["correcao_base_inteira"]) == {lq.CORRECAO} and difere["correcao_base_inteira_sem"].null_count() == 2909
    assert difere["ano_mes"].min() >= "2010-12"
    assert {k: n for k, n in m["correcoes_por_tipo_e_mudanca"].items() if not k.startswith(lq.CORRECAO)} == sem["correcoes_por_tipo_e_mudanca"]
    assert m["causas_B"] == sem["causas_B"]
    fora = [x for x in tab.columns if x not in ("me_documental", *cap.REGISTRO_BASE_INTEIRA)]
    assert tab.select(fora).equals(ref.select(fora))
    lista = pl.read_csv(tmp_path / "s" / cap.SAIDA_LIQUIDEZ, infer_schema_length=0)
    assert lista.height == 3632 and set(lista["origem"]) == set(lq.MUDA)
    assert (tmp_path / "s" / cap.SAIDA_LIQUIDEZ_SERIES).is_file() and lq.REGRA in m["regras"] and "cotahist" in m["insumos"]
    casos = pl.read_csv(tmp_path / "s" / cap.SAIDA_CASOS, infer_schema_length=0)
    assert casos.filter(pl.col("caso") == "liquidez_classe_alta_acima_do_limite").height == 60
    assert casos.filter(pl.col("caso") == "liquidez_classe_queda_acima_do_limite").height == 70
    assert "base_inteira:liquidez_classe" in (tmp_path / "s" / cap.SAIDA_LOG).read_text("utf8")


def test_a_referencia_e_o_preco_da_classe_mais_liquida_medida_e_nao_a_coluna_da_linha():
    """014451: a linha trazia em preco_mais_liquida o preço de outra classe (28,50) e a mais líquida medida estava a 18,00."""
    poucos = {m: 14.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela = _tabela(poucos).with_columns(preco_mais_liquida=pl.lit(28.5))
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: poucos})
    classes, _ = lq.medir(tabela, cot, REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == "passa_a_preco_da_mais_liquida" and dez["preco_novo"] == 10.0 == dez["preco_de_referencia"] and dez["preco_mais_liquida"] == 28.5
    # a mais líquida sem negócio no mês: vale o último preço dela na janela; com a quantidade mudada desde então, não há referência
    sem_dez = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES[:-1]}, PN: poucos})
    classes, _ = lq.medir(tabela, sem_dez, REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == "passa_a_preco_da_mais_liquida" and dez["preco_novo"] == 10.0
    mudou = tabela.with_columns(q_ON=pl.when(pl.col("ano_mes") == "2020-12").then(50.0).otherwise(pl.col("q_ON")))
    classes, _ = lq.medir(mudou, sem_dez, REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == "abaixo_do_limite_sem_preco_de_referencia" and dez["preco_novo"] == 14.0
    # a mais líquida negociou no mês e o preço da linha não é o da B3: a série não prova o preço, e não há referência
    outro = tabela.with_columns(p_ON=pl.when(pl.col("ano_mes") == "2020-12").then(11.0).otherwise(pl.col("p_ON")))
    classes, _ = lq.medir(outro, cot, REGRA)
    assert classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == ["abaixo_do_limite_sem_preco_de_referencia"]


def test_unit_mais_liquida_que_a_classe_segura_a_troca_e_a_linha_vai_aos_casos():
    """006505 em 2015-10: a unit é o papel líquido e o preço de uma ação não é o de referência."""
    poucos = {m: 14.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela = _tabela(poucos)
    unit = ("XPTO11", "BRXPTOCDAM18")
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: poucos, unit: {m: 30.0 for m in ANTES + MESES}})
    liquida = cot.with_columns(voltot=pl.when(pl.col("codneg") == "XPTO11").then(1e9).otherwise(pl.col("voltot")))
    classes, mapa = lq.medir(tabela, liquida, REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == lq.UNIT and dez["preco_novo"] == 14.0 and dez["volume_unit_janela"] == 12e9
    fix, casos = lq.decisoes(classes, REGRA)
    assert fix.filter(pl.col("ano_mes") == "2020-12").height == 0
    assert casos.filter(pl.col("ano_mes") == "2020-12")["caso"].to_list() == ["liquidez_classe_unit_e_o_papel_liquido"]
    assert not mapa["serie"].str.contains("CDA").any()  # a unit não é série de classe
    # a unit que negocia menos que a classe mais líquida não segura
    classes, _ = lq.medir(tabela, cot, REGRA)
    assert classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == ["passa_a_preco_da_mais_liquida"]


def test_a_serie_so_e_aceita_com_o_tipo_do_isin_da_classe():
    """016861: o preço igual por acaso pôs a série da ON dentro da PN."""
    assert lq.tipo_da_classe("ON", "XPTOACNOR") and not lq.tipo_da_classe("ON", "XPTOACNPR")
    assert lq.tipo_da_classe("PNA", "PETRACNPR") and lq.tipo_da_classe("PN", "XPTOACNPB") and not lq.tipo_da_classe("PN", "XPTOACNOR")
    todos = {m: 9.0 for m in MESES}
    outra_on = ("YYYY3", "BRYYYYACNOR5")
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, outra_on: {m: 9.0 for m in ANTES + MESES}})
    classes, mapa = lq.medir(_tabela(todos), cot, REGRA)
    errada = mapa.filter(pl.col("classe") == "PN", pl.col("serie") == "YYYYACNOR").row(0, named=True)
    assert errada["meses_casados"] == 12 and not errada["tipo_da_classe"] and not errada["aceita"]
    assert set(classes.filter(pl.col("classe") == "PN")["origem"]) == {"nao_medida"}


def test_preco_proprio_carregado_sem_marca_e_lido_como_sem_negocio_no_mes():
    """A linha traz preço próprio num mês sem negócio na B3 e não marca a classe como estimada: negócio no mês é o da B3."""
    # abaixo do limite: vale pelo preço da mais líquida, como a classe com negócio no mês
    b3 = {m: 14.0 for m in ("2020-03", "2020-06")}
    tabela = _tabela({**b3, "2020-12": 14.0})
    classes, _ = lq.medir(tabela, _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: b3}), REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["preco_carregado_sem_marca"] and dez["sem_negocio_no_mes"] and not dez["estimada_na_linha"] and dez["dias_no_mes"] == 0
    assert dez["origem"] == "passa_a_preco_da_mais_liquida" and dez["preco_novo"] == 10.0
    # atinge o limite: vale pelo último preço próprio da janela (o carregado é esse mesmo preço, e nada muda)
    ate_nov = {m: 9.0 for m in MESES[:-1]}
    tabela = _tabela({**ate_nov, "2020-12": 9.0})
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: {**{m: 9.0 for m in ANTES}, **ate_nov}})
    classes, mapa = lq.medir(tabela, cot, REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["preco_carregado_sem_marca"] and dez["origem"] == "passa_a_preco_proprio" and dez["preco_novo"] == 9.0
    fix, casos = lq.decisoes(classes, REGRA)
    assert fix.filter(pl.col("ano_mes") == "2020-12").height == 0
    assert lq.contagens(classes, fix, casos, mapa)["classes_com_preco_carregado_sem_marca"] == 1


def test_classe_sem_preco_na_linha_e_sem_marca_de_estimada_nao_e_trocada():
    """024112: a ON vale por uma razão do preço da PN (me_ON sem p_ON) e a linha não a marca como estimada."""
    poucos = {m: 4.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela = _tabela({**poucos, "2020-09": 4.0})
    b3 = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: {**poucos, "2020-09": 4.0}})
    set_ = pl.col("ano_mes") == "2020-09"
    razao = tabela.with_columns(p_PN=pl.when(set_).then(None).otherwise(pl.col("p_PN")), me_PN=pl.when(set_).then(50.0).otherwise(pl.col("me_PN")),
                                me_documental=pl.when(set_).then(1050.0).otherwise(pl.col("me_documental")))
    classes, _ = lq.medir(razao, b3, REGRA)
    setembro = classes.filter(set_, pl.col("classe") == "PN").row(0, named=True)
    assert setembro["origem"] == "sem_preco_na_linha_e_sem_marca_de_estimada" and setembro["preco_novo"] == 0.5
    assert lq.decisoes(classes, REGRA)[0].filter(set_).height == 0


def test_as_linhas_liberadas_sao_as_81_da_conferencia_n_e_as_59_da_conferencia_o():
    """Decisão do pesquisador de 09/12/2026 (cartão "FRE de qualquer data"): as linhas da trava com a mesma base por ação provada pelo FRE.
    Conferência O (10/12/2026): mais 59 linhas de 13 companhias, com o direito pelo FRE de outro ano sem reforma no IPE ou a quantidade
    confirmada pelo FRE ou pelo ITR/DFP."""
    livres = lq.ler_conferidas(ROOT / "data/live/capitalizacao")
    assert len(livres) == 140 and len({cid for cid, _ in livres}) == 25
    assert all("FRE" in e["documento"] and len(e["sha256"]) == 64 for e in livres.values())


def test_a_serie_aceita_para_outra_companhia_com_mais_meses_casados_nao_vale_para_esta():
    """018309: a série da PN da 008672 (69 meses casados lá) casou 2 meses aqui e levou a classe ao preço da outra companhia."""
    dona = _tabela({m: 9.0 for m in MESES})
    outra = _tabela({m: 9.0 for m in MESES[:3]}, on_preco=20.0, cid="BR_CVM_000002")
    on2 = ("ZZZZ3", "BRZZZZACNOR1")
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: {m: 9.0 for m in ANTES + MESES}, on2: {m: 20.0 for m in ANTES + MESES}})
    classes, mapa = lq.medir(pl.concat([dona, outra]), cot, REGRA)
    da_outra = mapa.filter(pl.col("company_id") == "BR_CVM_000002", pl.col("serie") == "XPTOACNPR").row(0, named=True)
    assert da_outra["meses_casados"] == 3 and not da_outra["da_companhia"] and not da_outra["aceita"]
    assert mapa.filter(pl.col("company_id") == "BR_CVM_000001", pl.col("serie") == "XPTOACNPR")["aceita"].to_list() == [True]
    assert set(classes.filter(pl.col("company_id") == "BR_CVM_000002", pl.col("classe") == "PN")["origem"]) == {"nao_medida"}


def test_a_mais_liquida_serve_de_referencia_mesmo_sem_atingir_o_limite():
    """Decisão do pesquisador (09/12/2026, cartão "Aceitar como está"): não se exige liquidez mínima da classe de referência."""
    poucos = {m: 14.0 for m in ("2020-03", "2020-06", "2020-12")}
    on_rala = {m: 10.0 for m in ("2019-01", "2020-02", "2020-05", "2020-08", "2020-12")}
    classes, _ = lq.medir(_tabela(poucos), _cotacoes({ON: on_rala, PN: poucos}), REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12")
    assert dez.filter(pl.col("classe") == "ON")["origem"].to_list() == ["mais_liquida"]
    assert dez.filter(pl.col("classe") == "PN").select("origem", "preco_novo").rows() == [("passa_a_preco_da_mais_liquida", 10.0)]


def test_preco_anterior_a_marcador_de_grupamento_do_emissor_nao_e_usado():
    """011223: a ON a 0,11 de antes do grupamento; a tabela já traz a quantidade ajustada e o teste de quantidade não vê o evento."""
    assert lq.marcador_de_evento("ON EG NM") == "EG" and lq.marcador_de_evento("PN EDB") == "EDB" and lq.marcador_de_evento("PNA EX") == "EX" and lq.marcador_de_evento("ON EC")
    assert not any(lq.marcador_de_evento(x) for x in ("ON ED NM", "PN EJ N1", "ON NM", "UNT N2", "", None, "ON ES", "PN EDJ"))
    ate_nov = {m: 9.0 for m in MESES[:-1]}
    tabela = _tabela({**ate_nov, "2020-12": None})
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: {**{m: 9.0 for m in ANTES}, **ate_nov}})
    sem = cot.with_columns(especi=pl.lit("ON NM"))
    classes, _ = lq.medir(tabela, sem, REGRA)
    assert classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == ["passa_a_preco_proprio"]
    # a ON negocia ex-grupamento em 20/12, depois do último negócio da PN (20/11): o preço da PN é de antes do evento
    com = cot.with_columns(especi=pl.when((pl.col("codneg") == "XPTO3") & (pl.col("data") == date(2020, 12, 20))).then(pl.lit("ON EG NM")).otherwise(pl.lit("ON NM")))
    classes, _ = lq.medir(tabela, com, REGRA)
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == "preco_proprio_antes_de_evento_de_quantidade" and dez["marcador_de_evento_depois_do_ultimo"] and dez["preco_novo"] == 10.0
    # o marcador de janeiro do ano seguinte não conta em dezembro, e as cotações sem o ESPECI não são conferidas
    depois = cot.with_columns(especi=pl.when(pl.col("data") == date(2019, 1, 20)).then(pl.lit("ON EG")).otherwise(pl.lit("ON")))
    assert lq.medir(tabela, depois, REGRA)[0].filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == ["passa_a_preco_proprio"]
    assert lq.medir(tabela, cot, REGRA)[0].filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == ["passa_a_preco_proprio"]
    # o EX (ex-direitos) só conta com salto de preço de mais de 20% contra o pregão anterior do papel
    ex = cot.with_columns(especi=pl.when((pl.col("codneg") == "XPTO3") & (pl.col("data") == date(2020, 12, 20))).then(pl.lit("ON EX NM")).otherwise(pl.lit("ON NM")))
    assert lq.medir(tabela, ex, REGRA)[0].filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == ["passa_a_preco_proprio"]
    salto = ex.with_columns(preult=pl.when((pl.col("codneg") == "XPTO3") & (pl.col("data") == date(2020, 12, 20))).then(2.0).otherwise(pl.col("preult")))
    tabela_salto = tabela.with_columns(p_ON=pl.when(pl.col("ano_mes") == "2020-12").then(2.0).otherwise(pl.col("p_ON")))
    assert lq.medir(tabela_salto, salto, REGRA)[0].filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == [
        "preco_proprio_antes_de_evento_de_quantidade"]


def test_a_mais_liquida_sem_negocio_no_mes_so_e_referencia_se_a_linha_a_traz_ao_ultimo_preco_dela():
    """009415 em 2022-04: a linha estimava a mais líquida por outro preço e as outras classes iam ao último preço dela na B3."""
    poucos = {m: 14.0 for m in ("2020-03", "2020-06", "2020-12")}
    sem_dez = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES[:-1]}, PN: poucos})
    outro = _tabela(poucos).with_columns(p_ON=pl.when(pl.col("ano_mes") == "2020-12").then(12.0).otherwise(pl.col("p_ON")))
    classes, _ = lq.medir(outro, sem_dez, REGRA)
    assert classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN")["origem"].to_list() == ["abaixo_do_limite_sem_preco_de_referencia"]


def test_um_pregao_grande_nao_faz_a_classe_mais_liquida():
    """002909 em 2013-12: a ON só tinha o maior volume por um pregão; sem ele, ou pelos dias com negócio, a mais líquida é a PN."""
    todos = [f"2020-{k:02d}" for k in range(1, 13)]
    linhas = [{"data": date(2020, int(m[5:]), 20), "codneg": PN[0], "codisi": PN[1], "preult": 14.0, "totneg": 3, "voltot": 1000.0} for m in todos]
    linhas += [{"data": date(2020, int(m[5:]), 21), "codneg": PN[0], "codisi": PN[1], "preult": 14.0, "totneg": 3, "voltot": 1000.0} for m in todos]
    linhas += [{"data": date(2020, 5, 20), "codneg": ON[0], "codisi": ON[1], "preult": 10.0, "totneg": 1, "voltot": 1e7},
               {"data": date(2020, 12, 20), "codneg": ON[0], "codisi": ON[1], "preult": 10.0, "totneg": 1, "voltot": 500.0}]
    cot = pl.DataFrame(linhas, schema=lq.COTACOES)
    tabela = _tabela({m: 14.0 for m in todos})
    for por in lq.MAIS_LIQUIDA:
        classes, _ = lq.medir(tabela, cot, {**REGRA, "MAIS_LIQUIDA_POR": por})
        dez = classes.filter(pl.col("ano_mes") == "2020-12")
        assert dez.filter(pl.col("mais_liquida"))["classe"].to_list() == ["PN"], por
        on = dez.filter(pl.col("classe") == "ON").row(0, named=True)
        assert on["volume_janela"] == 1e7 + 500.0 and on["maior_pregao_janela"] == 1e7 and on["dias_janela"] == 2
        assert on["origem"] == "passa_a_preco_da_mais_liquida" and on["preco_novo"] == 14.0
    with pytest.raises(SystemExit, match="MAIS_LIQUIDA_POR"):
        lq.validar_regra({**REGRA, "MAIS_LIQUIDA_POR": "volume"})
