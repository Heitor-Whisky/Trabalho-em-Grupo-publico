"""As contas que o próprio documento desmente (marketdata/live/erros_de_conta.py) e as regras que saem delas (marketdata/live/regras_de_conta.py)."""
import hashlib
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import erros_de_conta as ec, notas_vencidas as nv, regras_de_conta as rc, vintage
from marketdata.services.accounting_controls import SELECTORS

ROOT = Path(__file__).resolve().parents[1]
MEIO, TRI = ("2024-01-01", "2024-06-30"), ("2024-04-01", "2024-06-30")
PRIMEIRO = ("2024-01-01", "2024-03-31")


def _linha(documento, entregue, periodo, chave, valor, individual=False, nome=""):
    """``chave``: "DRE 3.11" ou "DMPL 5.05.01 <coluna>"; ``valor`` em R$ mil."""
    quadro, conta, *coluna = chave.split(" ", 2)
    inicio, fim = periodo
    inicio = None if quadro in ("BPP", "BPA") else inicio
    r = {"company_id": "BR_CVM_000001", "document_id": documento, "filing_version": 1, "statement_type": quadro, "account_code": conta, "consolidated": not individual,
         "start_date": inicio, "end_date": fim, "currency": "REAL", "scale": "MIL", "equity_column": coluna[0] if coluna else None, "exercise_order": "ÚLTIMO"}
    return r | {"canonical_id": hashlib.sha256(repr(sorted(r.items(), key=str)).encode()).hexdigest(), "filing_date": entregue, "account_name": nome or conta,
                "analytic_value": valor * 1000.0, "source_sha256": "a" * 64}


def _documento(documento, entregue, periodo, consolidado, individual=None, nomes=None):
    nomes = nomes or {}
    return ([_linha(documento, entregue, periodo, k, v, nome=nomes.get(k, "")) for k, v in consolidado.items()]
            + [_linha(documento, entregue, periodo, k, v, True, nomes.get(k, "")) for k, v in (individual or {}).items()])


def _quadro(linhas):
    return pl.DataFrame(linhas, schema_overrides={"start_date": pl.String, "equity_column": pl.String}, infer_schema_length=None)


def _busca(*documentos, catalogo=None, lidas=None):
    return rc.search(_quadro([r for d in documentos for r in d]), catalogo or {}, "2026-12-25", lidas)


def _novos(resultado):
    """{(documento, início, conta): valor novo em R$ mil, None se vazia, "marca" se a janela não foi informada}."""
    out = {}
    for r in resultado["regras"]:
        m = r["match"]
        out[m["document_id"], m["start_date"], m["account_code"]] = float(r["corrected_value"]) / 1000 if r["action"] == "correct" else None if r["action"] == "restrict" else "marca"
    return out


def _dre(lucro, deles=None, outros=None, **mais):
    d = {"DRE 3.05": lucro + 300, "DRE 3.06": -200, "DRE 3.07": lucro + 100, "DRE 3.08": -100, "DRE 3.09": lucro, "DRE 3.10": 0, "DRE 3.11": lucro}
    if deles is not None:
        d |= {"DRE 3.11.01": deles, "DRE 3.11.02": outros}
    return d | mais


TOTAL, DELES, OUTROS = (f"DMPL 5.05.01 {c}" for c in (ec.TODOS, ec.CONTROLADORES, ec.MINORITARIOS))


def test_o_documento_certo_nao_gera_nada():
    achados = _busca(_documento("1", "2024-05-10", PRIMEIRO, _dre(1000, 900, 100) | {"DVA 7.08.04": 1000, TOTAL: 1000, DELES: 900, OUTROS: 100}, {"DRE 3.11": 900}),
                     _documento("2", "2024-08-10", MEIO, _dre(2500, 2200, 300) | {"DVA 7.08.04": 2500}, {"DRE 3.11": 2200}),
                     _documento("2", "2024-08-10", TRI, _dre(1500, 1300, 200), {"DRE 3.11": 1300}))
    assert not achados["regras"] and not achados["a_ler"]


