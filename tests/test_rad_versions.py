"""v15, phase 2: the RAD reader (marketdata.sources.cvm.rad_versions), on synthetic packages of both layouts."""
import io
import zipfile
from decimal import Decimal

from marketdata.sources.cvm import rad_versions as rv


def zip_bytes(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return out.getvalue()


def legacy_delivery(revenue_name="Receita"):
    """ENET layout: a delivery zip whose .dfp is itself a zip of XML files. Periods 1-3 (last, prior, third year)."""
    periods = "".join(f"<PeriodoDemonstracaoFinanceira><NumeroIdentificacaoPeriodo>{k}</NumeroIdentificacaoPeriodo>"
                      f"<DataInicioPeriodo>{y}-01-01T00:00:00</DataInicioPeriodo><DataFimPeriodo>{y}-12-31T00:00:00</DataFimPeriodo>"
                      "</PeriodoDemonstracaoFinanceira>" for k, y in ((1, 2015), (2, 2014), (3, 2013)))

    def item(statement, scope, code, name, values):
        cells = "".join(f"<ValorConta{k}>{v}</ValorConta{k}>" for k, v in enumerate(values, 1))
        return (f"<InfoFinaDFin><PlanoConta><NumeroConta>{code}</NumeroConta><VersaoPlanoConta>"
                f"<CodigoTipoDemonstracaoFinanceira>{statement}</CodigoTipoDemonstracaoFinanceira>"
                f"<CodigoTipoInformacaoFinanceira>{scope}</CodigoTipoInformacaoFinanceira></VersaoPlanoConta></PlanoConta>"
                f"<DescricaoConta1>{name}</DescricaoConta1>{cells}</InfoFinaDFin>")

    accounts = (item("4", "2", "3.01", revenue_name, ["100.0000000000", "90.0000000000", "80.0000000000"])
                + item("2", "2", "1", "Ativo Total", ["500", "450", "0"])
                + item("8", "2", "5.01", "DMPL", ["1", "1", "1"]))  # DMPL stays out
    inner = zip_bytes({"InfoFinaDFin.xml": f"<ArrayOfInfoFinaDFin>{accounts}</ArrayOfInfoFinaDFin>",
                       "PeriodoDemonstracaoFinanceira.xml": f"<ArrayOfPeriodoDemonstracaoFinanceira>{periods}</ArrayOfPeriodoDemonstracaoFinanceira>",
                       "FormularioDemonstracaoFinanceiraDFP.xml": "<FormularioDemonstracaoFinanceira><CodigoEscalaMoeda>2</CodigoEscalaMoeda></FormularioDemonstracaoFinanceira>",
                       "Documento.xml": "<Documento/>", "Outro.xml": "<x/>"})
    return zip_bytes({"002453201512310401.dfp": inner, "relatorio.pdf": b"%PDF"})


def new_itr_delivery(method="Indireto"):
    """Layout from 2024 on: one statements XML with named columns and the embedded PDF attachments."""
    def conta(code, name, **cells):
        body = "".join(f"<{k}>{v}</{k}>" if v is not None else f"<{k} />" for k, v in cells.items())
        return f"<Conta><ContaFixa>True</ContaFixa><CodigoConta>{code}</CodigoConta><DescricaoConta>{name}</DescricaoConta>{body}</Conta>"

    dfc = conta("6.01", "Caixa Operacional", AcumuladoAtualExercicio="7", AcumuladoExercicioAnterior="-1.500").replace(
        "<ContaFixa>", f"<Metodo>{method}</Metodo><ContaFixa>", 1)
    xml = ("<XmlInformacoesTrimestraisFinanceiras><DadosITR>"
           "<DtInicioTrimestreAtual>01/04/2025</DtInicioTrimestreAtual><DtFimTrimestreAtual>30/06/2025</DtFimTrimestreAtual>"
           "<DtInicioExercicioSocialCurso>01/01/2025</DtInicioExercicioSocialCurso>"
           "<DtFimExercicioSocialAnterior>31/12/2024</DtFimExercicioSocialAnterior><EscalaMoeda>2</EscalaMoeda>"
           "<Formulario><DfConsolidadas>"
           f"<BalancoPatrimonialAtivo>{conta('1', 'Ativo Total', TrimestreAtual='1.302.234', ExercicioAnterior='1.354.095')}</BalancoPatrimonialAtivo>"
           "<DemonstracaoResultado>"
           + conta("3.01", "Receita", TrimestreAtual="10", AcumuladoExercicioAtual="25", TrimestreAnterior="9", AcumuladoExercicioAnterior="20")
           + conta("3.99", "Lucro por Ação", TrimestreAtual=None, AcumuladoExercicioAtual=None)
           + conta("3.99.01.01", "ON", TrimestreAtual="0,32776", AcumuladoExercicioAtual="1,04295")
           + "</DemonstracaoResultado>"
           f"<DemonstracaoFluxoCaixa>{dfc}</DemonstracaoFluxoCaixa>"
           "<DemonstracaoMutacoesPatrimonioLiquido><DMPL><Contas>" + conta("5.01", "DMPL", PatrimonioLiquido="1") + "</Contas></DMPL></DemonstracaoMutacoesPatrimonioLiquido>"
           "</DfConsolidadas></Formulario>"
           "<AnexosDocumento><Anexo><ImagemObjetoArquivoPdf>QUJD</ImagemObjetoArquivoPdf></Anexo></AnexosDocumento>"
           "</DadosITR></XmlInformacoesTrimestraisFinanceiras>")
    return zip_bytes({"000094ITR30-06-2025v1.xml": xml, "151217_000094.pdf": b"%PDF", "DadosDocumento.xlsx": b"x",
                      "FormularioDemonstracaoFinanceiraITR.xml": "<f/>", "FormularioCadastral.xml": "<c/>"})


def by_window(parsed):
    return {(r["statement_type"], r["account_code"], r["start_date"], r["end_date"]): r["value"] for r in parsed["rows"]}


def test_listing_row_is_parsed_with_reference_delivery_and_download_arguments():
    row = "$&".join(["002453", "CEMIG", "DFP", "x", "<spanOrder>20151231</spanOrder>31/12/2015",
                     "<spanOrder>20160328</spanOrder>28/03/2016 18:01", "x", "Ativo", "x", "RE",
                     "<i onclick=\"OpenDownloadDocumentos('60912','2','1234','DFP')\"></i>"])
    out = rv.parse_listing(row + "&*", "DFP")
    assert out == [{"cd_cvm": "002453", "document_type": "DFP", "reference_date": "2015-12-31", "delivered_at": "2016-03-28T18:01",
                    "filing_date": "2016-03-28", "status": "Ativo", "version": 2, "presentation": "RE", "sequence": "60912", "protocol": "1234"}]
    assert rv.parse_listing(row, "ITR") == []  # another category's row is not taken


def test_legacy_package_is_reduced_deterministically_and_parsed_by_period():
    delivery = legacy_delivery()
    reduced = rv.reduce_package(delivery)
    assert reduced == rv.reduce_package(delivery)
    assert sorted(zipfile.ZipFile(io.BytesIO(reduced)).namelist()) == [
        "Documento.xml", "FormularioDemonstracaoFinanceiraDFP.xml", "InfoFinaDFin.xml", "ORIGEM.txt", "PeriodoDemonstracaoFinanceira.xml"]
    parsed = rv.parse_package(reduced)
    assert parsed["scale"] == "MIL" and parsed["conflicts"] == []
    w = by_window(parsed)
    assert w[("DRE", "3.01", "2015-01-01", "2015-12-31")] == Decimal("100")
    assert w[("DRE", "3.01", "2014-01-01", "2014-12-31")] == Decimal("90")
    assert w[("BPA", "1", None, "2015-12-31")] == Decimal("500")
    assert ("BPA", "1", None, "2013-12-31") not in w  # a column with only zeros in the statement is a period it does not use
    assert not any(r["statement_type"] == "DMPL" or r["account_code"] == "5.01" for r in parsed["rows"])


def test_character_forbidden_by_xml_in_a_description_is_dropped_and_values_kept():
    # package 51434: "Investimento em controladas - DEB &#x1F;- Pequenas Centrais Hidrelétricas" (a reference XML 1.0 forbids)
    parsed = rv.parse_package(rv.reduce_package(legacy_delivery("Receita &#x1F;- bruta")))
    rows = [r for r in parsed["rows"] if r["account_code"] == "3.01"]
    assert {r["account_name"] for r in rows} == {"Receita - bruta"}
    assert by_window(parsed)[("DRE", "3.01", "2015-01-01", "2015-12-31")] == Decimal("100")

def test_new_layout_maps_named_columns_to_windows_and_drops_attachments():
    reduced = rv.reduce_package(new_itr_delivery())
    z = zipfile.ZipFile(io.BytesIO(reduced))
    assert sorted(z.namelist()) == ["000094ITR30-06-2025v1.xml", "FormularioDemonstracaoFinanceiraITR.xml", "ORIGEM.txt"]
    assert b"AnexosDocumento" not in z.read("000094ITR30-06-2025v1.xml")
    parsed = rv.parse_package(reduced)
    w = by_window(parsed)
    assert w[("BPA", "1", None, "2025-06-30")] == Decimal("1302234")  # thousands dots
    assert w[("BPA", "1", None, "2024-12-31")] == Decimal("1354095")
    assert w[("DRE", "3.01", "2025-04-01", "2025-06-30")] == Decimal("10")
    assert w[("DRE", "3.01", "2025-01-01", "2025-06-30")] == Decimal("25")
    assert w[("DRE", "3.01", "2024-04-01", "2024-06-30")] == Decimal("9")
    assert w[("DRE", "3.01", "2024-01-01", "2024-06-30")] == Decimal("20")
    assert w[("DRE", "3.99.01.01", "2025-04-01", "2025-06-30")] == Decimal("0.32776")  # decimal comma
    assert w[("DFC_MI", "6.01", "2024-01-01", "2024-06-30")] == Decimal("-1500")
    assert not any(k[1] in ("3.99", "5.01") for k in w)  # empty header cells and DMPL stay out
    assert by_window(rv.parse_package(rv.reduce_package(new_itr_delivery("Direto"))))[("DFC_MD", "6.01", "2025-01-01", "2025-06-30")] == Decimal("7")


def test_comparison_with_released_rows_separates_zero_headers_from_missing_values():
    parsed = rv.parse_package(rv.reduce_package(new_itr_delivery()))
    released = [
        {"statement_type": "DRE", "consolidated": True, "account_code": "3.01", "start_date": "2025-04-01", "end_date": "2025-06-30",
         "value_original_canonical": Decimal("10"), "scale": "MIL"},
        {"statement_type": "DRE", "consolidated": True, "account_code": "3.99", "start_date": "2025-04-01", "end_date": "2025-06-30",
         "value_original_canonical": Decimal("0"), "scale": "MIL"},
        {"statement_type": "DRE", "consolidated": True, "account_code": "3.02", "start_date": "2025-04-01", "end_date": "2025-06-30",
         "value_original_canonical": Decimal("-4"), "scale": "MIL"},
        {"statement_type": "BPA", "consolidated": True, "account_code": "1", "start_date": None, "end_date": "2025-06-30",
         "value_original_canonical": Decimal("1302235"), "scale": "MIL"},
    ]
    check = rv.compare_with_released(parsed, released)
    assert (check["checked"], check["missing"], check["missing_zero"], check["different"], check["scale_ok"]) == (4, 1, 1, 1, True)
