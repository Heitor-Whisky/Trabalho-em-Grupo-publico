"""Unit tests for CVM cadastral, FCA, financial statements and shares outstanding parsers."""

from pathlib import Path
import zipfile
import pytest

from marketdata.sources.cvm.parser_cad import CadastralParser
from marketdata.sources.cvm.parser_fca import FCAParser
from marketdata.sources.cvm.parser_shares import SharesOutstandingParser
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser


def test_cadastral_parser(tmp_path: Path):
    csv_file = tmp_path / "cad_cia_aberta.csv"
    content = (
        "CNPJ_CIA;DENOM_SOCIAL;DENOM_COMERC;DT_REG;DT_CONST;DT_CANCEL;MOTIVO_CANCEL;SIT;DT_INI_SIT;CD_CVM;SETOR_ATIV;TP_MERC;CATEG_REG\n"
        "33.000.167/0001-01;PETROLEO BRASILEIRO S.A. PETROBRAS;PETROBRAS;1977-07-20;1953-10-03;;;ATIVO;1977-07-20;009512;Petróleo e Gás;;Categoria A\n"
        "33.592.510/0001-54;VALE S.A.;VALE;1942-06-01;1942-06-01;;;ATIVO;1942-06-01;004170;Mineração;;Categoria A\n"
    )
    csv_file.write_text(content, encoding="latin1")

    parser = CadastralParser()
    df = parser.parse(csv_file)

    assert len(df) == 2
    petr = df.filter(df["cd_cvm"] == "009512").to_dicts()[0]
    assert petr["company_id"] == "BR_CVM_009512"
    assert petr["cnpj"] == "33000167000101"
    assert petr["corporate_name"] == "PETROLEO BRASILEIRO S.A. PETROBRAS"
    assert petr["status"] == "ATIVO"
    assert petr["sector"] == "Petróleo e Gás"


def test_fca_parser(tmp_path: Path):
    zip_file = tmp_path / "fca_cia_aberta_2023.zip"
    fca_csv = (
        "CNPJ_Companhia;Data_Referencia;Codigo_Negociacao;Valor_Mobiliario;Segmento\n"
        "33.000.167/0001-01;2023-01-01;PETR4;Ações Preferenciais;Nível 2\n"
        "33.000.167/0001-01;2023-01-01;PETR3;Ações Ordinárias;Nível 2\n"
        "33.592.510/0001-54;2023-01-01;VALE3;Ações Ordinárias;Novo Mercado\n"
    )
    with zipfile.ZipFile(zip_file, "w") as z:
        z.writestr("fca_cia_aberta_valor_mobiliario_2023.csv", fca_csv.encode("latin1"))

    parser = FCAParser()
    df = parser.parse(zip_file)

    assert len(df) == 3
    tickers = set(df["ticker"].to_list())
    assert tickers == {"PETR4", "PETR3", "VALE3"}

    petr4 = df.filter(df["ticker"] == "PETR4").to_dicts()[0]
    assert petr4["share_class"] == "PN"
    assert petr4["listing_segment"] == "Nível 2"
    assert petr4["cnpj"] == "33000167000101"


def test_statements_parser(tmp_path: Path):
    zip_file = tmp_path / "dfp_cia_aberta_2023.zip"

    # Root metadata with filing date DT_RECEB
    meta_csv = (
        "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;CATEG_DOC;ID_DOC;DT_RECEB;LINK_DOC\n"
        "33.000.167/0001-01;2023-12-31;1;PETROBRAS;009512;DFP;12345;2024-03-07;http://doc\n"
    )

    # DRE con
    dre_csv = (
        "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;GRUPO_DFP;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_INI_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA\n"
        "33.000.167/0001-01;2023-12-31;1;PETROBRAS;009512;DF Consolidado - DRE;REAL;MIL;ÚLTIMO;2023-01-01;2023-12-31;3.01;Receita de Venda;511994000.00\n"
        "33.000.167/0001-01;2023-12-31;1;PETROBRAS;009512;DF Consolidado - DRE;REAL;MIL;ÚLTIMO;2023-01-01;2023-12-31;3.11;Lucro Líquido;124606000.00\n"
    )

    # BPA con
    bpa_csv = (
        "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;GRUPO_DFP;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA\n"
        "33.000.167/0001-01;2023-12-31;1;PETROBRAS;009512;DF Consolidado - BPA;REAL;MIL;ÚLTIMO;2023-12-31;1;Ativo Total;1000000000.00\n"
    )

    with zipfile.ZipFile(zip_file, "w") as z:
        z.writestr("dfp_cia_aberta_2023.csv", meta_csv.encode("latin1"))
        z.writestr("dfp_cia_aberta_DRE_con_2023.csv", dre_csv.encode("latin1"))
        z.writestr("dfp_cia_aberta_BPA_con_2023.csv", bpa_csv.encode("latin1"))

    parser = FinancialStatementsParser()
    df = parser.parse(zip_file)

    assert len(df) == 3
    dre = df.filter(df["account_code"] == "3.01").to_dicts()[0]
    assert dre["company_id"] == "BR_CVM_009512"
    assert dre["statement_type"] == "DRE"
    assert dre["scale"] == "MIL"
    assert dre["value"] == 511994000.00
    # Normalized value should be multiplied by 1000
    assert dre["value_normalized"] == 511994000.00 * 1000.0
    assert dre["filing_date"] == "2024-03-07"
    assert dre["period_type"] == "ANNUAL"


def test_shares_outstanding_parser(tmp_path: Path):
    zip_file = tmp_path / "dfp_cia_aberta_2023.zip"
    shares_csv = (
        "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;QT_ACAO_ORDIN_CAP_INTEGR;QT_ACAO_PREF_CAP_INTEGR;QT_ACAO_TOTAL_CAP_INTEGR\n"
        "33.000.167/0001-01;2023-12-31;1;PETROBRAS;009512;7442454142;5602042782;13044496924\n"
    )
    with zipfile.ZipFile(zip_file, "w") as z:
        z.writestr(
            "dfp_cia_aberta_composicao_capital_2023.csv", shares_csv.encode("latin1")
        )

    parser = SharesOutstandingParser()
    df = parser.parse(zip_file)

    assert len(df) == 3
    classes = set(df["share_class"].to_list())
    assert classes == {"ON", "PN", "TOTAL"}

    on = df.filter(df["share_class"] == "ON").to_dicts()[0]
    assert on["shares_issued"] == 7442454142
    assert (
        on["shares_outstanding"] is None
    )  # treasury quantity absent from this fixture
    total = df.filter(df["share_class"] == "TOTAL").to_dicts()[0]
    assert total["shares_issued"] == 13044496924
    assert total["shares_outstanding"] is None
