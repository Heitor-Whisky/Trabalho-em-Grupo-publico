"""Point-in-time sector from the FCA history: latest FCA received up to each date; nothing later is used for an earlier date."""
import io
import zipfile
from datetime import date

import polars as pl

from marketdata.services.sector_history import sector_as_of, sector_history


def archive(path, year, rows):
    main = "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;CATEG_DOC;ID_DOC;DT_RECEB;LINK_DOC\n" + "".join(
        f"x;{year}-01-01;{v};N;{code};FCA;{doc};{received};l\n" for code, v, doc, received, _ in rows)
    geral = "CNPJ_Companhia;Data_Referencia;Versao;ID_Documento;Codigo_CVM;Setor_Atividade;Situacao_Registro_CVM;Situacao_Emissor\n" + "".join(
        f"x;{year}-01-01;{v};{doc};{code};{sector};Ativo;Fase Operacional\n" for code, v, doc, _, sector in rows)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"fca_cia_aberta_{year}.csv", main.encode("latin1"))
        z.writestr(f"fca_cia_aberta_geral_{year}.csv", geral.encode("latin1"))


def test_sector_as_of_uses_the_fca_received_up_to_the_date(tmp_path):
    archive(tmp_path / "fca_cia_aberta_2019.zip", 2019, [("1001", 1, 10, "2019-01-10", "Alimentos")])
    archive(tmp_path / "fca_cia_aberta_2020.zip", 2020, [("1001", 1, 20, "2020-05-20", "Comércio (Atacado e Varejo)")])
    history = sector_history(sorted(tmp_path.glob("*.zip")))
    assert history["company_id"].unique().to_list() == ["BR_CVM_001001"]
    rows = pl.DataFrame(dict(company_id=["BR_CVM_001001"] * 3 + ["BR_CVM_009999"],
                             formation_date=[date(2018, 12, 31), date(2020, 3, 31), date(2020, 6, 30), date(2020, 6, 30)]))
    out = sector_as_of(rows, history).sort("company_id", "formation_date")
    assert out["fca_sector"].to_list() == [None, "Alimentos", "Comércio (Atacado e Varejo)", None]


def test_fca_sector_columns_and_dividend_test_state(tmp_path):
    import pandas as pd
    import pytest
    from marketdata.services.quality_flags import dividend_test_state, fca_sector_columns
    archive(tmp_path / "fca_cia_aberta_2019.zip", 2019, [("1001", 1, 10, "2019-01-10", "Alimentos")])
    panel = pd.DataFrame(dict(company_id=["BR_CVM_001001", "BR_CVM_001001", "BR_CVM_009999"], formation_date=pd.to_datetime(["2018-12-31", "2019-03-31", "2019-03-31"])))
    out = fca_sector_columns(panel, sorted(tmp_path.glob("*.zip")), {"Alimentos": "Consumo"})
    assert out.setor_fca_na_data.fillna("-").tolist() == ["-", "Alimentos", "-"] and out.macrossetor_fca_na_data.fillna("-").tolist() == ["-", "Consumo", "-"]
    with pytest.raises(ValueError, match="sem macrossetor"):
        fca_sector_columns(panel, sorted(tmp_path.glob("*.zip")), {})
    windows = pd.DataFrame(dict(company_id=["A", "A", "B", "C", "D"], formation_date=pd.to_datetime(["2020-03-31"] * 5), provider_symbol=["A3", "A3", "B3", "C3", "D3"][:5],
                                entry_3m=pd.to_datetime(["2020-04-01"] * 5), exit_3m=pd.to_datetime(["2020-07-01"] * 5),
                                return_cross_check=["somente_b3", "concordante", "corrigido_para_b3", "somente_b3", None],
                                provento_repetido_na_janela=[None, None, "codigo_duplo", None, None]))
    v9_alerts = pd.DataFrame(dict(company_id=["A", "B"], formation_date=["2020-03-31", "2020-03-31"]))
    v9_returns = pd.DataFrame(dict(company_id=["A", "B"], formation_date=["2020-03-31", "2020-03-31"], provider_symbol=["A3", "B3"], entry=["2020-04-01", "2020-04-01"],
                                   exit=["2020-07-01", "2020-07-01"], horizon_months=[3, 3]))
    state = dividend_test_state(windows.drop_duplicates("company_id"), 3, v9_alerts, v9_returns).provento_repetido_estado.tolist()
    assert [x if isinstance(x, str) else None for x in state] == ["sem_repeticao", "codigo_duplo", "nao_testado", None]
    assert dividend_test_state(windows.iloc[[1]], 3, v9_alerts, v9_returns).provento_repetido_estado.tolist() == ["nao_se_aplica"]