def test_a_despesa_com_o_sinal_trocado_se_prova_pelo_lucro_do_fluxo_de_caixa():
    # 3.08 de +100 no lugar de -100: o lucro sai 200 acima do que abre o fluxo de caixa
    dre = {"DRE 3.05": 1300, "DRE 3.06": -200, "DRE 3.07": 1100, "DRE 3.08": 100, "DRE 3.09": 1200, "DRE 3.10": 0, "DRE 3.11": 1200}
    nomes = {"DRE 3.08": "Imposto de Renda e Contribuição Social (despesa)", "DFC_MI 6.01.01.01": "Lucro líquido do período"}
    novos = _novos(_busca(_documento("1", "2025-03-10", ("2024-01-01", "2024-12-31"), dre | {"DFC_MI 6.01.01.01": 1000}, nomes=nomes)))
    assert novos["1", "2024-01-01", "3.08"] == -100 and novos["1", "2024-01-01", "3.11"] == 1000 and ("1", "2024-01-01", "3.05") not in novos


def test_o_lucro_desmentido_por_dois_quadros_recebe_o_valor_deles():
    certo = {"DVA 7.08.04": 1000, TOTAL: 1000, DELES: 1000, "DFC_MI 6.01.01.01": 1000}
    errado = _dre(1000, 1000, 0) | {"DRE 3.11": 1700}
    nomes = {"DFC_MI 6.01.01.01": "Lucro líquido do período"}
    achados = _busca(_documento("1", "2025-03-10", ("2024-01-01", "2024-12-31"), errado | certo, {"DRE 3.11": 1000}, nomes))
    assert _novos(achados) == {("1", "2024-01-01", "3.11"): 1000}
    # um quadro só não basta: vai para a leitura, sem regra
    sozinho = _busca(_documento("1", "2025-03-10", ("2024-01-01", "2024-12-31"), _dre(1000) | {"DRE 3.11": 1700, "DVA 7.08.04": 1000}))
    assert not sozinho["regras"]


def test_o_trimestre_em_branco_vira_janela_nao_informada():
    primeiro = _documento("1", "2024-05-10", PRIMEIRO, _dre(1000))
    segundo = _documento("2", "2024-08-10", MEIO, _dre(2500)) + _documento("2", "2024-08-10", TRI, dict.fromkeys(_dre(0), 0))
    novos = _novos(_busca(primeiro, segundo))
    assert set(novos.values()) == {"marca"} and {k[:2] for k in novos} == {("2", "2024-04-01")} and len(novos) == 7
    parado = _documento("2", "2024-08-10", MEIO, _dre(1000)) + _documento("2", "2024-08-10", TRI, dict.fromkeys(_dre(0), 0))
    assert not _busca(primeiro, parado)["regras"]  # o acumulado não andou: o zero pode ser zero


def test_o_trimestre_que_nao_e_a_diferenca_dos_acumulados():
    primeiro = _documento("1", "2024-05-10", PRIMEIRO, _dre(1000, 1000, 0), {"DRE 3.11": 1000})
    acumulado = _documento("2", "2024-08-10", MEIO, _dre(2500, 2500, 0), {"DRE 3.11": 2500})
    errado = _dre(1500, 1500, 0) | {"DRE 3.11": 2100}
    achados = _busca(primeiro, acumulado, _documento("2", "2024-08-10", TRI, errado, {"DRE 3.11": 1500}))
    # as parcelas (3.07 e 3.08) também passam à diferença dos acumulados
    assert _novos(achados) == {("2", "2024-04-01", c): v for c, v in {"3.07": 1500, "3.08": 0, "3.11": 1500}.items()} and achados["regras"][0]["evidence_available_date"] == "2024-08-10"
    # sem nada que confirme a diferença, pode ser reapresentação: alguém lê
    solto = _busca(_documento("1", "2024-05-10", PRIMEIRO, _dre(1000)), _documento("2", "2024-08-10", MEIO, _dre(2500)), _documento("2", "2024-08-10", TRI, _dre(2100)))
    assert not solto["regras"] and [r["tipo"] for r in solto["a_ler"]] == ["trimestre_isolado"]


