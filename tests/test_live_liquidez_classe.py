"""A liquidez da classe na capitalização (decisões do pesquisador de 08/12/2026): 9 dos 11 meses anteriores."""
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import capitalizacao as cap
from marketdata.live import liquidez_classe as lq

ROOT = Path(__file__).resolve().parents[1]
COTAHIST_REPO = ROOT / "versionado/research/cotahist_b3_20261002/cotacoes.parquet"  # extrato: só as séries das formações (452 de ações)
COTAHIST_2009 = ROOT / "versionado/research/cotahist_b3_2009_20261210/cotacoes.parquet"  # o mesmo recorte em 2009, para a janela de 2010 (10/12/2026)
REGRA = lq.ler_regra(ROOT / "versionado/live/capitalizacao")
# com o preço carregado (regra 20261211b) julgam-se 178 linhas a mais no extrato, todas acima do mínimo: as NA não mudam
GIRO_EXTRATO = {"linhas_medidas": 57827, "linhas_julgadas": 40592, "linhas_na": 108, "companhias_na": 6, "linhas_na_dezembro": 8, "linhas_ja_decididas": 9,
                "nao_julgadas_por_motivo": {"classe_sem_serie_na_janela": 27, "nenhuma_classe_com_preco_proprio": 1513, "outra_serie_do_emissor_negociada": 296,
                                            "sem_serie": 14374, "unit_negociada": 1025}}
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
    # a base inteira pede a janela da primeira linha inteira (decisão de 10/12/2026: sem 2009, as linhas de 2010-01 a 2010-11 ficavam sem medida)
    with pytest.raises(SystemExit, match="começam em 2020-01 e a janela da primeira linha em 2019-02"):
        lq.conferir_cobertura(tabela, _cotacoes({ON: {m: 10.0 for m in MESES}}), REGRA, completa=True)
    antes, depois = _cotacoes({ON: {m: 10.0 for m in ANTES}}), _cotacoes({ON: {m: 10.0 for m in MESES}})
    antes.write_parquet(tmp_path / "d.parquet")
    depois.select(date=pl.col("data").cast(pl.String), ticker="codneg", isin="codisi", close_raw="preult", trades_count="totneg", volume="voltot",
                  market_type_code=pl.lit("010")).write_parquet(tmp_path / "e.parquet")
    juntas = lq.ler_cotacoes([tmp_path / "e.parquet", tmp_path / "d.parquet"])  # os dois formatos, um arquivo por safra de anos
    assert juntas.sort("data").equals(pl.concat([antes, depois]).sort("data"))
    assert lq.conferir_cobertura(tabela, juntas, REGRA, completa=True)["meses_da_tabela_com_janela_incompleta"] == []
    with pytest.raises(SystemExit, match="entre os arquivos"):
        lq.ler_cotacoes([tmp_path / "a.parquet", tmp_path / "e.parquet"])


def test_le_o_layout_do_cotahist(tmp_path):
    import zipfile
    linha = list(" " * 245)

    def por(inicio, texto):
        linha[inicio - 1:inicio - 1 + len(texto)] = texto
    por(1, "01"), por(3, "20201120"), por(11, "02"), por(13, "XPTO4"), por(25, "010"), por(109, "0000000000960"), por(148, "00003")
    por(171, "000000000000096000"), por(231, "BRXPTOACNPR9")
    opcao = linha.copy()
    opcao[24:27] = "070"
    # o fracionário (020) só entra com marcador de grupamento, bonificação, desdobramento ou cisão; o EX e o sem marcador ficam fora
    frac = linha.copy()
    frac[12:24] = "XPTO4F".ljust(12)
    frac[24:27] = "020"
    frac_eg, frac_ex = frac.copy(), frac.copy()
    frac_eg[39:49] = "PN  EG".ljust(10)
    frac_ex[39:49] = "PN  EX".ljust(10)
    with zipfile.ZipFile(tmp_path / "COTAHIST_A2020.ZIP", "w") as z:
        z.writestr("COTAHIST_A2020.TXT", "00COTAHIST.2020\n" + "\n".join("".join(x) for x in (linha, opcao, frac, frac_eg, frac_ex)) + "\n99COTAHIST.2020\n")
    lido = lq.ler_cotahist([tmp_path / "COTAHIST_A2020.ZIP"])
    assert lido.to_dicts() == [{"data": date(2020, 11, 20), "codneg": "XPTO4", "codisi": "BRXPTOACNPR9", "preult": 9.6, "totneg": 3, "voltot": 960.0, "especi": "",
                                "mercado": "010"},
                               {"data": date(2020, 11, 20), "codneg": "XPTO4F", "codisi": "BRXPTOACNPR9", "preult": 9.6, "totneg": 3, "voltot": 960.0,
                                "especi": "PN  EG", "mercado": "020"}]


