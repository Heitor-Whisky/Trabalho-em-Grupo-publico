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