@pytest.mark.parametrize("tri, meio, primeiro, reapresentado, conta", [
    # os números dos três documentos, em R$ mil: (3.07, 3.08, 3.11, 3.11.01, 3.11.02) de cada janela; o lucro da individual é a 3.11.01
    pytest.param((258206, -33111, 225095, 182687, 42408), (499733, -60091, 439642, 361706, 77936), (262314, -35301, 227013, 179019, 47994), (241527, -26980, 214547, 179019, 35528), "3.11", id="014460 2T13"),
    pytest.param((558253, -88709, 469544, 469544, 0), (1182091, -88763, 1093328, 1093328, 0), (762161, -143607, 618554, 623784, -5230), (623838, -54, 623784, 623784, 0), "3.11", id="018724 2T11"),
    pytest.param((124335, -21243, 101896, 101026, 870), (184437, -29217, 165619, 165966, -347), (107960, -13457, 94503, 64939, 29564), (60100, -7975, 94503, 64939, 29564), "3.07", id="020524 2T24")])
def test_o_trimestre_que_fecha_com_o_acumulado_anterior_reapresentado_nao_muda(tri, meio, primeiro, reapresentado, conta):
    def documento(numero, entregue, periodo, v):
        return _documento(numero, entregue, periodo, {"DRE 3.07": v[0], "DRE 3.08": v[1], "DRE 3.09": v[0] + v[1], "DRE 3.10": v[2] - v[0] - v[1], "DRE 3.11": v[2], "DRE 3.11.01": v[3],
                                                      "DRE 3.11.02": v[4]} | ({OUTROS: v[4]} if periodo != TRI else {}), {"DRE 3.11": v[3]})

    segundo = documento("2", "2024-08-10", MEIO, meio) + documento("2", "2024-08-10", TRI, tri)
    achados = _busca(documento("1", "2024-05-10", PRIMEIRO, primeiro), segundo, documento("3", "2025-05-10", PRIMEIRO, reapresentado))
    do_trimestre = [r for r in achados["a_ler"] if r["tipo"] == "trimestre_isolado"]
    assert not [r for r in achados["regras"] if r["match"]["start_date"] == TRI[0]]
    assert len(do_trimestre) == 1 and f"reapresentação: a conta {conta} publicada fecha" in do_trimestre[0]["leitura"] and "documento 3" in do_trimestre[0]["leitura"]


def test_a_janela_ja_lida_e_mantida_fica_fora_das_propostas():
    ano, certo = ("2024-01-01", "2024-12-31"), {"DVA 7.08.04": 1000, TOTAL: 1000, DELES: 1000}
    documento = _documento("1", "2025-03-10", ano, _dre(1000, 1000, 0) | {"DRE 3.11": 1700} | certo, {"DRE 3.11": 1000})
    lidas = {("1", *ano): (("lucro",), "é o lucro das operações continuadas", "2025-04-01")}
    assert _busca(documento)["regras"]
    achados = _busca(documento, lidas=lidas)
    assert not achados["regras"] and not achados["a_ler"] and "operações continuadas" in achados["ja_lidas"][0]["leitura"]
    # um documento entregue depois da leitura traz a mesma janela: alguém lê de novo
    achados = _busca(documento, _documento("9", "2026-03-10", ano, _dre(1000, 1000, 0) | certo, {"DRE 3.11": 1000}), lidas=lidas)
    assert not achados["regras"] and not achados["ja_lidas"] and "posterior à leitura" in achados["a_ler"][0]["leitura"]


def test_a_janela_que_ficou_a_ler_no_rad_nao_conta_como_mantida():
    """PRIO Forte (027740), 1T24, documentos 142299 e 147791: três lucros diferentes, e ninguém decidiu ainda."""
    lidas = rc.already_read(ROOT)
    certo = {"DVA 7.08.04": 263751, TOTAL: 263751, DELES: 263751}
    for documento, lucro in (("142299", 273234), ("147791", 274144)):
        achados = _busca(_documento(documento, "2024-10-22", PRIMEIRO, _dre(lucro, lucro, 0) | certo), lidas=lidas)
        assert not achados["regras"] and not achados["ja_lidas"] and "sem decisão" in achados["a_ler"][0]["leitura"] and "a ler no RAD" in achados["a_ler"][0]["leitura"]


def test_as_listas_de_janelas_lidas_do_repositorio():
    lidas = rc.already_read(ROOT)
    assert not [k for k, (_, motivo, _) in lidas.items() if motivo == "em_branco"]
    assert lidas["145811", "2023-01-01", "2023-12-31"][0] == ("lucro", "trimestre_isolado") and lidas["30741", "2013-04-01", "2013-06-30"][0] == ("trimestre_isolado",)