def test_base_inteira_pede_as_cotacoes_ou_a_dispensa_dita(tmp_path):
    regras = ROOT / "versionado/live/capitalizacao"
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
    (regras / lq.UNITS).write_bytes((t.REGRAS / lq.UNITS).read_bytes())
    kw = dict(meses_cobertura=["2026-09"], sem_teste_c=True, raiz=t.ROOT)
    with pytest.raises(SystemExit, match="pede as cotações diárias da B3"):
        cap.executar_base_inteira("bi", t.LINHA_BASE_V15_3, regras, tmp_path / "s0", **kw)
    with t._sem_controle_tesouraria():
        with pytest.raises(SystemExit, match="começam em 2010-01 e a janela da primeira linha em 2009-02"):  # sem 2009 (decisão de 10/12/2026)
            cap.executar_base_inteira("bi", t.LINHA_BASE_V15_3, regras, tmp_path / "s1", cotahist=COTAHIST_REPO, **kw)
        m = cap.executar_base_inteira("bi", t.LINHA_BASE_V15_3, regras, tmp_path / "s", cotahist=[COTAHIST_REPO, COTAHIST_2009], **kw)
        sem = cap.executar_base_inteira("bi", t.LINHA_BASE_V15_3, regras, tmp_path / "s2", sem_liquidez_classe=True, **kw)
    assert "nao_rodou" in sem["liquidez_classe"] and lq.REGRA in sem["regras"]
    liq = m["liquidez_classe"]
    assert liq["regra"] == REGRA["version"] and liq["cobertura"]["meses_da_tabela_com_janela_incompleta"] == []
    # o extrato do repositório só traz as séries das formações: a maior parte das classes fica sem medida, e como está
    assert liq["classes_por_origem"]["passa_a_preco_da_mais_liquida"] == 3336 and liq["classes_por_origem"]["passa_a_preco_proprio"] == 326
    assert "janela_sem_cotacao" not in liq["classes_por_origem"] and liq["classes_nao_medidas"] == 14604
    # a referência medida na B3, sem liquidez mínima (cartão "Aceitar como está"), a unit, o tipo do ISIN, a série de outra companhia e o
    # preço carregado (09/12/2026): 56 classes ficam com a unit e 83 sem referência; a mais líquida é medida sem o maior pregão
    # e a composição das units com documento (10/12/2026): a AES Tietê (TIET11 = 1 ON + 4 PN, FRE entregue em 23/05/2016) sai da unit em 5
    # linhas de 2016 pelo preço por ação; as 4 anteriores à entrega do FRE e as das units sem documento ficam como estão, nos casos; com as
    # composições do FRE do RAD (11/12/2026, conferência P10: RNEW11, ALUP11, ENGI11, IGTI11) a unit fica em 35 classes, 28 pelo preço por ação e
    # 9 pelo implícito (a IGTI11, cuja ON negocia); a RNEW11 não tem pregão no extrato e não é conferida aqui (no PC, desvio de 0,97%); com as
    # seis da conferência Q1 (11/12/2026: VVAR11, CPLE11, TAEE11, KROT11, ABRE11, STBP11, pelo FRE completo ou o estatuto do RAD) a unit fica em
    # 9 classes, 74 pelo preço por ação e 29 pelo implícito; KROT11 (poucos pregões), ABRE11 e STBP11 (sem série da PN) não se conferem pelos preços
    # com o estatuto da Iguatemi de 19/10/2021 (23/12/2026) no lugar do FRE de 10/2022, 9 classes de 2022-01 a 2022-09
    # passam ao preço implícito; 8 já tinham esse valor pela camada v12.3, e só 2022-09 muda (R$ 5,22 bi para 5,31 bi)
    assert liq["classes_por_origem"]["abaixo_do_limite_com_unit_mais_liquida"] == 8 and liq["classes_por_origem"]["abaixo_do_limite_sem_preco_de_referencia"] == 83
    assert liq["classes_por_origem"][lq.POR_ACAO] == 74 and liq["classes_por_origem"][lq.IMPLICITO] == 38
    assert [(u["unit"], u["conferida"]) for u in m["liquidez_classe"]["units"]] == [("KLBN11", True), ("SAPR11", True), ("TIET11", True), ("RNEW11", False),
                                                                                    ("ALUP11", True), ("ENGI11", True), ("IGTI11", True),
                                                                                    ("VVAR11", True), ("CPLE11", True), ("TAEE11", True), ("KROT11", False),
                                                                                    ("ABRE11", False), ("STBP11", False), ("CTAX11", False)]
    # CTAX11 (E6c, 14/12/2026, pelo estatuto) sem pregão no extrato: não se confere aqui (no PC, desvio de 2,5%, dentro do desvio_aceito de 5%)
    assert lq.UNITS in m["regras"]
    # a classe somada pela estrutura entra na medida (24/12/2026, cartão "Aplicar, pelo preço da líquida"): a 014664 ganha 8 classes medidas com troca;
    # 2 linhas mudam (2015-11 e 2016-04, queda de 45%) e 6 ficam na trava da queda (aqui a pasta das regras não tem as linhas liberadas)
    assert liq["classes_com_preco_carregado_sem_marca"] == 2299
    assert liq["linhas_mudadas"] == 2981 and liq["companhias_mudadas"] == 63
    assert liq["casos"] == {"liquidez_classe_alta_acima_do_limite": 72, "liquidez_classe_linha_ja_decidida": 4, "liquidez_classe_queda_acima_do_limite": 80,
                            "liquidez_classe_unit_e_o_papel_liquido": 8}
    tab, ref = pl.read_parquet(tmp_path / "s" / cap.SAIDA_TABELA), pl.read_parquet(tmp_path / "s2" / cap.SAIDA_TABELA)
    chave = ["company_id", "ano_mes", "finalidade"]
    j = tab.join(ref, on=chave, suffix="_sem")
    assert j.height == tab.height == ref.height
    difere = j.filter(pl.col("me_documental").ne_missing(pl.col("me_documental_sem")))
    # só as linhas da regra mudam, e nelas só me_documental e o registro; o erro provado, a estrutura e B dão o mesmo com e sem a regra
    # o giro mínimo (11/12/2026), por último: no extrato, 108 linhas de 6 companhias viram NA (CASAN, CEG, JPSP, Celgpar, FCA, Ybyrá; com a classe
    # estimada sem preço próprio, cartão depois da P17); 9 abaixo do mínimo já estavam decididas
    na = difere.filter(pl.col("correcao_base_inteira") == lq.GIRO)
    somada = difere.filter(pl.col("correcao_base_inteira") == cap.CLASSE_SOMADA_E_LIQUIDEZ)
    assert somada.select("company_id", "ano_mes", "correcao_base_inteira_sem").rows() == [("BR_CVM_014664", "2015-11", cap.CLASSE_SOMADA), ("BR_CVM_014664", "2016-04", cap.CLASSE_SOMADA)]
    assert (somada["me_documental"] < somada["me_documental_sem"] * 0.56).all() and (somada["me_documental_linha_base"] == somada["me_documental_linha_base_sem"]).all()
    assert difere.height == 2981 + na.height and set(difere["correcao_base_inteira"]) == {lq.CORRECAO, lq.GIRO, cap.CLASSE_SOMADA_E_LIQUIDEZ}
    assert difere["correcao_base_inteira_sem"].null_count() == difere.height - 2
    assert na.height == 108 and na["me_documental"].null_count() == 108 and set(na["company_id"]) == {"BR_CVM_016616", "BR_CVM_016861", "BR_CVM_021393", "BR_CVM_012262", "BR_CVM_016705", "BR_CVM_015369"}
    assert liq["giro"] == GIRO_EXTRATO and (tmp_path / "s" / cap.SAIDA_LIQUIDEZ_GIRO).is_file()
    # com 2009, 14 linhas de 2010-07 a 2010-11 mudam (as 18 da conferência P1 com a COTAHIST inteira, menos as 4 da 004650, cuja série o extrato
    # não traz); de 2010-12 em diante nada muda
    assert difere["ano_mes"].min() == "2010-07" and difere.filter(pl.col("ano_mes") < "2010-12").height == 14
    por_tipo = {k: n for k, n in m["correcoes_por_tipo_e_mudanca"].items() if not k.startswith((lq.CORRECAO, lq.GIRO))}
    por_tipo[cap.CLASSE_SOMADA + "|valor_para_valor"] += por_tipo.pop(cap.CLASSE_SOMADA_E_LIQUIDEZ + "|valor_para_valor")  # as 2 linhas da estrutura com a liquidez
    assert por_tipo == sem["correcoes_por_tipo_e_mudanca"]
    assert m["causas_B"] == sem["causas_B"]
    fora = [x for x in tab.columns if x not in ("me_documental", *cap.REGISTRO_BASE_INTEIRA)]
    assert tab.select(fora).equals(ref.select(fora))
    lista = pl.read_csv(tmp_path / "s" / cap.SAIDA_LIQUIDEZ, infer_schema_length=0)
    assert lista.height == 3774 and set(lista["origem"]) == {"passa_a_preco_proprio", "passa_a_preco_da_mais_liquida", lq.POR_ACAO, lq.IMPLICITO}
    assert (tmp_path / "s" / cap.SAIDA_LIQUIDEZ_SERIES).is_file() and lq.REGRA in m["regras"] and "cotahist" in m["insumos"]
    casos = pl.read_csv(tmp_path / "s" / cap.SAIDA_CASOS, infer_schema_length=0)
    assert casos.filter(pl.col("caso") == "liquidez_classe_alta_acima_do_limite").height == 72
    assert casos.filter(pl.col("caso") == "liquidez_classe_queda_acima_do_limite").height == 80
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


