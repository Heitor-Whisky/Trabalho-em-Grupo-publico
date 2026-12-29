"""A tabela das parcelas iguais da B3: cada linha é um registro que as coletas repetem, com contagem e prova coerentes."""
import importlib.util
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.live import market
from marketdata.services.b3_total_return import REPEAT_KEY, REPEAT_UNREAD, cash_events, stock_events, total_return

TABELA = Path("versionado/live/parcelas_b3/parcelas_iguais.csv")
PASTA = Path("versionado/audits/parcelas_b3_20261223")
ROOT = Path(".")
# provento com na coleta de dezembro de 2026, que só o PC tem: a B3 lista o mês depois que ele fecha, e as coletas versionadas param antes
DEPOIS = (pl.col("company_id") == "BR_CVM_016632") & (pl.col("lastDatePriorEx") == "13/11/2026")


def classificar():
    spec = importlib.util.spec_from_file_location("classificar_parcelas", PASTA / "classificar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_a_tabela_cobre_as_repeticoes_das_coletas_com_prova_coerente():
    t = pl.read_csv(TABELA, infer_schema=False).with_columns(pl.col("n", "conta").cast(pl.Int64))
    assert not t.select(REPEAT_KEY).is_duplicated().any() and t.filter((pl.col("n") < 2) | ~pl.col("conta").is_between(1, pl.col("n"))).is_empty()
    assert set(t["prova"]) <= {"documento", "yahoo", "yahoo_uma", "outra_classe", "pendente"}
    assert t.filter(pl.col("prova").is_in(REPEAT_UNREAD) & (pl.col("conta") != 1)).is_empty()
    assert t.filter((pl.col("prova") != "pendente") & (pl.col("evidencia").fill_null("") == "")).is_empty()
    outra = t.filter(pl.col("prova") == "outra_classe")
    assert outra.filter(pl.col("evidencia").str.split(":").list.first() == pl.col("typeStock")).is_empty()  # a prova vem de outra classe, não de outro registro da mesma
    novas = t.filter(DEPOIS)
    assert novas.height == 2 and set(novas["prova"]) == {"documento"}
    assert (novas["conta"] * novas["valueCash"].str.replace(",", ".").cast(pl.Float64) - novas["total_data"].cast(pl.Float64)).abs().max() < 1e-9
    t = t.filter(~DEPOIS)
    g = classificar().grupos().filter(pl.col("n") > 1).select(REPEAT_KEY + [pl.col("n").cast(pl.Int64)])
    assert g.height == t.height and g.join(t, on=REPEAT_KEY + ["n"], nulls_equal=True).height == t.height
    lidos = pl.read_csv(PASTA / "documentos.csv", infer_schema=False).with_columns(pl.col("conta").cast(pl.Int64))
    assert lidos.join(t.filter(pl.col("prova") == "documento"), on=REPEAT_KEY + ["conta"], nulls_equal=True).height == lidos.height


def test_o_total_da_data_soma_todos_os_proventos_com_a_contagem_da_tabela():
    t = pl.read_csv(TABELA, infer_schema=False).filter(~DEPOIS)
    again = classificar().totais(t.drop("total_data"))
    assert again["total_data"].null_count() == 0 and (again["total_data"] - t["total_data"].cast(pl.Float64)).abs().max() < 1e-9
    total = t.filter((pl.col("company_id") == "BR_CVM_020362") & (pl.col("typeStock") == "ON") & (pl.col("lastDatePriorEx") == "30/04/2021"))["total_data"].cast(pl.Float64)
    assert abs(total[0] - .341616) < 1e-6  # as parcelas mais o outro provento do dia


def test_o_passo_do_yahoo_so_decide_quando_uma_combinacao_fecha():
    c = classificar().combinacoes
    assert c([(.02, 2)], .04) == [{0: 2}] and c([(.02, 2)], .02) == [{0: 1}] and c([(.02, 2)], .03) == []
    assert c([(.02, 2), (.01, 1)], .05) == [{0: 2}]
    assert len(c([(.02, 2), (.02, 2)], .06)) == 2  # duas combinações fecham: não decide


def test_os_eventos_documentados_novos_corrigem_a_cemig_e_a_eternit():
    antes = pl.read_csv(ROOT / "versionado/research/eventos_documentados_v15_20261024/eventos_documentados.csv", infer_schema=False)
    novos = pl.read_csv(ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv", infer_schema=False)
    assert novos.head(antes.height).equals(antes)
    # 5 linhas da Eternit e da Cemig; 15 proventos da Smiles S.A. (SMLE3) e o desdobramento da Kroton de 11/09/2014, que a B3 não devolve
    # os 49 proventos da Fras-le lidos nos balanços e a bonificação da ON em 04/2010
    # o grupamento de 8 para 1 da Veste (VSTE3) de 09/02/2023
    # a bonificação de 1 para 10 da Dexco (DXCO3) de 15/12/2021, em janelas_yahoo_b3_20261228
    # e, desde os eventos em ações com documento, as linhas de eventos_acoes_b3_20261223
    # e as doze lidas nos avisos de 24/12/2026, e as dezesseis da outra classe, que ficou sem negócio no dia ex
    acoes_novas = pl.concat([pl.read_csv(ROOT / f"versionado/audits/{p}/eventos.csv", infer_schema=False).select(novos.columns) for p in ("eventos_acoes_b3_20261223", "avisos_ipe_20261224", "distribuicao_sem_marca_20261224")])
    assert novos.tail(acoes_novas.height).equals(acoes_novas.select(novos.columns))
    assert dict(novos[antes.height:novos.height - acoes_novas.height]["code"].value_counts().iter_rows()) == {"FRAS": 50, "SMLE": 15, "CMIG": 4, "ETER": 1, "COGN": 1, "LLIS": 1, "DXCO": 1}
    assert novos.is_duplicated().sum() == 0
    base = pl.read_csv(PASTA / "base_do_provento.csv", infer_schema=False)
    assert base.filter(pl.col("base") == "nova")["ticker"].to_list() == ["CMIG3"] and set(base["base"]) == {"nova", "antiga"}

    def serie(ticker, company, isin, dias, precos):
        return pl.DataFrame({"provider_symbol": [ticker + ".B3"] * 2, "company_id": [company] * 2, "share_type": ["ON"] * 2, "isin": [isin] * 2, "date": dias, "close": precos})
    arquivo = ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv"
    # Cemig: 1 ação vira 1,5 e cada uma das 1,5 recebe R$ 4,9879849767 por mil
    barras = serie("CMIG3", "BR_CVM_002453", "BRCMIGACNOR7", [date(2007, 4, 26), date(2007, 4, 27)], [.07434, .04600])
    dinheiro, acoes = market.documented_records(arquivo, barras)
    b3 = [{"company_id": "BR_CVM_002453", "typeStock": "ON", "corporateAction": "DIVIDENDO", "lastDatePriorEx": "26/04/2007", "valueCash": "4,9879849767",
           "quotedPerShares": "1000", "dateApproval": "26/04/2007"}]
    s, _ = total_return(barras, cash_events(b3 + dinheiro), stock_events(acoes), cash_formula="canonical")
    assert abs(s["adjusted_close"][1] / s["adjusted_close"][0] - 1.5 * (.04600 + .0049879849767) / .07434) < 1e-9
    # Eternit: 1,05 vez 2
    barras = serie("ETER3", "BR_CVM_005762", "BRETERACNOR3", [date(2007, 4, 25), date(2007, 4, 26)], [17.75, 8.40])
    dinheiro, acoes = market.documented_records(arquivo, barras)
    bonus = {**acoes[0], "label": "BONIFICACAO", "factor": "5"}
    vazio = cash_events(b3)
    s, _ = total_return(barras, vazio, stock_events(acoes + [bonus]), cash_formula="canonical")
    assert abs(s["adjusted_close"][1] / s["adjusted_close"][0] - 2.1 * 8.40 / 17.75) < 1e-9


def test_a_trava_acusa_a_cemig_sem_as_parcelas_mesmo_com_o_complemento():
    from marketdata.cadeia_base.retornos import missing_installments

    t = pl.read_csv(TABELA, infer_schema=False)
    barras = pl.DataFrame({"provider_symbol": ["CMIG3.B3"] * 2, "company_id": ["BR_CVM_002453"] * 2, "share_type": ["ON"] * 2, "isin": ["BRCMIGACNOR7"] * 2,
                           "date": [date(2007, 4, 26), date(2007, 4, 27)], "close": [.07434, .04600]})
    dinheiro, acoes = market.documented_records(ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv", barras)
    b3 = classificar().registros().filter((pl.col("company_id") == "BR_CVM_002453") & (pl.col("lastDatePriorEx") == "26/04/2007")).to_dicts()
    faltam = lambda registros, tabela: missing_installments(total_return(barras, cash_events(registros, tabela), stock_events(acoes), cash_formula="canonical")[0], t).height
    assert faltam(b3 + dinheiro, t) == 0
    assert faltam(b3 + dinheiro, None) == 1  # o complemento sozinho não cobre as parcelas que faltam
    assert faltam(b3, t) == 1  # nem as parcelas cobrem o complemento