def test_o_catalogo_recusa_regra_sem_aprovacao(tmp_path):
    for caminho, regras in ((vintage.CATALOG, []), (vintage.LIVE_RULES, [{"rule_id": "a", "review_status": rc.PROPOSED}])):
        (tmp_path / caminho).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / caminho).write_text(json.dumps({"rules": regras}), encoding="utf8")
    with pytest.raises(ValueError, match="1 regras sem aprovação, como a"):
        vintage.release_catalog(tmp_path)


def test_a_subtracao_errada_da_companhia_vai_para_a_leitura():
    def coluna(receita, lucro):
        return {"DRE 3.01": receita, "DRE 3.05": lucro + 50, "DRE 3.07": lucro + 20, "DRE 3.11": lucro}
    semestre, nove = ("2024-01-01", "2024-06-30"), ("2024-01-01", "2024-09-30")
    segundo = _documento("2", "2024-08-10", semestre, coluna(500, 100) | {"DRE 3.05": 180}) + _documento("2", "2024-08-10", TRI, coluna(300, 60))
    terceiro = _documento("3", "2024-11-10", nove, coluna(900, 190) | {"DRE 3.05": 330})
    # nove meses menos o segundo trimestre (600 de receita), e não menos o semestre (400)
    for errada, fim in ((coluna(600, 130) | {"DRE 3.05": 220, "DRE 3.07": 130}, "menos só o trimestre anterior"), ({"DRE 3.01": -400, "DRE 3.05": -150, "DRE 3.07": -90, "DRE 3.11": -90}, "ao contrário")):
        achados = _busca(segundo, terceiro + _documento("3", "2024-11-10", ("2024-07-01", "2024-09-30"), errada))
        assert not achados["regras"] and [r["tipo"] for r in achados["a_ler"]] == ["subtracao_errada"] and fim in achados["a_ler"][0]["texto"]


@pytest.mark.parametrize("publicado, individual, extra, esperado", [
    # o lucro inteiro na linha dos minoritários, de quem não tem minoritários
    ((0, 1000), 1000, {"BPP 2.03.09": 0}, (1000, 0)),
    # a DMPL do próprio documento dá as duas partes
    ((1000, 0), 900, {TOTAL: 1000, DELES: 900, OUTROS: 100, "BPP 2.03.09": 500}, (900, 100)),
    # as linhas trocadas
    ((100, 900), 900, {"BPP 2.03.09": 500}, (900, 100)),
    # a DVA mostra que os controladores repetem o total
    ((1000, 0), 900, {"DVA 7.08.04": 1000, "DVA 7.08.04.04": 100, "BPP 2.03.09": 500}, (900, 100)),
    # zero desmentido pela individual, e nada prova a divisão: vazio
    ((0, 1000), 700, {"BPP 2.03.09": 500}, (None, None)),
    # a individual não desmente nada
    ((900, 100), 900, {"BPP 2.03.09": 500}, None)])
def test_a_divisao_do_lucro(publicado, individual, extra, esperado):
    novos = _novos(_busca(_documento("1", "2025-03-10", ("2024-01-01", "2024-12-31"), _dre(1000, *publicado) | extra, {"DRE 3.11": individual})))
    if esperado is None:
        assert not novos
    else:
        assert {k[2]: v for k, v in novos.items()} == {c: v for c, v, p in zip(ec.SOCIOS, esperado, publicado) if v != p}


def test_a_depreciacao_zerada_com_e_sem_prova():
    dva = {"DVA 7.04": -300, "DVA 7.04.01": 0, "DVA 7.08.04": 1000}
    nomes = {"DFC_MI 6.01.01.02": "Depreciação e amortização"}
    ano = ("2024-01-01", "2024-12-31")
    com = _novos(_busca(_documento("1", "2025-03-10", ano, _dre(1000) | dva | {"DFC_MI 6.01.01.02": 300}, nomes=nomes)))
    assert com == {("1", "2024-01-01", "7.04.01"): -300}
    sem = _novos(_busca(_documento("1", "2025-03-10", ano, _dre(1000) | dva)))
    assert sem == {("1", "2024-01-01", "7.04.01"): None}


def test_a_linha_que_ja_tem_regra_nao_recebe_outra_e_vale_o_valor_dela():
    linhas = _documento("1", "2025-03-10", ("2024-01-01", "2024-12-31"), _dre(1000, 0, 1000) | {"BPP 2.03.09": 0}, {"DRE 3.11": 1000})
    primeira = _busca(linhas)["regras"]
    assert len(primeira) == 2
    assert not _busca(linhas, catalogo={r["match"]["canonical_id"]: r for r in primeira})["regras"]