def test_as_linhas_liberadas_sao_as_da_conferencia_n_e_as_das_conferencias_o_e_o3():
    """Decisão do pesquisador de 09/12/2026 (cartão "FRE de qualquer data"): as linhas da trava com a mesma base por ação provada pelo FRE.
    Conferência O (10/12/2026): mais 59 linhas de 13 companhias, com o direito pelo FRE de outro ano sem reforma no IPE ou a quantidade
    confirmada pelo FRE ou pelo ITR/DFP."""
    livres = lq.ler_conferidas(ROOT / "versionado/live/capitalizacao")
    # + 9 da 014664 (24/12/2026, cartão "Aplicar, pelo preço da líquida": a PN entra pela estrutura e a ON, quase sem negócio, vale pelo preço dela)
    assert len(livres) == 189 and len({cid for cid, _ in livres}) == 34  # + 6 da E7 (13/12/2026: Döhler, Hércules, 012262, 011215); a 008605 já tinha linhas liberadas; a 021636 2016-05 pela unit (P12, 11/12/2026)
    # conferência Q1 (11/12/2026): 9 da 008427 pelo item 18.2 do FRE completo e 4 da 021636 pela ata que homologou o aumento
    # conferência P7 (cartão "Antes com antes vale", 11/12/2026): a linha inteira de antes do grupamento com o lote padrão parado; 2016-06 pela
    # conferência P9 (cartão "Antes com antes vale em qualquer idade", 11/12/2026: a referência de dois meses antes não barra essa linha)
    assert {k for k, e in livres.items() if e.get("tipo_de_prova") == "antes_com_antes"} == {("BR_CVM_008605", "2016-05"), ("BR_CVM_008605", "2016-06")}
    # conferência P4c (cartão "Referência do mês anterior", 10/12/2026): a mais líquida sem negócio no mês, com o último do mês anterior e sem evento
    assert {k for k, e in livres.items() if "Referência do mês anterior" in e["motivo"]} == {
        ("BR_CVM_000094", "2017-05"), ("BR_CVM_003182", "2014-02"), ("BR_CVM_003182", "2014-04"), ("BR_CVM_007544", "2026-07"),
        ("BR_CVM_012262", "2010-11"), ("BR_CVM_013854", "2022-11"), ("BR_CVM_013854", "2023-04"), ("BR_CVM_014362", "2012-11")}
    assert all(("FRE" in e["documento"] or "Estatuto Social" in e["documento"] or e["documento"].startswith("IPE ")) and len(e["sha256"]) == 64
               for e in livres.values())
    # conferência Q1: a quantidade pela ata do conselho que homologou o aumento (021636 de 2015-08 a 2015-11; regra "Conta, desde a homologação")
    assert {k for k, e in livres.items() if e["documento"].startswith("IPE ")} == {("BR_CVM_021636", f"2015-{m:02d}") for m in range(8, 12)}
    # conferência O3: o direito pelo Estatuto Social do RAD (014451 em 2014-03)
    assert "Estatuto Social" in livres[("BR_CVM_014451", "2014-03")]["documento"]
    # conferência O4: o estatuto seguinte com o mesmo texto de direitos (012696 em 2020-11 e 2020-12, 013854 de 2022 a 2024)
    assert {k for k in livres if k[0] in ("BR_CVM_012696", "BR_CVM_013854") and "Referência do mês anterior" not in livres[k]["motivo"]} == {
        ("BR_CVM_012696", "2020-11"), ("BR_CVM_012696", "2020-12"), *(("BR_CVM_013854", m) for m in ("2022-09", "2022-10", "2023-03", "2024-01", "2024-07"))}
    # conferência O4b: a AGE da janela só de capital, com a ata (003549 em 2011-02 e 2011-03)
    assert {k for k in livres if k[0] == "BR_CVM_003549"} == {("BR_CVM_003549", "2011-02"), ("BR_CVM_003549", "2011-03")}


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


