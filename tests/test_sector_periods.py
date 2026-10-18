"""v12.3 sector_periods: documented sector of a company by period, several periods per company, no row removed."""
import pandas as pd
import pytest

from marketdata.services.estimation_preparation import apply_sector_periods


def panel():
    return pd.DataFrame({"company_id": ["A"] * 4 + ["B"], "formation_date": pd.to_datetime(["2021-06-30", "2022-06-30", "2023-09-30", "2023-12-31", "2022-06-30"]),
                         "sector": ["Emp. Adm. Part. - Sem Setor Principal"] * 4 + ["Alimentos"]})


def test_periods_set_the_sector_only_inside_and_keep_the_rows():
    p = panel()
    apply_sector_periods(p, [{"company_id": "A", "end": "2023-09-30", "sector": "Emp. Adm. Part. - Comércio (Atacado e Varejo)", "sector_evidence": "DF"},
                             {"company_id": "A", "start": "2023-12-31", "end": "2023-12-31", "sector": "Emp. Adm. Part. - Sem Setor Principal", "sector_evidence": "DF"}],
                         "formation_date")
    assert len(p) == 5 and p.sector.tolist()[:3] == ["Emp. Adm. Part. - Comércio (Atacado e Varejo)"] * 3
    assert p.sector.iloc[3] == "Emp. Adm. Part. - Sem Setor Principal" and p.sector.iloc[4] == "Alimentos"


def test_overlap_or_missing_evidence_fails():
    with pytest.raises(ValueError, match="sobrepostos"):
        apply_sector_periods(panel(), [{"company_id": "A", "end": "2023-09-30", "sector": "X", "sector_evidence": "e"},
                                       {"company_id": "A", "start": "2023-09-30", "sector": "Y", "sector_evidence": "e"}], "formation_date")
    with pytest.raises(ValueError, match="sector_evidence"):
        apply_sector_periods(panel(), [{"company_id": "A", "sector": "X"}], "formation_date")