def test_a_regra_sai_no_formato_do_catalogo_e_a_pasta_traz_o_que_ler(tmp_path, monkeypatch):
    monkeypatch.setattr(vintage, "release_catalog", lambda root: {"rules": []})
    linhas = _documento("1", "2025-03-10", ("2024-01-01", "2024-12-31"), _dre(1000, 0, 1000) | {"BPP 2.03.09": 0}, {"DRE 3.11": 1000})
    origem = tmp_path / "linhas.parquet"
    _quadro(linhas).write_parquet(origem)
    saidas = {}
    for separado in (False, True):
        resumo = rc.generate(ROOT, [], [origem], tmp_path / str(separado), buckets=2, separate=separado, review_date="2026-12-25")
        saidas[separado] = {p.name: p.read_bytes() for p in (tmp_path / str(separado)).iterdir()}
    assert saidas[False] == saidas[True] and set(saidas[True]) == {"regras_propostas.json", "a_ler.csv", "ja_lidas.csv", "colunas_a_ler.csv", "notas_vencidas.csv", "resumo.json"}
    assert resumo["tipos"]["lucro_na_linha_dos_minoritarios"] == {"regras": 2, "documentos": 1, "companhias": 1, "janelas_a_ler": 0}
    regras = json.loads(saidas[True]["regras_propostas.json"])["rules"]
    curadas = [r for r in json.loads((ROOT / "versionado/live/regras_curadas.json").read_text("utf8"))["rules"] if r["reason"] == "owners_profit_filed_as_non_controlling"]
    assert set(regras[0]) == set(curadas[0]) and set(regras[0]["match"]) == {*SELECTORS, "canonical_id"}
    assert {r["expected_normalized_value"] for r in regras} == {"0", "1000000"} and {r["corrected_value"] for r in regras} == {"0", "1000000"}


def test_todo_motivo_curado_desta_familia_tem_um_tipo():
    """Uma regra curada com motivo desconhecido deixaria de valer como achado do mesmo tipo. Os sem tipo ficam na lista, com o porquê."""
    curadas = json.loads((ROOT / "versionado/live/regras_curadas.json").read_text("utf8"))["rules"]
    motivos = {r["reason"] for r in curadas if r["rule_id"].startswith(tuple({p for p, *_ in ec.TIPOS.values()}))}
    assert motivos - set(rc.TYPES) - {m for m, _ in ec.VAZIAS.values()} == set()


def _balanco(documento, entregue, fim, contas, nomes=None):
    periodo = (None, fim)
    return [_linha(documento, entregue, periodo, k, v, nome=(nomes or {}).get(k, "")) for k, v in contas.items()]


def test_a_nota_vencida_e_avisada_so_enquanto_a_conta_estiver_la(tmp_path):
    nota = {"company_id": "BR_CVM_000001", "start": "2024-01-01", "end": "2024-12-31", "source": "lida"}
    dicionario = {nv.NOTE: {"enabled": True, "notes": [nota | {"name": "cessao de recebiveis"}]}, nv.CASH: {"enabled": True, "tolerance": "2000", "version": "v", "source": "s", "notes": [nota]},
                  "restricted_cash_words": ["restrit"]}
    nomes = {"BPP 2.01.05.02.05": "Cessão de Recebíveis", "BPA 1.01.02.01": "Aplicações"}
    contas = {"BPP 2.01.05.02.05": 500, "BPA 1.01.01": 100, "BPA 1.01.02": 300, "DFC_MI 6.05.02": 400}
    linhas = (_balanco("1", "2025-03-10", "2024-12-31", contas, nomes) + _balanco("2", "2025-05-10", "2025-03-31", contas, nomes)
              + _balanco("3", "2025-08-10", "2025-06-30", contas | {"BPP 2.01.05.02.05": 0, "DFC_MI 6.05.02": 250}, nomes))  # a diferença já não são as aplicações
    origem = tmp_path / "saldos.parquet"
    _quadro(linhas).write_parquet(origem)
    aviso = nv.expired([origem], dicionario)
    assert aviso.select("chave", "document_id", "valor", "lida_ate").rows() == [(nv.CASH, "2", 300_000.0, "2024-12-31"), (nv.NOTE, "2", 500_000.0, "2024-12-31")]
    # a leitura que respondeu "não" também conta como lida
    assert nv.expired([origem], dicionario, {(nv.NOTE, "BR_CVM_000001"): "2025-03-31"})["chave"].to_list() == [nv.CASH]
    assert nv.expired([origem], dicionario | {nv.CASH: {"enabled": False}, nv.NOTE: {"enabled": False}}).is_empty()