def test_antes_com_antes_vale_e_o_fracionario_so_marca_o_evento():
    """Decisão do pesquisador (11/12/2026, cartão "Antes com antes vale"), 008605 em 2016-05: grupamento com o lote padrão parado e o EG só
    no fracionário. A PN (mais líquida) negocia até 20/11 e a ON abaixo do limite; o fracionário da PN traz o EG em 25/11."""
    poucos = {m: 4.0 for m in ("2020-03", "2020-06", "2020-09")}
    ate_nov = {m: 9.0 for m in ANTES + MESES[:-1]}
    # em dezembro a PN não negociou: a linha a traz estimada ao último preço dela (9,00), e a ON parada a 4,00
    tabela = _tabela({m: 9.0 for m in MESES}, on_preco=4.0).with_columns(
        estimada_PN=pl.when(pl.col("ano_mes") == "2020-12").then(True).otherwise(None))
    cot = _cotacoes({ON: poucos, PN: ate_nov}).with_columns(
        voltot=pl.when(pl.col("codneg") == "XPTO4").then(1e6).otherwise(10.0), especi=pl.lit("ON NM"), mercado=pl.lit("010"))
    frac = pl.DataFrame([{"data": date(2020, 11, 25), "codneg": "XPTO4F", "codisi": PN[1], "preult": 270.0, "totneg": 1, "voltot": 270.0,
                          "especi": "PN  EG", "mercado": "020"}], schema=cot.schema)
    com_frac = pl.concat([cot, frac])

    def pn_dez(tab, cotacoes):
        cl, _ = lq.medir(tab, cotacoes, REGRA)
        dez = cl.filter(pl.col("ano_mes") == "2020-12")
        return dez.filter(pl.col("classe") == "PN").row(0, named=True), dez.filter(pl.col("classe") == "ON").row(0, named=True)

    # sem o fracionário, o evento não aparece: a ON vai ao preço da PN, 9,00 de 20/11
    pn, on = pn_dez(tabela, cot)
    assert pn["origem"] == "mais_liquida" and on["origem"] == "passa_a_preco_da_mais_liquida" and on["preco_novo"] == 9.0
    # o fracionário não dá preço nem volume: a série e a liquidez são as mesmas
    assert pn_dez(tabela, com_frac)[0]["volume_janela"] == pn["volume_janela"]
    # com o EG do fracionário e a quantidade da linha já ajustada (sem as colunas do documento), o preço de 20/11 é de antes: não serve
    pn, on = pn_dez(tabela, com_frac)
    assert pn["marcador_de_evento_depois_do_ultimo"] and on["origem"] == "abaixo_do_limite_sem_preco_de_referencia"
    # a linha inteira de antes do evento (documento de 2019, sem reconstrução): quantidade e preço de antes valem juntos
    antes = tabela.with_columns(ref_efetiva_ON=pl.lit(date(2019, 12, 2)), ref_efetiva_PN=pl.lit(date(2019, 12, 2)),
                                n_eventos_ON=pl.lit(0), n_eventos_PN=pl.lit(0))
    pn, on = pn_dez(antes, com_frac)
    assert not pn["marcador_de_evento_depois_do_ultimo"] and on["origem"] == "passa_a_preco_da_mais_liquida" and on["preco_novo"] == 9.0
    # documento depois do evento, ou reconstrução com evento: a quantidade pode ser a nova, e o preço de antes não serve
    for depois in (antes.with_columns(ref_efetiva_PN=pl.lit(date(2020, 11, 30))), antes.with_columns(n_eventos_ON=pl.lit(1))):
        assert pn_dez(depois, com_frac)[1]["origem"] == "abaixo_do_limite_sem_preco_de_referencia"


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


# --- a composição das units (10/12/2026) ---------------------------------------------------------------------------------------------------------

UNIT = ("XPTO11", "BRXPTOCDAM18")
ZERO = "0" * 64


def _units(composicao=None, entrega="2019-01-01", modo="implicito_senao_por_acao", dias_min=20, **kw) -> dict:
    """Com menos de dias_min pregões em que a unit e as classes negociam juntas, a composição não é conferida pelos preços."""
    return lq.validar_units({"version": "teste", "decisao": "teste", "PRECO_PELA_UNIT": modo, "FAIXA_IMPLICITO": [0.5, 2.0], "TOLERANCIA_PRECOS": 0.02,
                             "DIAS_MIN_CONFERENCIA": dias_min, "pendentes": [],
                             "units": [{"company_id": "BR_CVM_000001", "unit": "XPTO11", "composicao": composicao or {"ON": 1, "PN": 2},
                                        "entrega": entrega, "documento": "FRE teste", "sha256": ZERO, "motivo": "teste"} | kw]})


def _com_a(tabela: pl.DataFrame) -> pl.DataFrame:
    """A data de conhecimento a: o último dia do mês da linha."""
    return tabela.with_columns(a=pl.col("ano_mes").str.to_date("%Y-%m").dt.month_end())


def _unit_liquida(on: dict, pn: dict, unit: dict) -> pl.DataFrame:
    cot = _cotacoes({ON: on, PN: pn, UNIT: unit})
    return cot.with_columns(voltot=pl.when(pl.col("codneg") == "XPTO11").then(1e9).otherwise(pl.col("voltot")))


def test_o_registro_das_units_pede_documento_composicao_e_periodos_sem_sobreposicao():
    registrado = lq.ler_units(ROOT / "versionado/live/capitalizacao")
    assert registrado["PRECO_PELA_UNIT"] in lq.PRECO_PELA_UNIT and {e["unit"] for e in registrado["units"]} >= {"TIET11"}
    assert lq.ler_units(ROOT / "tests") is None
    base = _units()
    for ruim in ({"sha256": "x"}, {"composicao": {"ON": 1, "XX": 2}}, {"composicao": {"ON": 0}}, {"entrega": "2019-13-01"},
                 {"fim": "2018-01-01"}, {"outra": 1}):
        with pytest.raises((SystemExit, ValueError)):
            _units(**({"composicao": ruim.pop("composicao")} if "composicao" in ruim else {}), **ruim)
    dois = {**base, "units": base["units"] + [{**base["units"][0], "unit": "XPTO12", "entrega": "2020-01-01"}]}
    with pytest.raises(SystemExit, match="mesmo período"):
        lq.validar_units(dois)
    with pytest.raises(SystemExit, match="PRECO_PELA_UNIT"):
        lq.validar_units({**base, "PRECO_PELA_UNIT": "outro"})