def test_as_leituras_do_repositorio_entram_no_aviso():
    lidas = nv.readings(ROOT)
    assert lidas and all(chave == nv.NOTE and data > "2010" for (chave, _), data in lidas.items())
    assert {n["company_id"] for n in nv.load(ROOT)[nv.NOTE]["notes"]} <= {c for _, c in lidas}


@pytest.mark.parametrize("ordem, individual, no_fim, noutro_dia, mutacao, regras, a_ler", [
    ("PENÚLTIMO", 5000, None, 0, None, 1, 0),  # o ITR: o balanço do ano anterior é o de dezembro, e não o do fim da janela
    ("PENÚLTIMO", 5000, 0, 0, None, 0, 0),  # a DFP traz o balanço no fim da janela, em zero: o motor já preenche
    ("ÚLTIMO", 5000, 0, 0, None, 0, 0),
    ("PENÚLTIMO", 5000, 0, 7, None, 0, 0),  # os minoritários só entraram depois da janela
    ("ÚLTIMO", 5000, 7, 0, None, 0, 1),
    ("PENÚLTIMO", 5000, None, 7, None, 0, 1),
    ("PENÚLTIMO", 5000, None, 0, 8000, 0, 1),  # a mutação desmente o total
    ("PENÚLTIMO", 4000, None, 0, None, 0, 0),  # a individual não é o total: a divisão não se prova
])
def test_as_partes_em_zero_vao_para_os_controladores(ordem, individual, no_fim, noutro_dia, mutacao, regras, a_ler):
    linhas = [r | {"exercise_order": ordem} for r in _documento("1", "2025-08-01", MEIO, _dre(5000, 0, 0) | ({TOTAL: mutacao} if mutacao else {}), {"DRE 3.11": individual})]
    linhas += _documento("1", "2025-08-01", ("", "2024-12-31"), {"BPP 2.03.09": noutro_dia})
    linhas += _documento("1", "2025-08-01", MEIO, {"BPP 2.03.09": no_fim}) if no_fim is not None else []
    achado = _busca(linhas)
    zero = [r for r in achado["regras"] if r["rule_id"].startswith("OWNERS_BLANK_AS_ZERO_")]
    assert [(r["match"]["account_code"], float(r["corrected_value"])) for r in zero] == [("3.11.01", 5e6)] * regras
    assert [r["tipo"] for r in achado["a_ler"] if r["tipo"] == "partes_em_zero"] == ["partes_em_zero"] * a_ler


def test_as_partes_em_zero_num_documento_em_unidades_pedem_leitura():
    linhas = [r | {"exercise_order": "PENÚLTIMO", "scale": "UNIDADE"} for r in _documento("1", "2025-08-01", MEIO, _dre(170, 0, 0), {"DRE 3.11": 170})]
    achado = _busca(linhas)
    assert not achado["regras"] and [r["tipo"] for r in achado["a_ler"]] == ["partes_em_zero"] and "escala" in achado["a_ler"][0]["leitura"]


def test_as_partes_em_zero_valem_desde_a_prova_da_individual():
    """019100: a individual só bate com o total depois de uma regra, e a data dessa regra conta."""
    linhas = [r | {"exercise_order": "PENÚLTIMO"} for r in _documento("1", "2025-08-01", MEIO, _dre(5000, 0, 0), {"DRE 3.11": 4000})]
    da_individual = next(r for r in linhas if not r["consolidated"])
    regra = {"rule_id": "X", "action": "correct", "corrected_value": "5000000", "evidence_available_date": "2025-10-01", "match": {"canonical_id": da_individual["canonical_id"]}}
    achadas = _busca(linhas, catalogo={da_individual["canonical_id"]: regra})["regras"]
    assert [(r["match"]["account_code"], r["evidence_available_date"]) for r in achadas] == [("3.11.01", "2025-10-01")]