def test_com_a_outra_classe_liquida_a_classe_vale_o_preco_implicito_da_unit():
    """TAEE11 = 1 ON + 2 PN: com a ON líquida a 10 e a unit a 34 no mesmo pregão, a PN vale (34 − 10) / 2 = 12."""
    poucos = {m: 14.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela = _com_a(_tabela(poucos))
    cot = _unit_liquida({m: 10.0 for m in ANTES + MESES}, poucos, {m: 34.0 for m in ANTES + MESES})
    classes, mapa = lq.medir(tabela, cot, REGRA, _units())
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == lq.IMPLICITO and dez["preco_novo"] == 12.0 and dez["unit"] == "XPTO11" and dez["preco_unit"] == 34.0
    assert dez["pregao_unit"] == date(2020, 12, 20) and dez["causa_unit"] is None
    on = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "ON").row(0, named=True)
    assert on["origem"] == "mais_liquida" and on["unit"] is None  # a ON líquida fica com o próprio preço
    fix, casos = lq.decisoes(classes, REGRA)
    linha = fix.filter(pl.col("ano_mes") == "2020-12").row(0, named=True)
    assert linha["@depois"] == 100 * 10.0 + 100 * 12.0 and "unit XPTO11 a 34.00 em 2020-12-20, composição: FRE teste" in linha["@documento"]
    assert casos.filter(pl.col("ano_mes") == "2020-12").height == 0
    # sem a composição registrada, ou com documento entregue depois da linha, a classe fica como está e a linha vai aos casos
    for units in (None, _units(entrega="2021-01-01")):
        classes, _ = lq.medir(tabela, cot, REGRA, units)
        dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
        assert dez["origem"] == lq.UNIT and dez["preco_novo"] == 14.0
        assert lq.decisoes(classes, REGRA)[1].filter(pl.col("ano_mes") == "2020-12")["caso"].to_list() == ["liquidez_classe_unit_e_o_papel_liquido"]


def test_implicito_fora_da_faixa_ou_sem_classe_liquida_vale_o_preco_por_acao_da_unit():
    """Um negócio solto da outra classe distorce o implícito (006505 em 2015-11): fora de metade a dobro do preço por ação, vale o por ação."""
    poucos = {m: 14.0 for m in ("2020-03", "2020-06", "2020-12")}
    tabela = _com_a(_tabela(poucos))
    cot = _unit_liquida({m: 10.0 for m in ANTES + MESES}, poucos, {m: 12.0 for m in ANTES + MESES})  # implícito (12 − 10) / 2 = 1, por ação 4
    classes, _ = lq.medir(tabela, cot, REGRA, _units())
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == lq.POR_ACAO and dez["preco_novo"] == 4.0 and dez["causa_unit"] == "implicito_fora_da_faixa"
    # sem implícito, a ON que atinge o limite também vale o preço por ação: o pacote fecha com a unit (1 × 4 + 2 × 4 = 12)
    on = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "ON").row(0, named=True)
    assert on["origem"] == lq.POR_ACAO and on["preco_novo"] == 4.0
    # no modo só implícito, a classe fica como está e a linha vai aos casos, com a causa própria
    classes, _ = lq.medir(tabela, cot, REGRA, _units(modo="implicito"))
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == lq.UNIT and dez["preco_novo"] == 14.0
    assert lq.decisoes(classes, REGRA)[1].filter(pl.col("ano_mes") == "2020-12")["caso"].to_list() == ["liquidez_classe_unit_sem_preco_pela_composicao"]
    # no modo por ação, o por ação vale mesmo com o implícito dentro da faixa
    cot = _unit_liquida({m: 10.0 for m in ANTES + MESES}, poucos, {m: 34.0 for m in ANTES + MESES})
    classes, _ = lq.medir(tabela, cot, REGRA, _units(modo="por_acao"))
    dez = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert dez["origem"] == lq.POR_ACAO and dez["preco_novo"] == pytest.approx(34.0 / 3)


def test_sem_classe_liquida_na_composicao_todas_valem_o_preco_por_acao_e_sem_unit_no_mes_ficam_como_estao():
    """Taesa em 2017-05: ON e PN começam a negociar soltas e nenhuma atinge o limite; as duas valem a unit dividida pelas três ações."""
    poucos_pn = {m: 14.0 for m in ("2020-03", "2020-06", "2020-12")}
    poucos_on = {m: 9.0 for m in ("2020-02", "2020-07", "2020-12")}
    tabela = _com_a(_tabela(poucos_pn, on_preco=9.0))
    cot = _unit_liquida(poucos_on, poucos_pn, {m: 30.0 for m in ANTES + MESES})
    classes, _ = lq.medir(tabela, cot, REGRA, _units())
    dez = classes.filter(pl.col("ano_mes") == "2020-12").sort("classe")
    assert dez["origem"].to_list() == [lq.POR_ACAO, lq.POR_ACAO] and dez["preco_novo"].to_list() == [10.0, 10.0]
    # a unit sem pregão no mês (acabou, como a STBP11 em 08/2016): fica como está, com a causa
    cot = _unit_liquida(poucos_on, poucos_pn, {m: 30.0 for m in ANTES + MESES[:-1]})
    classes, _ = lq.medir(tabela, cot, REGRA, _units())
    pn = classes.filter(pl.col("ano_mes") == "2020-12", pl.col("classe") == "PN").row(0, named=True)
    assert pn["origem"] == lq.UNIT and pn["causa_unit"] == "unit_sem_negocio_no_mes" and pn["preco_novo"] == 14.0


def test_a_composicao_que_nao_reproduz_a_unit_nos_precos_da_b3_para():
    on = {m: 10.0 for m in ANTES + MESES}
    pn = {m: 12.0 for m in ANTES + MESES}
    tabela = _com_a(_tabela(pn))
    cot = _unit_liquida(on, pn, {m: 34.0 for m in ANTES + MESES})  # 1 ON + 2 PN = 34
    classes, mapa = lq.medir(tabela, cot, REGRA, _units(dias_min=2))
    conf = lq.conferir_units(_units(dias_min=2), mapa, cot).row(0, named=True)
    assert conf["conferida"] and conf["desvio_mediano"] == 0.0 and conf["pregoes"] == 24
    with pytest.raises(SystemExit, match="não reproduz a unit"):
        lq.medir(tabela, cot, REGRA, _units({"ON": 1, "PN": 3}, dias_min=2))
    # com menos pregões que DIAS_MIN_CONFERENCIA, a entrada fica listada sem conferência e não para
    assert not lq.conferir_units(_units({"ON": 1, "PN": 3}, dias_min=25), mapa, cot)["conferida"][0]
    # com o fim da composição antes dos pregões, não há o que conferir e a entrada fica listada sem conferência
    curta = lq.conferir_units(_units({"ON": 1, "PN": 3}, entrega="2010-01-01", fim="2011-01-01", dias_min=2), mapa, cot).row(0, named=True)
    assert not curta["conferida"] and curta["pregoes"] == 0


def test_a_unit_com_desvio_aceito_pelo_documento_so_para_acima_dele():
    """CTAX11 (decisão de 14/12/2026, cartão "Aceitar pelo estatuto"): o estatuto prova 1 ON + 4 PN e o desvio de cerca de 2,5% nos preços fica
    anotado como de mercado; acima do desvio aceito, para como as outras."""
    on = {m: 10.0 for m in ANTES + MESES}
    pn = {m: 12.0 for m in ANTES + MESES}
    tabela = _com_a(_tabela(pn))
    cot = _unit_liquida(on, pn, {m: 33.0 for m in ANTES + MESES})  # 1 ON + 2 PN = 34: desvio 3%
    with pytest.raises(SystemExit, match="limite 2.0%"):
        lq.medir(tabela, cot, REGRA, _units(dias_min=2))
    _, mapa = lq.medir(tabela, cot, REGRA, _units(dias_min=2, desvio_aceito=0.05))
    conf = lq.conferir_units(_units(dias_min=2, desvio_aceito=0.05), mapa, cot).row(0, named=True)
    assert conf["conferida"] and conf["desvio_mediano"] == pytest.approx(1 / 33) and conf["desvio_aceito"] == 0.05
    with pytest.raises(SystemExit, match="limite 2.5%"):
        lq.conferir_units(_units(dias_min=2, desvio_aceito=0.025), mapa, cot)
    for ruim in (0.01, 0.2, "0.05"):  # abaixo da tolerância, acima do teto ou fora do tipo
        with pytest.raises(SystemExit, match="desvio_aceito"):
            _units(desvio_aceito=ruim)
    registrado = lq.ler_units(ROOT / "versionado/live/capitalizacao")
    ctax = [e for e in registrado["units"] if e["unit"] == "CTAX11"]
    assert len(ctax) == 1 and ctax[0]["desvio_aceito"] == 0.05 and ctax[0]["fim"] == "2016-04-20" and registrado["pendentes"] == []
    assert [e["unit"] for e in registrado["units"] if "desvio_aceito" in e] == ["CTAX11"]


# --- o giro mínimo (decisão de 11/12/2026, cartões "Giro mínimo de 0,001%" e "Giro com três salvaguardas") -------------------------------------

def _giro(extra: dict | None = None, q_on=1e12, regra=REGRA, decididas=frozenset()):
    """Só a ON na linha (1 milhão por mês na B3): com 1e12 ações a 10, o giro de 12 meses é 1,2e-6, abaixo do mínimo de 1e-5."""
    tabela = _tabela({}, q_pn=0.0, q_on=q_on)
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}} | (extra or {}))
    mapa = lq.mapa_series(tabela, cot, regra)
    return lq.giro(tabela, cot, mapa, regra, decididas)


def test_giro_abaixo_do_minimo_vira_na_com_causa_e_acima_fica():
    assert REGRA["GIRO_MINIMO"] == 0.00001
    fix, casos, med = _giro()
    assert fix.height == 12 and fix["@depois"].null_count() == 12 and set(fix["@correcao"]) == {lq.GIRO} and casos.height == 0
    assert fix["@documento"][0].startswith(f"COTAHIST B3 | regra {REGRA['version']} | NA: giro de 12 meses")
    assert med.filter(pl.col("ano_mes") == "2020-12")["giro_12m"].to_list() == [pytest.approx(1.2e7 / 1e13)]
    fix, _, med = _giro(q_on=1e9)  # 1,2e7 / 1e10 = 1,2e-3
    assert fix.height == 0 and set(med["motivo"]) == {"acima_do_minimo"}


def test_giro_nao_julga_a_linha_com_unit_ou_outra_serie_do_emissor_e_respeita_as_decididas():
    unit = ("XPTO11", "BRXPTOCDAM10")
    fix, _, med = _giro({unit: {m: 30.0 for m in MESES}})  # Taesa, Alupar: o volume está na unit
    assert fix.height == 0 and set(med["motivo"].str.split(" ").list.first()) == {"unit_negociada"}
    fix, _, med = _giro({PN: {m: 9.0 for m in MESES}})  # Schulz 2022-10: a PN negocia e a linha não tem PN
    assert fix.height == 0 and set(med["motivo"].str.split(" ").list.first()) == {"outra_serie_do_emissor_negociada"}
    fix, casos, _ = _giro(decididas={("BR_CVM_000001", "2020-12", "mensal")})
    assert fix.height == 11 and casos["caso"].to_list() == ["liquidez_giro_linha_ja_decidida"]
    sem = {k: v for k, v in REGRA.items() if k != "GIRO_MINIMO"}  # a regra de antes de 11/12/2026: o giro não roda
    assert all(x.height == 0 for x in _giro(regra=lq.validar_regra(sem)))
    with pytest.raises(SystemExit, match="GIRO_MINIMO"):
        lq.validar_regra({**REGRA, "GIRO_MINIMO": 0})


def test_giro_a_classe_estimada_sem_preco_proprio_entra_se_nada_mais_do_emissor_negocia():
    """Americel (conferência P17): a PN entra no valor pelo preço da ON, estimada, sem preço nem série próprios; a linha é julgada pela ON. Com a PN
    negociando na B3 (série fora da linha), não é julgada."""
    assert lq.ESTIMADA_SEM_PRECO_ENTRA
    tabela = _tabela({}, q_pn=1e12, q_on=1e12)  # PN estimada pelo preço da ON em todos os meses
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}})
    fix, _, med = lq.giro(tabela, cot, lq.mapa_series(tabela, cot, REGRA), REGRA)
    assert fix.height == 12 and set(med["motivo"]) == {"abaixo_do_minimo"}
    cot = _cotacoes({ON: {m: 10.0 for m in ANTES + MESES}, PN: {m: 9.0 for m in ANTES + MESES}})
    fix, _, med = lq.giro(tabela, cot, lq.mapa_series(tabela, cot, REGRA), REGRA)
    assert fix.height == 0 and set(med["motivo"].str.split(" ").list.first()) == {"outra_serie_do_emissor_negociada"}


def test_giro_a_linha_que_carrega_o_ultimo_preco_da_serie_e_julgada():
    """Americel 2010-12 (conferência P17b): a linha é a primeira da companhia e carrega o 19,79 do último negócio da AMCE3, de 04/11/2010; o mapa
    casa a série só a partir do primeiro mês com negócio e linha (2011-01), e a linha ficava sem série na janela. Com o preço carregado ao
    centavo, a série vale na janela; com outro preço, ou com o último negócio fora da janela, não."""
    tabela = _tabela({}, q_pn=0.0, q_on=1e12, on_preco=19.79)
    negocios = {m: 19.79 for m in MESES[1:] if m != "2020-07"}  # sem negócio em 2020-01 (a linha carrega o de 2019-11) e em 2020-07
    cot = _cotacoes({ON: {"2019-11": 19.79} | negocios})
    mapa = lq.mapa_series(tabela, cot, REGRA)
    assert mapa.filter("aceita")["de"].to_list() == ["2020-02"]
    fix, _, med = lq.giro(tabela, cot, mapa, REGRA)
    jan = med.filter(pl.col("ano_mes") == "2020-01").row(0, named=True)
    assert jan["julgada"] and jan["motivo"] == "abaixo_do_minimo" and "(preço carregado)" in jan["detalhe"] and fix.height == 12
    # o preço da linha difere do último da série: não se prova que a série é a da linha
    outro = lq.giro(tabela.with_columns(p_ON=pl.when(pl.col("ano_mes") == "2020-01").then(19.80).otherwise(pl.col("p_ON"))), cot, mapa, REGRA)[2]
    assert outro.filter(pl.col("ano_mes") == "2020-01")["motivo"].to_list() == ["sem_serie"]
    # o último negócio antes da linha fica fora da janela de 12 meses
    longe = _cotacoes({ON: {"2018-11": 19.79} | negocios})
    velho = lq.giro(tabela, longe, lq.mapa_series(tabela, longe, REGRA), REGRA)[2]
    assert velho.filter(pl.col("ano_mes") == "2020-01")["motivo"].to_list() == ["sem_serie"]
    assert lq.preco_carregado([("S1", "", ""), ("S2", "", "")], {"S1": [("2020-01", 100)], "S2": [("2020-01", 100)]}, ["2020-01"], 100) is None
